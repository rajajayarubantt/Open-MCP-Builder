from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import uuid
import json
from cryptography.fernet import Fernet
from app.adapters.db.dbhandler import PostgresHandler
from app.core.config import settings

# Encryption utility
fernet = Fernet(settings.ENCRYPTION_KEY.encode())

def encrypt_dict(d: dict) -> str:
    if not d:
        return json.dumps({})
    return fernet.encrypt(json.dumps(d).encode()).decode()

def decrypt_dict(encrypted_str: str) -> dict:
    if not encrypted_str:
        return {}
    try:
        # Check if it's already a valid unencrypted JSON (for backward compatibility)
        if encrypted_str.startswith("{"):
            return json.loads(encrypted_str)
        return json.loads(fernet.decrypt(encrypted_str.encode()).decode())
    except Exception:
        return {}

router = APIRouter(prefix="/mcp_servers", tags=["mcp_servers"])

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

@router.post("/")
def create_mcp_server(req: MCPServerCreate):
    db = PostgresHandler()
    try:
        tenant_id = "tenant-1"
        server_id = str(uuid.uuid4())
        
        # Encrypt auth_config
        encrypted_auth_config = encrypt_dict(req.auth_config)

        # Insert Server
        db.execute_query(
            "INSERT INTO mcp_servers (id, tenant_id, name, source_type, source_config, auth_mode, auth_config, middlewares, access_control, client_auth, data_masking) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (server_id, tenant_id, req.name, req.source_type, json.dumps(req.source_config), req.auth_mode, encrypted_auth_config, json.dumps(req.middlewares), json.dumps(req.access_control), json.dumps(req.client_auth), json.dumps(req.data_masking))
        )
        
        # Insert Tools
        for tool in req.tools:
            db.execute_query(
                """
                INSERT INTO mcp_tools 
                (id, mcp_server_id, name, description, input_schema, output_schema, risk_level, backend_target, required_scopes, retry_policy, rate_limit_policy, enabled, middlewares, access_control)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    tool.id, server_id, tool.name, tool.description,
                    json.dumps(tool.input_schema) if tool.input_schema else None,
                    json.dumps(tool.output_schema) if tool.output_schema else None,
                    tool.risk_level,
                    json.dumps(tool.backend_target) if tool.backend_target else None,
                    json.dumps(tool.required_scopes) if tool.required_scopes else None,
                    json.dumps(tool.retry_policy) if tool.retry_policy else None,
                    json.dumps(tool.rate_limit_policy) if tool.rate_limit_policy else None,
                    tool.enabled,
                    json.dumps(tool.middlewares) if tool.middlewares else json.dumps([]),
                    json.dumps(tool.access_control) if tool.access_control else json.dumps({})
                )
            )
            
        return {"id": server_id, "message": "MCP Server created successfully"}
    finally:
        db.close()

@router.get("/")
def list_mcp_servers():
    db = PostgresHandler()
    try:
        servers = db.fetch_query("SELECT * FROM mcp_servers ORDER BY created_at DESC")
        if servers:
            for s in servers:
                if 'created_at' in s and s['created_at']:
                    s['created_at'] = s['created_at'].isoformat()
        return servers or []
    finally:
        db.close()

@router.get("/{server_id}")
def get_mcp_server(server_id: str):
    db = PostgresHandler()
    try:
        server = db.fetch_query("SELECT * FROM mcp_servers WHERE id = %s", (server_id,))
        if not server:
            raise HTTPException(status_code=404, detail="Server not found")
            
        server_data = server[0]
        if 'created_at' in server_data and server_data['created_at']:
            server_data['created_at'] = server_data['created_at'].isoformat()
        
        # Decrypt auth_config
        if 'auth_config' in server_data and isinstance(server_data['auth_config'], str):
            server_data['auth_config'] = decrypt_dict(server_data['auth_config'])
        elif 'auth_config' in server_data and isinstance(server_data['auth_config'], dict):
            # Fallback if DB returned dict
            pass
            
        tools = db.fetch_query("SELECT * FROM mcp_tools WHERE mcp_server_id = %s", (server_id,))
        for t in tools:
            if 'created_at' in t and t['created_at']:
                t['created_at'] = t['created_at'].isoformat()
                
        server_data["tools"] = tools or []
        return server_data
    finally:
        db.close()

@router.put("/{server_id}/tools/{tool_id}")
def update_tool(server_id: str, tool_id: str, update: ToolUpdate):
    db = PostgresHandler()
    try:
        fields = []
        params = []
        if update.description is not None:
            fields.append("description = %s")
            params.append(update.description)
        if update.required_scopes is not None:
            fields.append("required_scopes = %s")
            params.append(json.dumps(update.required_scopes))
        if update.retry_policy is not None:
            fields.append("retry_policy = %s")
            params.append(json.dumps(update.retry_policy))
        if update.rate_limit_policy is not None:
            fields.append("rate_limit_policy = %s")
            params.append(json.dumps(update.rate_limit_policy))
        if update.enabled is not None:
            fields.append("enabled = %s")
            params.append(update.enabled)
        if update.middlewares is not None:
            fields.append("middlewares = %s")
            params.append(json.dumps(update.middlewares))
        if update.access_control is not None:
            fields.append("access_control = %s")
            params.append(json.dumps(update.access_control))
            
        if not fields:
            return {"message": "No fields to update"}
            
        query = f"UPDATE mcp_tools SET {', '.join(fields)} WHERE id = %s AND mcp_server_id = %s"
        params.extend([tool_id, server_id])
        
        rowcount = db.execute_query(query, tuple(params))
        if rowcount == 0:
            raise HTTPException(status_code=404, detail="Tool not found")
            
        return {"message": "Tool updated successfully"}
    finally:
        db.close()

@router.put("/{server_id}")
def update_mcp_server(server_id: str, update: MCPServerUpdate):
    db = PostgresHandler()
    try:
        fields = []
        params = []
        if update.auth_mode is not None:
            fields.append("auth_mode = %s")
            params.append(update.auth_mode)
        if update.auth_config is not None:
            fields.append("auth_config = %s")
            params.append(encrypt_dict(update.auth_config))
        if update.middlewares is not None:
            fields.append("middlewares = %s")
            params.append(json.dumps(update.middlewares))
        if update.access_control is not None:
            fields.append("access_control = %s")
            params.append(json.dumps(update.access_control))
        if update.client_auth is not None:
            fields.append("client_auth = %s")
            params.append(json.dumps(update.client_auth))
        if update.data_masking is not None:
            fields.append("data_masking = %s")
            params.append(json.dumps(update.data_masking))
            
        if not fields:
            return {"message": "No fields to update"}
            
        query = f"UPDATE mcp_servers SET {', '.join(fields)} WHERE id = %s"
        params.append(server_id)
        
        rowcount = db.execute_query(query, tuple(params))
        if rowcount == 0:
            raise HTTPException(status_code=404, detail="Server not found")
            
        return {"message": "Server updated successfully"}
    finally:
        db.close()

from fastapi.responses import StreamingResponse
import io
import zipfile

@router.get("/{server_id}/export")
def export_mcp_server(server_id: str):
    db = PostgresHandler()
    try:
        query = "SELECT id, name, source_type, source_config, auth_mode, auth_config FROM mcp_servers WHERE id = %s"
        server_res = db.fetch_query(query, (server_id,))
        if not server_res:
            raise HTTPException(status_code=404, detail="Server not found")
        server = server_res[0]
        
        tools_query = "SELECT id, name, description, input_schema, output_schema, backend_target, enabled FROM mcp_tools WHERE mcp_server_id = %s"
        tools_res = db.fetch_query(tools_query, (server_id,))
        
        auth_config = decrypt_dict(server["auth_config"]) if server["auth_config"] else {}
        source_config = server["source_config"]
        if isinstance(source_config, str):
            source_config = json.loads(source_config) if source_config else {}
        elif not source_config:
            source_config = {}
        source_type = server["source_type"]
        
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
            zip_file.writestr("requirements.txt", """mcp
httpx
uvicorn
starlette
grpcio
grpcio-tools
grpc-requests
pydantic
python-dotenv
""")
            
            # 3. .env
            env_content = f"# Environment variables for {server['name']} MCP Server\n"
            if auth_config:
                for k, v in auth_config.items():
                    env_content += f"{k.upper()}={v}\n"
            if source_config:
                for k, v in source_config.items():
                    if isinstance(v, str):
                        env_content += f"{k.upper()}={v}\n"
            zip_file.writestr(".env", env_content)
            
            # 4. README.md
            tools_list = "\n".join([f"- **{t['name']}**: {t['description']}" for t in tools_res if t.get("enabled", True)])
            zip_file.writestr("README.md", f"""# {server['name']} MCP Server

This is a standalone, enterprise-grade Model Context Protocol (MCP) Server exported from OpenMCPBuilder.

## Available Tools
{tools_list}

## Setup & Deployment

### Local Execution
1. Install dependencies: `pip install -r requirements.txt`
2. Review `.env` and verify your API keys or credentials.
3. Run the server: `python -m uvicorn src.main:app --host 0.0.0.0 --port 8000`

### Docker Deployment
1. Build the image: `docker build -t {server['name'].lower().replace(' ', '-')}-mcp .`
2. Run the container: `docker run -p 8000:8000 --env-file .env {server['name'].lower().replace(' ', '-')}-mcp`

## Connecting
You can connect to this server using any MCP Client (like Claude Desktop) via the SSE transport URL:
`http://localhost:8000/sse`
""")

            # 5. src/__init__.py
            zip_file.writestr("src/__init__.py", "")
            
            # 6. src/config.json
            config_json = {
                "server_name": server["name"],
                "source_type": source_type,
                "auth_mode": server["auth_mode"],
                "auth_keys": list(auth_config.keys()) if auth_config else [],
                "source_keys": list(source_config.keys()) if source_config else []
            }
            zip_file.writestr("src/config.json", json.dumps(config_json, indent=2))
            
            # 7. src/tools.json
            zip_file.writestr("src/tools.json", json.dumps([t for t in tools_res if t.get("enabled", True)], indent=2))
            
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
            if f"{{{k}}}" in url:
                url = url.replace(f"{{{k}}}", str(v))
                
        headers = {}
        if auth_mode == "bearer":
            headers["Authorization"] = f"Bearer {auth_config.get('token', '')}"
        elif auth_mode == "basic":
            u = auth_config.get("username", "")
            p = auth_config.get("password", "")
            token = base64.b64encode(f"{u}:{p}".encode()).decode()
            headers["Authorization"] = f"Basic {token}"
            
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
            if not schema_dict: return ""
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
            server_endpoint = "localhost:50051" # Default fallback
            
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
        return StreamingResponse(
            iter([zip_buffer.getvalue()]),
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename={server['name'].replace(' ', '_')}_mcp.zip"}
        )
    finally:
        db.close()
