"""
Base adapter classes for OpenMCPBuild.

Defines the common interface and data structures for all adapters.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ToolDefinitionData:
    """Normalized tool definition data from any adapter."""

    name: str
    description: str
    input_schema: Dict[str, Any]
    output_schema: Optional[Dict[str, Any]] = None
    risk_level: str = "read"
    backend_target: Dict[str, Any] = field(default_factory=dict)
    required_scopes: List[str] = field(default_factory=list)
    retry_policy: Dict[str, Any] = field(default_factory=dict)
    rate_limit_policy: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    tags: List[str] = field(default_factory=list)
    middlewares: List[Dict[str, Any]] = field(default_factory=list)
    access_control: Dict[str, Any] = field(default_factory=dict)
    # Adapter-specific metadata
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseAdapter(ABC):
    """Base class for all API adapters."""

    def __init__(self, tenant_id: str, connector_id: str):
        self.tenant_id = tenant_id
        self.connector_id = connector_id

    @abstractmethod
    async def discover(self, source_config: Dict[str, Any]) -> List[ToolDefinitionData]:
        """
        Discover tools from the source.

        Args:
            source_config: Configuration specific to the adapter type

        Returns:
            List of discovered tool definitions
        """
        pass

    @abstractmethod
    async def test_connection(self, source_config: Dict[str, Any]) -> bool:
        """
        Test if the source is accessible.

        Args:
            source_config: Configuration specific to the adapter type

        Returns:
            True if connection successful, False otherwise
        """
        pass

    def _create_base_tool(
        self,
        name: str,
        description: str,
        input_schema: Dict[str, Any],
        backend_target: Dict[str, Any],
        **kwargs,
    ) -> ToolDefinitionData:
        """Create a tool definition with common defaults."""
        return ToolDefinitionData(
            name=name,
            description=description,
            input_schema=input_schema,
            backend_target=backend_target,
            **kwargs,
        )
