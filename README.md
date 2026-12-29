# Fastroller

Low-latency Android-to-Windows **steering wheel**, **Xbox 360 / PS4 (DualShock 4) controller**, **Trackpad / Pointing Mouse**, and **Slideshow Laser Pointer** fork of **DroidPad**, built with **ViGEmBus** (`vgamepad`) + Win32 `SendInput`.

> Made With Love, **Hirthick Diyan V** (`hirthickdiyan.v@gmail.com`)  
> Based on **DroidPad** by William Shackleton (`digitalsquid.co.uk`) · Icon by Sascha Lücking (Noun Project) · Licensed under **GPL v3**.

## Downloads

Grab prebuilt binaries from the **[Releases](../../releases)** page:
- **`Fastroller-Setup.exe`** — Windows installer (bundles `Fastroller.exe`, modern `adb`, ViGEmBus driver installer, and `Fastroller.apk`)
- **`Fastroller.apk`** — Android app (`minSdk 7`, `targetSdk 25` — works on Android 15)

## Key Features (v3.7.0)

- **Ultra-Low-Latency `UDP` / `TCP` Transport (`v3.7.0`, default `UDP`)** — Wi-Fi streams binary `DPAD` frames over **UDP** with wrap-safe stale-packet drop (zero TCP head-of-line blocking!) and a firewall-friendly `HI`/`OK` pinhole; **USB (ADB)** auto-uses low-latency TCP over the cable. Includes `1 ms` touch burst floor, `THREAD_PRIORITY_URGENT_DISPLAY` on Android, `timeBeginPeriod(1)` + `ABOVE_NORMAL` priority on Windows, `IPTOS_LOWDELAY`, zero-alloc packet reuse, `60 Hz` throttled UI updates, and live jitter readout (**`±X.X ms`**)

- **Background Mode & System Tray (`v3.6.0`)** — zero-dependency native Windows tray icon (`Shell_NotifyIconW`); closing Fastroller (or clicking **Hide to Tray**) keeps controllers, F1 25 telemetry, rumble, and the Slideshow Laser active at ~0% CPU. Right-click the tray icon for **Open**, **Re-center**, **Slideshow Laser** toggle, or **Exit**. Pass `--tray` to start minimized!

- **Multi-Controller Support (`P1–P4`)** — connect up to 4 phones simultaneously over USB (ADB) or Wi-Fi with zero extra overhead in single-player mode
- **Xbox 360 & PlayStation DualShock 4 (`ViGEmBus`)** — instant `<DS4>` handshake with zero Xbox flash when using PS5 DualSense layouts, pixel-exact 2-finger absolute touchpad (`0..1919 × 0..941`) + click, optional Windows cursor control, and dual Xbox/PS5 button labels (`A / ✕`, `B / ○`, `X / □`, `Y / △`, etc.)
- **Slideshow Laser Pointer (`v3.5.0–v3.5.2`)** — landscape **`Slideshow + Laser`** remote with hold-to-shine **LASER**, hands-free **Lock** toggle, **Center** reset, and slide controls; renders a **click-through, topmost glowing overlay** over PowerPoint, Google Slides, PDFs, browsers, and screen shares
  - Customize **Color** (`Red` / `Green` / `Cyan` / `Yellow`), **`Laser Radius (4–30 px)`** (default `8 px`), **Also move cursor**, and test anytime with **Preview Laser**
- **Pointing Mouse & 1-Euro Anti-Jitter Filter (`v3.4.1–v3.5.2`)** — orthogonal 2-corner **`Calibrate Pointer`** (`Top-Left → Bottom-Right`) works in any orientation with zero sign flips; shared **`Pointer Stability %`** slider (`0–100%`, default `65%`) eliminates hand tremor while staying snappy on fast sweeps for both **Mouse by pointing** and **Slideshow + Laser**
- **Mouse & Landscape Trackpad** — landscape `Trackpad` (`8×5` grid) and simple mouse with Left, Middle, Right, Scroll, and tap-to-click
- **Low-Latency Binary `DPAD` Protocol** — `TCP_NODELAY`, buffered reads, Gyroscope Wheel & Accelerometer Tilt steering
- **Built-in Presets** — **Racing Wheel (Pedals + Gyro)**, **Fighting Pad** (Street Fighter style with multi-input combo buttons), **Xbox Controller**, **PS5 DualSense**, **Mouse by pointing**, **Trackpad**, **Slideshow presenter**, and **Slideshow + Laser**
- **Custom Layout Maker (Android & PC)** — drag-and-drop editor, multi-input **Combo / Chord** buttons, spring-return pedals (`0% → 100%`), dual-axis Joystick `Axis X`/`Axis Y`, physical Volume key mapping, live PC Test Mode, **Monect `.mlo` importer**, per-phone isolated panels & friendly phone naming
- **Layout Folders** — collapsible folders on Android & PC (legacy `Joystick layout 1..8` grouped under `Classic Joysticks`)
- **F1 25 UDP Telemetry & Haptics** — 15-LED RPM lights, Gear/Speed/DRS/PIT/ERS HUD widgets, per-event **Upshift / Curb / Off-Track %** vibration sliders, and Xbox 360 force-feedback rumble
- **Monochrome Black/White UI** — switchable Black & White themes on Android

## Quick Start

1. Run **`Fastroller-Setup.exe`** on Windows (installs `Fastroller.exe`, modern `adb`, and ViGEmBus driver) and install **`Fastroller.apk`** on your Android phone.
2. Open **Fastroller PC** and **Fastroller** on your phone.
3. Connect over **USB (ADB)** (lowest lag — enable USB debugging) or **Wi-Fi** (enter the phone's IP shown on screen, port `3141`).
4. Pick any mode on your phone (**Joystick**, **Mouse**, **Trackpad**, **Mouse by pointing**, **Slideshow presenter**, or **Slideshow + Laser**).
5. For **Mouse by pointing** / **Slideshow + Laser**, click **`Calibrate Pointer`** once (aim at Top-Left → tap, aim at Bottom-Right → tap). Both modes share the same calibration and **`Pointer Stability %`** setting!

## Repository Layout

- `fastroller-android/` — Fastroller Android app source (Java / Android SDK)
- `fastroller-pc/` — Fastroller Windows PC receiver, GUI, Layout Maker, Laser Pointer overlay, bundled modern `adb`, and Inno Setup installer script (`Fastroller-Setup.iss`)
- `CHANGELOG.md` — full changelog and release SHA-256 hashes

## Privacy

Runs 100% locally over USB or Wi-Fi. No accounts, no tracking, no internet connection required.
