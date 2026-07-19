from typing import Dict, Any, List
from app.domain.models import ToolDefinition

class RESTParser:
    def __init__(self, tenant_id: str, connector_id: str):
        self.tenant_id = tenant_id
        self.connector_id = connector_id

    def generate_from_template(self, template: Dict[str, Any], version: str = "1.0.0") -> List[ToolDefinition]:
        risk_level = "read" if template.get("method", "GET").upper() == "GET" else "write"
        
        input_schema = {
            "type": "object",
            "properties": {},
            "required": template.get("parameters", [])
        }
        
        for param in template.get("parameters", []):
            input_schema["properties"][param] = {"type": "string"}
            
        tool = ToolDefinition(
            tenant_id=self.tenant_id,
            connector_id=self.connector_id,
            version=version,
            source_type="rest",
            name=template.get("name", "manual_rest_tool"),
            description=template.get("description", ""),
            input_schema=input_schema,
            output_schema=template.get("response_schema", {}),
            risk_level=risk_level,
            side_effecting=(risk_level == "write"),
            idempotent=(risk_level == "read"),
            required_scopes=[],
            tags=["rest"],
            auth_mode="api_key",
            timeout_ms=5000,
            retry_policy={},
            rate_limit_policy={},
            backend_target={
                "method": template.get("method", "GET"),
                "path": template.get("path", "")
            },
            enabled=True
        )
        return [tool]
