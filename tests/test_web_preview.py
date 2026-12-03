from __future__ import annotations

import unittest
from unittest.mock import patch

from v2sync.sources import MAX_WEB_PREVIEW_BYTES, web_page


class FakeResponse:
    encoding = "utf-8"
    status_code = 200

    def __init__(self, chunks: list[bytes]) -> None:
        self.chunks = chunks

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def raise_for_status(self) -> None:
        return None

    def iter_content(self, chunk_size: int):
        return iter(self.chunks)


class WebPreviewTests(unittest.TestCase):
    def test_reads_preview_response_with_a_byte_limit(self) -> None:
        response = FakeResponse([b"<p>public preview</p>"])
        with patch("v2sync.sources.requests.get", return_value=response) as get:
            self.assertEqual(web_page("sample"), " public preview\n")
        get.assert_called_once()
        self.assertTrue(get.call_args.kwargs["stream"])

    def test_rejects_preview_over_the_byte_limit(self) -> None:
        response = FakeResponse([b"x" * (MAX_WEB_PREVIEW_BYTES + 1)])
        with patch("v2sync.sources.requests.get", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "exceeds the"):
                web_page("sample")


if __name__ == "__main__":
    unittest.main()
