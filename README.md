<h1 align="center">OpenMCPBuild: turn the APIs you already have into MCP servers</h1>

<p align="center"><b>Point it at an API, a database or a Python module. Review the tools. Start an MCP server your AI can use.</b></p>

<p align="center">
  <img alt="Python 3.11 and 3.12" src="https://img.shields.io/badge/python-3.11%20%7C%203.12-3776ab">
  <img alt="MCP over SSE" src="https://img.shields.io/badge/MCP-SSE-536ce8">
  <img alt="Status: alpha" src="https://img.shields.io/badge/status-alpha-orange">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-green"></a>
  <a href="https://github.com/rajajayarubantt/Open-MCP-Builder/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/rajajayarubantt/Open-MCP-Builder?style=social"></a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/rajajayarubantt/Open-MCP-Builder/main/docs/assets/demo.gif" alt="OpenMCPBuild discovering five tools from an OpenAPI spec, testing one, saving an MCP server and starting it" width="100%">
</p>
<p align="center"><sub>Recorded from the real app against a small demo Bookstore API: from an OpenAPI URL to a running MCP server.</sub></p>

```bash
pip install openmcpbuild    # after the first PyPI release; until then, see "Install from source"
openmcpbuild serve          # then open http://localhost:8000
```

| | |
|---|---|
| **No server code to write** | Tools, input schemas and risk labels come from your source definition. |
| **One command** | The web UI ships inside the Python package. No Node.js to run it. |
| **Local by design** | Your servers are saved in a SQLite file on your machine. No database service to set up. |
| **Test before you trust** | Run any tool against the real source from the browser. |
| **Take it with you** | Export a saved server as a ZIP with Docker files. |

<table align="center">
  <tr>
    <td align="center"><h3>7</h3>source types</td>
    <td align="center"><h3>1</h3>command to start</td>
    <td align="center"><h3>4</h3>steps from source to server</td>
    <td align="center"><h3>0</h3>lines of MCP code</td>
  </tr>
</table>

Questions, answered below:

- [How do I get started?](#how-do-i-get-started)
- [What happens when my AI calls a tool?](#what-happens-when-my-ai-calls-a-tool)
- [Which sources can I connect?](#which-sources-can-i-connect)
- [How do I connect my MCP client?](#how-do-i-connect-my-mcp-client)
- [Is my data safe?](#is-my-data-safe)
- [What does not work yet?](#what-does-not-work-yet)

## How do I get started?

<p align="center">
  <img src="https://raw.githubusercontent.com/rajajayarubantt/Open-MCP-Builder/main/docs/assets/quickstart.svg" alt="Terminal: install openmcpbuild, run openmcpbuild serve, then discover, test and serve tools" width="88%">
</p>

1. **Add a source.** In Connector Studio, choose a source type and give its URL or definition.
2. **Discover and review.** Search the tools, filter by risk, and disable the ones your AI should not have.
3. **Test.** Open a tool, enter JSON input and run it.
4. **Save and start.** Choose authentication, save the server, press **Start** and copy the endpoint.

<p align="center"><img src="https://raw.githubusercontent.com/rajajayarubantt/Open-MCP-Builder/main/docs/assets/studio-review.png" alt="Five discovered tools labelled read, write and destructive" width="92%"></p>
<p align="center"><sub>Every discovered tool is labelled read, write or destructive before you save.</sub></p>

<p align="center"><img src="https://raw.githubusercontent.com/rajajayarubantt/Open-MCP-Builder/main/docs/assets/tool-test.png" alt="Testing a tool and seeing the JSON response" width="92%"></p>
<p align="center"><sub>A test sends a real request, so take care with tools that change data.</sub></p>

### Install from source

Needs Python 3.11 or 3.12, and Node.js to build the UI once.

```bash
git clone https://github.com/rajajayarubantt/Open-MCP-Builder.git
cd Open-MCP-Builder
pip install -e .
openmcpbuild build-frontend
openmcpbuild serve --host 127.0.0.1
```

## What happens when my AI calls a tool?

```mermaid
sequenceDiagram
    autonumber
    participant C as MCP client
    participant S as Your MCP server<br/>(port 9000+)
    participant A as OpenMCPBuild<br/>(port 8000)
    participant B as Your API or database
    C->>S: list tools (SSE)
    S-->>C: enabled tools and schemas
    C->>S: call a tool with arguments
    S->>A: execute through the source adapter
    A->>B: real request, with your credentials
    B-->>A: response
    A-->>S: result
    S-->>C: result as text
```

<p align="center"><sub>Each saved server runs as its own process. OpenMCPBuild needs to stay running.</sub></p>

<p align="center"><img src="https://raw.githubusercontent.com/rajajayarubantt/Open-MCP-Builder/main/docs/assets/server-running.png" alt="A running server with its SSE endpoint" width="92%"></p>
<p align="center"><sub>A running server and the endpoint you give your client.</sub></p>

## Which sources can I connect?

| Source | What it reads | Configuration |
|---|---|---|
| **OpenAPI** | OpenAPI 3.x specifications | `url` or `spec` |
| **REST** | Your own endpoint template | `template` or `url` |
| **GraphQL** | Schema introspection | `url`, optional `headers` |
| **gRPC** | `.proto` files or server reflection | `proto_url`, `proto_content` or `url` |
| **SOAP** | WSDL documents | `url` or `wsdl_content` |
| **Database** | SQL tables | `connection_string` |
| **Python SDK** | Functions in a module | `module` or `module_path` |

## How do I connect my MCP client?

Start a server and copy its endpoint. Any client that supports the **SSE** transport can use it. With the Python MCP library:

```python
import asyncio
from mcp import ClientSession
from mcp.client.sse import sse_client

async def main():
    async with sse_client("http://localhost:9000/sse") as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            tools = await session.list_tools()
            print([tool.name for tool in tools.tools])

asyncio.run(main())
```

To chat with a server in the browser, open **Playground**. It needs an LLM key (see [Configuration](#configuration)).

## What else is in the app?

<p align="center"><img src="https://raw.githubusercontent.com/rajajayarubantt/Open-MCP-Builder/main/docs/assets/dashboard.png" alt="Dashboard showing connectors, tools, servers and running servers" width="92%"></p>
<p align="center"><sub>A dashboard with live counts, light and dark themes, and a command palette on Ctrl/⌘ + K.</sub></p>

## Commands

| Command | What it does |
|---|---|
| `openmcpbuild serve [--host] [--port] [--reload]` | Start the API and web UI |
| `openmcpbuild init` | Create the database |
| `openmcpbuild migrate` | Create missing tables (not a versioned migration) |
| `openmcpbuild config` | Show the current configuration |
| `openmcpbuild export SERVER_ID --output server.zip` | Export a saved server |
| `openmcpbuild build-frontend` | Rebuild the UI from a source checkout |

## Configuration

Everything is optional. Put settings in a `.env` file in the folder you run from ([.env.example](.env.example) lists them).

| Setting | Default | Purpose |
|---|---|---|
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Where the app listens |
| `DATABASE_URL` | `~/.openmcpbuild/openmcpbuild.db` | SQLite database |
| `ENCRYPTION_KEY` | generated key file | Encrypts saved authentication settings |
| `LITELLM_API_KEY` | none | LLM key for Playground and AI enrichment |
| `LITELLM_DEFAULT_MODEL` | `gpt-4o-mini` | Model to use |
| `MCP_RUNTIME_BASE_PORT` | `9000` | First port for running servers |

API documentation is at `/docs` and `/redoc` while the app is running.

## Is my data safe?

- **The app has no login.** By default it listens on all network interfaces. Run `openmcpbuild serve --host 127.0.0.1` unless you mean to share it.
- **Authentication settings are encrypted** in the database. Back up `encryption.key` with the database.
- **Source configuration is not encrypted**, including database connection strings and any headers you put there.
- **Tool tests and Playground send real requests** to your source. Playground also sends your messages and tool results to your LLM provider.

## What does not work yet?

- Access control, masking, rate limit, retry and middleware settings are saved but **not enforced**.
- OAuth 2.0 and pre-call login depend on adapter support.
- Exported ZIPs are not yet validated for every source type.
- OpenAPI tool names come from each operation's `summary`, so they can contain spaces. Some AI clients reject such names.
- Only the SSE transport is provided.
- Python 3.13 is not supported.

## More

| | |
|---|---|
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development setup and tests |
| [RELEASING.md](RELEASING.md) | Publishing a release to PyPI |
| [Issues](https://github.com/rajajayarubantt/Open-MCP-Builder/issues) | Bugs and ideas |

If OpenMCPBuild saves you from writing an MCP server by hand, a ⭐ helps other people find it.

Released under the [MIT license](LICENSE).
