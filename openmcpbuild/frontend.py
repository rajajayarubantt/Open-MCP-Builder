"""Build the distributable UI from a source checkout (requires Node.js)."""

import os
from pathlib import Path
import shutil
import subprocess


def build_frontend(project_root: Path | None = None) -> Path:
    root = (project_root or Path(__file__).resolve().parent.parent).resolve()
    source = root / "frontend"
    destination = root / "openmcpbuild" / "api" / "static" / "frontend"
    if not (source / "package.json").is_file():
        raise RuntimeError("Frontend source not found. Use --project-root PATH with a source checkout. Installed wheels already include the UI.")
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise RuntimeError("Node.js and npm are required to build the frontend.")
    if not (source / "node_modules").is_dir():
        subprocess.run([npm, "ci"], cwd=source, check=True)
    subprocess.run([npm, "run", "build"], cwd=source, check=True)
    output = source / "out"
    if not (output / "index.html").is_file() or not (output / "_next").is_dir():
        raise RuntimeError("Missing Next.js static export in frontend/out. Check output: 'export'.")
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(output, destination)
    return destination
