from sqlalchemy import Column, String, Boolean, Integer, JSON, ForeignKey, DateTime
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func
import uuid

Base = declarative_base()

def generate_uuid():
    return str(uuid.uuid4())

class Tenant(Base):
    __tablename__ = "tenants"
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
class Connector(Base):
    __tablename__ = "connectors"
    id = Column(String, primary_key=True, default=generate_uuid)
    tenant_id = Column(String, ForeignKey("tenants.id"))
    name = Column(String)
    source_type = Column(String) # 'openapi', 'rest', 'graphql', etc.
    source_config = Column(JSON) # e.g. openapi spec url or json
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
class ToolDefinition(Base):
    __tablename__ = "tool_definitions"
    id = Column(String, primary_key=True, default=generate_uuid)
    tenant_id = Column(String, ForeignKey("tenants.id"))
    connector_id = Column(String, ForeignKey("connectors.id"))
    version = Column(String)
    source_type = Column(String)
    name = Column(String)
    description = Column(String)
    input_schema = Column(JSON)
    output_schema = Column(JSON, nullable=True)
    risk_level = Column(String) # 'read' | 'write' | 'destructive' | 'admin'
    side_effecting = Column(Boolean)
    idempotent = Column(Boolean)
    required_scopes = Column(JSON) # list of strings
    tags = Column(JSON) # list of strings
    auth_mode = Column(String)
    timeout_ms = Column(Integer)
    retry_policy = Column(JSON)
    rate_limit_policy = Column(JSON)
    approval_policy = Column(JSON, nullable=True)
    redaction_policy = Column(JSON, nullable=True)
    backend_target = Column(JSON)
    transformation_rules = Column(JSON, nullable=True)
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
