from typing import Dict, Any, List
from app.domain.models import ToolDefinition
import inspect

class SDKParser:
    def __init__(self, tenant_id: str, connector_id: str):
        self.tenant_id = tenant_id
        self.connector_id = connector_id

    def parse_module(self, module_name: str, version: str = "1.0.0") -> List[ToolDefinition]:
        tools = []
        import importlib
        
        try:
            mod = importlib.import_module(module_name)
        except ImportError:
            return tools

        for name, obj in inspect.getmembers(mod):
            if inspect.isfunction(obj) or inspect.ismethod(obj):
                if name.startswith('_'):
                    continue
                    
                doc = inspect.getdoc(obj) or f"SDK method {name}"
                sig = inspect.signature(obj)
                
                input_schema = {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
                
                for param_name, param in sig.parameters.items():
                    if param_name == 'self':
                        continue
                    input_schema["properties"][param_name] = {"type": "string"}
                    if param.default == inspect.Parameter.empty:
                        input_schema["required"].append(param_name)
                        
                risk_level = "write"
                if name.startswith(('get', 'list', 'fetch', 'read', 'describe')):
                    risk_level = "read"
                
                output_schema = {"type": "object", "description": "Output of the function"}
                if sig.return_annotation != inspect.Signature.empty:
                    return_type = str(sig.return_annotation)
                    if hasattr(sig.return_annotation, "__name__"):
                        return_type = sig.return_annotation.__name__
                    output_schema["description"] = f"Output of type {return_type}"

                tool = ToolDefinition(
                    tenant_id=self.tenant_id,
                    connector_id=self.connector_id,
                    version=version,
                    source_type="sdk",
                    name=name,
                    description=doc,
                    input_schema=input_schema,
                    output_schema=output_schema,
                    risk_level=risk_level,
                    side_effecting=(risk_level == "write"),
                    idempotent=(risk_level == "read"),
                    required_scopes=[],
                    tags=["sdk", module_name],
                    auth_mode="none",
                    timeout_ms=30000,
                    retry_policy={},
                    rate_limit_policy={},
                    backend_target={
                        "module": module_name,
                        "function": name
                    },
                    enabled=True
                )
                tools.append(tool)
        return tools
