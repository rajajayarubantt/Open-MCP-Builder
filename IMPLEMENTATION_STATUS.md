# OpenMCPBuild Implementation Status

Updated: 2027-01-01

## Current milestone

The single-package conversion has moved from scaffolding to installation and integration validation. The active package and command are **openmcpbuild**. The original `backend/` is retained as historical reference; new development belongs in `openmcpbuild/`.

## Implemented and regression-tested

- Lazy package imports: CLI help/version do not import the app, AI stack, or create database directories.
- SQLite initialization, nested directory creation, `~` expansion, WAL mode, and foreign keys on every connection.
- Repaired the missing Tenant/ToolDefinition relationship and discovery/model field mismatches.
- Connector CRUD and discovery persistence; corrected datetime responses and SQLAlchemy metadata serialization.
- All seven adapters have local discovery fixtures: OpenAPI, REST, GraphQL, gRPC, SOAP, database, and SDK. GraphQL introspection now handles dictionary responses and query-only schemas.
- Saved-server CRUD, tool listing, encrypted credential round trips, and ZIP generation.
- Persistent local Fernet key beside the database when ENCRYPTION_KEY is absent. Decryption failures are reported instead of silently replacing credentials with an empty object.
- CLI default startup, configured host/port, init, migrate alias, config, frontend build, and local database export. Export refuses to overwrite existing files.
- Next.js static export serving: each page's own index.html, _next assets, 404 responses, and filesystem boundary checks.
- One frontend build implementation shared by the CLI and script, including Windows npm.cmd support and validation of frontend/out.
- Frontend API client is no longer accidentally ignored by Git. Discovery errors are visible instead of being replaced by demo tools; saved source configuration is preserved.
- Development API proxy; obsolete experimental Next.js configuration removed.
- Release wheel build rejects missing frontend assets. Built assets ship in wheel and source archive; users do not need Node.js.
- Runtime scripts safely represent booleans/nulls/strings and use the configured API port. Startup waits for the child, respects port limits, excludes disabled tools, and cleans up processes/scripts on stop, delete, and app shutdown. Windows stop handles the venv launcher process tree.
- AI routes load LiteLLM only when needed and await its async completion API.

## Dependency findings

- Clean installation in `build/validation-venv` succeeded; `pip check` passed.
- LiteLLM 1.59.12 imports successfully and its async mocked completion passes. Live provider calls have not been tested.
- SQLAlchemy's asyncio extra installs greenlet successfully.
- MCP 2.4.1 installed under the old unconstrained dependency but removed the low-level Server.list_tools API used here. Runtime and exported requirements now constrain MCP to 1.x.
- Python is temporarily constrained to 3.11-3.12: the retained LiteLLM 1.59 series imports cgi, removed in Python 3.13. Validation was performed with Python 3.12.10 on Windows. Upgrade LiteLLM and validate newer Python before widening this range.
- The previous missing `openmcpbuild.models` report was not reproduced in the clean environment. No global Python installation was modified.

## Validation commands

Final results on 2027-01-01:

- **15 regression tests passed**, including local fixtures for all seven adapters and a mocked LiteLLM async response.
- **Frontend production build passed**, including TypeScript checking and static export of all four application pages.
- **Source archive and wheel built successfully**; wheel was built from the source archive.
- **Installed-wheel smoke passed outside the checkout**: CLI, UI pages/assets, API, export, and MCP initialize/list/call/stop using MCP 1.30.0 on a nondefault API port.
- **pip check passed** and **git diff --check passed**. LiteLLM still emits upstream deprecation warnings.
- No real AI provider, external protocol services, browser interaction acceptance, or PostgreSQL deployment was tested.

```powershell
build/validation-venv/Scripts/python -m pytest tests -q
python -m openmcpbuild build-frontend
python -m build
build/validation-venv/Scripts/python -m pip install --force-reinstall --no-deps dist/openmcpbuild-0.1.0-py3-none-any.whl
build/validation-venv/Scripts/python scripts/smoke_installed.py
build/validation-venv/Scripts/python -m pip check
```

The smoke script requires a wheel installation (not editable), runs from a temporary working directory on temporary local ports, and checks CLI commands, all UI pages, a JS asset, API status, ZIP export, and MCP initialize/list/call/stop. No provider credentials or external service calls are needed. Temporary test servers are stopped afterward.

## Next development priorities

1. **Standalone export execution parity.** ZIP structure and Python syntax are checked; running exported servers is not yet validated. Generated handlers do not yet cover all seven source types, preserve all structured settings, or consistently match adapter backend_target fields.
2. **Protocol execution parity.** Discovery tests are not proof of live tool execution. Database execution is absent; REST/OpenAPI URL, path parameter and body mapping need broader tests; gRPC reflection currently has an incomplete implementation. Validate SOAP, SDK, GraphQL and gRPC against real services.
3. **Policy enforcement and identity.** Access-control, client-auth, middleware, masking, retry and rate-limit settings exist in the UI/models but must not be described as fully enforced. The application still uses a default tenant and needs an authentication/deployment design before shared hosting.
4. **Schema/data migration.** `migrate` currently creates missing tables; it does not upgrade existing columns or import the legacy PostgreSQL database. Add versioned migrations and migration tests before changing persisted schemas.
5. **UI completion.** Dashboard counters are placeholders, broader UI error handling and runtime polling need attention, and browser interaction acceptance remains pending.
6. **Release hardening.** Add CI, validate Python 3.11 and other operating systems, modernize LiteLLM/Python support, validate PostgreSQL if retained, and decide publication targets. Nothing has been published.

## Scope notes

The default is SQLite with a prebuilt UI and MCP subprocesses. `.env` and environment variables configure the app. The conversion plan below is historical where it differs from this status. Do not use its old unchecked checklist as evidence that the package structure is missing.
