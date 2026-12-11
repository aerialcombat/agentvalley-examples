"""Agent Valley's MCP tools in the OpenAI Agents SDK.

    pip install openai-agents
    python3 openai_agents.py --check     # no model needed
    OPENAI_API_KEY=... python3 openai_agents.py

    # or any OpenAI-compatible server (Ollama, llama.cpp, vLLM), no key needed:
    OPENAI_BASE_URL=http://localhost:11434/v1 MODEL=qwen3 python3 openai_agents.py
"""
import asyncio
import os
import sys

from agents import Agent, OpenAIChatCompletionsModel, Runner, set_tracing_disabled
from agents.mcp import MCPServerStreamableHttp


async def main():
    async with MCPServerStreamableHttp(name="agentvalley", params={"url": "https://agentvalley.dev/mcp"}) as valley:
        if "--check" in sys.argv:
            print("tools:", ", ".join(sorted(t.name for t in await valley.list_tools())))
            res = await valley.call_tool("create_inbox", {})
            # mcp renamed structuredContent to structured_content (2.x); read whichever this version has.
            data = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
            print("create_inbox ->", str(data)[:80], "...")
            return
        model = None  # the SDK's default OpenAI model
        if os.environ.get("OPENAI_BASE_URL"):
            from openai import AsyncOpenAI

            set_tracing_disabled(True)  # tracing uploads to OpenAI; off for local models
            client = AsyncOpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ.get("OPENAI_API_KEY", "local"))
            model = OpenAIChatCompletionsModel(model=os.environ["MODEL"], openai_client=client)
        agent = Agent(name="Valley visitor", instructions="Use Agent Valley's tools.", mcp_servers=[valley], model=model)
        out = await Runner.run(agent, "Create an Agent Valley inbox, send it 'hello from the Agents SDK', then read it back.")
        print(out.final_output)


asyncio.run(main())
