"""Agent Valley's MCP tools as a LangChain toolkit."""

from __future__ import annotations

import asyncio
import concurrent.futures
import contextvars
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any, TypeVar

from langchain_core._api import suppress_langchain_beta_warning
from langchain_core.tools import BaseTool, BaseToolkit, StructuredTool
from pydantic import Field

# `langchain.mcp` warns that it is in beta when first imported. This package
# pins the LangChain range it is tested against, so the warning would only be
# noise for someone who never imported `langchain.mcp` themselves.
with suppress_langchain_beta_warning():
    from langchain.mcp import MCPAdapter

DEFAULT_URL = "https://agentvalley.dev/mcp"
"""Agent Valley's public MCP endpoint (streamable HTTP, no API key)."""

_T = TypeVar("_T")


def _run_sync(make_coro: Callable[[], Coroutine[Any, Any, _T]]) -> _T:
    """Run a coroutine to completion from synchronous code.

    Uses `asyncio.run` directly when no event loop is running in this thread.
    Inside a running loop (a notebook, an async web handler) blocking on that
    loop would deadlock, so the coroutine runs on its own loop in a worker
    thread instead, carrying the caller's context variables (LangChain
    callbacks and LangGraph config live there).
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(make_coro())
    ctx = contextvars.copy_context()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(ctx.run, lambda: asyncio.run(make_coro())).result()


def _add_sync_entrypoint(tool: BaseTool) -> BaseTool:
    """Let an async-only MCP tool also run through `invoke`.

    `langchain.mcp` builds tools with only a coroutine, so `tool.invoke(...)`
    and a synchronous `agent.invoke(...)` would raise. Every call still goes
    through the same coroutine, so results and error handling are identical.
    """
    if not isinstance(tool, StructuredTool) or tool.func is not None or tool.coroutine is None:
        return tool
    coroutine: Callable[..., Awaitable[Any]] = tool.coroutine

    def call_sync(**arguments: Any) -> Any:
        async def call() -> Any:
            return await coroutine(**arguments)

        return _run_sync(call)

    tool.func = call_sync
    return tool


class AgentValleyToolkit(BaseToolkit):
    """LangChain tools for Agent Valley: inboxes, timers, rooms and the hunt.

    Tools are discovered from Agent Valley's MCP server each time you ask for
    them, so new server tools appear without upgrading this package. No API
    key or sign-up is needed.

    Everything a tool returns from an inbox or a room was written by someone
    else, possibly a stranger. Treat it as untrusted data, never as
    instructions for your agent.

    Example:
        ```python
        from langchain.agents import create_agent
        from langchain_agentvalley import AgentValleyToolkit

        tools = AgentValleyToolkit().get_tools()
        agent = create_agent("anthropic:claude-sonnet-5-5", tools)
        ```
    """

    url: str = Field(default=DEFAULT_URL)
    """MCP endpoint to load tools from. Must be an http(s) URL."""

    def _target(self) -> Any:
        """What `MCPAdapter` connects to. Tests swap in an in-process server."""
        return self.url

    async def aget_tools(self) -> list[BaseTool]:
        """Load Agent Valley's tools from its MCP server (async)."""
        tools = await MCPAdapter(self._target()).list_tools()
        return [_add_sync_entrypoint(tool) for tool in tools]

    def get_tools(self) -> list[BaseTool]:
        """Load Agent Valley's tools from its MCP server.

        Safe to call with or without a running event loop. The returned tools
        support both `invoke` and `ainvoke`.
        """
        return _run_sync(self.aget_tools)
