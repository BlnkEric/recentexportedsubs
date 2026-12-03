# End-to-end owner runbook

This file is local and ignored by Git. It contains commands, recording notes,
and output to inspect before sharing a demo. Review it for secrets before
recording or screen sharing.

## 1. Start from the project

```bash
cd ~/public-sub-scanner
python3 -m venv .venv
env -u PYTHONPATH .venv/bin/python -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
python3 -m scripts.validate_subscriptions
python3 -m scripts.build_pages --output site
```

The unit suite checks channel names, private storage, preview byte limits,
LAN authentication, subscription validation, and response limits. The build
page is a generated preview and does not publish anything.

## 2. Start the Linux browser scanner

```bash
.venv/bin/python run_sync.py gui
```

Open `http://127.0.0.1:8765/`. Enter `@ConfigsHUB` or a public
`https://t.me/...` link. Save and scan. Then switch themes, press Tab to reach
the controls, and press Enter or Space. Stop with Ctrl+C.

Health check in a second terminal:

```bash
curl -fsS --max-time 10 http://127.0.0.1:8765/
curl -fsS --max-time 10 http://127.0.0.1:8765/app.css >/dev/null
curl -fsS --max-time 10 http://127.0.0.1:8765/app.js >/dev/null
```

Expected: HTTP 200 for the three requests. Do not expose this loopback server
through a public tunnel unless replacing it with an authenticated HTTPS service.

## 3. Optional authenticated LAN service

Generate a token in one terminal and start the service:

```bash
export V2SYNC_GUI_HOST=0.0.0.0
export V2SYNC_LAN_TOKEN="$(openssl rand -hex 32)"
printf '%s\n' "$V2SYNC_LAN_TOKEN"
.venv/bin/python run_sync.py gui
```

Do not show or record the token. Find the private address in another terminal:

```bash
hostname -I
```

On the Linux terminal, test only on the private network:

```bash
curl -fsS \
  -H "Authorization: Bearer $V2SYNC_LAN_TOKEN" \
  "http://$(hostname -I | awk '{print $1}'):8765/api/health"
```

Expected JSON: `{"status":"ok"}`. Plain HTTP exposes the token and content to
other devices on the same LAN. Use it only on a trusted network or behind a
correct HTTPS reverse proxy.

## 4. Android build

The project is native Kotlin in `android/`. GitHub Actions is configured to
download Android SDK platform 36 and build:

```bash
cd android
./gradlew --no-daemon testDebugUnitTest assembleDebug
```

The local run can require JDK 17 and network access to Maven repositories.
The last local run reached Gradle resolution but could not resolve Google
Maven artifacts through the current proxy path. CI should run on GitHub-hosted
Ubuntu and is the owner-supported build path until a local SDK and Maven proxy
path are verified.

To download the APK from GitHub after a successful run:

1. Open the repository **Actions** tab.
2. Open **Android client**.
3. Open the latest successful run.
4. Download `recent-exported-subs-android-debug`.
5. On Android, allow installation of the APK from the browser or Files app.
   Verify the source and install only the artifact from this repository.

The APK is a debug build, not a public-store release. It is not independently
signed with an owner-controlled release key. Do not publish it as a stable
release until an owner-managed signing key is configured outside Git.

## 5. Android demo

Record in this order:

1. Public subscriptions: load catalog, explain that files are public, copy one
   raw URL, and show the raw URL only with a dummy or approved public file.
2. Channel scan: enter `@ConfigsHUB` or an owner-approved public channel.
   Explain that preview availability is not proof of working or safe proxies.
3. Copy: show the copy-config action. Explain that this copies text, not a
   hosted subscription service.
4. Theme: switch sun and moon icons and show accessibility name and pressed
   state.
5. Linux service: show the address and token entry with the token hidden.
   Explain HTTPS preference and plain HTTP LAN warning.
6. Privacy: show that channel names and service addresses stay local. Do not
   show channel configuration credentials or LAN tokens.

Do not import unknown proxies during a live recording. Do not claim a proxy
works merely because it appears in a public preview.

## 6. Public subscription verification

```bash
python3 -m scripts.validate_subscriptions
curl -fsSI --max-time 15 \
  https://raw.githubusercontent.com/BlnkEric/recentexportedsubs/main/index.json
curl -fsSI --max-time 15 \
  https://raw.githubusercontent.com/BlnkEric/recentexportedsubs/main/Export.txt
```

Root validation verifies structure, strict base64, supported URI prefixes,
file sizes, and index counts. It does not test proxy reachability or safety.

## 7. Publishing

Do not run the watcher or publisher until you review sources, connectivity,
and the SSH publisher checkout.

```bash
git clone --branch main git@github.com:BlnkEric/recentexportedsubs.git \
  ~/recentexportedsubs-publisher
export V2SYNC_PUBLISH_DIR="$HOME/recentexportedsubs-publisher"
.venv/bin/python run_sync.py sync --no-push
.venv/bin/python run_sync.py push
```

The publisher script compares staged root files and makes no commit when payload
files are unchanged. It requires GitHub SSH write access.

Before starting the watcher:

```bash
export V2SYNC_SOCKS_URL=
# Set V2SYNC_XRAY_BIN only if real Xray testing is installed.
./ctl.sh status
./ctl.sh start
./ctl.sh logs 100
```

The command must not be run on a public channel or as a default demo with
unknown sources. The watcher writes logs to `logs/watch.log`, which is ignored
by Git.

## 8. Failed workflow runs

The GitHub Pages failure is not fixed by a code retry. It requires Pages
Settings > Pages > Source = GitHub Actions. The workflow now validates on every
push and manual Pages deployment is opt-in.

This environment found no GitHub CLI or Actions delete capability with current
credentials. To delete failed runs, owner authentication is required:

```bash
gh auth login
gh run list -R BlnkEric/recentexportedsubs \
  --workflow publish-subs.yml --status failure --limit 100

# Preview exact old run IDs, then delete each one explicitly.
gh run delete 47165287053 -R BlnkEric/recentexportedsubs
```

Do not use `pkill`, bulk wildcard deletion, or delete a successful run that
proves the repaired workflow. Delete only runs confirmed as stale failed runs.
