"""Validation and private local storage for channel-scanner preferences."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

CHANNELS_FILE = Path.home() / ".config" / "recentexportedsubs" / "channels.json"
USERNAME_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{3,30}[A-Za-z0-9]\Z")
MAX_CHANNELS = 50


def normalize_channel(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("Enter a Telegram public channel name or link.")

    if "://" in value:
        link = urlsplit(value)
        if (
            link.scheme != "https"
            or link.hostname not in {"t.me", "telegram.me"}
            or link.port is not None
            or link.username is not None
            or link.password is not None
            or link.query
            or link.fragment
        ):
            raise ValueError("Use a public https://t.me/username channel link.")
        parts = [part for part in link.path.split("/") if part]
        if len(parts) == 2 and parts[0].lower() == "s":
            parts = parts[1:]
        if len(parts) != 1:
            raise ValueError("Use a public channel link, not an invite or post link.")
        value = parts[0]
    elif value.startswith("@"):
        value = value[1:]
    elif "/" in value or "?" in value or "#" in value:
        raise ValueError("Enter a public Telegram username or channel link.")

    if not USERNAME_RE.fullmatch(value):
        raise ValueError("Telegram usernames must be 5 to 32 letters, numbers, or underscores.")
    return value


def parse_channels(text: str) -> list[str]:
    channels: list[str] = []
    seen: set[str] = set()
    errors: list[str] = []

    for line_number, value in enumerate(re.split(r"[\n,]+", text), start=1):
        if not value.strip():
            continue
        try:
            channel = normalize_channel(value)
        except ValueError as exc:
            errors.append(f"Line {line_number}: {exc}")
            continue
        key = channel.casefold()
        if key not in seen:
            seen.add(key)
            channels.append(channel)

    if errors:
        raise ValueError(" ".join(errors))
    if not channels:
        raise ValueError("Add at least one public Telegram channel.")
    if len(channels) > MAX_CHANNELS:
        raise ValueError(f"Add no more than {MAX_CHANNELS} channels per scan.")
    return channels


def load_channels(path: Path = CHANNELS_FILE) -> list[str]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("channels"), list):
        raise ValueError(f"Invalid channel settings file: {path}")
    if not all(isinstance(item, str) for item in data["channels"]):
        raise ValueError(f"Invalid channel settings file: {path}")
    if not data["channels"]:
        return []
    return parse_channels("\n".join(data["channels"]))


def save_channels(channels: list[str], path: Path = CHANNELS_FILE) -> None:
    normalized = parse_channels("\n".join(channels))
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=path.parent, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump({"channels": normalized}, temporary, indent=2)
            temporary.write("\n")
        os.chmod(temporary_path, 0o600)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
