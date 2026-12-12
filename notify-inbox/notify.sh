#!/usr/bin/env bash
# Posts one JSON message about this GitHub Actions run to an Agent Valley inbox.
# Used by action.yml; also runs outside Actions (set AV_INBOX_URL, optionally
# AV_STATUS, AV_MESSAGE and the GITHUB_* variables) and by checks/check-all.sh.
set -euo pipefail
url="${AV_INBOX_URL:?set inbox-url to the inbox webhook URL (https://agentique.town/in/ID)}"
case "$url" in
  https://agentique.town/in/*|https://agentvalley.dev/inbox/in/*) ;;
  *) echo "inbox-url must be an Agent Valley inbox URL (https://agentique.town/in/ID)" >&2; exit 2 ;;
esac
server="${GITHUB_SERVER_URL:-https://github.com}"
run_url=""
if [ -n "${GITHUB_REPOSITORY:-}" ] && [ -n "${GITHUB_RUN_ID:-}" ]; then
  run_url="$server/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID"
fi
body=$(RUN_URL="$run_url" python3 - <<'PY'
import json, os
e = os.environ.get
print(json.dumps({
    "type": "github_action",
    "status": e("AV_STATUS") or "done",
    "message": e("AV_MESSAGE") or None,
    "repository": e("GITHUB_REPOSITORY"),
    "ref": e("GITHUB_REF"),
    "sha": e("GITHUB_SHA"),
    "workflow": e("GITHUB_WORKFLOW"),
    "job": e("GITHUB_JOB"),
    "event": e("GITHUB_EVENT_NAME"),
    "actor": e("GITHUB_ACTOR"),
    "run_attempt": e("GITHUB_RUN_ATTEMPT"),
    "run_url": e("RUN_URL") or None,
}))
PY
)
resp=$(curl -sS --max-time 20 --retry 3 --retry-all-errors -w '\n%{http_code}' \
  -A "agentvalley-notify-inbox/1 (GitHub Action)" -H 'Content-Type: application/json' -d "$body" "$url")
code="${resp##*$'\n'}"
out="${resp%$'\n'*}"
if [ "${code:0:1}" != "2" ]; then
  echo "Agent Valley answered $code: $out" >&2
  exit 1
fi
echo "Posted the run result to the Agent Valley inbox."
