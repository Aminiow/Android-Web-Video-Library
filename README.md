# Android Web Video Library

> 🇮🇷 **فارسی:** برای مستندات فارسی به [README.fa.md](README.fa.md) مراجعه کنید.

Turn your Android phone into a **secure, self-hosted video streaming server**. Point it at any folder of videos and it serves a polished, browser-based media library over your LAN — no cloud, no accounts, no uploads. The whole backend is Python (Flask) embedded in the app via [Chaquopy](https://chaquo.com/chaquopy/), so it runs entirely on the device.

<p align="center"><em>GPL-3.0 · Android 8.0+ · arm64-v8a / x86_64</em></p>

## ✨ Features

- **On-device web server** — Flask + Werkzeug, bundled with a real CPython runtime. Nothing leaves your phone.
- **Three exposure modes** — device-only (`127.0.0.1`), LAN (`0.0.0.0`), or Internet (via your own tunnel — see below).
- **Per-interface IP list** — every active IP (Wi-Fi, Mobile, VPN, Ethernet…) is shown with a label. **Tap to open**, **long-press to copy**.
- **mDNS local name** — advertise a browser-resolvable `{name}.video-library.local` on your network. The name is **editable** and **regeneratable**, and the URL indicator turns **green when on / red when off**.
- **Adaptive streaming** — HTTP `Range` requests (206 Partial Content) so playback seeks instantly and works on TVs and phones.
- **Multi-track support** — ffprobe-based subtitle/audio track detection, WebVTT extraction, audio remux, and sidecar subtitle files.
- **Legacy-TV mode** — user-agent fingerprinting + H.264-only gating for old smart TVs.
- **Admin panel** — PBKDF2-SHA256 login, roles/permissions, per-IP and per-user blocking, activity tracking, live stats, cache clearing.
- **Live stats** — active users, CPU and RAM (pure-Python `/proc` readers, no native deps required).
- **Global text box** — real-time broadcast to all viewers over Socket.IO.
- **Upload page** — add videos straight from a browser.
- **Library tools** — search, sort (name / date / size), and pagination.
- **Premium glassmorphism UI** — dark + light glass themes, animated aurora background, original SVG icon set, full **RTL / Persian** support, responsive down to phones.
- **DayNight native UI** — the Android settings screen follows the system light/dark theme.

## 📱 Requirements

- Android **8.0 (API 26)** or newer.
- An **arm64-v8a** or **x86_64** device/emulator.
- Storage access: grant **All-files access** so the app can read your video folders (Android scoped storage otherwise hides external paths).

## 🚀 Getting started

1. Install the APK from [Releases](../../releases).
2. Open the app and choose a **video folder** (or paste a path like `/storage/emulated/0/Movies`).
3. Pick a **port** (default `5000`) and an **exposure mode**.
4. Set an **admin user + password** (6+ chars) to secure the server.
5. Optionally enable **mDNS** and edit/regenerate the local name.
6. Tap **Start**. The **ON THIS DEVICE** list shows every reachable IP — tap one to open the library in a browser on any device on the same network.

## 🌐 Exposure modes

| Mode | Bind | Reachable from | Notes |
|------|------|----------------|-------|
| Device only | `127.0.0.1` | This phone | Safest. |
| LAN | `0.0.0.0` | Any device on your Wi-Fi | Disable Wi-Fi AP/client isolation if peers can't connect. |
| Internet | — | Anywhere | Android cannot publish a public port itself. Pair with a tunnel such as **Cloudflare Tunnel**, **Tailscale Funnel**, or **ngrok**. |

### About the `.local` name
Android's built-in `NsdManager` cannot advertise a custom hostname (that API is hidden), so this app bundles **JmDNS** to register a real mDNS name. The **viewer** must have an mDNS resolver: macOS / iOS / Linux resolve `.local` natively; Windows needs Bonjour. If a `.local` name does not resolve, use the plain IP from the ON THIS DEVICE list instead.

## 🛠️ Building from source

```bash
# JDK 17, Android SDK (platform 36) and an internet connection are required.
echo "sdk.dir=/path/to/Android/sdk" > local.properties
./gradlew :app:assembleDebug
# APK -> app/build/outputs/apk/debug/app-debug.apk
```

**About native dependencies:** `cryptography` and `psutil` ship no Android wheels and need the NDK to compile, so they are **not** in the default pip set. The app degrades gracefully without them:
- No `cryptography` → settings/config are stored **plaintext** (the admin password is still PBKDF2-hashed).
- No `psutil` → CPU/RAM come from `/proc` readers instead.

To enable encryption, add `cryptography` to the `chaquopy { ... pip { install ... } }` block in `app/build.gradle` and build with an NDK installed.

### Release matrix

```bash
./gradlew :app:assembleRelease
# APKs -> app/build/outputs/apk/release/
```

Release builds produce a per-ABI matrix plus a universal APK, each with a unique `versionCode`:

| Artifact | ABI | versionCode |
|----------|-----|-------------|
| `…-v3.1.0-armeabi-v7a.apk` | armeabi-v7a | 51 |
| `…-v3.1.0-x86.apk` | x86 | 52 |
| `…-v3.1.0-x86_64.apk` | x86_64 | 53 |
| `…-v3.1.0-arm64-v8a.apk` | arm64-v8a | 54 |
| `…-v3.1.0-universal.apk` | all | 50 |

**Most modern phones → `arm64-v8a`.** Unsure? Use **universal** (largest, works everywhere).

## 🔑 Signing

Release builds are signed with a **custom release keystore** (`release.keystore`, alias `awvl-release`). The keystore and `keystore.properties` are **gitignored and never committed**. To build signed releases yourself:

1. Copy [`keystore.properties.example`](keystore.properties.example) to `keystore.properties`.
2. Point it at your own keystore (generate one with `keytool`, see the example header).
3. `./gradlew :app:assembleRelease`.

If `keystore.properties` is absent, release builds fall back to **unsigned** (debug builds always work).

> ⚠️ **Back up your keystore.** Losing it means you cannot publish upgrade installs that existing users can update. Keep `release.keystore` + `keystore.properties` somewhere safe.

## 🤖 CI (GitHub Actions)

[`.github/workflows/build.yml`](.github/workflows/build.yml) builds the release matrix on every push to `main`, on every `v*` tag, and on manual dispatch. On a `v*` tag it also attaches the APKs + `CHECKSUMS.txt` to that GitHub release.

To get **signed** builds in CI, add these repository secrets:
- `RELEASE_KEYSTORE_BASE64` — `base64 -w0 release.keystore`
- `RELEASE_KEYSTORE_PASSWORD`
- `RELEASE_KEY_ALIAS`

> ⚠️ **Public-repo warning:** on a public repository, secrets are readable by anyone who can edit workflows (e.g. via a modified workflow on a fork PR if you enable that). If you don't want to expose the signing key to CI, leave the secrets unset — CI will still produce unsigned/debug-fallback APKs, and you sign locally.

## 📁 Project layout

```
app/src/main/java/com/webmedialive/library/   Kotlin: UI, foreground service, mDNS advertiser
app/src/main/python/                          Embedded Python backend (Flask app + HTML templates)
app/src/main/res/                             Material 3 DayNight resources
```

## ⚠️ Known limitations

- **ffprobe / ffmpeg** are not bundled; subtitle/audio-track extraction returns empty on-device until you provide an ffmpeg binary.
- **`.local`** needs an mDNS-capable viewer (see above).
- **Internet exposure** requires an external tunnel.
- Google Fonts load only when the viewer has internet; otherwise the UI falls back to system fonts.

## 📄 License

Distributed under the **GNU GPL v3.0**. See [LICENSE](LICENSE).

Copyright (C) 2026 **Aminiow**

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version.
