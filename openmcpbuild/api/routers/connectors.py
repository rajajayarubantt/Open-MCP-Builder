"""
Connectors API router for OpenMCPBuild.

Handles connector management, tool discovery, and tool testing.
"""

import uuid
import json
import httpx
import base64
import tempfile
import os
import re
from typing import List, Optional, Dict, Any
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from openmcpbuild.config import settings
from openmcpbuild.database import get_db
from openmcpbuild.models import Tenant, Connector, ToolDefinition
from openmcpbuild.adapters import (
    OpenAPIAdapter,
    GraphQLAdapter,
    GRPCAdapter,
    SOAPAdapter,
    DatabaseAdapter,
    RESTAdapter,
    SDKAdapter,
)

router = APIRouter(prefix="/connectors", tags=["connectors"])


# Request/Response Models
class ConnectorCreate(BaseModel):
    name: str
    source_type: str
    source_config: Dict[str, Any]


class ConnectorResponse(BaseModel):
    id: str
    tenant_id: str
    name: str
    source_type: str
    source_config: Dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DiscoveryRequest(BaseModel):
    url: Optional[str] = None


class DiscoveryResponse(BaseModel):
    connector_id: str
    tools_discovered: int


class AIEnrichmentRequest(BaseModel):
    tools: List[Dict[str, Any]]
    model: Optional[str] = None


class TestToolRequest(BaseModel):
    tool: Dict[str, Any]
    input_data: Dict[str, Any]
    auth_mode: str
    auth_config: Dict[str, Any]
    source_config: Dict[str, Any]
    source_type: str = "openapi"


# Dependency to get default tenant
async def get_default_tenant(db: AsyncSession = Depends(get_db)) -> Tenant:
    result = await db.execute(select(Tenant).limit(1))
    tenant = result.scalar_one_or_none()
    if not tenant:
        tenant = Tenant(name="default")
        db.add(tenant)
        await db.commit()
        await db.refresh(tenant)
    return tenant


def get_adapter(source_type: str, tenant_id: str, connector_id: str):
    """Factory function to get the appropriate adapter."""
    adapters = {
        "openapi": OpenAPIAdapter,
        "graphql": GraphQLAdapter,
        "grpc": GRPCAdapter,
        "soap": SOAPAdapter,
        "db": DatabaseAdapter,
        "rest": RESTAdapter,
        "sdk": SDKAdapter,
    }
    adapter_class = adapters.get(source_type.lower())
    if not adapter_class:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported source type: {source_type}",
        )
    return adapter_class(tenant_id=tenant_id, connector_id=connector_id)


@router.post("/", response_model=ConnectorResponse, status_code=status.HTTP_201_CREATED)
async def create_connector(
    req: ConnectorCreate,
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Create a new connector."""
    connector = Connector(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        name=req.name,
        source_type=req.source_type,
        source_config=req.source_config,
    )
    db.add(connector)
    await db.commit()
    await db.refresh(connector)
    return connector


@router.get("/", response_model=List[ConnectorResponse])
async def list_connectors(
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """List all connectors for the tenant."""
    result = await db.execute(
        select(Connector).where(Connector.tenant_id == tenant.id).order_by(Connector.created_at.desc())
    )
    connectors = result.scalars().all()
    return connectors


@router.post("/{connector_id}/discover", response_model=DiscoveryResponse)
async def discover_tools(
    connector_id: str,
    req: DiscoveryRequest,
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Discover tools from a connector's source."""
    # Get connector
    result = await db.execute(
        select(Connector).where(
            Connector.id == connector_id, Connector.tenant_id == tenant.id
        )
    )
    connector = result.scalar_one_or_none()
    if not connector:
        raise HTTPException(status_code=404, detail="Connector not found")

    # Get adapter and discover tools
    adapter = get_adapter(connector.source_type, tenant.id, connector_id)

    try:
        source_config = dict(connector.source_config)
        if req.url:
            source_config["url"] = req.url
        tools = await adapter.discover(source_config)

        # Save tools to database
        for tool_data in tools:
            tool = ToolDefinition(
                id=str(uuid.uuid4()),
                tenant_id=tenant.id,
                connector_id=connector_id,
                source_type=connector.source_type,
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
                tags=tool_data.tags,
            )
            db.add(tool)

        await db.commit()

        return DiscoveryResponse(
            connector_id=connector_id,
            tools_discovered=len(tools),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Discovery failed: {str(e)}")


@router.get("/{connector_id}/tools")
async def list_connector_tools(
    connector_id: str,
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """List discovered tools for a connector."""
    result = await db.execute(
        select(ToolDefinition).where(
            ToolDefinition.connector_id == connector_id,
            ToolDefinition.tenant_id == tenant.id,
        ).order_by(ToolDefinition.created_at.desc())
    )
    tools = result.scalars().all()

    return [
        {
            "id": t.id,
            "name": t.name,
            "description": t.description,
            "risk_level": t.risk_level,
            "input_schema": t.input_schema,
            "output_schema": t.output_schema,
            "backend_target": t.backend_target,
            "required_scopes": t.required_scopes,
            "retry_policy": t.retry_policy,
            "rate_limit_policy": t.rate_limit_policy,
            "enabled": t.enabled,
            "middlewares": [],
            "access_control": {},
            "tags": t.tags,
            "metadata": {},
        }
        for t in tools
    ]


@router.post("/test-tool")
async def test_tool(req: TestToolRequest):
    """Test a tool by executing it against the backend."""
    source_type = req.source_type.lower()
    url = req.source_config.get("url") or req.source_config.get("base_url")

    if not url and source_type != "sdk":
        raise HTTPException(status_code=400, detail="URL is required")

    try:
        if source_type == "graphql":
            return await _test_graphql(req, url)
        elif source_type == "soap":
            return await _test_soap(req, url)
        elif source_type == "grpc":
            return await _test_grpc(req)
        elif source_type == "sdk":
            return await _test_sdk(req)
        else:
            # Default: OpenAPI/REST
            return await _test_rest(req, url)
    except Exception as e:
        return {"status": 500, "error": str(e)}


async def _test_graphql(req: TestToolRequest, url: str) -> Dict[str, Any]:
    """Test a GraphQL tool."""
    tool = req.tool
    backend_target = tool.get("backend_target", {})
    op_name = backend_target.get("operation", "")
    op_type = backend_target.get("operation_type", "query")

    # Build query
    query = backend_target.get("query", "")
    if not query and op_name:
        # Try to extract fields from output_schema
        output_schema = tool.get("output_schema", {})

        def extract_fields(schema_obj, depth=0):
            if depth > 2:
                return ""
            if not isinstance(schema_obj, dict):
                return ""
            props = schema_obj.get("properties", {})
            if not props:
                items = schema_obj.get("items", {})
                if isinstance(items, dict):
                    props = items.get("properties", {})
            if not props:
                return ""
            field_parts = []
            for k, v in props.items():
                if depth == 0 and k == "data":
                    return extract_fields(v, depth)
                v_type = v.get("type")
                if v_type in ("string", "number", "boolean", "integer"):
                    field_parts.append(k)
                elif v_type == "object" or "properties" in v:
                    sub_fields = extract_fields(v, depth + 1)
                    if sub_fields:
                        field_parts.append(f"{k} {{ {sub_fields} }}")
                elif v_type == "array" or "items" in v:
                    sub_fields = extract_fields(v.get("items", {}), depth + 1)
                    if sub_fields:
                        field_parts.append(f"{k} {{ {sub_fields} }}")
            return " ".join(field_parts)

        schema_fields = extract_fields(output_schema)
        fields_str = f"__typename {schema_fields}" if schema_fields else "__typename"

        args_list = []
        for k, v in req.input_data.items():
            if isinstance(v, str):
                args_list.append(f'{k}: "{v}"')
            else:
                args_list.append(f"{k}: {json.dumps(v)}")
        args_call = "(" + ", ".join(args_list) + ")" if args_list else ""
        query = f"{op_type} {{ {op_name}{args_call} {{ {fields_str} }} }}"

    if not query:
        return {"status": 400, "error": "No GraphQL query provided"}

    headers = {"Content-Type": "application/json"}
    if req.auth_mode == "bearer":
        headers["Authorization"] = f"Bearer {req.auth_config.get('token', '')}"
    elif req.auth_mode == "basic":
        u = req.auth_config.get("username", "")
        p = req.auth_config.get("password", "")
        token = base64.b64encode(f"{u}:{p}".encode()).decode()
        headers["Authorization"] = f"Basic {token}"

    async with httpx.AsyncClient(verify=False, timeout=30.0) as client:
        res = await client.post(url, headers=headers, json={"query": query, "variables": req.input_data})
        try:
            data = res.json()
        except Exception:
            data = res.text
        return {"status": res.status_code, "data": data}


async def _test_soap(req: TestToolRequest, url: str) -> Dict[str, Any]:
    """Test a SOAP tool."""
    tool = req.tool
    backend_target = tool.get("backend_target", {})
    op_name = backend_target.get("operation", "Unknown")

    headers = {
        "Content-Type": "text/xml; charset=utf-8",
        "SOAPAction": f"http://tempuri.org/{op_name}",
    }

    body_nodes = ""
    for k, v in req.input_data.items():
        body_nodes += f"<{k}>{v}</{k}>"

    soap_payload = f"""<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <{op_name} xmlns="http://tempuri.org/">
      {body_nodes}
    </{op_name}>
  </soap:Body>
</soap:Envelope>"""

    async with httpx.AsyncClient(verify=False, timeout=30.0) as client:
        res = await client.post(url, headers=headers, content=soap_payload)
        return {"status": res.status_code, "data": res.text}


async def _test_grpc(req: TestToolRequest) -> Dict[str, Any]:
    """Test a gRPC tool."""
    try:
        from grpc_requests import Client

        tool = req.tool
        backend_target = tool.get("backend_target", {})
        service_method = backend_target.get("method", "")

        if "/" not in service_method:
            return {"status": 400, "error": "Invalid gRPC method format (expected 'service/method')"}

        service, method = service_method.split("/", 1)

        # Server endpoint
        server_endpoint = req.source_config.get("server_endpoint", "localhost:50051")
        proto_url = req.source_config.get("url")

        try:
            # Try reflection first
            client = Client.get_by_endpoint(server_endpoint)
            result = client.request(service, method, req.input_data)
            return {
                "status": 200,
                "data": {"result": result, "message": "gRPC invocation successful (via Reflection)"},
            }
        except Exception as ref_err:
            # If reflection fails, try proto file
            if proto_url:
                temp_dir = tempfile.gettempdir()
                proto_path = os.path.join(temp_dir, "temp.proto")

                async with httpx.AsyncClient(verify=False) as http_client:
                    resp = await http_client.get(proto_url)
                    resp.raise_for_status()
                    proto_content = resp.text
                    with open(proto_path, "w") as f:
                        f.write(proto_content)

                if service == "UnknownService":
                    pkg_match = re.search(r"package\s+([^;]+);", proto_content)
                    svc_match = re.search(r"service\s+(\w+)\s*\{", proto_content)
                    if svc_match:
                        pkg = pkg_match.group(1).strip() if pkg_match else ""
                        svc = svc_match.group(1).strip()
                        service = f"{pkg}.{svc}" if pkg else svc

                client = Client.get_by_endpoint(server_endpoint, file_paths=[proto_path])
                result = client.request(service, method, req.input_data)
                return {
                    "status": 200,
                    "data": {"result": result, "message": "gRPC invocation successful (via Proto file)"},
                }
            else:
                raise ref_err

    except Exception as e:
        return {"status": 500, "error": f"gRPC execution failed: {str(e)}"}


async def _test_sdk(req: TestToolRequest) -> Dict[str, Any]:
    """Test an SDK tool."""
    try:
        import importlib

        tool = req.tool
        backend_target = tool.get("backend_target", {})
        module_name = req.source_config.get("module", "math")
        func_name = backend_target.get("function", "")

        mod = importlib.import_module(module_name)
        func = getattr(mod, func_name)

        # Handle async functions
        import asyncio
        if asyncio.iscoroutinefunction(func):
            result = await func(**req.input_data)
        else:
            result = func(**req.input_data)

        return {"status": 200, "data": {"result": result}}
    except Exception as e:
        return {"status": 500, "error": f"SDK execution failed: {str(e)}"}


async def _test_rest(req: TestToolRequest, url: str) -> Dict[str, Any]:
    """Test a REST/OpenAPI tool."""
    tool = req.tool
    backend_target = tool.get("backend_target", {})
    method = backend_target.get("method", "GET")
    path = backend_target.get("path", "")

    # Replace path variables
    for k, v in req.input_data.items():
        if f"{{{{{k}}}}}" in path:
            path = path.replace(f"{{{{{k}}}}}", str(v))

    # Build base URL
    if "://" in url:
        parts = url.split("/")
        base_url = "/".join(parts[:3])
    else:
        base_url = url

    if base_url.endswith("/"):
        base_url = base_url[:-1]
    full_url = f"{base_url}{path}"

    headers = {}
    if req.auth_mode == "bearer":
        headers["Authorization"] = f"Bearer {req.auth_config.get('token', '')}"
    elif req.auth_mode == "basic":
        u = req.auth_config.get("username", "")
        p = req.auth_config.get("password", "")
        token = base64.b64encode(f"{u}:{p}".encode()).decode()
        headers["Authorization"] = f"Basic {token}"
    elif req.auth_mode == "api_key":
        header_name = req.auth_config.get("header_name", "X-Api-Key")
        headers[header_name] = req.auth_config.get("api_key", "")

    try:
        async with httpx.AsyncClient(verify=False, timeout=30.0) as client:
            if method.upper() == "GET":
                # Separate path params from query params
                query_params = {k: v for k, v in req.input_data.items() if f"{{{{{k}}}}}" not in path}
                res = await client.get(full_url, headers=headers, params=query_params)
            else:
                res = await client.request(method, full_url, headers=headers, json=req.input_data)

            try:
                data = res.json()
            except Exception:
                data = res.text

            return {"status": res.status_code, "data": data}
    except Exception as e:
        return {"status": 500, "error": str(e)}


@router.post("/ai-enrich")
async def ai_enrich(req: AIEnrichmentRequest):
    """Enrich tool descriptions using AI."""
    target_model = req.model or settings.LITELLM_DEFAULT_MODEL

    # Simplify tools for context window
    simplified_tools = []
    for t in req.tools:
        simplified_tools.append({
            "id": t.get("id"),
            "name": t.get("name"),
            "current_description": t.get("description"),
            "risk_level": t.get("risk_level"),
            "target": t.get("backend_target"),
            "input_schema": t.get("input_schema"),
            "output_schema": t.get("output_schema"),
        })

    prompt = f"""
    You are an AI assistant designed to enrich descriptions of API tools for LLM consumption.
    I will provide a list of API tools with their names and raw descriptions.
    Your task is to write a highly detailed, clear, and action-oriented "description" for each tool
    so that an AI Agent can perfectly understand when and how to use it.

    Return ONLY a JSON array of objects. Each object must have "id" (matching the input tool id)
    and "enriched_description" (your new description).

    Example output:
    ```json {{"enriched_tools":[
      {{"id": "uuid-here", "enriched_description": "Fetches user details by ID. Useful when you need to retrieve a user's email, name, or profile data."}}
    ]}}```

    Input Tools:
    {json.dumps(simplified_tools, indent=2)}
    """

    try:
        completion_kwargs = {
            "model": target_model,
            "messages": [{"role": "user", "content": prompt}],
        }

        if settings.LITELLM_API_BASE:
            completion_kwargs["api_base"] = settings.LITELLM_API_BASE
        if settings.LITELLM_API_KEY:
            completion_kwargs["api_key"] = settings.LITELLM_API_KEY
        if settings.LITELLM_API_VERSION:
            completion_kwargs["api_version"] = settings.LITELLM_API_VERSION

        if "gpt" in target_model.lower():
            completion_kwargs["response_format"] = {"type": "json_object"}

        from litellm import acompletion
        response = await acompletion(**completion_kwargs)
        content = response.choices[0].message.content

        # Clean up markdown
        if content.startswith("```json"):
            content = content.replace("```json", "", 1)
        if content.endswith("```"):
            content = content[:-3]

        enrichments = json.loads(content.strip())
        if isinstance(enrichments, dict) and "enriched_tools" in enrichments:
            enrichments = enrichments["enriched_tools"]
        elif isinstance(enrichments, dict):
            enrichments = list(enrichments.values())

        # Map back to original tools
        enrich_map = {}
        if isinstance(enrichments, list):
            for e in enrichments:
                if isinstance(e, dict) and "id" in e and "enriched_description" in e:
                    enrich_map[e["id"]] = e["enriched_description"]

        updated_tools = []
        for t in req.tools:
            if t.get("id") in enrich_map:
                t["description"] = enrich_map[t["id"]]
            updated_tools.append(t)

        return {"tools": updated_tools}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Enrichment failed: {str(e)}")


@router.delete("/{connector_id}")
async def delete_connector(
    connector_id: str,
    tenant: Tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Delete a connector and its tools."""
    result = await db.execute(
        select(Connector).where(
            Connector.id == connector_id, Connector.tenant_id == tenant.id
        )
    )
    connector = result.scalar_one_or_none()
    if not connector:
        raise HTTPException(status_code=404, detail="Connector not found")

    await db.execute(
        delete(ToolDefinition).where(ToolDefinition.connector_id == connector_id)
    )
    await db.delete(connector)
    await db.commit()

    return {"message": "Connector deleted successfully"}
