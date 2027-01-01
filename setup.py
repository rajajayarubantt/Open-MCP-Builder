"""Reject incomplete release wheels; end users never need Node.js."""
from pathlib import Path
from setuptools import setup
from setuptools.command.build_py import build_py


class BuildWithFrontend(build_py):
    def run(self):
        frontend = Path(__file__).parent / "openmcpbuild" / "api" / "static" / "frontend"
        if not (frontend / "index.html").is_file() or not (frontend / "_next").is_dir():
            raise RuntimeError(
                "Frontend assets are missing. In the source checkout, run "
                "python scripts/build_frontend.py before building a release."
            )
        super().run()


setup(cmdclass={"build_py": BuildWithFrontend})
