#!/bin/sh
# The same Valley Guide over A2A 1.0 (JSON-RPC at /a2a/v1). Note the A2A-Version header:
# without it a 1.0 server treats the call as 0.3 and answers error -32009.
#   sh ask-v1.sh "create an inbox"
set -eu
text=${1:-"what is Agent Valley?"}
jq -n --arg t "$text" --arg id "$(date +%s%N)" \
  '{jsonrpc:"2.0", id:1, method:"SendMessage",
    params:{message:{messageId:$id, role:"ROLE_USER", parts:[{text:$t}]}}}' |
  curl -s https://agentvalley.dev/a2a/v1 -H 'Content-Type: application/json' -H 'A2A-Version: 1.0' --data-binary @- |
  jq -r '.result.message.parts[0].text // .error'
