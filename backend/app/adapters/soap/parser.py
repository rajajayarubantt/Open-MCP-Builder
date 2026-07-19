import httpx
import xml.etree.ElementTree as ET
from typing import Dict, Any, List
from app.domain.models import ToolDefinition

class SOAPParser:
    def __init__(self, tenant_id: str, connector_id: str):
        self.tenant_id = tenant_id
        self.connector_id = connector_id

    async def fetch_wsdl(self, url: str) -> str:
        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.text

    def _parse_xsd_element(self, element: ET.Element, namespaces: Dict[str, str], schema_types: Dict[str, ET.Element]) -> Dict[str, Any]:
        xs_type = element.attrib.get('type')
        if xs_type:
            # handle built-in types or references
            if 'string' in xs_type: return {"type": "string"}
            if 'int' in xs_type or 'integer' in xs_type: return {"type": "integer"}
            if 'boolean' in xs_type: return {"type": "boolean"}
            
            # lookup complex type
            type_name = xs_type.split(':')[-1] if ':' in xs_type else xs_type
            if type_name in schema_types:
                return self._parse_xsd_complex_type(schema_types[type_name], namespaces, schema_types)
            return {"type": "object", "description": f"Complex type {type_name}"}

        # inline complex type
        complex_type = element.find('./xs:complexType', namespaces)
        if complex_type is not None:
            return self._parse_xsd_complex_type(complex_type, namespaces, schema_types)

        return {"type": "string"}

    def _parse_xsd_complex_type(self, complex_type: ET.Element, namespaces: Dict[str, str], schema_types: Dict[str, ET.Element]) -> Dict[str, Any]:
        properties = {}
        sequence = complex_type.find('.//xs:sequence', namespaces)
        if sequence is not None:
            for child in sequence.findall('./xs:element', namespaces):
                name = child.attrib.get('name')
                if name:
                    properties[name] = self._parse_xsd_element(child, namespaces, schema_types)
        
        return {
            "type": "object",
            "properties": properties
        }

    def parse_wsdl(self, wsdl_content: str, version: str = "1.0.0") -> List[ToolDefinition]:
        tools = []
        root = ET.fromstring(wsdl_content)
        
        namespaces = {
            'wsdl': 'http://schemas.xmlsoap.org/wsdl/',
            'xs': 'http://www.w3.org/2001/XMLSchema',
            's': 'http://www.w3.org/2001/XMLSchema' # alternative prefix
        }
        
        # 1. Parse schema types
        schema_types = {}
        schema_elements = {}
        
        schemas = root.findall('.//wsdl:types/xs:schema', namespaces) or root.findall('.//wsdl:types/s:schema', namespaces)
        for schema in schemas:
            for ct in schema.findall('./xs:complexType', namespaces) or schema.findall('./s:complexType', namespaces):
                name = ct.attrib.get('name')
                if name: schema_types[name] = ct
            for el in schema.findall('./xs:element', namespaces) or schema.findall('./s:element', namespaces):
                name = el.attrib.get('name')
                if name: schema_elements[name] = el

        # 2. Parse messages
        messages = {}
        for msg in root.findall('.//wsdl:message', namespaces):
            msg_name = msg.attrib.get('name')
            if not msg_name: continue
            
            parts = []
            for part in msg.findall('./wsdl:part', namespaces):
                part_name = part.attrib.get('name')
                element_ref = part.attrib.get('element')
                type_ref = part.attrib.get('type')
                
                if element_ref:
                    el_name = element_ref.split(':')[-1]
                    if el_name in schema_elements:
                        parts.append(self._parse_xsd_element(schema_elements[el_name], namespaces, schema_types))
                elif type_ref:
                    type_name = type_ref.split(':')[-1]
                    if type_name in schema_types:
                        parts.append(self._parse_xsd_complex_type(schema_types[type_name], namespaces, schema_types))
                        
            if parts:
                messages[msg_name] = parts[0] # Usually 1 part per message in doc/literal
            else:
                messages[msg_name] = {"type": "object"}

        # 3. Parse operations
        operations = root.findall('.//wsdl:portType/wsdl:operation', namespaces)
        if not operations:
            operations = root.findall('.//wsdl:operation', namespaces)
            
        for op in operations:
            op_name = op.attrib.get('name')
            if not op_name:
                continue
                
            input_msg_ref = op.find('./wsdl:input', namespaces)
            output_msg_ref = op.find('./wsdl:output', namespaces)
            
            input_schema = {"type": "object", "properties": {"xml_body": {"type": "string"}}}
            if input_msg_ref is not None and input_msg_ref.attrib.get('message'):
                msg_name = input_msg_ref.attrib.get('message').split(':')[-1]
                if msg_name in messages:
                    input_schema = messages[msg_name]
                    
            output_schema = {"type": "object", "properties": {"xml_response": {"type": "string"}}}
            if output_msg_ref is not None and output_msg_ref.attrib.get('message'):
                msg_name = output_msg_ref.attrib.get('message').split(':')[-1]
                if msg_name in messages:
                    output_schema = messages[msg_name]
                
            tool = ToolDefinition(
                tenant_id=self.tenant_id,
                connector_id=self.connector_id,
                version=version,
                source_type="soap",
                name=op_name,
                description=f"SOAP Operation {op_name}",
                input_schema=input_schema,
                output_schema=output_schema,
                risk_level="write",
                side_effecting=True,
                idempotent=False,
                required_scopes=[],
                tags=["soap"],
                auth_mode="basic",
                timeout_ms=10000,
                retry_policy={},
                rate_limit_policy={},
                backend_target={
                    "operation": op_name
                },
                enabled=True
            )
            if not any(t.name == op_name for t in tools):
                tools.append(tool)
            
        return tools
