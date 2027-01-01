"""
MCP Runtime API router for OpenMCPBuild.

Manages running MCP server instances (spawned as subprocesses).
"""

import os
import sys
import subprocess
import tempfile
import socket
import signal
import asyncio
import httpx
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from openmcpbuild.config import settings
from openmcpbuild.database import get_db
from openmcpbuild.models import Tenant, MCPServer, MCPTool

router = APIRouter(prefix="/mcp-runtime", tags=["mcp-runtime"])


# In-memory storage for running servers
_running_servers: Dict[str, Dict[str, Any]] = {}


class RunServerRequest(BaseModel):
    source_type: str
    source_config: Dict[str, Any]
    auth_mode: str = "none"
    auth_config: Dict[str, Any] = {}


async def get_default_tenant(db: AsyncSession = Depends(get_db)) -> Tenant:
    result = await db.execute(select(Tenant).limit(1))
    tenant = result.scalar_one_or_none()
    if not tenant:
        tenant = Tenant(name="default")
        db.add(tenant)
        await db.commit()
        await db.refresh(tenant)
    return tenant


def _get_free_port() -> int:
    """Get a free port for the MCP server."""
    for port in range(settings.MCP_RUNTIME_BASE_PORT, settings.MCP_RUNTIME_BASE_PORT + settings.MCP_RUNTIME_MAX_SERVERS):
        if any(info["port"] == port for info in _running_servers.values()):
            continue
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise HTTPException(status_code=503, detail="No runtime ports available")


def _generate_runner_script(
    server_id: str,
    port: int,
    source_type: str,
    source_config: Dict[str, Any],
    auth_mode: str,
    auth_config: Dict[str, Any],
) -> str:
    """Generate the Python script that runs the MCP server."""
    host = settings.HOST if settings.HOST not in ("0.0.0.0", "::") else "127.0.0.1"
    if ":" in host:
        host = f"[{host}]"
    api_base = f"http://{host}:{settings.PORT}{settings.API_V1_STR}"
    return f"""import sys
import anyio
import httpx
from mcp.server import Server
from mcp.types import Tool, TextContent
from starlette.applications import Starlette
from starlette.routing import Route
import uvicorn
from mcp.server.sse import SseServerTransport

CONNECTOR_ID = {server_id!r}
PORT = {port}
API_BASE = {api_base!r}
SOURCE_TYPE = {source_type!r}
SOURCE_CONFIG = {source_config!r}
AUTH_MODE = {auth_mode!r}
AUTH_CONFIG = {auth_config!r}

server = Server(f"OpenMCP-{{CONNECTOR_ID}}")
transport = SseServerTransport(f"/messages")

# Fetch tools from main API
resp = httpx.get(f"{{API_BASE}}/mcp_servers/{{CONNECTOR_ID}}")
resp.raise_for_status()
server_data = resp.json()
tools_data = server_data.get("tools", [])

mcp_tools = []
for t in tools_data:
    if not t.get("enabled", True):
        continue
    mcp_tools.append(Tool(
        name=t["name"],
        description=t["description"] or "No description",
        inputSchema=t["input_schema"] or {{"type": "object", "properties": {{}}}}
    ))

@server.list_tools()
async def handle_list_tools() -> list[Tool]:
    return mcp_tools

@server.call_tool()
async def handle_call_tool(name: str, arguments: dict | None) -> list[TextContent]:
    t = next((x for x in tools_data if x["name"] == name and x.get("enabled", True)), None)
    if not t:
        raise ValueError(f"Unknown tool: {{name}}")

    payload = {{
        "tool": t,
        "source_type": SOURCE_TYPE,
        "source_config": SOURCE_CONFIG,
        "auth_mode": AUTH_MODE,
        "auth_config": AUTH_CONFIG,
        "input_data": arguments or {{}}
    }}
    async with httpx.AsyncClient() as client:
        res = await client.post(f"{{API_BASE}}/connectors/test-tool", json=payload, timeout=60.0)
        res.raise_for_status()

    return [TextContent(type="text", text=res.text)]

async def app(scope, receive, send):
    if scope["type"] == "http":
        if scope["path"] == "/sse":
            async with transport.connect_sse(scope, receive, send) as (read_stream, write_stream):
                await server.run(read_stream, write_stream, server.create_initialization_options())
        elif scope["path"] == "/messages" and scope["method"] == "POST":
            await transport.handle_post_message(scope, receive, send)
        else:
            await send({{"type": "http.response.start", "status": 404}})
            await send({{"type": "http.response.body", "body": b"Not Found"}})

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PORT, lifespan="off")
"""


import json


@router.post("/{server_id}/run")
async def run_mcp_server(
    server_id: str,
    req: RunServerRequest,
    tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Start an MCP server runtime instance."""
    # Verify server exists
    result = await db.execute(
        select(MCPServer).where(MCPServer.id == server_id, MCPServer.tenant_id == tenant.id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    await stop_mcp_server(server_id)

    # Get free port
    port = _get_free_port()

    # Generate runner script
    script_content = _generate_runner_script(
        server_id=server_id,
        port=port,
        source_type=req.source_type,
        source_config=req.source_config,
        auth_mode=req.auth_mode,
        auth_config=req.auth_config,
    )

    # Write script to temp file
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", prefix="openmcpbuild_", delete=False, encoding="utf-8") as f:
        script_path = f.name
        f.write(script_content)

    # Start subprocess
    proc = subprocess.Popen(
        [sys.executable, script_path],
        # Inherit the application's logs; pipes can fill and deadlock a child.
        stdout=None,
        stderr=None,
    )

    _running_servers[server_id] = {
        "proc": proc,
        "port": port,
        "sse_url": f"http://localhost:{port}/sse",
        "script_path": script_path,
    }

    # Do not report success until the child has bound its HTTP port.
    async with httpx.AsyncClient(timeout=0.5) as client:
        for _ in range(100):
            if proc.poll() is not None:
                break
            try:
                await client.get(f"http://127.0.0.1:{port}/")
                return {"status": "running", "port": port, "sse_url": f"http://localhost:{port}/sse"}
            except httpx.HTTPError:
                await asyncio.sleep(0.1)
    await stop_mcp_server(server_id)
    raise HTTPException(status_code=500, detail="MCP runtime failed to start")


@router.get("/{server_id}/status")
async def get_server_status(server_id: str):
    """Get the status of a running MCP server."""
    if server_id not in _running_servers:
        return {"status": "stopped"}

    proc = _running_servers[server_id]["proc"]
    if proc.poll() is not None:
        # Process has terminated
        await stop_mcp_server(server_id)
        return {"status": "stopped"}

    return {
        "status": "running",
        "sse_url": _running_servers[server_id]["sse_url"],
        "port": _running_servers[server_id]["port"],
    }


@router.post("/{server_id}/stop")
async def stop_mcp_server(server_id: str):
    """Stop a running MCP server."""
    if server_id not in _running_servers:
        return {"status": "stopped", "message": "Server was not running"}

    proc = _running_servers[server_id]["proc"]
    try:
        if os.name == "nt" and proc.poll() is None:
            # A Windows venv launcher may own a second Python process.
            await asyncio.to_thread(
                subprocess.run, ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                capture_output=True, check=False,
            )
        elif proc.poll() is None:
            proc.terminate()
        # Wait a bit for graceful shutdown
        for _ in range(10):
            if proc.poll() is not None:
                break
            await asyncio.sleep(0.1)
        else:
            proc.kill()
        await asyncio.to_thread(proc.wait)
    except Exception:
        pass

    # Clean up script file
    script_path = _running_servers[server_id].get("script_path")
    if script_path and os.path.exists(script_path):
        try:
            os.remove(script_path)
        except Exception:
            pass

    del _running_servers[server_id]
    return {"status": "stopped", "message": "Server stopped successfully"}


@router.get("/")
async def list_running_servers():
    """List all currently running MCP servers."""
    running = {}
    for server_id, info in list(_running_servers.items()):
        proc = info["proc"]
        if proc.poll() is None:
            running[server_id] = {
                "port": info["port"],
                "sse_url": info["sse_url"],
            }
        else:
            # Clean up dead processes
            await stop_mcp_server(server_id)

    return {"running_servers": running}


async def stop_all_servers():
    for server_id in list(_running_servers):
        await stop_mcp_server(server_id)
