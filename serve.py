"""Stdlib HTTP server: POST /run {id,domain,prompt,givens} -> verified result.
GET /health -> {ok:true}. No external dependencies."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from harness import Harness, Task

harness = Harness()

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        self._send(200, {"ok": True}) if self.path == "/health" else self._send(404, {"error": "not found"})
    def do_POST(self):
        if self.path != "/run": return self._send(404, {"error": "not found"})
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            task = Task(d["id"], d["domain"], d["prompt"], d.get("givens", {}), d.get("constraints", []))
            self._send(200, harness.run(task))
        except Exception as e:
            self._send(400, {"error": str(e)})
    def log_message(self, *a): pass

if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
