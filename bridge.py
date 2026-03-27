"""
bridge.py
Roblox → CC Bridge Server — Render.com hosted version
======================================================

Deploy to Render as a Python web service.
  Build command:  (leave blank, no deps beyond stdlib)
  Start command:  python bridge.py

Endpoints:
  POST /update  ← Roblox LocalScript pushes part data here
  GET  /latest  ← CC computer polls this for the latest snapshot
  GET  /ping    ← health check / keep-alive (hit this in browser first)

Render gives you a URL like:
  https://your-service-name.onrender.com

Put that in BRIDGE_URL in both roblox_stream.lua and roblox_bridge.lua.

NOTE: Render's free tier uses a shared IP. The snapshot is public —
don't send anything sensitive. For a private bridge, add a shared
secret key check (see AUTH_KEY below).
"""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json, time, os, threading

# ── Optional shared secret ────────────────────────────────────────────────────
# Set AUTH_KEY as an environment variable in Render's dashboard.
# If set, every request must include the header:  X-Bridge-Key: <your_key>
# Leave blank (or don't set the env var) to disable auth entirely.
AUTH_KEY = os.environ.get("AUTH_KEY", "")

# ── State ─────────────────────────────────────────────────────────────────────
# Protected by a lock since Render may use multiple threads.
_lock            = threading.Lock()
latest_snapshot  = {"parts": [], "cam": {}, "timestamp": 0}

# ── Handler ───────────────────────────────────────────────────────────────────

class BridgeHandler(BaseHTTPRequestHandler):

    def _check_auth(self):
        """Returns True if auth passes (or auth is disabled)."""
        if not AUTH_KEY:
            return True
        return self.headers.get("X-Bridge-Key", "") == AUTH_KEY

    def do_OPTIONS(self):
        """Handle CORS preflight — Roblox doesn't send these but browsers do."""
        self.send_response(204)
        self._cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        if not self._check_auth():
            self._respond(403, {"error": "forbidden"})
            return

        if self.path == "/update":
            length = int(self.headers.get("Content-Length", 0))
            body   = self.rfile.read(length)
            try:
                data = json.loads(body)
                data["timestamp"] = time.time()
                with _lock:
                    global latest_snapshot
                    latest_snapshot = data
                self._respond(200, {"ok": True, "parts": len(data.get("parts", []))})
            except Exception as e:
                self._respond(400, {"error": str(e)})
        else:
            self._respond(404, {"error": "not found"})

    def do_GET(self):
        if not self._check_auth():
            self._respond(403, {"error": "forbidden"})
            return

        if self.path == "/latest":
            with _lock:
                snap = dict(latest_snapshot)
            self._respond(200, snap)

        elif self.path == "/ping":
            self._respond(200, {
                "ok":        True,
                "timestamp": time.time(),
                "parts":     len(latest_snapshot.get("parts", [])),
            })

        else:
            self._respond(404, {"error": "not found"})

    def _cors_headers(self):
        self.send_header("Access-Control-Allow-Origin",  "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Bridge-Key")

    def _respond(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type",   "application/json")
        self.send_header("Content-Length", str(len(body)))
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        # Render streams stdout — concise log line
        print(f"[Bridge] {self.command} {self.path} → {format % args}")

# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Render sets PORT automatically — fall back to 8080 for local testing
    port   = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), BridgeHandler)
    print(f"[Bridge] Running on port {port}")
    print(f"[Bridge] Auth: {'ENABLED' if AUTH_KEY else 'DISABLED (set AUTH_KEY env var to enable)'}")
    print(f"[Bridge] POST /update  — Roblox pushes here")
    print(f"[Bridge]  GET /latest  — CC polls here")
    print(f"[Bridge]  GET /ping    — health check")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Bridge] Stopped.")
