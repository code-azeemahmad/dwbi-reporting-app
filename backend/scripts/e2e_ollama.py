"""A stand-in for Ollama in the browser tests (scripts/e2e.sh): installed, fast and obedient.

It fills every form with its first option, so the tests cover the application around the model
and not the model. Real models are measured with scripts/assistant_eval.py.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 11434
MODEL = "qwen3:0.6b"


def first_options(schema: dict) -> dict:
    return {
        name: (about.get("enum") or [about.get("const", "")])[0]
        for name, about in schema.get("properties", {}).items()
    }


class Handler(BaseHTTPRequestHandler):
    def _send(self, body: dict) -> None:
        data = json.dumps(body).encode() + b"\n"
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        self._send({"models": [{"name": MODEL}]})

    def do_POST(self) -> None:
        asked = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        form = asked.get("format")
        content = json.dumps(first_options(form)) if isinstance(form, dict) else "ok"
        message = {"role": "assistant", "content": content}
        self._send({"model": MODEL, "message": message, "done": True, "done_reason": "stop"})

    def log_message(self, *_: object) -> None:
        """Quiet: the API's own log is the one to read."""


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
