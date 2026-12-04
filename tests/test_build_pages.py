from __future__ import annotations

import base64
import hashlib
import tempfile
import unittest
import html
import json
import re
from pathlib import Path

from scripts.build_pages import build_site


class PagesBuildTests(unittest.TestCase):
    def test_build_includes_standalone_pwa_files(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory) / "site"
            build_site(project, output)

            for name in (
                "index.html",
                "app.css",
                "app.js",
                "manifest.webmanifest",
                "service-worker.js",
                "locales/fa.json",
                "fonts/changa-arabic.woff2",
                "fonts/inter-latin.woff2",
                "fonts/OFL-Changa.txt",
                "fonts/OFL-Inter.txt",
                "icons/app-icon.svg",
                "icons/app-icon-180.png",
                "icons/app-icon-192.png",
                "icons/app-icon-512.png",
            ):
                with self.subTest(name=name):
                    self.assertTrue((output / "app" / name).is_file())
            self.assertIn("app/", (output / "index.html").read_text(encoding="utf-8"))
            self.assertFalse((output / "app" / "ad-modal").exists())
            self.assertFalse((output / "app" / "placeholder.jpb").exists())

    def test_pwa_locale_covers_static_and_dynamic_interface_strings(self) -> None:
        project = Path(__file__).resolve().parents[1]
        persian = json.loads((project / "pwa/locales/fa.json").read_text(encoding="utf-8"))
        html_text = (project / "pwa/index.html").read_text(encoding="utf-8")
        javascript = (project / "pwa/app.js").read_text(encoding="utf-8")

        static_keys = re.findall(r'data-i18n(?:="|-(?:placeholder|aria|title)=")([^"]+)"', html_text)
        dynamic_keys = re.findall(r'\bt\("([^"]*)"', javascript)
        missing = sorted({
            html.unescape(key)
            for key in static_keys + dynamic_keys
            if html.unescape(key) not in persian
        })
        self.assertEqual([], missing, f"Missing Persian translations: {missing}")

    def test_pwa_prepaint_inline_assets_match_content_security_policy(self) -> None:
        project = Path(__file__).resolve().parents[1]
        html_text = (project / "pwa/index.html").read_text(encoding="utf-8")
        csp_match = re.search(
            r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"',
            html_text,
        )
        self.assertIsNotNone(csp_match)
        csp = html.unescape(csp_match.group(1))

        for tag, directive in (("script", "script-src"), ("style", "style-src")):
            blocks = re.findall(rf"<{tag}>(.*?)</{tag}>", html_text, re.DOTALL)
            self.assertTrue(blocks, f"Expected inline {tag} for pre-paint startup.")
            for block in blocks:
                digest = base64.b64encode(hashlib.sha256(block.encode()).digest()).decode()
                self.assertIn(f"'sha256-{digest}'", csp)

        self.assertLess(html_text.index("<script>"), html_text.index('id="app-stylesheet"'))


if __name__ == "__main__":
    unittest.main()
