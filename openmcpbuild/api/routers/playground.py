"""
Playground API router for OpenMCPBuild.

Provides chat interface with LLM that can use MCP tools.
"""

import os
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from mcp.client.sse import sse_client
from mcp.client.session import ClientSession

from openmcpbuild.config import settings
from openmcpbuild.database import get_db
from openmcpbuild.models import Tenant, MCPServer
from openmcpbuild.api.routers.mcp_runtime import _running_servers

router = APIRouter(prefix="/playground", tags=["playground"])


class ChatRequest(BaseModel):
    server_id: str
    message: str
    history: List[Dict[str, Any]] = []


async def get_default_tenant(db: AsyncSession = Depends(get_db)) -> Tenant:
    result = await db.execute(select(Tenant).limit(1))
    tenant = result.scalar_one_or_none()
    if not tenant:
        tenant = Tenant(name="default")
        db.add(tenant)
        await db.commit()
        await db.refresh(tenant)
    return tenant


@router.post("/chat")
async def playground_chat(
    req: ChatRequest,
    tenant = Depends(get_default_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Chat with an AI agent connected to an MCP server."""
    # Verify server exists
    result = await db.execute(
        select(MCPServer).where(
            MCPServer.id == req.server_id, MCPServer.tenant_id == tenant.id
        )
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    # Check if server is running
    if req.server_id not in _running_servers:
        raise HTTPException(
            status_code=400,
            detail="Server is not running. Please start it first."
        )

    server_info = _running_servers[req.server_id]
    sse_url = server_info["sse_url"]

    try:
        # 1. Connect to the MCP Server
        async with sse_client(sse_url) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()

                # 2. Fetch tools
                tools_response = await session.list_tools()
                mcp_tools = tools_response.tools

                # 3. Format tools for LiteLLM (OpenAI style)
                litellm_tools = []
                tool_name_mapping = {}  # Maps sanitized name -> original name

                import re
                for t in mcp_tools:
                    # Sanitize name to match '^[a-zA-Z0-9_\\.-]+$'
                    sanitized_name = re.sub(r'[^a-zA-Z0-9_\\.-]', '_', t.name)
                    tool_name_mapping[sanitized_name] = t.name

                    litellm_tools.append({
                        "type": "function",
                        "function": {
                            "name": sanitized_name,
                            "description": t.description,
                            "parameters": t.inputSchema
                        }
                    })

                # 4. Prepare messages
                messages = [{
                    "role": "system",
                    "content": (
                        "You are a helpful AI agent. You have access to the attached tools "
                        "provided by an Enterprise MCP Server. Use them if necessary to "
                        "answer the user's question."
                    )
                }]

                for h in req.history:
                    # Sanitize history to prevent null content errors
                    clean_h = dict(h)
                    if clean_h.get("content") is None:
                        clean_h["content"] = ""
                    messages.append(clean_h)

                messages.append({"role": "user", "content": req.message or ""})

                # 5. Call LLM
                completion_kwargs = {
                    "model": settings.LITELLM_DEFAULT_MODEL,
                    "messages": messages,
                    "tools": litellm_tools if litellm_tools else None,
                }

                if settings.LITELLM_API_BASE:
                    completion_kwargs["api_base"] = settings.LITELLM_API_BASE
                if settings.LITELLM_API_KEY:
                    completion_kwargs["api_key"] = settings.LITELLM_API_KEY
                if settings.LITELLM_API_VERSION:
                    completion_kwargs["api_version"] = settings.LITELLM_API_VERSION

                # First pass
                from litellm import acompletion
                response = await acompletion(**completion_kwargs)
                response_message = response.choices[0].message

                # Safely construct the assistant message dictionary
                assistant_msg = {
                    "role": response_message.role,
                    "content": response_message.content or ""
                }

                if getattr(response_message, "tool_calls", None):
                    assistant_msg["tool_calls"] = [
                        {
                            "id": tc.id,
                            "type": getattr(tc, "type", "function"),
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        } for tc in response_message.tool_calls
                    ]

                messages.append(assistant_msg)

                # If LLM wants to call a tool
                if response_message.tool_calls:
                    for tool_call in response_message.tool_calls:
                        func_name = tool_call.function.name
                        original_mcp_func_name = tool_name_mapping.get(func_name, func_name)
                        import json
                        args = json.loads(tool_call.function.arguments)

                        # Execute the tool via MCP using original name
                        tool_result = await session.call_tool(original_mcp_func_name, args)

                        # Parse the text from the result
                        result_text = "\n".join([
                            c.text for c in tool_result.content
                            if getattr(c, 'type', '') == 'text'
                        ])

                        messages.append({
                            "role": "tool",
                            "name": func_name,
                            "tool_call_id": tool_call.id,
                            "content": result_text
                        })

                    # Second pass with tool results
                    completion_kwargs["messages"] = messages
                    final_response = await acompletion(**completion_kwargs)
                    return {"response": final_response.choices[0].message.content}

                else:
                    return {"response": response_message.content}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
