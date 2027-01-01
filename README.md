# Android Web Video Library

> 🇮🇷 **فارسی:** برای مستندات فارسی به [README.fa.md](README.fa.md) مراجعه کنید.

Turn your Android phone into a **secure, self-hosted video streaming server**. Point it at any folder of videos and it serves a polished, browser-based media library over your LAN — no cloud, no accounts, no uploads. The whole backend is Python (Flask + Socket.IO) embedded in the app via [Chaquopy](https://chaquo.com/chaquopy/), so it runs entirely on the device.

<p align="center"><em>GPL-3.0 · Android 8.0+ · version 4.1.0</em></p>

## ✨ What's new in 4.1.0

- **Multi-file upload now actually transfers every file.** Previously the upload token was revoked after the FIRST file and the active-user limit rejected the rest, so only ~1 of N files landed while the progress bar still showed 100%. Now each file uploads sequentially, the token is revoked only when the last file finishes (or its file limit is reached), and token uploads are no longer blocked by the active-user cap.
- **Active-user count no longer explodes.** The phone's own localhost requests are excluded and idle sessions are auto-pruned (15 min), so the dashboard no longer inflates to dozens of phantom users from `127.0.0.1`. Separate browsers on the same IP stay distinct (stable per-browser session id).
- **Dashboard shows ALL interface IPs** (LAN / VPN / mobile) instead of only the VPN/primary address — the app now passes its full interface list to the server.
- **Upload tokens: accurate accounting + usage logging.** Files/size counts are tracked correctly; each token records which IP(s) used it and its final outcome (used / revoked-unused / expired-unused). Expired/revoked tokens no longer show a Revoke button.
- **Duplicate uploads are renamed and added** (e.g. `file.mkv` → `file (1).mkv`) instead of being ignored.
- **Upload page state machine + rollback.** The Upload button stays disabled until a token verifies and files are chosen; once files are chosen the token/verify are locked; chosen files are listed with remove/reset; and if an upload is abandoned (e.g. 1 of 3 sent), the partial files are deleted on the server and the token is revoked.
- **Revoke now stays on the Tokens tab** and shows a confirmation message.
- **Global text box** now requires a display name and stamps each message with time + name.

<details>
<summary>Also new in 4.0.9</summary>

- **On-device audio/subtitle track switching + WebVTT extraction now work on ALL ABIs.** The bundled ffmpeg-kit was switched to the **full-gpl (FFmpeg 6.0 LTS)** AAR that carries native libs for **arm64-v8a, armeabi-v7a, x86, and x86_64**. Previously only arm64-v8a and x86_64 had ffmpeg-kit native libs, so armeabi-v7a and x86 builds streamed video but fell back to direct streaming without track switching/subtitle extraction. That limitation is now removed — every release APK (and the universal APK) supports full multi-track audio selection and embedded/sidecar subtitle extraction on-device.

</details>

<details>
<summary>Also new in 4.0.8</summary>

- **Phone-created admins are now reliably protected from deletion on existing installs.** An admin seeded before the `local` flag existed could previously still show a Delete button (and be deleted) from the web admin panel; the admin configured on the phone (Settings > Admin username) is now always protected, regardless of when it was created.
- **Pending-admin "expired" state now displays before removal.** When a pending admin request expires, the in-app approvals card shows **"This approval has expired"** for a few seconds and then removes the row, instead of the row vanishing immediately; the pending list is also now resilient to transient poll errors (a failed refresh no longer wipes the visible list).

</details>

<details>
<summary>Also new in 4.0.6</summary>

- **Copyable full token text.** The admin **Tokens** tab now shows the complete token (not truncated) with a one-tap **Copy** button.
- **Token size in MB + per-token file limit.** Issue tokens by max size (MB) and a max number of files; the tab shows live usage — files used / limit, MB used / limit, and time left.
- **Auto-revoke on completion.** An upload token is revoked automatically once the uploader finishes sending their file(s); it still also expires on the admin-set interval.
- **Upload page token flow.** A token entry box with **Verify** shows the token's limits/details, then multi-file selection with a live per-file **0–100% upload progress bar** (Legacy + Modern).
- **Silent phone notification on a new admin request.** When someone creates an admin from the web, the app posts a **silent (no-sound)** notification so the owner can approve or reject.
- **Pending-admin countdown.** The in-app approvals card ticks down each second; when a request expires it shows **"This approval has expired"** for 5 seconds, then is removed from the list.
- **Phone-created admins are protected** — an admin created on the phone cannot be deleted from the web admin panel (shown as **"(protected)"**).
- **CPU / RAM as clean integer percentages** (e.g. "53%") instead of long floats, on the admin dashboard and live stats.

</details>

<details>
<summary>Earlier highlights (4.0.2 – 4.0.5)</summary>

- **4.0.5** — New-admin creation now requires **approval on the phone** (configurable timeout, default 120s); the Tokens tab gained a custom value + **Generate random** button; the Users tab gained a per-user **Block** button; **Back to top** / **Back to selected** buttons were added to both web UIs.
- **4.0.4** — Bug fixes for the pending-admin bridge.
- **4.0.3** — The active **port is shown on the Android Home screen** (with a "listening" indicator); the Modern library list is now **one item per row**; the Modern UI gained the same **sticky-bar hide** and **stretch/fullscreen** controls as Legacy.
- **4.0.2** — **Modern view is a real route** (`/modern` and `/legacy`), and the Android "Web UI style" setting now actually reaches the server (previously stuck on Legacy).

</details>

## ✨ Highlights from 4.0.1

- **Real on-device audio/subtitle switching via ffmpeg-kit.** The app now bundles the [ffmpeg-kit](https://ffmpeg-kit-react-native.com/) native library (FFmpeg 7.1.7) and bridges it to the Python backend (`FFmpegBridge.kt` → `media.py`). Audio-track selection and WebVTT extraction of embedded / sidecar subtitles now happen **directly on the phone**, no external binary needed.
  - ⚠️ **ABI limitation:** the bundled ffmpeg-kit AAR ships native libs for **arm64-v8a and x86_64 only**. On those ABIs the full track-switching / subtitle-extraction features work. On **armeabi-v7a and x86** the app still streams video, but falls back to direct streaming **without** on-device track switching.
- **Two web UIs.** A **Legacy** UI is now the **default** (tables, minimal CSS — optimized for TVs and older browsers), alongside the **Modern** glassmorphism UI (grid, frosted panels). Both are built on the mature `web_media_live_3.5.3` design. Force a mode with `?mode=legacy` / `?mode=modern`, or persist it via a cookie.
- **Player improvements.** Full filenames are shown with word-wrap (no truncation); native HTML5 `<track>` elements (plus an audio-track selector) are attached to the `<video>` so modern browsers render subtitles natively; and a **sticky top bar** adds a **hide** button and a **stretch/fullscreen** button that fills the page with the video + subtitle area (with an exit/disable control).
- **Native Android screens.** Library and Upload are now real app screens (RecyclerView + streaming upload) instead of loading web pages inside a WebView.
- **Port availability check + random port.** Before starting, the app checks whether the chosen port is free; if it is in use it shows an alert and offers to pick a random available port. A **Random** button in Settings auto-selects a free port.
- **Modular backend.** The single-file Python was refactored into modules: `server.py`, `config.py`, `media.py`, `auth.py`, `logging_mod.py`, `ui_legacy.py`, `ui_modern.py`.
- **Live server stats.** CPU and RAM are shown in the UI; CPU is sampled from a Kotlin `/proc/self/stat` per-process sampler — the method Android/MIUI actually permits for apps.
- **Multi-ABI release matrix.** Every release ships universal + arm64-v8a + armeabi-v7a + x86 + x86_64 APKs (see [Releases](../../releases)).
- **mDNS removed.** The previous `{name}.video-library.local` advertising is gone — connect with the **direct IP + port** from the ON THIS DEVICE list.

## ✨ Features

- **On-device web server** — Flask + Werkzeug + Socket.IO, bundled with a real CPython runtime. Nothing leaves your phone.
- **Three exposure modes** — device-only (`127.0.0.1`), LAN (`0.0.0.0`), or Internet (via your own tunnel — see below).
- **Per-interface IP list** — every active IP (Wi-Fi, Mobile, VPN, Ethernet…) is shown with a label. **Tap to open**, **long-press to copy**.
- **Adaptive streaming** — HTTP `Range` requests (206 Partial Content) so playback seeks instantly and works on TVs and phones.
- **Multi-track support** — ffmpeg-kit based audio/subtitle track switching and WebVTT extraction on-device (all ABIs: arm64-v8a / armeabi-v7a / x86 / x86_64), plus sidecar subtitle files on every ABI.
- **Two web UIs** — Legacy (default, TV/old-browser friendly) and Modern glassmorphism; both based on the 3.5.3 design, switchable via `?mode=` or a cookie.
- **Legacy-TV mode** — user-agent fingerprinting + H.264-only gating for old smart TVs.
- **Admin panel** — PBKDF2-SHA256 login, roles/permissions, per-IP and per-user blocking, activity tracking, live stats, cache clearing.
- **Live stats** — active users, CPU and RAM (Kotlin `/proc/self/stat` sampler + `/proc/meminfo`).
- **Global text box** — real-time broadcast to all viewers over Socket.IO.
- **Native Library & Upload screens** — browse (RecyclerView) and upload (streaming) directly in the app.
- **Library tools** — search, sort (name / date / size), and pagination.
- **Premium glassmorphism UI** — dark + light glass themes, animated aurora background, original SVG icon set, full **RTL / Persian** support, responsive down to phones.
- **DayNight native UI** — the Android screens follow the system light/dark theme.

## 📱 Requirements

- Android **8.0 (API 26)** or newer.
- Any of the shipped ABIs: **arm64-v8a**, **armeabi-v7a**, **x86**, **x86_64**, or **universal**. On-device ffmpeg track switching works on **all four ABIs** (and the universal APK).
- Storage access: grant **All-files access** so the app can read your video folders (Android scoped storage otherwise hides external paths).

## 🚀 Getting started

1. Install the APK from [Releases](../../releases) — see the [release matrix](#release-matrix) to pick the right ABI.
2. Open the app and choose a **video folder** (or paste a path like `/storage/emulated/0/Movies`).
3. Pick a **port** (default `5000`) and an **exposure mode**. The app checks the port is free on start and can pick a **random** one for you.
4. Set an **admin user + password** (6+ chars) to secure the server.
5. Tap **Start**. The **ON THIS DEVICE** list shows every reachable IP — tap one to open the library in a browser on any device on the same network.

## 🌐 Exposure modes

| Mode | Bind | Reachable from | Notes |
|------|------|----------------|-------|
| Device only | `127.0.0.1` | This phone | Safest. |
| LAN | `0.0.0.0` | Any device on your Wi-Fi | Disable Wi-Fi AP/client isolation if peers can't connect. |
| Internet | — | Anywhere | Android cannot publish a public port itself. Pair with a tunnel such as **Cloudflare Tunnel**, **Tailscale Funnel**, or **ngrok**. |

> **Connecting:** use the plain `http://<ip>:<port>` shown in the ON THIS DEVICE list. mDNS (`.video-library.local`) was removed in 4.0.1 — direct IP + port only.

## 🛠️ Building from source

```bash
# JDK 17, Android SDK (platform 36) and an internet connection are required.
echo "sdk.dir=/path/to/Android/sdk" > local.properties
./gradlew :app:assembleDebug
# APK -> app/build/outputs/apk/debug/app-debug.apk
```

**About native dependencies:** `cryptography` and `psutil` ship no Android wheels and need the NDK to compile, so they are **not** in the default pip set. The app degrades gracefully without them:
- No `cryptography` → settings/config are stored **plaintext** (the admin password is still PBKDF2-hashed).
- No `psutil` → CPU/RAM come from the Kotlin `/proc` sampler and `/proc/meminfo` readers instead.

To enable encryption, add `cryptography` to the `chaquopy { ... pip { install ... } }` block in `app/build.gradle` and build with an NDK installed.

### Release matrix

```bash
./gradlew :app:assembleRelease
# APKs -> app/build/outputs/apk/release/
```

Release builds produce a per-ABI matrix plus a universal APK:

| Artifact | ABI | On-device ffmpeg (track switching) |
|----------|-----|------------------------------------|
| `…-v4.1.0-arm64-v8a.apk` | arm64-v8a | ✅ Yes |
| `…-v4.1.0-armeabi-v7a.apk` | armeabi-v7a | ⚠️ Bundled, pending real-device check |
| `…-v4.1.0-x86.apk` | x86 | ⚠️ Bundled, pending real-device check |
| `…-v4.1.0-x86_64.apk` | x86_64 | ✅ Yes |
| `…-v4.1.0-universal.apk` | all | ✅ Yes (all ABIs) |

**Most modern phones → `arm64-v8a`.** Unsure? Use **universal** (largest, works everywhere). The release `versionCode` is **5**.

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
app/src/main/java/com/webmedialive/library/   Kotlin: UI (native Library/Upload), foreground service, FFmpegBridge, CPU sampler
app/src/main/python/                          Modular Python backend: server.py, config.py, media.py, auth.py, logging_mod.py, ui_legacy.py, ui_modern.py
app/src/main/res/                             Material 3 DayNight resources
```

## ⚠️ Known limitations

- **ffmpeg-kit ABIs:** as of 4.0.9 the bundled **full-gpl** ffmpeg-kit carries native libs for **arm64-v8a, armeabi-v7a, x86 and x86_64**, so on-device audio/subtitle track switching is supported on **all four ABIs** (and the universal APK — which is the largest download). **Pending verification (4.1.0):** arm64-v8a and x86_64 are confirmed working on real devices, but the **armeabi-v7a / x86** runtime behavior could not yet be tested (the available test device is arm64) — the libs are bundled, full on-device behavior on those ABIs is pending real-device confirmation.
- **Internet exposure** requires an external tunnel.
- Google Fonts load only when the viewer has internet; otherwise the UI falls back to system fonts.

## 📄 License

Distributed under the **GNU GPL v3.0**. See [LICENSE](LICENSE).

Copyright (C) 2026 **Aminiow**

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version.
