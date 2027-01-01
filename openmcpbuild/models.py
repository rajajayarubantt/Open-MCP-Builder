"""
SQLAlchemy models for OpenMCPBuild.

Combines the domain models from the original backend with
the migration schema for MCP servers and tools.
"""

import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import (
    Column,
    String,
    Boolean,
    Integer,
    JSON,
    ForeignKey,
    DateTime,
    Text,
    Index,
    func,
)
from sqlalchemy.orm import declarative_base, relationship, Mapped, mapped_column
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON

Base = declarative_base()


def generate_uuid() -> str:
    return str(uuid.uuid4())


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(50), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(255), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    connectors: Mapped[List["Connector"]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )
    mcp_servers: Mapped[List["MCPServer"]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )
    tool_definitions: Mapped[List["ToolDefinition"]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )


class Connector(Base):
    __tablename__ = "connectors"

    id: Mapped[str] = mapped_column(String(50), primary_key=True, default=generate_uuid)
    tenant_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))
    source_type: Mapped[str] = mapped_column(String(50))  # openapi, rest, graphql, grpc, soap, db, sdk
    source_config: Mapped[Dict[str, Any]] = mapped_column(JSON().with_variant(SQLiteJSON, "sqlite"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship(back_populates="connectors")
    tool_definitions: Mapped[List["ToolDefinition"]] = relationship(
        back_populates="connector", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_connectors_tenant_source", "tenant_id", "source_type"),
    )


class ToolDefinition(Base):
    __tablename__ = "tool_definitions"

    id: Mapped[str] = mapped_column(String(50), primary_key=True, default=generate_uuid)
    tenant_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    connector_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("connectors.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[str] = mapped_column(String(50), default="1.0.0")
    source_type: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    input_schema: Mapped[Dict[str, Any]] = mapped_column(JSON().with_variant(SQLiteJSON, "sqlite"))
    output_schema: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    risk_level: Mapped[str] = mapped_column(String(50), default="read")  # read, write, destructive, admin
    side_effecting: Mapped[bool] = mapped_column(Boolean, default=False)
    idempotent: Mapped[bool] = mapped_column(Boolean, default=True)
    required_scopes: Mapped[List[str]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), default=list
    )
    tags: Mapped[List[str]] = mapped_column(JSON().with_variant(SQLiteJSON, "sqlite"), default=list)
    auth_mode: Mapped[str] = mapped_column(String(50), default="api_key")
    timeout_ms: Mapped[int] = mapped_column(Integer, default=5000)
    retry_policy: Mapped[Dict[str, Any]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), default=dict
    )
    rate_limit_policy: Mapped[Dict[str, Any]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), default=dict
    )
    approval_policy: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    redaction_policy: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    backend_target: Mapped[Dict[str, Any]] = mapped_column(JSON().with_variant(SQLiteJSON, "sqlite"))
    transformation_rules: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship(back_populates="tool_definitions")
    connector: Mapped["Connector"] = relationship(back_populates="tool_definitions")

    __table_args__ = (
        Index("ix_tool_defs_connector_enabled", "connector_id", "enabled"),
    )


class MCPServer(Base):
    """MCP Server configuration - persisted to database."""

    __tablename__ = "mcp_servers"

    id: Mapped[str] = mapped_column(String(50), primary_key=True, default=generate_uuid)
    tenant_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))
    source_type: Mapped[str] = mapped_column(String(50))
    source_config: Mapped[Dict[str, Any]] = mapped_column(JSON().with_variant(SQLiteJSON, "sqlite"))
    auth_mode: Mapped[str] = mapped_column(String(50), default="none")
    auth_config: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    middlewares: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), default=list
    )
    access_control: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    client_auth: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    data_masking: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship(back_populates="mcp_servers")
    tools: Mapped[List["MCPTool"]] = relationship(
        back_populates="server", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_mcp_servers_tenant_created", "tenant_id", "created_at"),
    )


class MCPTool(Base):
    """MCP Tool definition - linked to an MCP Server."""

    __tablename__ = "mcp_tools"

    id: Mapped[str] = mapped_column(String(50), primary_key=True, default=generate_uuid)
    mcp_server_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("mcp_servers.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    input_schema: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    output_schema: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    risk_level: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    backend_target: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    required_scopes: Mapped[Optional[List[str]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    retry_policy: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    rate_limit_policy: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    middlewares: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), default=list
    )
    access_control: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(SQLiteJSON, "sqlite"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    server: Mapped["MCPServer"] = relationship(back_populates="tools")

    __table_args__ = (
        Index("ix_mcp_tools_server_enabled", "mcp_server_id", "enabled"),
    )
