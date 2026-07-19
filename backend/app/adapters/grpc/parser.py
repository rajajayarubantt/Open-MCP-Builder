import re
from typing import Dict, Any, List
from app.domain.models import ToolDefinition

class GRPCParser:
    def __init__(self, tenant_id: str, connector_id: str):
        self.tenant_id = tenant_id
        self.connector_id = connector_id

    def _parse_messages(self, proto_content: str) -> Dict[str, Any]:
        messages = {}
        lines = proto_content.split('\n')
        stack = []
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith('//'):
                continue
                
            msg_match = re.match(r'message\s+(\w+)\s*\{', line)
            if msg_match:
                msg_name = msg_match.group(1)
                stack.append((msg_name, {}))
                continue
                
            if line.startswith('}'):
                if stack:
                    name, fields = stack.pop()
                    if stack:
                        parent_name, parent_fields = stack[-1]
                        full_name = f"{parent_name}.{name}"
                        messages[full_name] = fields
                        messages[name] = fields
                    else:
                        messages[name] = fields
                continue
                
            field_match = re.match(r'(repeated|optional|required)?\s*([\w\.]+)\s+(\w+)\s*=\s*\d+\s*;', line)
            if field_match and stack:
                modifier, f_type, f_name = field_match.groups()
                _, fields = stack[-1]
                fields[f_name] = {"type": f_type, "repeated": modifier == "repeated"}
                
        return messages

    def _map_grpc_type(self, f_type: str, messages: Dict[str, Any], seen: set = None) -> Dict[str, Any]:
        if seen is None:
            seen = set()
            
        grpc_to_json = {
            'double': 'number', 'float': 'number',
            'int32': 'integer', 'int64': 'string', # string for 64-bit int precision in JSON
            'uint32': 'integer', 'uint64': 'string',
            'sint32': 'integer', 'sint64': 'string',
            'fixed32': 'integer', 'fixed64': 'string',
            'sfixed32': 'integer', 'sfixed64': 'string',
            'bool': 'boolean', 'string': 'string', 'bytes': 'string',
        }
        
        if f_type in grpc_to_json:
            return {"type": grpc_to_json[f_type]}
            
        if f_type in messages:
            if f_type in seen:
                return {"type": "object", "description": f"Recursive reference to {f_type}"}
            seen.add(f_type)
            properties = {}
            for f_name, f_info in messages[f_type].items():
                prop_schema = self._map_grpc_type(f_info["type"], messages, seen.copy())
                if f_info.get("repeated"):
                    prop_schema = {"type": "array", "items": prop_schema}
                properties[f_name] = prop_schema
            seen.remove(f_type)
            return {"type": "object", "properties": properties}
            
        return {"type": "object"}

    def parse_proto(self, proto_content: str, version: str = "1.0.0") -> List[ToolDefinition]:
        tools = []
        messages = self._parse_messages(proto_content)
        
        rpc_pattern = re.compile(r'rpc\s+(\w+)\s*\(\s*(\w+)\s*\)\s*returns\s*\(\s*(\w+)\s*\)')
        matches = rpc_pattern.findall(proto_content)
        
        for match in matches:
            method_name, input_type, output_type = match
            risk_level = "read" if method_name.lower().startswith(('get', 'list')) else "write"
            
            input_schema = self._map_grpc_type(input_type, messages)
            output_schema = self._map_grpc_type(output_type, messages)
            
            # gRPC typically wraps input in an object if it's a message
            if input_schema.get("type") != "object":
                input_schema = {"type": "object", "properties": {"payload": input_schema}}
                
            if output_schema.get("type") != "object":
                output_schema = {"type": "object", "properties": {"result": output_schema}}
            
            tool = ToolDefinition(
                tenant_id=self.tenant_id,
                connector_id=self.connector_id,
                version=version,
                source_type="grpc",
                name=method_name,
                description=f"gRPC method {method_name}",
                input_schema=input_schema,
                output_schema=output_schema,
                risk_level=risk_level,
                side_effecting=(risk_level == "write"),
                idempotent=(risk_level == "read"),
                required_scopes=[],
                tags=["grpc"],
                auth_mode="api_key",
                timeout_ms=5000,
                retry_policy={},
                rate_limit_policy={},
                backend_target={
                    "method": method_name,
                    "input_type": input_type,
                    "output_type": output_type
                },
                enabled=True
            )
            tools.append(tool)
            
        return tools
