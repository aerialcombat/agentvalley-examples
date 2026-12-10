"""Agent Valley's MCP tools in AG2 (v1, the `ag2` package).

    pip install "ag2[openai,mcp]"
    python3 ag2_agent.py --check     # no model needed: a scripted model calls create_inbox through MCPToolkit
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
    # A scripted model (no key): the agent calls create_inbox through MCPToolkit, then says "done".
    from ag2.events import ToolCallEvent, ToolResultEvent
    from ag2.testing import TestConfig

    agent = Agent("valley_visitor", "Use Agent Valley's tools.", tools=[valley],
                  config=TestConfig(ToolCallEvent("create_inbox"), "done"))
    reply = await agent.ask("Create an Agent Valley inbox.")
    for e in await reply.context.stream.history.get_events():
        if isinstance(e, ToolResultEvent):
            print(e.name, "->", str(e.result)[:100], "...")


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
