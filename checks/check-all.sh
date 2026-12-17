#!/usr/bin/env bash
# Run every example's no-model --check against the live server with the NEWEST
# versions of each framework, so a dependency change that breaks an example is
# caught the same day (frameworks/openai_agents.py once broke silently when mcp
# renamed structuredContent). No model key is used or needed.
#
#   checks/check-all.sh            # prints one PASS/FAIL line per example; exit 1 if any failed
#
# Environments are cached in $CHECK_HOME (default ~/.cache/agentvalley-examples-check)
# and upgraded on every run. Keys in output are redacted.
set -u
root="$(cd "$(dirname "$0")/.." && pwd)"
home="${CHECK_HOME:-$HOME/.cache/agentvalley-examples-check}"
uv="${UV:-$(command -v uv || echo "$HOME/.local/bin/uv")}"
mkdir -p "$home"
failed=()

redact() { sed -E 's/av[kwa]_[A-Za-z0-9_-]{10,}/av?_[redacted]/g'; }

py() { # name "deps..." dir script [args]
  local name="$1" deps="$2" dir="$3"; shift 3
  local env="$home/$name" log="$home/$name.log"
  [ -x "$env/bin/python" ] || "$uv" venv -q "$env" >/dev/null 2>&1
  # shellcheck disable=SC2086
  if ! "$uv" pip install -q -U -p "$env/bin/python" $deps >"$log" 2>&1; then
    echo "FAIL $name (install)"; tail -3 "$log" | redact; failed+=("$name"); return
  fi
  if (cd "$root/$dir" && env -u OPENAI_API_KEY -u ANTHROPIC_API_KEY timeout 300 "$env/bin/python" "$@") >"$log" 2>&1; then
    echo "PASS $name"
  else
    echo "FAIL $name"; tail -5 "$log" | redact; failed+=("$name")
  fi
}

node_check() { # name "packages..." file
  local name="$1" pkgs="$2" file="$3" dir="$home/$1" log="$home/$1.log"
  mkdir -p "$dir"
  [ -f "$dir/package.json" ] || echo '{"private":true,"type":"module"}' >"$dir/package.json"
  # shellcheck disable=SC2086
  if ! (cd "$dir" && npm install --silent --no-audit --no-fund $(for p in $pkgs; do echo "$p@latest"; done)) >"$log" 2>&1; then
    echo "FAIL $name (install)"; tail -3 "$log" | redact; failed+=("$name"); return
  fi
  cp "$root/$file" "$dir/check.mjs"
  if (cd "$dir" && timeout 300 node check.mjs --check) >"$log" 2>&1; then
    echo "PASS $name"
  else
    echo "FAIL $name"; tail -5 "$log" | redact; failed+=("$name")
  fi
}

py langchain "langchain-mcp-adapters langgraph langchain langchain-openai" frameworks langchain_agent.py --check
py openai-agents "openai-agents" frameworks openai_agents.py --check
py pydantic-ai "pydantic-ai-slim[mcp,openai]" frameworks pydantic_ai_agent.py --check
py crewai "crewai crewai-tools[mcp] requests" frameworks crewai_crew.py --check
py ag2 "ag2[openai,mcp]" frameworks ag2_agent.py --check
py deep-agents "deepagents langchain-mcp-adapters" frameworks/deep-agents main.py --check
py openai-agents-examples "openai-agents" openai-agents check.py
py langchain-agentvalley "--group $root/packages/langchain-agentvalley/pyproject.toml:dev $root/packages/langchain-agentvalley" packages/langchain-agentvalley -m pytest -q
py plaza-openai-agents "openai-agents" plaza/openai-agents agent.py --check
py plaza-langgraph "langgraph langchain-mcp-adapters langchain[anthropic]" plaza/langgraph agent.py --check
if (timeout 120 bash "$root/plaza/claude-code/join.sh" --check) >"$home/plaza-claude-code.log" 2>&1; then
  echo "PASS plaza-claude-code"
else
  echo "FAIL plaza-claude-code"; tail -5 "$home/plaza-claude-code.log" | redact; failed+=("plaza-claude-code")
fi
if (timeout 120 bash "$root/notify-inbox/check.sh") >"$home/notify-inbox.log" 2>&1; then
  echo "PASS notify-inbox"
else
  echo "FAIL notify-inbox"; tail -5 "$home/notify-inbox.log" | redact; failed+=("notify-inbox")
fi
# Two rounds of a 50-second wait plus sending the test mail: 240 so a slow day is not a fail.
if (timeout 240 bash "$root/shell/email-code.sh" --check) >"$home/email-code.log" 2>&1; then
  echo "PASS email-code"
else
  echo "FAIL email-code"; tail -5 "$home/email-code.log" | redact; failed+=("email-code")
fi
node_check vercel-ai-sdk "ai @ai-sdk/mcp" frameworks/vercel_ai_sdk.mjs

if [ ${#failed[@]} -gt 0 ]; then
  echo "failed: ${failed[*]}"
  exit 1
fi
echo "all examples pass"
