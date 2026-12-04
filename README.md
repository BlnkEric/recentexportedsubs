# Public Sub Scanner

A Linux-first tool for checking public Telegram channel previews and using
published proxy subscription files. The repository contains a browser scanner,
a native Android client, an installable PWA, an optional self-hosted
collector, and the subscription files published at its root.

The scanner and collector are separate. The scanner checks public previews on
request. The collector stores candidates locally, runs limited connectivity
checks, and can publish files when the owner explicitly runs its publisher.

## Linux quick start

On Ubuntu, install Python, Git, and virtual-environment support:

```bash
sudo apt update
sudo apt install python3 python3-venv git
```

Clone and start the browser scanner:

```bash
git clone https://github.com/BlnkEric/recentexportedsubs.git
cd recentexportedsubs
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run_sync.py gui
```

Open <http://127.0.0.1:8765/>. Stop the server with Ctrl+C. It listens only on
the current computer unless LAN binding is deliberately enabled below.

Enter one public Telegram username or public link per line, such as
`@channelname` or `https://t.me/channelname`. Private invite links, message
links, non-Telegram URLs, and malformed names are rejected. The browser scanner
stores its channel list in
`~/.config/recentexportedsubs/channels.json` with owner-only permissions.

It reads Telegram's public `t.me/s/` preview and reports visible post activity
and the number of configuration URI strings. It does not join channels, follow
arbitrary links, test proxies, or certify configurations as safe.

## Android app

The native Kotlin app is in [`android/`](./android/). It can:

- Read the public catalog from `index.json` and copy a raw subscription URL.
- Scan public Telegram previews directly from the phone.
- Copy visible configuration URI links to the clipboard.
- Optionally send a scan to the owner's Linux service.

The app does not create a hosted subscription URL on the phone. A copied list
of configuration URIs is content, not a URL that a client can poll. Use a
compatible client's clipboard import for copied links, or use one of the
repository's public subscription URLs.

Android supports Android 8.0 (API 26) and newer. Installable public APKs are
published to the repository's [Releases](https://github.com/BlnkEric/recentexportedsubs/releases/latest)
after the Android version tag passes unit tests and APK signature verification.
Download `app-release.apk` from the latest Android release and install it after
allowing APK installs from your browser or file manager in Android settings.
Push a tag such as `android-v0.1.3` to trigger a release. Pull requests and
ordinary pushes only build the debug APK for CI; they do not publish a user
download. The release key is owner-controlled and stored in GitHub Actions
secrets, never in the repository.
See [`android/README.md`](./android/README.md) for build and integration notes.

## PWA

The standalone installable web app is in [`pwa/`](./pwa/). It reads the same
public `index.json` catalog as Android, copies stable subscription URLs, and
can send an explicit scan request to a self-hosted scanner. It is separate from
the Laravel/Vue app and does not require that app to change.

The public PWA is at <https://config.cafe-elite.ir/>. Open it in a supported
desktop or mobile browser and use that browser's install or **Add to Home
Screen** action. The app shell is available offline after the first visit;
catalog refresh and channel scans require network access. PWA source ZIP
releases are not published.

To enable custom channel scans, run the existing Python scanner behind a
trusted HTTPS reverse proxy. Keep its upstream bound to loopback, set a private
32-character-or-longer token, and allow only the exact PWA origin:

```bash
export V2SYNC_GUI_HOST=127.0.0.1
export V2SYNC_LAN_TOKEN="$(openssl rand -hex 32)"
export V2SYNC_PWA_ORIGINS="https://blnkeric.github.io,https://pwa.example.com"
.venv/bin/python run_sync.py gui
```

Replace `https://pwa.example.com` with the origin used to host your copy. An
origin contains only the scheme, host, and optional port, not a path. GitHub
Pages and a custom domain are separate origins. Enter the scanner's HTTPS
`/api/scan-configs` URL and bearer token in the PWA. The service accepts at
most 10 channels per scan. Configure the reverse proxy to forward the API path
and `Authorization` header, and apply request rate limits there. The origin
allowlist restricts browser access but does not replace bearer authentication.
The PWA does not persist the token, and it does not create an auto-updating
subscription URL for custom channels; it copies the config links returned by
the scanner.

## Optional phone-to-Linux service

By default the Python server binds to `127.0.0.1`, and the Android app scans
public previews itself. To let the app use the Linux machine, configure a
private-network bind and a strong token in the same terminal before starting
the GUI:

```bash
export V2SYNC_GUI_HOST=0.0.0.0
export V2SYNC_LAN_TOKEN="$(openssl rand -hex 32)"
.venv/bin/python run_sync.py gui
```

`0.0.0.0` listens on all IPv4 interfaces. Find the Linux machine's private
address with `hostname -I`; enter that address and port `8765` in the Android
app, along with the token generated above. Check the app's HTTP warning only
when you trust every device on that Wi-Fi network. Plain HTTP lets those
devices observe the bearer token and returned configuration links. The token
does not encrypt traffic. Prefer a correctly configured HTTPS reverse proxy
that forwards the Authorization header and uses a private upstream address.

The LAN API is disabled unless a token with at least 32 printable ASCII
characters is configured. It accepts only private-network clients, requires
bearer authentication, rejects browser-origin requests, validates channel
names again, and limits each request to 10 channels, 200 links per channel,
4 MiB of configuration data, and 4 MiB per Telegram preview. It exposes only
the authenticated health and scan endpoints to remote clients. The browser UI
and saved channel-list endpoints remain loopback-only.

The app does not discover services automatically and does not store the bearer
token. HTTPS connections retain normal certificate validation. Do not expose
the scanner directly to the public internet or treat a token over HTTP as
protection from other devices on the network.

## Published subscriptions

The root `index.json` lists subscription groups and counts. Each listed `.txt`
file contains a base64-encoded list of configuration URI lines. For example:

- Catalog: <https://raw.githubusercontent.com/BlnkEric/recentexportedsubs/main/index.json>
- Combined subscription: <https://raw.githubusercontent.com/BlnkEric/recentexportedsubs/main/Export.txt>

These are public files. Entries can contain server addresses, UUIDs, passwords,
and other connection credentials. Anyone with repository access can copy them.
Check the source and your right to redistribute it before publishing.

## Optional collector and publishing

`groups.json` describes the collector's configured groups and polling modes.
The `v2sync` package reads sources, extracts supported URI schemes, stores
candidates in a local SQLite database, runs TCP or Xray connectivity checks,
and exports base64 files under `subs/`. The command-line collector is not
required to use the browser or Android scanner.

Useful one-shot commands:

```bash
.venv/bin/python run_sync.py activity
.venv/bin/python run_sync.py stats
.venv/bin/python run_sync.py sync --no-push
.venv/bin/python run_sync.py export
```

`sync` can contact configured channels and URLs, run connectivity checks, and
write local subscription files. Review the configured sources before running
it. `watch` continues polling and publishes by default; do not start it unless
you intend to enable that background activity.

The publisher copies only files named in `subs/index.json` to a separate Git
checkout and pushes them to `main`. Configure that checkout with
`V2SYNC_PUBLISH_DIR` if it is not at `~/recentexportedsubs`:

```bash
git clone --branch main \
  git@github.com:BlnkEric/recentexportedsubs.git \
  "$HOME/recentexportedsubs"
export V2SYNC_PUBLISH_DIR="$HOME/recentexportedsubs"
.venv/bin/python run_sync.py push
```

Publishing requires GitHub write access and a healthy checkout. Review the
generated files before pushing. The current workflow does not collect new
Telegram data or publish subscription content by itself.

To keep the local collector running outside a terminal, use the project
control script:

```bash
./ctl.sh start
./ctl.sh status
./ctl.sh restart
./ctl.sh stop
```

The watcher polls on a 30-minute cycle and pushes only after collection
succeeds. It uses the configured Xray checks and the publisher checkout above.
Review the configured sources and generated subscriptions before enabling it.
`./ctl.sh logs` shows the local collector log; logs can contain source details
and should not be shared without review.

The optional collector settings are environment variables:

- `V2SYNC_SOCKS_URL`: optional `socks5://` or `socks5h://` proxy URL.
- `V2SYNC_XRAY_BIN`: path to an Xray executable for real connectivity checks.
- `TELEGRAM_API_ID` and `TELEGRAM_API_HASH`: needed only for Telegram login
  features. Keep them out of source control, logs, screenshots, and shell
  history.

`.env.example` lists variable names, but the project does not automatically
load `.env` files.

## GitHub Actions and the stopped publishing

The workflow [`publish-subs.yml`](./.github/workflows/publish-subs.yml) runs
Python tests, validates the root subscription files and their index counts,
and builds the static catalog plus the PWA at `/app/` on pushes and pull
requests. It does not fetch channels or publish new configs. A GitHub Pages
deployment is an optional manual dispatch. For it to succeed, repository
Settings > Pages must be configured to deploy from **GitHub Actions**.

The earlier Pages run failed after its build because Pages had not been enabled
for Actions. That 404 is separate from the stale subscription files. The local
publisher checkout is now restored at `$HOME/recentexportedsubs`; the publisher
script verifies the checkout before it copies or pushes exports.

The Android workflow in `.github/workflows/android.yml` tests every change and
publishes a signed APK to GitHub Releases only for `android-v*` tags. PWA
updates are deployed through the existing Pages workflow, not source ZIP
releases.

## Logs and local data

The collector's SQLite database, logs, state files, Telegram sessions, Python
environments, and local progress guides are ignored by Git. No log files are
tracked. `logs/` can grow locally; review or rotate it on the machine that runs
the watcher. Generated root subscription files are intentionally tracked
because they are the public product.

Before sharing terminal output or a video, remove Telegram credentials,
subscription URIs, proxy addresses, UUIDs, passwords, private IP addresses,
session identifiers, and tokens. Do not include the local database or logs in
screenshots or uploads.

## Security boundaries

- Public preview scanning sends the channel name to Telegram. It does not need
  Telegram API credentials or join a channel.
- A syntactically valid URI or a responsive TCP endpoint is not evidence that
  a proxy is safe, private, reliable, or suitable for sensitive traffic.
- Connectivity checks do not inspect server ownership, traffic handling,
  configuration provenance, or redistribution permissions.
- Published URI files can expose credentials and are copyable. Do not publish
  personal credentials, private endpoints, or data without redistribution
  permission.
- Public channel contents and subscription entries are untrusted input. Review
  sources and exports; do not import unknown proxies for sensitive activity.
- The browser UI stores only the entered channel names locally. The Android app
  stores the channel list and service address on the device, but not the LAN
  token. Copied configuration links remain in the system clipboard until
  replaced.
- The PWA stores its catalog cache, channel names, and scanner endpoint in
  browser local storage. Its bearer token stays in page memory and is sent only
  to the configured HTTPS scanner endpoint after an explicit scan request.
  The scanner accepts browser requests only from origins listed in
  `V2SYNC_PWA_ORIGINS`; never publish the token or allow arbitrary origins.
- The legacy collector can run Xray and test connections against third-party
  nodes. Use it only when you understand the sources and the data it will
  process. A successful test does not make a node trustworthy.
- Follow Telegram's terms and applicable law. This project does not grant
  permission to redistribute channel content.

## Project map

| Path | Responsibility |
|---|---|
| `gui/` | Loopback browser UI, channel validation, and local scanner API |
| `gui/web/` | Browser markup, styles, interaction, and theme toggle |
| `android/` | Native Kotlin app, public catalog, Telegram preview scanner, LAN API client |
| `pwa/` | Standalone installable PWA, catalog UI, optional scanner client, offline app shell |
| `groups.json` | Collector source groups and collection modes |
| `v2sync/config.py` | Paths, optional proxy and Telegram credentials, Xray settings |
| `v2sync/sources.py` | Public Telegram, HTTP, GitHub, and file source access |
| `v2sync/extract.py` | Supported configuration URI extraction and identity helpers |
| `v2sync/store.py` | Local SQLite store and configuration status |
| `v2sync/tester.py` | TCP checks and optional Xray-based checks |
| `v2sync/runner.py` | Collect, test, prune, export, and watcher orchestration |
| `v2sync/export.py` | Base64 subscription files and local index generation |
| `scripts/validate_subscriptions.py` | Published file format and index validation |
| `scripts/build_pages.py` | Static catalog preview builder |
| `deploy_export.sh` | Copy indexed local exports to a publisher checkout and push |
| `.github/workflows/` | Subscription validation, Android build, and PWA release pipelines |
