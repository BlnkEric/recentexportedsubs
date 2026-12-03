"""Collectors. Everything that does not need a Telegram login lives in the
web/file/http/github collectors; the Telethon collector handles private
channels, the ARGO bot flow and publishing."""
from __future__ import annotations

import base64
import datetime as dt
import glob
import html
import json
import re
import time
from pathlib import Path

import requests

from . import config as C
from .extract import extract, html_to_text

PROXIES = {"http": C.SOCKS_URL, "https": C.SOCKS_URL} if C.SOCKS_URL else None
HDRS = {"User-Agent": C.USER_AGENT}
MAX_WEB_PREVIEW_BYTES = 4 * 1024 * 1024

DEAD_LINES = ("#$#", "profile-title: delete")


# ---------------------------------------------------------------- web ----
def _read_web_preview(response: requests.Response) -> str:
    body = bytearray()
    for chunk in response.iter_content(chunk_size=64 * 1024):
        body.extend(chunk)
        if len(body) > MAX_WEB_PREVIEW_BYTES:
            raise RuntimeError(
                f"Telegram preview exceeds the {MAX_WEB_PREVIEW_BYTES}-byte limit"
            )
    return bytes(body).decode(response.encoding or "utf-8", errors="replace")


def web_page(channel: str, limit: int = 0) -> str:
    """Plain text of a public channel's recent messages via the t.me/s preview."""
    with requests.get(
        C.WEB_PREVIEW_BASE.format(channel=channel),
        proxies=PROXIES,
        headers=HDRS,
        timeout=25,
        stream=True,
    ) as response:
        response.raise_for_status()
        body = _read_web_preview(response)
    if "If you have Telegram, you can contact" in body:
        raise RuntimeError(f"{channel}: private or does not exist")
    text = html_to_text(body)
    return text[:limit] if limit else text


def web_configs(channel: str) -> list[str]:
    return extract(web_page(channel))


def web_latest_link(channel: str, pattern: str) -> str | None:
    """Most recent message containing a link matching `pattern` (page order is
    oldest -> newest, so the last hit is the latest post)."""
    hits = re.findall(pattern, web_page(channel))
    return hits[-1] if hits else None


def web_activity(channel: str, window_h: int = 48) -> dict:
    """Freshness of a public channel: newest post age, posts in the window and
    how many config URIs the preview page contains."""
    import datetime as dtm

    with requests.get(
        C.WEB_PREVIEW_BASE.format(channel=channel),
        proxies=PROXIES,
        headers=HDRS,
        timeout=25,
        stream=True,
    ) as response:
        if response.status_code != 200:
            return {"channel": channel, "status": f"HTTP{response.status_code}"}
        body = _read_web_preview(response)
    title = re.search(r"<title>(.*?)</title>", body, re.S)
    title = html.unescape(title.group(1).replace(" – Telegram", "")).strip() if title else "?"
    if "If you have Telegram, you can contact" in body:
        return {"channel": channel, "status": "PRIVATE", "title": title}
    stamps = []
    for raw in re.findall(r'datetime="([^"]+)"', body):
        try:
            stamps.append(dtm.datetime.fromisoformat(raw.replace("Z", "+00:00")))
        except ValueError:
            pass
    now = dtm.datetime.now(dtm.timezone.utc)
    ages = sorted((now - t).total_seconds() / 3600 for t in stamps)
    return {
        "channel": channel,
        "status": "OK",
        "title": title,
        "posts_seen": len(ages),
        "newest_h": round(min(ages), 2) if ages else None,
        "posts_48h": sum(1 for a in ages if a <= window_h),
        "cfg_hits": len(extract(body)),
    }


# --------------------------------------------------------------- file ----
def argo_latest_file() -> Path | None:
    """Newest @ARGO_VPNN*.txt downloaded by Telegram Desktop."""
    files = glob.glob(str(C.TELEGRAM_DESKTOP_DIR / C.ARGO_FILE_GLOB))
    if not files:
        return None
    return Path(max(files, key=lambda p: Path(p).stat().st_mtime))


def argo_configs_from_file(path: Path | None = None) -> list[str]:
    path = path or argo_latest_file()
    if not path or not path.exists():
        return []
    raw = path.read_text(encoding="utf-8", errors="ignore")
    uris = extract(raw)
    # a subscription payload may be a single base64 blob
    if not uris:
        try:
            dec = base64.b64decode(raw.strip() + "=" * (-len(raw.strip()) % 4))
            uris = extract(dec.decode("utf-8", "ignore"))
        except Exception:
            pass
    return uris


# --------------------------------------------------------------- http ----
def fetch_url(url: str) -> str:
    r = requests.get(url, proxies=PROXIES, headers=HDRS, timeout=30)
    r.raise_for_status()
    return r.text


def decode_sub(payload: str) -> str:
    s = payload.strip()
    if "://" in s:
        return s
    try:
        return base64.b64decode(s + "=" * (-len(s) % 4)).decode("utf-8", "ignore")
    except Exception:
        return s


def daily_configs(channel: str, pattern: str) -> tuple[list[str], str | None]:
    """Latest mudfish link from the channel -> decoded config list."""
    link = web_latest_link(channel, pattern)
    if not link:
        return [], None
    payload = fetch_url(link)
    return extract(decode_sub(payload)), link


# ------------------------------------------------------------- github ----
def github_sub_files(workdir: Path | None = None) -> list[Path]:
    workdir = Path(workdir or "/tmp/v2sync_github")
    workdir.mkdir(parents=True, exist_ok=True)
    out = []
    for i in range(1, C.GITHUB_SUB_COUNT + 1):
        p = workdir / f"Sub{i}.txt"
        try:
            data = fetch_url(C.GITHUB_SUB_BASE.format(i))
            p.write_text(data, encoding="utf-8")
            out.append(p)
        except Exception as e:
            print(f"  ! Sub{i}: {e}")
    return out


def github_channel_counts(workdir: Path | None = None) -> dict[str, int]:
    """How often each t.me handle is advertised inside the repo's configs."""
    counts: dict[str, int] = {}
    for p in github_sub_files(workdir):
        for h in re.findall(r"@([A-Za-z][A-Za-z0-9_]{3,})", p.read_text(encoding="utf-8", errors="ignore")):
            counts[h] = counts.get(h, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


# ----------------------------------------------------------- telethon ----
def get_client(proxy=C.SOCKS_PROXY):
    """Logged-in Telethon client, or None when the session is not authorized."""
    from telethon import TelegramClient

    api_id, api_hash = C.telegram_credentials()
    client = TelegramClient(str(C.TELEGRAM_SESSION), api_id, api_hash, proxy=proxy)
    client.sync = False
    return client


async def tg_authorized() -> bool:
    client = get_client()
    try:
        await client.connect()
        return bool(await client.is_user_authorized())
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


async def tg_join_invite(invite_hash: str) -> None:
    from telethon.tl.functions.messages import ImportChatInviteRequest

    client = get_client()
    await client.connect()
    try:
        if not await client.is_user_authorized():
            raise RuntimeError("telegram session is not logged in")
        await client(ImportChatInviteRequest(invite_hash))
    finally:
        await client.disconnect()


async def tg_configs(channel: str, limit: int = 100) -> list[str]:
    """Last `limit` messages of a channel (public or joined private)."""
    client = get_client()
    await client.connect()
    try:
        if not await client.is_user_authorized():
            raise RuntimeError("telegram session is not logged in")
        out: list[str] = []
        async for msg in client.iter_messages(channel, limit=limit):
            if msg.text:
                out.extend(extract(msg.text))
        return out
    finally:
        await client.disconnect()


async def tg_argo_configs(channel: str, bot: str) -> list[str]:
    """ARGO flow: read the newest post, open the bot with its ?start= param,
    take the document it sends back and pull the configs out of it.

    Falls back to the already-downloaded Telegram Desktop file."""
    client = get_client()
    await client.connect()
    try:
        if not await client.is_user_authorized():
            raise RuntimeError("telegram session is not logged in")
        start_param = None
        async for msg in client.iter_messages(channel, limit=10):
            for ent in (msg.entities or []):
                url = getattr(ent, "url", None) or ""
                if bot.lower() in url.lower() and "?start=" in url:
                    start_param = url.split("?start=", 1)[1].split("&")[0]
                    break
            if start_param:
                break
        if not start_param:
            print("  ! no bot link found in latest ARGO posts")
            return []
        await client.send_message(bot, f"/start {start_param}")
        deadline = time.time() + 30
        while time.time() < deadline:
            async for msg in client.iter_messages(bot, limit=3):
                if msg.document and msg.date > dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=2):
                    path = C.TELEGRAM_DESKTOP_DIR / f"v2sync_argo_{int(time.time())}.txt"
                    await client.download_media(msg.media, file=str(path))
                    return argo_configs_from_file(path)
            await asyncio_sleep(2)
        return []
    finally:
        await client.disconnect()


async def asyncio_sleep(sec: float) -> None:
    import asyncio
    await asyncio.sleep(sec)


async def tg_publish(text: str, file_path: Path | None, invite_hash: str | None,
                     channel: str | None) -> None:
    """Post the export notice (+ sub file) into the shared channel."""
    from telethon.tl.functions.messages import ImportChatInviteRequest

    client = get_client()
    await client.connect()
    try:
        if not await client.is_user_authorized():
            raise RuntimeError("telegram session is not logged in")
        target = channel
        if invite_hash:
            try:
                await client(ImportChatInviteRequest(invite_hash))
            except Exception as e:
                print(f"  ! invite already joined or rejected: {e}")
        if file_path and Path(file_path).exists():
            await client.send_file(target, file=str(file_path), caption=text)
        else:
            await client.send_message(target, text)
    finally:
        await client.disconnect()


# ------------------------------------------------------------ dispatch ----
def collect(group: str, cfg: dict, force: bool = False) -> tuple[list[str], dict]:
    """Return (configs, meta) for one group using its configured source kind."""
    kind = cfg["kind"]
    meta: dict = {"group": group, "kind": kind}

    if kind == "telegram_text":
        uris: list[str] = []
        for ch in cfg["channels"]:
            try:
                got = web_configs(ch)
                meta.setdefault(ch, len(got))
                uris.extend(got)
            except Exception as e:
                meta.setdefault("errors", []).append(f"{ch}: {e}")
        return uris, meta

    if kind == "daily_link":
        uris, link = daily_configs(cfg["channel"], cfg["link_pattern"])
        meta["link"] = link
        return uris, meta

    if kind == "argo":
        uris = argo_configs_from_file()
        meta["file"] = str(argo_latest_file() or "")
        meta["via"] = "telegram-desktop-file"
        return uris, meta

    if kind == "http":
        payload = fetch_url(cfg["url"])
        return extract(decode_sub(payload)), meta

    if kind == "github":
        files = github_sub_files()
        uris = []
        for p in files:
            uris.extend(extract(p.read_text(encoding="utf-8", errors="ignore")))
        meta["files"] = len(files)
        return uris, meta

    if kind in ("telegram_invite", "telegram_private"):
        meta["needs_login"] = True
        return [], meta

    raise ValueError(f"unknown source kind: {kind}")
