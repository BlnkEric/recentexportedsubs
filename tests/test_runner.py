from __future__ import annotations

import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

from v2sync.runner import sync_all, sync_group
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

    def test_daily_404_preserves_existing_configs_and_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Path(temporary_directory) / "sync.db"
            store = Store(database)
            store.upsert("Daily", ["vless://saved@example.com:443"])
            store.close()

            error = RuntimeError("source not found")
            error.response = SimpleNamespace(status_code=404)
            with (
                patch("v2sync.runner.C.ensure_dirs"),
                patch("v2sync.runner.Store", side_effect=lambda: Store(database)),
                patch("v2sync.runner.sync_group", side_effect=error),
            ):
                result = sync_all(
                    {"Daily": {"kind": "test", "mode": "replace"}},
                    force=True,
                    do_export=False,
                )

            self.assertNotIn("error", result["results"][0])
            self.assertIn("skipped", result["results"][0])
            store = Store(database)
            try:
                self.assertEqual(["vless://saved@example.com:443"], store.uris("Daily"))
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
