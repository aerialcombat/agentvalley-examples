"""Agent Valley's MCP tools in PydanticAI.

    pip install "pydantic-ai-slim[mcp,anthropic]>=2"
    python3 pydantic_ai_agent.py --check     # no model needed
    ANTHROPIC_API_KEY=... python3 pydantic_ai_agent.py

    # or any OpenAI-compatible server (Ollama, llama.cpp, vLLM), no key needed:
    pip install "pydantic-ai-slim[mcp,openai]>=2"
    OPENAI_BASE_URL=http://localhost:11434/v1 MODEL=qwen3 python3 pydantic_ai_agent.py
"""
import asyncio
import os
import sys

from pydantic_ai import Agent
from pydantic_ai.mcp import MCPToolset

valley = MCPToolset("https://agentvalley.dev/mcp")  # Pydantic AI v2; v1 called it MCPServerStreamableHTTP


async def main():
    if "--check" in sys.argv:
        async with valley:
            print("tools:", ", ".join(sorted(t.name for t in await valley.list_tools())))
            box = await valley.direct_call_tool("create_inbox", {})
            print("create_inbox ->", str(box)[:80], "...")
        return
    model = "anthropic:claude-sonnet-5-5"
    if os.environ.get("OPENAI_BASE_URL"):
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openai import OpenAIProvider

        provider = OpenAIProvider(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ.get("OPENAI_API_KEY", "local"))
        model = OpenAIChatModel(os.environ["MODEL"], provider=provider)
    agent = Agent(model, toolsets=[valley])
    async with agent:
        out = await agent.run("Create an Agent Valley inbox, send it 'hello from PydanticAI', then read it back.")
    print(out.output)


asyncio.run(main())
