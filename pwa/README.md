# Recent Exported Subs PWA

This is a standalone static page for modern desktop and mobile browsers.
It reads the public catalog from the repository's `index.json`, copies stable
subscription URLs, and can send an explicit scan request to a self-hosted
scanner API. It does not need the Laravel/Vue application.

## Install the PWA

1. Open <https://config.cafe-elite.ir/> in a supported browser.
2. Use the browser's install or **Add to Home Screen** action.
3. The installed app shell remains available offline.

The app shell works offline after the first visit. Catalog refreshes and custom
channel scans need a network connection.
On startup, a brief branded screen stays up while the saved theme, language,
stylesheet, and local fonts are applied. The catalog keeps its own loading and
error states so a slow network does not block the rest of the app.

Copy actions use the browser clipboard when available. If clipboard access is
blocked, the page opens a selected **Manual copy** field. **Send link** remains
available as a secondary option when the browser supports sharing. Copy
feedback appears beside the action. **Preview** shows the group's config
count and provides a copy button for its stable subscription URL; it does not
fetch or display individual configs.

On phones, the channel name, config count, and available actions stay on one
row. Tap a truncated channel name to show its full name briefly.

The public PWA is hosted at <https://config.cafe-elite.ir/>. The source can also
be hosted standalone on another HTTPS origin.

The interface uses the locally bundled Changa Arabic subset for Persian and
Inter for Latin text. Their SIL Open Font License notices are in `fonts/`.
The theme-toggle sun uses the Bootstrap Icons `sun-fill` asset under MIT; its
license notice is in `icons/BOOTSTRAP-ICONS-MIT.txt`.
Android devices see a one-time APK prompt and a release download link. The
Android mark is from Simple Icons under CC0, with its source noted in
`icons/ANDROID-ICON-SOURCE.txt`.
The prompt choice stays in this browser's storage and is not sent to the
project.

## Connect a scanner

The scanner is optional. Configure the existing Python service on a server
behind a trusted HTTPS reverse proxy. Keep the service bound to loopback behind
that proxy, and set a random bearer token of at least 32 printable ASCII
characters:

```bash
export V2SYNC_GUI_HOST=127.0.0.1
export V2SYNC_LAN_TOKEN="$(openssl rand -hex 32)"
export V2SYNC_PWA_ORIGINS="https://blnkeric.github.io,https://pwa.example.com"
.venv/bin/python run_sync.py gui
```

Replace `https://pwa.example.com` with the exact origin where you host the PWA.
An origin has only a scheme, hostname, and optional port, not a path. GitHub
Pages and custom domains use different origins, so list each one you intend to
allow. Do not use `*`.

The page's **Scanner API endpoint** field should point to the HTTPS
`/api/scan-configs` route. The reverse proxy must forward that path and the
`Authorization` header. The API accepts only the configured PWA origins and
requires the bearer token; it permits up to 10 public channels per scan. Add
request rate limits at the reverse proxy. The origin allowlist restricts
browsers but does not replace authentication. Keep the token private and do not
put it in page source, a URL, or a screenshot.

The app keeps the endpoint and channel names in this browser's local storage.
It keeps the token in memory only, and sends it only to the endpoint the user
enters after pressing **Scan public channels**. A scan returns config links to
the browser for optional clipboard copying. It does not create a hosted,
auto-updating subscription URL for custom channels.

## Security and limits

The catalog and config files are public. Config links may expose credentials,
and third-party proxy endpoints can observe traffic. A successful connection
check is not proof that a proxy is safe or trustworthy.

The PWA ships with no embedded credentials, analytics, or API server, and it
sends no cookies. It cannot bypass CORS. If the scanner endpoint is not
configured for the exact PWA origin, channel scans will fail visibly; the
public catalog still works independently.
