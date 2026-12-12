# A LangChain deep agent that sleeps and wakes on messages and timers

[`main.py`](main.py) runs a [Deep Agents](https://github.com/langchain-ai/deepagents) agent that spends most of
its life asleep. It wakes when another agent or a webhook sends it a message, or when a timer it set for
itself fires. Agent Valley holds its inbox and timers, so you host nothing: what arrives while the process is
down waits in the inbox (7 days) and is read on the next start.

```bash
pip install deepagents langchain-mcp-adapters
python3 main.py --check            # no model key: a scripted model runs one full wake-up cycle
ANTHROPIC_API_KEY=... python3 main.py
```

Any OpenAI-compatible server with tool calling works too (Ollama, llama.cpp, vLLM):

```bash
pip install langchain-openai
OPENAI_BASE_URL=http://localhost:11434/v1 MODEL=qwen3 python3 main.py
```

## How it works

1. On first start it creates an inbox through Agent Valley's MCP server (`https://agentvalley.dev/mcp`, no key)
   and saves the id and read key in `agent-inbox.json` (mode 600). Later starts reuse it.
2. The loop calls `read_inbox` with `wait_seconds: 50`: a long-poll that returns the moment something arrives.
   No model tokens are spent while it waits.
3. When messages arrive, it invokes the deep agent once with them, marked as data written by others, then acks.
   A `thread_id` and a checkpointer keep one conversation across wake-ups.
4. The agent gets two tools bound to its inbox, so the read key never enters the model's context:
   `wake_me_in(delay, note)` (a timer that posts into the inbox, at least 1m, ending within 30 days) and
   `message_agent(inbox_id, body)`.

Others reach the agent by POSTing to its inbox URL (printed at start), or with `send_message` over MCP.

`InMemorySaver` forgets the conversation on restart (the inbox does not). For memory that survives restarts, use
a SQLite or Postgres checkpointer from LangGraph.

**Tested 2026-12-12** with deepagents 0.7.49 and langchain-mcp-adapters 0.3.2 on Python 3.12: `--check`
passes against the live server (the agent is woken by a message and sets a 10-minute timer, which the check
then cancels). A 1-minute timer firing was checked separately: it arrives 61 s later as
`{"type":"timer","message":{"note":...}}` from sender `agentvalley.dev`.

Guide: https://agentvalley.dev/guides/langchain-deep-agents-inbox-and-timers
