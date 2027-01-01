# Releasing OpenMCPBuild to PyPI

This guide takes a source checkout to a public `pip install openmcpbuild`. Commands are PowerShell, run from the repository root.

> **A PyPI release is permanent.** You can yank a version, but you can never upload the same version number again. Rehearse on TestPyPI first.

## 1. One-time preparation

### Fix these before the first public release

| Item | Where | Why |
|---|---|---|
| Replace the `@example.com` author email | `pyproject.toml` → `authors` | It is a placeholder and is shown publicly. Use a real address you are happy to publish, or remove `email`. |
| Default `HOST` to `127.0.0.1` | `openmcpbuild/config.py` | The current default, `0.0.0.0`, exposes the app to the local network, and it has no authentication. Users can still opt in with `--host 0.0.0.0`. |
| Use full URLs for images and links | `README.md` | Relative paths work on GitHub but not on the PyPI page. Use `https://raw.githubusercontent.com/rajajayarubantt/Open-MCP-Builder/main/docs/assets/...` for images and `https://github.com/rajajayarubantt/Open-MCP-Builder/blob/main/...` for files, after the assets are pushed. |
| Add project links | `pyproject.toml` | Gives users a route to the source and issue tracker. |

```toml
[project.urls]
Repository = "https://github.com/rajajayarubantt/Open-MCP-Builder"
Issues = "https://github.com/rajajayarubantt/Open-MCP-Builder/issues"
```

Also decide whether the old `backend/` folder should stay in the public repository. It is not included in the packages.

### Accounts and tools

1. Create accounts on [PyPI](https://pypi.org/account/register/) and [TestPyPI](https://test.pypi.org/account/register/). They are separate. Turn on two-factor authentication.
2. Check that the name is free: open `https://pypi.org/project/openmcpbuild/`. A "not found" page usually means it is. PyPI can still reject names that are too similar to existing ones.
3. Create an API token on each site (Account settings → API tokens). Never commit a token.
4. Install Python 3.11 or 3.12, Node.js (for building the UI), and the release tools:

```powershell
python -m venv build\release-venv
.\build\release-venv\Scripts\python.exe -m pip install --upgrade pip build twine
```

## 2. Prepare the release

### Set the version

Use the same number in all three places:

- `pyproject.toml` → `version`
- `openmcpbuild/__init__.py` → `__version__`
- `openmcpbuild/__main__.py` → `click.version_option(version=...)`

Use `0.1.0a1` or `0.1.0rc1` for pre-releases. `pip` skips them unless the user passes `--pre`.

### Test

```powershell
python -m pip install -e ".[dev]"
python -m pytest
```

## 3. Build

The UI must be built first. It ships inside the package, so users do not need Node.js.

```powershell
# Install exactly the locked frontend dependencies
npm ci --prefix frontend

# Build the UI into openmcpbuild/api/static/frontend
python scripts\build_frontend.py

# Remove old output so stale files are never uploaded
Remove-Item -Recurse -Force dist, build\lib, openmcpbuild.egg-info -ErrorAction SilentlyContinue

# Build the wheel and source archive, then check their metadata
.\build\release-venv\Scripts\python.exe -m build
.\build\release-venv\Scripts\python.exe -m twine check dist\*
```

`setup.py` stops the build if the UI files are missing.

## 4. Verify the wheel

Test the built wheel in a fresh environment, outside the source folder's imports.

```powershell
python -m venv build\verify-venv
.\build\verify-venv\Scripts\python.exe -m pip install (Get-Item dist\*.whl).FullName
.\build\verify-venv\Scripts\python.exe scripts\smoke_installed.py
```

Expected last line: `PASS: installed CLI, UI/assets, API, export, MCP initialize/list/call/stop`.

Then run `.\build\verify-venv\Scripts\openmcpbuild.exe serve`, open http://localhost:8000, and click through each page.

## 5. Rehearse on TestPyPI

```powershell
.\build\release-venv\Scripts\python.exe -m twine upload --repository testpypi dist\*
```

When asked for credentials, the username is `__token__` and the password is your TestPyPI token.

Install it back. Dependencies come from the real PyPI (through the local wheel), and only your package comes from TestPyPI, which avoids picking up look-alike packages there:

```powershell
python -m venv build\testpypi-venv
$py = ".\build\testpypi-venv\Scripts\python.exe"
& $py -m pip install (Get-Item dist\*.whl).FullName
& $py -m pip uninstall -y openmcpbuild
& $py -m pip install --index-url https://test.pypi.org/simple/ --no-deps openmcpbuild==0.1.0
& $py scripts\smoke_installed.py
```

Check the project page on TestPyPI too: README, license and links.

## 6. Publish

```powershell
.\build\release-venv\Scripts\python.exe -m twine upload dist\*
```

Use your PyPI token this time. Then tag the commit you built from:

```powershell
git tag v0.1.0
git push origin v0.1.0
```

Create a GitHub release for the tag and write short release notes. Confirm the public install in a new environment:

```powershell
pip install openmcpbuild
openmcpbuild serve
```

## 7. Optional: publish from GitHub Actions

After the first manual release, [Trusted Publishing](https://docs.pypi.org/trusted-publishers/) removes the need for stored tokens.

1. On PyPI, open the project → Publishing → add a GitHub publisher:
   - Owner: `rajajayarubantt`
   - Repository: `Open-MCP-Builder`
   - Workflow: `release.yml`
   - Environment: `pypi`
2. In the GitHub repository, create an environment named `pypi`. Add yourself as a required reviewer so nothing publishes without approval.
3. Add `.github/workflows/release.yml`:

```yaml
name: Release
on:
  push:
    tags: ["v*"]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - uses: actions/setup-node@v4
        with: { node-version: "22" }
      - run: npm ci --prefix frontend
      - run: pip install -e ".[dev]" build twine
      - run: python -m pytest
      - run: python scripts/build_frontend.py
      - run: python -m build
      - run: twine check dist/*
      - run: |
          python -m venv /tmp/verify
          /tmp/verify/bin/pip install dist/*.whl
          /tmp/verify/bin/python scripts/smoke_installed.py
      - uses: actions/upload-artifact@v4
        with: { name: dist, path: dist/ }

  publish:
    needs: build
    runs-on: ubuntu-latest
    environment: pypi
    permissions:
      id-token: write
    steps:
      - uses: actions/download-artifact@v4
        with: { name: dist, path: dist/ }
      - uses: pypa/gh-action-pypi-publish@release/v1
```

Releasing is then: bump the version, commit, tag, push the tag, approve.

## If a release is broken

1. On PyPI, open the project → Releases → **Yank** the bad version. Existing pins keep working, but new installs skip it.
2. Fix the problem, raise the version (for example `0.1.1`), and release again.
3. If a secret was published, revoke it immediately. Yanking does not remove the files.

## Checklist

- [ ] Version matches in all three files
- [ ] Tests pass
- [ ] UI rebuilt and `dist\` cleaned
- [ ] `twine check` passes
- [ ] Smoke test passes on the built wheel
- [ ] TestPyPI install works
- [ ] Uploaded to PyPI
- [ ] Commit tagged and release notes written
