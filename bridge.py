"""
bridge.py
Roblox → CC Bridge Server
Run with: python bridge.py
Listens on port 8080.
  POST /update  ← Roblox LocalScript pushes part data here
  GET  /latest  ← CC computer polls this for the latest snapshot
"""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json, time

latest_snapshot = {"parts": [], "cam": {}, "timestamp": 0}

class BridgeHandler(BaseHTTPRequestHandler):

    def do_POST(self):
        if self.path == "/update":
            length = int(self.headers.get("Content-Length", 0))
            body   = self.rfile.read(length)
            try:
                data = json.loads(body)
                data["timestamp"] = time.time()
                global latest_snapshot
                latest_snapshot = data
                self._respond(200, {"ok": True})
            except Exception as e:
                self._respond(400, {"error": str(e)})
        else:
            self._respond(404, {"error": "not found"})

    def do_GET(self):
        if self.path == "/latest":
            self._respond(200, latest_snapshot)
        else:
            self._respond(404, {"error": "not found"})

    def _respond(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type",   "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    # Silence default request logging — uncomment if you want verbose logs
    def log_message(self, format, *args):
        pass

if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 8080), BridgeHandler)
    print("[Bridge] Running on http://0.0.0.0:8080")
    print("[Bridge] POST /update  — Roblox pushes here")
    print("[Bridge]  GET /latest  — CC polls here")
    print("[Bridge] Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Bridge] Stopped.")
