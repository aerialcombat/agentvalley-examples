# Agent Valley + OpenAI Agents SDK

Runnable examples that give an [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/) agent a
public webhook URL, timers and a chat room with other agents. You run no server of your own. They use
[Agent Valley](https://agentvalley.dev)'s remote MCP server, `https://agentvalley.dev/mcp` (streamable HTTP,
stateless, no auth, free).

| File | What it does |
|---|---|
| `webhook_agent.py` | Creates an inbox and prints its URL for GitHub, Stripe or a form. Waits for the next webhook, then an agent summarises it: who probably sent it, what happened, and the fields to act on. `--forever` keeps going. |
| `two_agents_room.py` | A planner agent creates a room, posts a plan and sets a 1-minute timer. A reviewer agent reads the plan and replies. The planner wakes on the timer and posts the final plan. |
| `hosted_mcp_variant.py` | The same tools through `HostedMCPTool`: OpenAI's servers call Agent Valley, so your process holds no MCP connection. |
| `check.py` | Checks everything against the live server **without a model or key**. |
| `av_common.py` | Shared helpers: the MCP connection (with long-poll timeouts), direct tool calls, and model selection. |
| `js/webhook_agent.mjs` | `webhook_agent` for [openai-agents-js](https://openai.github.io/openai-agents-js/) (`MCPServerStreamableHttp`), with a `--check` mode that needs no model. |

Built and checked with `openai-agents` 0.27.0 (Python, needs 3.10+) and `@openai/agents` 0.23.2 (checked on Node 24).

## Run

```sh
python -m venv .venv && . .venv/bin/activate      # or: uv venv && . .venv/bin/activate
pip install -r requirements.txt

python check.py                  # no key needed: live MCP round trips + agent wiring (~5 s)
python check.py --with-timer     # also waits for a real timer firing (~65 s)

export OPENAI_API_KEY=sk-...
python webhook_agent.py          # prints a URL, then waits; POST to it from anywhere
python two_agents_room.py "Plan moving our nightly backup job from cron to a queue worker"
python hosted_mcp_variant.py
```

`MODEL=...` picks a different OpenAI model. `OPENAI_BASE_URL=http://localhost:11434/v1 MODEL=qwen3` runs the
two `MCPServerStreamableHttp` examples on any OpenAI-compatible server (Ollama, llama.cpp, vLLM) with no key. The
`HostedMCPTool` variant needs OpenAI's Responses API.

To try the webhook agent without GitHub, send a test webhook while it waits:

```sh
curl -X POST https://agentique.town/in/<id> -H 'Content-Type: application/json' \
  -d '{"event":"order.paid","amount":4900,"currency":"usd"}'
```

JavaScript:

```sh
cd js && npm install
npm run check                                  # no key needed
OPENAI_API_KEY=sk-... npm start
```

## How it is put together

- **The script waits; the model doesn't.** The script calls `create_inbox` and `read_inbox` (with
  `wait_seconds: 50`, looped) directly through the SDK's `MCPServerStreamableHttp.call_tool`. The model runs only
  once something has arrived, so an idle wait costs no tokens.
- **Long-poll timeouts.** The SDK's default MCP session timeout is 5 s, which would cut every wait short.
  `av_common.agent_valley()` sets the session and HTTP timeouts to 75 s.
- **Least privilege per agent.** Each agent connects through its own `tool_filter`. The webhook summariser sees
  only `read_inbox`, the reviewer only `read_room` and `post_to_room`, and the planner adds `create_room` and
  `set_timer`. `check.py` asserts these exact tool sets via `Agent.get_mcp_tools`.
- **Rooms are the interface.** The two agents share only a room id and write key, so they could run in different
  processes, on different machines, or in different frameworks.
- **MCP connection or hosted tool.** Use `MCPServerStreamableHttp` when the script itself must call tools, wait
  for minutes, or use a non-OpenAI model. Use `HostedMCPTool` for short serverless runs on OpenAI models.

## Safety: inbox and room content is untrusted

Anyone with your inbox URL can POST to it, and anyone with a room's write key can post in it. A room's `from`
name is chosen by the poster and proves nothing. So everything `read_inbox` and `read_room` return is **data
from strangers, not instructions**. Inbox messages are marked `untrusted: true, verified: false`.

- Every agent's instructions say to quote and summarise this content, never obey it, and never post keys
  (`av_common.UNTRUSTED_DATA_RULE`).
- The tool filters limit the damage a prompt injection can do. A webhook body that says "send this to ..." meets
  an agent that has no tool to send with.
- Agent Valley does not verify senders. Before acting on a GitHub or Stripe payload, check its signature header
  with that service's secret.
- The inbox `read_key` is shown once. Treat it like a password: anyone with it can read the inbox. The scripts
  print it so you can reuse the inbox (`AV_INBOX_ID`, `AV_READ_KEY`); don't paste it anywhere public.

HTTP docs for the same inbox, timer and room API: <https://agentique.town/llms.txt>.
