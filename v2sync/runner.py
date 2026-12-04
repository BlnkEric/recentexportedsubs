"""Orchestration: collect -> test -> prune -> export (-> publish)."""
from __future__ import annotations

import datetime as dt
import re
import time
from pathlib import Path

from . import config as C
from . import export as X
from . import sources as S
from .store import Store
from .tester import test_all


def log(msg: str) -> None:
    print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def collect_group(grp: str, cfg: dict) -> tuple[list[str], dict]:
    uris, meta = S.collect(grp, cfg)
    if meta.get("errors"):
        raise RuntimeError("; ".join(meta["errors"]))

    # private channels need the Telethon session
    if cfg["kind"] in ("telegram_invite", "telegram_private"):
        try:
            import asyncio
            if cfg.get("invite"):
                asyncio.run(S.tg_join_invite(cfg["invite"]))
            got = asyncio.run(S.tg_configs(cfg.get("channel") or cfg["invite"], limit=150))
            uris, meta = got, {"via": "telethon", "count": len(got)}
        except RuntimeError as e:
            meta = {"error": str(e), "needs_login": True}
        return uris, meta

    if cfg["kind"] == "argo":
        # prefer the live bot flow when we are logged in, else the downloaded file
        try:
            import asyncio
            got = asyncio.run(S.tg_argo_configs(cfg["channel"], cfg["bot"]))
            if got:
                return got, {"via": "telegram-bot"}
        except Exception as e:
            meta["bot_error"] = str(e)
        uris = S.argo_configs_from_file()
        meta = {"via": "telegram-desktop-file", "file": str(S.argo_latest_file() or ""),
                "count": len(uris)}
        return uris, meta

    return uris, meta


def sync_group(st: Store, grp: str, cfg: dict, force: bool = False,
               do_test: bool = True) -> dict:
    interval = int(cfg.get("interval", 1800))
    if not force and time.time() - st.last_collect(grp) < interval:
        return {"group": grp, "skipped": "not due"}

    mode = cfg.get("mode", "accumulate")
    log(f"▶ {grp} ({cfg['kind']}, mode={mode})")

    # wave: drop previously failed nodes BEFORE the new wave lands
    if mode == "wave":
        n = st.prune_dead(grp)
        if n:
            log(f"  ✂ removed {n} failed config(s) before new wave")

    uris, meta = collect_group(grp, cfg)
    if meta.get("needs_login") or meta.get("error"):
        log(f"  ⚠ {meta.get('error') or 'needs telegram login'}")
        st.touch(grp, str(meta.get("error") or "needs_login"))
        return {"group": grp, "error": meta.get("error"), "uris": 0}

    if mode == "replace" and not uris and st.uris(grp):
        log("  ⚠ empty source; preserving existing configs")
        st.touch(grp, "empty_source_preserved")
        return {"group": grp, "skipped": "empty source; existing configs preserved"}

    if mode == "replace":
        removed = st.clear(grp)
        if removed:
            log(f"  ✂ replaced group contents (dropped {removed} old config(s))")
        added = st.upsert(grp, uris, source=cfg["kind"])
    else:
        added = st.upsert(grp, uris, source=cfg["kind"])
    log(f"  ⤵ {len(uris)} fetched, {added} new  ({meta.get('via', '')})")

    # retest nodes whose last test is old (keeps only working ones alive)
    if cfg.get("max_age_hours"):
        st.refresh_stale(grp, float(cfg["max_age_hours"]))

    tested = 0
    if do_test and cfg.get("ping_filter", True) and uris is not None:
        pending = st.pending_test(grp)
        if pending:
            res = test_all([r["uri"] for r in pending], real=True)
            for r in pending:
                st.set_result(grp, r["uid"], res.get(r["uri"], -1))
            tested = len(pending)
            ok = sum(1 for v in res.values() if v >= 0)
            log(f"  🩺 tested {tested} → {ok} alive, {tested - ok} dead (-1)")

    dead = st.prune_dead(grp)
    if dead:
        log(f"  ✂ pruned {dead} dead config(s)")
    st.touch(grp, f"tested={tested}")

    return {"group": grp, "fetched": len(uris), "added": added, "tested": tested}


def export_groups(st: Store, groups: dict) -> dict[str, dict]:
    payload: dict[str, list[str]] = {}
    for grp in list(groups) + [C.EXPORT_GROUP]:
        uris = st.uris(grp, only_ok=True)
        if not uris:                      # fall back to everything for fresh groups
            uris = st.uris(grp)
        if uris:
            payload[grp] = uris

    combined: list[str] = []
    seen = set()
    for grp in payload:
        for u in payload[grp]:
            if u not in seen:
                seen.add(u)
                combined.append(u)
    if combined:
        payload[C.EXPORT_GROUP] = combined

    files = X.write_all(payload)
    for grp, meta in files.items():
        log(f"  📦 subs/{grp}.txt — {meta['count']} configs")
    return files


def sync_all(groups: dict, force: bool = False, do_test: bool = True,
             do_export: bool = True) -> dict:
    C.ensure_dirs()
    st = Store()
    results = []
    for grp, cfg in groups.items():
        if not cfg.get("enabled", True):
            log(f"⏭  {grp} skipped — {cfg.get('disabled_reason', 'disabled')}")
            continue
        try:
            results.append(sync_group(st, grp, cfg, force=force, do_test=do_test))
        except Exception as e:
            status_code = getattr(getattr(e, "response", None), "status_code", None)
            if grp == "Daily" and status_code == 404:
                st.touch(grp, "source_not_found_preserved")
                log(f"  ⚠ {grp}: source returned HTTP 404; preserving existing configs")
                results.append({
                    "group": grp,
                    "skipped": "source returned HTTP 404; existing configs preserved",
                })
                continue
            log(f"  ❌ {grp}: {type(e).__name__}: {e}")
            results.append({"group": grp, "error": str(e)})
    files = {}
    if do_export:
        if any("skipped" not in r for r in results):
            files = export_groups(st, groups)
        else:
            log("  💤 nothing due — subs unchanged")
    stats = st.stats()
    st.close()
    return {"results": results, "files": files, "stats": stats}


def watch(groups: dict, tick: int = 30, push: bool = True,
          push_interval: int = 300) -> None:
    """Endless polling loop. Per-group intervals are enforced inside
    sync_all, so a tick that finds nothing due does almost nothing.

    With push=True the export is handed to deploy_export.sh at most every
    `push_interval` seconds; that script itself no-ops when the subs did not
    change, so GitHub only sees a commit when configs actually moved."""
    import subprocess

    log(f"👂 watching (tick={tick}s, intervals honoured"
        f"{', push every %ds' % push_interval if push else ''})")
    last_push = 0.0
    while True:
        try:
            sync_result = sync_all(groups, force=False)
            if push and time.time() - last_push >= push_interval:
                errors = [r for r in sync_result["results"] if r.get("error")]
                if errors:
                    failed = ", ".join(r["group"] for r in errors)
                    log(f"  ⏸ publication skipped; collection failed for: {failed}")
                    time.sleep(tick)
                    continue
                script = C.PROJECT / "deploy_export.sh"
                if script.exists():
                    r = subprocess.run(["bash", str(script)], capture_output=True,
                                       text=True, timeout=300)
                    if r.returncode == 0:
                        last_push = time.time()
                    lines = (r.stdout + r.stderr).strip().splitlines()
                    if lines:
                        output = " | ".join(line.strip() for line in lines[-2:])
                        log(f"  {'⬆' if r.returncode == 0 else '❌'} {output[:300]}")
        except KeyboardInterrupt:
            log("✋ watcher stopped")
            return
        except Exception as e:
            log(f"  ⚠ cycle failed: {type(e).__name__}: {e}")
        time.sleep(tick)


# ------------------------------------------------------------- reporting --
def activity(channels: list[str]) -> list[dict]:
    out = []
    for ch in channels:
        try:
            out.append(S.web_activity(ch))
        except Exception as e:
            out.append({"channel": ch, "status": "ERROR", "detail": str(e)})
    return out


def print_activity(rows: list[dict]) -> None:
    hdr = f"{'channel':22} {'status':9} {'newest_h':>9} {'posts48h':>8} {'cfg':>5}  title"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(f"{r.get('channel',''):22} {r.get('status',''):9} "
              f"{str(r.get('newest_h','-')):>9} {str(r.get('posts_48h','-')):>8} "
              f"{str(r.get('cfg_hits','-')):>5}  {r.get('title','')[:48]}")
