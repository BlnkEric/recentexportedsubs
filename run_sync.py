#!/usr/bin/env python3
"""Public Sub Scanner — Telegram -> v2rayN/V2box/v2rayNG subscription pipeline.

  ./venv/bin/python run_sync.py sync            one full pass (collect/test/export)
  ./venv/bin/python run_sync.py sync --force    ignore the per-group intervals
  ./venv/bin/python run_sync.py watch           keep running, honour intervals
  ./venv/bin/python run_sync.py export          rebuild subs/ from what is stored
  ./venv/bin/python run_sync.py test GROUP      re-test one group
  ./venv/bin/python run_sync.py stats           what is in the store
  ./venv/bin/python run_sync.py activity        freshness of the configured channels
  ./venv/bin/python run_sync.py github          pull the repo subs, show channel counts
  ./venv/bin/python run_sync.py push            publish subs/ to GitHub (no credentials)
  ./venv/bin/python run_sync.py publish         post subs bundle to the shared channel (needs login)
  ./venv/bin/python run_sync.py login           interactive Telegram login (phone+code)
"""
from __future__ import annotations

import argparse
import sys

from v2sync import config as C
from v2sync.store import Store


def cmd_login() -> int:
    import asyncio
    from telethon import TelegramClient

    api_id, api_hash = C.telegram_credentials()

    async def go():
        client = TelegramClient(str(C.TELEGRAM_SESSION), api_id, api_hash,
                                proxy=C.SOCKS_PROXY)
        await client.start()          # prompts for phone / code / 2FA
        me = await client.get_me()
        print(f"✅ logged in as {me.first_name} (@{me.username})")
        await client.disconnect()

    asyncio.run(go())
    return 0


def cmd_stats() -> int:
    st = Store()
    stats = st.stats()
    if not stats:
        print("store is empty — run `sync` first")
    for grp, s in sorted(stats.items()):
        total = sum(s.values())
        print(f"{grp:14} total={total:5}  ok={s.get('ok',0):5}  "
              f"dead={s.get('dead',0):5}  new={s.get('new',0):5}")
    st.close()
    return 0


def cmd_activity(groups: dict) -> int:
    from v2sync.runner import activity, print_activity
    chans: list[str] = []
    for cfg in groups.values():
        chans.extend(cfg.get("channels", []))
        if cfg.get("channel"):
            chans.append(cfg["channel"])
    seen, ordered = set(), []
    for c in chans:
        if c not in seen:
            seen.add(c)
            ordered.append(c)
    print_activity(activity(ordered))
    return 0


def cmd_github() -> int:
    from v2sync.sources import github_channel_counts
    counts = github_channel_counts()
    print(f"{len(counts)} handles advertised inside the repo configs:")
    for name, n in list(counts.items())[:40]:
        print(f"  {n:5}  @{name}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 allow_abbrev=False)
    ap.add_argument("command", choices=["sync", "watch", "export", "test", "stats",
                                        "activity", "github", "publish", "push",
                                        "login", "gui"])
    ap.add_argument("target", nargs="?", help="group name for `test`")
    ap.add_argument("--force", action="store_true", help="ignore group intervals")
    ap.add_argument("--no-test", action="store_true", help="skip ping testing")
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--no-push", action="store_true",
                    help="watch: never publish to GitHub")
    ap.add_argument("--tick", type=int, default=30, help="watch: seconds between cycles")
    ap.add_argument("--push-interval", type=int, default=300,
                    help="watch: min seconds between GitHub pushes")
    args = ap.parse_args()

    C.ensure_dirs()
    groups = C.load_groups()

    if args.command == "login":
        return cmd_login()
    if args.command == "gui":
        from gui.server import serve
        serve()
        return 0
    if args.command == "stats":
        return cmd_stats()
    if args.command == "activity":
        return cmd_activity(groups)
    if args.command == "github":
        return cmd_github()

    if args.command == "sync":
        from v2sync.runner import sync_all
        out = sync_all(groups, force=args.force, do_test=not args.no_test,
                       do_export=not args.no_export)
        print(f"\nsummary: {out['stats']}")
        return 0

    if args.command == "watch":
        from v2sync.runner import watch
        try:
            watch(groups, tick=args.tick, push=not args.no_push,
                  push_interval=args.push_interval)
        except KeyboardInterrupt:
            print("\nstopped")
        return 0

    if args.command == "export":
        from v2sync.runner import export_groups
        st = Store()
        export_groups(st, groups)
        st.close()
        return 0

    if args.command == "test":
        from v2sync.tester import test_all
        if not args.target:
            print("usage: run_sync.py test GROUP")
            return 2
        st = Store()
        uris = st.uris(args.target)
        if not uris:
            print(f"no configs stored for {args.target}")
            return 1
        res = test_all(uris, real=True)
        for uri, ms in sorted(res.items(), key=lambda kv: kv[1], reverse=True):
            print(f"{ms:>6}  {uri[:90]}")
        st.close()
        return 0

    if args.command == "publish":
        from v2sync.publish import publish
        from v2sync.runner import export_groups
        st = Store()
        files = export_groups(st, groups)
        publish(st.stats(), files, C.SUBS_DIR / "index.json")
        st.close()
        return 0

    if args.command == "push":
        import subprocess
        script = C.PROJECT / "deploy_export.sh"
        if not script.exists():
            print(f"missing {script}")
            return 1
        return subprocess.run(["bash", str(script)] + ([args.target] if args.target else [])
                              ).returncode

    return 2


if __name__ == "__main__":
    sys.exit(main())
