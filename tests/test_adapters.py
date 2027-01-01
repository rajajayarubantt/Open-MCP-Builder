"""Discovery contract checks using local fixtures, without external services."""
import sqlite3

import httpx
import pytest
from graphql import build_schema, get_introspection_query, graphql_sync

from openmcpbuild.adapters import (
    OpenAPIAdapter, RESTAdapter, SOAPAdapter, GRPCAdapter,
    SDKAdapter, DatabaseAdapter, GraphQLAdapter,
)


@pytest.mark.asyncio
@pytest.mark.parametrize("adapter,config", [
    (OpenAPIAdapter, {"spec": {"openapi": "3.0.0", "paths": {
        "/items": {"get": {"operationId": "list_items", "tags": ["items"], "responses": {}}}
    }}}),
    (RESTAdapter, {"template": {"endpoints": [{"name": "list_items", "path": "/items"}]}}),
    (SOAPAdapter, {"wsdl_content": '''<definitions xmlns="http://schemas.xmlsoap.org/wsdl/">
        <portType name="Items"><operation name="ListItems"/></portType></definitions>'''}),
    (GRPCAdapter, {"proto_content": '''syntax = "proto3";
        message Request { string name = 1; }
        message Reply { string value = 1; }
        service Items { rpc GetItem (Request) returns (Reply); }'''}),
])
async def test_inline_discovery(adapter, config):
    tools = await adapter("tenant", "connector").discover(config)
    assert len(tools) == 1
    assert tools[0].name
    assert isinstance(tools[0].input_schema, dict)


@pytest.mark.asyncio
async def test_sdk_discovery(tmp_path):
    module = tmp_path / "example_sdk.py"
    module.write_text('def greet(name: str) -> str:\n    """Greet a user."""\n    return name\n')
    tools = await SDKAdapter("tenant", "connector").discover({"module_path": str(module)})
    assert len(tools) == 1
    assert tools[0].input_schema["properties"]["name"]["type"] == "string"


@pytest.mark.asyncio
async def test_database_discovery(tmp_path):
    path = tmp_path / "source.db"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
    tools = await DatabaseAdapter("tenant", "connector").discover({"connection_string": f"sqlite:///{path}"})
    assert len(tools) == 1
    assert tools[0].name == "query_items"


@pytest.mark.asyncio
async def test_graphql_query_only_discovery(monkeypatch):
    schema = build_schema("type Query { greeting: String }")
    payload = graphql_sync(schema, get_introspection_query()).data
    original_client = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"data": payload}))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: original_client(transport=transport, **kwargs))
    tools = await GraphQLAdapter("tenant", "connector").discover({"url": "https://example.invalid/graphql"})
    assert len(tools) == 1
    assert tools[0].name == "greeting"
