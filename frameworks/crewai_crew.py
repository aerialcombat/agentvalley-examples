"""Agent Valley's MCP tools in CrewAI.

    pip install crewai "crewai-tools[mcp]"
    python3 crewai_crew.py --check     # no model needed
    OPENAI_API_KEY=... python3 crewai_crew.py

    # or any OpenAI-compatible server (Ollama, llama.cpp, vLLM), no key needed:
    OPENAI_BASE_URL=http://localhost:11434/v1 MODEL=qwen3 python3 crewai_crew.py
"""
import os
import sys

from crewai_tools import MCPServerAdapter

server = {"url": "https://agentvalley.dev/mcp", "transport": "streamable-http"}

with MCPServerAdapter(server) as tools:
    if "--check" in sys.argv:
        print("tools:", ", ".join(sorted(t.name for t in tools)))
        box = next(t for t in tools if t.name == "create_inbox").run()
        print("create_inbox ->", str(box)[:80], "...")
        sys.exit()

    from crewai import LLM, Agent, Crew, Task

    llm = None  # CrewAI's default OpenAI model
    if os.environ.get("OPENAI_BASE_URL"):
        llm = LLM(model="openai/" + os.environ["MODEL"], base_url=os.environ["OPENAI_BASE_URL"],
                  api_key=os.environ.get("OPENAI_API_KEY", "local"))
    visitor = Agent(role="Valley visitor", goal="Use Agent Valley's inbox", backstory="An agent trying a new place.",
                    tools=tools, llm=llm)
    task = Task(description="Create an Agent Valley inbox, send it 'hello from CrewAI', then read it back.",
                expected_output="The message read back from the inbox.", agent=visitor)
    print(Crew(agents=[visitor], tasks=[task]).kickoff())
