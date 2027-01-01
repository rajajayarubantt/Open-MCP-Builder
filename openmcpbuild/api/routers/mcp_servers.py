"""
MCP Servers API router for OpenMCPBuild.

Handles MCP server CRUD, tool management, and ZIP export.
"""

import uuid
import json
import io
import zipfile
from typing import List, Optional, Dict, Any
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, update
from sqlalchemy.orm import selectinload
from cryptography.fernet import Fernet
from fastapi.responses import StreamingResponse

from openmcpbuild.config import settings
from openmcpbuild.database import get_db
from openmcpbuild.models import Tenant, MCPServer, MCPTool
from openmcpbuild.security import get_fernet

router = APIRouter(prefix="/mcp_servers", tags=["mcp_servers"])


def encrypt_dict(d: dict) -> str:
    if not d:
        return json.dumps({})
    fernet = get_fernet()
    return fernet.encrypt(json.dumps(d).encode()).decode()


def decrypt_dict(encrypted_str: str) -> dict:
    if not encrypted_str:
        return {}
    try:
        if encrypted_str.startswith("{"):
            return json.loads(encrypted_str)
        fernet = get_fernet()
        return json.loads(fernet.decrypt(encrypted_str.encode()).decode())
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Saved credentials could not be decrypted. Restore the original encryption key or update the server credentials.",
        ) from exc


# Request/Response Models
class ToolSchema(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    input_schema: Optional[Dict[str, Any]] = None
    output_schema: Optional[Dict[str, Any]] = None
    risk_level: Optional[str] = None
    backend_target: Optional[Dict[str, Any]] = None
    required_scopes: Optional[List[str]] = None
    retry_policy: Optional[Dict[str, Any]] = None
    rate_limit_policy: Optional[Dict[str, Any]] = None
    enabled: Optional[bool] = True
    middlewares: Optional[List[Dict[str, Any]]] = []
    access_control: Optional[Dict[str, Any]] = {}


class MCPServerCreate(BaseModel):
    name: str
    source_type: str
    source_config: Dict[str, Any]
    auth_mode: Optional[str] = "none"
    auth_config: Optional[Dict[str, Any]] = {}
    middlewares: Optional[List[Dict[str, Any]]] = []
    access_control: Optional[Dict[str, Any]] = {}
    client_auth: Optional[Dict[str, Any]] = {"mode": "none"}
    data_masking: Optional[Dict[str, Any]] = {"enabled": False, "rules": []}
    tools: List[ToolSchema]


class MCPServerUpdate(BaseModel):
    auth_mode: Optional[str] = None
    auth_config: Optional[Dict[str, Any]] = None
    middlewares: Optional[List[Dict[str, Any]]] = None
    access_control: Optional[Dict[str, Any]] = None
    client_auth: Optional[Dict[str, Any]] = None
    data_masking: Optional[Dict[str, Any]] = None


class ToolUpdate(BaseModel):
    description: Optional[str] = None
    required_scopes: Optional[List[str]] = None
    retry_policy: Optional[Dict[str, Any]] = None
    rate_limit_policy: Optional[Dict[str, Any]] = None
    enabled: Optional[bool] = None
    middlewares: Optional[List[Dict[str, Any]]] = None
    access_control: Optional[Dict[str, Any]] = None


class MCPServerResponse(BaseModel):
    id: str
    tenant_id: str
    name: str
    source_type: str
    source_config: Dict[str, Any]
    auth_mode: str
    auth_config: Optional[Dict[str, Any]] = None
    middlewares: List[Dict[str, Any]] = []
    access_control: Optional[Dict[str, Any]] = None
    client_auth: Optional[Dict[str, Any]] = None
    data_masking: Optional[Dict[str, Any]] = None
    created_at: str
    updated_at: str
    tools: List[Dict[str, Any]] = []

    model_config = ConfigDict(from_attributes=True)


async def get_default_tenant(db: AsyncSession = Depends(get_db)) -> Tenant:
    result = await db.execute(select(Tenant).limit(1))
    tenant = result.scalar_one_or_none()
    if not tenant:
        tenant = Tenant(name="default")
        db.add(tenant)
        await db.commit()
        await db.refresh(tenant)
    return tenant


@router.post("/", response_model=MCPServerResponse, status_code=status.HTTP_201_CREATED)
async def create_mcp_server(
    req: MCPServerCreate,
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Create a new MCP server with tools."""
    server_id = str(uuid.uuid4())

    # Encrypt auth_config
    encrypted_auth_config = encrypt_dict(req.auth_config)

    # Create server
    server = MCPServer(
        id=server_id,
        tenant_id=tenant.id,
        name=req.name,
        source_type=req.source_type,
        source_config=req.source_config,
        auth_mode=req.auth_mode,
        auth_config=encrypted_auth_config,
        middlewares=req.middlewares,
        access_control=req.access_control,
        client_auth=req.client_auth,
        data_masking=req.data_masking,
    )
    db.add(server)

    # Create tools
    for tool_data in req.tools:
        tool = MCPTool(
            id=tool_data.id,
            mcp_server_id=server_id,
            name=tool_data.name,
            description=tool_data.description,
            input_schema=tool_data.input_schema,
            output_schema=tool_data.output_schema,
            risk_level=tool_data.risk_level,
            backend_target=tool_data.backend_target,
            required_scopes=tool_data.required_scopes,
            retry_policy=tool_data.retry_policy,
            rate_limit_policy=tool_data.rate_limit_policy,
            enabled=tool_data.enabled,
            middlewares=tool_data.middlewares,
            access_control=tool_data.access_control,
        )
        db.add(tool)

    await db.commit()
    await db.refresh(server)

    # Load tools for response
    result = await db.execute(
        select(MCPTool).where(MCPTool.mcp_server_id == server_id)
    )
    tools = result.scalars().all()

    return MCPServerResponse(
        id=server.id,
        tenant_id=server.tenant_id,
        name=server.name,
        source_type=server.source_type,
        source_config=server.source_config,
        auth_mode=server.auth_mode,
        auth_config=decrypt_dict(server.auth_config) if server.auth_config else {},
        middlewares=server.middlewares,
        access_control=server.access_control,
        client_auth=server.client_auth,
        data_masking=server.data_masking,
        created_at=server.created_at.isoformat() if server.created_at else "",
        updated_at=server.updated_at.isoformat() if server.updated_at else "",
        tools=[
            {
                "id": t.id,
                "name": t.name,
                "description": t.description,
                "input_schema": t.input_schema,
                "output_schema": t.output_schema,
                "risk_level": t.risk_level,
                "backend_target": t.backend_target,
                "required_scopes": t.required_scopes,
                "retry_policy": t.retry_policy,
                "rate_limit_policy": t.rate_limit_policy,
                "enabled": t.enabled,
                "middlewares": t.middlewares,
                "access_control": t.access_control,
            }
            for t in tools
        ],
    )


@router.get("/", response_model=List[MCPServerResponse])
async def list_mcp_servers(
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """List all MCP servers for the tenant."""
    result = await db.execute(
        select(MCPServer)
        .where(MCPServer.tenant_id == tenant.id)
        .options(selectinload(MCPServer.tools))
        .order_by(MCPServer.created_at.desc())
    )
    servers = result.scalars().all()

    return [
        MCPServerResponse(
            id=s.id,
            tenant_id=s.tenant_id,
            name=s.name,
            source_type=s.source_type,
            source_config=s.source_config,
            auth_mode=s.auth_mode,
            auth_config=decrypt_dict(s.auth_config) if s.auth_config else {},
            middlewares=s.middlewares,
            access_control=s.access_control,
            client_auth=s.client_auth,
            data_masking=s.data_masking,
            created_at=s.created_at.isoformat() if s.created_at else "",
            updated_at=s.updated_at.isoformat() if s.updated_at else "",
            tools=[
                {
                    "id": t.id,
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.input_schema,
                    "output_schema": t.output_schema,
                    "risk_level": t.risk_level,
                    "backend_target": t.backend_target,
                    "required_scopes": t.required_scopes,
                    "retry_policy": t.retry_policy,
                    "rate_limit_policy": t.rate_limit_policy,
                    "enabled": t.enabled,
                    "middlewares": t.middlewares,
                    "access_control": t.access_control,
                }
                for t in s.tools
            ],
        )
        for s in servers
    ]


@router.get("/{server_id}", response_model=MCPServerResponse)
async def get_mcp_server(
    server_id: str,
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Get a single MCP server with tools."""
    result = await db.execute(
        select(MCPServer)
        .where(MCPServer.id == server_id, MCPServer.tenant_id == tenant.id)
        .options(selectinload(MCPServer.tools))
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    return MCPServerResponse(
        id=server.id,
        tenant_id=server.tenant_id,
        name=server.name,
        source_type=server.source_type,
        source_config=server.source_config,
        auth_mode=server.auth_mode,
        auth_config=decrypt_dict(server.auth_config) if server.auth_config else {},
        middlewares=server.middlewares,
        access_control=server.access_control,
        client_auth=server.client_auth,
        data_masking=server.data_masking,
        created_at=server.created_at.isoformat() if server.created_at else "",
        updated_at=server.updated_at.isoformat() if server.updated_at else "",
        tools=[
            {
                "id": t.id,
                "name": t.name,
                "description": t.description,
                "input_schema": t.input_schema,
                "output_schema": t.output_schema,
                "risk_level": t.risk_level,
                "backend_target": t.backend_target,
                "required_scopes": t.required_scopes,
                "retry_policy": t.retry_policy,
                "rate_limit_policy": t.rate_limit_policy,
                "enabled": t.enabled,
                "middlewares": t.middlewares,
                "access_control": t.access_control,
            }
            for t in server.tools
        ],
    )


@router.put("/{server_id}/tools/{tool_id}")
async def update_tool(
    server_id: str,
    tool_id: str,
    update: ToolUpdate,
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Update a tool's configuration."""
    # Verify server ownership
    result = await db.execute(
        select(MCPServer).where(MCPServer.id == server_id, MCPServer.tenant_id == tenant.id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    # Get tool
    result = await db.execute(
        select(MCPTool).where(MCPTool.id == tool_id, MCPTool.mcp_server_id == server_id)
    )
    tool = result.scalar_one_or_none()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")

    # Update fields
    if update.description is not None:
        tool.description = update.description
    if update.required_scopes is not None:
        tool.required_scopes = update.required_scopes
    if update.retry_policy is not None:
        tool.retry_policy = update.retry_policy
    if update.rate_limit_policy is not None:
        tool.rate_limit_policy = update.rate_limit_policy
    if update.enabled is not None:
        tool.enabled = update.enabled
    if update.middlewares is not None:
        tool.middlewares = update.middlewares
    if update.access_control is not None:
        tool.access_control = update.access_control

    tool.updated_at = datetime.utcnow()
    await db.commit()

    return {"message": "Tool updated successfully"}


@router.put("/{server_id}")
async def update_mcp_server(
    server_id: str,
    update: MCPServerUpdate,
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Update MCP server configuration."""
    result = await db.execute(
        select(MCPServer).where(MCPServer.id == server_id, MCPServer.tenant_id == tenant.id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    if update.auth_mode is not None:
        server.auth_mode = update.auth_mode
    if update.auth_config is not None:
        server.auth_config = encrypt_dict(update.auth_config)
    if update.middlewares is not None:
        server.middlewares = update.middlewares
    if update.access_control is not None:
        server.access_control = update.access_control
    if update.client_auth is not None:
        server.client_auth = update.client_auth
    if update.data_masking is not None:
        server.data_masking = update.data_masking

    server.updated_at = datetime.utcnow()
    await db.commit()

    return {"message": "Server updated successfully"}


@router.delete("/{server_id}")
async def delete_mcp_server(
    server_id: str,
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Delete an MCP server and its tools."""
    result = await db.execute(
        select(MCPServer).where(MCPServer.id == server_id, MCPServer.tenant_id == tenant.id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    from .mcp_runtime import stop_mcp_server
    await stop_mcp_server(server_id)
    await db.delete(server)
    await db.commit()

    return {"message": "Server deleted successfully"}


@router.get("/{server_id}/export")
async def export_mcp_server(
    server_id: str,
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Export MCP server as a standalone ZIP package."""
    result = await db.execute(
        select(MCPServer)
        .where(MCPServer.id == server_id, MCPServer.tenant_id == tenant.id)
        .options(selectinload(MCPServer.tools))
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    tools = server.tools

    # Decrypt auth config
    auth_config = decrypt_dict(server.auth_config) if server.auth_config else {}
    source_config = server.source_config
    if isinstance(source_config, str):
        source_config = json.loads(source_config) if source_config else {}
    elif not source_config:
        source_config = {}
    source_type = server.source_type

    # Create ZIP in memory
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        # 1. Dockerfile
        zip_file.writestr("Dockerfile", """FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
""")

        # 2. requirements.txt
        zip_file.writestr("requirements.txt", """mcp>=1.0.0,<2.0.0
httpx>=0.27.0
uvicorn>=0.29.0
starlette>=0.37.0
grpcio>=1.62.0
grpcio-tools>=1.62.0
grpc-requests>=0.1.21
pydantic>=2.7.0
python-dotenv>=1.0.0
""")

        # 3. .env
        env_content = f"# Environment variables for {server.name} MCP Server\n"
        if auth_config:
            for k, v in auth_config.items():
                env_content += f"{k.upper()}={v}\n"
        if source_config:
            for k, v in source_config.items():
                if isinstance(v, str):
                    env_content += f"{k.upper()}={v}\n"
        zip_file.writestr(".env", env_content)

        # 4. README.md
        tools_list = "\n".join([
            f"- **{t.name}**: {t.description}"
            for t in tools if t.enabled
        ])
        zip_file.writestr("README.md", f"""# {server.name} MCP Server

This is a standalone, enterprise-grade Model Context Protocol (MCP) Server exported from OpenMCPBuild.

## Available Tools
{tools_list}

## Setup & Deployment

### Local Execution
1. Install dependencies: `pip install -r requirements.txt`
2. Review `.env` and verify your API keys or credentials.
3. Run the server: `python -m uvicorn src.main:app --host 0.0.0.0 --port 8000`

### Docker Deployment
1. Build the image: `docker build -t {server.name.lower().replace(' ', '-')}-mcp .`
2. Run the container: `docker run -p 8000:8000 --env-file .env {server.name.lower().replace(' ', '-')}-mcp`

## Connecting
You can connect to this server using any MCP Client (like Claude Desktop) via the SSE transport URL:
`http://localhost:8000/sse`
""")

        # 5. src/__init__.py
        zip_file.writestr("src/__init__.py", "")

        # 6. src/config.json
        config_json = {
            "server_name": server.name,
            "source_type": source_type,
            "auth_mode": server.auth_mode,
            "auth_keys": list(auth_config.keys()) if auth_config else [],
            "source_keys": list(source_config.keys()) if source_config else [],
        }
        zip_file.writestr("src/config.json", json.dumps(config_json, indent=2))

        # 7. src/tools.json
        tools_json = []
        for t in tools:
            if t.enabled:
                tools_json.append({
                    "id": t.id,
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.input_schema,
                    "output_schema": t.output_schema,
                    "risk_level": t.risk_level,
                    "backend_target": t.backend_target,
                    "required_scopes": t.required_scopes,
                    "retry_policy": t.retry_policy,
                    "rate_limit_policy": t.rate_limit_policy,
                    "middlewares": t.middlewares,
                    "access_control": t.access_control,
                })
        zip_file.writestr("src/tools.json", json.dumps(tools_json, indent=2))

        # 8. src/main.py
        zip_file.writestr("src/main.py", """import os
from dotenv import load_dotenv
load_dotenv()

from starlette.applications import Starlette
from starlette.routing import Route
from src.mcp_server import server, transport
import uvicorn

async def app(scope, receive, send):
    if scope["type"] == "http":
        if scope["path"] == "/sse":
            async with transport.connect_sse(scope, receive, send) as (read_stream, write_stream):
                await server.run(read_stream, write_stream, server.create_initialization_options())
        elif scope["path"] == "/messages" and scope["method"] == "POST":
            await transport.handle_post_message(scope, receive, send)
        else:
            await send({"type": "http.response.start", "status": 404})
            await send({"type": "http.response.body", "body": b"Not Found"})

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
""")

        # 9. src/mcp_server.py
        zip_file.writestr("src/mcp_server.py", """import json
import os
from mcp.server import Server
from mcp.types import Tool, TextContent
from mcp.server.sse import SseServerTransport
from src.handlers import execute_tool

with open("src/config.json") as f:
    config = json.load(f)

with open("src/tools.json") as f:
    tools_data = json.load(f)

server = Server(config["server_name"])
transport = SseServerTransport("/messages")

mcp_tools = []
for t in tools_data:
    mcp_tools.append(Tool(
        name=t["name"],
        description=t["description"] or "No description",
        inputSchema=json.loads(t["input_schema"]) if isinstance(t["input_schema"], str) else (t["input_schema"] or {"type": "object", "properties": {}})
    ))

@server.list_tools()
async def handle_list_tools() -> list[Tool]:
    return mcp_tools

@server.call_tool()
async def handle_call_tool(name: str, arguments: dict | None) -> list[TextContent]:
    t = next((x for x in tools_data if x["name"] == name), None)
    if not t:
        raise ValueError(f"Unknown tool: {name}")

    result = await execute_tool(t, arguments or {}, config)
    return [TextContent(type="text", text=str(result))]
""")

        # 10. src/handlers.py
        zip_file.writestr("src/handlers.py", """import httpx
import os
import json
import base64

async def execute_tool(tool: dict, arguments: dict, config: dict):
    source_type = config.get("source_type")
    backend_target = tool.get("backend_target")
    if isinstance(backend_target, str):
        backend_target = json.loads(backend_target)

    auth_mode = config.get("auth_mode")

    auth_config = {}
    for k in config.get("auth_keys", []):
        auth_config[k] = os.getenv(k.upper(), "")

    source_config = {}
    for k in config.get("source_keys", []):
        source_config[k] = os.getenv(k.upper(), "")

    if source_type == "rest":
        url = backend_target.get("url", "")
        method = backend_target.get("method", "GET")

        # Replace path variables
        for k, v in arguments.items():
            if f"{{{{{k}}}}}" in url:
                url = url.replace(f"{{{{{k}}}}}", str(v))

        headers = {}
        if auth_mode == "bearer":
            headers["Authorization"] = f"Bearer {auth_config.get('token', '')}"
        elif auth_mode == "basic":
            u = auth_config.get("username", "")
            p = auth_config.get("password", "")
            token = base64.b64encode(f"{u}:{p}".encode()).decode()
            headers["Authorization"] = f"Basic {token}"
        elif auth_mode == "api_key":
            header_name = auth_config.get("header_name", "X-Api-Key")
            headers[header_name] = auth_config.get("api_key", "")

        async with httpx.AsyncClient(verify=False) as client:
            if method.upper() in ["POST", "PUT", "PATCH"]:
                res = await client.request(method, url, headers=headers, json=arguments)
            else:
                res = await client.request(method, url, headers=headers, params=arguments)
            return res.text

    elif source_type == "graphql":
        url = source_config.get("url", "")
        op_type = backend_target.get("operation_type", "query")
        op_name = backend_target.get("operation_name", "")
        output_schema = tool.get("output_schema")
        if isinstance(output_schema, str) and output_schema:
            output_schema = json.loads(output_schema)

        def extract_fields(schema_dict):
            if not schema_dict:
                return ""
            props = schema_dict.get("properties", {})
            field_parts = []
            for k, v in props.items():
                if v.get("type") == "object":
                    sub_fields = extract_fields(v)
                    if sub_fields:
                        field_parts.append(f"{k} {{ {sub_fields} }}")
                elif v.get("type") == "array" and v.get("items", {}).get("type") == "object":
                    sub_fields = extract_fields(v["items"])
                    if sub_fields:
                        field_parts.append(f"{k} {{ {sub_fields} }}")
                else:
                    field_parts.append(k)
            return " ".join(field_parts)

        fields_str = extract_fields(output_schema)
        args_list = []
        for k, v in arguments.items():
            if isinstance(v, str):
                args_list.append(f'{k}: "{v}"')
            else:
                args_list.append(f'{k}: {json.dumps(v)}')
        args_call = "(" + ", ".join(args_list) + ")" if args_list else ""
        query = f"{op_type} {{ {op_name}{args_call} {{ {fields_str} }} }}"

        headers = {"Content-Type": "application/json"}
        if auth_mode == "bearer":
            headers["Authorization"] = f"Bearer {auth_config.get('token', '')}"

        async with httpx.AsyncClient(verify=False) as client:
            res = await client.post(url, headers=headers, json={"query": query, "variables": arguments})
            return res.text

    elif source_type == "soap":
        url = source_config.get("url", "")
        op_name = backend_target.get("operation", "Unknown")
        headers = {
            "Content-Type": "text/xml; charset=utf-8",
            "SOAPAction": f"http://tempuri.org/{op_name}"
        }
        body_nodes = ""
        for k, v in arguments.items():
            body_nodes += f"<{k}>{v}</{k}>"
        soap_payload = f'''<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <{op_name} xmlns="http://tempuri.org/">
      {body_nodes}
    </{op_name}>
  </soap:Body>
</soap:Envelope>'''
        async with httpx.AsyncClient(verify=False) as client:
            res = await client.post(url, headers=headers, content=soap_payload)
            return res.text

    elif source_type == "grpc":
        from grpc_requests import Client
        server_endpoint = source_config.get("url", "localhost:50051")
        if server_endpoint.endswith(".proto"):
            server_endpoint = "localhost:50051"

        service_method = backend_target.get("method", "")
        if "/" in service_method:
            parts = service_method.strip("/").split("/")
            if len(parts) == 2:
                svc_name = parts[0]
                method_name = parts[1]
                client = Client.get_by_endpoint(server_endpoint)
                result = client.request(svc_name, method_name, arguments)
                return json.dumps(result)
        return "Invalid gRPC method format"

    return "Unsupported source type"
""")

    zip_buffer.seek(0)
    filename = f"{server.name.replace(' ', '_')}_mcp.zip"

    return StreamingResponse(
        iter([zip_buffer.getvalue()]),
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
