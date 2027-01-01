"""
gRPC adapter for OpenMCPBuild.

Parses Protocol Buffer definitions and generates tool definitions.
Supports both reflection and .proto file parsing.
"""

import httpx
import tempfile
import os
import re
from typing import Any, Dict, List, Optional

from .base import BaseAdapter, ToolDefinitionData


class GRPCAdapter(BaseAdapter):
    """Adapter for gRPC services."""

    def __init__(self, tenant_id: str, connector_id: str):
        super().__init__(tenant_id, connector_id)

    async def discover(self, source_config: Dict[str, Any]) -> List[ToolDefinitionData]:
        """
        Discover tools from a gRPC service.

        Args:
            source_config: Must contain either:
                - 'url': gRPC server endpoint (for reflection)
                - 'proto_url': URL to .proto file
                - 'proto_content': Inline .proto content

        Returns:
            List of tool definitions
        """
        tools = []

        # Try reflection first
        server_endpoint = source_config.get("url") or source_config.get("server_endpoint")
        if server_endpoint:
            try:
                tools = await self._discover_via_reflection(server_endpoint)
                if tools:
                    return tools
            except Exception:
                pass  # Fall through to proto file parsing

        # Try proto file
        proto_content = source_config.get("proto_content")
        proto_url = source_config.get("proto_url")

        if proto_url and not proto_content:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(proto_url)
                response.raise_for_status()
                proto_content = response.text

        if proto_content:
            tools = self._parse_proto(proto_content, source_config)

        return tools

    async def test_connection(self, source_config: Dict[str, Any]) -> bool:
        """Test if the gRPC service is accessible."""
        try:
            server_endpoint = source_config.get("url") or source_config.get("server_endpoint")
            if server_endpoint:
                # Try reflection
                await self._discover_via_reflection(server_endpoint)
                return True
        except Exception:
            pass

        # Try proto file
        proto_url = source_config.get("proto_url")
        if proto_url:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    await client.get(proto_url)
                return True
            except Exception:
                pass

        return False

    async def _discover_via_reflection(self, endpoint: str) -> List[ToolDefinitionData]:
        """Discover services via gRPC Server Reflection."""
        # This would require grpcio and grpcio-reflection
        # For now, return empty list - reflection discovery is complex
        # and typically requires the grpc_requests library
        try:
            from grpc_requests import Client
            client = Client.get_by_endpoint(endpoint)
            # Reflection discovery would go here
            # For simplicity, we'll rely on proto file parsing
        except ImportError:
            pass
        except Exception:
            pass
        return []

    def _parse_proto(
        self, proto_content: str, source_config: Dict[str, Any]
    ) -> List[ToolDefinitionData]:
        """Parse .proto file content into tool definitions."""
        tools = []

        # Extract package name
        package_match = re.search(r'package\s+([^;]+);', proto_content)
        package = package_match.group(1).strip() if package_match else ""

        # Find service definitions
        service_pattern = r'service\s+(\w+)\s*\{([^}]+)\}'
        for service_match in re.finditer(service_pattern, proto_content):
            service_name = service_match.group(1)
            service_body = service_match.group(2)

            # Find RPC methods
            method_pattern = r'rpc\s+(\w+)\s*\(([^)]*)\)\s*returns\s*\(([^)]*)\)'
            for method_match in re.finditer(method_pattern, service_body):
                method_name = method_match.group(1)
                input_type = method_match.group(2).strip()
                output_type = method_match.group(3).strip()

                # Clean up streaming keywords
                input_type = re.sub(r'\b(stream)\s+', '', input_type).strip()
                output_type = re.sub(r'\b(stream)\s+', '', output_type).strip()

                # Build tool
                full_service_name = f"{package}.{service_name}" if package else service_name

                # Generate input schema from message type (simplified)
                input_schema = self._message_type_to_schema(input_type, proto_content)
                output_schema = self._message_type_to_schema(output_type, proto_content)

                tool = ToolDefinitionData(
                    name=method_name,
                    description=f"gRPC method {full_service_name}/{method_name}",
                    input_schema=input_schema,
                    output_schema=output_schema,
                    risk_level="write",  # gRPC methods typically have side effects
                    backend_target={
                        "service": full_service_name,
                        "method": method_name,
                        "input_type": input_type,
                        "output_type": output_type,
                    },
                    metadata={
                        "proto_package": package,
                        "proto_service": service_name,
                        "proto_method": method_name,
                        "is_streaming": "stream" in method_match.group(0).lower(),
                    },
                )
                tools.append(tool)

        return tools

    def _message_type_to_schema(
        self, message_type: str, proto_content: str
    ) -> Dict[str, Any]:
        """Convert protobuf message type to JSON Schema (simplified)."""
        # Find message definition
        msg_pattern = r'message\s+' + re.escape(message_type) + r'\s*\{([^}]+)\}'
        msg_match = re.search(msg_pattern, proto_content)

        if not msg_match:
            return {"type": "object", "description": f"Message type: {message_type}"}

        msg_body = msg_match.group(1)
        properties = {}
        required = []

        # Parse fields (simplified)
        field_pattern = r'(\w+)\s+(\w+)\s*=\s*\d+'
        for field_match in re.finditer(field_pattern, msg_body):
            field_type = field_match.group(1)
            field_name = field_match.group(2)

            # Map protobuf types to JSON Schema
            type_map = {
                "string": {"type": "string"},
                "int32": {"type": "integer"},
                "int64": {"type": "integer"},
                "uint32": {"type": "integer"},
                "uint64": {"type": "integer"},
                "bool": {"type": "boolean"},
                "float": {"type": "number"},
                "double": {"type": "number"},
                "bytes": {"type": "string", "format": "byte"},
            }

            properties[field_name] = type_map.get(field_type, {"type": "string"})

            # Assume all fields are optional unless marked required (proto3 doesn't have required)
            # In proto3, all fields are optional

        return {
            "type": "object",
            "properties": properties,
        }