"""Exercise an installed wheel from a temporary working directory, without Node.js."""
import asyncio
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
import zipfile

import httpx
import openmcpbuild
from mcp import ClientSession
from mcp.client.sse import sse_client


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


async def exercise_mcp(url):
    async with sse_client(url) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            tools = await session.list_tools()
            assert [tool.name for tool in tools.tools] == ["health"]
            result = await session.call_tool("health", {})
            assert not result.isError, result
            body = json.loads(result.content[0].text)
            assert body["status"] == 200, body
            assert body["data"]["database"] == "connected", body


def main():
    location = Path(openmcpbuild.__file__).resolve()
    assert "site-packages" in location.parts, f"Expected installed wheel, got {location}"
    print(f"Testing installed package: {location}", flush=True)
    with tempfile.TemporaryDirectory(prefix="openmcpbuild-smoke-", ignore_cleanup_errors=True) as directory:
        root = Path(directory)
        port = free_port()
        runtime_port = free_port()
        while runtime_port == port:
            runtime_port = free_port()
        base = f"http://127.0.0.1:{port}"
        env = dict(os.environ, DATABASE_URL=f"sqlite+aiosqlite:///{root / 'smoke.db'}",
                   HOST="127.0.0.1", PORT=str(port), MCP_RUNTIME_BASE_PORT=str(runtime_port),
                   MCP_RUNTIME_MAX_SERVERS="1", LITELLM_LOCAL_MODEL_COST_MAP="True")
        env.pop("PYTHONPATH", None)
        env.pop("FRONTEND_BUILD_PATH", None)
        for command in ("--help", "init", "migrate", "config"):
            subprocess.run([sys.executable, "-m", "openmcpbuild", command], cwd=root,
                           env=env, check=True, capture_output=True, timeout=30)
        server_id = None
        with (root / "server.log").open("w+") as log:
            process = subprocess.Popen([sys.executable, "-m", "openmcpbuild", "serve"],
                                       cwd=root, env=env, stdout=log, stderr=log)
            try:
                with httpx.Client(base_url=base, timeout=30) as client:
                    for _ in range(100):
                        if process.poll() is not None:
                            raise RuntimeError("API server exited during startup")
                        try:
                            if client.get("/health").status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        time.sleep(0.2)
                    else:
                        raise RuntimeError("API startup timed out")
                    for route in ("/", "/connectors/", "/mcp-servers/", "/playground/"):
                        response = client.get(route)
                        assert response.status_code == 200, (route, response.text)
                        assert "text/html" in response.headers["content-type"]
                    scripts = re.findall(r'src="([^"]+\.js[^\"]*)"', client.get("/").text)
                    assert scripts
                    assert client.get(scripts[0]).status_code == 200
                    assert client.get("/api/v1/missing").status_code == 404
                    response = client.post("/api/v1/mcp_servers/", json={
                        "name": "Smoke", "source_type": "rest",
                        "source_config": {"url": base, "enabled": True, "unused": None},
                        "tools": [
                            {"id": "smoke-health", "name": "health", "description": "Read health",
                             "input_schema": {"type": "object", "properties": {}},
                             "backend_target": {"method": "GET", "path": "/health"}},
                            {"id": "smoke-disabled", "name": "disabled", "enabled": False},
                        ],
                    })
                    response.raise_for_status()
                    server = response.json()
                    server_id = server["id"]
                    subprocess.run([sys.executable, "-m", "openmcpbuild", "export", server_id,
                                    "--output", str(root / "server.zip")], cwd=root, env=env,
                                   check=True, capture_output=True, timeout=30)
                    assert zipfile.is_zipfile(root / "server.zip")
                    response = client.post(f"/api/v1/mcp-runtime/{server_id}/run", json=server)
                    assert response.status_code == 200, response.text
                    asyncio.run(asyncio.wait_for(exercise_mcp(response.json()["sse_url"]), timeout=30))
                    assert client.post(f"/api/v1/mcp-runtime/{server_id}/stop").status_code == 200
                    assert client.get(f"/api/v1/mcp-runtime/{server_id}/status").json()["status"] == "stopped"
                    assert client.delete(f"/api/v1/mcp_servers/{server_id}").status_code == 200
                    server_id = None
                print("PASS: installed CLI, UI/assets, API, export, MCP initialize/list/call/stop", flush=True)
            except BaseException:
                log.flush()
                log.seek(0)
                print(log.read(), file=sys.stderr)
                raise
            finally:
                if server_id:
                    try:
                        httpx.post(f"{base}/api/v1/mcp-runtime/{server_id}/stop", timeout=5)
                    except httpx.HTTPError:
                        pass
                if os.name == "nt" and process.poll() is None:
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
                elif process.poll() is None:
                    process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    main()
