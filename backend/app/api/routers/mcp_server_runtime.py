import os
import sys
import subprocess
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/mcp-runtime", tags=["mcp-runtime"])

class RunServerRequest(BaseModel):
    source_type: str
    source_config: dict
    auth_mode: str = "none"
    auth_config: dict = {}

_running_servers = {}

@router.post("/{server_id}/run")
async def run_mcp_server(server_id: str, req: RunServerRequest):
    if server_id in _running_servers:
        # Stop existing
        try:
            _running_servers[server_id]["proc"].kill()
        except:
            pass
            
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(('', 0))
    port = s.getsockname()[1]
    s.close()
    
    import tempfile
    script_path = os.path.join(tempfile.gettempdir(), f"mcp_runner_{server_id}.py")
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(f"""import sys
import anyio
import httpx
from mcp.server import Server
from mcp.types import Tool, TextContent
from starlette.applications import Starlette
from starlette.routing import Route
import uvicorn
from mcp.server.sse import SseServerTransport

CONNECTOR_ID = "{server_id}"
PORT = {port}
SOURCE_TYPE = "{req.source_type}"
SOURCE_CONFIG = {req.source_config}
AUTH_MODE = "{req.auth_mode}"
AUTH_CONFIG = {req.auth_config}

server = Server(f"OpenMCP-{{CONNECTOR_ID}}")
transport = SseServerTransport(f"/messages")

resp = httpx.get(f"http://localhost:8000/api/v1/mcp_servers/{{CONNECTOR_ID}}")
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
    t = next((x for x in tools_data if x["name"] == name), None)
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
    async with httpx.AsyncClient(verify=False) as client:
        res = await client.post("http://localhost:8000/api/v1/connectors/test-tool", json=payload, timeout=60.0)
        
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
    uvicorn.run(app, host="0.0.0.0", port=PORT)
""")

    proc = subprocess.Popen([sys.executable, script_path])
    _running_servers[server_id] = {
        "proc": proc,
        "port": port,
        "sse_url": f"http://localhost:{port}/sse"
    }
    
    return {
        "status": "running",
        "port": port,
        "sse_url": f"http://localhost:{port}/sse"
    }

@router.get("/{server_id}/status")
async def get_server_status(server_id: str):
    if server_id not in _running_servers:
        return {"status": "stopped"}
    
    proc = _running_servers[server_id]["proc"]
    if proc.poll() is not None:
        return {"status": "stopped"}
        
    return {
        "status": "running",
        "sse_url": _running_servers[server_id]["sse_url"]
    }
