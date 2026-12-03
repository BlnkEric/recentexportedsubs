#!/usr/bin/env python3
"""Check that every subscription listed in index.json is present and readable."""
from __future__ import annotations

import base64
import binascii
import json
import re
import sys
from pathlib import Path
from typing import Any

from v2sync.extract import URI_RE

MAX_FILE_BYTES = 16 * 1024 * 1024
GROUP_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}\Z")


def validate_repository(root: Path) -> int:
    index_path = root / "index.json"
    try:
        index: Any = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read {index_path}: {exc}") from exc

    groups = index.get("groups") if isinstance(index, dict) else None
    if not isinstance(groups, dict) or not groups:
        raise ValueError("index.json must contain a non-empty groups object")

    total = 0
    for group, metadata in sorted(groups.items()):
        if not isinstance(group, str) or not GROUP_RE.fullmatch(group):
            raise ValueError(f"invalid group name: {group!r}")
        if not isinstance(metadata, dict):
            raise ValueError(f"{group}: metadata must be an object")

        filename = metadata.get("file")
        if filename != f"{group}.txt":
            raise ValueError(f"{group}: expected file {group}.txt, got {filename!r}")
        path = root / filename
        try:
            encoded = path.read_bytes()
        except OSError as exc:
            raise ValueError(f"{group}: cannot read {path}: {exc}") from exc
        if not encoded or len(encoded) > MAX_FILE_BYTES:
            raise ValueError(f"{group}: file is empty or exceeds {MAX_FILE_BYTES} bytes")
        try:
            decoded = base64.b64decode(encoded, validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError) as exc:
            raise ValueError(f"{group}: file must be strict base64 containing UTF-8") from exc

        entries = [
            line.strip()
            for line in decoded.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        if any(URI_RE.fullmatch(entry) is None for entry in entries):
            raise ValueError(f"{group}: contains a line that is not a supported config URI")

        count = metadata.get("count")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError(f"{group}: count must be a non-negative integer")
        if count != len(entries):
            raise ValueError(f"{group}: index count {count} does not match {len(entries)} entries")
        total += count

    return total


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    try:
        total = validate_repository(root)
    except ValueError as exc:
        print(f"Subscription validation failed: {exc}", file=sys.stderr)
        return 1
    print(f"Validated {len(json.loads((root / 'index.json').read_text(encoding='utf-8'))['groups'])} subscription files ({total} entries).")
    print("This checks file format and index counts, not proxy reachability or safety.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
