# OpenMCPBuilder

An enterprise-grade platform that converts existing systems (REST, OpenAPI, GraphQL, gRPC, SOAP, DB, SDK) into policy-aware, auth-safe MCP tools exposed through a unified control plane and playground UI.

## Features

- **Multi-protocol connectors** — OpenAPI, Manual REST, GraphQL, gRPC, SOAP, Database, SDK
- **MCP runtime** — Streamable HTTP transport with versioned endpoint publishing
- **Auth engine** — Inbound JWT/API-key auth + outbound credential resolution (API key, OAuth client credentials, bearer, basic)
- **Playground** — Browser-based tool testing with schema-driven forms, raw JSON mode, and trace inspection
- **Audit & observability** — Immutable execution records, trace spans, and policy decision logs
- **AI-assisted discovery** — LiteLLM-powered smart tool description and schema enrichment

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI, SQLAlchemy, PostgreSQL, Redis, Alembic |
| Frontend | Next.js 16 (App Router), TypeScript, shadcn/ui, Tailwind CSS |
| AI | LiteLLM (Azure OpenAI / any provider) |
| Crypto | Python `cryptography` (Fernet) |

## Project Structure

```
OpenMCPBuilder/
├── backend/
│   ├── app/
│   │   ├── adapters/       # Protocol parsers (openapi, rest, graphql, grpc, soap, db, sdk)
│   │   ├── api/routers/    # FastAPI route handlers
│   │   ├── core/           # Config, security
│   │   └── domain/         # SQLAlchemy models
│   ├── requirements.txt
│   ├── migrate.py
│   └── start.py
└── frontend/
    ├── src/
    │   ├── app/            # Next.js App Router pages
    │   ├── components/     # UI components
    │   └── lib/            # API clients, hooks, schemas
    └── package.json
```

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 20+
- PostgreSQL 15+

### Backend

```bash
cd backend

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your values

# Run database migrations
python migrate.py

# Start the API server
python start.py
```

The API will be available at `http://localhost:8000`.  
Interactive docs: `http://localhost:8000/docs`

### Frontend

```bash
cd frontend

npm install
npm run dev
```

The UI will be available at `http://localhost:3000`.

## Environment Variables

Copy `backend/.env.example` to `backend/.env` and fill in the required values.

| Variable | Description |
|---|---|
| `POSTGRESS_*` | PostgreSQL connection details |
| `ENCRYPTION_KEY` | Fernet key for encrypting stored credentials |
| `LITELLM_*` | LLM provider config for AI-assisted discovery |

Generate an encryption key:
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## API Overview

Base path: `/api/v1`

| Resource | Endpoints |
|---|---|
| Connectors | `GET/POST /connectors`, `GET/PUT/DELETE /connectors/{id}` |
| MCP Servers | `GET/POST /mcp-servers`, discovery & publish actions |
| Playground | `POST /playground/sessions`, invoke, trace, audit |
| MCP Runtime | Streamable HTTP transport for MCP clients |
| Health | `GET /health` |

## Public Test Endpoints (for development)

| Type | URL |
|---|---|
| GraphQL | `https://countries.trevorblades.com/` |
| SOAP | `http://www.dneonline.com/calculator.asmx?WSDL` |
| SDK | `math` (Python stdlib) |
| gRPC | `http://localhost:3000/hello.proto` |
| Manual REST | `http://localhost:3000/rest_template.json` |

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/my-feature`)
3. Commit your changes (`git commit -m 'Add my feature'`)
4. Push to the branch (`git push origin feature/my-feature`)
5. Open a Pull Request

## License

[MIT](LICENSE)
