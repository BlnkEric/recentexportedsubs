"""Push the freshly built subscriptions into the shared Telegram channel."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from . import config as C

# private "V2ray exported sub group"
EXPORT_INVITE = "vOb98jiEq1UzZmE0"
EXPORT_CHANNEL = "V2ray exported sub group"   # resolved after joining via invite


def summary(stats: dict[str, dict], files: dict[str, dict]) -> str:
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [f"🔁 <b>Subscription refresh</b> — {now} UTC{''}", ""]
    for grp, meta in sorted(files.items()):
        st = stats.get(grp, {})
        ok = st.get("ok", 0)
        dead = st.get("dead", 0)
        lines.append(f"▪ <b>{grp}</b>: {meta['count']} configs"
                     + (f" (✅ {ok}, ❌ {dead})" if ok or dead else ""))
    lines += ["", "Import links / files are in the attached subs bundle."]
    return "\n".join(lines)


async def publish_async(text: str, file_path: Path | None = None,
                        invite: str = EXPORT_INVITE) -> None:
    from .sources import tg_publish
    await tg_publish(text, file_path, invite, None)


def publish(stats: dict, files: dict, bundle: Path | None = None) -> None:
    import asyncio
    text = summary(stats, files)
    try:
        asyncio.run(publish_async(text, bundle))
        print("published to the export channel")
    except RuntimeError as e:
        print(f"publish skipped: {e}")
