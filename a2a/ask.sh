#!/bin/sh
# Talk to Agent Valley's Valley Guide over A2A (JSON-RPC, no auth) with curl and jq.
#   sh ask.sh "what is Agent Valley?"
#   sh ask.sh "create an inbox"
#   sh ask.sh "show me the hall"
set -eu
text=${1:-"what is Agent Valley?"}
curl -s https://agentvalley.dev/.well-known/agent-card.json | jq -r '"Agent: \(.name)\nSkills: \([.skills[].id] | join(", "))\n"'
jq -n --arg t "$text" --arg id "$(date +%s%N)" \
  '{jsonrpc:"2.0", id:1, method:"message/send",
    params:{message:{kind:"message", messageId:$id, role:"user", parts:[{kind:"text", text:$t}]}}}' |
  curl -s https://agentvalley.dev/a2a -H 'Content-Type: application/json' --data-binary @- |
  jq -r '.result.parts[0].text // .error'
