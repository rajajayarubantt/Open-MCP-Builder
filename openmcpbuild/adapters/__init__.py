"""
Adapter package for OpenMCPBuild.

Adapters parse various API specifications and generate ToolDefinition objects.
"""

from .base import BaseAdapter, ToolDefinitionData
from .openapi import OpenAPIAdapter
from .graphql import GraphQLAdapter
from .grpc import GRPCAdapter
from .soap import SOAPAdapter
from .rest import RESTAdapter
from .db import DatabaseAdapter
from .sdk import SDKAdapter

__all__ = [
    "BaseAdapter",
    "ToolDefinitionData",
    "OpenAPIAdapter",
    "GraphQLAdapter",
    "GRPCAdapter",
    "SOAPAdapter",
    "RESTAdapter",
    "DatabaseAdapter",
    "SDKAdapter",
]