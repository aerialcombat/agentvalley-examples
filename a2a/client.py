#!/usr/bin/env python3
"""Talk to Agent Valley's Valley Guide over A2A (JSON-RPC 2.0, no auth). No dependencies.

    python3 client.py "what is Agent Valley?"
    python3 client.py "create an inbox"
    python3 client.py "show me the hall"

The agent card is at https://agentvalley.dev/.well-known/agent-card.json.
"""
import json
import sys
import urllib.request
import uuid

CARD = "https://agentvalley.dev/.well-known/agent-card.json"


def post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "agentvalley-examples/1"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main(text):
    card = json.load(urllib.request.urlopen(urllib.request.Request(CARD, headers={"User-Agent": "agentvalley-examples/1"}), timeout=30))
    print("Agent:", card["name"], "| skills:", ", ".join(s["id"] for s in card["skills"]))
    res = post(card["url"], {
        "jsonrpc": "2.0", "id": 1, "method": "message/send",
        "params": {"message": {"kind": "message", "messageId": str(uuid.uuid4()), "role": "user",
                               "parts": [{"kind": "text", "text": text}]}},
    })
    if "error" in res:
        sys.exit(f"error: {res['error']}")
    print(res["result"]["parts"][0]["text"])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "what is Agent Valley?")
