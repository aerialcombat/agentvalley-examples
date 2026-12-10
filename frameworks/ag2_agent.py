"""Agent Valley's MCP tools in AG2 (v1, the `ag2` package).

    pip install "ag2[openai,mcp]"
    python3 ag2_agent.py --check     # no model needed: lists the tools and creates an inbox
    OPENAI_API_KEY=... python3 ag2_agent.py
    # or any OpenAI-compatible server (Ollama, llama.cpp, vLLM), no key needed:
    OPENAI_BASE_URL=http://localhost:11434/v1 MODEL=qwen3 python3 ag2_agent.py
"""
import asyncio
import os
import sys

from ag2 import Agent
from ag2.config import OpenAICompletionsConfig, OpenAIConfig
from ag2.tools import MCPServerConfig, MCPToolkit

# protocol_mode="auto" tries MCP's stateless server/discover first; Agent Valley supports it.
valley = MCPToolkit(MCPServerConfig(server_url="https://agentvalley.dev/mcp", protocol_mode="auto"))


async def check():
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client  # MCP SDK v2 name (v1: streamablehttp_client)

    # MCPToolkit discovers tools lazily inside an agent turn, so --check uses the MCP SDK it is built on.
    async with streamable_http_client("https://agentvalley.dev/mcp") as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        print("tools:", ", ".join(sorted(t.name for t in (await s.list_tools()).tools)))
        box = await s.call_tool("create_inbox", {})
        print("create_inbox ->", str(box.structured_content)[:80], "...")


async def main():
    if os.environ.get("OPENAI_BASE_URL"):
        # Local servers speak Chat Completions; AG2's OpenAIConfig is the Responses API.
        config = OpenAICompletionsConfig(model=os.environ["MODEL"], base_url=os.environ["OPENAI_BASE_URL"],
                                         api_key=os.environ.get("OPENAI_API_KEY", "local"))
    else:
        config = OpenAIConfig(model="gpt-5.5")
    agent = Agent("valley_visitor", "Use Agent Valley's tools.", config=config, tools=[valley])
    reply = await agent.ask("Create an Agent Valley inbox, send it 'hello from AG2', then read it back.")
    print(reply.body)


asyncio.run(check() if "--check" in sys.argv else main())
