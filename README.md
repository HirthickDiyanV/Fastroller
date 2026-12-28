# Fastroller

Low-latency Android-to-Windows steering wheel & Xbox 360 controller fork of **DroidPad**, built with **ViGEmBus** (`vgamepad`) + Win32 `SendInput`.

> Made With Love, **Hirthick Diyan V** (`hirthickdiyan.v@gmail.com`)  
> Based on **DroidPad** by William Shackleton (`digitalsquid.co.uk`) · Icon by Sascha Lücking (Noun Project) · Licensed under **GPL v3**.

## Downloads

Grab prebuilt binaries from the **[Releases](../../releases)** page:
- **`Fastroller-Setup.exe`** — Windows installer (bundles `Fastroller.exe`, modern `adb`, ViGEmBus driver installer, and `Fastroller.apk`)
- **`Fastroller.apk`** — Android app (`minSdk 7`, `targetSdk 25` — works on Android 15)

## Key Features (v3.1.0)

- **Multi-Controller Support (`P1–P4`)** — connect up to 4 phones over USB (ADB) or Wi-Fi with zero extra overhead in single-player mode
- **Low-Latency Binary `DPAD` Protocol** — `TCP_NODELAY`, buffered reads, Gyroscope Wheel & Accelerometer Tilt steering
- **Built-in Presets** — zero-overlap **Racing Wheel (Pedals + Gyro)** & **Fighting Pad (D-Pad + 6 Buttons)** with digital `LT`/`RT` trigger buttons
- **Custom Layout Maker (Android & PC)** — drag-and-drop editor, spring-return pedals (`0% → 100%`), dual-axis Joystick `Axis X`/`Axis Y`, physical Volume key mapping, live PC Test Mode, per-phone isolated panels & friendly phone naming
- **Layout Folders** — collapsible folders on Android & PC (legacy `Joystick layout 1..8` grouped under `Classic Joysticks`)
- **F1 25 UDP Telemetry & Haptics** — 15-LED RPM lights, Gear/Speed/DRS/PIT/ERS HUD widgets, curb/shift/off-track vibration, and Xbox 360 force-feedback rumble
- **Monochrome Black/White UI** — switchable Black & White themes on Android

## Repository Layout

- `fastroller-android/` — Fastroller Android app source (Java / Android SDK)
- `fastroller-pc/` — Fastroller Windows PC receiver, GUI, Layout Maker, bundled modern `adb`, and Inno Setup installer script (`Fastroller-Setup.iss`)
- `CHANGELOG.md` — full changelog and release SHA-256 hashes

## Privacy

Runs 100% locally over USB or Wi-Fi. No accounts, no tracking, no internet connection required.
