"""HTTP server for the local UI and authenticated scanner APIs."""
from __future__ import annotations

import base64
import hmac
import ipaddress
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from requests.exceptions import RequestException

from v2sync import sources

from .channels import CHANNELS_FILE, load_channels, parse_channels, save_channels

WEB_DIR = Path(__file__).parent / "web"
MAX_BODY_BYTES = 16_384
MAX_SCANNER_API_CHANNELS = 10
MAX_REMOTE_CONFIGS_PER_CHANNEL = 200
MAX_REMOTE_CONFIG_BYTES = 4 * 1024 * 1024
MAX_REMOTE_URI_BYTES = 8_192
REQUEST_ERRORS = (RequestException, RuntimeError, OSError, UnicodeError, ValueError)


def is_private_ip(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return address.is_private or address.is_loopback or address.is_link_local


def parse_pwa_origins(value: str) -> frozenset[str]:
    origins = set()
    for item in value.split(","):
        candidate = item.strip()
        if not candidate:
            continue
        parsed = urlsplit(candidate)
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("V2SYNC_PWA_ORIGINS contains an invalid HTTPS origin.") from exc
        hostname = (parsed.hostname or "").lower()
        if (
            parsed.scheme != "https"
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
            or not re.fullmatch(r"[a-z0-9.:-]+", hostname)
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise ValueError("V2SYNC_PWA_ORIGINS must contain HTTPS origins only, without paths.")
        authority = f"[{hostname}]" if ":" in hostname else hostname
        if port is not None and port != 443:
            authority += f":{port}"
        origins.add(f"https://{authority}")
    return frozenset(origins)


class ScannerServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        request_handler_class: type[BaseHTTPRequestHandler],
        lan_token: str | None = None,
        pwa_origins: frozenset[str] = frozenset(),
    ) -> None:
        self.lan_token = lan_token
        self.pwa_origins = pwa_origins
        super().__init__(server_address, request_handler_class)


class Handler(BaseHTTPRequestHandler):
    server_version = "RecentExportedSubs"
    sys_version = ""

    def __init__(self, *args, **kwargs) -> None:
        self._cors_origin: str | None = None
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args: object) -> None:
        print(f"[gui] {format % args}", flush=True)

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if self._cors_origin:
            self.send_header("Access-Control-Allow-Origin", self._cors_origin)
            self.send_header("Vary", "Origin")
            if status == 204:
                self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
                self.send_header("Access-Control-Max-Age", "600")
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

    def _lan_api_request(self) -> bool:
        server = self.server
        if not isinstance(server, ScannerServer) or not server.lan_token:
            self._json(403, {"error": "LAN API access is not enabled."})
            return False

        peer = self.client_address[0].split("%", 1)[0]
        host_header = self.headers.get("Host", "").split(":", 1)[0].strip("[]")
        if not is_private_ip(peer) or not is_private_ip(host_header):
            self._json(403, {"error": "LAN API access requires a private network address."})
            return False
        if self.headers.get("Origin"):
            self._json(403, {"error": "Browser-origin requests are not accepted by the LAN API."})
            return False

        authorization = self.headers.get("Authorization", "")
        supplied_token = authorization.removeprefix("Bearer ")
        if not hmac.compare_digest(supplied_token, server.lan_token):
            self._json(401, {"error": "A valid bearer token is required."})
            return False
        return True

    def _pwa_api_request(self) -> bool:
        server = self.server
        origin = self.headers.get("Origin", "")
        if not isinstance(server, ScannerServer) or origin not in server.pwa_origins:
            self._json(403, {"error": "This PWA origin is not allowed."})
            return False
        self._cors_origin = origin
        if not server.lan_token:
            self._json(403, {"error": "PWA scanner access is not enabled."})
            return False
        authorization = self.headers.get("Authorization", "")
        supplied_token = authorization.removeprefix("Bearer ")
        if not hmac.compare_digest(supplied_token, server.lan_token):
            self._json(401, {"error": "A valid bearer token is required."})
            return False
        return True

    def do_OPTIONS(self) -> None:
        if self.path != "/api/scan-configs":
            self._json(404, {"error": "Not found."})
            return
        server = self.server
        origin = self.headers.get("Origin", "")
        if not isinstance(server, ScannerServer) or origin not in server.pwa_origins:
            self._json(403, {"error": "This PWA origin is not allowed."})
            return
        requested_headers = {
            header.strip().lower()
            for header in self.headers.get("Access-Control-Request-Headers", "").split(",")
            if header.strip()
        }
        if (
            self.headers.get("Access-Control-Request-Method") != "POST"
            or not requested_headers.issubset({"authorization", "content-type"})
        ):
            self._json(403, {"error": "The requested PWA API method or headers are not allowed."})
            return
        self._cors_origin = origin
        self._send(204, b"", "text/plain; charset=utf-8")

    def do_GET(self) -> None:
        if self.path == "/api/health":
            if self._lan_api_request():
                self._json(200, {"status": "ok"})
            return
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
        if self.path == "/api/scan-configs":
            if self.headers.get("Origin"):
                if self._pwa_api_request():
                    self._scan_remote_configs()
            elif self._lan_api_request():
                self._scan_remote_configs()
            return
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
        except REQUEST_ERRORS as exc:
            self._json(502, {"error": f"Channel scan failed: {type(exc).__name__}: {exc}"})
            return
        self._json(200, {"channels": channels, "results": results})

    def _scan_remote_configs(self) -> None:
        try:
            data = self._read_json()
            channels = parse_channels(data["channels"])
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
            return
        if len(channels) > MAX_SCANNER_API_CHANNELS:
            self._json(
                400,
                {"error": f"Scan no more than {MAX_SCANNER_API_CHANNELS} channels per scanner API request."},
            )
            return

        try:
            with ThreadPoolExecutor(max_workers=4) as executor:
                results = list(executor.map(self._scan_remote_one, channels))
        except Exception as exc:
            self._json(502, {"error": f"Channel scan failed: {type(exc).__name__}: {exc}"})
            return
        total_bytes = sum(
            len("\n".join(result.get("configs", [])).encode("utf-8"))
            for result in results
        )
        if total_bytes > MAX_REMOTE_CONFIG_BYTES:
            self._json(413, {"error": "Results exceed the 4 MiB response limit. Scan fewer channels."})
            return
        self._json(200, {"channels": channels, "results": results})

    @staticmethod
    def _scan_remote_one(channel: str) -> dict:
        try:
            found = list(dict.fromkeys(sources.web_configs(channel)))
            configs = []
            used_bytes = 0
            truncated = False
            for config in found:
                encoded_size = len(config.encode("utf-8"))
                if encoded_size > MAX_REMOTE_URI_BYTES:
                    truncated = True
                    continue
                if len(configs) >= MAX_REMOTE_CONFIGS_PER_CHANNEL:
                    truncated = True
                    break
                configs.append(config)
                used_bytes += encoded_size
                if used_bytes > MAX_REMOTE_CONFIG_BYTES:
                    truncated = True
                    configs.pop()
                    break
            payload = "\n".join(configs).encode("utf-8")
            return {
                "channel": channel,
                "status": "LIMITED" if truncated else "OK",
                "detail": "Some links were omitted by response limits." if truncated else None,
                "cfg_hits": len(configs),
                "configs": configs,
                "subscription_b64": base64.b64encode(payload).decode("ascii"),
            }
        except REQUEST_ERRORS as exc:
            return {
                "channel": channel,
                "status": "ERROR",
                "detail": f"{type(exc).__name__}: {exc}",
                "configs": [],
            }


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    host = os.environ.get("V2SYNC_GUI_HOST", host)
    lan_token = os.environ.get("V2SYNC_LAN_TOKEN")
    bind_address = ipaddress.ip_address(host)
    if not isinstance(bind_address, ipaddress.IPv4Address):
        raise RuntimeError("The scanner currently supports IPv4 bind addresses only.")
    if lan_token and (
        len(lan_token) < 32
        or len(lan_token) > 512
        or any(character < "!" or character > "~" for character in lan_token)
    ):
        raise RuntimeError(
            "V2SYNC_LAN_TOKEN must contain 32 to 512 printable ASCII characters."
        )
    pwa_origins = parse_pwa_origins(os.environ.get("V2SYNC_PWA_ORIGINS", ""))
    if pwa_origins and not lan_token:
        raise RuntimeError(
            "V2SYNC_PWA_ORIGINS requires V2SYNC_LAN_TOKEN with at least "
            "32 printable ASCII characters."
        )
    if not bind_address.is_loopback and not lan_token:
        raise RuntimeError(
            "Binding beyond loopback requires V2SYNC_LAN_TOKEN with at least "
            "32 printable ASCII characters."
        )
    with ScannerServer(
        (host, port),
        Handler,
        lan_token=lan_token,
        pwa_origins=pwa_origins,
    ) as server:
        print(
            f"Public channel scanner: http://{host}:{port}/",
            flush=True,
        )
        if lan_token:
            print("LAN API enabled. Use a private-network address and bearer token.", flush=True)
        if pwa_origins:
            print("PWA API enabled for configured HTTPS origins.", flush=True)
        print("Press Ctrl+C to stop the local server.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nScanner stopped.", flush=True)
