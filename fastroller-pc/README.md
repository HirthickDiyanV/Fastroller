# Fastroller PC Receiver (ViGEmBus)

Windows 10/11 desktop receiver, controller visualizer, Custom Layout Maker, F1 25 UDP telemetry bridge, and Slideshow Laser Pointer overlay for **Fastroller** (built with **ViGEmBus** + Win32 `SendInput`).

## Quick Start
1. Run **`Fastroller.exe`** (installed via `Fastroller-Setup.exe` to `%LOCALAPPDATA%\Programs\Fastroller\`).
2. Open **Fastroller** (`Fastroller.apk`) on your Android phone.
3. Connect over **USB (ADB)** (lowest lag — enable USB debugging) or **Wi-Fi** (enter the phone's IP shown on screen, default port `3141` for P1, `3142–3144` for P2–P4).
4. Choose a mode on your phone:
   - **Joystick:** Xbox 360 (`VX360Gamepad`) or PlayStation DualShock 4 (`VDS4Gamepad`, auto-selected with instant `<DS4>` handshake for PS5 DualSense layouts).
   - **Mouse / Trackpad / Mouse by pointing:** Win32 `SendInput` mouse & scroll. Use **`Calibrate Pointer`** (Top-Left → Bottom-Right) once for accurate 2-corner pointing in any orientation.
   - **Slideshow presenter / Slideshow + Laser:** Slide navigation (`F5`, `ESC`, `Next`, `Prev`, `White`, `Black`, `First`, `Last`) plus a **click-through glowing Laser Pointer overlay** that reuses your `Mouse by pointing` calibration.

## Slideshow Laser Pointer & Anti-Jitter Controls
Located in the **Slideshow Laser Pointer** card right below the Xbox 360 visualizer on the **Controller & Connection** tab:
- **Color:** Red, Green, Cyan, or Yellow.
- **Laser Radius (px):** `4` px (pinpoint dot) to `30` px (large auditorium dot), default `8` px.
- **Pointer Stability %:** Adaptive 1-Euro anti-jitter filter (`0–100%`, default `65%`) shared by **both** *Mouse by pointing* and *Slideshow + Laser*.
- **Also move cursor:** Optional toggle (OFF by default so only the glowing dot floats over slides).
- **Preview Laser:** Shows a 2.5s animated laser dot preview in the center of your screen.

All settings persist automatically per player slot (`P1–P4`) in `settings.json`.

## Background Mode (System Tray)
- Leave **Run in background** checked (default ON) to minimize Fastroller to the Windows System Tray when you close the window (`X`) or click **Hide to Tray**.
- Controllers, F1 25 telemetry, rumble, and the Slideshow Laser keep running at ~0% CPU.
- **Left-click** the tray icon to reopen; **right-click** for **Open**, **Re-center**, **Slideshow Laser** toggle, or **Exit Fastroller**.
- Launch with `Fastroller.exe --tray` to start straight in the system tray (e.g. from Windows Startup).

## Running From Source
```powershell
pip install --user vgamepad
python fastroller_gui.py
```

## Command-Line Mode
```powershell
python fastroller_pc.py --stats
python fastroller_pc.py --host 192.168.1.42 --stats
python fastroller_pc.py --host 192.168.1.42 --tilt-angle 90 --deadzone 0.04 --swap-sticks --stats
```

## Xbox 360 / DualShock 4 Button Order
`A / ✕`, `B / ○`, `X / □`, `Y / △`, `LB / L1`, `RB / R1`, `BACK / CRT`, `START / OPT`, `L3`, `R3`, `GUIDE / PS`, `DPAD_UP`, `DPAD_DOWN`, `DPAD_LEFT`, `DPAD_RIGHT`, plus digital triggers (`LT / L2`, `RT / R2`) and `TP_CLICK`.
