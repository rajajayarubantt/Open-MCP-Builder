from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Optional
from app.adapters.openapi.parser import OpenAPIParser
from app.adapters.graphql.parser import GraphQLParser
from app.adapters.grpc.parser import GRPCParser
from app.adapters.db.parser import DatabaseParser
from app.adapters.soap.parser import SOAPParser
from app.adapters.rest.parser import RESTParser
from app.adapters.sdk.parser import SDKParser
import uuid
import litellm
import json
from app.core.config import settings

router = APIRouter(prefix="/connectors", tags=["connectors"])

class ConnectorCreate(BaseModel):
    name: str
    source_type: str
    source_config: dict

class ConnectorResponse(BaseModel):
    id: str
    tenant_id: str
    name: str
    source_type: str
    source_config: dict

class DiscoveryRequest(BaseModel):
    url: str

class DiscoveryResponse(BaseModel):
    connector_id: str
    tools_discovered: int

class AIEnrichmentRequest(BaseModel):
    tools: List[dict]
    model: Optional[str] = None

class TestToolRequest(BaseModel):
    tool: dict
    input_data: dict
    auth_mode: str
    auth_config: dict
    source_config: dict
    source_type: str = "openapi"

# In-memory storage for MVP
_connectors = {}
_tools = {}

@router.post("/", response_model=ConnectorResponse)
def create_connector(req: ConnectorCreate):
    tenant_id = "tenant-1" # Dummy tenant
    connector_id = str(uuid.uuid4())
    
    conn = {
        "id": connector_id,
        "tenant_id": tenant_id,
        "name": req.name,
        "source_type": req.source_type,
        "source_config": req.source_config
    }
    _connectors[connector_id] = conn
    return conn

@router.get("/", response_model=List[ConnectorResponse])
def list_connectors():
    return list(_connectors.values())

@router.post("/{connector_id}/discover", response_model=DiscoveryResponse)
async def discover_tools(connector_id: str, req: DiscoveryRequest):
    if connector_id not in _connectors:
        raise HTTPException(status_code=404, detail="Connector not found")
        
    conn = _connectors[connector_id]
    tenant_id = conn["tenant_id"]
    
    source_type = conn["source_type"]
    
    try:
        tools = []
        if source_type == "openapi":
            parser = OpenAPIParser(tenant_id=tenant_id, connector_id=connector_id)
            spec = await parser.fetch_spec(req.url)
            tools = parser.parse_spec(spec)
        elif source_type == "graphql":
            parser = GraphQLParser(tenant_id=tenant_id, connector_id=connector_id)
            schema = await parser.fetch_schema(req.url)
            tools = parser.parse_schema(schema)
        elif source_type == "grpc":
            parser = GRPCParser(tenant_id=tenant_id, connector_id=connector_id)
            import httpx
            async with httpx.AsyncClient() as client:
                res = await client.get(req.url)
                res.raise_for_status()
                proto_content = res.text
            tools = parser.parse_proto(proto_content)
        elif source_type == "soap":
            parser = SOAPParser(tenant_id=tenant_id, connector_id=connector_id)
            wsdl_content = await parser.fetch_wsdl(req.url)
            tools = parser.parse_wsdl(wsdl_content)
        elif source_type == "db":
            parser = DatabaseParser(tenant_id=tenant_id, connector_id=connector_id)
            tools = parser.parse_schema(req.url)
        elif source_type == "sdk":
            parser = SDKParser(tenant_id=tenant_id, connector_id=connector_id)
            tools = parser.parse_module(req.url)
        elif source_type == "rest":
            parser = RESTParser(tenant_id=tenant_id, connector_id=connector_id)
            import httpx
            async with httpx.AsyncClient() as client:
                res = await client.get(req.url)
                res.raise_for_status()
                template = res.json()
            tools = parser.generate_from_template(template)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported source type: {source_type}")
            
        _tools[connector_id] = tools
        
        return {
            "connector_id": connector_id,
            "tools_discovered": len(tools)
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Discovery failed: {str(e)}")

@router.get("/{connector_id}/tools")
def list_connector_tools(connector_id: str):
    if connector_id not in _tools:
        return []
    
    return [{
        "id": t.id or str(uuid.uuid4()),
        "name": t.name,
        "description": t.description,
        "risk_level": t.risk_level,
        "input_schema": t.input_schema,
        "output_schema": getattr(t, "output_schema", None),
        "backend_target": t.backend_target
    } for t in _tools[connector_id]]

@router.post("/test-tool")
async def test_tool(req: TestToolRequest):
    import httpx
    import base64
    
    source_type = req.source_type.lower()
    url = req.source_config.get("url")

    if not url:
        raise HTTPException(status_code=400, detail="URL is required for GraphQL adapter")
    

    # Handle GraphQL Adapter
    if source_type == "graphql":
        try:
            
            query = req.tool.get("backend_target", {}).get("query", "")
            op_name = req.tool.get("backend_target", {}).get("operation", "")
            op_type = req.tool.get("backend_target", {}).get("type", "query")

            if not query and op_name:
                import json
                url = req.source_config.get("url")
                # Try to extract fields from output_schema to make the response meaningful
                fields_str = "__typename"
                output_schema = req.tool.get("output_schema", {})
                
                def extract_fields(schema_obj, depth=0):
                    if depth > 2: return "" # prevent deep nesting
                    if not isinstance(schema_obj, dict): return ""
                    
                    props = schema_obj.get("properties", {})
                    if not props:
                        # if it's an array, look inside items
                        items = schema_obj.get("items", {})
                        if isinstance(items, dict):
                            props = items.get("properties", {})
                            
                    if not props: return ""
                    
                    field_parts = []
                    for k, v in props.items():
                        # skip 'data' root wrapper typical in our GraphQL adapter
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
                if schema_fields:
                    fields_str = f"__typename {schema_fields}"
                
                args_list = []
                for k, v in req.input_data.items():
                    if isinstance(v, str):
                        args_list.append(f'{k}: "{v}"')
                    else:
                        args_list.append(f'{k}: {json.dumps(v)}')
                args_call = "(" + ", ".join(args_list) + ")" if args_list else ""
                query = f"{op_type} {{ {op_name}{args_call} {{ {fields_str} }} }}"

            if not query:
                return {"status": 400, "error": "No GraphQL query provided in tool backend_target, and couldn't construct one."}
                
            headers = {"Content-Type": "application/json"}
            if req.auth_mode == "bearer":
                headers["Authorization"] = f"Bearer {req.auth_config.get('token', '')}"
            elif req.auth_mode == "basic":
                u = req.auth_config.get("username", "")
                p = req.auth_config.get("password", "")
                token = base64.b64encode(f"{u}:{p}".encode()).decode()
                headers["Authorization"] = f"Basic {token}"
            
            payload = {
                "query": query,
                "variables": req.input_data
            }
            
            async with httpx.AsyncClient(verify=False) as client:
                res = await client.post(url, headers=headers, json=payload)
                try:
                    data = res.json()
                except:
                    data = res.text
                return {
                    "status": res.status_code,
                    "data": data
                }
        except Exception as e:
            return {"status": 500, "error": f"GraphQL execution failed: {str(e)}"}
            
    # Handle SOAP Adapter
    if source_type == "soap":
        try:
            op_name = req.tool.get("backend_target", {}).get("operation", "Unknown")
            headers = {
                "Content-Type": "text/xml; charset=utf-8",
                "SOAPAction": f"http://tempuri.org/{op_name}"
            }
            
            body_nodes = ""
            for k, v in req.input_data.items():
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
                return {
                    "status": res.status_code,
                    "data": res.text
                }
        except Exception as e:
            return {"status": 500, "error": f"SOAP execution failed: {str(e)}"}
            
    # Handle gRPC Adapter
    if source_type == "grpc":
        try:
            from grpc_requests import Client
            import os, tempfile, httpx
            
            # Use 'url' if it points to a server, or 'server_endpoint' if available
            # server_endpoint = req.source_config.get("server_endpoint", "localhost:50051")
            server_endpoint = "localhost:50052"
            proto_url = req.source_config.get("url")
            
            # If the main URL is the proto URL (which the user did in the Todo), we set it up
            if proto_url and proto_url.endswith(".proto"):
                # if URL is a proto, the actual server must be specified or default to localhost:50051
                pass
            else:
                # if URL is not a proto, it might be the server endpoint itself
                server_endpoint = proto_url or server_endpoint
                proto_url = None
                
            service_method = req.tool.get("backend_target", {}).get("method", "")
            if "/" in service_method:
                service, method = service_method.split("/", 1)
            else:
                service, method = "UnknownService", service_method
                
            try:
                # Try reflection first
                client = Client.get_by_endpoint(server_endpoint)
                result = client.request(service, method, req.input_data)
                return {
                    "status": 200,
                    "data": {"result": result, "message": "gRPC invocation successful (via Reflection)"}
                }
            except Exception as ref_err:
                # If reflection fails, attempt to download the proto file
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
                        import re
                        pkg_match = re.search(r'package\s+([^;]+);', proto_content)
                        svc_match = re.search(r'service\s+(\w+)\s*\{', proto_content)
                        if svc_match:
                            pkg = pkg_match.group(1).strip() if pkg_match else ""
                            svc = svc_match.group(1).strip()
                            service = f"{pkg}.{svc}" if pkg else svc
                            
                    client = Client.get_by_endpoint(server_endpoint, file_paths=[proto_path])
                    result = client.request(service, method, req.input_data)
                    return {
                        "status": 200,
                        "data": {"result": result, "message": "gRPC invocation successful (via Proto file)"}
                    }
                else:
                    raise ref_err
                    
        except Exception as e:
            return {"status": 500, "error": f"gRPC execution failed: {str(e)}"}
        
    # Handle SDK Adapter
    if source_type == "sdk":
        try:
            import importlib
            module_name = req.source_config.get("module", "math")
            mod = importlib.import_module(module_name)
            func_name = req.tool.get("backend_target", {}).get("function", "")
            func = getattr(mod, func_name)
            
            result = func(**req.input_data)
            return {
                "status": 200,
                "data": {"result": result}
            }
        except Exception as e:
            return {"status": 500, "error": f"SDK execution failed: {str(e)}"}
    
    # Default: Handle OpenAPI / REST Adapters
    method = req.tool.get("backend_target", {}).get("method", "GET")
    path = req.tool.get("backend_target", {}).get("path", "")
    
    # Simple path templating (e.g., {{id}})
    for k, v in req.input_data.items():
        if f"{{{{{k}}}}}" in path:
            path = path.replace(f"{{{{{k}}}}}", str(v))
          
    if "://" in url:
        parts = url.split("/")
        base_url = "/".join(parts[:3])
    else:
        base_url = url
        
    if base_url.endswith("/"):
        base_url = base_url[:-1]
    url = f"{base_url}{path}"
    
    headers = {}
    if req.auth_mode == "bearer":
        headers["Authorization"] = f"Bearer {req.auth_config.get('token', '')}"
    elif req.auth_mode == "basic":
        u = req.auth_config.get("username", "")
        p = req.auth_config.get("password", "")
        token = base64.b64encode(f"{u}:{p}".encode()).decode()
        headers["Authorization"] = f"Basic {token}"
        
    try:
        async with httpx.AsyncClient(verify=False) as client:
            if method.upper() == "GET":
                res = await client.get(url, headers=headers, params=req.input_data)
            else:
                res = await client.request(method, url, headers=headers, json=req.input_data)
            
            try:
                data = res.json()
            except:
                data = res.text
                
            return {
                "status": res.status_code,
                "data": data
            }
    except Exception as e:
        return {"status": 500, "error": str(e)}

@router.post("/ai-enrich")
async def ai_enrich(req: AIEnrichmentRequest):
    
    
    target_model = req.model or settings.LITELLM_DEFAULT_MODEL
    
    # We will pass the tools as JSON, but omit large schemas to save context window.
    # We only need the model to read name/description/path and improve description.
    simplified_tools = []
    for t in req.tools:
        simplified_tools.append({
            "id": t.get("id"),
            "name": t.get("name"),
            "current_description": t.get("description"),
            "risk_level": t.get("risk_level"),
            "target": t.get("backend_target"),
            "input_schema": t.get("input_schema"),
            "output_schema": t.get("output_schema")
        })
        
    prompt = f"""
    You are an AI assistant designed to enrich descriptions of API tools for LLM consumption.
    I will provide a list of API tools with their names and raw descriptions.
    Your task is to write a highly detailed, clear, and action-oriented "description" for each tool so that an AI Agent can perfectly understand when and how to use it.
    
    Return ONLY a JSON array of objects. Each object must have "id" (matching the input tool id) and "enriched_description" (your new description).
    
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
            "messages": [{"role": "user", "content": prompt}]
        }
        
        if settings.LITELLM_API_BASE:
            completion_kwargs["api_base"] = settings.LITELLM_API_BASE
        if settings.LITELLM_API_KEY:
            completion_kwargs["api_key"] = settings.LITELLM_API_KEY
        if settings.LITELLM_API_VERSION:
            completion_kwargs["api_version"] = settings.LITELLM_API_VERSION
            
        if "gpt" in target_model.lower():
            completion_kwargs["response_format"] = {"type": "json_object"}
            
        response = litellm.completion(**completion_kwargs)
        content = response.choices[0].message.content
        
        print(content, 'content')
        # Clean up any potential markdown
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
        
        print(enrich_map, 'enrich_map')
        updated_tools = []
        for t in req.tools:
            if t.get("id") in enrich_map:
                t["description"] = enrich_map[t["id"]]
            updated_tools.append(t)
            
        return {"tools": updated_tools}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Enrichment failed: {str(e)}")
