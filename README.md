# Fastroller

Low-latency Android-to-Windows **steering wheel**, **Xbox 360 / PS4 (DualShock 4) controller**, **Trackpad / Pointing Mouse**, and **Slideshow Laser Pointer** fork of **DroidPad**, built with **ViGEmBus** (`vgamepad`) + Win32 `SendInput`.

> Made With Love, **Hirthick Diyan V** (`hirthickdiyan.v@gmail.com`)  
> Based on **DroidPad** by William Shackleton (`digitalsquid.co.uk`) · Icon by Sascha Lücking (Noun Project) · Xbox photo by Pedro Bariak (Unsplash) · Licensed under **GPL v3**.

## Downloads

Grab prebuilt binaries from the **[Releases](../../releases)** page:
- **`Fastroller-Setup.exe`** — Windows installer (bundles `Fastroller.exe`, modern `adb`, ViGEmBus driver installer, and `Fastroller.apk`)
- **`Fastroller.apk`** — Android app (`minSdk 7`, `targetSdk 25` — works on Android 15)

## Key Features (v4.5.1)

- **Live Xbox Series & PlayStation DualSense Visualizer (`v4.5.0–v4.5.1`)**
  - **Xbox mode:** uses a clean transparent **Xbox Series X|S photo** (Unsplash, courtesy of Pedro Bariak) with pixel-aligned live moving thumbsticks (`L3`/`R3` halo), colored `A/B/X/Y` glow highlights, `D-Pad` arrows, `View/Menu/Guide` rings, floating analog `LT/RT` fill triggers, and `LB/RB` bumper pills.
  - **PlayStation mode:** auto-switches live to the procedural anti-aliased SDF **PlayStation DualSense** silhouette with symmetric sticks, `△/○/□/✕`, `L1/R1/L2/R2`, and a **live 2-finger Touchpad** showing real-time finger dots + click flash.

- **6 Matching Themes + Instant PC Theme Switcher (`v4.3.3–v4.4.0`)**
  - Choose between **Soft Dark** (default), **OLED Black**, **Soft Light**, **Midnight Slate**, **Racing Carbon**, and **Nord Frost** on both **PC** (live **Theme** dropdown in the top bar — zero restart!) and **Android** (**Settings → Theme**).
  - Pure-Python **anti-aliased SDF sprites** render razor-smooth joystick wells, thumb knobs, and round buttons with zero extra dependencies, paired with subtle **110 ms hover animations** and crisp flat color-change palette buttons.
- **PowerPoint-Style Smooth Horizontal Tab Swiping (`v4.3.5–v4.4.1`)**
  - Swipe left/right anywhere across **`JOYSTICK` ↔ `MOUSE` ↔ `SLIDESHOW` ↔ `COMMUNITY`** with live finger tracking and a snappy **`195 ms`** synchronized side-by-side **Push** transition.
  - Zero cooldown between back-to-back flicks, plus smooth transitions on tab-header taps and short fast flicks.
- **Live 1:1 Phone Layout Mirroring — Zero Gameplay Lag (`v4.4.0–v4.4.2`)**
  - No manual **"Push"** button required: PC Layout Maker mirrors your phone's layouts and folders automatically.
  - **All phone layouts visible on PC:** displays the 4 built-in presets (**Racing Wheel**, **Fighting Pad**, **Xbox Controller**, **PS5 DualSense**) plus the **`Classic Joysticks`** folder (all 8 classic layouts) tagged `• Built-in` right alongside your custom phone layouts.
  - **USB ADB:** automatic 2-way newest-wins sync on plug-in, connect, save, folder create, duplicate, move, delete, and Community install. Android stores layouts in the ADB-visible `Custom layouts` directory and automatically migrates legacy internal files once.
  - **Wi-Fi:** one-shot background sync (`DCMD cmd=6` / `<SYNC>`) pushes layouts right after connect without touching the live input loop.
  - A gentle 4-second live sync poll runs **only** while the **Custom Layout Maker** tab is open — **0% lag while playing games** or minimized to tray.
- **Community Layouts with Full-Width Labeled Previews (`v4.2.0–v4.4.4`)**
  - First-class **`Community`** tab on **both** PC and Android (right alongside **Joystick**, **Mouse**, and **Slideshow**) plus the live **[Fastroller Layout Hub](https://hirthickdiyanv.github.io/Fastroller/)**.
  - **Full-width labeled layout previews** inside every card on **Android, PC, and Web Hub** showing real button names, joystick crosshairs (`LS`/`RS`), pedal tracks, `TOUCHPAD`, `RPM` LED dots, and `HUD` widgets before tapping **Install**.
  - **In-app Google Sign-In (OAuth 2.0 + PKCE)** on PC (loopback + **Windows DPAPI**) and Android (`fastroller://auth` deep-link — zero Google SDK bloat, APK stays ~1 MB).
  - **Long-press any custom layout on Android → `Share to Community`** to publish directly from the app — no manual JSON uploading.
  - Browse, search, filter by game, sort, like, report, delete your own, and 1-tap **Install** straight into your layouts.
  - Backed by Supabase + strict Row-Level Security (public `sb_publishable_` key only, no emails exposed, data-only JSON ≤ 32 KB).
- **Auto-Updater on Both PC & Android (`v4.0.0–v4.1.11`)**
  - Both Windows and Android check GitHub Releases automatically on launch, verify **SHA-256**, download, and install cleanly with **zero ADB dependency**. Toggle off anytime (**`Auto-update`** on PC, **Settings → Updates** on Android).
  - Silent background PC updates via pure-GUI VBScript (`wscript.exe //B //NoLogo` — no flashing terminal windows) with full PyInstaller environment reset (`_MEIPASS2` / `_PYI_*` stripped).
  - Android delegates directly to the native Package Installer with full `UpdateFileProvider` metadata (fixes Android 15 / Xiaomi HyperOS install loops).
- **PC ↔ Phone Version & Protocol Mismatch Alerts (`v4.1.5–v4.1.6`)**
  - Lightweight `<APPVER=...><PROTO=1><WARN>` handshake tags warn both PC and phone (via `DCMD cmd=5`) when versions differ, with 1-tap **Check Updates** — zero ongoing latency overhead.
- **Single-Instance Guard & System Tray** — launching `Fastroller.exe` when already running restores the existing window from the tray.
- **Pedal 100% Hold Cushion, Joystick Drag Lock & Radial Rim Clamping (`v3.8–v4.1.10`)**
  - Shortened pedal track with customizable **`Top Space %` (`0–45%`)** resting cushion above `100%`, dragging tall pedals below the bottom edge, and draggable/auto-docking settings panel on Android.
  - Toggleable **Joystick drag lock (outside bounds)** (`Settings → Controls`, ON by default) with true radial circular clamping so the circle rim is 100% max in every direction including diagonals.
- **Ultra-Low-Latency Engine & `UDP` / `TCP` Transport (default `UDP` on Wi-Fi)**
  - **Wi-Fi:** binary `DPAD` frames stream over **UDP** with wrap-safe stale-packet dropping and `HI`/`OK` pinhole on port `3141` (`Proto: [UDP ▼]` shown cleanly only when **Wi-Fi IP** is selected).
  - **USB (ADB):** automatic low-latency TCP over the cable (`USB` badge).
  - `1 ms` touch/button burst floor & `THREAD_PRIORITY_URGENT_DISPLAY` on Android, `timeBeginPeriod(1)` & `ABOVE_NORMAL` priority on Windows, `IPTOS_LOWDELAY`, zero-allocation packet reuse, and fixed-width jitter-free `Hz` / `ms` / `±jitter` readout.
- **Background Mode & Native Windows System Tray** — zero-dependency tray icon; closing Fastroller keeps controllers, F1 25 telemetry, rumble, and the Slideshow Laser running at ~0% CPU. Launch with `--tray` to start minimized.
- **Multi-Controller Support (`P1–P4`)** — connect up to 4 phones simultaneously over USB (ADB) or Wi-Fi with zero extra overhead in single-player mode.
- **Xbox 360 & PlayStation DualShock 4 (`ViGEmBus`)** — instant `<DS4>` handshake with zero Xbox flash on PS5 DualSense layouts, pixel-exact 2-finger absolute touchpad (`0..1919 × 0..941`) + click, optional Windows cursor control, and dual Xbox/PS5 button labels.
- **Slideshow Laser Pointer & Pointing Mouse** — landscape **`Slideshow + Laser`** remote with hold-to-shine **LASER**, **Lock** toggle, **Center** reset, customizable **Color** and **`Laser Radius (4–30 px)`**, orthogonal 2-corner **`Calibrate Pointer`** (shows true DPI-accurate physical monitor resolution), and shared **`Pointer Stability %`** (1-Euro filter).
- **Custom Layout Maker (Android & PC)** — drag-and-drop editor, multi-input **Combo / Chord** buttons, spring-return pedals, dual-axis Joystick `Axis X`/`Axis Y`, physical Volume key mapping, live PC Test Mode, per-phone isolated panels & friendly phone naming.
- **F1 25 UDP Telemetry & Haptics** — 15-LED RPM lights, Gear/Speed/DRS/PIT/ERS HUD widgets, per-event **Upshift / Curb / Off-Track %** vibration sliders, and Xbox 360 force-feedback rumble.

## Quick Start

1. Run **`Fastroller-Setup.exe`** on Windows (installs `Fastroller.exe`, modern `adb`, and ViGEmBus driver) and install **`Fastroller.apk`** on your Android phone.
2. Open **Fastroller PC** and **Fastroller** on your phone.
3. Connect over **USB (ADB)** (lowest lag — enable USB debugging) or **Wi-Fi IP** (enter the phone's IP shown on screen, port `3141`, **`UDP`** recommended).
4. Pick any mode on your phone (**Joystick**, **Mouse**, **Trackpad**, **Mouse by pointing**, **Slideshow presenter**, or **Slideshow + Laser**), or browse/share in **Community**.
5. For **Mouse by pointing** / **Slideshow + Laser**, click **`Calibrate Pointer`** once (aim at Top-Left → tap, aim at Bottom-Right → tap). Both modes share the same calibration and **`Pointer Stability %`** setting.

## Repository Layout

- `fastroller-android/` — Fastroller Android app source (Java / Android SDK)
- `fastroller-pc/` — Fastroller Windows PC receiver, GUI, Layout Maker, Community client, Laser Pointer overlay, System Tray, bundled modern `adb`, and Inno Setup installer script (`Fastroller-Setup.iss`)
- `community/` — Supabase Postgres + RLS schema (`schema.sql`), 5-minute setup guide (`SETUP.md`), and static **Fastroller Layout Hub** web app (`hub/`)
- `CHANGELOG.md` — full changelog and release SHA-256 hashes

## Privacy

Runs 100% locally over USB or Wi-Fi. No tracking and no cloud telemetry. Optional internet requests are used only for:
1. Checking GitHub Releases for app updates (toggle off **`Auto-update`** on PC or **Settings → Updates** on Android to disable).
2. The lazy-loaded **Community** tab (zero requests until you open the tab; Google Sign-In is optional and only needed to upload, like, or report).
