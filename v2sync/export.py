"""Subscription export: one base64 file per v2rayN group + a combined export."""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
from pathlib import Path

from . import config as C


def plain(uris: list[str], title: str = "") -> str:
    lines = []
    if title:
        lines.append(f"#profile-title: {title}")
        lines.append("#support-url: https://t.me/+vOb98jiEq1UzZmE0")
    lines.extend(uris)
    return "\n".join(lines) + "\n"


def b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def write_group(grp: str, uris: list[str], title: str | None = None) -> Path:
    """v2rayN / v2rayNG / V2box all accept a base64 body."""
    C.ensure_dirs()
    path = C.SUBS_DIR / f"{grp}.txt"
    path.write_text(b64(plain(uris, title or grp)), encoding="utf-8")
    # human readable twin, handy for debugging / clipboard import
    (C.SUBS_DIR / f"{grp}.plain.txt").write_text(plain(uris, title or grp), encoding="utf-8")
    return path


def write_all(groups_uris: dict[str, list[str]], extra_title: str = "") -> dict[str, dict]:
    """Write one subscription file per group plus index.json.

    index.json is only rewritten when a payload actually changed — otherwise
    its timestamp alone would make every watcher push a new commit."""
    C.ensure_dirs()
    out: dict[str, dict] = {}
    signature: dict[str, str] = {}
    for grp, uris in groups_uris.items():
        path = write_group(grp, uris, grp)
        out[grp] = {"file": f"{grp}.txt", "count": len(uris)}
        signature[grp] = hashlib.sha1(path.read_bytes()).hexdigest()[:16]

    idx_path = C.SUBS_DIR / "index.json"
    previous: dict = {}
    if idx_path.exists():
        try:
            previous = json.loads(idx_path.read_text(encoding="utf-8"))
        except Exception:
            previous = {}

    if previous.get("signature") == signature:
        return out                        # nothing real changed — keep timestamp

    index = {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(),
        "groups": out,
        "signature": signature,
    }
    idx_path.write_text(json.dumps(index, indent=2), encoding="utf-8")
    return out
