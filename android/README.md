# Android client

The Android client is a native Kotlin app. It can read the project's public
subscription catalog, scan public Telegram previews directly from the phone,
copy discovered config links, or use an optional self-hosted scanner API.

## Build

Requirements: JDK 25, Android SDK platform 36, Gradle 9.9.3, and Android
Gradle Plugin 9.5.3. AGP 9 provides built-in Kotlin support, so this project
does not apply the separate Kotlin Android plugin.

For an owner-local JDK 25 install without changing Ubuntu system packages:

```bash
mkdir -p ~/.jdks
curl --retry 3 -fL -o /tmp/temurin25.tar.gz \
  https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5.1%2B2/OpenJDK25U-jdk_x64_linux_hotspot_25.0.5.1_2.tar.gz
echo "760f91b22c3efc9bd1b64ff950598231be82928cc807e30691a0e7a2995a62c0  /tmp/temurin25.tar.gz" | sha256sum -c -
tar -xzf /tmp/temurin25.tar.gz -C ~/.jdks --strip-components=1
export JAVA_HOME="$HOME/.jdks"
export PATH="$JAVA_HOME/bin:$PATH"
java -version
```

The Gradle wrapper downloads the pinned Gradle distribution on first use.

```bash
cd android
./gradlew testDebugUnitTest assembleDebug
```

The installable debug APK is written to
`app/build/outputs/apk/debug/app-debug.apk`. GitHub Actions runs the same unit
tests and build, then keeps the debug APK as an artifact for 30 days.

The debug APK is for testing. It is not a signed public release. A release must
be signed with a long-lived key controlled by the project owner. Do not commit
the signing key or its passwords.

## Using the app

1. Load the published catalog and copy a raw subscription file URL, or enter
   public Telegram usernames and scan from the phone.
2. Copy visible configuration links to the clipboard. The app does not test
   them or claim they are safe.
3. If you run the Linux scanner, follow the LAN setup in the root README and
   enter its private-network URL and bearer token in the app.

The app does not create a public subscription URL on the phone. A copied list
of `vless://`, `vmess://`, or other supported links is content, not a hosted
URL. Use a compatible client's clipboard import, or copy one of the public
repository URLs as a subscription source.

## LAN connection

The optional service API is disabled by default and binds to loopback by
default. Enabling a LAN bind requires `V2SYNC_LAN_TOKEN` with at least 32
characters. The app requires HTTPS for normal hostnames. It permits HTTP only
to a private IPv4 address after the user checks an explicit warning. That
warning is important: other devices on the same Wi-Fi may observe an HTTP
request, including its bearer token and returned config links. Prefer HTTPS
through a trusted VPN or reverse proxy. The app never disables certificate
validation for HTTPS.

The app makes no automatic network discovery requests and requires an explicit
service address and token. It sends channel usernames to the selected service
only when the user chooses the Linux scan action.
