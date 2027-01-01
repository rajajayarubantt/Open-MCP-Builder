"""Build the UI with the same implementation as the CLI."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from openmcpbuild.__main__ import main

if __name__ == "__main__":
    main(["build-frontend", "--project-root", str(ROOT)])
