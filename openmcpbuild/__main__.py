"""
CLI entry point for OpenMCPBuild.

Provides commands for serving, building, and managing the application.
"""

import os
import sys
import subprocess
from pathlib import Path
import click
from rich.console import Console
from rich.panel import Panel

console = Console()


@click.group(invoke_without_command=True)
@click.pass_context
@click.version_option(version="0.1.0", prog_name="openmcpbuild")
def main(ctx):
    """OpenMCPBuild - Unified MCP Server Builder with Web UI."""
    if ctx.invoked_subcommand is None:
        ctx.invoke(serve)


@main.command()
@click.option("--host", default=None, help="Host to bind to (defaults to HOST setting)")
@click.option("--port", default=None, type=int, help="Port to bind to (defaults to PORT setting)")
@click.option("--reload", is_flag=True, help="Enable auto-reload for development")
def serve(host: str, port: int, reload: bool):
    """Start the combined API + UI server."""
    from openmcpbuild.config import settings
    host = host or settings.HOST
    port = port if port is not None else settings.PORT
    os.environ["HOST"] = host
    os.environ["PORT"] = str(port)
    settings.HOST = host
    settings.PORT = port
    console.print(Panel.fit(
        f"[bold green]Starting OpenMCPBuild[/bold green]\n"
        f"Host: {host}\n"
        f"Port: {port}\n"
        f"Reload: {reload}",
        title="OpenMCPBuild Server",
        border_style="green",
    ))

    os.environ.setdefault("HOST", host)
    os.environ.setdefault("PORT", str(port))
    os.environ.setdefault("DEBUG", "true" if reload else "false")

    import uvicorn
    uvicorn.run(
        "openmcpbuild.main:app",
        host=host,
        port=port,
        reload=reload,
    )


@main.command()
def init():
    """Initialize the database (create tables)."""
    console.print("[yellow]Initializing database...[/yellow]")

    import asyncio
    from openmcpbuild.database import db_manager

    async def _init():
        try:
            await db_manager.init_db()
        finally:
            await db_manager.close()
        console.print("[green]Database initialized successfully![/green]")

    asyncio.run(_init())


@main.command()
@click.pass_context
def migrate(ctx):
    """Run database migrations (alias for init with SQLite)."""
    console.print("[yellow]Running migrations...[/yellow]")
    ctx.invoke(init)


@main.command()
@click.option("--project-root", type=click.Path(exists=True, file_okay=False, path_type=Path))
def build_frontend(project_root):
    """Build and copy the UI from a source checkout (requires Node.js)."""
    from openmcpbuild.frontend import build_frontend as build
    try:
        output = build(project_root)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        raise click.ClickException(str(exc)) from exc
    console.print(f"Frontend built: {output}")


@main.command()
@click.argument("server_id")
@click.option("--output", type=click.Path(dir_okay=False, path_type=Path), default=None)
def export(server_id: str, output: Path | None):
    """Export a saved MCP server from the local database as a ZIP."""
    import asyncio
    from fastapi import HTTPException
    from openmcpbuild.database import db_manager
    from openmcpbuild.api.routers.mcp_servers import export_mcp_server, get_default_tenant

    async def run():
        try:
            await db_manager.init_db()
            async with db_manager.session() as session:
                tenant = await get_default_tenant(session)
                response = await export_mcp_server(server_id, tenant, session)
                return b"".join([chunk async for chunk in response.body_iterator])
        finally:
            await db_manager.close()

    try:
        data = asyncio.run(run())
        destination = output or Path(f"{__import__('uuid').UUID(server_id)}_mcp.zip")
        with destination.open("xb") as stream:
            stream.write(data)
    except HTTPException as exc:
        raise click.ClickException(str(exc.detail)) from exc
    except (OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
    console.print(f"Exported: {destination}")


@main.command()
def config():
    """Show current configuration."""
    from openmcpbuild.config import settings

    console.print(Panel.fit(
        f"[bold]Project:[/bold] {settings.PROJECT_NAME}\n"
        f"[bold]API Prefix:[/bold] {settings.API_V1_STR}\n"
        f"[bold]Host:[/bold] {settings.HOST}\n"
        f"[bold]Port:[/bold] {settings.PORT}\n"
        f"[bold]Database:[/bold] {settings.DATABASE_URL}\n"
        f"[bold]Frontend Path:[/bold] {settings.FRONTEND_BUILD_PATH}\n"
        f"[bold]Encryption:[/bold] {'Configured' if settings.ENCRYPTION_KEY else 'Local key file (created when saving credentials)'}\n"
        f"[bold]LLM Model:[/bold] {settings.LITELLM_DEFAULT_MODEL}",
        title="OpenMCPBuild Configuration",
        border_style="cyan",
    ))


if __name__ == "__main__":
    main()
