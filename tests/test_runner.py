from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v2sync.runner import sync_group
from v2sync.store import Store


class SyncGroupTests(unittest.TestCase):
    def test_empty_replace_source_preserves_existing_configs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            store = Store(Path(temporary_directory) / "sync.db")
            try:
                store.upsert("Argo", ["vless://saved@example.com:443"])
                with patch("v2sync.runner.collect_group", return_value=([], {"via": "test"})):
                    result = sync_group(
                        store,
                        "Argo",
                        {"kind": "argo", "mode": "replace"},
                        force=True,
                    )

                self.assertIn("skipped", result)
                self.assertEqual(["vless://saved@example.com:443"], store.uris("Argo"))
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
