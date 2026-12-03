# Subscriber video workflow

This file is local and ignored by Git. It is a concise recording script with
demonstration boundaries.

## Opening

1. Name the project: "Public Sub Scanner".
2. State that it starts as a Linux browser tool and native Android client.
3. State that previews and public subscriptions are not promises of speed,
   privacy, safety, or legality.

## Linux setup

1. Show `python3 -m venv .venv`.
2. Show dependency installation.
3. Start `run_sync.py gui`.
4. Show `127.0.0.1:8765`.
5. Show save and scan controls.
6. Enter an owner-approved public channel.
7. Explain that private invites are rejected before a request.
8. Switch the sun/moon icon and show 375px or rotated mobile layout.
9. Show health with `curl`.

Do not show terminal history containing credentials or tokens.

## Published subscriptions

1. Open `index.json`.
2. Open one `.txt` file only after confirming that it can be shown publicly.
3. Explain that a subscription URL is a public pull source.
4. Explain that validation checks syntax and counts, not proxy safety.
5. Explain that GitHub raw URLs work independently of GitHub Pages.

## Android

1. Open the Android screen.
2. Load the public catalog.
3. Copy a URL and explain how to paste it into v2rayNG or another compatible
   client.
4. Enter a public channel and scan it on the phone.
5. Copy visible configuration links.
6. Explain that copying is local clipboard text, not a hosted subscription.
7. Show the privacy note and theme toggle.

Do not import and start unknown configurations live.

## Linux-to-phone LAN

1. Show the server's loopback default.
2. Generate a token in a private terminal.
3. Start `V2SYNC_GUI_HOST=0.0.0.0`.
4. Show private address discovery.
5. Enter address and token in Android with the token hidden.
6. Explain bearer auth and plain HTTP risk.
7. Explain HTTPS and an explicit reverse proxy for a safer deployment.

Do not show the token on camera. Do not claim that a token makes HTTP private.

## CI and publication

1. Show unit tests and subscription validation.
2. Show the Pages workflow. Explain routine pushes validate instead of failing
   because Pages is disabled.
3. Explain manual Pages deployment and repository Settings > Pages.
4. Show the Android workflow and uploaded debug artifact.
5. Explain that no live watcher or publication is triggered by CI.

## Closing

1. Summarize the exact boundary: public preview, not trust.
2. Repeat that config entries can contain server credentials.
3. Ask users to use only sources they understand and are authorized to use.
4. Point to README setup, security, and Android instructions.
