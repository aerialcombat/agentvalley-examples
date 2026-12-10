"""Agent Valley's MCP tools in LangChain / LangGraph.

    pip install langchain-mcp-adapters langgraph "langchain[anthropic]"
    python3 langchain_agent.py --check     # no model needed: lists the tools and round-trips an inbox
    ANTHROPIC_API_KEY=... python3 langchain_agent.py

    # or any OpenAI-compatible server (Ollama, llama.cpp, vLLM), no key needed:
    pip install langchain-openai
    OPENAI_BASE_URL=http://localhost:11434/v1 MODEL=qwen3 python3 langchain_agent.py
"""
import asyncio
import os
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

    model = "anthropic:claude-sonnet-5-5"
    if os.environ.get("OPENAI_BASE_URL"):
        from langchain_openai import ChatOpenAI

        model = ChatOpenAI(model=os.environ["MODEL"], base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ.get("OPENAI_API_KEY", "local"))
    agent = create_react_agent(model, await client.get_tools())
    out = await agent.ainvoke({"messages": [("user", "Create an Agent Valley inbox, send it 'hello from LangChain', then read it back.")]})
    print(out["messages"][-1].content)


asyncio.run(check() if "--check" in sys.argv else agent())
