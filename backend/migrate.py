import sys
import os

# Add backend directory to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.adapters.db.dbhandler import PostgresHandler

def migrate():
    db = PostgresHandler()
    
    print("Creating mcp_servers table...")
    db.execute_query("""
        CREATE TABLE IF NOT EXISTS mcp_servers (
            id VARCHAR(50) PRIMARY KEY,
            tenant_id VARCHAR(50) NOT NULL,
            name VARCHAR(255) NOT NULL,
            source_type VARCHAR(50) NOT NULL,
            source_config JSONB,
            auth_mode VARCHAR(50) DEFAULT 'none',
            auth_config JSONB,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        );
    """)
    
    print("Adding new columns to mcp_servers if they don't exist...")
    db.execute_query("ALTER TABLE mcp_servers ADD COLUMN IF NOT EXISTS auth_mode VARCHAR(50) DEFAULT 'none';")
    db.execute_query("ALTER TABLE mcp_servers ADD COLUMN IF NOT EXISTS auth_config JSONB;")
    
    print("Updating mcp_servers table...")
    db.execute_query("ALTER TABLE mcp_servers ADD COLUMN IF NOT EXISTS middlewares JSONB;")
    
    print("Updating mcp_tools table...")
    db.execute_query("""
        CREATE TABLE IF NOT EXISTS mcp_tools (
            id VARCHAR(50) PRIMARY KEY,
            mcp_server_id VARCHAR(50) REFERENCES mcp_servers(id) ON DELETE CASCADE,
            name VARCHAR(255) NOT NULL,
            description TEXT,
            input_schema JSONB,
            output_schema JSONB,
            risk_level VARCHAR(50),
            backend_target JSONB,
            required_scopes JSONB,
            retry_policy JSONB,
            rate_limit_policy JSONB,
            enabled BOOLEAN DEFAULT TRUE,
            middlewares JSONB,
            access_control JSONB,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        );
    """)
    db.execute_query("ALTER TABLE mcp_tools DROP COLUMN IF EXISTS auth_mode;")
    db.execute_query("ALTER TABLE mcp_tools ADD COLUMN IF NOT EXISTS middlewares JSONB;")
    db.execute_query("ALTER TABLE mcp_tools ADD COLUMN IF NOT EXISTS access_control JSONB;")
    db.execute_query("ALTER TABLE mcp_servers ADD COLUMN IF NOT EXISTS access_control JSONB;")
    db.execute_query("ALTER TABLE mcp_servers ADD COLUMN IF NOT EXISTS client_auth JSONB;")
    db.execute_query("ALTER TABLE mcp_servers ADD COLUMN IF NOT EXISTS data_masking JSONB;")
    
    print("Migration completed successfully.")
    db.close()

if __name__ == "__main__":
    migrate()
