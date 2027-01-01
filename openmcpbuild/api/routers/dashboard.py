"""Credential-free workspace summary for navigation and dashboard views."""
from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from openmcpbuild.database import get_db
from openmcpbuild.models import Connector, ToolDefinition, MCPServer, MCPTool, Tenant
from .connectors import get_default_tenant
from .mcp_runtime import list_running_servers

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/")
async def summary(tenant: Tenant = Depends(get_default_tenant), db: AsyncSession = Depends(get_db)):
    connector_rows = (await db.execute(
        select(Connector.id, Connector.name, Connector.source_type, Connector.created_at,
               func.count(ToolDefinition.id).label("tool_count"))
        .outerjoin(ToolDefinition, ToolDefinition.connector_id == Connector.id)
        .where(Connector.tenant_id == tenant.id)
        .group_by(Connector.id, Connector.name, Connector.source_type, Connector.created_at)
        .order_by(Connector.created_at.desc(), Connector.id)
    )).mappings().all()
    server_rows = (await db.execute(
        select(MCPServer.id, MCPServer.name, MCPServer.source_type, MCPServer.created_at,
               func.count(MCPTool.id).label("tool_count"))
        .outerjoin(MCPTool, MCPTool.mcp_server_id == MCPServer.id)
        .where(MCPServer.tenant_id == tenant.id)
        .group_by(MCPServer.id, MCPServer.name, MCPServer.source_type, MCPServer.created_at)
        .order_by(MCPServer.created_at.desc(), MCPServer.id)
    )).mappings().all()
    server_ids = {row["id"] for row in server_rows}
    runtime = (await list_running_servers())["running_servers"]
    running = {key: value for key, value in runtime.items() if key in server_ids}
    return {
        "counts": {"connectors": len(connector_rows),
                   "tools": sum(row["tool_count"] for row in connector_rows),
                   "servers": len(server_rows), "running": len(running)},
        "connectors": [dict(row) for row in connector_rows],
        "servers": [dict(row) for row in server_rows],
        "running_servers": running,
    }
