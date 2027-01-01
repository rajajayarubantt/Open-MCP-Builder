"""
OpenAPI/Swagger adapter for OpenMCPBuild.

Parses OpenAPI 3.x specifications and generates tool definitions.
"""

import json
import httpx
from typing import Any, Dict, List, Optional, Set

from .base import BaseAdapter, ToolDefinitionData


class OpenAPIAdapter(BaseAdapter):
    """Adapter for OpenAPI 3.x specifications."""

    def __init__(self, tenant_id: str, connector_id: str):
        super().__init__(tenant_id, connector_id)
        self._spec_cache: Dict[str, Any] = {}
        self._refs_resolved: Set[str] = set()

    async def discover(self, source_config: Dict[str, Any]) -> List[ToolDefinitionData]:
        """
        Discover tools from an OpenAPI specification.

        Args:
            source_config: Must contain 'url' (OpenAPI spec URL) or 'spec' (inline spec dict)

        Returns:
            List of tool definitions
        """
        spec = await self._fetch_spec(source_config)
        return self._parse_spec(spec)

    async def test_connection(self, source_config: Dict[str, Any]) -> bool:
        """Test if the OpenAPI spec URL is accessible."""
        try:
            await self._fetch_spec(source_config)
            return True
        except Exception:
            return False

    async def _fetch_spec(self, source_config: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch OpenAPI spec from URL or use inline spec."""
        url = source_config.get("url")
        inline_spec = source_config.get("spec")

        if inline_spec:
            return inline_spec

        if not url:
            raise ValueError("OpenAPI adapter requires 'url' or 'spec' in source_config")

        # Check cache
        if url in self._spec_cache:
            return self._spec_cache[url]

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            spec = response.json()
            self._spec_cache[url] = spec
            return spec

    def _parse_spec(self, spec: Dict[str, Any]) -> List[ToolDefinitionData]:
        """Parse OpenAPI spec into tool definitions."""
        tools = []
        paths = spec.get("paths", {})

        for path, methods in paths.items():
            for method, operation in methods.items():
                if method.lower() not in ["get", "post", "put", "delete", "patch", "head", "options"]:
                    continue

                tool = self._parse_operation(path, method, operation, spec)
                if tool:
                    tools.append(tool)

        return tools

    def _parse_operation(
        self,
        path: str,
        method: str,
        operation: Dict[str, Any],
        spec: Dict[str, Any],
    ) -> Optional[ToolDefinitionData]:
        """Parse a single OpenAPI operation into a tool definition."""
        operation_id = operation.get("operationId", f"{method}_{path.replace('/', '_').replace('{', '').replace('}', '')}")
        name = operation.get("summary", operation_id)
        description = operation.get("description", name)

        # Build input schema from parameters and request body
        input_schema = self._build_input_schema(operation, spec)

        # Determine risk level
        risk_level = "read" if method.lower() == "get" else "write"
        if method.lower() == "delete":
            risk_level = "destructive"

        # Build output schema from responses
        output_schema = self._build_output_schema(operation, spec)

        # Backend target for execution
        backend_target = {
            "path": path,
            "method": method.upper(),
        }

        return ToolDefinitionData(
            name=name,
            description=description,
            input_schema=input_schema,
            output_schema=output_schema,
            risk_level=risk_level,
            backend_target=backend_target,
            required_scopes=operation.get("security", []),
            tags=operation.get("tags", []),
            metadata={
                "operation_id": operation_id,
                "deprecated": operation.get("deprecated", False),
                "external_docs": operation.get("externalDocs"),
            },
        )

    def _build_input_schema(
        self, operation: Dict[str, Any], spec: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build JSON Schema for operation inputs."""
        input_schema = {
            "type": "object",
            "properties": {},
            "required": [],
        }

        # Path and query parameters
        parameters = operation.get("parameters", [])
        for param in parameters:
            resolved_param = self._resolve_ref(param, spec)
            param_name = resolved_param.get("name")
            if not param_name:
                continue

            param_schema = resolved_param.get("schema", {"type": "string"})
            param_schema = self._resolve_ref(param_schema, spec)
            input_schema["properties"][param_name] = param_schema

            if resolved_param.get("required", False):
                input_schema["required"].append(param_name)

        # Request body
        request_body = operation.get("requestBody", {})
        request_body = self._resolve_ref(request_body, spec)
        content = request_body.get("content", {})

        if "application/json" in content:
            body_schema = content["application/json"].get("schema", {})
            body_schema = self._resolve_ref(body_schema, spec)
            input_schema["properties"]["body"] = body_schema
            if request_body.get("required", False):
                input_schema["required"].append("body")

        # Remove required array if empty
        if not input_schema["required"]:
            del input_schema["required"]

        return input_schema

    def _build_output_schema(
        self, operation: Dict[str, Any], spec: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Build JSON Schema for operation outputs."""
        responses = operation.get("responses", {})

        # Prefer 200, then 201, then any 2xx
        success_response = (
            responses.get("200")
            or responses.get("201")
            or next((v for k, v in responses.items() if k.startswith("2")), {})
        )

        if not success_response:
            return None

        success_response = self._resolve_ref(success_response, spec)
        content = success_response.get("content", {})

        if "application/json" in content:
            return self._resolve_ref(content["application/json"].get("schema", {}), spec)

        return None

    def _resolve_ref(self, obj: Any, root_spec: Dict[str, Any], seen: Set[str] = None) -> Any:
        """Resolve $ref references in OpenAPI spec."""
        if seen is None:
            seen = set()

        if isinstance(obj, dict):
            if "$ref" in obj:
                ref = obj["$ref"]
                if ref in seen:
                    return {"type": "object", "description": f"Recursive reference to {ref}"}

                if ref.startswith("#/"):
                    parts = ref[2:].split("/")
                    resolved = root_spec
                    for part in parts:
                        if isinstance(resolved, dict):
                            resolved = resolved.get(part, {})
                    seen.add(ref)
                    result = self._resolve_ref(resolved, root_spec, seen)
                    seen.remove(ref)
                    return result
                return obj

            return {k: self._resolve_ref(v, root_spec, seen.copy()) for k, v in obj.items()}

        elif isinstance(obj, list):
            return [self._resolve_ref(item, root_spec, seen.copy()) for item in obj]

        return obj