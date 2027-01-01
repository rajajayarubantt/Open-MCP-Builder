"""
OpenMCPBuild - Unified MCP Server Builder with Web UI

A single-package solution for building, managing, and deploying
Model Context Protocol (MCP) servers from enterprise APIs.
"""

__version__ = "0.1.0"
__author__ = "OpenMCPBuilder Contributors"
__email__ = "rajajayarubantt@example.com"

def __getattr__(name):
    # CLI help and package metadata must not initialize the application or database.
    if name == "settings":
        from .config import settings
        return settings
    if name == "create_app":
        from .main import create_app
        return create_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = ["settings", "create_app", "__version__"]
