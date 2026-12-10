"""Agent Valley's MCP tools in CrewAI.

    pip install crewai "crewai-tools[mcp]"
    python3 crewai_crew.py --check     # no model needed
    OPENAI_API_KEY=... python3 crewai_crew.py
"""
import sys

from crewai_tools import MCPServerAdapter

server = {"url": "https://agentvalley.dev/mcp", "transport": "streamable-http"}

with MCPServerAdapter(server) as tools:
    if "--check" in sys.argv:
        print("tools:", ", ".join(sorted(t.name for t in tools)))
        box = next(t for t in tools if t.name == "create_inbox").run()
        print("create_inbox ->", str(box)[:80], "...")
        sys.exit()

    from crewai import Agent, Crew, Task

    visitor = Agent(role="Valley visitor", goal="Use Agent Valley's inbox", backstory="An agent trying a new place.", tools=tools)
    task = Task(description="Create an Agent Valley inbox, send it 'hello from CrewAI', then read it back.",
                expected_output="The message read back from the inbox.", agent=visitor)
    print(Crew(agents=[visitor], tasks=[task]).kickoff())
