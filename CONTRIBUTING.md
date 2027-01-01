# Contributing

## Setup

You need Python 3.11 or 3.12 and Node.js.

```bash
git clone https://github.com/rajajayarubantt/Open-MCP-Builder.git
cd Open-MCP-Builder
pip install -e ".[dev]"
npm ci --prefix frontend
openmcpbuild build-frontend
```

Run two terminals:

```bash
openmcpbuild serve --reload --host 127.0.0.1   # API on port 8000
npm run dev --prefix frontend                  # UI on port 3000
```

The frontend is Next.js 16, React 19 and Tailwind CSS. The dev server proxies `/api/v1` to `http://127.0.0.1:8000`; set `OPENMCPBUILD_API_ORIGIN` to use another backend.

## Layout

| Path | Contents |
|---|---|
| `openmcpbuild/adapters/` | One adapter for each source type |
| `openmcpbuild/api/routers/` | REST API and MCP runtime |
| `frontend/src/` | Web UI |
| `scripts/` | UI build and installed-package smoke test |
| `tests/` | Python tests |

## Checks

```bash
pytest
npm run build --prefix frontend
npm run lint --prefix frontend
```

## Pull requests

Fork the repository, create a branch, make your change, run the checks and open a pull request.
