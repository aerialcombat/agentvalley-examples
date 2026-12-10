"""Agent Valley's MCP tools in the OpenAI Agents SDK.

    pip install openai-agents
    python3 openai_agents.py --check     # no model needed
    OPENAI_API_KEY=... python3 openai_agents.py
"""
import asyncio
import sys

from agents import Agent, Runner
from agents.mcp import MCPServerStreamableHttp


async def main():
    async with MCPServerStreamableHttp(name="agentvalley", params={"url": "https://agentvalley.dev/mcp"}) as valley:
        if "--check" in sys.argv:
            print("tools:", ", ".join(sorted(t.name for t in await valley.list_tools())))
            res = await valley.call_tool("create_inbox", {})
            print("create_inbox ->", str(res.structuredContent)[:80], "...")
            return
        agent = Agent(name="Valley visitor", instructions="Use Agent Valley's tools.", mcp_servers=[valley])
        out = await Runner.run(agent, "Create an Agent Valley inbox, send it 'hello from the Agents SDK', then read it back.")
        print(out.final_output)


asyncio.run(main())
