#!/usr/bin/env python3
"""Forward webhooks from an Agent Valley inbox to localhost: no ngrok, no tunnel, no account.

Stripe, GitHub or any service posts to your public inbox URL (https://agentique.town/in/ID);
this script long-polls the inbox and replays each request to your local server, with the same
method, path suffix, query, headers and exact body bytes, so signature checks still pass.

    export AGENTVALLEY_KEY='avk_...'                      # the inbox's read key (keep it secret)
    python3 forward.py ID http://localhost:3000/webhook   # forward until Ctrl-C

    python3 forward.py http://localhost:3000/webhook      # or use inbox.json made by `inbox.py new`

Options:
    --skip-pending   ack what is already waiting and forward only new requests
    --once           forward what is waiting, then exit (for scripts and tests)

Notes:
- A request counts as delivered once your server answers (any status, like Stripe and GitHub
  would see); then it is acked. If your server is down, the request stays in the inbox and is
  retried. The webhook sender itself always got 200 from the inbox.
- Credentials the sender attached (Authorization, cookies, token/secret headers) arrive at the
  inbox redacted and are not forwarded. Signature headers (Stripe-Signature,
  X-Hub-Signature-256, ...) are kept.
- Requests come from anyone who has the URL. Your local server must treat them as untrusted.
Docs: https://agentique.town/llms.txt  ·  Webhook tester: https://agentvalley.dev/webhook-tester
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = "https://agentique.town"
SKIP_HEADERS = {"host", "content-length", "connection", "transfer-encoding", "keep-alive", "upgrade",
                "proxy-connection", "te", "trailer", "accept-encoding"}


def api(method, path, key, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"User-Agent": "agentvalley-forward/1", "Authorization": "Bearer " + key})
    if data is not None:
        req.add_header("Content-Type", "application/json")
    while True:
        try:
            with urllib.request.urlopen(req, timeout=70) as r:
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(int(e.headers.get("Retry-After") or 5))
                continue
            if e.code in (401, 403, 404):
                sys.exit("Inbox not found or wrong key (HTTP %d). Check the inbox id and AGENTVALLEY_KEY." % e.code)
            raise


def body_bytes(req):
    body = req.get("body") or ""
    return base64.b64decode(body) if req.get("body_encoding") == "base64" else body.encode("utf-8")


def forward(msg, target):
    """Replay one inbox message to target. Returns a status line, or None if target is unreachable."""
    req = msg["request"]
    url = target + ("?" + req["query"] if req.get("query") else "")
    out = urllib.request.Request(url, data=body_bytes(req) if req["method"] not in ("GET", "HEAD") else None,
                                 method=req["method"])
    for k, v in (req.get("headers") or {}).items():
        if k.lower() in SKIP_HEADERS or v == "[redacted]":
            continue
        out.add_header(k, v)
    out.add_header("X-AgentValley-Seq", str(msg["seq"]))
    start = time.time()
    try:
        with urllib.request.urlopen(out, timeout=30) as r:
            status = r.status
    except urllib.error.HTTPError as e:
        status = e.code
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        print("  ! %s unreachable (%s); will retry" % (target, getattr(e, "reason", e)), file=sys.stderr)
        return None
    return "#%d %s %s -> %d (%d ms)" % (msg["seq"], req["method"], url, status, (time.time() - start) * 1000)


def main(argv):
    flags = {a for a in argv if a.startswith("--")}
    args = [a for a in argv if not a.startswith("--")]
    if flags - {"--skip-pending", "--once"} or len(args) not in (1, 2):
        sys.exit(__doc__)
    if len(args) == 2:
        inbox_id, target = args
        key = os.environ.get("AGENTVALLEY_KEY") or sys.exit("Set AGENTVALLEY_KEY to the inbox's read key.")
    else:
        target = args[0]
        with open("inbox.json") as f:
            state = json.load(f)
        inbox_id, key = state["id"], state["read_key"]
    print("Forwarding %s/in/%s -> %s  (Ctrl-C to stop)" % (BASE, inbox_id, target))
    if "--skip-pending" in flags:
        page = api("GET", "/inboxes/%s/messages?max_body=0" % inbox_id, key)
        while page["messages"]:
            api("POST", "/inboxes/%s/ack" % inbox_id, key, {"upto": page["next_cursor"]})
            page = api("GET", "/inboxes/%s/messages?max_body=0" % inbox_id, key)
    backoff = 1
    while True:
        page = api("GET", "/inboxes/%s/%s" % (inbox_id, "messages" if "--once" in flags else "wait?timeout=50"), key)
        for msg in page["messages"]:
            line = forward(msg, target)
            if line is None:  # local server down: keep it in the inbox and retry
                if "--once" in flags:
                    sys.exit(1)
                time.sleep(backoff)
                backoff = min(backoff * 2, 30)
                break
            backoff = 1
            print(line, flush=True)
            api("POST", "/inboxes/%s/ack" % inbox_id, key, {"upto": msg["seq"]})
        else:
            if "--once" in flags and not page.get("more"):
                return


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except KeyboardInterrupt:
        pass
