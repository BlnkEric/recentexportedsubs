from __future__ import annotations

import base64
import json
import tempfile
import unittest
from pathlib import Path

from scripts.validate_subscriptions import validate_repository


class SubscriptionValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.write_index("vless://id@example.com:443")

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def write_index(self, payload: str, count: int = 1) -> None:
        (self.root / "Sample.txt").write_bytes(
            base64.b64encode(payload.encode("utf-8"))
        )
        (self.root / "index.json").write_text(
            json.dumps({"groups": {"Sample": {"file": "Sample.txt", "count": count}}}),
            encoding="utf-8",
        )

    def test_accepts_well_formed_subscription_and_matching_count(self) -> None:
        self.assertEqual(validate_repository(self.root), 1)

    def test_rejects_missing_subscription(self) -> None:
        (self.root / "Sample.txt").unlink()
        with self.assertRaisesRegex(ValueError, "cannot read"):
            validate_repository(self.root)

    def test_rejects_count_mismatch(self) -> None:
        (self.root / "index.json").write_text(
            json.dumps({"groups": {"Sample": {"file": "Sample.txt", "count": 2}}}),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "does not match"):
            validate_repository(self.root)

    def test_rejects_non_config_lines(self) -> None:
        self.write_index("not-a-config://entry")
        with self.assertRaisesRegex(ValueError, "not a supported config URI"):
            validate_repository(self.root)

    def test_rejects_invalid_base64(self) -> None:
        (self.root / "Sample.txt").write_text("not base64", encoding="ascii")
        with self.assertRaisesRegex(ValueError, "strict base64"):
            validate_repository(self.root)

    def test_rejects_path_traversal_in_index(self) -> None:
        (self.root / "index.json").write_text(
            json.dumps({"groups": {"Sample": {"file": "../secrets.txt", "count": 0}}}),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "expected file"):
            validate_repository(self.root)


if __name__ == "__main__":
    unittest.main()
