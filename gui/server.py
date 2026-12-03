"""Loopback-only HTTP server for the public-channel scanner UI."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from v2sync import sources

from .channels import CHANNELS_FILE, load_channels, parse_channels, save_channels

WEB_DIR = Path(__file__).parent / "web"
MAX_BODY_BYTES = 16_384


class ScannerServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class Handler(BaseHTTPRequestHandler):
    server_version = "RecentExportedSubs"
    sys_version = ""

    def log_message(self, format: str, *args: object) -> None:
        print(f"[gui] {format % args}", flush=True)

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; connect-src 'self'; style-src 'self'; "
            "script-src 'self'; img-src 'self'; base-uri 'none'; "
            "form-action 'self'; frame-ancestors 'none'; object-src 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _local_request(self) -> bool:
        host = self.headers.get("Host", "").split(":", 1)[0].strip("[]").lower()
        if host not in {"localhost", "127.0.0.1"}:
            self._json(403, {"error": "This interface is available on this computer only."})
            return False

        origin = self.headers.get("Origin")
        if origin:
            parsed = urlsplit(origin)
            if parsed.scheme != "http" or parsed.netloc.lower() != self.headers["Host"].lower():
                self._json(403, {"error": "Cross-origin requests are not allowed."})
                return False
        return True

    def do_GET(self) -> None:
        if not self._local_request():
            return
        if self.path == "/api/channels":
            try:
                self._json(200, {"channels": load_channels()})
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                self._json(500, {"error": f"Could not read saved channels: {exc}"})
            return

        page = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/app.css": ("app.css", "text/css; charset=utf-8"),
            "/app.js": ("app.js", "text/javascript; charset=utf-8"),
        }.get(self.path)
        if page is None:
            self._json(404, {"error": "Not found."})
            return
        filename, content_type = page
        try:
            body = (WEB_DIR / filename).read_bytes()
        except OSError as exc:
            self._json(500, {"error": f"Could not load the interface: {exc}"})
            return
        self._send(200, body, content_type)

    def _read_json(self) -> dict:
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise ValueError("Request body is required.")
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise ValueError("Invalid request body size.") from exc
        if length < 0 or length > MAX_BODY_BYTES:
            raise ValueError("Request body is too large.")
        try:
            data = json.loads(self.rfile.read(length))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Request body must be valid JSON.") from exc
        if not isinstance(data, dict) or not isinstance(data.get("channels"), str):
            raise ValueError("Provide channels as a newline-separated string.")
        return data

    @staticmethod
    def _scan_one(channel: str) -> dict:
        try:
            return sources.web_activity(channel)
        except Exception as exc:
            return {
                "channel": channel,
                "status": "ERROR",
                "detail": f"{type(exc).__name__}: {exc}",
            }

    def do_POST(self) -> None:
        if not self._local_request():
            return
        if self.path not in {"/api/channels", "/api/scan"}:
            self._json(404, {"error": "Not found."})
            return
        try:
            data = self._read_json()
            channels = parse_channels(data["channels"])
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
            return

        try:
            save_channels(channels)
        except (OSError, ValueError) as exc:
            self._json(500, {"error": f"Could not save channels to {CHANNELS_FILE}: {exc}"})
            return

        if self.path == "/api/channels":
            self._json(200, {"channels": channels})
            return

        try:
            with ThreadPoolExecutor(max_workers=4) as executor:
                results = list(executor.map(self._scan_one, channels))
        except Exception as exc:
            self._json(502, {"error": f"Channel scan failed: {type(exc).__name__}: {exc}"})
            return
        self._json(200, {"channels": channels, "results": results})


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    with ScannerServer((host, port), Handler) as server:
        print(
            f"Public channel scanner: http://127.0.0.1:{port}/",
            flush=True,
        )
        print("Press Ctrl+C to stop the local server.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nScanner stopped.", flush=True)
