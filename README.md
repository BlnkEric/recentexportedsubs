# Public Sub Scanner

A Linux-first, self-hosted tool for inspecting public Telegram channels and
collecting, checking, and publishing proxy subscription links. The channel
scanner is an optional browser UI. The existing background collector is a
separate command-line service.

## Start the channel scanner

Requirements: Ubuntu or another Linux system, Python 3.10 or later, and a
browser. The scanner uses only Python's standard library and the existing
project dependencies.

```bash
python3 -m venv venv
env -u PYTHONPATH venv/bin/python -m pip install -r requirements.txt
venv/bin/python run_sync.py gui
```

Open `http://127.0.0.1:8765/`. Press Ctrl+C in the terminal to stop the
scanner. It listens only on the local computer.

Enter one public Telegram channel username or public link per line. For
example, `@channelname` or `https://t.me/channelname`. Private invite links,
message links, non-Telegram links, and malformed names are rejected before a
scan starts. Save or scan to store the channel list in
`~/.config/recentexportedsubs/channels.json` with owner-only file permissions.

The scanner reads the public `t.me/s/` web preview. It reports the preview
title, visible post timestamps, recent post count, and count of proxy URI
strings in that preview. It does not join channels, download arbitrary
subscription links, test proxies, or claim that a server works.

## Existing collector and publisher

`groups.json` describes the configured source groups and their polling modes.
The `v2sync` package collects public preview text, subscription links, selected
files, and optional Telegram sources; extracts supported configuration URI
formats; records candidates in SQLite; tests them; and writes one base64
subscription per group under `subs/`. The `Export` subscription combines the
group results. These operations are independent of the channel scanner.

Useful commands:

```bash
venv/bin/python run_sync.py activity
venv/bin/python run_sync.py stats
venv/bin/python run_sync.py sync --no-push
venv/bin/python run_sync.py export
```

Do not run `sync` or start the watcher until source access and the proxy have
been configured and checked. `v2sync/config.py` reads an optional SOCKS URL
from `V2SYNC_SOCKS_URL`; without it, HTTP requests go direct. Telegram login is
optional and needs `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` in the environment.
Copy `.env.example` as a reference, but this project does not automatically load
`.env` files.

`ctl.sh` controls the background watcher. Its start, stop, and restart commands
are specific to this owner's existing checkout and home paths, so they are not
a general installation method. Review its settings before using it on a
different computer. To stop the current owner's watcher, run:

```bash
bash ctl.sh stop
```

To publish new subscriptions, `deploy_export.sh` copies `subs/*.txt` and
`subs/index.json` to `~/recentexportedsubs` and pushes to the configured GitHub
remote. Publishing requires a healthy clone and GitHub SSH access. The current
owner's local publisher clone is damaged. Do not publish until it has been
repaired and the source exports reviewed.

## Command names and aliases

The generic command installed by this project is `subscan`. `v2sync` remains a
compatibility command for existing installations.

```bash
subscan start
subscan stop
subscan status
subscan gui
subscan activity
```

These are the aliases used by the local setup:

```bash
alias subscan-up='subscan start'
alias subscan-down='subscan stop'
alias subscan-status='subscan status'
alias subscan-log='subscan logs'
alias subscan-once='subscan once'
```

The aliases are optional. Anyone installing the project can choose names that
fit their shell, or add only the commands they use. `v2up`, `v2down`, `v2st`,
`v2log`, `v2once`, and `v2sync-once` remain as compatibility aliases for
existing users.

## Security and privacy

- This is a collector for public configuration material, not a trusted proxy
  service. Collected URIs can contain access credentials, server IP addresses,
  UUIDs, passwords, or other sensitive connection details.
- Publishing a subscription makes its content available to anyone who can
  read the public repository. Assume every published entry is public and
  copyable. Do not publish private endpoints, personal credentials, or
  configurations whose owner has not permitted redistribution.
- A TCP connection or HTTP probe only checks limited reachability at a point
  in time. It does not establish that a node is safe, private, trustworthy,
  fast, or free of traffic inspection.
- The scanner accepts only public Telegram channel names and first-party
  `t.me` links. It does not fetch caller-supplied URLs. The UI binds to
  `127.0.0.1`, restricts requests to loopback host names, limits input size,
  and stores its channel list outside this project with owner-only file
  permissions. It has no login: do not expose the port through a proxy,
  firewall, tunnel, or public network.
- Public scanning sends channel usernames to Telegram to fetch their public
  preview. The UI does not need Telegram credentials or a Telethon session.
- Telegram API credentials and login sessions are sensitive. Keep them out of
  Git, shell history, screenshots, and logs. Existing legacy files previously
  contained a Telegram API hash. Rotate those Telegram app credentials before
  using Telegram login again.
- `v2sync` can contact configured channels, download source responses, launch
  a local Xray process for checks, and generate text files containing proxy
  credentials. Read each source and output before publishing. Malformed or
  malicious upstream data must be treated as untrusted.
- The program does not validate the legality or redistribution rights of
  third-party channel content. Follow the relevant channel terms and applicable
  law.

## Project essentials

| Path | Purpose |
|---|---|
| `gui/` | Loopback browser interface and public-channel scanner |
| `groups.json` | Collector source groups and polling behavior |
| `v2sync/sources.py` | Public, file, HTTP, GitHub, and optional Telegram collectors |
| `v2sync/extract.py` | Proxy URI extraction and identity helpers |
| `v2sync/tester.py` | TCP and Xray-based connectivity checks |
| `v2sync/store.py` | Local SQLite store and result states |
| `v2sync/export.py` | Base64 subscription export generation |
| `deploy_export.sh` | Copy generated subscriptions into a Git publisher clone |
| `ctl.sh` | Owner-specific watcher controls |
| `.env.example` | Optional credentials/proxy variable names |
| `TASKS.local.md`, `PROGRESS.local.md` | Owner's ignored local task and progress notes |

This workspace is currently only a folder, not a Git checkout. Source changes
cannot be committed or pushed from it. The separate publisher checkout and
GitHub Actions issues are documented in the local progress notes until the
owner supplies a proper source checkout and the publisher clone is restored.
