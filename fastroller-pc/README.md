# Fastroller PC Receiver (ViGEmBus)

Replaces the legacy 2012 `droidpad.sys` kernel driver on Windows 10/11 with **ViGEmBus** (WHQL-signed virtual Xbox 360 controller) + Win32 `SendInput`.

## Requirements
- Windows 10/11 with **ViGEmBus** installed and running (already installed on this PC).
- Python 3 + `vgamepad` (already installed via `pip install --user vgamepad`).

## Quick Start
1. Install and open **Fastroller** (`Fastroller.apk`) on your Android phone and pick a mode (Joystick, Mouse, or Slideshow).
2. Double-click **`Start-Fastroller.bat`**:
   - **USB mode (lowest lag):** Enable USB debugging on the phone, plug it in, and leave the IP prompt blank. It auto-detects `adb.exe` and forwards port `3141`.
   - **Wi-Fi mode:** Make sure **"Only allow secure connections"** is **unchecked** in Fastroller Android settings, then enter the phone's IP shown on screen.

## Command-Line Options
```powershell
python fastroller_pc.py --stats
python fastroller_pc.py --host 192.168.1.42 --stats
python fastroller_pc.py --host 192.168.1.42 --tilt-angle 90 --deadzone 0.04 --swap-sticks --stats
```

## Xbox 360 Controller Mapping (Joystick Mode)
- **Phone Tilt (Accelerometer):** Left Stick (`LX`, `LY`)
- **On-screen Sliders 1–2:** Right Stick (`RX`, `RY`)
- **On-screen Sliders 3–4:** Triggers (`LT`, `RT`)
- **Buttons (in order):** `A`, `B`, `X`, `Y`, `LB`, `RB`, `BACK`, `START`, `L3`, `R3`, `GUIDE`, `DPAD_UP`, `DPAD_DOWN`, `DPAD_LEFT`, `DPAD_RIGHT`

## Compatibility
Works with both `Fastroller.apk` and `DroidPad-original.apk` over port `3141`.
