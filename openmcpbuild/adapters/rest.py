"""
REST adapter for OpenMCPBuild.

Generates tool definitions from a manual REST API template/configuration.
Useful for APIs without OpenAPI specs.
"""

import httpx
from typing import Any, Dict, List, Optional

from .base import BaseAdapter, ToolDefinitionData


class RESTAdapter(BaseAdapter):
    """Adapter for manual REST API definitions."""

    def __init__(self, tenant_id: str, connector_id: str):
        super().__init__(tenant_id, connector_id)

    async def discover(self, source_config: Dict[str, Any]) -> List[ToolDefinitionData]:
        """
        Discover tools from a REST template.

        Args:
            source_config: Must contain 'template' (dict with endpoints) or 'url' to fetch template

        Returns:
            List of tool definitions
        """
        template = await self._fetch_template(source_config)
        return self._generate_from_template(template)

    async def test_connection(self, source_config: Dict[str, Any]) -> bool:
        """Test if the REST API is accessible."""
        try:
            base_url = source_config.get("base_url") or source_config.get("url")
            if base_url:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    await client.get(base_url)
                return True
        except Exception:
            pass
        return False

    async def _fetch_template(self, source_config: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch REST template from URL or use inline template."""
        template = source_config.get("template")
        url = source_config.get("url")

        if template:
            return template

        if not url:
            raise ValueError("REST adapter requires 'template' or 'url' in source_config")

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.json()

    def _generate_from_template(self, template: Dict[str, Any]) -> List[ToolDefinitionData]:
        """Generate tool definitions from REST template."""
        tools = []
        endpoints = template.get("endpoints", [])

        for endpoint in endpoints:
            tool = self._parse_endpoint(endpoint, template)
            if tool:
                tools.append(tool)

        return tools

    def _parse_endpoint(
        self, endpoint: Dict[str, Any], template: Dict[str, Any]
    ) -> Optional[ToolDefinitionData]:
        """Parse a single endpoint definition into a tool."""
        name = endpoint.get("name")
        if not name:
            return None

        description = endpoint.get("description", name)
        method = endpoint.get("method", "GET").upper()
        path = endpoint.get("path", "/")

        # Input schema from parameters
        input_schema = self._build_input_schema(endpoint)

        # Output schema from response example
        output_schema = endpoint.get("response_schema")

        # Risk level
        risk_level = "read" if method == "GET" else "write"
        if method == "DELETE":
            risk_level = "destructive"

        # Backend target
        backend_target = {
            "path": path,
            "method": method,
            "base_url": template.get("base_url", ""),
        }

        return ToolDefinitionData(
            name=name,
            description=description,
            input_schema=input_schema,
            output_schema=output_schema,
            risk_level=risk_level,
            backend_target=backend_target,
            required_scopes=endpoint.get("scopes", []),
            tags=endpoint.get("tags", []),
            metadata={
                "template_endpoint": endpoint,
            },
        )

    def _build_input_schema(self, endpoint: Dict[str, Any]) -> Dict[str, Any]:
        """Build JSON Schema from endpoint parameters."""
        input_schema = {
            "type": "object",
            "properties": {},
            "required": [],
        }

        # Path parameters
        path_params = endpoint.get("path_params", [])
        for param in path_params:
            param_name = param.get("name")
            if not param_name:
                continue
            param_schema = param.get("schema", {"type": "string"})
            input_schema["properties"][param_name] = param_schema
            if param.get("required", True):
                input_schema["required"].append(param_name)

        # Query parameters
        query_params = endpoint.get("query_params", [])
        for param in query_params:
            param_name = param.get("name")
            if not param_name:
                continue
            param_schema = param.get("schema", {"type": "string"})
            input_schema["properties"][param_name] = param_schema
            if param.get("required", False):
                input_schema["required"].append(param_name)

        # Request body
        body_schema = endpoint.get("body_schema")
        if body_schema:
            input_schema["properties"]["body"] = body_schema
            if endpoint.get("body_required", False):
                input_schema["required"].append("body")

        # Headers
        headers = endpoint.get("headers", [])
        for header in headers:
            header_name = header.get("name")
            if not header_name:
                continue
            header_schema = header.get("schema", {"type": "string"})
            input_schema["properties"][f"header_{header_name}"] = header_schema
            if header.get("required", False):
                input_schema["required"].append(f"header_{header_name}")

        if not input_schema["required"]:
            del input_schema["required"]

        return input_schema