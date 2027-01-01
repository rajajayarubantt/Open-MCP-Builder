# OpenMCPBuild

**Unified MCP Server Builder with Web UI** - A single pip-installable package for building, managing, and deploying Model Context Protocol (MCP) servers from enterprise APIs.

## Features

- **Single Command Install & Run**: `pip install openmcpbuild && openmcpbuild`
- **Web-based UI**: Beautiful React interface for connector management and MCP server creation
- **Multi-Protocol Support**: OpenAPI, GraphQL, gRPC, SOAP, REST, Database, Python SDK
- **AI-Powered**: Auto-enrich tool descriptions using LLMs
- **Policy Configuration**: UI fields for access control, masking, rate limits, and retries; enforcement is still under development
- **Local Storage**: SQLite database, no external database service required
- **Export**: Generate ZIP packages with Docker files; standalone protocol execution is still being validated

## Quick Start

```bash
# Install
pip install openmcpbuild

# Run (serves both API and UI on port 8000)
openmcpbuild serve

# Or with auto-reload for development
openmcpbuild serve --reload
```

Then open http://localhost:8000 in your browser. The current supported Python range is 3.11-3.12. For an unpublished local build, install `dist/openmcpbuild-0.1.0-py3-none-any.whl`.

See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) for verified behavior and remaining work. This is a local development application; shared-hosting authentication and policy enforcement are unfinished.

## Commands

```bash
# Start the server
openmcpbuild serve [--host HOST] [--port PORT] [--reload]

# Initialize database
openmcpbuild init

# Build frontend for production
openmcpbuild build-frontend

# Show configuration
openmcpbuild config

# Export a saved MCP server without starting the API
openmcpbuild export SERVER_ID --output server.zip

# Initialize missing tables (not a versioned schema migration)
openmcpbuild migrate
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      openmcpbuild serve                      │
│  ┌──────────────────┐  ┌────────────────────────────────┐  │
│  │   FastAPI API    │  │     Static React Frontend      │  │
│  │  (Port 8000)     │  │     (Served by FastAPI)        │  │
│  │                  │  │                                │  │
│  │ • Connectors     │  │ • Connector Studio             │  │
│  │ • MCP Servers    │  │ • MCP Server Management        │  │
│  │ • Runtime        │  │ • Playground (Chat)            │  │
│  │ • Playground     │  │                                │  │
│  └────────┬─────────┘  └────────────────────────────────┘  │
│           │                                                 │
│           ▼                                                 │
│  ┌──────────────────┐  ┌────────────────────────────────┐  │
│  │   SQLite DB      │  │   MCP Runtime Servers          │  │
│  │   (File-based)   │  │   (Subprocesses on ports       │  │
│  │                  │  │    9000+)                       │  │
│  └──────────────────┘  └────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Supported Adapters

| Adapter | Description | Source Config |
|---------|-------------|---------------|
| **OpenAPI** | Parse OpenAPI 3.x specs | `url` or `spec` |
| **GraphQL** | Introspect GraphQL schemas | `url` + optional `headers` |
| **gRPC** | Parse .proto files or reflection | `proto_url`, `proto_content`, or `url` |
| **SOAP** | Parse WSDL definitions | `url` or `wsdl_content` |
| **REST** | Manual endpoint definitions | `template` or `url` |
| **Database** | Introspect SQL tables | `connection_string` |
| **SDK** | Inspect Python modules | `module` or `module_path` |

## Configuration

Create a `.env` file in your working directory:

```env
# Application
PROJECT_NAME=OpenMCPBuild
API_V1_STR=/api/v1
HOST=0.0.0.0
PORT=8000
DEBUG=false

# Database (SQLite only)
DATABASE_URL=sqlite+aiosqlite:///~/.openmcpbuild/openmcpbuild.db

# Security - Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
ENCRYPTION_KEY=

# LiteLLM / AI Smart Discovery
LITELLM_DEFAULT_MODEL=gpt-4o-mini
LITELLM_API_BASE=https://api.openai.com/v1
LITELLM_API_KEY=your-api-key
```

## Development

When `ENCRYPTION_KEY` is empty, a local `encryption.key` is created beside the SQLite database when credentials are first saved. Back up this key with the database. Credentials saved by the older implementation without a persistent key must be entered again.

### Prerequisites

- Python 3.11 or 3.12 (the pinned LiteLLM version uses cgi, removed in Python 3.13)
- Node.js compatible with the installed Next.js version (for frontend development only)

### Setup

```bash
# Clone and install backend
git clone <repo>
cd OpenMCPBuild
pip install -e ".[dev]"

# Install frontend dependencies
cd frontend
npm install

# Build frontend and copy assets into the Python package
cd ..
openmcpbuild build-frontend

# Run development servers (two terminals)
# Terminal 1: Backend with reload
openmcpbuild serve --reload

# Terminal 2: Frontend dev server
cd frontend && npm run dev
```

### Frontend Development

The frontend is a Next.js 16 + React 19 + Tailwind CSS application. The dev server proxies `/api/v1` to `http://127.0.0.1:8000`; set `OPENMCPBUILD_API_ORIGIN` when using another backend port. Production uses same-origin relative API URLs.

```bash
cd frontend
npm run dev        # Development server (port 3000)
npm run build      # Production build (static export)
npm run lint       # Run ESLint
```

## Project Structure

```
openmcpbuild/
├── pyproject.toml           # Package configuration
├── README.md
├── LICENSE
├── .env.example
├── openmcpbuild/
│   ├── __init__.py
│   ├── __main__.py          # CLI entry point
│   ├── config.py            # Settings management
│   ├── database.py          # DB session management
│   ├── models.py            # SQLAlchemy models
│   ├── main.py              # FastAPI app factory
│   ├── api/
│   │   ├── __init__.py
│   │   └── routers/
│   │       ├── connectors.py
│   │       ├── mcp_servers.py
│   │       ├── mcp_runtime.py
│   │       └── playground.py
│   ├── adapters/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── openapi.py
│   │   ├── graphql.py
│   │   ├── grpc.py
│   │   ├── soap.py
│   │   ├── rest.py
│   │   ├── db.py
│   │   └── sdk.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── mcp_runner.py
│   │   └── export.py
│   ├── cli/
│   │   └── commands.py
│   └── api/static/frontend/ # Built React app (included in package)
├── frontend/                # React source code
│   ├── src/
│   ├── package.json
│   ├── next.config.js
│   └── tsconfig.json
└── scripts/
    └── build_frontend.py
```

## Building a release

```bash
python -m pip install build
python scripts/build_frontend.py
python -m build
```

Build the frontend before packaging a source checkout. A wheel build fails if static assets are absent. The resulting wheel and source archive include the UI; installing them does not run npm. Verify an installed wheel from outside the checkout with `python scripts/smoke_installed.py` using the environment where the wheel was installed.

## Deployment examples

These examples require further authentication and policy hardening before shared production use.

### Docker

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY . .
RUN pip install --no-cache-dir .

EXPOSE 8000
CMD ["openmcpbuild", "serve"]
```

### Environment Variables

Set these in production:

```env
DATABASE_URL=sqlite+aiosqlite:///data/openmcpbuild.db
ENCRYPTION_KEY=your-production-fernet-key
LITELLM_API_KEY=your-production-llm-key
DEBUG=false
```

### Reverse Proxy (Nginx)

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 300s;
    }
}
```

## API Documentation

When running, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## MCP Client Configuration

Start a saved server from the MCP Servers page and use the returned SSE URL in a client that supports SSE connections. Runtime ports begin at `MCP_RUNTIME_BASE_PORT` (9000 by default). Client-specific configuration varies; the Python `mcp.client.sse` module is a library, not a standalone stdio bridge.

## License

MIT License - see LICENSE file for details.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests: `pytest`
5. Submit a PR

## Support

- Issues: GitHub Issues
- Discussions: GitHub Discussions