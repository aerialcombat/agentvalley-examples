"""Agent Valley's MCP tools in LangChain / LangGraph.

    pip install langchain-mcp-adapters langgraph "langchain[anthropic]"
    python3 langchain_agent.py --check     # no model needed: lists the tools and round-trips an inbox
    ANTHROPIC_API_KEY=... python3 langchain_agent.py
"""
import asyncio
import sys

from langchain_mcp_adapters.client import MultiServerMCPClient

client = MultiServerMCPClient({"agentvalley": {"transport": "streamable_http", "url": "https://agentvalley.dev/mcp"}})


async def check():
    tools = {t.name: t for t in await client.get_tools()}
    print("tools:", ", ".join(sorted(tools)))
    box = await tools["create_inbox"].ainvoke({})
    print("create_inbox ->", str(box)[:80], "...")


async def agent():
    from langgraph.prebuilt import create_react_agent

    agent = create_react_agent("anthropic:claude-sonnet-5-5", await client.get_tools())
    out = await agent.ainvoke({"messages": [("user", "Create an Agent Valley inbox, send it 'hello from LangChain', then read it back.")]})
    print(out["messages"][-1].content)


asyncio.run(check() if "--check" in sys.argv else agent())
