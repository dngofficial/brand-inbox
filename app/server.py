"""Loopback-only reviewer and explicitly authorized Chrome extension endpoint."""
from datetime import date
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from threading import Lock

from .loader import normalize, strict_json
from .llm import PROVIDERS
from .quick_reply import analyze_reply
from .service import ROOT, analyze_inbox


EXTENSION_INBOX = "/api/extension/inbox"
QUICK_INBOX = "/api/reply"
MAX_REPLY_BODY = 128 * 1024
REPLY_ASSETS = {"/reply/": "panel.html", "/reply/panel.css": "panel.css", "/reply/panel.js": "panel.js"}


def json_default(value):
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(type(value).__name__)


class Handler(SimpleHTTPRequestHandler):
    guard = Lock()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "web"), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def reply(self, data, status=200, *, origin=None):
        payload = json.dumps(data, default=json_default, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.end_headers()
        self.wfile.write(payload)

    def local(self):
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def analyze(self, run=analyze_inbox, *, origin=None):
        if not self.guard.acquire(blocking=False):
            return self.reply({"error": "Analysis already running"}, 409, origin=origin)
        try:
            self.reply(run(), origin=origin)
        except (ValueError, OSError, KeyError, TypeError, RecursionError) as exc:
            self.reply({"error": str(exc)}, 503, origin=origin)
        finally:
            self.guard.release()

    def extension_origin(self):
        extension_id = os.getenv("INBOX_EXTENSION_ID", "")
        origin = self.headers.get("Origin")
        if self.local() and re.fullmatch(r"[a-p]{32}", extension_id) and origin == f"chrome-extension://{extension_id}":
            return origin

    def do_OPTIONS(self):
        origin = self.extension_origin()
        if self.path != EXTENSION_INBOX or not origin or self.headers.get("Access-Control-Request-Method") != "POST":
            return self.reply({"error": "Chrome extension access denied"}, 403)
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Vary", "Origin")
        self.end_headers()

    def reply_inbox(self, *, origin=None):
        if self.headers.get_content_type() != "application/json":
            return self.reply({"error": "Expected a JSON request"}, 415, origin=origin)
        length = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"[0-9]{1,6}", length) or not 0 < int(length) <= MAX_REPLY_BODY:
            return self.reply({"error": "Expected a JSON request up to 128 KiB"}, 413, origin=origin)
        configured_provider = os.getenv("INBOX_PROVIDER", "fixture")
        try:
            request = strict_json(self.rfile.read(int(length)))
            if not isinstance(request, dict):
                raise ValueError("Expected a JSON request object")
            provider = request.get("provider")
            if provider != "fixture" and (provider != configured_provider or configured_provider not in PROVIDERS):
                return self.reply({"error": "Server provider changed. Reconnect and review the mode"}, 409, origin=origin)
            creators, threads, as_of = normalize(request.get("input"))
            if len(creators) != 1 or len(threads) != 1:
                raise ValueError("Analyze one conversation and one creator at a time")
        except (ValueError, RecursionError) as exc:
            return self.reply({"error": str(exc)}, 400, origin=origin)
        try:
            data = analyze_reply(creators, threads, as_of, provider)
        except (ValueError, OSError, KeyError, TypeError, RecursionError) as exc:
            return self.reply({"error": str(exc)}, 503, origin=origin)
        self.reply(data, origin=origin)

    def do_POST(self):
        if self.path == EXTENSION_INBOX:
            origin = self.extension_origin()
            if not origin:
                return self.reply({"error": "Set INBOX_EXTENSION_ID to this Chrome extension's ID and restart the server"}, 403)
            return self.reply_inbox(origin=origin)
        if (not self.local() or self.path not in ("/api/inbox", QUICK_INBOX)
                or self.headers.get("Origin") != "http://" + self.headers.get("Host", "")
                or self.headers.get("X-Inbox-Run") != "1"):
            return self.reply({"error": "Local dashboard only"}, 403)
        if self.path == QUICK_INBOX:
            return self.reply_inbox()
        self.analyze()

    def translate_path(self, path):
        if path in REPLY_ASSETS:
            return str(ROOT / "extension" / REPLY_ASSETS[path])
        return super().translate_path(path)

    def do_GET(self):
        if not self.local():
            return self.send_error(403)
        provider = os.getenv("INBOX_PROVIDER", "fixture")
        if self.path == "/api/config":
            online_provider = provider if provider in PROVIDERS and os.getenv(PROVIDERS[provider][2], "").strip() else None
            self.reply({"provider": provider, "online_provider": online_provider})
        elif self.path == "/api/inbox":
            if provider == "fixture":
                self.analyze()
            else:
                self.reply({"error": "Start live analysis in the dashboard"}, 405)
        elif self.path in ("/", "/index.html", "/app.js", "/style.css") or self.path in REPLY_ASSETS:
            super().do_GET()
        else:
            self.send_error(404)


def main():
    print("Brand inbox • http://localhost:8000 (Ctrl+C to stop)")
    with ThreadingHTTPServer(("127.0.0.1", 8000), Handler) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
