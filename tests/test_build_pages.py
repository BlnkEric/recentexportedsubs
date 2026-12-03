from __future__ import annotations

import tempfile
import unittest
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
                "icons/app-icon.svg",
                "icons/app-icon-180.png",
                "icons/app-icon-192.png",
                "icons/app-icon-512.png",
            ):
                with self.subTest(name=name):
                    self.assertTrue((output / "app" / name).is_file())
            self.assertIn("app/", (output / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
