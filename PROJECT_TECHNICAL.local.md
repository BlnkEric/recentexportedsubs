# Technical project guide

This file is local and ignored by Git. It documents the current architecture
and operational boundaries. It is for owner study and a detailed product video.

## Runtime flow

The browser path is:

1. `run_sync.py gui` imports `gui.server.serve`.
2. `serve` creates a loopback `ThreadingHTTPServer`.
3. `gui/web/index.html` loads local CSS and JavaScript.
4. JavaScript posts channel text to `/api/channels` or `/api/scan`.
5. `gui/channels.py` validates and de-duplicates public usernames or links.
6. Valid names are stored in `~/.config/recentexportedsubs/channels.json`.
7. `/api/scan` calls `v2sync.sources.web_activity`.
8. `web_activity` downloads the Telegram public preview, extracts timestamps,
   and counts URI strings found in visible HTML text.

The scanner does not join Telegram or fetch private messages. It is not a proxy
test and does not claim that a configuration is safe.

The optional LAN path is:

1. `V2SYNC_GUI_HOST` selects an IPv4 bind.
2. `V2SYNC_LAN_TOKEN` enables `/api/health` and `/api/scan-configs`.
3. `gui/server.py` checks peer address, host address, token, Origin, channel
   count, response count, preview size, URI size, and response size.
4. The Android app sends a bearer token and JSON channel list.
5. The server counts visible config URIs and returns them with strict limits.

The collector path is:

1. `run_sync.py sync` calls `v2sync.runner.sync_all`.
2. `sync_all` iterates `groups.json`.
3. `collect_group` selects public preview, HTTP, file, GitHub, or Telethon
   source behavior.
4. `v2sync.store.Store` de-duplicates configurations with `v2sync.extract.identity`.
5. `v2sync.tester.test_all` can run TCP and Xray checks.
6. `v2sync.store` keeps only the status model defined by the tests.
7. `v2sync.export.write_all` creates base64 subscription files and an index.
8. `deploy_export.sh` copies the indexed files to a separate publisher checkout
   and pushes it.

## File responsibilities

- `run_sync.py`: command dispatcher and public CLI.
- `ctl.sh`: owner-specific watcher process lifecycle and log viewing.
- `gui/channels.py`: Telegram public-channel validation and private storage.
- `gui/server.py`: HTTP server, loopback and authenticated LAN boundaries.
- `gui/web/app.js`: browser interaction, theme state, loading and error states.
- `gui/web/app.css`: light/dark theme, responsive layout, focus and states.
- `android/`: native Kotlin catalog and scanner client.
- `v2sync/config.py`: project paths and environment settings.
- `v2sync/extract.py`: URI regex, HTML text extraction, identity and scheme.
- `v2sync/sources.py`: Telegram preview and external source access.
- `v2sync/store.py`: SQLite status, timestamps, and deduplication.
- `v2sync/tester.py`: TCP and batched Xray connectivity checks.
- `v2sync/runner.py`: orchestration and background watcher behavior.
- `v2sync/export.py`: base64 subscription generation and index signatures.
- `v2sync/publish.py`: Telegram publication integration, which requires login.
- `scripts/validate_subscriptions.py`: CI format verification.
- `scripts/build_pages.py`: static catalog preview.
- `.github/workflows/publish-subs.yml`: Python CI and optional manual Pages deploy.
- `.github/workflows/android.yml`: Android unit tests and debug APK artifact.
- `index.json`, root `*.txt`: public published subscription data.

## Why publishing stopped

The local watcher could continue to collect and export while Git pushes
failed. A malformed publisher clone lost its Git object directory and returned
`fatal: not a git repository`. The watcher therefore could not commit or push
new exports.

The GitHub Pages failure is separate. The old workflow uploaded a Pages
artifact and called `actions/deploy-pages@v4`, but Pages was not configured to
deploy via GitHub Actions. The API returned 404. The Node and Ubuntu messages
in the log were warnings and not the 404 root cause.

The repository is now separate from the source checkout, and its published
root files remain HTTP-readable. The current workflow validates and previews
pushes instead of attempting unconditional Pages deployment.

## CI behavior

`publish-subs.yml`:

- Runs on pushes to `main`, pull requests, and manual dispatch.
- Sets Ubuntu 24.04 explicitly.
- Uses Python 3.12.
- Runs all unit tests.
- Validates root subscription formats and counts.
- Builds `site/`.
- Uploads the static preview for seven days.
- Pages deployment runs only when `workflow_dispatch` sets `deploy_pages=true`.
- To deploy Pages successfully, owner Settings > Pages must select GitHub
  Actions and the repository environment must permit deployment.

`android.yml`:

- Runs when Android files or the Android workflow change.
- Uses JDK 17 and Android SDK platform 36.
- Runs unit tests and builds `app-debug.apk`.
- Uploads the APK for 30 days.
- It does not use a release signing key.

## Validation boundaries

Subscription validation proves:

- `index.json` contains a non-empty group map.
- Group names and filenames match.
- Files are strict base64 and decode to UTF-8.
- Entries are supported proxy URI schemes.
- Declared counts match decoded entry counts.
- Individual files and total payloads stay within current limits.

It does not prove:

- TCP reachability.
- HTTP proxy connectivity.
- Xray compatibility.
- Privacy, ownership, or legal redistribution.
- Absence of malware or traffic inspection.
- A server's location or operator identity.

The collector's live test is more informative but still not a trust decision.
Its TCP probe only checks a socket. Its Xray-style HTTP 204 check only checks
that a real request passed through that point at that time.

## Security model

Browser and Android inputs are untrusted. Channel input is length-limited and
parsed strictly. The browser UI has loopback Host and Origin restrictions and
CSP headers. The LAN API has private-peer checks and a bearer token.

Credentials in connection URIs are treated as sensitive. Logs must not contain
LAN tokens, Telegram session values, channel credentials, or full exported URIs.
The channel settings file is owner-readable only by mode `0600`.

The Android app keeps channel names and the service URL in SharedPreferences.
It does not persist the bearer token. Android cleartext HTTP is app-allowed only
by explicit private-address validation and user confirmation; that is not
certificate security. HTTPS uses normal Android certificate validation.

No network permission prompt is required merely to use Android INTERNET. Local
network discovery is not implemented automatically. Service discovery and
automatic pairing need a separate threat-model decision, so manual token entry
remains the safe path.
