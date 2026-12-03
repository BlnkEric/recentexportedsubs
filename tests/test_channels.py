from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from gui.channels import load_channels, normalize_channel, parse_channels, save_channels


class NormalizeChannelTests(unittest.TestCase):
    def test_accepts_names_and_public_links(self) -> None:
        self.assertEqual(normalize_channel("@test_channel"), "test_channel")
        self.assertEqual(normalize_channel("https://t.me/test_channel"), "test_channel")
        self.assertEqual(normalize_channel("https://t.me/s/test_channel/"), "test_channel")
        self.assertEqual(normalize_channel("https://telegram.me/test_channel"), "test_channel")

    def test_rejects_non_public_or_malformed_links(self) -> None:
        invalid = (
            "https://t.me/+privateInvite",
            "https://t.me/test_channel/42",
            "https://t.me.evil.example/test_channel",
            "http://t.me/test_channel",
            "https://t.me/test_channel?start=bot",
            "https://example.com/test_channel",
        )
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_channel(value)

    def test_parse_deduplicates_names_and_reports_invalid_lines(self) -> None:
        self.assertEqual(
            parse_channels("@test_channel\nhttps://t.me/test_channel\nother_channel"),
            ["test_channel", "other_channel"],
        )
        with self.assertRaisesRegex(ValueError, "Line 2"):
            parse_channels("test_channel\nnot a channel")

    def test_enforces_channel_limit(self) -> None:
        values = "\n".join(f"channel_{index:03d}" for index in range(51))
        with self.assertRaisesRegex(ValueError, "no more than 50"):
            parse_channels(values)


class ChannelStorageTests(unittest.TestCase):
    def test_saves_and_loads_channels_with_private_permissions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings" / "channels.json"
            save_channels(["test_channel", "other_channel"], path)
            self.assertEqual(load_channels(path), ["test_channel", "other_channel"])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_missing_channel_file_is_an_empty_list(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(load_channels(Path(directory) / "missing.json"), [])


if __name__ == "__main__":
    unittest.main()
