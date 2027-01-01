"""
Unified configuration for OpenMCPBuild.

Single .env file configuration with Pydantic Settings.
Defaults to SQLite for zero-config local development.
"""

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
from sqlalchemy.engine import make_url
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    PROJECT_NAME: str = "OpenMCPBuild"
    API_V1_STR: str = "/api/v1"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = False

    # Database - SQLite only for zero-config
    # Defaults to ~/.openmcpbuild/openmcpbuild.db
    DATABASE_URL: str = Field(
        default_factory=lambda: f"sqlite+aiosqlite:///{Path.home() / '.openmcpbuild' / 'openmcpbuild.db'}",
        description="SQLAlchemy database URL (SQLite only)",
    )

    # Security - Encryption key for sensitive data
    # Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    ENCRYPTION_KEY: str = Field(
        default="",
        description="Fernet encryption key for auth configs",
    )

    # LiteLLM / AI Smart Discovery
    LITELLM_DEFAULT_MODEL: str = "gpt-4o-mini"
    LITELLM_API_BASE: Optional[str] = None
    LITELLM_API_KEY: Optional[str] = None
    LITELLM_API_VERSION: Optional[str] = None

    # Frontend
    FRONTEND_BUILD_PATH: str = Field(
        default_factory=lambda: str(Path(__file__).parent / "api" / "static" / "frontend"),
        description="Path to built frontend static files",
    )

    # Runtime
    MCP_RUNTIME_BASE_PORT: int = 9000
    MCP_RUNTIME_MAX_SERVERS: int = 50

    @field_validator("DATABASE_URL")
    @classmethod
    def expand_database_path(cls, value: str) -> str:
        url = make_url(value)
        if url.get_backend_name() == "sqlite" and url.database:
            url = url.set(database=str(Path(url.database).expanduser()))
        return url.render_as_string(hide_password=False)

    @property
    def database_path(self) -> Path:
        """Extract filesystem path from SQLite URL."""
        if self.DATABASE_URL.startswith("sqlite"):
            # sqlite+aiosqlite:///path/to/db
            path_str = make_url(self.DATABASE_URL).database or ":memory:"
            return Path(path_str)
        return Path.home() / ".openmcpbuild" / "openmcpbuild.db"

    def ensure_database_dir(self) -> None:
        """Create database directory if it doesn't exist."""
        db_dir = self.database_path.parent
        db_dir.mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()

