"""Live end-to-end checks for forward.py (makes and deletes a real inbox). Run: python3 python/forward_e2e.py"""
import http.server, json, os, subprocess, sys, threading, urllib.request, hashlib
import time
FWD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "forward.py")
got = []
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        got.append((self.command, self.path, dict(self.headers), self.rfile.read(n)))
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    do_PUT = do_POST
    def log_message(self, *a): pass
srv = http.server.HTTPServer(("127.0.0.1", 0), H); port = srv.server_port
threading.Thread(target=srv.serve_forever, daemon=True).start()
def call(m, url, body=None, hdr={}):
    r = urllib.request.Request(url, data=body, method=m, headers={"User-Agent": "fwd-e2e", **hdr})
    with urllib.request.urlopen(r, timeout=30) as x: return x.status, x.read()
_, b = call("POST", "https://agentique.town/inboxes"); ib = json.loads(b)
iid, key = ib["id"], ib["read_key"]
env = dict(os.environ, AGENTVALLEY_KEY=key)
def run(*args, target=None):
    p = subprocess.run([sys.executable, FWD, iid, target or f"http://127.0.0.1:{port}/hook", *args], env=env, capture_output=True, text=True, timeout=120)
    assert key not in p.stdout + p.stderr, "key leaked to output"
    return p
try:
    j = b'{"id":"evt_1","type":"payment_intent.succeeded","amount":1200}'
    call("POST", f"https://agentique.town/in/{iid}?source=stripe", j, {"Content-Type": "application/json", "Stripe-Signature": "t=1,v1=abc", "Authorization": "Bearer sendersecret"})
    raw = bytes(range(256))
    call("PUT", f"https://agentique.town/in/{iid}", raw, {"Content-Type": "text/plain"})
    # server down: --once must fail and leave messages in the inbox
    p = run("--once", target="http://127.0.0.1:9/hook"); print("down exit", p.returncode)
    p = run("--once"); print(p.stdout.strip()); print("exit", p.returncode)
    m1, m2 = got
    print("1:", m1[0], m1[1], "sig kept:", m1[2].get("Stripe-Signature") == "t=1,v1=abc", "auth dropped:", "Authorization" not in m1[2], "bytes exact:", m1[3] == j, "ctype:", m1[2].get("Content-Type"))
    print("2:", m2[0], m2[1], "binary exact:", m2[3] == raw)
    p = run("--once"); print("rerun forwarded again:", len(got) > 2)
    call("POST", f"https://agentique.town/in/{iid}", b'{"old":1}', {"Content-Type": "application/json"})
    p = run("--once", "--skip-pending"); print("skip-pending forwarded old:", len(got) > 2)
finally:
    call("DELETE", f"https://agentique.town/inboxes/{iid}", None, {"Authorization": "Bearer " + key})

# --- long-poll mode ---
got = []
class W(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        got.append((time.time(), self.rfile.read(int(self.headers.get("Content-Length") or 0))))
        self.send_response(204); self.end_headers()
    def log_message(self, *a): pass
srv = http.server.HTTPServer(("127.0.0.1", 0), W)
threading.Thread(target=srv.serve_forever, daemon=True).start()
def call(m, url, body=None, hdr={}):
    r = urllib.request.Request(url, data=body, method=m, headers={"User-Agent": "fwd-e2e", **hdr})
    with urllib.request.urlopen(r, timeout=30) as x: return x.read()
ib = json.loads(call("POST", "https://agentique.town/inboxes")); iid, key = ib["id"], ib["read_key"]
p = subprocess.Popen([sys.executable, FWD, iid, f"http://127.0.0.1:{srv.server_port}/"], env=dict(os.environ, AGENTVALLEY_KEY=key), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    time.sleep(3)
    sent = time.time()
    call("POST", f"https://agentique.town/in/{iid}", b'{"live":true}', {"Content-Type": "application/json"})
    for _ in range(100):
        if got: break
        time.sleep(0.1)
    print("forwarded while waiting:", bool(got), "latency %.2fs" % (got[0][0] - sent) if got else "")
finally:
    p.terminate(); out = p.communicate(timeout=10)[0]
    print("key in output:", key in out)
    call("DELETE", f"https://agentique.town/inboxes/{iid}", None, {"Authorization": "Bearer " + key})
