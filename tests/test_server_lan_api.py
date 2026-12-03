from __future__ import annotations

import base64
import json
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from gui.server import Handler, ScannerServer, is_private_ip, parse_pwa_origins

TOKEN = "test-token-" + ("x" * 32)


class LanApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = ScannerServer(
            ("127.0.0.1", 0),
            Handler,
            lan_token=TOKEN,
            pwa_origins=frozenset({"https://pwa.example"}),
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, path: str, *, token: str | None = None, body: dict | None = None,
                origin: str | None = None) -> tuple[int, dict]:
        headers = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if origin is not None:
            headers["Origin"] = origin
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = Request(self.url + path, data=data, headers=headers)
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_requires_bearer_token_for_health(self) -> None:
        status, response = self.request("/api/health")
        self.assertEqual(status, 401)
        self.assertIn("bearer token", response["error"])

    def test_returns_health_for_valid_token(self) -> None:
        status, response = self.request("/api/health", token=TOKEN)
        self.assertEqual((status, response), (200, {"status": "ok"}))

    def test_rejects_browser_origin(self) -> None:
        status, _ = self.request(
            "/api/health",
            token=TOKEN,
            origin=self.url,
        )
        self.assertEqual(status, 403)

    def test_scans_and_returns_copyable_subscription_content(self) -> None:
        configs = ["vless://first@example.com:443", "trojan://second@example.com:443"]
        with patch("gui.server.sources.web_configs", return_value=configs):
            status, response = self.request(
                "/api/scan-configs",
                token=TOKEN,
                body={"channels": "@samplechannel"},
            )
        self.assertEqual(status, 200)
        result = response["results"][0]
        self.assertEqual(result["configs"], configs)
        self.assertEqual(
            base64.b64decode(result["subscription_b64"]).decode("utf-8"),
            "\n".join(configs),
        )

    def test_scans_for_an_allowlisted_pwa_origin(self) -> None:
        configs = ["vless://first@example.com:443"]
        with patch("gui.server.sources.web_configs", return_value=configs):
            status, response = self.request(
                "/api/scan-configs",
                token=TOKEN,
                body={"channels": "@samplechannel"},
                origin="https://pwa.example",
            )
        self.assertEqual(status, 200)
        self.assertEqual(response["results"][0]["configs"], configs)

    def test_pwa_still_requires_the_bearer_token(self) -> None:
        with patch("gui.server.sources.web_configs") as fetch:
            status, response = self.request(
                "/api/scan-configs",
                body={"channels": "@samplechannel"},
                origin="https://pwa.example",
            )
        self.assertEqual(status, 401)
        self.assertIn("bearer token", response["error"])
        fetch.assert_not_called()

    def test_rejects_unlisted_pwa_origins_before_fetching(self) -> None:
        with patch("gui.server.sources.web_configs") as fetch:
            status, _ = self.request(
                "/api/scan-configs",
                token=TOKEN,
                body={"channels": "@samplechannel"},
                origin="https://other.example",
            )
        self.assertEqual(status, 403)
        fetch.assert_not_called()

    def test_pwa_preflight_allows_only_scan_request_headers(self) -> None:
        request = Request(
            self.url + "/api/scan-configs",
            method="OPTIONS",
            headers={
                "Origin": "https://pwa.example",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        with urlopen(request, timeout=3) as response:
            self.assertEqual(response.status, 204)
            self.assertEqual(
                response.headers["Access-Control-Allow-Origin"],
                "https://pwa.example",
            )
            self.assertEqual(
                response.headers["Access-Control-Allow-Headers"],
                "Authorization, Content-Type",
            )

    def test_pwa_preflight_rejects_unlisted_headers(self) -> None:
        request = Request(
            self.url + "/api/scan-configs",
            method="OPTIONS",
            headers={
                "Origin": "https://pwa.example",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,x-custom",
            },
        )
        with self.assertRaises(HTTPError) as error:
            urlopen(request, timeout=3)
        self.assertEqual(error.exception.code, 403)

    def test_pwa_origin_parser_requires_https_origins_without_paths(self) -> None:
        self.assertEqual(
            parse_pwa_origins(" https://pwa.example:443,https://scanner.example:8443 "),
            frozenset({"https://pwa.example", "https://scanner.example:8443"}),
        )
        for value in ("http://pwa.example", "https://pwa.example/app", "https://user@pwa.example"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_pwa_origins(value)

    def test_rejects_invalid_channel_before_fetching(self) -> None:
        with patch("gui.server.sources.web_configs") as fetch:
            status, _ = self.request(
                "/api/scan-configs",
                token=TOKEN,
                body={"channels": "https://example.com"},
            )
        self.assertEqual(status, 400)
        fetch.assert_not_called()

    def test_limits_channel_count_before_fetching(self) -> None:
        channels = "\n".join(f"channel_{index}" for index in range(11))
        with patch("gui.server.sources.web_configs") as fetch:
            status, response = self.request(
                "/api/scan-configs",
                token=TOKEN,
                body={"channels": channels},
            )
        self.assertEqual(status, 400)
        self.assertIn("no more than 10", response["error"])
        fetch.assert_not_called()

    def test_reports_when_result_count_is_limited(self) -> None:
        configs = [f"vless://id{index}@example.com:443" for index in range(201)]
        with patch("gui.server.sources.web_configs", return_value=configs):
            status, response = self.request(
                "/api/scan-configs",
                token=TOKEN,
                body={"channels": "@samplechannel"},
            )
        self.assertEqual(status, 200)
        self.assertEqual(response["results"][0]["status"], "LIMITED")
        self.assertEqual(len(response["results"][0]["configs"]), 200)
        self.assertTrue(response["results"][0]["detail"])

    def test_private_ip_check_rejects_public_hosts(self) -> None:
        self.assertTrue(is_private_ip("192.168.1.20"))
        self.assertTrue(is_private_ip("127.0.0.1"))
        self.assertFalse(is_private_ip("github.com"))
        self.assertFalse(is_private_ip("8.8.8.8"))


if __name__ == "__main__":
    unittest.main()
