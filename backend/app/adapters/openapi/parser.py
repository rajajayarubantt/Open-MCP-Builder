import json
import httpx
from typing import Dict, Any, List
from app.domain.models import ToolDefinition

class OpenAPIParser:
    def __init__(self, tenant_id: str, connector_id: str):
        self.tenant_id = tenant_id
        self.connector_id = connector_id

    async def fetch_spec(self, url: str) -> Dict[str, Any]:
        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.json()

    def resolve_refs(self, schema: Any, root_spec: Dict[str, Any], seen: set = None) -> Any:
        if seen is None:
            seen = set()
            
        if isinstance(schema, dict):
            if "$ref" in schema:
                ref = schema["$ref"]
                if ref in seen:
                    return {"type": "object", "description": f"Recursive reference to {ref}"}
                
                if ref.startswith("#/"):
                    parts = ref[2:].split("/")
                    resolved = root_spec
                    for part in parts:
                        if isinstance(resolved, dict):
                            resolved = resolved.get(part, {})
                    seen.add(ref)
                    result = self.resolve_refs(resolved, root_spec, seen)
                    seen.remove(ref)
                    return result
                return schema
            
            return {k: self.resolve_refs(v, root_spec, seen.copy()) for k, v in schema.items()}
        
        elif isinstance(schema, list):
            return [self.resolve_refs(item, root_spec, seen.copy()) for item in schema]
            
        return schema

    def parse_spec(self, spec: Dict[str, Any], version: str = "1.0.0") -> List[ToolDefinition]:
        tools = []
        paths = spec.get("paths", {})
        
        for path, methods in paths.items():
            for method, operation in methods.items():
                if method.lower() not in ["get", "post", "put", "delete", "patch"]:
                    continue
                    
                operation_id = operation.get("operationId", f"{method}_{path.replace('/', '_')}")
                name = operation.get("summary", operation_id)
                description = operation.get("description", name)
                
                input_schema = {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
                
                parameters = operation.get("parameters", [])
                resolved_params = [self.resolve_refs(p, spec) for p in parameters]
                for param in resolved_params:
                    param_name = param.get("name")
                    if not param_name: continue
                    param_schema = param.get("schema", {"type": "string"})
                    input_schema["properties"][param_name] = param_schema
                    if param.get("required", False):
                        input_schema["required"].append(param_name)
                
                request_body = operation.get("requestBody", {})
                request_body = self.resolve_refs(request_body, spec)
                content = request_body.get("content", {})
                if "application/json" in content:
                    body_schema = content["application/json"].get("schema", {})
                    input_schema["properties"]["body"] = body_schema
                    if request_body.get("required", False):
                        input_schema["required"].append("body")

                risk_level = "read" if method.lower() == "get" else "write"
                if method.lower() == "delete":
                    risk_level = "destructive"

                output_schema = {}
                responses = operation.get("responses", {})
                success_response = responses.get("200", responses.get("201", {}))
                success_response = self.resolve_refs(success_response, spec)
                
                resp_content = success_response.get("content", {})
                if "application/json" in resp_content:
                    output_schema = resp_content["application/json"].get("schema", {})

                tool = ToolDefinition(
                    tenant_id=self.tenant_id,
                    connector_id=self.connector_id,
                    version=version,
                    source_type="openapi",
                    name=name,
                    description=description,
                    input_schema=input_schema,
                    output_schema=output_schema,
                    risk_level=risk_level,
                    side_effecting=method.lower() in ["post", "put", "patch", "delete"],
                    idempotent=method.lower() in ["get", "put", "delete"],
                    required_scopes=[],
                    tags=operation.get("tags", []),
                    auth_mode="api_key", # default
                    timeout_ms=5000,
                    retry_policy={},
                    rate_limit_policy={},
                    backend_target={
                        "path": path,
                        "method": method.upper()
                    },
                    enabled=True
                )
                tools.append(tool)
        
        return tools
