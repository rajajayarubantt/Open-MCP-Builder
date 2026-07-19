from sqlalchemy import create_engine, inspect
from typing import Dict, Any, List
from app.domain.models import ToolDefinition

class DatabaseParser:
    def __init__(self, tenant_id: str, connector_id: str):
        self.tenant_id = tenant_id
        self.connector_id = connector_id

    def parse_schema(self, connection_string: str, version: str = "1.0.0") -> List[ToolDefinition]:
        tools = []
        
        # SQLAlchemy inspector requires a synchronous connection. 
        # Convert async sqlite connection string to sync if provided.
        if connection_string.startswith("sqlite+aiosqlite:///"):
            connection_string = connection_string.replace("sqlite+aiosqlite:///", "sqlite:///")
            
        engine = create_engine(connection_string)
        inspector = inspect(engine)
        
        for table_name in inspector.get_table_names():
            tool = ToolDefinition(
                tenant_id=self.tenant_id,
                connector_id=self.connector_id,
                version=version,
                source_type="db",
                name=f"get_{table_name}",
                description=f"Query records from {table_name}",
                input_schema={
                    "type": "object",
                    "properties": {
                        "limit": {"type": "integer", "default": 100},
                        "offset": {"type": "integer", "default": 0},
                        "where": {"type": "object", "description": "Filter conditions"}
                    }
                },
                output_schema={
                    "type": "array",
                    "items": {
                        "type": "object",
                        "description": f"Record from {table_name}"
                    }
                },
                risk_level="read",
                side_effecting=False,
                idempotent=True,
                required_scopes=[],
                tags=["db"],
                auth_mode="api_key",
                timeout_ms=10000,
                retry_policy={},
                rate_limit_policy={},
                backend_target={
                    "table": table_name,
                    "operation": "select"
                },
                enabled=True
            )
            tools.append(tool)
            
        return tools
