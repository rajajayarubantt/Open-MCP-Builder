"""
GraphQL adapter for OpenMCPBuild.

Introspects GraphQL schemas and generates tool definitions for queries/mutations.
"""

import httpx
import json
from typing import Any, Dict, List, Optional

from .base import BaseAdapter, ToolDefinitionData


class GraphQLAdapter(BaseAdapter):
    """Adapter for GraphQL APIs."""

    INTROSPECTION_QUERY = """
    query IntrospectionQuery {
        __schema {
            queryType { name }
            mutationType { name }
            types {
                kind
                name
                description
                fields(includeDeprecated: false) {
                    name
                    description
                    args {
                        name
                        description
                        type {
                            kind
                            name
                            ofType {
                                kind
                                name
                                ofType {
                                    kind
                                    name
                                }
                            }
                        }
                    }
                    type {
                        kind
                        name
                        ofType {
                            kind
                            name
                            ofType {
                                kind
                                name
                            }
                        }
                    }
                }
                inputFields {
                    name
                    description
                    type {
                        kind
                        name
                        ofType {
                            kind
                            name
                            ofType {
                                kind
                                name
                            }
                        }
                    }
                }
            }
        }
    }
    """

    def __init__(self, tenant_id: str, connector_id: str):
        super().__init__(tenant_id, connector_id)
        self._schema_cache: Optional[Dict[str, Any]] = None

    async def discover(self, source_config: Dict[str, Any]) -> List[ToolDefinitionData]:
        """
        Discover tools from a GraphQL endpoint.

        Args:
            source_config: Must contain 'url' (GraphQL endpoint)

        Returns:
            List of tool definitions
        """
        schema = await self._fetch_schema(source_config)
        return self._parse_schema(schema)

    async def test_connection(self, source_config: Dict[str, Any]) -> bool:
        """Test if the GraphQL endpoint is accessible."""
        try:
            await self._fetch_schema(source_config)
            return True
        except Exception:
            return False

    async def _fetch_schema(self, source_config: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch GraphQL schema via introspection."""
        url = source_config.get("url")
        if not url:
            raise ValueError("GraphQL adapter requires 'url' in source_config")

        if self._schema_cache:
            return self._schema_cache

        headers = {"Content-Type": "application/json"}
        if auth_headers := source_config.get("headers"):
            headers.update(auth_headers)

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                url,
                json={"query": self.INTROSPECTION_QUERY},
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()

        if "errors" in data:
            raise ValueError(f"GraphQL introspection failed: {data['errors']}")

        self._schema_cache = (data.get("data") or {}).get("__schema")
        if not self._schema_cache:
            raise ValueError("GraphQL response did not include an introspection schema")
        return self._schema_cache

    def _parse_schema(self, schema: Dict[str, Any]) -> List[ToolDefinitionData]:
        """Parse GraphQL schema into tool definitions."""
        tools = []

        # Find query and mutation types
        query_type_name = (schema.get("queryType") or {}).get("name", "Query")
        mutation_type_name = (schema.get("mutationType") or {}).get("name", "Mutation")

        type_map = {t["name"]: t for t in schema.get("types", [])}

        # Parse queries
        query_type = type_map.get(query_type_name)
        if query_type:
            for field in query_type.get("fields", []):
                tool = self._parse_field(
                    field, "query", query_type_name, type_map, source_config={}
                )
                if tool:
                    tools.append(tool)

        # Parse mutations
        mutation_type = type_map.get(mutation_type_name)
        if mutation_type:
            for field in mutation_type.get("fields", []):
                tool = self._parse_field(
                    field, "mutation", mutation_type_name, type_map, source_config={}
                )
                if tool:
                    tools.append(tool)

        return tools

    def _parse_field(
        self,
        field: Dict[str, Any],
        operation_type: str,
        parent_type: str,
        type_map: Dict[str, Any],
        source_config: Dict[str, Any],
    ) -> Optional[ToolDefinitionData]:
        """Parse a GraphQL field into a tool definition."""
        name = field.get("name")
        description = field.get("description", f"{operation_type.capitalize()}: {name}")

        # Build input schema from field arguments
        input_schema = self._build_input_schema(field.get("args", []), type_map)

        # Determine risk level
        risk_level = "read" if operation_type == "query" else "write"

        # Build output schema from field type
        output_schema = self._build_output_schema(field.get("type"), type_map)

        # Backend target for execution
        backend_target = {
            "operation": name,
            "operation_type": operation_type,
            "parent_type": parent_type,
        }

        return ToolDefinitionData(
            name=name,
            description=description,
            input_schema=input_schema,
            output_schema=output_schema,
            risk_level=risk_level,
            backend_target=backend_target,
            metadata={
                "graphql_field": field,
                "operation_type": operation_type,
            },
        )

    def _build_input_schema(
        self, args: List[Dict[str, Any]], type_map: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build JSON Schema from GraphQL arguments."""
        input_schema = {
            "type": "object",
            "properties": {},
            "required": [],
        }

        for arg in args:
            arg_name = arg.get("name")
            if not arg_name:
                continue

            arg_type = arg.get("type", {})
            json_schema = self._graphql_type_to_json_schema(arg_type, type_map)
            input_schema["properties"][arg_name] = json_schema

            # Check if required (non-null type)
            if self._is_required_type(arg_type):
                input_schema["required"].append(arg_name)

        if not input_schema["required"]:
            del input_schema["required"]

        return input_schema

    def _build_output_schema(
        self, gql_type: Dict[str, Any], type_map: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Build JSON Schema from GraphQL return type."""
        return self._graphql_type_to_json_schema(gql_type, type_map)

    def _graphql_type_to_json_schema(
        self, gql_type: Dict[str, Any], type_map: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Convert GraphQL type to JSON Schema."""
        kind = gql_type.get("kind")
        name = gql_type.get("name")
        of_type = gql_type.get("ofType")

        # Handle wrappers (NON_NULL, LIST)
        if kind == "NON_NULL":
            return self._graphql_type_to_json_schema(of_type, type_map)

        if kind == "LIST":
            return {
                "type": "array",
                "items": self._graphql_type_to_json_schema(of_type, type_map),
            }

        # Handle scalars
        if kind == "SCALAR":
            return self._scalar_to_json_schema(name)

        # Handle enums
        if kind == "ENUM":
            enum_type = type_map.get(name, {})
            values = [v["name"] for v in enum_type.get("enumValues", [])]
            return {"type": "string", "enum": values}

        # Handle objects and interfaces
        if kind in ["OBJECT", "INTERFACE", "UNION"]:
            type_def = type_map.get(name, {})
            if not type_def:
                return {"type": "object"}

            properties = {}
            required = []

            for field in type_def.get("fields", []):
                field_name = field.get("name")
                field_type = field.get("type", {})
                properties[field_name] = self._graphql_type_to_json_schema(field_type, type_map)

                if self._is_required_type(field_type):
                    required.append(field_name)

            schema = {"type": "object", "properties": properties}
            if required:
                schema["required"] = required
            return schema

        # Handle input objects
        if kind == "INPUT_OBJECT":
            type_def = type_map.get(name, {})
            properties = {}
            required = []

            for input_field in type_def.get("inputFields", []):
                field_name = input_field.get("name")
                field_type = input_field.get("type", {})
                properties[field_name] = self._graphql_type_to_json_schema(field_type, type_map)

                if self._is_required_type(field_type):
                    required.append(field_name)

            schema = {"type": "object", "properties": properties}
            if required:
                schema["required"] = required
            return schema

        return {"type": "object"}

    def _scalar_to_json_schema(self, scalar_name: str) -> Dict[str, Any]:
        """Convert GraphQL scalar to JSON Schema."""
        scalar_map = {
            "String": {"type": "string"},
            "Int": {"type": "integer"},
            "Float": {"type": "number"},
            "Boolean": {"type": "boolean"},
            "ID": {"type": "string"},
        }
        return scalar_map.get(scalar_name, {"type": "string"})

    def _is_required_type(self, gql_type: Dict[str, Any]) -> bool:
        """Check if GraphQL type is non-null (required)."""
        if gql_type.get("kind") == "NON_NULL":
            return True
        return False
