# Changelog

All notable changes to **Android Web Video Library** are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [3.1.0] - 2026-12-31

### Added
- **Signed release matrix**: custom release keystore (alias `awvl-release`) + `keystore.properties` (both gitignored, with a committed `.example`). `assembleRelease` now emits per-ABI APKs (armeabi-v7a / arm64-v8a / x86 / x86_64) **plus** a universal APK, each with a unique `versionCode` (51–54, universal 50) and descriptive filenames, with `CHECKSUMS.txt` (SHA-256 + MD5).
- **GitHub Actions CI** (`.github/workflows/build.yml`): builds the release matrix on push to `main`, on `v*` tags, and on manual dispatch; on a `v*` tag it auto-attaches the APKs + checksums to the matching GitHub release. Falls back to unsigned/debug when the signing secrets are not set.
- **Committed Gradle wrapper** (`gradlew`, `gradlew.bat`, `gradle-wrapper.jar`) so the repo builds self-contained in CI and on a fresh clone.
- **Per-interface IP list** ("ON THIS DEVICE"): enumerates every active IPv4 across Wi-Fi, Mobile, VPN, Ethernet and bridge interfaces, each auto-labeled. **Tap to open** `http://<ip>:<port>`, **long-press to copy** the IP. Link-local (`169.254.*`) addresses are tagged; an empty state is shown when no network IP exists.
- **Editable + regenerable mDNS name**: the random `{id}` part can be typed by hand or regenerated with the **New** button, always preserving the `{id}.video-library.local` format.
- **Live mDNS URL indicator**: green when advertising is on, red when off; the URL is tappable to open and long-pressable to copy.
- **URL overrides for testing/theming**: `?theme=` and `?dir=` force theme and text direction.

### Fixed
- **CPU/RAM now display on-device.** MIUI/Android blocks `/proc/stat`, `/proc/loadavg` and `getloadavg()` for apps, so a `/proc/self/stat` process-CPU sampler was added as a fallback (RAM reads `/proc/meminfo`).
- **`/api/live-stats` returned 500** — the server was handed the `SocketIO` object instead of the Flask WSGI app.
- **Admin and Settings pages** had broken button/form styling — rebuilt with consistent components.
- **Top of the settings screen was clipped** under the status bar — fixed with system-bar insets (`fitsSystemWindows`).

### Changed
- Premium **glassmorphism redesign** of the entire web UI (dark + light glass, animated aurora background, original SVG icon set, sculpted pill buttons, micro-animations, full RTL/Persian support, responsive mobile layout).
- Native Android UI switched to a Material 3 **DayNight** glass theme with matching light/dark palettes.

## [3.0-premium]

### Added
- Full cross-version merge of the original Flask sources into a single embedded backend.
- Upload page/route, per-file size + date metadata, server-side sorting and pagination, external sidecar subtitles, `/audio/<file>/<track>` extraction, `/toggle_legacy`.
- Tabbed admin panel (Dashboard / Users / Config / Admins / IP list) with live user list and server-config editor.
- Chaquopy-embedded Python runtime; JmDNS `.video-library.local` advertising; foreground service to keep the server alive.

## [2.0-combined]

### Added
- Initial single merged backend combining the 3.x media engine with the `__8`/`__9` security/admin system and the global text-box WebSocket.
- LAN/device exposure modes, admin login, live-stats API, legacy-TV mode.
- First Android packaging (Chaquopy + Kotlin settings UI).

## [1.0-combined]

### Added
- Baseline port of the stable `web_media_live_3.5.3` engine to an Android foreground service: video scanning, ffprobe track detection, WebVTT extraction, HTTP Range streaming, and the browser player.

[3.1.0]: https://github.com/Aminiow/Android-Web-Video-Library/releases/tag/v3.1.0
