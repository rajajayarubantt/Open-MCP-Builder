"""
Database adapter for OpenMCPBuild.

Introspects database schemas and generates tool definitions for tables.
"""

import re
from typing import Any, Dict, List, Optional
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine

from .base import BaseAdapter, ToolDefinitionData


class DatabaseAdapter(BaseAdapter):
    """Adapter for SQL databases."""

    def __init__(self, tenant_id: str, connector_id: str):
        super().__init__(tenant_id, connector_id)
        self._engine: Optional[Engine] = None

    async def discover(self, source_config: Dict[str, Any]) -> List[ToolDefinitionData]:
        """
        Discover tools from a database schema.

        Args:
            source_config: Must contain 'connection_string' (SQLAlchemy URL)

        Returns:
            List of tool definitions (one per table)
        """
        connection_string = source_config.get("connection_string")
        if not connection_string:
            raise ValueError("Database adapter requires 'connection_string' in source_config")

        # Convert async SQLite to sync for SQLAlchemy inspector
        if connection_string.startswith("sqlite+aiosqlite:///"):
            connection_string = connection_string.replace("sqlite+aiosqlite:///", "sqlite:///")

        engine = create_engine(connection_string)
        inspector = inspect(engine)

        tools = []
        for table_name in inspector.get_table_names():
            tool = self._create_table_tool(table_name, inspector)
            if tool:
                tools.append(tool)

        return tools

    async def test_connection(self, source_config: Dict[str, Any]) -> bool:
        """Test if the database is accessible."""
        connection_string = source_config.get("connection_string")
        if not connection_string:
            return False

        try:
            if connection_string.startswith("sqlite+aiosqlite:///"):
                connection_string = connection_string.replace("sqlite+aiosqlite:///", "sqlite:///")

            engine = create_engine(connection_string)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def _create_table_tool(
        self, table_name: str, inspector: inspect
    ) -> Optional[ToolDefinitionData]:
        """Create a tool definition for a database table."""
        try:
            columns = inspector.get_columns(table_name)
            pk_constraint = inspector.get_pk_constraint(table_name)
            pk_columns = pk_constraint.get("constrained_columns", [])

            # Build input schema for querying
            input_schema = self._build_query_input_schema(columns, pk_columns)

            # Build output schema
            output_schema = self._build_output_schema(columns)

            # Backend target
            backend_target = {
                "table": table_name,
                "operation": "select",
                "primary_keys": pk_columns,
            }

            return ToolDefinitionData(
                name=f"query_{table_name}",
                description=f"Query records from {table_name}",
                input_schema=input_schema,
                output_schema=output_schema,
                risk_level="read",
                backend_target=backend_target,
                tags=["database", "sql"],
                metadata={
                    "table_name": table_name,
                    "columns": [
                        {
                            "name": c["name"],
                            "type": str(c["type"]),
                            "nullable": c.get("nullable", True),
                            "primary_key": c["name"] in pk_columns,
                        }
                        for c in columns
                    ],
                },
            )
        except Exception as e:
            # Skip tables that can't be introspected
            return None

    def _build_query_input_schema(
        self, columns: List[Dict[str, Any]], pk_columns: List[str]
    ) -> Dict[str, Any]:
        """Build input schema for querying a table."""
        properties = {
            "limit": {"type": "integer", "default": 100, "minimum": 1, "maximum": 1000},
            "offset": {"type": "integer", "default": 0, "minimum": 0},
            "order_by": {"type": "string", "description": "Column to order by"},
            "order_dir": {"type": "string", "enum": ["asc", "desc"], "default": "asc"},
        }
        required = []

        # Add filter properties for each column
        where_properties = {}
        for col in columns:
            col_name = col["name"]
            col_type = str(col["type"]).lower()
            json_type = self._sql_type_to_json(col_type)

            where_properties[col_name] = {
                **json_type,
                "description": f"Filter by {col_name}",
            }

        if where_properties:
            properties["where"] = {
                "type": "object",
                "properties": where_properties,
                "description": "Filter conditions (AND logic)",
            }

        return {
            "type": "object",
            "properties": properties,
            "required": required,
        }

    def _build_output_schema(self, columns: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Build output schema for table records."""
        properties = {}
        for col in columns:
            col_name = col["name"]
            col_type = str(col["type"]).lower()
            properties[col_name] = self._sql_type_to_json(col_type)

        return {
            "type": "array",
            "items": {
                "type": "object",
                "properties": properties,
                "description": f"Record from table",
            },
        }

    def _sql_type_to_json(self, sql_type: str) -> Dict[str, Any]:
        """Map SQL type to JSON Schema type."""
        sql_type = sql_type.lower()

        if any(t in sql_type for t in ["int", "serial", "bigint", "smallint", "tinyint"]):
            return {"type": "integer"}
        if any(t in sql_type for t in ["float", "double", "decimal", "numeric", "real"]):
            return {"type": "number"}
        if any(t in sql_type for t in ["bool", "bit"]):
            return {"type": "boolean"}
        if any(t in sql_type for t in ["date", "time", "timestamp"]):
            return {"type": "string", "format": "date-time"}
        if any(t in sql_type for t in ["json", "jsonb"]):
            return {"type": "object"}
        if any(t in sql_type for t in ["uuid"]):
            return {"type": "string", "format": "uuid"}
        if any(t in sql_type for t in ["bytea", "blob", "binary", "varbinary"]):
            return {"type": "string", "format": "byte"}

        return {"type": "string"}