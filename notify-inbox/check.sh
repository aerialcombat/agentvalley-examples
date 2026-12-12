#!/usr/bin/env bash
# Live check of the Action's script: make an inbox, post a fake run result to it
# with notify.sh, read it back, delete the inbox. Exit 0 only if it arrived intact.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
j=$(curl -sS --max-time 20 -X POST https://agentique.town/inboxes)
id=$(printf '%s' "$j" | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
key=$(printf '%s' "$j" | python3 -c 'import json,sys;print(json.load(sys.stdin)["read_key"])')
trap 'curl -sS --max-time 20 -X DELETE -H "Authorization: Bearer $key" "https://agentique.town/inboxes/$id" >/dev/null' EXIT
AV_INBOX_URL="https://agentique.town/in/$id" AV_STATUS=failure AV_MESSAGE="check run" \
  GITHUB_REPOSITORY=example/repo GITHUB_RUN_ID=1 GITHUB_SHA=0123abc bash "$here/notify.sh"
curl -sS --max-time 60 -H "Authorization: Bearer $key" "https://agentique.town/inboxes/$id/wait?timeout=20" | python3 -c '
import json, sys
m = json.load(sys.stdin)["messages"][0]["request"]
b = m["json"]
assert b["type"] == "github_action" and b["status"] == "failure" and b["sha"] == "0123abc", b
assert b["run_url"] == "https://github.com/example/repo/actions/runs/1", b
assert m["headers"]["user-agent"].startswith("agentvalley-notify-inbox/"), m["headers"]
print("notify-inbox: run result arrived intact")'
