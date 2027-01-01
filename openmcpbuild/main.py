"""
Main FastAPI application for OpenMCPBuild.

Serves both the REST API and the built React frontend.
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from .config import settings
from .database import init_database, close_database, db_manager
from .api.routers import connectors, mcp_servers, mcp_runtime, playground, dashboard


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    await init_database()
    try:
        yield
    finally:
        await mcp_runtime.stop_all_servers()
        await close_database()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.PROJECT_NAME,
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        lifespan=lifespan,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include API routers
    app.include_router(connectors.router, prefix=settings.API_V1_STR)
    app.include_router(mcp_servers.router, prefix=settings.API_V1_STR)
    app.include_router(mcp_runtime.router, prefix=settings.API_V1_STR)
    app.include_router(playground.router, prefix=settings.API_V1_STR)
    app.include_router(dashboard.router, prefix=settings.API_V1_STR)

    # Health check
    @app.get("/health")
    async def health_check():
        db_ok = await db_manager.check_connection()
        return {
            "status": "ok" if db_ok else "degraded",
            "database": "connected" if db_ok else "disconnected",
        }

    # Serve static frontend files
    frontend_path = Path(settings.FRONTEND_BUILD_PATH).resolve()

    if (frontend_path / "index.html").is_file():
        # Next.js exports an index.html for each route, plus _next assets.
        @app.get("/{full_path:path}")
        async def serve_frontend(full_path: str):
            # Don't serve frontend for API routes
            api_prefix = settings.API_V1_STR.strip("/")
            if full_path == api_prefix or full_path.startswith(api_prefix + "/"):
                raise HTTPException(status_code=404, detail="Not found")

            # Check if file exists
            file_path = (frontend_path / full_path).resolve()
            if not file_path.is_relative_to(frontend_path):
                raise HTTPException(status_code=404, detail="Not found")
            if file_path.is_dir():
                file_path = (file_path / "index.html").resolve()
            if file_path.is_relative_to(frontend_path) and file_path.is_file():
                return FileResponse(file_path)
            raise HTTPException(status_code=404, detail="Not found")

    else:
        @app.get("/")
        async def root():
            return {
                "message": "OpenMCPBuild API",
                "docs": "/docs",
                "frontend": "Not built. Run 'openmcpbuild build-frontend' to build the UI.",
            }

    return app


# Create app instance for uvicorn
app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "openmcpbuild.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
