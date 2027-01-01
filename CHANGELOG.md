# Changelog

All notable changes to **Android Web Video Library** are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [4.1.0] - 2027-01-01

### Fixed
- **Multi-file upload now actually transfers every file.** Previously the upload token was revoked after the FIRST file and the active-user limit rejected the rest, so only ~1 of N files landed while the progress bar still showed 100%. Now each file uploads sequentially, the token is revoked only when the last file finishes (or its file limit is reached), and token uploads are no longer blocked by the active-user cap.
- **Active-user count no longer explodes.** The phone's own localhost requests are excluded and idle sessions are auto-pruned (15 min), so the dashboard no longer inflates to dozens of phantom users from 127.0.0.1. Separate browsers on the same IP stay distinct (stable per-browser session id).
- **Dashboard shows ALL interface IPs** (LAN / VPN / mobile) instead of only the VPN/primary address — the app now passes its full interface list to the server.
- **Upload tokens: accurate accounting + usage logging.** Files/size counts are tracked correctly; each token records which IP(s) used it and its final outcome (used / revoked-unused / expired-unused). Expired/revoked tokens no longer show a Revoke button.
- **Duplicate uploads are renamed and added** (e.g. `file.mkv` → `file (1).mkv`) instead of being ignored.
- **Upload page state machine + rollback.** The Upload button stays disabled until a token verifies and files are chosen; once files are chosen the token/verify are locked; chosen files are listed with remove/reset; and if an upload is abandoned (e.g. 1 of 3 sent), the partial files are deleted on the server and the token is revoked.
- **Revoke now stays on the Tokens tab** and shows a confirmation message.
- **Global text box** now requires a display name and stamps each message with time + name.

### Known / pending
- **armv7 / x86 full on-device behavior is pending real-device verification.** The ffmpeg-kit native libs are now bundled for all four ABIs, but the armeabi-v7a runtime could not be tested on the available (arm64) device; arm64-v8a and x86_64 are verified working.

## [4.0.9] - 2027-01-01

### Changed
- **On-device audio/subtitle track switching + WebVTT extraction now work on ALL ABIs.** The bundled ffmpeg-kit was switched to the **full-gpl (FFmpeg 6.0 LTS)** AAR that carries native libs for **arm64-v8a, armeabi-v7a, x86, and x86_64**. Previously only arm64-v8a and x86_64 had ffmpeg-kit native libs, so armeabi-v7a and x86 builds streamed video but fell back to direct streaming without track switching/subtitle extraction. That limitation is now removed — every release APK (and the universal APK) supports full multi-track audio selection and embedded/sidecar subtitle extraction on-device.

## [4.0.8] - 2027-01-01

### Fixed
- **Phone-created admins are now reliably protected from deletion on existing installs.** Previously an admin that was seeded before the `local` flag existed could still show a Delete button (and be deleted) from the web admin panel. The admin configured on the phone (Settings > Admin username) is now always protected, regardless of when it was created.
- **Pending-admin "expired" state now displays before removal.** When a pending admin request expires, the in-app approvals card shows "This approval has expired" for a few seconds and then removes the row, instead of the row vanishing immediately. The pending list is also now resilient to transient poll errors (a failed refresh no longer wipes the visible list).

## [4.0.6] - 2027-01-01

### Added
- **Copyable full token text.** The admin **Tokens** tab now shows the complete token (not truncated) with a one-tap **Copy** button.
- **Token size in MB + per-token file limit.** Tokens can be issued by maximum size in MB and a maximum number of files; the tab shows live usage (files used / limit, MB used / limit, time left).
- **Auto-revoke on completion.** An upload token is revoked automatically once the uploader finishes sending their file(s); it still also expires on the admin-set interval.
- **Upload page token flow.** A token entry box with a **Verify** action shows the token's limits/details, then multi-file selection with a live per-file 0–100% upload progress bar (Legacy + Modern).
- **Silent phone notification on a new admin request.** When someone creates an admin from the web, the app posts a silent (no-sound) notification so the owner can approve or reject.
- **Pending-admin countdown.** The in-app approvals card ticks down each second; when a request expires it shows "This approval has expired" for 5 seconds, then is removed from the list.
- **Back to top** and **Back to selected** buttons in both web UIs.

### Changed
- **CPU / RAM shown as clean integer percentages** (e.g. "53%") instead of long floats, on the admin dashboard and live stats.
- **Phone-created admins are protected** — an admin created on the phone cannot be deleted from the web admin panel (shown as "(protected)").

## [4.0.5] - 2027-01-01

### Added
- **New-admin phone approval.** Creating a new admin now requires **approval on the phone** with a configurable timeout (default 120s); the web "create admin" queues a pending request instead of activating immediately.
- Admin **Tokens** tab: optional custom token value plus a **Generate random** button.
- Admin **Users** tab: a per-user **Block** button (unblocking stays only in the IP-list tab).

## [4.0.4] - 2027-01-01

### Fixed
- Bug fixes for the pending-admin bridge.

## [4.0.3] - 2027-01-01

### Added
- The active **port is shown on the Android Home screen**, with a "listening" indicator when the server is running.
- The Modern UI gained the same **sticky-bar hide** and **stretch/fullscreen** player controls as Legacy.

### Changed
- The Modern web UI library list is now **one item per row**.

## [4.0.2] - 2027-01-01

### Fixed
- The **Modern view is now a real route** (`/modern` and `/legacy`), and the Android "Web UI style" setting actually reaches the server (previously the view was stuck on Legacy).

## [4.0.1] - 2027-01-01

### Added
- **On-device audio/subtitle track switching via ffmpeg-kit.** The app now bundles the ffmpeg-kit native library (FFmpeg 7.1.7) and bridges it to the Python backend (`FFmpegBridge.kt` → `media.py`), enabling audio-track selection and WebVTT extraction of embedded / sidecar subtitles directly on the phone. **Limitation:** the bundled ffmpeg-kit AAR ships native libs for **arm64-v8a and x86_64 only**, so on-device track switching works on those ABIs; armeabi-v7a and x86 builds stream video but fall back to direct streaming without track switching.
- **Port availability check + random port.** Before starting, the app verifies the chosen port is free; if it is in use it shows an alert and offers to pick a random available port. A **Random** button in Settings auto-selects a free port.
- **Native Library & Upload screens.** Library (RecyclerView) and Upload (streaming) are now real app screens instead of web pages loaded in a WebView.
- **Dual web UIs.** A **Legacy** UI (optimized for TVs / older browsers) alongside the **Modern** glassmorphism UI, switchable via `?mode=legacy` / `?mode=modern` or a cookie.
- **Player sticky top bar** with a **hide** button and a **stretch/fullscreen** button that fills the page with the video + subtitle area (with an exit/disable control).
- **Multi-ABI release matrix** shipping universal + arm64-v8a + armeabi-v7a + x86 + x86_64 APKs.

### Changed
- **Legacy UI is now the default** web interface.
- Both the Legacy and Modern UIs are rebuilt on the mature `web_media_live_3.5.3` design.
- **Modular backend:** the single-file Python was refactored into `server.py`, `config.py`, `media.py`, `auth.py`, `logging_mod.py`, `ui_legacy.py`, `ui_modern.py`.
- **Player display:** full filenames are shown with word-wrap (no truncation), and native HTML5 `<track>` elements (plus an audio-track selector) are attached to the `<video>` so modern browsers render subtitles natively.
- **Live CPU/RAM stats** are shown in the UI, with CPU sampled from a Kotlin `/proc/self/stat` per-process sampler.

### Removed
- **mDNS advertising** — the `{name}.video-library.local` name is gone; connect with the direct IP + port only.

### Fixed
- **CPU% now displays correctly on-device** via the Kotlin `/proc/self/stat` sampler (the method Android/MIUI permits for apps).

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

[4.1.0]: https://github.com/Aminiow/Android-Web-Video-Library/releases/tag/v4.1.0
[4.0.9]: https://github.com/Aminiow/Android-Web-Video-Library/releases/tag/v4.0.9
[4.0.8]: https://github.com/Aminiow/Android-Web-Video-Library/releases/tag/v4.0.8
[4.0.6]: https://github.com/Aminiow/Android-Web-Video-Library/releases/tag/v4.0.6
[4.0.5]: https://github.com/Aminiow/Android-Web-Video-Library/releases/tag/v4.0.5
[4.0.4]: https://github.com/Aminiow/Android-Web-Video-Library/releases/tag/v4.0.4
[4.0.3]: https://github.com/Aminiow/Android-Web-Video-Library/releases/tag/v4.0.3
[4.0.2]: https://github.com/Aminiow/Android-Web-Video-Library/releases/tag/v4.0.2
[4.0.1]: https://github.com/Aminiow/Android-Web-Video-Library/releases/tag/v4.0.1
[3.1.0]: https://github.com/Aminiow/Android-Web-Video-Library/releases/tag/v3.1.0
