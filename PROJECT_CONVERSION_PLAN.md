> **Development checkpoint ? 2027-01-01**
>
> This is the original proposal, retained for context. The active implementation is named
> `openmcpbuild`, uses SQLite by default, ships prebuilt Next.js assets, and runs MCP servers
> as subprocesses. Node.js is needed only to build from a checkout. The current verified
> work, dependency constraints, and remaining priorities are in [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).
>
> Phases 1-4 are substantially implemented, including CLI export and a shared frontend build
> helper. Phase 5 is in progress: local regression tests, packaging checks, and installed-wheel
> smoke validation are provided. PostgreSQL migration, standalone export execution parity,
> production policy enforcement, and publishing remain unfinished. The `migrate` command
> is table initialization, not an Alembic migration runner.
>
> The historical references to `next export`, an SPA index fallback, `openmcpbuilder`,
> and the unanswered approval questions below are superseded by the implementation above.

# OpenMCPBuilder - Single Pip Package Conversion Plan

## Project Overview

**Current Architecture:**
- **Backend**: FastAPI + PostgreSQL (Python) - Port 8000
- **Frontend**: Next.js 16 + React 19 + Tailwind CSS (TypeScript) - Port 3000
- **Communication**: Frontend calls backend via `http://localhost:8000/api/v1/`

**Target Architecture:**
- **Single pip installable package**: `openmcpbuilder`
- **Combined server**: FastAPI serves both API and built React frontend (static files)
- **Single process**: `python -m openmcpbuilder` starts everything on one port
- **No Node.js/npm required for end users**

---

## Current Project Structure Analysis

### Backend (FastAPI)
```
backend/
├── app/
│   ├── main.py                    # FastAPI app entry point
│   ├── core/
│   │   └── config.py              # Settings (Pydantic)
│   ├── domain/
│   │   └── models.py              # SQLAlchemy models
│   ├── api/
│   │   └── routers/
│   │       ├── connectors.py      # Connector management + discovery
│   │       ├── mcp_servers.py     # MCP server CRUD + export
│   │       ├── mcp_server_runtime.py  # Runtime server management
│   │       └── playground.py      # LLM chat playground
│   └── adapters/
│       ├── db/                    # Database parser
│       ├── openapi/               # OpenAPI parser
│       ├── graphql/               # GraphQL parser
│       ├── grpc/                  # gRPC parser
│       ├── soap/                  # SOAP parser
│       ├── rest/                  # REST parser
│       └── sdk/                   # Python SDK parser
├── migrate.py                     # Database migration
├── start.py                       # Uvicorn entry point
├── requirements.txt               # Python dependencies
└── .env.example                   # Environment variables template
```

### Frontend (Next.js)
```
frontend/
├── src/
│   ├── app/
│   │   ├── page.tsx               # Dashboard
│   │   ├── connectors/page.tsx    # Connector Studio (main UI)
│   │   ├── mcp-servers/page.tsx   # MCP Server management
│   │   └── playground/page.tsx    # Chat playground
│   ├── components/
│   │   └── ui/button.tsx          # UI components
│   └── lib/
│       └── utils.ts               # Utilities
├── package.json
├── next.config.ts
├── tsconfig.json
└── components.json
```

### Key Dependencies
**Backend (Python):**
- fastapi, uvicorn, pydantic, pydantic-settings
- sqlalchemy, psycopg2, asyncpg, alembic
- httpx, graphql-core, protobuf, grpcio-tools, zeep
- cryptography, litellm
- mcp (Model Context Protocol)

**Frontend (Node.js):**
- next 16.2.7, react 19.2.4
- @base-ui/react, lucide-react, class-variance-authority
- tailwindcss 4, clsx, tailwind-merge

---

## Conversion Strategy

### Phase 1: Project Restructuring

**New Package Structure:**
```
openmcpbuilder/
├── pyproject.toml                 # Modern Python packaging
├── setup.py                       # Legacy support
├── README.md
├── LICENSE
├── openmcpbuilder/
│   ├── __init__.py
│   ├── __main__.py                # CLI entry point
│   ├── config.py                  # Unified settings
│   ├── database.py                # DB initialization
│   ├── models.py                  # SQLAlchemy models
│   ├── main.py                    # FastAPI app factory
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── connectors.py
│   │   │   ├── mcp_servers.py
│   │   │   ├── mcp_runtime.py
│   │   │   └── playground.py
│   │   └── static/
│   │       └── frontend/          # Built React app (served statically)
│   ├── adapters/
│   │   ├── __init__.py
│   │   ├── db.py
│   │   ├── openapi.py
│   │   ├── graphql.py
│   │   ├── grpc.py
│   │   ├── soap.py
│   │   ├── rest.py
│   │   └── sdk.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── mcp_runner.py          # MCP server runtime
│   │   └── export.py              # ZIP export functionality
│   └── cli/
│       ├── __init__.py
│       └── commands.py            # CLI commands
├── frontend/                      # React source (for development)
│   ├── src/
│   ├── package.json
│   ├── next.config.js
│   └── tailwind.config.js
└── scripts/
    └── build_frontend.py          # Build script
```

### Phase 2: Frontend Integration

**Approach:**
1. Build Next.js frontend to static export (`next build && next export`)
2. Serve static files via FastAPI's `StaticFiles` mount
3. Configure SPA routing fallback to `index.html`
4. Update API base URLs in frontend from `http://localhost:8000` to relative `/api/v1`

**Frontend Build Changes:**
- Add `output: 'export'` to `next.config.js`
- Update all `fetch("http://localhost:8000/api/v1/...")` to `fetch("/api/v1/...")`
- Build outputs to `openmcpbuilder/api/static/frontend/`

### Phase 3: Database & Configuration

**Database:**
- Keep PostgreSQL for production
- Add SQLite fallback for zero-config local development
- Auto-migrate on startup

**Configuration:**
- Single `.env` file (or `pyproject.toml` config)
- Pydantic Settings for type-safe config
- Environment variable overrides

### Phase 4: CLI Entry Point

**Commands:**
```bash
openmcpbuilder              # Start combined server
openmcpbuilder serve        # Start server (explicit)
openmcpbuilder init         # Initialize database
openmcpbuilder migrate      # Run migrations
openmcpbuilder build-frontend  # Build React frontend
openmcpbuilder export <server_id>  # Export MCP server as ZIP
```

### Phase 5: Packaging & Distribution

**pyproject.toml:**
- Modern packaging with `build` backend
- Entry points for CLI
- Optional dependencies groups (dev, postgres, all)
- Include package data (built frontend)

---

## Detailed Implementation Plan

### Step 1: Create Package Structure & Configuration

**Files to create/modify:**
1. `pyproject.toml` - Package metadata, dependencies, entry points
2. `openmcpbuilder/__init__.py` - Version, exports
3. `openmcpbuilder/__main__.py` - CLI entry point
3. `openmcpbuilder/config.py` - Unified settings
4. `openmcpbuilder/database.py` - DB connection with SQLite fallback
5. `openmcpbuilder/models.py` - SQLAlchemy models (from backend/app/domain/models.py + migrate.py)
6. `openmcpbuilder/main.py` - FastAPI app with static file serving

### Step 2: Move Backend Code

**Move and refactor:**
1. `backend/app/core/config.py` → `openmcpbuilder/config.py` (enhanced)
2. `backend/app/domain/models.py` → `openmcpbuilder/models.py`
3. `backend/app/main.py` → `openmcpbuilder/main.py` (with static files)
4. `backend/app/api/routers/` → `openmcpbuilder/api/routers/`
5. `backend/app/adapters/` → `openmcpbuilder/adapters/`
6. `backend/migrate.py` logic → `openmcpbuilder/database.py` + CLI command

### Step 3: Frontend Build Integration

**Files to modify:**
1. `frontend/next.config.js` - Add `output: 'export'`, configure for static hosting
2. `frontend/src/app/connectors/page.tsx` - Change API URLs to relative
3. `frontend/src/app/mcp-servers/page.tsx` - Change API URLs to relative
4. `frontend/src/app/playground/page.tsx` - Change API URLs to relative
5. Create `scripts/build_frontend.py` - Build script

**Build process:**
```bash
cd frontend && npm run build  # Outputs to frontend/out/
cp -r frontend/out/* openmcpbuilder/api/static/frontend/
```

### Step 4: Create CLI

**`openmcpbuilder/cli/commands.py`:**
- `serve`: Start uvicorn with combined app
- `init`: Create database tables
- `migrate`: Run alembic migrations
- `build-frontend`: Build React app
- `export`: Export MCP server as ZIP

### Step 5: Testing & Validation

**Test scenarios:**
1. Fresh install: `pip install openmcpbuilder && openmcpbuilder`
2. Database initialization
3. Frontend loads and communicates with API
4. All features work: connectors, MCP servers, playground, export
5. Production deployment with PostgreSQL

---

## Migration Checklist

### Backend Changes
- [ ] Create `pyproject.toml` with all dependencies
- [ ] Restructure to `openmcpbuilder/` package
- [ ] Move config to unified `config.py`
- [ ] Move models to `models.py`
- [ ] Move API routers to `api/routers/`
- [ ] Move adapters to `adapters/`
- [ ] Create `database.py` with SQLite fallback
- [ ] Create `main.py` with static file serving
- [ ] Add CORS for development
- [ ] Create `services/mcp_runner.py` and `services/export.py`

### Frontend Changes
- [ ] Update `next.config.js` for static export
- [ ] Change all API calls to relative paths
- [ ] Build script to copy to `api/static/frontend/`
- [ ] Verify all pages work with combined server

### CLI & Packaging
- [ ] Create `__main__.py` entry point
- [ ] Create `cli/commands.py` with all commands
- [ ] Add entry points in `pyproject.toml`
- [ ] Test `pip install -e .` and `openmcpbuilder` command

### Documentation
- [ ] Update README with single-command install/run
- [ ] Document configuration options
- [ ] Document production deployment

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| Frontend build breaks | Test build in CI, pin Next.js version |
| Static file serving issues | Use FastAPI's StaticFiles with html=True |
| Database migration failures | Auto-migrate on startup, SQLite fallback |
| Port conflicts | Configurable port via env var |
| Large package size | Optional dependencies, exclude dev files |

---

## Timeline Estimate

| Phase | Duration |
|-------|----------|
| Phase 1: Package Structure | 2-3 hours |
| Phase 2: Backend Migration | 3-4 hours |
| Phase 3: Frontend Integration | 2-3 hours |
| Phase 4: CLI & Packaging | 2-3 hours |
| Phase 5: Testing & Polish | 2-3 hours |
| **Total** | **11-16 hours** |

---

## Questions for Approval

1. **Database**: Keep PostgreSQL as primary with SQLite fallback, or SQLite only for simplicity?
2. **Frontend Build**: Build at install time (requires Node.js) or ship pre-built assets?
3. **Process Management**: Single process (FastAPI + frontend) or keep MCP runtime as subprocesses?
4. **Configuration**: Single `.env` file or `pyproject.toml` + `.env`?
5. **Distribution**: PyPI package, GitHub releases, or both?

---

Please review this plan and let me know which options you prefer for the questions above. Once approved, I'll begin implementation.