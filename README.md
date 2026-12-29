# Fastroller

Low-latency Android-to-Windows **steering wheel**, **Xbox 360 / PS4 (DualShock 4) controller**, **Trackpad / Pointing Mouse**, and **Slideshow Laser Pointer** fork of **DroidPad**, built with **ViGEmBus** (`vgamepad`) + Win32 `SendInput`.

> Made With Love, **Hirthick Diyan V** (`hirthickdiyan.v@gmail.com`)  
> Based on **DroidPad** by William Shackleton (`digitalsquid.co.uk`) · Icon by Sascha Lücking (Noun Project) · Licensed under **GPL v3**.

## Downloads

Grab prebuilt binaries from the **[Releases](../../releases)** page:
- **`Fastroller-Setup.exe`** — Windows installer (bundles `Fastroller.exe`, modern `adb`, ViGEmBus driver installer, and `Fastroller.apk`)
- **`Fastroller.apk`** — Android app (`minSdk 7`, `targetSdk 25` — works on Android 15)

## Key Features (v4.3.0)

- **Community Layouts (`v4.2.0–v4.3.0` — Live, Lazy-Loaded, 0 ms Controller Lag)**
  - First-class **`Community`** tab on **both** PC and Android (right alongside **Joystick**, **Mouse**, and **Slideshow**!) plus the live **[Fastroller Layout Hub](https://hirthickdiyanv.github.io/Fastroller/)**.
  - **In-app Google Sign-In (OAuth 2.0 + PKCE)** on PC (loopback + **Windows DPAPI**) and Android (`fastroller://auth` deep-link — zero Google SDK bloat, APK stays ~1 MB!).
  - **Long-press any custom layout on Android → `Share to Community`** to publish directly from the app — no manual JSON uploading!
  - Browse, search, filter by game, sort, like, report, delete your own, and 1-tap **Install** straight into your layouts.
  - Backed by Supabase + strict Row-Level Security (public `sb_publishable_` key only, no emails exposed, data-only JSON ≤ 32 KB).

- **Auto-Updater on Both PC & Android (`v4.0.0–v4.1.6`)**
  - Both Windows and Android check GitHub Releases automatically on launch, verify **SHA-256**, download, and install cleanly with **zero ADB dependency**. Toggle off anytime (**`Auto-update`** on PC, **Settings → Updates** on Android) or check manually!
  - Displays the current version right next to the **Updates** button on PC (`[Updates] v4.1.8`) and inside **Settings → Updates → Check for updates now** on Android.
  - **PC** applies silent upgrades via a clean temp batch script with full PyInstaller environment reset (`_MEIPASS2` / `_PYI_*` stripped) so relaunch works reliably.
  - **Android** delegates directly to Android's native Package Installer (no `canRequestPackageInstalls()` loop on Android 15 / Xiaomi HyperOS) with full `UpdateFileProvider` metadata.
- **PC ↔ Phone Version & Protocol Mismatch Alerts (`v4.1.5–v4.1.6`)**
  - Sends lightweight `<APPVER=...><PROTO=1><WARN>` tags **once** during the initial TCP handshake (zero ongoing latency overhead).
  - **Same `PROTO`, different app version:** connects normally without interrupting gameplay, shows a subtle amber banner on PC with a **Check Updates** button, and displays a non-blocking **Version Mismatch** dialog on the phone via `DCMD cmd=5` (`CMD_VERSION_WARN`) with a 1-tap **Check Updates** button.
  - **Different `PROTO` (breaking wire-format change):** cleanly stops the session and alerts both PC and phone which side needs updating.
  - 100% backward-compatible with older Fastroller builds (legacy phones simply skip `<WARN>`).
- **Single-Instance Guard & System Tray** — launching `Fastroller.exe` when already running restores the existing window from the tray.
- **Pedal 100% Hold Cushion & Draggable Layout Editor (`v3.8–v3.9.1`)** — shortened pedal track with customizable **`Top Space %` (`0–45%`)** resting cushion above `100%`, multi-touch pointer capture, dragging tall pedals below the bottom screen edge, and a draggable/auto-docking settings panel on Android.

- **Ultra-Low-Latency Engine & `UDP` / `TCP` Transport (default `UDP` on Wi-Fi)**
  - On **Wi-Fi**, binary `DPAD` frames stream over **UDP** with wrap-safe stale-packet sequence dropping (zero TCP head-of-line blocking) and a firewall-friendly `HI`/`OK` pinhole on port `3141`. The **`Proto: [UDP ▼]`** selector appears cleanly only when **Wi-Fi IP** is selected.
  - On **USB (ADB)**, Fastroller automatically uses low-latency TCP over the cable (cleanly labeled **`USB`** in the stats bar).
  - Includes a `1 ms` touch/button burst floor & `THREAD_PRIORITY_URGENT_DISPLAY` on Android, `timeBeginPeriod(1)` (`1 ms` timer tick) & `ABOVE_NORMAL` priority on Windows, `IPTOS_LOWDELAY`, zero-allocation packet reuse, `60 Hz` throttled UI updates, and a live jitter readout (**`±X.X ms`**).
- **Background Mode & Native Windows System Tray** — zero-dependency tray icon (`Shell_NotifyIconW`); closing Fastroller (or clicking **Hide to Tray**) keeps controllers, F1 25 telemetry, rumble, and the Slideshow Laser running at ~0% CPU. Left-click to reopen; right-click for **Open**, **Re-center**, **Slideshow Laser** toggle, or **Exit**. Launch with `--tray` to start minimized.
- **Multi-Controller Support (`P1–P4`)** — connect up to 4 phones simultaneously over USB (ADB) or Wi-Fi with zero extra overhead in single-player mode.
- **Xbox 360 & PlayStation DualShock 4 (`ViGEmBus`)** — instant `<DS4>` handshake with zero Xbox flash when using PS5 DualSense layouts, pixel-exact 2-finger absolute touchpad (`0..1919 × 0..941`) + click, optional Windows cursor control, and dual Xbox/PS5 button labels (`A / ✕`, `B / ○`, `X / □`, `Y / △`, etc.).
- **Slideshow Laser Pointer** — landscape **`Slideshow + Laser`** remote with hold-to-shine **LASER**, hands-free **Lock** toggle, **Center** reset, and slide controls; renders a **click-through, topmost glowing overlay** over PowerPoint, Google Slides, PDFs, browsers, and screen shares.
  - Customize **Color** (`Red` / `Green` / `Cyan` / `Yellow`), **`Laser Radius (4–30 px)`** (default `8 px`), **Also move cursor**, and test anytime with **Preview Laser**.
- **Pointing Mouse & 1-Euro Anti-Jitter Filter** — orthogonal 2-corner **`Calibrate Pointer`** (`Top-Left → Bottom-Right`) works in any orientation with zero sign flips; shared **`Pointer Stability %`** slider (`0–100%`, default `65%`) eliminates hand tremor while staying snappy on fast sweeps for both **Mouse by pointing** and **Slideshow + Laser**.
- **Mouse & Landscape Trackpad** — landscape `Trackpad` (`8×5` grid) and simple mouse with Left, Middle, Right, Scroll, and tap-to-click.
- **Built-in Presets** — **Racing Wheel (Pedals + Gyro)**, **Fighting Pad** (Street Fighter style with multi-input combo buttons), **Xbox Controller**, **PS5 DualSense**, **Mouse by pointing**, **Trackpad**, **Slideshow presenter**, and **Slideshow + Laser**.
- **Custom Layout Maker (Android & PC)** — drag-and-drop editor, multi-input **Combo / Chord** buttons, spring-return pedals (`0% → 100%`), dual-axis Joystick `Axis X`/`Axis Y`, physical Volume key mapping, live PC Test Mode, per-phone isolated panels & friendly phone naming.
- **Layout Folders** — collapsible folders on Android & PC (legacy `Joystick layout 1..8` grouped under `Classic Joysticks`).
- **F1 25 UDP Telemetry & Haptics** — 15-LED RPM lights, Gear/Speed/DRS/PIT/ERS HUD widgets, per-event **Upshift / Curb / Off-Track %** vibration sliders, and Xbox 360 force-feedback rumble.
- **Monochrome Black/White UI** — switchable Black & White themes on Android.

## Quick Start

1. Run **`Fastroller-Setup.exe`** on Windows (installs `Fastroller.exe`, modern `adb`, and ViGEmBus driver) and install **`Fastroller.apk`** on your Android phone.
2. Open **Fastroller PC** and **Fastroller** on your phone.
3. Connect over **USB (ADB)** (lowest lag — enable USB debugging) or **Wi-Fi IP** (enter the phone's IP shown on screen, port `3141`, **`UDP`** recommended).
4. Pick any mode on your phone (**Joystick**, **Mouse**, **Trackpad**, **Mouse by pointing**, **Slideshow presenter**, or **Slideshow + Laser**).
5. For **Mouse by pointing** / **Slideshow + Laser**, click **`Calibrate Pointer`** once (aim at Top-Left → tap, aim at Bottom-Right → tap). Both modes share the same calibration and **`Pointer Stability %`** setting.

## Repository Layout

- `fastroller-android/` — Fastroller Android app source (Java / Android SDK)
- `fastroller-pc/` — Fastroller Windows PC receiver, GUI, Layout Maker, Community client, Laser Pointer overlay, System Tray, bundled modern `adb`, and Inno Setup installer script (`Fastroller-Setup.iss`)
- `community/` — Supabase Postgres + RLS schema (`schema.sql`), 5-minute setup guide (`SETUP.md`), and static **Fastroller Layout Hub** web app (`hub/`)
- `CHANGELOG.md` — full changelog and release SHA-256 hashes

## Privacy

Runs 100% locally over USB or Wi-Fi. No accounts, no tracking, and no cloud telemetry. The only optional internet request is checking GitHub Releases for app updates — turn off **`Auto-update`** on PC or **Settings → Updates → Auto-check for updates** on Android to stay 100% offline.
