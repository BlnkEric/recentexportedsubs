"""Paths, proxy and group configuration for v2sync."""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

HOME = Path.home()
PROJECT = Path(__file__).resolve().parent.parent

GROUPS_FILE = PROJECT / "groups.json"
SUBS_DIR = PROJECT / "subs"
DB_FILE = PROJECT / "v2sync.db"
TELEGRAM_SESSION = PROJECT / "session"          # Telethon sqlite session
STATE_DIR = PROJECT / "state"
LOG_DIR = PROJECT / "logs"

# --- network -------------------------------------------------------------
# Public sources use a direct connection unless a local SOCKS proxy is set.
SOCKS_URL = os.environ.get("V2SYNC_SOCKS_URL", "").strip()
SOCKS_PROXY = None
if SOCKS_URL:
    _proxy = urlsplit(SOCKS_URL)
    if _proxy.scheme not in {"socks5", "socks5h"} or not _proxy.hostname or not _proxy.port:
        raise ValueError("V2SYNC_SOCKS_URL must be a socks5:// or socks5h:// URL with a port")
    SOCKS_PROXY = (
        "socks5",
        _proxy.hostname,
        _proxy.port,
        True,
        _proxy.username,
        _proxy.password,
    )

# --- Telegram API (same credentials the old listener.py used) ------------
API_ID = os.environ.get("TELEGRAM_API_ID", "").strip()
API_HASH = os.environ.get("TELEGRAM_API_HASH", "").strip()


def telegram_credentials() -> tuple[int, str]:
    if not API_ID or not API_HASH:
        raise RuntimeError(
            "Telegram login needs TELEGRAM_API_ID and TELEGRAM_API_HASH environment variables"
        )
    try:
        api_id = int(API_ID)
    except ValueError as exc:
        raise RuntimeError("TELEGRAM_API_ID must be an integer") from exc
    return api_id, API_HASH

# --- sources -------------------------------------------------------------
TELEGRAM_DESKTOP_DIR = HOME / "Downloads" / "Telegram Desktop"
ARGO_FILE_GLOB = "@ARGO_VPNN*.txt"
GITHUB_SUB_BASE = "https://raw.githubusercontent.com/barry-far/V2ray-Config/main/Sub{}.txt"
GITHUB_SUB_COUNT = 16
WEB_PREVIEW_BASE = "https://t.me/s/{channel}"

# --- tester --------------------------------------------------------------
XRAY_BIN = Path(
    os.environ.get("V2SYNC_XRAY_BIN", "").strip()
    or HOME / "Downloads" / "Compressed" / "v2rayN-linux-64" / "bin" / "xray" / "xray"
).expanduser()
TCP_TIMEOUT = 1.5
REAL_TIMEOUT = 6.0
TEST_URL = "http://www.gstatic.com/generate_204"
TEST_WORKERS = 6

# --- export --------------------------------------------------------------
EXPORT_GROUP = "Export"                 # combined "everything that works"
USER_AGENT = "Mozilla/5.0 (Linux; Android 13) V2rayNG/1.11.17"


def ensure_dirs() -> None:
    for d in (SUBS_DIR, STATE_DIR, LOG_DIR):
        d.mkdir(parents=True, exist_ok=True)


def load_groups() -> dict:
    if not GROUPS_FILE.exists():
        raise SystemExit(f"missing groups file: {GROUPS_FILE}")
    with open(GROUPS_FILE, encoding="utf-8") as fh:
        groups = json.load(fh)
    for name, cfg in groups.items():
        cfg.setdefault("interval", 1800)
        cfg.setdefault("mode", "accumulate")
        cfg.setdefault("ping_filter", True)
    return groups


def env_flag(name: str, default: bool = False) -> bool:
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}
