"""Tiny public relay: the game server pushes fort data in, the panel reads it out.

Environment: PORT, PUSH_TOKEN (long random secret), SUPPORT_EMAIL.
Data is held in memory; after a restart the next push restores it.
"""
import hmac
import json
import os
import pathlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent
TOKEN = os.environ.get("PUSH_TOKEN", "")
EMAIL = os.environ.get("SUPPORT_EMAIL", "SUPPORT_EMAIL")
LIMIT = 100_000
state = {"data": b'{"now": null, "forts": [], "lessons": []}'}


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def reply(self, status, body=b"", kind="text/plain; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")  # public, read-only data
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/data.json":
            self.reply(200, state["data"], "application/json; charset=utf-8")
        elif path in ("/privacy", "/terms"):
            text = (HERE / f"{path[1:]}.md").read_text().replace("SUPPORT_EMAIL", EMAIL)
            self.reply(200, text.encode())
        else:
            self.reply(404, b"not found")

    def do_POST(self):
        given = self.headers.get("Authorization", "").encode("latin-1", "replace")
        if self.path != "/push" or len(TOKEN) < 24 or not hmac.compare_digest(given, f"Bearer {TOKEN}".encode()):
            return self.reply(403, b"no")
        try:
            size = int(self.headers.get("Content-Length", ""))
            if not 0 < size <= LIMIT:
                raise ValueError("size")
            body = self.rfile.read(size)
            if not {"now", "forts", "lessons"} <= set(json.loads(body)):
                raise ValueError("shape")
        except (ValueError, TypeError):
            return self.reply(400, b"bad data")
        state["data"] = body
        self.reply(204)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", 8080))), Handler).serve_forever()
