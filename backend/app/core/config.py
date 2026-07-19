from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "OpenMCPBuilder"
    API_V1_STR: str = "/api/v1"

    HOST: str = "localhost"
    PORT: int = 8000
    
    # Postgres Settings
    POSTGRESS_HOST: str = "localhost"
    POSTGRESS_PORT: str = "5432"
    POSTGRESS_DB: str = "openmcp"
    POSTGRESS_USER: str = "postgres"
    POSTGRESS_PASSWORD: str = "postgres"
    POSTGRESS_SCHEMA: str = "public"
    
    ENCRYPTION_KEY: str = "1gNV-dauQUO3XrArIGgbOPQocaZjy1WEfDHEeu52RTE="
    LITELLM_DEFAULT_MODEL: str = "azure/gpt-4.1"
    LITELLM_API_BASE: str = ""
    LITELLM_API_KEY: str = ""
    LITELLM_API_VERSION: str = ""

    class Config:
        case_sensitive = True
        env_file = ".env"

settings = Settings()
