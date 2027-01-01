"""
SDK adapter for OpenMCPBuild.

Inspects Python modules and generates tool definitions from functions/classes.
"""

import importlib
import inspect
import asyncio
from typing import Any, Dict, List, Optional, get_type_hints
from functools import lru_cache

from .base import BaseAdapter, ToolDefinitionData


class SDKAdapter(BaseAdapter):
    """Adapter for Python SDKs/modules."""

    # Type mapping from Python types to JSON Schema
    PYTHON_TO_JSON_SCHEMA = {
        str: {"type": "string"},
        int: {"type": "integer"},
        float: {"type": "number"},
        bool: {"type": "boolean"},
        list: {"type": "array"},
        dict: {"type": "object"},
        type(None): {"type": "null"},
    }

    def __init__(self, tenant_id: str, connector_id: str):
        super().__init__(tenant_id, connector_id)
        self._module_cache: Dict[str, Any] = {}

    async def discover(self, source_config: Dict[str, Any]) -> List[ToolDefinitionData]:
        """
        Discover tools from a Python module.

        Args:
            source_config: Must contain 'module' (module name) or 'module_path' (file path)

        Returns:
            List of tool definitions (one per public function/class method)
        """
        module_name = source_config.get("module")
        module_path = source_config.get("module_path")

        if not module_name and not module_path:
            raise ValueError("SDK adapter requires 'module' or 'module_path' in source_config")

        if module_path:
            module = self._load_module_from_path(module_path)
        else:
            module = self._load_module(module_name)

        return self._parse_module(module, source_config)

    async def test_connection(self, source_config: Dict[str, Any]) -> bool:
        """Test if the module can be imported."""
        try:
            module_name = source_config.get("module")
            module_path = source_config.get("module_path")

            if module_path:
                self._load_module_from_path(module_path)
            else:
                self._load_module(module_name)
            return True
        except Exception:
            return False

    def _load_module(self, module_name: str):
        """Import a module by name."""
        if module_name in self._module_cache:
            return self._module_cache[module_name]

        module = importlib.import_module(module_name)
        self._module_cache[module_name] = module
        return module

    def _load_module_from_path(self, module_path: str):
        """Load a module from a file path."""
        import importlib.util

        if module_path in self._module_cache:
            return self._module_cache[module_path]

        spec = importlib.util.spec_from_file_location("sdk_module", module_path)
        if spec is None or spec.loader is None:
            raise ValueError(f"Could not load module from {module_path}")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self._module_cache[module_path] = module
        return module

    def _parse_module(
        self, module: Any, source_config: Dict[str, Any]
    ) -> List[ToolDefinitionData]:
        """Parse a module for public functions and classes."""
        tools = []

        # Get configuration
        include_private = source_config.get("include_private", False)
        include_classes = source_config.get("include_classes", True)
        function_filter = source_config.get("function_filter")  # regex pattern

        # Parse functions
        for name, obj in inspect.getmembers(module, inspect.isfunction):
            if not include_private and name.startswith("_"):
                continue
            if function_filter and not re.match(function_filter, name):
                continue

            # Only include functions defined in this module (not imported)
            if obj.__module__ != module.__name__:
                continue

            tool = self._parse_function(name, obj)
            if tool:
                tools.append(tool)

        # Parse classes
        if include_classes:
            for name, obj in inspect.getmembers(module, inspect.isclass):
                if not include_private and name.startswith("_"):
                    continue
                if obj.__module__ != module.__name__:
                    continue

                # Parse class methods
                for method_name, method in inspect.getmembers(obj, inspect.isfunction):
                    if not include_private and method_name.startswith("_"):
                        continue
                    if method_name in ("__init__", "__new__", "__repr__", "__str__"):
                        continue

                    tool = self._parse_method(name, method_name, method)
                    if tool:
                        tools.append(tool)

        return tools

    def _parse_function(self, name: str, func: Any) -> Optional[ToolDefinitionData]:
        """Parse a function into a tool definition."""
        try:
            sig = inspect.signature(func)
            docstring = inspect.getdoc(func) or f"Function: {name}"
            type_hints = get_type_hints(func)

            # Build input schema from parameters
            input_schema = self._build_input_schema(sig, type_hints)

            # Build output schema from return annotation
            return_annotation = type_hints.get("return", Any)
            output_schema = self._python_type_to_json_schema(return_annotation)

            return ToolDefinitionData(
                name=name,
                description=docstring.split("\n")[0] if docstring else f"Function: {name}",
                input_schema=input_schema,
                output_schema=output_schema,
                risk_level="read",  # Assume read-only for pure functions
                backend_target={
                    "module": func.__module__,
                    "function": name,
                    "type": "function",
                },
                metadata={
                    "function_name": name,
                    "module": func.__module__,
                    "is_async": asyncio.iscoroutinefunction(func),
                    "signature": str(sig),
                },
            )
        except Exception:
            return None

    def _parse_method(
        self, class_name: str, method_name: str, method: Any
    ) -> Optional[ToolDefinitionData]:
        """Parse a class method into a tool definition."""
        try:
            sig = inspect.signature(method)
            docstring = inspect.getdoc(method) or f"Method: {class_name}.{method_name}"
            type_hints = get_type_hints(method)

            # Skip self/cls parameter
            params = list(sig.parameters.values())
            if params and params[0].name in ("self", "cls"):
                params = params[1:]
                sig = sig.replace(parameters=params)

            # Build input schema
            input_schema = self._build_input_schema(sig, type_hints)

            # Build output schema
            return_annotation = type_hints.get("return", Any)
            output_schema = self._python_type_to_json_schema(return_annotation)

            tool_name = f"{class_name}.{method_name}"

            return ToolDefinitionData(
                name=tool_name,
                description=docstring.split("\n")[0] if docstring else f"Method: {tool_name}",
                input_schema=input_schema,
                output_schema=output_schema,
                risk_level="read",
                backend_target={
                    "module": method.__module__,
                    "class": class_name,
                    "method": method_name,
                    "type": "method",
                },
                metadata={
                    "class_name": class_name,
                    "method_name": method_name,
                    "module": method.__module__,
                    "is_async": asyncio.iscoroutinefunction(method),
                    "signature": str(sig),
                },
            )
        except Exception:
            return None

    def _build_input_schema(
        self, sig: inspect.Signature, type_hints: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build JSON Schema from function signature."""
        properties = {}
        required = []

        for param_name, param in sig.parameters.items():
            if param_name in ("self", "cls"):
                continue

            param_type = type_hints.get(param_name, Any)
            param_schema = self._python_type_to_json_schema(param_type)

            # Handle default values
            if param.default != inspect.Parameter.empty:
                param_schema["default"] = param.default
            else:
                required.append(param_name)

            properties[param_name] = param_schema

        schema = {"type": "object", "properties": properties}
        if required:
            schema["required"] = required

        return schema

    def _python_type_to_json_schema(self, py_type: Any) -> Dict[str, Any]:
        """Convert Python type annotation to JSON Schema."""
        # Handle None/Optional
        if py_type is type(None):
            return {"type": "null"}

        # Handle Union (Optional[X] = Union[X, None])
        if hasattr(py_type, "__origin__") and py_type.__origin__ is Union:
            args = py_type.__args__
            non_none_args = [arg for arg in args if arg is not type(None)]
            if len(non_none_args) == 1:
                schema = self._python_type_to_json_schema(non_none_args[0])
                schema["nullable"] = True
                return schema
            # Multiple types - use anyOf
            return {"anyOf": [self._python_type_to_json_schema(arg) for arg in args]}

        # Handle List, Dict, etc.
        if hasattr(py_type, "__origin__"):
            origin = py_type.__origin__
            args = py_type.__args__

            if origin in (list, List):
                item_schema = self._python_type_to_json_schema(args[0]) if args else {}
                return {"type": "array", "items": item_schema}

            if origin in (dict, Dict):
                return {"type": "object", "additionalProperties": True}

            if origin in (set, Set):
                item_schema = self._python_type_to_json_schema(args[0]) if args else {}
                return {"type": "array", "items": item_schema, "uniqueItems": True}

            if origin in (tuple, Tuple):
                if len(args) == 2 and args[1] is Ellipsis:
                    item_schema = self._python_type_to_json_schema(args[0])
                    return {"type": "array", "items": item_schema}
                item_schemas = [self._python_type_to_json_schema(arg) for arg in args]
                return {"type": "array", "prefixItems": item_schemas}

        # Handle Literal
        if hasattr(py_type, "__origin__") and py_type.__origin__ is Literal:
            return {"enum": list(py_type.__args__)}

        # Handle basic types
        for py_cls, json_schema in self.PYTHON_TO_JSON_SCHEMA.items():
            if py_type is py_cls:
                return json_schema.copy()

        # Handle Pydantic models, dataclasses, etc.
        if hasattr(py_type, "__annotations__") or hasattr(py_type, "model_fields"):
            # Try to get fields from Pydantic model
            if hasattr(py_type, "model_fields"):
                fields = py_type.model_fields
            elif hasattr(py_type, "__dataclass_fields__"):
                fields = py_type.__dataclass_fields__
            elif hasattr(py_type, "__annotations__"):
                fields = py_type.__annotations__
            else:
                return {"type": "object"}

            properties = {}
            required = []
            for field_name, field_info in fields.items():
                if hasattr(field_info, "annotation"):
                    field_type = field_info.annotation
                elif hasattr(field_info, "type"):
                    field_type = field_info.type
                else:
                    field_type = Any

                field_schema = self._python_type_to_json_schema(field_type)

                # Check if required
                if hasattr(field_info, "is_required") and field_info.is_required():
                    required.append(field_name)
                elif hasattr(field_info, "default") and field_info.default is not None:
                    pass  # has default, not required
                else:
                    required.append(field_name)

                properties[field_name] = field_schema

            schema = {"type": "object", "properties": properties}
            if required:
                schema["required"] = required
            return schema

        # Default to object
        return {"type": "object"}


# Import at module level for type hints
from typing import Union, List, Dict, Set, Tuple, Any
from typing import Literal