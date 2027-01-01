"""
SOAP adapter for OpenMCPBuild.

Parses WSDL definitions and generates tool definitions for SOAP operations.
"""

import httpx
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

from .base import BaseAdapter, ToolDefinitionData


class SOAPAdapter(BaseAdapter):
    """Adapter for SOAP web services."""

    def __init__(self, tenant_id: str, connector_id: str):
        super().__init__(tenant_id, connector_id)
        self._wsdl_cache: Optional[str] = None
        self._namespaces = {
            "wsdl": "http://schemas.xmlsoap.org/wsdl/",
            "soap": "http://schemas.xmlsoap.org/wsdl/soap/",
            "xs": "http://www.w3.org/2001/XMLSchema",
            "soap12": "http://schemas.xmlsoap.org/wsdl/soap12/",
        }

    async def discover(self, source_config: Dict[str, Any]) -> List[ToolDefinitionData]:
        """
        Discover tools from a WSDL document.

        Args:
            source_config: Must contain 'url' (WSDL endpoint) or 'wsdl_content'

        Returns:
            List of tool definitions
        """
        wsdl_content = await self._fetch_wsdl(source_config)
        return self._parse_wsdl(wsdl_content)

    async def test_connection(self, source_config: Dict[str, Any]) -> bool:
        """Test if the WSDL endpoint is accessible."""
        try:
            await self._fetch_wsdl(source_config)
            return True
        except Exception:
            return False

    async def _fetch_wsdl(self, source_config: Dict[str, Any]) -> str:
        """Fetch WSDL from URL or use inline content."""
        wsdl_content = source_config.get("wsdl_content")
        url = source_config.get("url")

        if wsdl_content:
            return wsdl_content

        if not url:
            raise ValueError("SOAP adapter requires 'url' or 'wsdl_content' in source_config")

        if self._wsdl_cache:
            return self._wsdl_cache

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            self._wsdl_cache = response.text
            return self._wsdl_cache

    def _parse_wsdl(self, wsdl_content: str) -> List[ToolDefinitionData]:
        """Parse WSDL into tool definitions."""
        tools = []

        try:
            root = ET.fromstring(wsdl_content)
        except ET.ParseError as e:
            raise ValueError(f"Invalid WSDL XML: {e}")

        # Register namespaces
        for prefix, uri in self._namespaces.items():
            ET.register_namespace(prefix, uri)

        # Find portType/interface elements (operations)
        port_types = root.findall(".//wsdl:portType", self._namespaces)
        if not port_types:
            port_types = root.findall(".//wsdl:interface", self._namespaces)

        for port_type in port_types:
            operations = port_type.findall("wsdl:operation", self._namespaces)

            for operation in operations:
                tool = self._parse_operation(operation, wsdl_content, root)
                if tool:
                    tools.append(tool)

        return tools

    def _parse_operation(
        self,
        operation_elem: ET.Element,
        wsdl_content: str,
        root: ET.Element,
    ) -> Optional[ToolDefinitionData]:
        """Parse a WSDL operation into a tool definition."""
        name = operation_elem.get("name")
        if not name:
            return None

        # Get input/output messages
        input_msg = operation_elem.find("wsdl:input", self._namespaces)
        output_msg = operation_elem.find("wsdl:output", self._namespaces)

        input_message_name = input_msg.get("message") if input_msg is not None else None
        output_message_name = output_msg.get("message") if output_msg is not None else None

        # Find message definitions
        input_schema = self._parse_message(input_message_name, root) if input_message_name else {}
        output_schema = self._parse_message(output_message_name, root) if output_message_name else {}

        # Find SOAP binding for endpoint info
        soap_action = self._find_soap_action(name, root)

        return ToolDefinitionData(
            name=name,
            description=f"SOAP operation: {name}",
            input_schema=input_schema,
            output_schema=output_schema,
            risk_level="write",  # SOAP operations typically have side effects
            backend_target={
                "operation": name,
                "soap_action": soap_action,
            },
            metadata={
                "wsdl_operation": name,
                "input_message": input_message_name,
                "output_message": output_message_name,
            },
        )

    def _parse_message(self, message_name: str, root: ET.Element) -> Dict[str, Any]:
        """Parse a WSDL message into JSON Schema."""
        # Extract local name from qualified name (e.g., "tns:GetUserRequest" -> "GetUserRequest")
        local_name = message_name.split(":")[-1] if ":" in message_name else message_name

        # Find message element
        messages = root.findall(f".//wsdl:message[@name='{local_name}']", self._namespaces)
        if not messages:
            messages = root.findall(f".//wsdl:message[@name='{message_name}']", self._namespaces)

        if not messages:
            return {"type": "object"}

        message_elem = messages[0]
        parts = message_elem.findall("wsdl:part", self._namespaces)

        properties = {}
        required = []

        for part in parts:
            part_name = part.get("name")
            element_attr = part.get("element")
            type_attr = part.get("type")

            if element_attr:
                # Element reference - find the element definition
                elem_local = element_attr.split(":")[-1] if ":" in element_attr else element_attr
                elem_schema = self._parse_element(elem_local, root)
                properties[part_name] = elem_schema
            elif type_attr:
                # Type reference - find the complex type
                type_local = type_attr.split(":")[-1] if ":" in type_attr else type_attr
                type_schema = self._parse_complex_type(type_local, root)
                properties[part_name] = type_schema

        schema = {"type": "object", "properties": properties}
        if required:
            schema["required"] = required

        return schema

    def _parse_element(self, element_name: str, root: ET.Element) -> Dict[str, Any]:
        """Parse an XML Schema element."""
        elements = root.findall(f".//xs:element[@name='{element_name}']", self._namespaces)
        if not elements:
            return {"type": "object"}

        elem = elements[0]
        type_attr = elem.get("type")

        if type_attr:
            type_local = type_attr.split(":")[-1] if ":" in type_attr else type_attr
            return self._parse_complex_type(type_local, root)

        # Inline complex type
        complex_type = elem.find("xs:complexType", self._namespaces)
        if complex_type is not None:
            return self._parse_complex_type_element(complex_type, root)

        return {"type": "object"}

    def _parse_complex_type(self, type_name: str, root: ET.Element) -> Dict[str, Any]:
        """Parse an XML Schema complex type by name."""
        types = root.findall(f".//xs:complexType[@name='{type_name}']", self._namespaces)
        if not types:
            return {"type": "object"}

        return self._parse_complex_type_element(types[0], root)

    def _parse_complex_type_element(
        self, complex_type: ET.Element, root: ET.Element
    ) -> Dict[str, Any]:
        """Parse a complexType element into JSON Schema."""
        properties = {}
        required = []

        # Sequence, choice, all
        for compositor in ["sequence", "choice", "all"]:
            comp = complex_type.find(f"xs:{compositor}", self._namespaces)
            if comp is not None:
                for child in comp:
                    if child.tag.endswith("element"):
                        elem_name = child.get("name")
                        if not elem_name:
                            continue

                        elem_type = child.get("type")
                        min_occurs = child.get("minOccurs", "1")
                        max_occurs = child.get("maxOccurs", "1")

                        if elem_type:
                            type_local = elem_type.split(":")[-1] if ":" in elem_type else elem_type
                            prop_schema = self._parse_simple_or_complex_type(type_local, root)
                        else:
                            # Inline type
                            inline_ct = child.find("xs:complexType", self._namespaces)
                            if inline_ct is not None:
                                prop_schema = self._parse_complex_type_element(inline_ct, root)
                            else:
                                prop_schema = {"type": "object"}

                        # Handle arrays
                        if max_occurs == "unbounded" or (max_occurs.isdigit() and int(max_occurs) > 1):
                            prop_schema = {"type": "array", "items": prop_schema}

                        properties[elem_name] = prop_schema

                        if min_occurs != "0":
                            required.append(elem_name)

        schema = {"type": "object", "properties": properties}
        if required:
            schema["required"] = required

        return schema

    def _parse_simple_or_complex_type(self, type_name: str, root: ET.Element) -> Dict[str, Any]:
        """Parse a simple or complex type reference."""
        # Check if it's a built-in XSD type
        xsd_types = {
            "string": {"type": "string"},
            "boolean": {"type": "boolean"},
            "decimal": {"type": "number"},
            "float": {"type": "number"},
            "double": {"type": "number"},
            "integer": {"type": "integer"},
            "int": {"type": "integer"},
            "long": {"type": "integer"},
            "short": {"type": "integer"},
            "byte": {"type": "integer"},
            "dateTime": {"type": "string", "format": "date-time"},
            "date": {"type": "string", "format": "date"},
            "time": {"type": "string", "format": "time"},
            "base64Binary": {"type": "string", "format": "byte"},
            "hexBinary": {"type": "string", "format": "byte"},
            "anyURI": {"type": "string", "format": "uri"},
        }

        if type_name in xsd_types:
            return xsd_types[type_name]

        # Check for complex type
        return self._parse_complex_type(type_name, root)

    def _find_soap_action(self, operation_name: str, root: ET.Element) -> str:
        """Find SOAP action for an operation."""
        # Look in SOAP 1.1 bindings
        soap_ops = root.findall(
            f".//wsdl:binding//soap:operation[@soapAction]", self._namespaces
        )
        for soap_op in soap_ops:
            parent_op = soap_op.getparent()
            if parent_op is not None and parent_op.get("name") == operation_name:
                return soap_op.get("soapAction", "")

        # Look in SOAP 1.2 bindings
        soap12_ops = root.findall(
            f".//wsdl:binding//soap12:operation[@soapAction]", self._namespaces
        )
        for soap_op in soap12_ops:
            parent_op = soap_op.getparent()
            if parent_op is not None and parent_op.get("name") == operation_name:
                return soap_op.get("soapAction", "")

        return f"http://tempuri.org/{operation_name}"