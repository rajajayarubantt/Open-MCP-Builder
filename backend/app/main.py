from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.routers import connectors, mcp_servers

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

# Set all CORS enabled origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(connectors.router, prefix=settings.API_V1_STR)
app.include_router(mcp_servers.router, prefix=settings.API_V1_STR)

from app.api.routers import mcp_server_runtime, playground
app.include_router(mcp_server_runtime.router, prefix=settings.API_V1_STR)
app.include_router(playground.router, prefix=settings.API_V1_STR)

@app.get("/health")
def health_check():
    return {"status": "ok"}
