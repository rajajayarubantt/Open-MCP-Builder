"""Regression coverage for the single-package conversion."""
import io
import zipfile

import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient
from sqlalchemy import text

from openmcpbuild.__main__ import main
from openmcpbuild.config import Settings, settings
from openmcpbuild.database import DatabaseManager, db_manager
from openmcpbuild.main import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db_manager, "database_url", f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(settings, "DATABASE_URL", db_manager.database_url)
    monkeypatch.setattr(settings, "ENCRYPTION_KEY", "")
    frontend = tmp_path / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text("dashboard")
    (frontend / "connectors").mkdir()
    (frontend / "connectors" / "index.html").write_text("connector page")
    (frontend / "_next").mkdir()
    (frontend / "_next" / "test.js").write_text("export {};")
    (tmp_path / "secret.txt").write_text("outside frontend")
    monkeypatch.setattr(settings, "FRONTEND_BUILD_PATH", str(frontend))
    with TestClient(create_app()) as client:
        yield client


def test_static_routes_and_boundaries(client):
    assert client.get("/health").json()["database"] == "connected"
    assert client.get("/").text == "dashboard"
    assert client.get("/connectors").text == "connector page"
    assert client.get("/connectors/").text == "connector page"
    assert client.get("/_next/test.js").status_code == 200
    for path in ("/api/v1/missing", "/missing", "/_next/missing.js", "/%2e%2e%5csecret.txt"):
        assert client.get(path).status_code == 404


def test_discovery_and_server_round_trip(client):
    response = client.post("/api/v1/connectors/", json={
        "name": "Example", "source_type": "rest", "source_config": {
            "template": {"base_url": "https://example.invalid", "endpoints": [
                {"name": "list_items", "method": "GET", "path": "/items", "tags": ["items"]}
            ]}
        }
    })
    assert response.status_code == 201, response.text
    connector = response.json()
    assert client.get("/api/v1/connectors/").json()[0]["id"] == connector["id"]
    response = client.post(f"/api/v1/connectors/{connector['id']}/discover", json={})
    assert response.status_code == 200, response.text
    assert response.json()["tools_discovered"] == 1
    tools = client.get(f"/api/v1/connectors/{connector['id']}/tools").json()
    assert tools[0]["tags"] == ["items"]
    response = client.post("/api/v1/mcp_servers/", json={
        "name": "Example", "source_type": "rest", "source_config": {}, "tools": tools,
        "auth_mode": "bearer", "auth_config": {"token": "test-only"},
    })
    assert response.status_code == 201, response.text
    server_id = response.json()["id"]
    assert response.json()["auth_config"] == {"token": "test-only"}
    assert client.get(f"/api/v1/mcp_servers/{server_id}").json()["auth_config"] == {"token": "test-only"}
    assert client.get(f"/api/v1/mcp_servers/{server_id}").json()["tools"][0]["name"] == "list_items"
    response = client.get(f"/api/v1/mcp_servers/{server_id}/export")
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert "src/main.py" in archive.namelist()
        for name in archive.namelist():
            if name.endswith(".py"):
                compile(archive.read(name), name, "exec")
    assert client.delete(f"/api/v1/mcp_servers/{server_id}").status_code == 200
    assert client.get(f"/api/v1/mcp_servers/{server_id}").status_code == 404
    assert client.delete(f"/api/v1/connectors/{connector['id']}").status_code == 200


@pytest.mark.asyncio
async def test_sqlite_nested_directory_and_foreign_keys(tmp_path):
    manager = DatabaseManager(f"sqlite+aiosqlite:///{tmp_path / 'nested' / 'db.sqlite'}")
    try:
        await manager.init_db()
        async with manager.engine.connect() as first, manager.engine.connect() as second:
            for connection in (first, second):
                assert (await connection.execute(text("PRAGMA foreign_keys"))).scalar() == 1
    finally:
        await manager.close()


def test_cli_init_migrate_and_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(db_manager, "database_url", f"sqlite+aiosqlite:///{tmp_path / 'cli.db'}")
    runner = CliRunner()
    for command in ("--help", "--version", "init", "migrate", "config"):
        result = runner.invoke(main, [command])
        assert result.exit_code == 0, (result.output, result.exception)
    assert (tmp_path / "cli.db").exists()
    configured = Settings(DATABASE_URL="sqlite+aiosqlite:///~/.openmcpbuild/test.db", _env_file=None)
    assert "~" not in configured.DATABASE_URL


def test_cli_default_and_environment_host(monkeypatch):
    import uvicorn
    calls = []
    monkeypatch.setattr(uvicorn, "run", lambda *args, **kwargs: calls.append(kwargs))
    monkeypatch.setattr(settings, "HOST", "127.0.0.1")
    monkeypatch.setattr(settings, "PORT", 8123)
    monkeypatch.setenv("HOST", "127.0.0.1")
    monkeypatch.setenv("PORT", "8123")
    result = CliRunner().invoke(main, [])
    assert result.exit_code == 0, result.output
    assert calls[0]["host"] == "127.0.0.1"
    assert calls[0]["port"] == 8123


def test_cli_export(tmp_path, monkeypatch):
    import asyncio
    from openmcpbuild.models import Tenant, MCPServer
    monkeypatch.setattr(db_manager, "database_url", f"sqlite+aiosqlite:///{tmp_path / 'export.db'}")

    async def seed():
        try:
            await db_manager.init_db()
            async with db_manager.session() as session:
                tenant = Tenant(name="default")
                session.add(tenant)
                await session.flush()
                server = MCPServer(tenant_id=tenant.id, name="Example", source_type="rest", source_config={})
                session.add(server)
                await session.flush()
                return server.id
        finally:
            await db_manager.close()

    server_id = asyncio.run(seed())
    output = tmp_path / "export.zip"
    runner = CliRunner()
    result = runner.invoke(main, ["export", server_id, "--output", str(output)])
    assert result.exit_code == 0, (result.output, result.exception)
    assert zipfile.is_zipfile(output)
    original = output.read_bytes()
    result = runner.invoke(main, ["export", server_id, "--output", str(output)])
    assert result.exit_code != 0
    assert output.read_bytes() == original
    assert runner.invoke(main, ["export", "missing"]).exit_code != 0


def test_persistent_credentials(tmp_path, monkeypatch):
    from openmcpbuild.api.routers.mcp_servers import encrypt_dict, decrypt_dict
    from fastapi import HTTPException
    from cryptography.fernet import Fernet
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'credentials.db'}")
    monkeypatch.setattr(settings, "ENCRYPTION_KEY", "")
    encrypted = encrypt_dict({"token": "test-only"})
    assert decrypt_dict(encrypted) == {"token": "test-only"}
    monkeypatch.setattr(settings, "ENCRYPTION_KEY", Fernet.generate_key().decode())
    with pytest.raises(HTTPException):
        decrypt_dict(encrypted)
