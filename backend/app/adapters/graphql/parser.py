import httpx
from typing import Dict, Any, List
from app.domain.models import ToolDefinition

class GraphQLParser:
    def __init__(self, tenant_id: str, connector_id: str):
        self.tenant_id = tenant_id
        self.connector_id = connector_id

    async def fetch_schema(self, url: str) -> Dict[str, Any]:
        query = """
        query IntrospectionQuery {
          __schema {
            queryType { name }
            mutationType { name }
            types {
              name
              kind
              description
              fields {
                name
                description
                args {
                  name
                  type { ...TypeRef }
                }
                type { ...TypeRef }
              }
              inputFields {
                name
                description
                type { ...TypeRef }
              }
              enumValues {
                name
                description
              }
            }
          }
        }
        fragment TypeRef on __Type {
          kind
          name
          ofType {
            kind
            name
            ofType {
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
        """
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json={"query": query})
            response.raise_for_status()
            return response.json().get("data", {}).get("__schema", {})

    def resolve_graphql_type(self, type_ref: Dict[str, Any], type_map: Dict[str, Any], seen: set = None) -> Dict[str, Any]:
        if seen is None:
            seen = set()

        kind = type_ref.get("kind")
        name = type_ref.get("name")

        if kind == "NON_NULL":
            of_type = self.resolve_graphql_type(type_ref.get("ofType", {}), type_map, seen)
            return of_type

        if kind == "LIST":
            of_type = self.resolve_graphql_type(type_ref.get("ofType", {}), type_map, seen)
            return {
                "type": "array",
                "items": of_type
            }

        if kind in ("SCALAR", "ENUM"):
            if name in ("Int", "Float"):
                return {"type": "number"}
            if name == "Boolean":
                return {"type": "boolean"}
            return {"type": "string"}

        if kind in ("OBJECT", "INPUT_OBJECT"):
            if name in seen:
                return {"type": "object", "description": f"Recursive reference to {name}"}
            
            seen.add(name)
            full_type = type_map.get(name, {})
            properties = {}
            
            # Fields for Output Objects, inputFields for Input Objects
            fields = full_type.get("fields") or full_type.get("inputFields") or []
            for field in fields:
                field_name = field["name"]
                field_type = self.resolve_graphql_type(field["type"], type_map, seen.copy())
                if field.get("description"):
                    field_type["description"] = field["description"]
                properties[field_name] = field_type
                
            seen.remove(name)
            return {
                "type": "object",
                "properties": properties
            }

        return {"type": "object"}

    def parse_schema(self, schema: Dict[str, Any], version: str = "1.0.0") -> List[ToolDefinition]:
        tools = []
        
        query_type_name = schema.get("queryType", {}).get("name") if schema.get("queryType") else None
        mutation_type_name = schema.get("mutationType", {}).get("name") if schema.get("mutationType") else None
        
        types = schema.get("types", [])
        type_map = {t["name"]: t for t in types if t.get("name")}
        
        for t in types:
            if t["name"] in [query_type_name, mutation_type_name] and t.get("fields"):
                risk_level = "read" if t["name"] == query_type_name else "write"
                
                for field in t["fields"]:
                    name = field["name"]
                    description = field.get("description") or f"GraphQL {t['name']} {name}"
                    
                    input_schema = {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                    
                    for arg in field.get("args", []):
                        arg_name = arg["name"]
                        arg_type_ref = arg["type"]
                        resolved_type = self.resolve_graphql_type(arg_type_ref, type_map)
                        input_schema["properties"][arg_name] = resolved_type
                        if arg_type_ref.get("kind") == "NON_NULL":
                            input_schema["required"].append(arg_name)
                    
                    output_type = self.resolve_graphql_type(field["type"], type_map)
                    output_schema = {
                        "type": "object",
                        "properties": {
                            "data": output_type
                        }
                    }

                    tool = ToolDefinition(
                        tenant_id=self.tenant_id,
                        connector_id=self.connector_id,
                        version=version,
                        source_type="graphql",
                        name=name,
                        description=description,
                        input_schema=input_schema,
                        output_schema=output_schema,
                        risk_level=risk_level,
                        side_effecting=(risk_level == "write"),
                        idempotent=(risk_level == "read"),
                        required_scopes=[],
                        tags=["graphql"],
                        auth_mode="api_key",
                        timeout_ms=5000,
                        retry_policy={},
                        rate_limit_policy={},
                        backend_target={
                            "operation": name,
                            "type": "query" if risk_level == "read" else "mutation"
                        },
                        enabled=True
                    )
                    tools.append(tool)
        
        return tools
