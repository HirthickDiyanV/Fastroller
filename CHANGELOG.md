# Fastroller (DroidPad Low-Latency) Master Changelog

Date: 2026-12-28  
Scope: End-to-end latency reduction and Android 15 compatibility across `Fastroller/` (`fastroller-android`, `fastroller-pc-legacy`, `fastroller-pc-driver`), with unmodified source preserved in `DroidPad-original/`.  
Wire Compatibility: Preserves existing `DPAD` / `DINF` / `DCMD` binary protocol and fallback classic text protocol.

## Folder Layout

- `DroidPad-original/` — exact copy of the original `droidpad-android`, `droidpad-pc`, and `droidpad-pc-driver` files.
- `Fastroller/` — modified low-latency + Android 15-compatible `fastroller-android`, `fastroller-pc-legacy`, `fastroller-pc-driver`, plus the new ViGEmBus-based `fastroller-pc` Windows receiver.
- `DroidPad-original.apk` — original DroidPad app rebuilt with `targetSdkVersion="25"` + `FloatMath` fix so it can install on Android 15 for A/B comparison.
- `Fastroller.apk` — modified low-latency + Android 15-compatible APK (previously `DroidPad-lowlag.apk`).

---

## 0. Fastroller PC Receiver (`Fastroller/fastroller-pc`) — New (Windows 11 ViGEmBus Replacement)

Replaces the expired 2012 `droidpad.sys` KMDF 1.09 driver (which fails on Windows 11 with `CR_NO_SUCH_DEVNODE` / `0x0000000D`) using **ViGEmBus** (`vgamepad` 0.2.0) + Win32 `SendInput`.

- `Fastroller/fastroller-pc/fastroller_pc.py`:
  - Connects over TCP port `3141` with `TCP_NODELAY = 1`, `SO_RCVBUF = 65536`, and cursor-buffered reads.
  - Auto-detects USB ADB devices (via `adb.exe` on PATH or `C:\Program Files\DroidPad\data\adb\adb.exe`) and forwards `tcp:3141`; also supports Wi-Fi via `--host <phone-ip>`.
  - Negotiates `<BINARY>\n` immediately while gracefully handling the initial classic text frame.
  - Maps **Joystick** mode to a WHQL-signed **ViGEmBus virtual Xbox 360 controller** (`VX360Gamepad`): tilt → Left Stick, sliders 1–2 → Right Stick, sliders 3–4 → Triggers, buttons → `A/B/X/Y/LB/RB/BACK/START/L3/R3/GUIDE/DPAD`. Sends `update()` only when state changes.
  - Maps **Mouse**, **AbsMouse**, and **Slideshow** modes directly to Win32 `SendInput` (64-bit safe `INPUT` struct, verified 40 bytes).
  - Resets virtual controller to neutral on disconnect or Ctrl+C; supports `--stats`, `--tilt-angle`, `--rot-angle`, `--gamma`, `--deadzone`, `--mouse-sensitivity`, `--swap-sticks`.
  - Verified end-to-end with mock TCP phone server + real `VX360Gamepad` (50 binary `DPAD` packets + classic text line + `<BINARY>` negotiation + clean `STOP` in 100.5 ms total).
- `Fastroller/fastroller-pc/adb/`: Bundled modern Google **`platform-tools` ADB `1.0.41 / 37.0.3`** (replaces the broken 2012 ADB `1.0.29` from `C:\Program Files\DroidPad\data\adb\adb.exe`, which predates Android 4.2.2 RSA USB debugging auth and cannot see Android 15 phones).
- `Fastroller/fastroller-pc/fastroller_gui.py`: Dark-themed Windows desktop app (`tkinter`) with:
  - USB (ADB) / Wi-Fi connect & disconnect controls + live USB ADB device/auth status indicator.
  - Real-time Xbox 360 controller visualizer (sticks, triggers, buttons) + `Hz` / `ms/pkt` readout + `GYRO: READY` badge.
  - Live steering controls: **Tilt (Accelerometer)** / **Gyro Steering (Wheel)** switch, Angle slider (`30°–180°`), Deadzone, Gamma, Invert X/Y, Swap Sticks, and **Re-center** button.
  - Built-in **Custom Layout Maker** tab (Button, Toggle, Slider X/Y/XY, Trackpad, grid sizing, Landscape toggle, Gyro Steering flag, Save/Load JSON, Export XML).
- `Fastroller/fastroller-pc/Start-Fastroller.bat`: Launches `fastroller_gui.py` directly via `pythonw`.
- Android **Fastroller** updates (`Fastroller/fastroller-android`):
  - Renamed visible app name, strings, about/pref/intro text, and APK package ID (`uk.digitalsquid.fastroller`) to **Fastroller**.
  - Fixed gyro steering bugs: `AnalogueData.getGyroscope()` now returns `gyroscope` (was `accelerometer`); `BGService` now integrates `nowNs - gyroIntegrationTime` (was inverted/negative), returns `null` when unavailable, registers `TYPE_GYROSCOPE` in Joystick mode, and resets gyro on `calibrate()`.
  - Added built-in `Gyro Steering Wheel` Joystick preset in `App.java`.
  - Added in-app **`LayoutEditorActivity`** (plus visible **`+ Custom Layout Maker`** button on the main screen) that saves JSON layouts directly to internal app storage (`getFilesDir()/Custom layouts/` — Android 15 friendly, no storage permission needed).
  - Updated `Scanner.java`, `Layout.java`, `JsonDecoder.java`, and `XmlDecoder.java` to support internal storage, `"steering": "gyro"`, `"horizontal"`, `"reset"`, and `"trackpad"` mode.
- `Fastroller/fastroller-pc/README.md`: Quick-start guide and mapping reference.

---

## Summary of Build Artifacts

| Artifact | Size | SHA-256 | Signing |
| --- | ---: | --- | --- |
| `DroidPad-original.apk` | 931,426 bytes | `293787C14760CB7A74330424B139BBF70D248F54BFD9C0EECA70854D2567ADBC` | Debug key (v1 + v2, `min-api 7`) |
| `Fastroller.apk` | 980,645 bytes | `9F6A616875FDE240E1DBDFD1E016568BF0CC0F2D61D5CD784E9CB783397ACC14` | Debug key (v1 + v2, `min-api 7`) |

- Package (`Fastroller.apk`): `uk.digitalsquid.fastroller` (`versionCode=234`, `versionName=3.3.3-fastroller`, `application-label='Fastroller'`, `minSdkVersion=7`, `targetSdkVersion=25`, `VIBRATE`) — installs side-by-side with `DroidPad-original.apk`.
- Package (`DroidPad-original.apk`): `uk.digitalsquid.droidpad` (`versionCode=211`, `versionName=2.1.1`, `minSdkVersion=7`, `targetSdkVersion=25`).
- Signer certificate SHA-256: `b076a3401906617113e2851e1072dc00ce216a1cbc76d3206b3c7e4552fe20c7` (`CN=Android Debug, O=Android, C=US`)
- Compiled with portable Eclipse Temurin JDK 17 (`-source 1.7 -target 1.7`), `aapt`, `d8 --release --min-api 7`, `zipalign -c 4`, and `apksigner` (`build-tools;34.0.0`, `platforms;android-17`).
- Both APKs passed `zipalign -c 4` and `apksigner verify --min-sdk-version 7`.
- `targetSdkVersion="25"` satisfies Android 15's minimum installable target SDK requirement (`>= 24`) so both APKs install normally without `INSTALL_FAILED_DEPRECATED_SDK_VERSION`. (Both APKs include the Android 15 compatibility fixes below so you can install and A/B test either one on Android 15.)
- PC client (`droidpad-pc`) and Windows kernel driver (`droidpad-pc-driver`) changes are **source-only** in this workspace (no C/C++ compiler or WDK installed here).

---

## 2q. Release v6.9.0 (2027-01-02) — Spring-return sliders

- Added a spring-return slider with independent up and down Windows key bindings. A drag fires once, and the slider returns to center on release.
- The Formula Wheel preset uses the slider for ERS + and −, with the existing V and C bindings. Rotary dials remain available in the editor and in saved layouts.

## 2p. Release v6.8.0 (2027-01-02) — PC Speaker over controller connections

- Android PC Speaker uses the selected controller player’s USB (ADB), Wi-Fi or USB tethering connection. Open PC Speaker on both devices and select Start controller audio on Windows.
- Browser listening remains available through its sharing QR.
- Applied embedded Android window inset handling to the Keyboard tab and removed the editable speaker URL field.

## 2o. Release v6.7.0 (2027-01-02) — Keyboard over controller connections

- Android Keyboard now connects as a controller mode. It uses the selected Windows player's USB (ADB), saved Wi-Fi or USB tethering route. The separate keyboard port, address prompt and PIN have been removed.
- Open Keyboard on Android, choose Enable typing on Windows, then tap Type on the phone after checking the destination. Switching modes or losing the connection clears unsent input. The Windows tester remains available with typing disabled.
- Keyboard frames use reliable TCP. Gamepad traffic keeps its existing transport. Use USB or a trusted network and avoid sensitive text. Update both apps together.

## 2n. Release v6.6.0 (2027-01-02) — Native Android keyboard and Windows key tester

- Added a native Android Keyboard tab for live typing, sending a line of text, arrow keys, navigation, and F1–F12.
- Added a Windows Keyboard tab with temporary PIN pairing and explicit approval. Click the keyboard diagram to test phone, controller and physical keyboard input. Highlights are limited to the focused tester.
- Removed the eight built-in Classic Joysticks presets and their folder. Existing user-created layouts are preserved on upgrade.
- Android keyboard pairing uses TCP port 3153. Use a trusted private network only. Traffic is unencrypted, so avoid passwords and sensitive text. Leaving the Android tab or pressing Stop on Windows ends the session.

## 2m. Release v6.5.0 (2027-01-02) — Rotary dials and Formula Wheel rev lights

- Added adjustable rotary dials to the Android, Windows and iPhone web layout editors. Choose two or more positions, map clockwise and counterclockwise keys (V/C), or assign one key per position (A,B,C). The tap action is separate.
- Enlarged ERS on the built-in Formula Wheel, removed BOX and narrowed the dashboard while keeping both pedals at their existing widths. Saved custom layouts stay unchanged.
- Added rev percentage and estimated RPM fallbacks when F1 supplies no lit shift LEDs. Test HUD now cycles the lights.
- Dial position tracks local turns and can differ from the game. Above 24 positions the dial uses multiple turns.

## 2l. Release v6.4.0 (2027-01-02) — Formula controls and USB tethering

### Formula Wheel inputs, ERS dial and USB tethering

- Mapped controller keys now use Windows scan codes. Switch on Controller keyboard input in Connection for trusted phones. Input goes to the focused window.
- Volume Up and Down shift up and down (W/Q) in the built-in Android Formula Wheel. Edit Copy → Menu → Vol Keys to change them. MFD opens locally and sends M. Its arrow buttons send cursor keys, with F1–F5 for panel shortcuts.
- Twist the yellow ERS dial clockwise for V or counterclockwise for C. Each notch sends one press. Tap for E. Bind V/C to ERS mode increase/decrease and E to overtake in the game. Dial position reflects gestures, not confirmed game state.
- Enable USB tethering on Android and select USB tethering on Windows. If needed, enter the USB address shown in Connect. Priority → Prefer Wi-Fi sets the matching tether adapter’s IPv4 metric to 500. Automatic restores Windows-managed priority. Administrator approval is required. Tethering can use mobile data if Wi-Fi drops.
- Windows and Android 6.4.0 (318). Tested the Redmi tether and Windows key events. Live F1 gameplay and latency remain unmeasured.

## 2k. Release v6.3.0 (2027-01-01) — Formula Wheel shortcuts and Android display fixes

### Formula Wheel shortcuts and Android display fixes

- Long-press Formula Wheel and choose Edit Copy to open the correct preset. The template picker and long-press editor now use the same layout.
- Press MFD to jump directly to the MFD screen, including when it is hidden in your swipe order. This local shortcut works without keyboard output.
- Enable keyboard output under Formula in Windows for game actions. Bind shift down/up to Q/W, DRS to D, Radio to R, ERS to E, PIT to P, BOX to B, MFD to M, brake bias +/− to J/K and differential +/− to I/U. The MFD uses arrow keys and F1–F5. Pedals remain analogue. Saved layouts are unchanged.
- Increased element settings contrast, restored tab positions after controller exit and adjusted the Android window backgrounds and keyboard handling for the layout maker and PC Speaker.
- Windows and Android 6.3.0 (317). Tested preset agreement, web MFD navigation, keyboard mappings and telemetry with simulated inputs. Live gameplay and latency remain unverified.

## 2j. Release v6.2.0 (2027-01-01) — Phone keyboard, speaker and webcam

### Phone keyboard, PC Speaker and camera compatibility

- On Windows select Phone web / Keyboard in Connection, scan the QR with Android or iPhone and pair. Open Keyboard and choose Enable keyboard. After approving on Windows, focus the target app. Send composed text or turn on Live typing. Backspace, Enter, Tab, Escape, Delete and navigation keys are available. Use trusted Wi-Fi and avoid sensitive text over HTTP.
- PC Speaker has its own Windows page and Android Media tab. Tap the address field to bring up the keyboard.
- Fixed editor preview colours and improved settings contrast, centred button labels and shortened keyboard labels. Removed N and R from the built-in Formula Wheel and widened PIT, MFD and BOX. Saved layouts are unchanged. The Android power icon is white.
- Fixed Fastroller Webcam's default Unity Capture channel. Start the webcam before selecting Fastroller Webcam in Meet. If WhatsApp doesn't list it, enable Also send to OBS Virtual Camera under Camera & Photo, then choose OBS Virtual Camera in WhatsApp. Requires OBS Studio in the default Windows location with OBS output stopped. Restart the calling app to refresh its list.
- Windows 6.2.0 and Android 6.2.0 (316). Both DirectShow devices passed synthetic video capture. App-specific camera selection and live call behaviour remain unverified.

## 2i. Release v6.1.0 (2027-01-01) — Formula controls and keyboard bindings

### Formula Wheel and Windows key bindings

- The Formula Wheel now gives each pedal 24% of the width and almost full height. Shift buttons sit inside the centre area. Brake and throttle reach maximum with 4% and 11% top space respectively.
- Swipe to page 6 for engine damage, temperature, state and component wear. Page 7 is a tappable D-pad with F1 setup, F2 pit setup, F3 damage, F4 engine and F5 temperatures. The D-pad works without telemetry.
- In Windows, open Formula under telemetry, enable keyboard output and click Apply. Keys go to the focused app. Use only with trusted controllers and layouts. In F1 25 assign brake bias increase/decrease to J/K and differential increase/decrease to I/U. Keep your directional controls mapped to the D-pad. N and R are optional neutral and reverse bindings (L3/R3).
- Android, Windows and iPhone web layout editors offer 54 Windows key targets including letters, digits, arrows, Enter, Space and F1–F12. Game support for simultaneous keyboard and controller input varies.
- Windows 6.1.0 and Android 6.1.0 (315). Verified with simulated input and telemetry. Live gameplay and physical iPhone behaviour remain unverified.

## 2h. Release v6.0.0 (2027-01-01) — Formula Wheel

### Formula Wheel

- Choose Formula Wheel on Android or the iPhone web controller. Enable F1 25 UDP output in 2025 format to the Windows receiver on port 20777 (or your configured port). Enable F1 telemetry on Windows. Test HUD sends a labelled 15-second preview.
- Swipe the centre display for Race, Tyres, Temperatures, Damage, Strategy and Timing. The delta compares the last lap to your best. Missing telemetry shows dashes. The phone shows telemetry alongside the game's own MFD.
- The Formula button on Windows controls page order, swipe distance, automatic return, colours, brightness, temperature units and warnings. Add the dashboard to custom layouts in each editor. iPhone tilt needs trusted HTTPS and motion permission.
- Bind the inputs in the game's control settings. BB +/− uses D-pad Up/Down, DIFF +/− Right/Left, shifts LB/RB, DRS A, ERS B, PIT X, Radio Y, BOX Back, MFD Start, N L3 and R R3. Some games reserve buttons or lack direct bindings, including neutral, reverse and pit requests. Radio sends one button press.
- Windows 6.0.0 and Android 6.0.0 (314). Tested with synthetic telemetry and a simulated browser client. Live race behaviour, physical iPhone operation and latency remain unmeasured.

## 2g. Release v5.4.0 (2027-01-01) — iPhone web app

- Open Windows Connection → iPhone and scan the QR with Safari on the same trusted Wi-Fi. Match the code and approve on the PC. Use Share → Add to Home Screen for a shortcut.
- Includes four player slots, Xbox 360 and DS4 controls, racing pedals, touchpad, local layout editor, compatible PC and Community layouts, mouse gestures, slides, laser pointer, themes, photos, PC Speaker and PC-approved power requests.
- The default HTTP link is unencrypted. Tilt steering, Air Mouse, motion pointing, webcam and microphone require trusted HTTPS and browser permissions. See the [iPhone setup guide](https://github.com/HirthickDiyanV/Fastroller/blob/fastroller-v5.4.0/fastroller-pc/IPHONE.md).
- Windows, installer and Android versions are 5.4.0 (Android code 313). Browser and protocol tests used simulated inputs on Windows. Real iPhone playback, capture, sensor behavior and latency still require hardware verification.

- `Fastroller-Setup.exe`: `23,549,982` bytes, SHA-256 `5183F105D8EAEDA8E7733F7F698F63760D6A4335DFA4A07499DDC7ED1EDC40AD`
- `Fastroller.apk`: `1,054,373` bytes, SHA-256 `5B7BDD1FBD2247C034C8CC05C497A2631AA73CCC3B8A87B0FF0504393959F6E9`
- `Fastroller.exe`: `16,987,022` bytes, SHA-256 `B7BB2B39A24A4B0079A5D79BCBF630B4A374B8EE316AC21FF041942510F10BCA`

## 2f. Release v5.3.0 (2026-12-31) — PC Speaker and iOS preview

- Stream the default Windows playback device to Android, iPhone or iPad. Open Connection → PC Speaker, start Wi-Fi sharing, scan the QR on your phone and tap Play PC audio. Keep the player open.
- Android adds native playback in Connect and an authorized USB option. The speaker runs independently on port 3150. Sharing uses unencrypted HTTP with a temporary private link. Only enable it on a trusted network.
- [iOS setup and SwiftUI source preview](https://github.com/HirthickDiyanV/Fastroller/tree/fastroller-v5.3.0/fastroller-ios) includes speaker playback and a basic Wi-Fi controller. The native iOS preview requires a Mac build and device testing. Safari playback is available through the PC QR.
- Android 5.3.0 (312). Windows loopback and local stream tests passed. Phone audio latency and playback quality still need device testing.

- `Fastroller-Setup.exe`: `22,573,477` bytes, SHA-256 `00F84964CB16A9A50D92605B7865A537B6E252FA491FDB81BB360E6C858B6A69`
- `Fastroller.apk`: `1,054,373` bytes, SHA-256 `90AF7B01FCA0993E3AF8C5C082EA102A6DF2CD20BABACD0F6E108F27DEBF0104`
- `Fastroller.exe`: `16,007,097` bytes, SHA-256 `CCA3723B999EB13ACC65560D16CEC5B6AAE0CB268AC7A2A28405368F7A2B7157`

## 2e. Release v5.2.1 (2026-12-31) — Local PC power controls

- The Android power icon still opens the local PC power menu. Pair over USB or the same Wi-Fi using PC power controls in the Windows Connection tab.
- The WebRTC beta has moved to the [remote-connect development branch](https://github.com/HirthickDiyanV/Fastroller/tree/remote-connect).
- Android 5.2.1 uses versionCode 311. Update both apps for the current pairing links.

[PC power setup guide](https://github.com/HirthickDiyanV/Fastroller/blob/fastroller-v5.2.1/fastroller-pc/POWER.md)

- `Fastroller-Setup.exe`: `22,483,597` bytes, SHA-256 `DA92B711EF460A22FD788B24F3D34DA13C15B83CB09D9DED417AC4E21A4CAAFF`
- `Fastroller.apk`: `1,050,277` bytes, SHA-256 `9EFE3420105F9E1C1AB558AFB062875CD0E1107978C563D1D15E49BBCF902456`
- `Fastroller.exe`: `15,919,910` bytes, SHA-256 `8DCCA7160652A98893C16D7D5B16A2A53691AF633F49FFD77341DCD97CF9D891`

## 2d. Release v5.2.0 (2026-12-31) — PC power controls and Remote Connect (beta)

- Tap the power icon beside the phone Wi-Fi address for lock, sleep, hibernate, restart, shutdown, a shutdown timer, cancellation or local Wake-on-LAN.
- Enable local power or Remote Connect in the PC Connection tab. Pair privately and confirm the matching code on the PC. Power commands require explicit PC permission. Save work before use.
- Remote Connect adds opt-in WebRTC controller, mouse, slide, microphone and camera channels. The beta uses Edge, Android System WebView, a free public MQTT broker for encrypted signaling and Google STUN. No account or subscription is required. The services can see network metadata. Availability is not guaranteed. Restrictive networks may require a separately configured TURN service.
- Android 5.2.0 (310). Install both updates. Remote Connect requires Android 8+ and a current WebView.
- Tests covered the phone menu, mocked Windows power actions and a WebRTC round trip between two test peers on one PC. Mobile data to home Wi-Fi and live remote media have not been verified. Internet latency varies.

[Pairing, privacy and troubleshooting](https://github.com/HirthickDiyanV/Fastroller/blob/fastroller-v5.2.0/fastroller-pc/REMOTE.md)

- `Fastroller-Setup.exe`: `23,472,101` bytes, SHA-256 `4A667ABB9C0B8AF6BF4C79A4D97B9E78440F12163C48920EEBE2CEC30DC158BC`
- `Fastroller.apk`: `1,058,531` bytes, SHA-256 `1C8076E8CE2639A89C2D36CC849EB198B00C46B717C9CA41394CB67FA7000FBD`
- `Fastroller.exe`: `16,904,221` bytes, SHA-256 `0C3965E14AC84462E729BF2B7C97CBEED26BBEB685CE3FC4868F81077F018F6E`

## 2c. Release v5.1.6 — Smoother PC window resizing (2026-12-31)

- Only the visible page participates in window resizing. Switching pages preserves their controls and settings.
- The window border tracks the drag while content keeps its previous size. The layout adjusts 90 ms after the last size change. A temporary blank margin can appear when enlarging the window.
- In a scripted 40-step Windows test, resize processing averaged 3 ms per step versus 61 ms with the intermediate visible-page-only fix. This excludes the final layout pass.
- Android moves to 5.1.6 (versionCode 309) for update compatibility. No changes to controller, mic or camera processing.

- `Fastroller-Setup.exe`: `22,469,629` bytes, SHA-256 `26A90DE3489FEBBD012F454AD25358A54DFE0CDF6FC0173946A7F644EC2903C4`
- `Fastroller.apk`: `1,046,181` bytes, SHA-256 `7E6CF028B0E872535A0AA46F8254AEE827D852E1705181CF725ECF46A4537CF3`
- `Fastroller.exe`: `15,910,292` bytes, SHA-256 `CD33FAB89D2B8BBFDC52D650F418B810415735693CD20C5D5AA86763D6F8C870`

## 2b. Release v5.1.5 — Off-Tab Snap Without Webcam, PC Scrollbars & Smooth Window Resizing (2026-12-31)

- **Snap without Webcam (and off-tab inside Fastroller!) (`CamStreamer.java`, `DroidPad.java`, `fastroller_cam.py`, `fastroller_gui.py`):**
  - Added socket-only snap listener on phone port **`3151`** (`ensureSnapListener()`, started in `DroidPad.onResume()`) — **zero camera hardware open, zero privacy dot, zero foreground service/notification, 0% battery** when idle.
  - Added PC snap-drop server on port **`3149`** (`start_snap_server()` + automatic `adb reverse tcp:3149 tcp:3149`) and one-shot `snap_once()`.
  - **PC → Phone:** Clicking **`Snap Photo (Space)`** while webcam is OFF sends `SNAP_ONCE` to port `3151`; phone briefly opens camera off-screen (3 frames for exposure), returns `FROT` + `FSNP`, and releases the camera immediately without toggling `Start Webcam`. Works from **any tab inside Fastroller**.
  - **Phone → PC:** Tapping **`Snap Photo`** while webcam is OFF pushes `FROT` + `FSNP` straight to PC port `3149` (USB reverse or remembered Wi-Fi PC IP) and releases the camera immediately.
- **PC scrollbars on `Camera & Photo` & `Mic` (`fastroller_gui.py`):** Wrapped both tabs in `_make_scrollable_col(parent, horiz=True)` so auto-hiding dark vertical and horizontal scrollbars keep every control accessible at any window size.
- **Fixed laggy window resizing (`fastroller_gui.py`):** Debounced `_bind_autohide_scrollbar` (`after_idle` + state guard, breaks the synchronous `pack`/`pack_forget` feedback loop) and `_make_scrollable_col` (`after_idle` + unchanged-width guard), and skipped off-tab redraws for Custom Layout Maker and Community card previews (debounced to 16 ms when visible).
- **Latency impact:** **0 ms** on controller (`3141`), mic (`3145`), and active camera stream (`3147`). **Improved** PC UI responsiveness when resizing.
- **Version Bump (`v5.1.5`):** PC `5.1.5`, Setup `5.1.5`, Android `versionCode=308` / `5.1.5`.
- **Release artifacts (`Fastroller/releases/v5.1.5/`):**
  - `Fastroller-Setup.exe`: `22,467,692` bytes, SHA-256 `699F1C6ED915D5AAE1BD0694DCEE9E5991E1AE95A51E558A56F73E1DEEFB129D`
  - `Fastroller.apk`: `1,046,181` bytes, SHA-256 `73A30793B6B7EAFB4768CCDE684442437217FC4A17C9AD39B79FA6FDBF589614`
  - `Fastroller.exe`: `15,908,379` bytes, SHA-256 `C62515A1CEB92A7A2C9A7614F4D51AE04B5795D68A3D4ACF35C8F0B5E775641D`

## 2a. Release v5.1.4 — Larger PC Preview, 1-Tap Snap Without Webcam & Higher Camera FPS (2026-12-31)

- **Larger centered PC preview (`fastroller_cam.py`, `fastroller_gui.py`):** Expanded PC preview cap from `352×198` → `560×380` (`560×315` landscape = **2.5× larger area**, `214×380` portrait = **nearly 2× taller**) centered cleanly above controls with zero black bars at any window width.
- **Snap without manually starting Webcam (`CamStreamer.java`, `CamActivity.java`, `fastroller_cam.py`):**
  - Phone: `startAndSnap()` lets you tap **`Snap Photo to PC (Instant)`** even while webcam is OFF — auto-opens camera, waits 3 frames (~120 ms) for exposure, sends `FSNP`, then auto-closes cleanly.
  - PC: `_pending_snap_on_connect` now triggers cleanly on the first arriving `FCAM` frame instead of a blind `0.25 s` sleep.
- **Camera FPS boost (`CamStreamer.java`, `fastroller_cam.py`, `fastroller_gui.py`):**
  - Phone: switched to `setPreviewCallbackWithBuffer` (3 reusable NV21 buffers — zero 1.4–3.1 MB/frame GC stalls), moved JPEG encoding off the camera callback onto a dedicated **`FastrollerCamEnc`** worker thread (1-slot latest-frame mailbox), lowered cap from `30 ms` → `16 ms` (~60 fps ceiling), selected highest supported camera FPS range via `setPreviewFpsRange()`, and tuned stream `jpegQuality` from `78` → `72`.
  - PC: set `SO_RCVBUF = 256 KB`, lowered preview throttle from `0.066 s` (15 fps) → `0.033 s` (30 fps), and GUI poll from `70 ms` → `33 ms` (30 fps).
- **Latency impact:** **0 ms** on controller (`3141`) and mic (`3145`). **Improved** camera FPS, GC jitter, and PC preview smoothness (~15 fps → ~30 fps).
- **Version Bump (`v5.1.4`):** PC `5.1.4`, Setup `5.1.4`, Android `versionCode=307` / `5.1.4`.
- **Release artifacts (`Fastroller/releases/v5.1.4/`):**
  - `Fastroller-Setup.exe`: `22,460,552` bytes, SHA-256 `79A170DD905CD8D0E41A16A82C59193E4C42BE21E6CBA2239669A889EE365D1D`
  - `Fastroller.apk`: `1,046,181` bytes, SHA-256 `58B0F7227CEC73AC631A249EA37BDC4D8164634F5BB80B942CC24A9E42775B1B`
  - `Fastroller.exe`: `15,902,829` bytes, SHA-256 `19BFA1798657E0C4E7236A8A3DA1A03CB0F7D834F7A326FFD08461DB8E69FBEF`

## 2. Release v5.1.3 — Instant Zero-Lag Photo Snap, Un-Cropped Mirror Preview & Portrait Black-Bar Fix (2026-12-31)

- **Instant zero-lag photo snap (`CamStreamer.java`):** Switched `requestPhotoSnap()` from slow `camera.takePicture()` to grabbing the already-live `latestJpeg` buffer (`0–15 ms`, zero shutter stall, zero preview freeze). Removed unused `snapBusy` field.
- **No black bars on PC portrait preview (`fastroller_gui.py`):** Dynamically resizes `_cam_pv_frame` to exact `(photo.width() + 2, photo.height() + 2)` with `anchor="n"` so portrait and landscape frames sit razor-tight with zero black side bars.
- **Phone camera orientation fix — locked AND unlocked (`CamStreamer.java`, `CamActivity.java`):** Added `currentScreenDeg` tracking and `syncDisplayRotation(screenDeg)` using `computeDisplayDegForScreen(cid, screenDeg)` (including during `openCamera()`), and removed the residual `uiRot` rotation on `TextureView` so the live preview acts as a true upright mirror in all 4 orientations whether Android screen rotation is locked or unlocked.
- **Un-cropped full-width phone preview + top Snap button (`CamActivity.java`):** Moved **`Snap Photo to PC (Instant)`** right **above** the preview (no scrolling required to snap!). `previewBox` dynamically scales height to exact `boxW * (dispH / dispW)` for 0% black bars, 0% crop, and 0% stretch; `Start Webcam`, `Mic`, `Flip`, `Flash/Torch`, and `480p/720p/1080p` sit cleanly below (scrollable).
- **Local AI handoff guide (`AI_HANDOFF.md`):** Created persistent local guide documenting Fastroller's goals, user expectations, architecture, toolchain, pitfalls, and roadmap.
- **Latency impact:** **0 ms** on controller (`3141`) and mic (`3145`); **improved** photo snap latency from ~300–800 ms down to `0–15 ms` (no preview freeze).
- **Version Bump (`v5.1.3`):** PC `5.1.3`, Setup `5.1.3`, Android `versionCode=306` / `5.1.3`.
- **Release artifacts (`Fastroller/releases/v5.1.3/`):**
  - `Fastroller-Setup.exe`: `22,458,794` bytes, SHA-256 `6BC90325D64FE63603F2931609B2D381D9DBE19CEFF3A6B7D52F0A81EFF3061B`
  - `Fastroller.apk`: `1,042,085` bytes, SHA-256 `651B48C52F35D43074773E94BDC5B0F72414C4E77EB0E79507BE55CAE72B9F24`
  - `Fastroller.exe`: `15,902,156` bytes, SHA-256 `38FB0E3E50D8FE87437100C2121E1A84483AB364AF727C8E2CA4892FFBB7F3F4`

## 2an. Separate Connection & Controller Tabs, 1080p DPI Scroll Fix & Smart QR Connect/Install (v4.7.0)

- **Separate `Connection` and `Controller` tabs (`fastroller_gui.py`):**
  - Split the crowded combined tab into dedicated **`Connection`** (global + P1–P4 slot bar, USB/Wi-Fi, phone picker, IP/Port/Proto, Virtual Pad, fallback/auto-return, inline Mic toggle, Smart QR card) and **`Controller`** (synced slot bar + quick `Re-center` / `Calibrate Pointer`, Steering, **Rumble & F1 25 Haptics**, live visualizer, Laser Pointer, F1 25 UDP HUD).
- **Fixed 1080p / DPI scaling clipping bug (`fastroller_gui.py`):**
  - Dynamic screen-aware window geometry (`min(1160, sw-40) × min(740, sh-72)`, `minsize(860, 540)`).
  - Made both columns scrollable with mousewheel support and compacted sliders (`sliderlength=14`, `width=12`) so **Phone Rumble**, **Upshift**, **Curb**, and **Off-Track** settings are always 100% accessible on 720p and 1080p@125%/150% DPI laptops.
- **Smart QR code for Wi-Fi Connect + Offline/Online APK Install (`fastroller_qr.py`, `DroidPad.java`, `AndroidManifest.xml`):**
  - Pure-Python ISO 18004 QR generator (Versions 1–6, Level M, **0 external deps**, only **+18 KB** EXE) + lightweight LAN HTTP server on port **`3146`**.
  - **`Same Wi-Fi (Connect + APK)`** QR (`http://<pc-ip>:3146/go?slot=N`): serves a dark landing page with **`Open Fastroller & Connect`** (`fastroller://connect?...` deep-link — auto-fills phone IP and connects over Wi-Fi, **no `CAMERA` permission needed**) and **`Download Fastroller.apk`** offline straight from the PC.
  - **`Mobile Data (Get APK)`** QR: points to latest GitHub Releases APK for phones not on the same Wi-Fi, with live `/24` same-subnet check.
- **Latency impact:** **0 ms** (UI layout/scroll and idle HTTP QR server on separate port `3146` only; zero change to controller port `3141` or mic port `3145`).
- **Version Bump (`v4.7.0`):** PC `4.7.0`, Android `versionCode=281` / `4.7.0-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.7.0/` & root):**
  - `Fastroller.exe` (`15,840,882` bytes, SHA-256 `B88DB5159E16B3742A604F180C307399B4BD7C4AD791F4D7D6E413EE41E97036`)
  - `Fastroller-Setup.exe` (`22,339,053` bytes, SHA-256 `5A48D8D08D2B404FE92607562DC0015F200B73F5F993153BD08A27C0CEEF8BB5`)
  - `Fastroller.apk` (`1,103,525` bytes, SHA-256 `30780454EF4A31DD78F88CC93B5C57020A17094858BDAABCAD583C276AF702AA`, `versionCode=281`, `4.7.0-fastroller`)

## 2am. Slide Custom Layout Maker Button with Tab Transition (v4.6.5)

- **Android UI polish (`DroidPad.java`):**
  - The bottom **`+ Custom Layout Maker`** button now tracks horizontal finger drags and slides smoothly in/out in sync with the PowerPoint **Push** transition (`195 ms`, matching direction & elastic snap-back), and settles cleanly on rapid back-to-back flicks.
- **Latency impact:** **0 ms** (main-screen UI animation only; zero impact on active controller/mic sessions).
- **Version Bump (`v4.6.5`):** PC `4.6.5`, Android `versionCode=280` / `4.6.5-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.6.5/` & root):**
  - `Fastroller.exe` (`15,822,966` bytes, SHA-256 `6FA35B1053D8A9B86513F626BD174BDEC5A3EF14357CDA2C0ACEF3030C89D111`)
  - `Fastroller-Setup.exe` (`22,322,027` bytes, SHA-256 `438882F2E9E9A4EB6B27CB8AF0ABC808751FDB285EC0B7962A090B98A95AFB56`)
  - `Fastroller.apk` (`1,103,525` bytes, SHA-256 `E2CB457D2583F029D0F291AC54FA243B3D45F1AFCE5FB02695163F3EDF16C0EC`, `versionCode=280`, `4.6.5-fastroller`)

## 2al. Show Custom Layout Maker Button Only on Joystick & Hub Tabs (v4.6.4)

- **Android UI polish (`DroidPad.java`):**
  - The bottom **`+ Custom Layout Maker`** button is now shown only on the **`Joystick`** and **`Hub`** tabs and automatically hidden on **`Mouse`**, **`Slide`**, and **`Mic`**.
- **Latency impact:** **0 ms** (single `setVisibility()` call on tab switch).
- **Version Bump (`v4.6.4`):** PC `4.6.4`, Android `versionCode=279` / `4.6.4-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.6.4/` & root):**
  - `Fastroller.exe` (`15,823,378` bytes, SHA-256 `53E81079CD93808B2523C04DD841C4D9E82D22B10AABDAE372ABAABCCF17D586`)
  - `Fastroller-Setup.exe` (`22,321,595` bytes, SHA-256 `C85C17F3FAF5F7B685384EBC68FF63158B7C431DC92B4D5F779BD69FC69CB24C`)
  - `Fastroller.apk` (`1,103,525` bytes, SHA-256 `50AEC091E0A489544040BE31EC6AFDDF5ED8798DACAFD6148FDB370FBECD6569`, `versionCode=279`, `4.6.4-fastroller`)

## 2ak. Live Active Connection Badge (`USB` / `WI-FI`) on PC & Phone (v4.6.3)

- **PC live transport status (`fastroller_gui.py`):**
  - Top status pill now displays the exact active link: `CONNECTED · USB (ADB)` (green), `CONNECTED · WI-FI (UDP)` / `WI-FI (TCP)` (sky blue), or `CONNECTED · WI-FI FALLBACK (UDP/TCP)` during USB drop fallback.
  - P1–P4 slot buttons now show live `USB` / `WF` indicators (`● P1 USB` / `● P1 WF`) colored green for USB and sky blue for Wi-Fi.
- **Android live link pill (`Buttons.java`, `buttons.xml`):**
  - Added a compact top-right `USB` (green) / `WI-FI` (sky blue) badge beside the `MIC` pill using the existing `BGService.INTENT_EXTRA_IP` broadcast — updates instantaneously on connect and mid-game USB ↔ Wi-Fi handoffs.
- **Latency impact:** **0 ms** (UI label update only on GUI tick / state broadcast; zero hot-path or protocol change).
- **Version Bump (`v4.6.3`):** PC `4.6.3`, Android `versionCode=278` / `4.6.3-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.6.3/` & root):**
  - `Fastroller.exe` (`15,822,417` bytes, SHA-256 `20899CDE0EFE7FF5A99A0B4345630D751CD4B21DE016019806804EC226B8E774`)
  - `Fastroller-Setup.exe` (`22,320,306` bytes, SHA-256 `616D127B0B35175BE8EB986367923C01378F2E5009975227E21421CA6B1B95C7`)
  - `Fastroller.apk` (`1,103,525` bytes, SHA-256 `1B394A27B8F77850021FF8F884CBE72AB04C73FB79E7A4FC8A1334B1EC6CC8BA`, `versionCode=278`, `4.6.3-fastroller`)

## 2aj. Fix Multi-Slot P1/P2 ADB Serial Stealing & Clean Mic Dropdown (v4.6.2)

- **Fixed P1/P2 cross-slot ADB fighting (`fastroller_pc.py`, `fastroller_gui.py`):**
  - Previously, when **P1** (`auto`) unplugged and fell back to Wi-Fi, plugging in a second phone for **P2** (`auto`) caused `_adb_poll_loop` to fire P1's `return_to_usb_event` — making P1 and P2 steal the same phone back and forth (P1 blinking, P2 kicked to Wi-Fi).
  - Added `active_serial` per `PlayerSlot` and `exclude_serials` in `try_setup_adb()`. Each slot now remembers and returns **only** to its own phone, and new `auto` connections automatically skip phones already owned by other active USB slots.
- **Mic dropdown polish (`fastroller_mic.py`):**
  - Filtered out the unused 16-channel `CABLE In 16ch` entry and shortened the label to `VB-CABLE (use CABLE Output)` so nothing clips.
- **Latency impact:** **0 ms** (only affects ADB device selection on connect/reconnect, never the packet loop).
- **Version Bump (`v4.6.2`):** PC `4.6.2`, Android `versionCode=277` / `4.6.2-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.6.2/` & root):**
  - `Fastroller.exe` (`15,822,693` bytes, SHA-256 `F14C4F67ECEF3E973232CA7B77629A0D253B941B573E9158293720F06C13D14E`)
  - `Fastroller-Setup.exe` (`22,318,988` bytes, SHA-256 `03650D7BED419367E955E4A9125F5630293A7B2B9B25695B749D6EFFE85CB28A`)
  - `Fastroller.apk` (`1,103,525` bytes, SHA-256 `B5C3A8927FA764F77F878A94A56456CB1F8B1B36E59D9D2645C96A57889EEC30`, `versionCode=277`, `4.6.2-fastroller`)

## 2ai. Clear VB-CABLE Mic Labels & Donationware Credit (v4.6.1)

- **Simplified VB-CABLE labeling & user reminder (`fastroller_mic.py`, `fastroller_gui.py`, `MicActivity.java`):**
  - Replaced custom "Fastroller Controller Mic" label / rename button with clear **VB-CABLE** labeling (`VB-CABLE (select 'CABLE Output' in apps)`).
  - Reminds users to select **`CABLE Output (VB-Audio Virtual Cable)`** as their microphone in Discord, Zoom, and games, with donationware credit to `www.vb-cable.com`.
  - **Latency impact:** 0 ms (text/label changes only).
- **Version Bump (`v4.6.1`):** PC `4.6.1`, Android `versionCode=276` / `4.6.1-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.6.1/` & root):**
  - `Fastroller.exe` (`15,821,922` bytes, SHA-256 `C0670483F0050C2A7B57E2389624D5D8D253EB6ECC1DD19BAAA474C9550BBC5E`)
  - `Fastroller-Setup.exe` (`22,318,798` bytes, SHA-256 `EA1014B516F73046F9A941476B28BCFFCC77719F2ECCA114022D250604855FA`)
  - `Fastroller.apk` (`1,103,525` bytes, SHA-256 `A1F4D5E4077A64B4FDCEDCDC41B46B995067C775A3F789E58E7FDF87EED4EBA9`, `versionCode=276`, `4.6.1-fastroller`)

## 2ah. Fastroller Controller Mic (VB-CABLE, Port 3145) (v4.6.0)

- **Dedicated low-latency phone microphone streamer (`MicStreamer.java`, `MicActivity.java`, `DroidPad.java`, `Buttons.java`):**
  - Streams raw `48 kHz` (auto-fallback `44.1 / 16 kHz`) 16-bit signed LE mono PCM in ~10 ms chunks over dedicated TCP port **`3145`** (`FMIC` 12-byte header) — completely isolated from controller port `3141` so steering/input latency stays untouched.
  - Added standalone **`Mic`** tab on Android (Start/Stop Mic, Mute/Unmute, live VU meter, Gain slider) and a compact top-right **`MIC`** pill button inside every Controller layout (tap = toggle ON/OFF, long-press = Mute/Unmute).
  - Added `RECORD_AUDIO` permission with runtime permission handling via reflection (keeps `android-17` build compatibility and works properly on Android 15).
  - Renamed bottom tabs concisely (`Joystick`, `Mouse`, `Slide`, `Mic`, `Hub`) so all 5 stay crisp single-line labels.
  - APK size grew by only **+8 KB** (`1,095,333` → `1,103,525` B).
- **Zero-bloat PC mic receiver (`fastroller_mic.py`, `fastroller_gui.py`):**
  - Pure Python + Win32 `winmm.dll` `waveOutWrite` ring (6 × 10 ms buffers, byte-alignment carry guard, zero external packages; PC EXE grew by only **+18 KB**).
  - Auto-detects **VB-CABLE** (`CABLE Input`) and labels it **`Fastroller Controller Mic (VB-CABLE)`**, with a one-click **`Rename in Windows Sound`** button (`mmsys.cpl,,1`) if installed or **`Download VB-CABLE`** link if missing.
  - Added dedicated **`Mic`** tab (Output Device dropdown, VU meter, Start/Stop, Mute, Gain slider, optional *Auto-start Mic when connecting Controller*) plus compact inline `Mic:` controls in the Controller & Connection card.
- **Version Bump (`v4.6.0`):** PC `4.6.0`, Android `versionCode=275` / `4.6.0-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.6.0/` & root):**
  - `Fastroller.exe` (`15,821,908` bytes, SHA-256 `B0C2FB43D12CC4F27449FA1277C0AF41534151E7F98D43B8037883716105DA4B`)
  - `Fastroller-Setup.exe` (`22,318,584` bytes, SHA-256 `DE1376A36E834A43786B6C2C369D9ECBB6646B7DBD65BA70E9A21DB27F702A95`)
  - `Fastroller.apk` (`1,103,525` bytes, SHA-256 `5D26D0C9913EDFF19831E0B1F47E791159C782768ED830AE603C5D9EC4ABE5A2`, `versionCode=275`, `4.6.0-fastroller`)

## 2ag. Fix Steering Sensors Dying After Manual Disconnect (v4.5.7)

- **Root-cause fix in `BGService.onConnectionFinished()` (`BGService.java`):**
  - Previously, clicking **Disconnect** manually sent `<STOP>`, which called `onConnectionFinished()`. That method called `createNewConnection(spec)` (re-registering accelerometer/gyroscope listeners and acquiring `wifiLock`/`multicastLock`) **and then immediately released the locks and called `sm.unregisterListener(sensorEvents)`** — killing steering until you reopened the layout on your phone.
  - Moved lock release, vibrator cancel, and `sm.unregisterListener(sensorEvents)` **before** `createNewConnection(spec)` so restarted sessions keep fresh, active sensors and locks.
- **Version Bump (`v4.5.7`):** PC `4.5.7`, Android `versionCode=274` / `4.5.7-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.5.7/` & root):**
  - `Fastroller.exe` (`15,803,779` bytes, SHA-256 `77FDBC9969B59F99FDDF471F985B3AECD50B5B79A3D229BBCF0A42FC224FBCE5`)
  - `Fastroller-Setup.exe` (`22,291,631` bytes, SHA-256 `F1FDF0D820019BF93C9C5DA8752A7680583DDAA08A5A17813C01B754032B309E`)
  - `Fastroller.apk` (`1,095,333` bytes, SHA-256 `410C5C7CEEB56D12148EF1511575FB4CD9C2399F8E913A7096D15CE09A60D16D`, `versionCode=274`, `4.5.7-fastroller`)

## 2af. Fix Persistent ViGEmBus Rumble Callback Crash on Handoff (v4.5.6)

- **Root-cause fix for `RuntimeError: Cannot register a callback more than once per gamepad.` (`fastroller_pc.py`):**
  - When reusing a persistent virtual Xbox 360 / DualShock 4 pad across USB ↔ Wi-Fi handoffs, `register_rumble()` called `vgamepad`'s `register_notification()` a second time, crashing `run_session()` immediately on every single fallback and auto-return before any frames were processed.
  - Registered the native ViGEmBus notification callback **once** per pad and routed it through a mutable `_rumble_target` reference (cleared on session exit in `finally:`), so zero C-callback churn occurs across unlimited handoffs.
  - Moved `MODE_JS` pad initialization inside `try ... finally` so sockets are always cleaned up on error.
- **Stopped `adbd` sync spam on retry loop (`fastroller_gui.py`):**
  - Changed `_schedule_auto_adb_sync(serial, force=True)` → `force=False` inside the reconnect worker loop (respects the 10s cooldown; `_adb_poll_loop` still forces a sync on newly attached devices).
- **Verified live on Redmi Note 13 5G (5/5 handoffs, `same_pad=True`):**
  - `USB → Wi-Fi (UDP) → USB → Wi-Fi (UDP) → USB` completed seamlessly on the exact same virtual Xbox 360 controller (`62–75` frames per leg, zero exceptions).
- **Version Bump (`v4.5.6`):** PC `4.5.6`, Android `versionCode=273` / `4.5.6-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.5.6/` & root):**
  - `Fastroller.exe` (`15,804,393` bytes, SHA-256 `9FDC2A296F20523601290360A922B3A28EF8B57E38770756B7C56EEDE461293D`)
  - `Fastroller-Setup.exe` (`22,294,362` bytes, SHA-256 `21469421562EDA3EE8AA2E4E912B30173B088109AF2355FA73A6784918F8EC10`)
  - `Fastroller.apk` (`1,095,333` bytes, SHA-256 `88386018885DB7DF1513367C72F35651EAC1344E0075424C03AFEE807E103F69`, `versionCode=273`, `4.5.6-fastroller`)

## 2ae. Reliable USB ↔ Wi-Fi Handoff & Auto-Return Fix (v4.5.5)

- **Root-cause fix for `<STOP>` killing Android listener (`Connection.java`, `fastroller_pc.py`):**
  - During Wi-Fi → USB auto-return, PC previously sent `<STOP>\n`, which caused `Connection.java` to return `false` and close `ServerSocket` completely — resulting in `RETRYING (timed out)` on ADB reconnect.
  - Added `<HANDOFF>` protocol tag: resets rumble and closes only the old TCP/UDP client sockets while keeping port `3141` listening for immediate reconnect.
  - `run_session()` now sends `<HANDOFF>\n` (instead of `<STOP>\n`) on handoffs and unexpected disconnects when `pad_holder` is active and the user did not click Disconnect.
- **Background acceptor with stale-socket preemption (`Connection.java`):**
  - Added daemon acceptor thread (`FastrollerAcceptor`) that keeps accepting while a session is active, immediately closing stale half-open USB/Wi-Fi sockets when a new connection arrives so fallback/auto-return completes without waiting for timeouts.
  - Suppressed spurious `STATE_CONNECTION_LOST` / `STATE_WAITING` flashes when preempted by a replacement socket.
- **Steady status UI & cleaner retry loop (`fastroller_gui.py`):**
  - Fixed status pill ping-ponging between `USB DROPPED → WIFI` and `RETRYING` during fallback/reconnect loops; status stays steady on `USB LOST → WIFI (...)...` / `USB BACK → CONNECTING ADB...`.
  - Guarded `return_to_usb_event` so it only fires when `psl.on_wifi_fallback` is `True`, added `0.15s` settle after `adb forward` on Wi-Fi → USB return, and added optional `connect_timeout` (`1.8s` on handoff probes).
- **Version Bump (`v4.5.5`):** PC `4.5.5`, Android `versionCode=272` / `4.5.5-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.5.5/` & root):**
  - `Fastroller.exe` (`15,804,408` bytes, SHA-256 `46AEA1C31366FC8EF29E072542787723537FECA46CA66007C1B64A1B892454B1`)
  - `Fastroller-Setup.exe` (`22,293,231` bytes, SHA-256 `3B0F8657FBF3AC76C2FD576B8498535EABEA0C8698CB4A86207002324914B573`)
  - `Fastroller.apk` (`1,095,333` bytes, SHA-256 `545FE6F70F193471830C903E1FC3254FDEBA69157D3845468A92EB07E35F6815`, `versionCode=272`, `4.5.5-fastroller`)

## 2ad. Seamless Persistent-Pad USB ↔ Wi-Fi Handoff & Auto-Return to ADB (v4.5.4)

- **Zero-disconnect ViGEmBus controller handoff (`fastroller_pc.py`, `fastroller_gui.py`):**
  - Added `pad_holder` reuse across `run_session()` reconnects/fallbacks so the **exact same virtual Xbox 360 / DualShock 4 pad** stays plugged in during USB ↔ Wi-Fi transitions — no *"Controller disconnected"* pause in games like F1 25!
  - Tightened live read timeout (`1.0s` → **`0.35s`**) and added `1.8s` silent-hang detection for ~3× faster cable-pull detection.
- **Visual radio flip & optional auto-return to ADB (`fastroller_gui.py`):**
  - Falling back to Wi-Fi now automatically selects **`Wi-Fi IP`** (and populates the advertised IP if empty/partial) and shows the `Proto: [UDP]` selector so you clearly see you're on Wi-Fi fallback — without overwriting your saved default mode.
  - Added toggleable **`Auto-return to USB (ADB) when plugged back in`** (default **ON**, saved in `settings.json`). The instant `_adb_poll_loop` detects the phone cable again, `handoff_event` cleanly switches the same virtual controller back to **USB (ADB)** and flips the radio button back to **`USB (ADB - lowest lag)`**.
- **Version Bump (`v4.5.4`):** PC `4.5.4`, Android `versionCode=271` / `4.5.4-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.5.4/` & root):**
  - `Fastroller.exe` (`15,803,196` bytes, SHA-256 `C1B71FAE11B450F9401CBB28E8308BFB4EEB8F3E1F7186F92105386324D53A14`)
  - `Fastroller-Setup.exe` (`22,206,290` bytes, SHA-256 `7D899CAA49CE0B79C465CFAE13E2A5A01DAF27A0B290B684852F2A0CBA374D69`)
  - `Fastroller.apk` (`1,009,317` bytes, SHA-256 `74DB766204B482271E3779C5B44E90E641605543FB6A7DEB742E0C44399F0241`, `versionCode=271`, `4.5.4-fastroller`)

## 2ac. Stop Auto Setup Guide Popup & Instant USB → Wi-Fi Fallback (v4.5.3)

- **Disabled auto-popup for F1 25 UDP Telemetry Setup Guide (`fastroller_gui.py`):**
  - The Setup Guide dialog no longer opens automatically 4 seconds after connecting; it now opens only when you click **`Setup Guide`**.
- **Instant automatic USB → Wi-Fi fallback (`Connection.java`, `fastroller_pc.py`, `fastroller_gui.py`):**
  - Android now advertises its Wi-Fi LAN IP once during the initial handshake (`<IP=192.168.x.x>`, zero runtime overhead), so fallback works even if you never typed your IP on PC.
  - Added toggleable **`Auto-fallback to Wi-Fi if USB drops`** checkbox (default **ON**, saved in `settings.json`). If a USB cable disconnects mid-session, Fastroller immediately switches to Wi-Fi (`UDP` preferred) with zero wait and automatically switches back to USB if Wi-Fi drops after USB returns.
- **Version Bump (`v4.5.3`):** PC `4.5.3`, Android `versionCode=270` / `4.5.3-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.5.3/` & root):**
  - `Fastroller.exe` (`15,800,808` bytes, SHA-256 `D97722760AB5E8FDE836278688402B5ECFFBEF74F46CD617BA12389CD097B506`)
  - `Fastroller-Setup.exe` (`22,204,563` bytes, SHA-256 `32C1AA0998BCA4104FAB87B8111030753E6FA9EEC35552349CAA5FB9E8080FBC`)
  - `Fastroller.apk` (`1,009,317` bytes, SHA-256 `074BCFD5A339DD3C117B44D4F0175F423073BC96BC8064ABE2F0486C51700567`, `versionCode=270`, `4.5.3-fastroller`)

## 2ab. Revert to Clean Simple Controller Visualizer (v4.5.2)

- **Restored clean simple visualizer (`fastroller_gui.py` from `v4.4.4`):**
  - Rolled back the 2D controller silhouette and Xbox photo visualizer in favor of the simple, ultra-readable anti-aliased two-stick + LT/RT bar + 15-button strip layout across all 6 themes.
  - Removed `xbox_ctrl.png` from `fastroller-pc/` and dropped it from the EXE bundle (~115 KB smaller).
- **Version Bump (`v4.5.2`):** PC `4.5.2`, Android `versionCode=268` / `4.5.2-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.5.2/` & root):**
  - `Fastroller.exe` (`15,797,957` bytes, SHA-256 `5285F233E33575B1C89AB3FC77171053CC884982DEC70C00991D6E0C818326D6`)
  - `Fastroller-Setup.exe` (`22,200,088` bytes, SHA-256 `D75260086A85735955E2F87226CEDC135297F4EF378752032B28F9F5E3D7CAEF`)
  - `Fastroller.apk` (`1,009,317` bytes, SHA-256 `2469633B93563FB5EA45D6B470D4236066FE269C5897129C1CA9763FC95FF98A`, `versionCode=268`, `4.5.2-fastroller`)

## 2aa. Real Xbox Series X|S Controller Photo Visualizer (v4.5.1)

- **Real white Xbox Series X|S photo visualizer (`fastroller_gui.py`, `xbox_ctrl.png` — Unsplash, no licensing restrictions):**
  - Cleaned, connected-component-filtered (removed stray cutout lines), tightly cropped, and resized the Unsplash Xbox Series photo (`pedro-bariak-eH0OZXKAkYI-unsplash.png`) from `2.7 MB` → crisp `380×271` transparent PNG (`107 KB`, `xbox_ctrl.png`).
  - Overlaid pixel-aligned live moving thumbsticks (`LS`/`RS` + purple `L3`/`R3` glow ring), colored `A/B/X/Y` active glow highlights, `D-Pad` directional highlights, `View/Menu/Guide` glow rings, floating analog `LT/RT` fill triggers, and `LB/RB` bumper pills directly over the real photo.
  - PlayStation DualSense mode continues using the procedural SDF DualSense silhouette with live 2-finger touchpad; procedural Xbox silhouette kept as fallback if `xbox_ctrl.png` is missing.
  - Vecteezy files were strictly excluded from the repo, EXE, and installer.
- **Version Bump (`v4.5.1`):** PC `4.5.1`, Android `versionCode=267` / `4.5.1-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.5.1/` & root):**
  - `Fastroller.exe` (`15,914,626` bytes, SHA-256 `DE14DB81BDBF9A16B322D3999EF69D18958630DC9B1D3F69CA8775EB68A923D8`)
  - `Fastroller-Setup.exe` (`22,317,938` bytes, SHA-256 `FD2860E7B230F28463FC3D7CDF7CA3297C38D0293FA1670173B3D517D17431D4`)
  - `Fastroller.apk` (`1,009,317` bytes, SHA-256 `26FAF959420EED9334E70ECBE3904A69AFE8F579E93E677481ADB6837E05CDF0`, `versionCode=267`, `4.5.1-fastroller`)

## 2z. Live Ergonomic Xbox & PlayStation DualSense Controller Visualizer (v4.5.0)

- **Procedural SDF Xbox & PS5 DualSense visualizer (`fastroller_gui.py` — +7.5 KB, zero extra deps):**
  - Replaced the flat two-circle + button-strip readout with full ergonomic **Xbox 360** and **PlayStation DualSense** controller silhouettes rendered via pure-Python SDF anti-aliased RGBA PNG sprites (with subtle 3D bottom depth lip, faint grip seam curves, recessed stick/D-pad wells, and automatic theme matching across all 6 themes).
  - **Auto-switches live** between **Xbox** (asymmetric LS top-left, D-Pad bottom-left, RS bottom-right, `A/B/X/Y`, `BK/ST/Guide`, `LB/RB`, floating analog `LT/RT` triggers) and **PlayStation DualSense** (symmetric bottom sticks, D-Pad top-left, `△/○/□/✕`, `CR/OPT/PS`, `L1/R1`, floating analog `L2/R2` triggers, and a **live center Touchpad** displaying real-time finger dots + click highlight!).
  - Adds purple `L3`/`R3` glow rings when clicking sticks and live `(vx, vy)` coordinate readouts under each grip.
  - Zero runtime lag: shells are cached once per `(is_ps, theme_id)` and skipped completely while hidden in tray.
- **Version Bump (`v4.5.0`):** PC `4.5.0`, Android `versionCode=266` / `4.5.0-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.5.0/` & root):**
  - `Fastroller.exe` (`15,806,841` bytes, SHA-256 `D0EBDE976CEC44162D15286E0538D2A27390F8A0B2A5AA637D4E57D115510FED`)
  - `Fastroller-Setup.exe` (`22,208,302` bytes, SHA-256 `E4A8D6E17D4993B7FB18067A585B14A9DF801EF45AEB6090BE284E004629BD7D`)
  - `Fastroller.apk` (`1,009,317` bytes, SHA-256 `2BB0F285DDC7ACDC07792262D5CE6068513FFCCE1EBCAF0B531B741D583814A1`, `versionCode=266`, `4.5.0-fastroller`)

## 2y. Full-Width Labeled Previews (PC + Web Hub) & True DPI Calibration Resolution (v4.4.4)

- **Full-width labeled Community previews on PC & Web Hub (`fastroller_gui.py`, `community/hub/app.js`, `styles.css`):**
  - **PC:** Upgraded Community cards to a full-width responsive canvas (`height=200`, redraws on resize & theme switch) showing real button names, joystick crosshairs + `LS`/`RS`, pedal tracks + labels, `TOUCHPAD`, `RPM` LED dots, and `HUD` labels.
  - **Web Hub:** Upgraded `renderPreviewSvg()` to crisp vector `480×270` (or `270×480` portrait) SVG matching the PC & Android Soft Dark palette with real button names, crosshairs, pedal tracks, and `RPM` LEDs; deployed live to `gh-pages` (`6970ff4`).
- **Pointer calibration true physical resolution (`fastroller_gui.py`):**
  - Fixed Windows DPI scaling reporting wrong logical resolution (e.g. `1536×864` at 125% DPI instead of `1920×1080`) by querying `EnumDisplaySettingsW(None, -1, ...)` for the real monitor resolution (`Screen: 1920×1080 (125% DPI)`).
- **Version Bump (`v4.4.4`):** PC `4.4.4`, Android `versionCode=265` / `4.4.4-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.4.4/` & root):**
  - `Fastroller.exe` (`15,799,284` bytes, SHA-256 `A55D8BD431CD86376E23698180034C96671BD310561086FABCA39493E0FF1C3E`)
  - `Fastroller-Setup.exe` (`22,203,916` bytes, SHA-256 `59721C7A64F6EE4036BE4B9B03FC6B0241DF620008FF65E69C6B3E696D96BFD8`)
  - `Fastroller.apk` (`1,009,317` bytes, SHA-256 `509C7DA35062A655A5DB8F02C87689FB287323D343300E77FDABF071B57A29EA`, `versionCode=265`, `4.4.4-fastroller`)

## 2x. Android Community Layout Previews & README Refresh (v4.4.3)

- **Android Community layout preview thumbnails (`CommunityActivity.java`):**
  - Added compact anti-aliased `LayoutPreviewView` (`112dp × 66dp`) inside each Community card matching the PC and Web Hub previews so users can see the exact landscape/portrait screen, joysticks, pedals, HUD widgets, and buttons before tapping **Install**. Automatically adapts to all 6 themes via `AppTheme`.
- **README refreshed (`README.md`):**
  - Updated GitHub `README.md` with all features through `v4.4.3` (6 themes + live PC switcher, anti-aliased SDF sprites & hover polish, PowerPoint-style zero-cooldown tab swiping, live 1:1 phone layout mirroring + built-in presets on PC, Community previews, and silent VBScript updater).
- **Version Bump (`v4.4.3`):** PC `4.4.3`, Android `versionCode=263` / `4.4.3-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.4.3/` & root):**
  - `Fastroller.exe` (`15,794,766` bytes, SHA-256 `30889292D00EAA32989BE7A01657C420CF7905B1A9C04A00E0C0E525D033C2AD`)
  - `Fastroller-Setup.exe` (`22,198,232` bytes, SHA-256 `B86911160111A9A1877425FC6139644C95644E2D7048DABA6A2244F520AEBA9B`)
  - `Fastroller.apk` (`1,009,317` bytes, SHA-256 `39C08EBAB1395C7599805FA24A42C2E75D6979BA1096099F7C935018E6279E23`, `versionCode=263`, `4.4.3-fastroller`)

## 2w. Built-in Presets in PC Layout Maker & Flat Palette Buttons (v4.4.2)

- **Built-in presets & `Classic Joysticks` folder now visible on PC (`fastroller_gui.py`):**
  - Added `make_builtin_phone_layouts()` mirroring Android `App.java`'s 4 built-in presets (**Racing Wheel**, **Fighting Pad**, **Xbox Controller**, **PS5 DualSense**) plus all 8 **`Classic Joysticks`** layouts in the folder dropdown and list (tagged `• Built-in`). Double-click any preset to preview, customize, and save straight to your phone.
- **Flat color-change palette buttons (`fastroller_gui.py`):**
  - Replaced sunken 3D `tk.Radiobutton(indicatoron=0)` controls in both the main control palette (`Button`, `Toggle`, `Pedal 0-100%`, `Joystick`, `Slider X`, `Trackpad`) and the **F1 25 HUD** palette with crisp flat `tk.Button` widgets that simply highlight in color when selected (high-contrast across all 6 themes, updates live on theme switch).
- **Android swipe cooldown fix (`DroidPad.java` — included from `versionCode=261`):**
  - Zero cooldown between consecutive swipes: touching down during an in-flight slide immediately settles it via `finishActiveTabAnim()` (token-guarded) and accepts the next swipe instantly (`195ms` snappy Push).
- **Version Bump (`v4.4.2`):** PC `4.4.2`, Android `versionCode=262` / `4.4.2-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.4.2/` & root):**
  - `Fastroller.exe` (`15,794,880` bytes, SHA-256 `C5CF72701CB64234A17394422B54A635F85780FF8C329BDFA95E2ECED3657B0D`)
  - `Fastroller-Setup.exe` (`22,194,972` bytes, SHA-256 `5858AC7BA18A259BC953FC84DF69EA5D10CFF1AE2819F76178CB9E537FCB208A`)
  - `Fastroller.apk` (`1,005,221` bytes, SHA-256 `BFC5ABF23695BECEC3A6023D01BC9D8413428C095A93853E6CDF6BDC020E10AC`, `versionCode=262`, `4.4.2-fastroller`)

## 2v. Snappier Short Swipes & Live 1:1 Phone Layout Mirroring (v4.4.1)

- **Snappier Short Horizontal Swipes (`DroidPad.java`):**
  - Fast, short flicks now trigger the PowerPoint Push transition even when the finger lifts before full drag slop triggers (`swipeMinVelPx = 110dp/s`, `swipeMinFlingDistPx = 18dp`, `|dx| > |dy| * 1.25`).
  - Lowered slow-drag commit threshold from `22%` to `16%` of screen width.
- **Live 1:1 Phone Layout Mirroring — No Manual "Push" Button Needed (`Scanner.java`, `fastroller_pc.py`, `fastroller_gui.py`):**
  - Android now uses `/sdcard/Android/data/uk.digitalsquid.fastroller/files/Custom layouts` as its canonical layout directory (automatically migrating any older files/folders from internal `getFilesDir()/Custom layouts/` once), so layouts created or installed on the phone are 100% visible on PC over ADB with their folders.
  - Removed `"Push Current to This Phone (ADB)"` button and `"Push to THIS Phone (ADB)"` context menu entry in PC Layout Maker; replaced with live sync status (`Live-synced with <Phone>`).
  - Creating folders, saving, duplicating, moving, deleting, or installing from Community on PC automatically mirrors straight to the connected phone (including `rm -f` / `mkdir -p` over ADB), plus a gentle 4s background poll only while the **Custom Layout Maker** tab is active (0% gameplay lag).
- **Version Bump (`v4.4.1`):** PC `4.4.1`, Android `versionCode=260` / `4.4.1-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.4.1/` & root):**
  - `Fastroller.exe` (`15,791,582` bytes, SHA-256 `68DAEC1A44A2FA3A0608F4043F634A42185E3DF2C9B876B8EFFBF4D1280D26CA`)
  - `Fastroller-Setup.exe` (`22,192,059` bytes, SHA-256 `6A153BA49F47CAB13E9746858480B75E91AFAE5EE1750FC2C3DC375FC2E64D1F`)
  - `Fastroller.apk` (`1,005,221` bytes, SHA-256 `B2A9A9518A5B70236A5A833F6116FBE41CB53060B1EBC439626DCA8D74283E97`, `versionCode=260`, `4.4.1-fastroller`)

## 2u. 6 Matching Themes, Auto Layout Sync & PowerPoint-Style Swipe (v4.4.0)

- **6 Matching Themes + Instant PC Theme Switcher (`fastroller_gui.py`, `AppTheme.java`, `SettingsMenu.java`):**
  - Added **Soft Dark** (default), **OLED Black**, **Soft Light**, **Midnight Slate**, **Racing Carbon**, and **Nord Frost** across both PC and Android (backward-compatible with legacy `"black"` / `"white"` preferences).
  - PC top bar now includes a live **Theme** dropdown that hot-swaps colors, `ttk` styles, and SDF anti-aliased joystick/button sprites instantly with no restart (saved in `settings.json`).
  - Android **Settings → Theme** now offers all 6 themes and refreshes `DroidPad` automatically on return.
- **Automatic Layout Sync on Connect (`fastroller_pc.py`, `fastroller_gui.py`, `Connection.java`, `BGService.java`, `Scanner.java`):**
  - **USB ADB:** One-shot 2-way newest-wins sync between `layouts/<serial>/` and `/sdcard/Android/data/uk.digitalsquid.fastroller/files/Custom layouts` runs automatically on plug-in, on connect, and after saving a layout on PC (skips unchanged files via size + mtime).
  - **Wi-Fi:** Added `CMD_LAYOUT_SYNC_FILE` (`DCMD cmd=6`, gated by `<SYNC>`) to push layouts in a background daemon thread once on connect (0% gameplay lag, `<= 256 KB`/file, max 64 files).
  - Added deduplication by relative filename in `Scanner.java` so synced layouts never appear twice.
- **PowerPoint-Style Horizontal Tab Swipe Transition (`DroidPad.java`):**
  - Replaced instant tab switching with real-time finger-tracking drag + synchronized side-by-side **Push** slide transition (`260ms` cubic ease-out via `DecelerateInterpolator(2.3f)`) across **`JOYSTICK` ↔ `MOUSE` ↔ `SLIDESHOW` ↔ `COMMUNITY`** using a lightweight 1-frame outgoing snapshot overlay (plus smooth slide on tab-header taps and elastic snap-back on short swipes).
- **Version Bump (`v4.4.0`):** PC `4.4.0`, Android `versionCode=259` / `4.4.0-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.4.0/` & root):**
  - `Fastroller.exe` (`15,787,530` bytes, SHA-256 `1C032FED18AB32781AE4DDC5C8896EAAA14B25D4FF197255090DD79A6F55A782`)
  - `Fastroller-Setup.exe` (`22,187,469` bytes, SHA-256 `E6853A938BDDAD54E49910F273083B84A1243D930F47FC45DFFA7A11DCAFC192`)
  - `Fastroller.apk` (`1,005,221` bytes, SHA-256 `F2E0CC0425A8E54EA602035781DC6A6F337ED0D50CB6522508BCCC2B65EF4BF8`, `versionCode=259`, `4.4.0-fastroller`)

## 2t. Soft Dark Android Theme & Horizontal Tab Swipe (v4.3.5)

- **Android Soft Dark & Soft Light theme (`AppTheme.java`, `CommunityActivity.java`):**
  - Updated dark palette to match the PC **Soft Dark** look (`bg #0D0D0F`, `card #17171A`, `border #43434E`, `borderSoft #2A2A30`, `text #E4E4E7`, `textMuted #91919C`, `accent #2C2C33`, `onAccent #E4E4E7`, `track #232329`, `dash #AAE4E4E7`, `inputBg #141418`).
  - Softened White/Light palette (`#F5F5F7` bg, `#EAEAEF` cards, `#18181B` text, `#27272A` accent, `#F4F4F5` on-accent) to avoid harsh pure black/white glare.
  - Updated `CommunityActivity.java` cards, buttons, and desaturated delete button (`#c94a4a`) to read consistently from `AppTheme`.
- **Android Horizontal Tab Swipe (`DroidPad.java`):**
  - Added a `GestureDetector` in `dispatchTouchEvent()` so a horizontal swipe smoothly switches across **`JOYSTICK` ↔ `MOUSE` ↔ `SLIDESHOW` ↔ `COMMUNITY`** (`minDist = 75dp`, `minVel = 220dp/s`, `|dx| > |dy| * 1.75` to avoid conflicting with vertical scrolling, sending `ACTION_CANCEL` to cancel accidental taps/long-presses).
- **Version Bump (`v4.3.5`):** PC `4.3.5`, Android `versionCode=258` / `4.3.5-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.3.5/` & root):**
  - `Fastroller.exe` (`15,774,573` bytes, SHA-256 `EC03CA186E8E23A8235FB38446926594CFE4F67626602C17ABFD6A61AA47C6D4`)
  - `Fastroller-Setup.exe` (`22,172,425` bytes, SHA-256 `3B018BA302585495E0636F88404085C6619717BE7E8F6D93923ED8F82836E686`)
  - `Fastroller.apk` (`1,001,125` bytes, SHA-256 `BD6A4CBF08FC4AC135487569C2AB914C6B0F53DDA706A13936C87097A9957F0F`, `versionCode=258`, `4.3.5-fastroller`)

## 2s. Anti-Aliased SDF Joystick/Button Sprites & Smooth Hover Polish (v4.3.4)

- **PC UI (`fastroller_gui.py` — +4 KB, zero extra dependencies):**
  - **Razor-smooth anti-aliased circles:** Pure-Python SDF RGBA PNG generators (`_render_aa_stick_well`, `_render_aa_knob`, `_render_aa_circle_btn` via built-in `zlib` + `struct` + `math`, cached as `tk.PhotoImage`) eliminate Tkinter/Win32 GDI's jagged `create_oval()` edges on both joystick wells (with subtle crosshairs + deadzone ring), thumb knobs (with subtle brighten while moving!), and all 15 round button indicators.
  - **Subtle 110 ms hover animations:** Recursive `_install_hover_polish()` smoothly lifts button backgrounds on `<Enter>` and eases back on `<Leave>` (tracks active `P1–P4` color changes cleanly, 0% CPU once settled!), plus subtle border brighten on Community Layout cards.
- **Verified:** All SDF sprites generated in **17.0 ms total** once (`well=2.5 KB`, `knob=408 B`, `btn=292 B`).
- **Version Bump (`v4.3.4`):** PC `4.3.4`, Android `versionCode=257` / `4.3.4-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.3.4/` & root):**
  - `Fastroller.exe` (`15,775,034` bytes, SHA-256 `B60129D6BC57C845DD964C20414676E7F504E9383B3146E8D886545601155F17`)
  - `Fastroller-Setup.exe` (`22,171,706` bytes, SHA-256 `15FE9555DEE59F776E9C73D7353061CB1FC4983D12A5D6544A3A95A50344BE3D`)
  - `Fastroller.apk` (`1,001,125` bytes, SHA-256 `8FCE000E80F4A42ACD71CFD2F4A2D5988E9F74E78A1CFA7521BD2980ABC9FE64`, `versionCode=257`, `4.3.4-fastroller`)

## 2r. Soft Dark Neutral PC Theme & Refined Joystick Polish (v4.3.3)

- **PC UI (`fastroller_gui.py`):**
  - Replaced harsh `#000000`/`#FFFFFF` (21:1 glare) with a calm layered **Soft Dark** palette (`BG #0d0d0f`, `PANEL #17171a`, `CARD #222226`, `BORDER #2a2a30`, `FG #e4e4e7`, `MUTED #91919c`, `ACCENT #2c2c33`).
  - Desaturated functional status colors (`GREEN #2ea86f`, `AMBER #c48b2d`, `RED #c94a4a`, `TEAL #2b8a82`, `PURPLE #6f60a8`).
  - Refined joystick visualizer: `#101013` canvas, `#141418` wells with subtle deadzone ring, soft `#d4d4d8` thumb knobs with `#71717a` rim + inner dimple, and soft `#b4b4bc` trigger bars.
- **Version Bump (`v4.3.3`):** PC `4.3.3`, Android `versionCode=256` / `4.3.3-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.3.3/` & root):**
  - `Fastroller.exe` (`15,770,906` bytes, SHA-256 `BAF6902C308A0233C43D22B44B46C6EDB5E14AC1DB0DF74EA3BC5FCE70709420`)
  - `Fastroller-Setup.exe` (`22,167,332` bytes, SHA-256 `A6C9CF1FD4CBA1E7E51BD19BD953BAE22A1B9D8EB092C3FF9F5BC170DFB3046E`)
  - `Fastroller.apk` (`1,001,125` bytes, SHA-256 `A7F911208752E46F47408601D30075EA0876C951CC720DEDA2D5BA4E3ED39057`, `versionCode=256`, `4.3.3-fastroller`)

## 2q. Monochrome Black & White PC Theme + White Joystick Center (v4.3.2)

- **PC UI (`fastroller_gui.py`):**
  - Switched the entire PC app background from navy slate (`#0f172a` / `#1e293b` / `#162032`) to sleek matte **Black & Charcoal** (`#000000` / `#111111` / `#1a1a1a`, border `#2e2e2e`), matching the Android monochrome theme and Fastroller icon.
  - Changed the live virtual **joystick center knob** from blue to crisp **pure white** (`#ffffff` fill, `#d4d4d4` outline) and trigger bars (`LT` / `RT`) to clean white.
  - Replaced all blue/cyan chrome highlights (`#38bdf8`, `#93c5fd`, `#60a5fa`, `#22d3ee`, `#0e7490`) with crisp neutral white/gray accents (`#ffffff` / `#e5e5e5` / `#3f3f46`).
- **Version Bump (`v4.3.2`):** PC `4.3.2`, Android `versionCode=255` / `4.3.2-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.3.2/` & root):**
  - `Fastroller.exe` (`15,770,355` bytes, SHA-256 `BBE661D3CA1A45696E1B650865B33598016FAB87B47909AC9E5B538B772C8A44`)
  - `Fastroller-Setup.exe` (`22,167,514` bytes, SHA-256 `1D5FC2B172F1B87A3192D8E428E7A66012DE88220D282FA06E6661231F30916B`)
  - `Fastroller.apk` (`1,001,125` bytes, SHA-256 `20D909C30F4A11DA8850A13DB1291C60D9CEE18E82EC063C64D21E86E33B3CEA`, `versionCode=255`, `4.3.2-fastroller`)

## 2p. Fix Supabase GRANTs & Single-Line Android Tab Labels (v4.3.1)

- **Supabase (`community/schema.sql`):** Added explicit table/sequence `GRANT` statements for `anon` and `authenticated` roles alongside RLS (fixes `HTTP 403 / 42501 permission denied for table layouts` on newer Supabase projects).
- **Android (`DroidPad.java`):** Styled the 4 top-bar `TabWidget` tabs (`JOYSTICK`, `MOUSE`, `SLIDESHOW`, `COMMUNITY`) as crisp single-line `10.5sp` labels with compact horizontal padding — no more `SLIDESHO/W` or `COMMUNIT/Y` wrapping!
- **Version Bump (`v4.3.1`):** Android `versionCode=254` / `4.3.1-fastroller`, PC `4.3.1`.
- **Release artifacts (`Fastroller/releases/v4.3.1/` & root):**
  - `Fastroller.apk` (`1,001,125` bytes, SHA-256 `FFCE28D0B0886F4E7004B3B67C147A4F3FF834D18D2973D85F366B0DE14B22B9`, `versionCode=254`, `4.3.1-fastroller`)
  - `Fastroller.exe` (`15,769,716` bytes, SHA-256 `050CB1452972672F8A2030316641CC16606CABE4A79C910D1B4FE80AE7E0E7C7`)
  - `Fastroller-Setup.exe` (`22,167,181` bytes, SHA-256 `2711819AA41F07A14412694233D528ADEE9B93202C6BE4200827472B0226F483`)

## 2o. Top-Level Android Community Tab + Direct In-App Google Sign-In & Share (v4.3.0)

- **Android (`CommunityClient.java`, `CommunityActivity.java`, `DroidPad.java`, `AndroidManifest.xml`):**
  - Moved **Community** out of Settings onto the main tab bar right alongside **Joystick**, **Mouse**, and **Slideshow** (still 100% lazy-loaded — zero startup or controller lag!).
  - Added **in-app Google Sign-In (OAuth 2.0 + PKCE)** using the **`fastroller://auth`** deep-link redirect (`launchMode="singleTop"` + `onNewIntent`) — zero Google SDK / AndroidX bloat, persistent refresh token in private `SharedPreferences`.
  - Added **`Share to Community`** directly to the **long-press menu** on any custom layout (`Edit Layout`, **`Share to Community`**, `Move to Folder...`, `Delete Layout`) — uploads JSON straight from the app without opening a browser!
  - Full in-app actions inside the **Community** tab: Search, Game filter, Sort (`Newest`, `Most Liked`, `Most Downloaded`), **Install** (auto-rescans tabs when switching back!), **Like**, **Delete** own layouts, and **Report**.
  - Removed the clunky `Community Layouts` row from `settingsmenu.xml` / `SettingsMenu.java`.
- **Version Bump (`v4.3.0`):** Android `versionCode=253` / `4.3.0-fastroller` (**1,001,125 B**), PC `4.3.0`.
- **Release artifacts (`Fastroller/releases/v4.3.0/` & root):**
  - `Fastroller.apk` (`1,001,125` bytes, SHA-256 `88E010B6FB6292D3BDE39366D8A569495D3658DC2C5B0A9AD7755A3C5B1BBA4D`, `versionCode=253`, `4.3.0-fastroller`)
  - `Fastroller.exe` (`15,770,188` bytes, SHA-256 `B3C9B690DA54C48045D2D28CAA2B84336EDD02EF4F0EA4E7C626B5A9084A4E25`)
  - `Fastroller-Setup.exe` (`22,168,597` bytes, SHA-256 `EDAF543159D4876A2F35E016A75569A0C2A311EBF9AF24E6552192FCFFB9A977`)

## 2n. Connect Live Supabase Backend & GitHub Pages Hub (v4.2.1)

- **Baked in public Supabase credentials** (`https://xtwzujpnkgbzzvaydiaq.supabase.co` + safe **`sb_publishable_...`** key protected by Row-Level Security) into PC (`community_client.py`), Android (`CommunityActivity.java`), and Web Hub (`community/hub/config.js`) — **Community Layouts now works out of the box for every user!**
- **Future-proof `sb_publishable_` headers:** Omitted `Authorization: Bearer` on unauthenticated read/RPC calls (sends `Authorization: Bearer <user_jwt>` only when signed in with Google) so clients work cleanly after Supabase retires legacy JWT anon keys.
- **Deployed Web Hub** to GitHub Pages (`gh-pages` branch): `https://hirthickdiyanv.github.io/Fastroller/`.
- **Version Bump (`v4.2.1`):** PC `4.2.1`, Android `versionCode=252` / `4.2.1-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.2.1/` & root):**
  - `Fastroller.exe` (`15,770,012` bytes, SHA-256 `5418A8A89643465DF6E601CE873B64C86058EBA1EC9F5075C0795FD93D895290`)
  - `Fastroller-Setup.exe` (`22,160,258` bytes, SHA-256 `8A55B9D4312FE3E48701FB38ABDD164FC0BA3691BA86AC21A3AC961007A1A7A4`)
  - `Fastroller.apk` (`992,933` bytes, SHA-256 `B3C49E113FD694324FC5B6EAE98F1E81EED06FC29EC6A16396B70A3E5F90ACC8`, `versionCode=252`, `4.2.1-fastroller`)

## 2m. Fastroller Layout Community — Supabase + Google OAuth (PKCE) + Web Hub (v4.2.0)

- **Supabase Backend & RLS (`Fastroller/community/schema.sql`, `SETUP.md`):**
  - Public `profiles` (no emails exposed), `layouts` (strict data-only JSON `CHECK` ≤ 32 KB, 1–80 items, rate-limited), `layout_likes` (trigger-maintained `likes_count`), `layout_reports`, safe `increment_downloads()` RPC, and `layouts_feed` view.
  - Row-Level Security (RLS): anyone can browse visible layouts; only signed-in users can upload/like/report; only original authors (or moderators) can edit/delete.
- **Web Hub (`Fastroller/community/hub/`):** Static monochrome dark HTML/CSS/JS site (`config.js`, `index.html`, `styles.css`, `app.js`) with Google Sign-In (Supabase Auth PKCE), live SVG previews, search/filter/sort, `.json` upload with validation, likes, downloads, delete own, and report.
- **PC (`community_client.py`, `fastroller_gui.py`):**
  - Zero-dependency OAuth 2.0 + PKCE loopback Google Sign-In (`127.0.0.1:<port>/callback`) + **Windows DPAPI** encrypted persistent refresh tokens (`%LOCALAPPDATA%\Fastroller\community_auth.bin`).
  - Lazy-loaded **`Community Layouts`** tab (0 ms startup cost, 0 ms controller lag): fetches only when opened, search/game/sort filters, mini Canvas preview, 1-click **Install** to Phone Layout Panel, **Share Current Layout**, **Like**, **Delete**, **Report**, **Setup**, and **Web Hub**.
- **Android (`CommunityActivity.java`, `SettingsMenu.java`, `settingsmenu.xml`):**
  - Zero-SDK, lazy-loaded browser (+**4 KB** total APK growth!) under **Settings → Guides & Custom Layout → Community Layouts**.
  - Browse, search, filter by game, **1-tap Install** straight to `getFilesDir()/Custom layouts/`, **Setup** dialog, and **Upload** button opening the Web Hub in the phone browser.
- **Version Bump (`v4.2.0`):** PC `4.2.0`, Android `versionCode=251` / `4.2.0-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.2.0/` & root):**
  - `Fastroller.exe` (`15,769,367` bytes, SHA-256 `197A8E711CF811D3AB552FD5BC3EEF2AFD6A191F3053F12443B300F4D4E3F988`)
  - `Fastroller-Setup.exe` (`22,158,996` bytes, SHA-256 `C369B582193D4FBBFDE8F033791B1476181D7CB9EBBBB0E12126578F97AA6493`)
  - `Fastroller.apk` (`992,933` bytes, SHA-256 `99FE3D741E1AA20EC4E00BF3D8F50F4F6D950E761C184FC6C78208CEB3712BE4`, `versionCode=251`, `4.2.0-fastroller`)

## 2l. Silent Background PC Auto-Updater (No Terminal Flash) (v4.1.11)

- **PC (`fastroller_gui.py`):**
  - Fixed the visible `ping` / Windows Terminal tab that opened during PC auto-update (caused by combining `CREATE_NO_WINDOW | DETACHED_PROCESS`, which makes Windows ignore `CREATE_NO_WINDOW`).
  - `_launch_updater_and_exit()` now writes a temporary UTF-16 VBScript (`%TEMP%\fastroller_apply_update.vbs`) executed by **`wscript.exe //B //NoLogo`** (pure GUI subsystem — zero console or Windows Terminal tab possible), waits 2 s via `WScript.Sleep 2000`, removes `_MEIPASS2`, sets `PYINSTALLER_RESET_ENVIRONMENT=1`, runs `Fastroller-Setup.exe /VERYSILENT ...` hidden, relaunches `Fastroller.exe`, and deletes itself.
  - Fallback `cmd.exe` path fixed to use `CREATE_NO_WINDOW` **only** + `SW_HIDE` (never combined with `DETACHED_PROCESS`).
- **Verified live:** UTF-16 `.vbs` relaunched `Fastroller.exe v4.1.11` cleanly under poisoned `_MEIPASS2` / `_PYI_*` env with zero console window and self-deleted.
- **Version Bump (`v4.1.11`):** PC `4.1.11`, Android `versionCode=250` / `4.1.11-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.1.11/` & root):**
  - `Fastroller.exe` (`15,607,984` bytes, SHA-256 `82C11C60024AA46B87F68576FC7BF5E31F7A0C853326401FA7E1AE48E8A5464A`)
  - `Fastroller-Setup.exe` (`21,991,656` bytes, SHA-256 `7F4E1D90F1D61121455DDE07FA658EEAA4659E59D082F005E29C4BE611B4FDA5`)
  - `Fastroller.apk` (`988,837` bytes, SHA-256 `8EC75945C2A161314B4588B1AD889DE7A8A3311BE93D8E1A6A7FAF0E975CB255`, `versionCode=250`, `4.1.11-fastroller`)

## 2k. Circular Joystick Rim = 100% Max (Outside = Runoff Area) (v4.1.10)

- **Android (`Slider.java`):**
  - Switched `Orientation.Both` joysticks from square bounding-box math to exact **radial circular clamping** (`maxR = rad - knobR * 0.7f`, where `rad = min(w, h) * 0.46f`).
  - Reaching the visible circle rim hits **100% magnitude in every direction (including diagonals)** — dragging anywhere outside the circle acts purely as a thumb runoff area holding 100% along your exact angle, and the glowing knob rides cleanly on the circle rim (never leaves the circle).
- **Version Bump (`v4.1.10`):** Android `versionCode=249` / `4.1.10-fastroller`, PC `4.1.10`.
- **Release artifacts (`Fastroller/releases/v4.1.10/` & root):**
  - `Fastroller.apk` (`988,837` bytes, SHA-256 `B41B22F31B146427251ABE16A925DC512A0DAE9083AA924C951FC28160E1933D`, `versionCode=249`, `4.1.10-fastroller`)
  - `Fastroller.exe` (`15,610,228` bytes, SHA-256 `029E215A55F4D335D031176E6CA129493CCFEE0FCBCB0585526A45181A5499E7`)
  - `Fastroller-Setup.exe` (`21,995,149` bytes, SHA-256 `4E9EF969807FF45471738A34B9EA7CFDEA1D317ACEB96E17C0F0BE42D1C237CE`)

## 2j. Toggleable Joystick Drag Lock Outside Bounds (v4.1.9)

- **Android (`ButtonView.java`, `settingsmenu.xml`):**
  - Extended per-pointer `capturedPedals` capture to **joysticks / sliders** when **`Joystick drag lock (outside bounds)`** is ON (default ON, `SharedPreferences` key `joystick_drag_lock`).
  - Touching inside a joystick captures that thumb's pointer ID so sliding outside its boundary keeps steering smoothly (clamped to full deflection `[-1, +1]`) and never accidentally presses buttons dragged over — snapping back cleanly to center only when lifted!
  - Toggleable anytime under **Settings → Controls → Joystick drag lock (outside bounds)**.
- **Version Bump (`v4.1.9`):** Android `versionCode=248` / `4.1.9-fastroller`, PC `4.1.9`.
- **Release artifacts (`Fastroller/releases/v4.1.9/` & root):**
  - `Fastroller.apk` (`988,837` bytes, SHA-256 `48F42A7AF132E1D6B3E2FDDBFCB8735658BA3DF4C868BF370345250100BA3867`, `versionCode=248`, `4.1.9-fastroller`)
  - `Fastroller.exe` (`15,609,685` bytes, SHA-256 `F51E03B5CB756E5FA9048514F0277DBB594B8380B7F1A4BB7B259E3BC94BFEF4`)
  - `Fastroller-Setup.exe` (`21,993,023` bytes, SHA-256 `E39DB1F0F9932450D5EECD6D2AD4979F18109427421C2DC91C60DF8FF33FD4C0`)

## 2i. Remove Monect `.mlo` Support (v4.1.8)

- **PC (`fastroller_pc.py`, `fastroller_gui.py`):**
  - Removed `_MLO_KEY_MAP`, `_map_mlo_xbox`, `_mlo_add_item`, `_parse_mlo_json_text`, `_parse_mlo_xml_text`, and `load_mlo_layout`.
  - Simplified the Layout Maker import button and dialog to **Import JSON** (`*.json` only).
  - Also dropped `xml.etree.ElementTree` and `zipfile` from the PyInstaller bundle (`Fastroller.exe` shrank by ~117 KB).
- **Android (`Scanner.java`, removed `MloDecoder.java`):** Removed `.mlo` decoding and deleted `MloDecoder.java` (95 Java sources).
- **Docs (`README.md`):** Removed `.mlo` mention and updated version references to `v4.1.8`.
- **Version Bump (`v4.1.8`):** PC `4.1.8`, Android `versionCode=247` / `4.1.8-fastroller`.
- **Release artifacts (`Fastroller/releases/v4.1.8/` & root):**
  - `Fastroller.exe` (`15,608,409` bytes, SHA-256 `0F5F570317BB819D079C8B28E9420CBD49947FFC70C0FF4C879D637107F56E5C`)
  - `Fastroller-Setup.exe` (`21,990,993` bytes, SHA-256 `5E52448891935BA4D80D9219CBE86E566DF0C45917275340278531EA3651DDEF`)
  - `Fastroller.apk` (`988,837` bytes, SHA-256 `8BB0530AC891494A3F8DF0DB9C92272264A668E90920FB8D17BE8979B5E66B09`, `versionCode=247`, `4.1.8-fastroller`)

## 2h. Lock Stats Bar & Refresh/Jitter Width to Stop UI Jitter (v4.1.7)

- **PC UI (`fastroller_gui.py`):**
  - Reorganized `stats_card` into 2 clean, compact rows (Row 1: Mode + fixed-width **`lbl_hz`**; Row 2: fixed-width `GYRO`, `STEER`, `TP`, `NET` badges).
  - Locked `lbl_hz` to monospace `Consolas` `width=26, anchor="e"` with exact **26-character** formatting (`  0.0 Hz ( --.- ms ± --.-)` / `{hz:5.1f} Hz ({ms:5.1f} ms ±{jit:5.1f})`, clamped to `999.9`). Verified **0 px** horizontal shift across idle, single, double, and triple digits.
  - Locked badge widths (`GYRO`: 11, `STEER`: 10, `TP`: 13, `NET`: 7) so status text updates never shift adjacent widgets.
- **Version Bump (`v4.1.7`):** PC `4.1.7` and Android `versionCode=246` / `4.1.7-fastroller` kept in sync so no spurious version-mismatch banner appears.
- **Release artifacts (`Fastroller/releases/v4.1.7/` & root):**
  - `Fastroller.exe` (`15,725,660` bytes, SHA-256 `008E63E15F90F362FF7EFE35AFC90EDBC94F6FB5E79284F0141BD4DA6A9484DE`)
  - `Fastroller-Setup.exe` (`22,112,474` bytes, SHA-256 `047FFD71BCC76667F4AC058AF1476F38067D8B4617CAFB9E2708AFC704FDF9A6`)
  - `Fastroller.apk` (`988,837` bytes, SHA-256 `F196F63285860418DCAEA6653E58E9FF24A65432E21F02B491CB0C8C7C3AF7E7`, `versionCode=246`, `4.1.7-fastroller`)

## 2g. Show Version Mismatch Warning on Phone Too (v4.1.6)

- **Android (`Connection.java`, `ConnectionCallbacks.java`, `BGService.java`, `Buttons.java`):**
  - Advertises **`<WARN>`** capability tag in the initial handshake line (zero risk to older phones).
  - Handles **`DCMD cmd=5` (`CMD_VERSION_WARN`)** over TCP (`severity` 1B + UTF-8 `len` 2B + message bytes) and broadcasts `ALERT_VERSION_WARN` to `Buttons.java`.
  - Displays a clean non-blocking **`AlertDialog`** (**"Version Mismatch"** / **"Incompatible Version"**) with **`OK`** and a 1-tap **`Check Updates`** button (runs `AppUpdater.check()` directly!).
- **PC (`fastroller_pc.py`):**
  - Added `CMD_VERSION_WARN = 5`, `VERSION_WARN_HEAD`, and `pack_version_warn()`.
  - Sends `CMD_VERSION_WARN` **only** when the phone advertises `<WARN>` and there is a version/protocol mismatch (sent right before `<STOP>` on breaking `PROTO` mismatch, or right after handshake on minor mismatch).
- **Version Bump (`v4.1.6`):** Android `versionCode=245` / `4.1.6-fastroller`, PC `4.1.6`.
- **Release artifacts (`Fastroller/releases/v4.1.6/` & root):**
  - `Fastroller.apk` (`988,837` bytes, SHA-256 `2CA44A197395601EB3BD384BC2A9C2E2592ED1BE10F323C072D059E0B469684F`, `versionCode=245`, `4.1.6-fastroller`)
  - `Fastroller.exe` (`15,726,203` bytes, SHA-256 `D4F625BD9985DF14DCCFF91841AD6F03E76BA11F92667A175802E5AA5D8E8FDA`)
  - `Fastroller-Setup.exe` (`22,112,011` bytes, SHA-256 `3E5F37F6E34255746E653EA36D252DF786AED99C3E8A84EDBC2480AEC72B9696`)

## 2f. Handshake Version & Protocol Mismatch Check (v4.1.5)

- **Android (`Connection.java`):** Appends `<APPVER=...><PROTO=1>` once to the initial TCP handshake line (zero ongoing latency overhead).
- **PC (`fastroller_pc.py`):**
  - Single-source `APP_VERSION = "4.1.5"` and `PROTOCOL_VERSION = 1` (imported by `fastroller_gui.py`).
  - Added `parse_version_tags()` and `evaluate_version_match()`:
    - **Same `PROTO`, different app version (or legacy phone with no tag):** Connects normally and surfaces a gentle non-blocking notice telling the user which side is older.
    - **Different `PROTO` (breaking wire-format change):** Sends `<STOP>`, closes the socket cleanly, and alerts the user which side needs updating.
- **PC UI (`fastroller_gui.py`):** Added a sleek dynamic version-mismatch banner directly above the live stats bar (hidden when matched/disconnected; amber warning on minor mismatch, red alert + popup on `PROTO` mismatch, with a **Check Updates** button).
- **Version Bump (`v4.1.5`):** Android `versionCode=244` / `4.1.5-fastroller`, PC `4.1.5`.
- **Release artifacts (`Fastroller/releases/v4.1.5/` & root):**
  - `Fastroller.apk` (`988,837` bytes, SHA-256 `2316D4CBE4D39DF4A00327026182C32C0F954BA38ADD389A1E3402C1E2C903AF`, `versionCode=244`, `4.1.5-fastroller`)
  - `Fastroller.exe` (`15,725,671` bytes, SHA-256 `3A1288EC5B13141F4810ED683805BCC081F5D68B160173DE021490C705262410`)
  - `Fastroller-Setup.exe` (`22,111,950` bytes, SHA-256 `AA352D44FC8917F5CA5DE5ED0C4418664036B4441A545A0EE689AE3701842BA5`)

## 2e. Fix Android "Install Unknown Apps" Loop (v4.1.4)

- **Fixed infinite "Allow App Installs" loop on Android 15 / Xiaomi HyperOS (`AppUpdater.java`):**
  - Confirmed via ADB that `REQUEST_INSTALL_PACKAGES: allow` was already granted on the device, yet `PackageManager.canRequestPackageInstalls()` returned `false` with `targetSdkVersion=25` (checking `Settings.Global.install_non_market_apps`, which is `null` on Android 15).
  - Removed the blocking pre-flight `canRequestPackageInstalls()` gate and now launches Android's native Package Installer `Intent(ACTION_VIEW)` directly (without `FLAG_ACTIVITY_NEW_TASK`), falling back to an "Open Settings" dialog only on `SecurityException`.
- **Enhanced `UpdateFileProvider.query()` (`UpdateFileProvider.java`):** Returns a `MatrixCursor` with `OpenableColumns.DISPLAY_NAME` and `OpenableColumns.SIZE` so Android 15 / HyperOS package installers read APK metadata cleanly.
- **Version Bump (`v4.1.4`):** Bumped Android `versionCode=243` / `versionName="4.1.4-fastroller"` and PC `APP_VERSION` / `Fastroller-Setup.iss` to **`4.1.4`**.
- **Release artifacts (`Fastroller/releases/v4.1.4/` & root):**
  - `Fastroller.apk` (`988,837` bytes, SHA-256 `CB5F1B39A1DAED165E0C31BC7C17B19AEB1046A6DA30165B126C812EFB0AA146`, `versionCode=243`, `4.1.4-fastroller`)
  - `Fastroller.exe` (`15,722,944` bytes, SHA-256 `CCDF07D541C65BD9C14EED351D849F75241E4D56D5F5FDF290C71E8B2E3419B0`)
  - `Fastroller-Setup.exe` (`22,108,796` bytes, SHA-256 `37CEC96F46337B2CBF9704C3A196EC7E67B992882D34A6AE2785EAC14E8CA58D`)

## 2d. Fix PyInstaller `_MEIPASS2` DLL Error on Auto-Update Relaunch (v4.1.3)

- **Fixed `Failed to load Python DLL '...\_MEI...\python315.dll'` after silent auto-update (`fastroller_gui.py`):**
  - Previously, the detached updater `.bat` inherited the exiting PyInstaller `--onefile` process's `_MEIPASS2` / `_PYI_*` environment variables, so the newly installed `Fastroller.exe` tried to load `python315.dll` from the parent's deleted `_MEI*` temp directory.
  - `_launch_updater_and_exit()` now strips `_MEIPASS2`, all `_PYI_*` env vars, and `sys._MEIPASS` from `PATH`, sets `PYINSTALLER_RESET_ENVIRONMENT=1` both in `Popen(..., env=clean_env, cwd=exe_dir)` and inside the `.bat` script, and launches `start "" /D "<exe_dir>" "<exe_path>"` after a 2-second wait (`ping 127.0.0.1 -n 3 >nul`).
- **Verified live:** Launching `Fastroller.exe v4.1.3` through the exact batch script with poisoned `_MEIPASS2` / `_PYI_APPLICATION_HOME_DIR` / `_PYI_PARENT_PROCESS_LEVEL` opened the full GUI cleanly and self-deleted the `.bat`.
- **PC Version Bump (`v4.1.3`):** Bumped `APP_VERSION` and `Fastroller-Setup.iss` to **`4.1.3`**.
- **Release artifacts (`Fastroller/releases/v4.1.3/` & root):**
  - `Fastroller.exe` (`15,721,856` bytes, SHA-256 `28B5F5B2ABAD8BF52D0651A70FD658DE66256BEDB118F8A157D2B6CA16C714D9`)
  - `Fastroller-Setup.exe` (`22,107,649` bytes, SHA-256 `399DEE3EEFBE65F4C1EB2BC89D2311F707E7CBCD40B58D510583FC1FD4F3E8B4`)
  - `Fastroller.apk` (unchanged `v4.1.2`, `988,837` bytes, SHA-256 `80F2D4B9B8A75BAD795DD440343263D4CB40908586326DDC5C89CA34966EF85E`)

## 2c. Show Current Version Near Updates Button (v4.1.2)

- **PC UI (`fastroller_gui.py`):** Added a subtle **`v4.1.2`** label directly next to the top-bar **`Updates`** button (`[Updates] v4.1.2`) so the running version is always visible when checking or testing updates.
- **Android UI (`SettingsMenu.java`):** Updated **Settings → Updates → Check for updates now** summary to dynamically display **`Current: v4.1.2-fastroller · Download & install latest APK`**.
- **Version Bump (`v4.1.2`):** Bumped PC `APP_VERSION` / `Fastroller-Setup.iss` to **`4.1.2`** and Android `versionCode=242` / `versionName="4.1.2-fastroller"`. *(Installed `Fastroller.exe` left untouched per user request so auto-update can be tested live.)*
- **Release artifacts (`Fastroller/releases/v4.1.2/` & root):**
  - `Fastroller.exe` (`15,721,346` bytes, SHA-256 `53CC5FB8FA02A1098592CAAD836C81173E9C6CD0ABDB7C0F6AA5589532BB4485`)
  - `Fastroller-Setup.exe` (`22,108,252` bytes, SHA-256 `63931DAA559F4F9E698A17C08B2F6F01D3F9A207F5C488C277B58097BB90FCD2`)
  - `Fastroller.apk` (`988,837` bytes, SHA-256 `80F2D4B9B8A75BAD795DD440343263D4CB40908586326DDC5C89CA34966EF85E`, `versionCode=242`, `4.1.2-fastroller`)

## 2b. Fix PC Auto-Updater Quoting Bug (v4.1.1)

- **Fixed `Windows cannot find '\\'` during silent PC auto-update (`fastroller_gui.py`):**
  - Previously, `_launch_updater_and_exit()` passed a quoted `cmd` string to `subprocess.Popen(["cmd.exe", "/c", cmd])`, causing Python's `list2cmdline()` to escape internal quotes as `\"` so `cmd.exe` tried to execute `\\`.
  - Now writes a clean temporary batch script (`%TEMP%\fastroller_apply_update.bat`) using `ping 127.0.0.1 -n 2 >nul`, `start /wait "" "<setup>" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER`, `start "" "<exe>"`, and `del "%~f0"`, then launches `cmd.exe /c <bat_path>`.
- **PC Version Bump (`v4.1.1`):** Bumped `APP_VERSION` and `Fastroller-Setup.iss` to **`4.1.1`**. *(Note: left installed `C:\Users\hirth\AppData\Local\Programs\Fastroller\Fastroller.exe` untouched at `v4.0.0` per user request.)*
- **Release artifacts (`Fastroller/releases/v4.1.1/` & root):**
  - `Fastroller.exe` (`15,721,282` bytes, SHA-256 `637A4E577CCD2BBC1AFC68DFA4EBE1CFEA6EB333B6EC1F04B3599FC65C4950B6`)
  - `Fastroller-Setup.exe` (`22,107,754` bytes, SHA-256 `BA89D9699258EE802BDD9F5C46AA2286BC1AE5785BD37A77427F438FA43F1A19`)
  - `Fastroller.apk` (unchanged `v4.1.0`, `988,837` bytes, SHA-256 `70F7C879345D1EAAB8B3663A3ED2590817C54DF5221AB63BB3FE73FE9ADC32B5`)

## 2a. Standalone Android In-App GitHub Auto-Updater (No ADB Needed) (v4.1.0)

- **Android In-App Auto-Updater (`AppUpdater.java` & `UpdateFileProvider.java`):**
  - Checks `https://api.github.com/repos/HirthickDiyanV/Fastroller/releases/latest` directly from the phone over Wi-Fi or mobile data (**zero ADB dependency!**).
  - Zero-dependency `UpdateFileProvider` (`content://uk.digitalsquid.fastroller.updates/Fastroller-update.apk`) shares the downloaded APK safely on **Android 7.0 – 15** without `FileUriExposedException` or AndroidX bloat.
  - Verifies **GitHub's SHA-256 `digest`** while streaming to cache, deletes on mismatch, handles Android 8+ **`REQUEST_INSTALL_PACKAGES`** permission cleanly, and launches Android's native package installer.
  - **Settings → Updates:** Added **`Auto-check for updates`** toggle (default ON, checked once per launch in `DroidPad.onCreate`) and **`Check for updates now`** manual button. Also dynamically updates the `About Fastroller` version summary.
- **PC Version Bump (`v4.1.0`):** Bumped `APP_VERSION` and `Fastroller-Setup.iss` to **`4.1.0`**. *(Note: left `C:\Users\hirth\AppData\Local\Programs\Fastroller\Fastroller.exe` untouched at `v4.0.0` per user request so the live PC auto-updater can be tested!)*
- **Release artifacts (`Fastroller/releases/v4.1.0/` & root):**
  - `Fastroller.apk` (`988,837` bytes, SHA-256 `70F7C879345D1EAAB8B3663A3ED2590817C54DF5221AB63BB3FE73FE9ADC32B5`, `uk.digitalsquid.fastroller`, `versionCode=241`, `4.1.0-fastroller`)
  - `Fastroller.exe` (`15,720,570` bytes, SHA-256 `26363C3B7C99E0081B10C4DEAC03420A916C04CA83A77B1B65971F26AAC3049A`)
  - `Fastroller-Setup.exe` (`22,106,441` bytes, SHA-256 `94C7A23C58E40538917C94263F680FCF11BFB1942E7CFED9C0713698A4C37696`)

## 2. GitHub Auto-Updater With Toggle & SHA-256 Verification (v4.0.0)

- **Zero-Dependency GitHub Auto-Updater (`fastroller_gui.py`):**
  - Single-source `APP_VERSION = "4.0.0"` constant used in UI & semver comparison.
  - Checks `https://api.github.com/repos/HirthickDiyanV/Fastroller/releases/latest` in a non-blocking background thread `2.5s` after launch when **`Auto-update`** is enabled (default ON, persisted in `settings.json` as `"auto_update"`).
  - Downloads `Fastroller-Setup.exe`, **verifies GitHub's SHA-256 `digest`** (deletes immediately on mismatch), and prompts to silently install (`/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER`) and automatically relaunch the updated `Fastroller.exe`.
  - Fails silently when offline on startup; turning **`Auto-update`** OFF disables all startup network requests.
  - Added **`Auto-update`** checkbox and **`Updates`** manual check button right in the header bar.
- **Release artifacts (`Fastroller/releases/v4.0.0/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.exe` (`15,721,110` bytes, SHA-256 `7768264A52A9FFCAE3799A23A08B4F71BDB8ECCAD44D8932169B7459E22B393D`)
  - `Fastroller-Setup.exe` (`22,103,085` bytes, SHA-256 `3CA8C49499B0B7A7E05BDC4AE1B169127F5588FCE321461BBD73EA1B89F270E8`)
  - `Fastroller.apk` (unchanged from `v3.9.1`, `984,741` bytes, SHA-256 `B6805B6D0CDCDDEB1E5A8C7355F23589BEFA23AABDBCD8A1ACBE96881EBA2864`)

## 1i. Draggable & Smart Auto-Docking Settings Panel (v3.9.1)

- **Android Layout Editor (`LayoutEditorActivity.java`):**
  - Made the floating button/slider/toggle settings panel **smoothly draggable** by its header bar (`Drag bar to move`, raw-coordinate delta clamped safely inside screen bounds, `minSdk 7` safe via `FrameLayout.LayoutParams`).
  - Added **smart auto-docking**: tapping a control on the left side opens the settings panel on the **right**, and tapping a control on the right opens it on the **left**, so it stays clear of the element you're editing right from the start!
- **Release artifacts (`Fastroller/releases/v3.9.1/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.apk` (`984,741` bytes, SHA-256 `B6805B6D0CDCDDEB1E5A8C7355F23589BEFA23AABDBCD8A1ACBE96881EBA2864`, `uk.digitalsquid.fastroller`, `versionCode=240`, `3.9.1-fastroller`)
  - `Fastroller-Setup.exe` (`22,096,530` bytes, SHA-256 `C495A2E189C9E291E7B8505BA818BC5F9490F94AE91E8D3BF91A352924E715D4`)
  - `Fastroller.exe` (unchanged from `v3.9.0`, `15,715,593` bytes, SHA-256 `6CAD569170611DFB2B8CA9291DBBC55D212E81F1B864A2559AC3BC1C898AD671`)

## 1h. Editor Pedal Preview, Customizable Top Rest Space & Below-Screen Drag (v3.9.0)

- **Customizable Empty Top Space (`topHoldPct`, `0–45%`, default `16%`):**
  - Added per-pedal `topHoldPct` across `Slider.java`, `JsonDecoder.java`, Android `LayoutEditorActivity.java`, and PC `fastroller_gui.py`.
  - Both the **Android & PC Custom Layout Makers** now render pedal tracks **1-to-1 with live mode** (shortened track + clean empty resting space above `100%`).
  - Edit **`Top Space %`** (Android) / **`Top Rest Space % (above 100%)`** (PC) directly inside any pedal/slider's settings dialog — live preview updates immediately and persists in layout JSON.
- **Drag Controls Below Screen Edge (Android & PC):**
  - Relaxed vertical clamping (`y` up to `0.88`, `height` up to `1.50`) so you can slide the unused lower end of tall pedals cleanly below the bottom edge of the screen while keeping the top grip & settings gear icon reachable!
- **Release artifacts (`Fastroller/releases/v3.9.0/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.apk` (`984,741` bytes, SHA-256 `D5420F8A662ABB3D4CD49A2AD7CEDD07C4D729C1592FA8FD46BBE2AFD332DD77`, `uk.digitalsquid.fastroller`, `versionCode=239`, `3.9.0-fastroller`)
  - `Fastroller.exe` (`15,715,593` bytes, SHA-256 `6CAD569170611DFB2B8CA9291DBBC55D212E81F1B864A2559AC3BC1C898AD671`)
  - `Fastroller-Setup.exe` (`22,095,573` bytes, SHA-256 `AE7348129DBC10E9D355A791402E21AF9CBC24E96F542D7841AA8F506E1A1B52`)

## 1g. Minimalist Pedal Track With Clean Empty Top Rest Space (v3.8.1)

- **Pedal Visual Polish (`Slider.java`):** Removed the `MAX` / `100%` text label and horizontal threshold line. The visible slider track now simply ends early inside the broader pedal rectangle, leaving clean empty thumb-resting space above `100%` (vertical) / past `100%` (horizontal) while keeping pointer capture and the `16%` top hold / `6%` bottom rest zones active.
- **Release artifacts (`Fastroller/releases/v3.8.1/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.apk` (`984,741` bytes, SHA-256 `F955A49F2CD025531C6353CDE2A2AFF564E1BAC8CC0FF3456CEDC5667AE36B55`, `uk.digitalsquid.fastroller`, `versionCode=238`, `3.8.1-fastroller`)
  - `Fastroller-Setup.exe` (`22,094,003` bytes, SHA-256 `D00416300D0263F289B080FD41F6407F79B06A6FE6BB8E4BB74C0171DF5BD203`)
  - `Fastroller.exe` (unchanged from `v3.7.3`, `15,713,955` bytes, SHA-256 `4786CFC1B56D1F0E4A7DCACBFEEFA195D880DEEB09C3387DF40D3AB70DF78F23`)

## 1f. Pedal 100% Top Hold Cushion & Pointer Capture (v3.8.0)

- **Pedal Comfort Zones (`Slider.java`):**
  - Added a **top `16%` full-throttle hold zone** (`PEDAL_TOP_HOLD = 0.16f`) so resting your thumb comfortably below the screen edge locks cleanly at **`100%` (`MAX`)** instead of getting stuck at `98%`.
  - Added a **bottom `6%` rest zone** (`PEDAL_BOTTOM_DEAD = 0.06f`) for clean `0%` off-throttle/brake rest.
  - Middle **`78%`** gives smooth full-resolution `0% → 100%` modulation.
  - Draws a crisp **`MAX` / `100%` threshold marker line** and lights up the entire top hold cushion when locked at `100%` (works for both vertical `Y` and horizontal `X` pedals).
- **Multi-Touch Pedal Pointer Capture (`ButtonView.java`):**
  - Tracks each active pedal by `pointerId` so sliding past the top edge or slightly outside the pedal box **keeps `100%` throttle locked** until you lift your thumb — and still snaps instantaneously back to `0%` on release or cancel.
- **Release artifacts (`Fastroller/releases/v3.8.0/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.apk` (`984,741` bytes, SHA-256 `A1515BCC4B1723B4DDEAA8DFD2D2C191683769D1CC58533115BDFCBB7FE95EC1`, `uk.digitalsquid.fastroller`, `versionCode=237`, `3.8.0-fastroller`)
  - `Fastroller-Setup.exe` (`22,094,645` bytes, SHA-256 `4BF5F5E00DE34794FD1E20AE78323F7D60158FFAB7631B3540D8DB73F590F6BB`)
  - `Fastroller.exe` (unchanged from `v3.7.3`, `15,713,955` bytes, SHA-256 `4786CFC1B56D1F0E4A7DCACBFEEFA195D880DEEB09C3387DF40D3AB70DF78F23`)

## 1e. Single-Instance Guard & Focus Existing Window (v3.7.3)

- **Single-Instance Mutex + IPC Wakeup (`fastroller_gui.py`):**
  - Uses a named Windows mutex (`Local\FastrollerPC_SingleInstance` via `WinDLL("kernel32", use_last_error=True)`) so only one **Fastroller PC** instance can run per user session.
  - Launching `Fastroller.exe` again while already running (visible or hidden in the system tray) sends `WM_SHOW_EXISTING` to the existing instance (`FastrollerPC_TrayIPC`) to restore and bring it straight to the front, then exits cleanly (no duplicate tray icon or port `3141` conflict). Passing `--tray` on a duplicate launch exits silently.
- **Release artifacts (`Fastroller/releases/v3.7.3/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.exe` (`15,713,955` bytes, SHA-256 `4786CFC1B56D1F0E4A7DCACBFEEFA195D880DEEB09C3387DF40D3AB70DF78F23`)
  - `Fastroller-Setup.exe` (`22,094,774` bytes, SHA-256 `B30B1E4982DA275FC2EDFA57D42A14CAF01A916565DF8D6B8252C75044425B70`)
  - `Fastroller.apk` (unchanged from `v3.7.0`, `984,741` bytes, SHA-256 `0C08A9B1F1729521A3880C89F152F13A8FB9C83D3D317EB44F8189DA7600D87D`)

## 1d. WinGet-Ready Silent Installer & GPL-3.0 Root License (v3.7.2)

- **Silent Installer Fixes (`Fastroller-Setup.iss`):**
  - Added `skipifsilent` on the bundled `ViGEmBusSetup_x64.msi` `[Run]` step so WinGet installs `ViGEm.ViGEmBus` cleanly via package dependency without triggering a blocking UAC dialog during silent sandbox validation (interactive double-click installs still install the bundled MSI automatically).
  - Added `PrepareToInstall` hook calling `adb.exe kill-server` and stopping `Fastroller.exe`/`adb.exe` before copying files (fixed silent upgrade **Exit Code 5** caused by background `adb.exe` locking files).
  - Tested real-world silent upgrade: **`/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER` → Exit Code `0` in `5.5s`!**
- **Repo root `LICENSE`:** Added GPL-3.0 license file at repository root so GitHub & WinGet display `GPL-3.0`.
- **WinGet manifests (`HirthickDiyanV.Fastroller` `3.7.2`, schema `1.9.0`):** Validated cleanly with `winget validate` (includes `Dependencies: ViGEm.ViGEmBus`).
- **Release artifacts (`Fastroller/releases/v3.7.2/` & root):**
  - `Fastroller-Setup.exe` (`22,093,034` bytes, SHA-256 `08DF437FB0E9ED0E906DE26D17E760EC1F5E48CB3BA9C2D87E2ACA1F357B59D6`)
  - `Fastroller.exe` (unchanged from `v3.7.1`, `15,712,444` bytes, SHA-256 `7534D05A9B0E9A5069E688835708EAD02CBC138536AA05CF3C248261E5AA57B5`)
  - `Fastroller.apk` (unchanged from `v3.7.0`, `984,741` bytes, SHA-256 `0C08A9B1F1729521A3880C89F152F13A8FB9C83D3D317EB44F8189DA7600D87D`)

## 1c. Contextual UDP/TCP Selector (Wi-Fi Only) (v3.7.1)

- **UI Polish (`fastroller_gui.py`):** Show **`Proto: [UDP ▼]`** **only** when **Wi-Fi IP** is selected (completely hidden on **USB (ADB)**), and display the live badge cleanly as **`USB`** / **`USB: --`** on USB instead of `TCP (USB)`.
- **Release artifacts (`Fastroller/releases/v3.7.1/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.exe` (`15,712,444` bytes, SHA-256 `7534D05A9B0E9A5069E688835708EAD02CBC138536AA05CF3C248261E5AA57B5`)
  - `Fastroller-Setup.exe` (`22,092,816` bytes, SHA-256 `5D1A3F4E4FF424FC50CA3203745EDFD64F9C24917F4B4C28D6C2C1E5E291D0A9`)
  - `Fastroller.apk` (unchanged from `v3.7.0`, `984,741` bytes, SHA-256 `0C08A9B1F1729521A3880C89F152F13A8FB9C83D3D317EB44F8189DA7600D87D`)

## 1b. Ultra-Low-Latency Engine & UDP/TCP Transport (Default UDP) (v3.7.0)

- **Default `UDP` Transport + `TCP` Switch (`Connection.java`, `BinarySerialiser.java`, `fastroller_pc.py`, `fastroller_gui.py`):**
  - **Firewall-friendly UDP pinhole handshake:** Phone binds `DatagramSocket(port)` (same port `3141`), PC sends `b"HI"` over UDP after `<BINARY><UDP>` → phone replies `b"OK"` and streams fixed-size binary `DPAD` frames over pure UDP (zero head-of-line blocking on Wi-Fi!). TCP stays open solely for `<STOP>`, rumble, F1 25 telemetry, and haptic config.
  - **Wrap-safe stale-packet drop:** Writes a `uint32` sequence number in `DPAD` header reserved bytes `40..43` so late/out-of-order Wi-Fi datagrams are discarded immediately.
  - **USB (ADB) auto-compatibility:** Because `adb forward` is TCP-only, connecting over USB automatically uses ultra-low-latency TCP (`TCP (USB)` badge), while Wi-Fi defaults to **`UDP`**.
  - Added **`Proto: [UDP ▼]`** dropdown (`UDP` / `TCP`, persisted per slot in `settings.json`), live transport badge (**`UDP`** / **`TCP (USB)`** / **`TCP`**), and live inter-arrival jitter readout (**`±X.X ms`**).
- **Quick Wins (Zero Stutter + Faster Response):**
  - **Android:** Lowered immediate touch/button send floor `minIntervalNs` from `4 ms` → **`1 ms`**, raised connection thread to **`THREAD_PRIORITY_URGENT_DISPLAY`**, set **`IPTOS_LOWDELAY` (`0x10`)** on both TCP & UDP sockets, and reused a single **`AnalogueData`** instance (zero per-frame GC allocation).
  - **PC / Windows:** Enabled **`winmm.timeBeginPeriod(1)`** (`1 ms` Windows scheduler tick vs. default `15.6 ms`) + **`ABOVE_NORMAL_PRIORITY_CLASS`**, set **`IPTOS_LOWDELAY` (`0x10`)**, throttled GUI `on_state()` updates to `60 Hz`, and skipped `on_state()` completely while hidden in the system tray.
- **Release artifacts (`Fastroller/releases/v3.7.0/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.apk` (`984,741` bytes, SHA-256 `0C08A9B1F1729521A3880C89F152F13A8FB9C83D3D317EB44F8189DA7600D87D`, `uk.digitalsquid.fastroller`, `versionCode=236`, `3.7.0-fastroller`)
  - `Fastroller.exe` (`15,712,141` bytes, SHA-256 `4F7F6683D3E08660AEAAE93BAE5C27A72402A0E7D0A88864673824A1E0369571`)
  - `Fastroller-Setup.exe` (`22,092,607` bytes, SHA-256 `41667CB34E059F76272452BD7D98503C203224DFC0830C30F36CD16BFC5056F4`)

## 1a. Background Mode & Native Windows System Tray (v3.6.0)

- **Zero-dependency Win32 System Tray (`WinSystemTray` in `fastroller_gui.py`):**
  - Built using pure `ctypes` + `shell32.Shell_NotifyIconW` (64-bit safe `argtypes`/`restype`, no `pystray`/`PIL` bloat) with `fastroller.ico`.
  - Automatically restores the tray icon if Windows Explorer restarts (`WM_TASKBARCREATED`) and deletes it cleanly on Exit (`NIM_DELETE`).
  - **Left-click / double-click** restores Fastroller to the front; **right-click** opens a native menu (**Open Fastroller**, **Re-center Pointer / Wheel**, **Slideshow Laser** checkmark toggle, **Exit Fastroller**).
- **Top-bar Controls & `--tray` Flag (`fastroller_gui.py`):**
  - Added **`Run in background`** checkbox (default ON, persisted in `settings.json` as `minimize_to_tray`) and **`Hide to Tray`** button right in the header banner.
  - Clicking **`X`** hides Fastroller to the tray instead of killing active controllers, F1 25 telemetry, rumble, or the Slideshow Laser Pointer overlay (shows a one-time balloon hint).
  - Pauses canvas redraws while hidden in the tray (`150 ms` idle poll) for near-0% background CPU usage.
  - Added **`--tray`** / **`--minimized`** CLI flag for starting directly in the system tray (great for Windows Startup shortcuts).
- **Release artifacts (`Fastroller/releases/v3.6.0/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.exe` (`15,707,815` bytes, SHA-256 `0D8CF00BA00501D34284C731A07AF1C1B4D32F71EEF02D98C08F93F9C607C652`)
  - `Fastroller-Setup.exe` (`22,085,722` bytes, SHA-256 `A0B62495A177B37A528AAD68B98E3E5652ACE33DCE3C7FDD15167A6C0A764945`)
  - `Fastroller.apk` (unchanged from `v3.5.0`, `980,645` bytes, SHA-256 `B5D23D5A49D734F028FC3DAE9FACB03D9E808782069897C64648CC7DB7E95BB9`)

## 0z. Visible Slideshow Laser Pointer Card (v3.5.2)

- **UI Layout Fix (`fastroller_gui.py`):** Moved the **Slideshow Laser Pointer** controls out from the bottom of the left column (where it was clipped below `Off-Track Buzz %` at default window height) into a compact dedicated 2-row card directly beneath the Xbox 360 visualizer (`y = 536..624` in the default `1120×740` window, above F1 25 Telemetry) so **Enable**, **Color**, **Also move cursor**, **Preview Laser**, **Laser Radius (px)**, and **Pointer Stability %** are always 100% visible without scrolling.
- **Release artifacts (`Fastroller/releases/v3.5.2/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.exe` (`15,671,514` bytes, SHA-256 `489FED062A8A5DE7E946B89F9C27E67E4A74DB524F146611ED267E0404CF3903`)
  - `Fastroller-Setup.exe` (`22,049,650` bytes, SHA-256 `082B5087395B39C0DE5F29743DC7C5C60ADBA573B16665E46720995EE0C9F01B`)
  - `Fastroller.apk` (unchanged from `v3.5.0`, `980,645` bytes, SHA-256 `B5D23D5A49D734F028FC3DAE9FACB03D9E808782069897C64648CC7DB7E95BB9`)

## 0y. Sleek Laser Radius & Adaptive Anti-Jitter Filter (v3.5.1)

- **Customizable Laser Radius (`fastroller_gui.py`):**
  - Replaced oversized `Laser Size (14–48 px, default 24)` (which drew a `~48 px` diameter dot) with **`Laser Radius (px)` (`4–30 px`, default `8 px`)** — tight outer halo (`radius`), bright ring (`0.58 × radius`), inner halo (`0.36 × radius`), and hot white core (`0.22 × radius`).
- **1-Euro Adaptive Anti-Jitter Filter (`fastroller_pc.py` & `fastroller_gui.py`):**
  - Added shared `smooth_pointer_step()` helper used by **both** `Mouse by pointing` (`MODE_ABSMOUSE`) and `Slideshow + Laser` (`MODE_SLIDE`).
  - Combines a smooth micro-deadband (completely kills hand tremor while pointing still — 0 px jitter!) with speed-adaptive alpha ramping (instant, snappy tracking on deliberate sweeps).
  - Exposed **`Pointer Stability %` (`0–100%`, default `65%`)** slider in the Controls tab; persisted per slot in `settings.json` (`laser_radius`, `pointer_stability`).
- **Release artifacts (`Fastroller/releases/v3.5.1/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.exe` (`15,670,887` bytes, SHA-256 `25C9B6E6E035501092D8720CFE49F33D5B307D36912C63514ECD2350EE559F25`)
  - `Fastroller-Setup.exe` (`22,047,360` bytes, SHA-256 `21573FAE05278B831900673C50A3487BBE2015B2D06FD20F5CC5EF2E90BC8AA6`)
  - `Fastroller.apk` (unchanged from `v3.5.0`, `980,645` bytes, SHA-256 `B5D23D5A49D734F028FC3DAE9FACB03D9E808782069897C64648CC7DB7E95BB9`)

## 0x. Slideshow Laser Pointer (Click-Through Overlay + Landscape Remote) (v3.5.0)

- **Android (`Fastroller/fastroller-android`, `versionCode=235`, `3.5.0-fastroller`):**
  - `BGService.java`: Enabled `TYPE_GYROSCOPE` in `LAYOUTS_SLIDE` mode so Slideshow streams live `(gx, gy, gz, gzn)` values.
  - `App.java` & `res/values/layoutnames.xml`: Added **`Slideshow + Laser`** (landscape `6×4` remote) alongside classic `Slideshow presenter`. Button indices `0..7` match classic 1-to-1; adds **`LASER`** hold button (`b[8]`), **`Lock`** hands-free toggle (`b[9]`), and **`Center`** reset button (`b[10]`). Because it matches **Mouse by pointing**'s landscape orientation, it reuses your exact `v3.4.1` calibration with zero recalibration.
- **PC (`Fastroller/fastroller-pc`, `v3.5.0`):**
  - `fastroller_pc.py`: Added `laser_enabled`, `laser_color`, `laser_size`, `laser_moves_cursor`, `laser_active`, `laser_abs_x/y` on `LiveConfig`. Updated `MODE_SLIDE` to keep live gyro values updated (so **`Calibrate Pointer`** works inside Slideshow too), handle `Center` / `Re-center`, compute smoothed laser coordinates via `map_pointer_to_abs()` while `LASER` or `Lock` is active, optionally move the Windows cursor, and force `laser_active = False` on release or disconnect.
  - `fastroller_gui.py`: Added **`LaserPointerOverlay`** — a borderless, topmost, click-through, no-activate Win32 overlay (`WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE`) rendering a glowing laser dot (outer halo + vibrant ring + bright inner glow + hot white core) over PowerPoint, Google Slides, PDFs, browsers, and screen shares. Includes **Color** (`Red` / `Green` / `Cyan` / `Yellow`), **Size (`14–48 px`)**, **Also move cursor** toggle, and **Preview** button in the Controls tab; all persisted per slot in `settings.json`.
  - Updated `Help & Guides`, `About Fastroller`, and `Fastroller-Setup.iss` to **`v3.5.0`**.
- **Release artifacts (`Fastroller/releases/v3.5.0/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.apk` (`980,645` bytes, SHA-256 `B5D23D5A49D734F028FC3DAE9FACB03D9E808782069897C64648CC7DB7E95BB9`, `uk.digitalsquid.fastroller`, `versionCode=235`, `3.5.0-fastroller`)
  - `Fastroller.exe` (`15,669,872` bytes, SHA-256 `0E4E1C3E9B6997893EE5E86A419F742A0CD2F920B4C297188A150DD1AEC95C93`)
  - `Fastroller-Setup.exe` (`22,046,936` bytes, SHA-256 `D5ED077C03D37BAA572A285DE75AF1584FFC4D60198D44EB72898ED63540BB43`)

## 0w. Orthogonal Gyro-Vector Pointer Calibration (v3.4.1)

- **Root cause fixed (`fastroller_pc.py` & `fastroller_gui.py`):** In landscape (`ROTATION_90`), `BGService.java` remaps `accelerometer.set(ey, -ex, ez)`, so `raw_pitch` derived from `ay` measured roll instead of vertical tilt (only `2.3°` span vs. `22.6°` yaw span in real calibration data), causing inverted/erratic vertical cursor motion.
- **2-Corner Orthogonal Gyro-Vector Projection (`fastroller_pc.py`):**
  - Added `raw_gx` and `raw_gy` to `FrameData` (populated directly from `DPAD` header `gx, gy`) and `pointer_gx_tl/gy_tl/gx_br/gy_br` + live `pointer_live_gx/gy` to `LiveConfig`.
  - Upgraded `map_pointer_to_abs(yaw, gx, gy, cfg, yaw_offset, gx_offset, gy_offset)` to project `(gx, gy)` onto the calibrated `Top-Left → Bottom-Right` vector (`dot(p - p_tl, d) / |d|²`), making vertical polarity and sensitivity exact in ANY orientation (portrait, landscape, reverse landscape, or angled phone) with zero sign flips.
  - Updated `MODE_ABSMOUSE` recenter (`Reset` / `Re-center`) to zero `(yaw_offset, gx_offset, gy_offset)` together.
- **Enhanced Calibration Wizard (`fastroller_gui.py`):**
  - Persists `pointer_gx_tl/gy_tl/gx_br/gy_br` per `PlayerSlot` in `settings.json` with clean fallback defaults for legacy `v3.4.0` files.
  - Displays live `Yaw / GX / GY` and live `Span from TL: Yaw Δ = X° | Pitch Δ = Y°`, requiring at least `3.4°` (`0.06` rad) span on both axes.
  - Bumped `About Fastroller` and `Fastroller-Setup.iss` to **`v3.4.1`**.
- **Release artifacts (`Fastroller/releases/v3.4.1/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`):**
  - `Fastroller.exe` (`15,661,357` bytes, SHA-256 `C60D9349F5A5585F3EB6D2C97B9B1CD18C31646A2C20FFDCA19D50B83E9ACB19`)
  - `Fastroller-Setup.exe` (`22,037,876` bytes, SHA-256 `2C90F0800203F21BC2B641F12B282965BC70E47DAE5952812918BE9E56DE2C3F`)
  - `Fastroller.apk` (unchanged from `v3.3.3`, `980,645` bytes, SHA-256 `9F6A616875FDE240E1DBDFD1E016568BF0CC0F2D61D5CD784E9CB783397ACC14`)

## 0v. Pointing Mouse Calibration Wizard & Fixed Yaw/Pitch Polarity (v3.4.0)

- **Fixed Left/Right & Up/Down in Pointing Mouse (`MODE_ABSMOUSE`)** (`fastroller_pc.py`):
  - Extracted raw integrated `raw_yaw` (`gzn`) and gimbal-free gravity `raw_pitch` (`atan2(ay, sqrt(ax² + az²))`) straight from the binary `DPAD` header (zero protocol break; APK stays compatible at `v3.3.3`).
  - Default mapping now sends Left→Left, Right→Right, Up→Up, Down→Down with smooth EMA filtering (`alpha=0.35`) and responsive scroll (`1400`).
- **Full-Screen 2-Corner Pointer Calibration Wizard** (`fastroller_gui.py`):
  - Click **`Calibrate Pointer`** next to **`Re-center`** to point at **Top-Left** → **Bottom-Right** corner targets (capture with phone **`Left`** button, **`SPACE`**, **`ENTER`**, or button click).
  - Automatically adapts to **any** screen resolution, aspect ratio, multi-monitor setup, sitting distance, or phone orientation — saved per player slot in `settings.json`.
- **Release artifacts (`Fastroller/releases/v3.4.0/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`)**:
  - `Fastroller.exe` (`15,672,805` bytes, SHA-256 `54EBAD37C2ED8429DEDEB9B5BED5A86E1D7B77CD8C8092F0C1FC5C7950804D66`).
  - `Fastroller-Setup.exe` (`22,049,192` bytes, SHA-256 `3E7CCF5E2CEC67841D3615259FFDE3F10BAC8729FC886839C63F8826E72E398D`).
  - `Fastroller.apk` (unchanged from `v3.3.3`, `980,645` bytes, SHA-256 `9F6A616875FDE240E1DBDFD1E016568BF0CC0F2D61D5CD784E9CB783397ACC14`).

## 0u. Instant `<DS4>` Handshake — Zero Xbox Flash on PS5 Layout (v3.3.3)

- **Android handshake (`Connection.java`)**: sends `<DS4>` in the initial `<MODE>...<SUPPORTSBINARY><DS4>\n` line whenever opening a PlayStation / `TouchPanel` Joystick layout.
- **PC (`fastroller_pc.py`)**: checks `"<DS4>" in mode_line` in `Auto` mode and creates **only** `DS4Output()` from the very first millisecond (no Xbox 360 plug/unplug flash).
- **Release artifacts (`Fastroller/releases/v3.3.3/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`)**:
  - `Fastroller.apk` (`980,645` bytes, SHA-256 `9F6A616875FDE240E1DBDFD1E016568BF0CC0F2D61D5CD784E9CB783397ACC14`) — `versionCode=234`, `3.3.3-fastroller`.
  - `Fastroller.exe` (`15,667,046` bytes, SHA-256 `8E63B68D3715BFB4CA2404AF36C202A691AA01D4A0C964E90580B3AD96A2F1AF`).
  - `Fastroller-Setup.exe` (`22,045,702` bytes, SHA-256 `4A3A9A1F97EA44F9B1B56DC6B93CF1B555F7529F903A37B8C86A4F6B47BED006`).

## 0t. Clean Controller Disconnect on Exit (v3.3.2)

- **Phone Back / Exit Disconnect** (`Buttons.java`, `BGService.java`): exiting a layout screen (`isFinishing()`) now calls `disconnectAndStop()` to immediately close active client/server sockets and stop `BGService` so Fastroller PC unplugs the virtual PS4/Xbox controller right away.
- **PC Window Close Unplug** (`fastroller_gui.py`): `_on_close()` now waits up to `1.5s` for active worker threads to finish `finally:` → `ds4.close()` / `xbox.close()` before calling `self.destroy()`, ensuring ViGEmBus never leaves a zombie controller behind.
- **Release artifacts (`Fastroller/releases/v3.3.2/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`)**:
  - `Fastroller.apk` (`980,645` bytes, SHA-256 `E70F42214D199CA9E1C90FB6623E6D3C744FC9EF4764643853821D4D4E546204`) — `versionCode=233`, `3.3.2-fastroller`.
  - `Fastroller.exe` (`15,666,533` bytes, SHA-256 `280345C8F3AEAAE9F369354116732819B287D9A53BA7DDB209D8641415775004`).
  - `Fastroller-Setup.exe` (`22,043,342` bytes, SHA-256 `5922BE91BD6E1E2B5DA4B818F6952FCB6F6E07F80782399A91A57C41354FD111`).

## 0s. Landscape Trackpad/AbsMouse, Single-Controller DS4 Unplug & Dual PS5/Xbox Labels (v3.3.1)

- **Landscape Trackpad & Pointing Mouse** (`App.java`): `Trackpad` (`8×5` widened grid layout) and `AbsMouse` now open in landscape orientation.
- **Touchpad Moves Windows Mouse Cursor** (`fastroller_pc.py`, `fastroller_gui.py`):
  - Added per-slot **`PS5 Touchpad also moves Windows mouse cursor`** toggle (default ON) using pixel-exact continuous `tp_f1` deltas in both DS4/PS5 and Trackpad (`MODE_MOUSE`) modes.
- **No More Duplicate Xbox + PS5 Controller** (`fastroller_pc.py`):
  - Added explicit `.close()` (`vigem_target_remove` + `vigem_target_free`) on `XboxOutput` and `DS4Output`, eliminating the GC reference cycle that left Xbox plugged in alongside DS4.
- **Dual PlayStation & Xbox Button Labels** (`LayoutEditorActivity.java`, `fastroller_gui.py`):
  - Added PS5 labels alongside Xbox ones (`A / ✕`, `B / ○`, `X / □`, `Y / △`, `LB / L1`, `RB / R1`, `LT / L2`, `RT / R2`, `BACK / CRT`, `START / OPT`, `GUIDE / PS`, `TP_CLICK`) in dropdowns, combo pickers, and the live PC controller visualizer.
- **Release artifacts (`Fastroller/releases/v3.3.1/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`)**:
  - `Fastroller.apk` (`980,645` bytes, SHA-256 `3354A48C07BA6D0DDA977C1BD5C31B1DECD84A8BEBB5E14009F569EA97E43AB3`) — `versionCode=232`, `3.3.1-fastroller`.
  - `Fastroller.exe` (`15,665,938` bytes, SHA-256 `5320197F03E1D8A197E77370BCAF8C187F5E009086A36CE79772F608A0993931`).
  - `Fastroller-Setup.exe` (`22,043,224` bytes, SHA-256 `EA94DF4C109E20022D5FB7B0A5B438D490A850EDAADBD6D1790DFCF25EBDC760`).

## 0r. Native PS4/PS5 DualSense Touchpad (`VDS4Gamepad`) & Fixed Mouse / Trackpad / Slideshow Switching (v3.3.0)

- **Native 2-Finger PlayStation Touchpad (`VDS4Gamepad`)** (`Item.java`, `BinarySerialiser.java`, `TouchPanel.java`, `ButtonView.java`, `Button.java`, `LayoutEditorActivity.java`, `fastroller_pc.py`, `fastroller_gui.py`):
  - `TouchPanel` tracks true **2-finger absolute coordinates (`0..1919 × 0..941`)**, live glowing contact dots, and tap-to-click (`DS4_SPECIAL_BUTTON_TOUCHPAD`).
  - Zero-break binary wire encoding: pixel-exact Finger 1 packed in `Element.data3` (11b X + 10b Y + `f1Down` + `tpClick`); optional Finger 2 emitted as `FLAG_TRACKPAD | FLAG_TP_F2` (`0x100`) only when a second finger touches.
  - Added dedicated **`TP_CLICK`** button target code `20` (`Touchpad Click (PS4/PS5)`).
  - Added **`DS4Output`** (`vgamepad.VDS4Gamepad`) and per-slot **`Virtual Pad`** selector (`Auto (DS4 for PS5 Touchpad)` | `Xbox 360 (XInput)` | `PS4 / PS5 DualSense (DS4)`) + live **`TP:`** status badge on PC.
- **Fixed `Joystick ↔ Mouse ↔ Trackpad ↔ Slideshow` Mode Switching** (`Connection.java`, `SecureConnection.java`, `BGService.java`):
  - Added `forceClose()` on both `Connection` & `SecureConnection`. Switching between different modes now cleanly restarts the socket immediately so PC reconnects with the new `<MODE>` (no manual disconnect needed).
- **Improved Mouse & Trackpad Feel** (`TouchPanel.java`, `fastroller_pc.py`):
  - Continuous non-jumping relative cursor deltas on `TouchPanel`, tuned pointer speed (`0.045`), responsive scroll divisor (`6000 → 1400`), and tap-to-click left click (`Left`/`Middle`/`Right`/`Scroll`).
- **Release artifacts (`Fastroller/releases/v3.3.0/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`)**:
  - `Fastroller.apk` (`980,645` bytes, SHA-256 `F2346C1DADD701CFCA6CBC238F30F1C4E2B7A887F028C9F50E9B232B302DF58D`) — `versionCode=231`, `3.3.0-fastroller`.
  - `Fastroller.exe` (`15,664,591` bytes, SHA-256 `F603F6542FBF2DFA6ABBCC30231666586688967013365BDA9FA5E2520AB3D359`).
  - `Fastroller-Setup.exe` (`22,041,940` bytes, SHA-256 `D48BFF280B3F02E1EF19A309E5E37792F7865EB03D496CD89F0D99B3E9BF1C81`).

## 0q. Hot-Swap Layout Switching & Working PS5 Touchpad (v3.2.1)

- **Fixed layout switching stuck on previous layout** (`BGService.java`): `onModeChosen()` now immediately hot-swaps `this.spec.setLayout(...)` and `screenData` when switching between Joystick layouts (Racing Wheel / Fighting Pad / Xbox Controller / PS5 DualSense) during an active session instead of silently returning the old layout.
- **Fixed `Edit Copy` on built-in presets** (`DroidPad.java`, `LayoutEditorActivity.java`): passes `EXTRA_PRESET_NAME` so long-pressing Fighting Pad / Xbox / PS5 opens that exact preset instead of defaulting to Racing Wheel.
- **Working PS5 Touchpad + Grid Rendering** (`TouchPanel.java`, `LayoutEditorActivity.java`, `fastroller_pc.py`, `fastroller_gui.py`):
  - Rendered crisp 10×6 monochrome grid lines inside `TouchPanel` on Android & PC editor preview.
  - Wired `frame.touchpad` deltas straight to PC cursor movement (`winio.send_mouse`) while in Joystick mode (`MODE_JS`).
- **Release artifacts (`Fastroller/releases/v3.2.1/`, root, and `C:\Users\hirth\AppData\Local\Programs\Fastroller\`)**:
  - `Fastroller.apk` (`980,645` bytes, SHA-256 `1E3A0757D39F8CF26FCFDF572B2002E3E3CD74943EA52FCB8536E83D03F531B5`) — `versionCode=230`, `3.2.1-fastroller`.
  - `Fastroller.exe` (`15,659,149` bytes, SHA-256 `B0F863870236285AAE42B0D1ED24C554FBD92D00743461798E4E5EC4D14C732F`).
  - `Fastroller-Setup.exe` (`22,034,042` bytes, SHA-256 `EFA685F7584F1C72A446F10EE47E4C3118EA4F4B9FF7C078B948DE949C28F49F`).

## 0p. Fighting/Xbox/PS5 Presets, Multi-Input Combos, Per-Event Haptics, Update Interval Guide & `.mlo` Import (v3.2.0)

- **Update Interval Guide** (`prefstrings.xml`, `settingsmenu.xml`, `fastroller_gui.py`):
  - Documented exact Hz/latency guidance directly inside Android's `Update Interval` setting & dialog (`10 ms = 100 Hz` default sweet spot with `SENSOR_DELAY_FASTEST`, `5 ms` USB, `8–10 ms` Wi-Fi/multi-controller, `1 ms` hard clamp) and in PC `Help & Guides`.
- **Per-Event FFB Rumble Strength (Upshift / Curb / Off-Track)** (`ConnectionCallbacks.java`, `Connection.java`, `BGService.java`, `SettingsMenu.java`, `settingsmenu.xml`, `fastroller_pc.py`, `fastroller_gui.py`):
  - Added 3 individual strength sliders (`0%–100%`, `0%` = disabled; defaults `82%` Upshift, `51%` Curb, `73%` Off-Track) on both Android (`Settings -> Haptic Rumble Strength (F1 25)`) and PC (`Controller & Connection`, saved in `settings.json`).
  - Added `DCMD cmd=4` (`HAPTIC_CFG_STRUCT`, 11 bytes) so PC sliders sync live to the phone.
- **Multi-Input Combo / Chord Buttons** (`Button.java`, `BinarySerialiser.java`, `fastroller_pc.py`, `LayoutEditorActivity.java`, `fastroller_gui.py`):
  - Zero-break wire encoding: primary Xbox code in `Element.data2`, extra codes 2–4 packed into unused `Element.data3` (`byte0..byte2`). Supports up to 4 simultaneous buttons/triggers (e.g. `Y+B`, `A+B`, `LB+RB+RT`).
  - Added **`+ Multi-Input Combo...`** checkbox picker in Android `LayoutEditorActivity` and **`Combo...`** picker in PC `_lm_edit_dialog()`.
- **Updated Fighting Pad + NEW Xbox Controller & PS5 DualSense Presets** (`App.java`, `LayoutEditorActivity.java`, `fastroller_gui.py`):
  - **Fighting Pad (Street Fighter)**: rebuilt from `Ref SS/Update 3/fighintg pad for street fighter.jpeg` (14 zero-overlap controls: `RT`, `Back`, `Start`, `L-Stick`, `R-Stick`, and 3×3 arcade grid `LB/LT/RB`, **`Y+B`/`Y`/`A+B`**, `X/A/B`).
  - **Xbox Controller**: 19 zero-overlap controls (`LT/LB/Guide/RB/RT`, `Back/Start`, `LS/RS`, `L-Stick`, cross `D-Pad`, `R-Stick`, `ABXY` diamond).
  - **PS5 DualSense**: 20 zero-overlap controls (`L1/L2/R1/R2`, `L3/R3`, `CRT/OPT`, center Touchpad, `PS`, `D-Pad`, `△/□/○/✕`, symmetric bottom sticks).
- **Monect `.mlo` Layout Importer** (`MloDecoder.java`, `Scanner.java`, `fastroller_pc.py`, `fastroller_gui.py`):
  - Supports ZIP `.mlo` archives (`layout.xml` or `*.json`) and plain JSON `.mlo` files on both Android (auto-scanned in `Custom layouts/`) and PC (`Import JSON / MLO`), mapping Xbox/PS/Monect names & combos (`L1->LB`, `R2->RT`, `Triangle->Y`, `Y+B->Y+B`) and giving a clear diagnostic error if an archive is UTF-8-corrupted (`EF BF BD`).
- **Release artifacts (`Fastroller/releases/v3.2.0/` and root `C:\Users\hirth\Downloads\DroidPad\`)**:
  - `Fastroller.apk` (`976,549` bytes, SHA-256 `02099AE91DF15F92D052A066F556EA90FD8196B90852E0AA0777E79D2714D03A`) — `versionCode=229`, `versionName=3.2.0-fastroller`, `zipalign -c 4` & `apksigner verify --min-sdk-version 7` OK.
  - `Fastroller.exe` (`15,657,321` bytes, SHA-256 `C47AD77C5F3E0B5A44A8B771A776F7767FE469CF23FC937AA9A7FE994022A527`) — PyInstaller `6.22.3`.
  - `Fastroller-Setup.exe` (`22,031,461` bytes, SHA-256 `F09B7339B9BC8442B4569975DF05EBB339F9A4BFDE7D9F19BD67C9BB08EA5441`) — Inno Setup `6.7.3`.

## 0o. Multi-Controller (`P1–P4`), Fighting Pad Preset & Layout Folders (v3.1.0)

- **Multi-Controller Connectivity (`P1 | P2 | P3 | P4`)** (`fastroller_pc.py`, `fastroller_gui.py`):
  - Added `PlayerSlot` dataclass and compact `P1 | P2 | P3 | P4` bar with live status dots (`green` connected, `amber` connecting/waiting, `gray` idle) and independent connection mode (`USB`/`Wi-Fi`), USB phone serial picker, IP, local port (`3141–3144`), steering settings, rumble, and visualizer.
  - **Zero single-player overhead:** idle slots spawn zero threads, sockets, or `VX360Gamepad()` instances, and the visualizer renders only the currently selected player slot.
  - Updated `try_setup_adb(adb_path, local_port, remote_port=3141, serial=None)` to forward each phone's port `3141` to its assigned PC slot port independently.
  - Persists all 4 slots under `"players"` in `settings.json` with automatic migration from legacy single-player top-level keys into `P1`.
- **Built-in Fighting Pad Preset & Digital `LT`/`RT` Triggers** (`Button.java`, `App.java`, `LayoutEditorActivity.java`, `fastroller_pc.py`, `fastroller_gui.py`):
  - Added wire button target codes `18` (`LT`) and `19` (`RT`) — skipped in `resolve_xbox_buttons()` and mapped to `lt=1.0` / `rt=1.0` in `resolve_xbox_axes()` so digital trigger buttons work cleanly with zero stray face buttons.
  - Added verified zero-overlap 16-control **Fighting Pad (D-Pad + 6 Buttons)** preset on both Android (`App.java`, `LayoutEditorActivity.java` -> `Load Fighting Pad`) and PC (`make_default_fighting_items()`, `+ Fighting Pad`).
- **Layout Folders (Android & PC)** (`Layout.java`, `Scanner.java`, `JsonDecoder.java`, `DroidPad.java`, `LayoutEditorActivity.java`, `fastroller_gui.py`):
  - Grouped legacy built-in `Joystick layout 1..8` into a collapsible **`Classic Joysticks`** folder on Android (collapsed by default so Racing Wheel & Fighting Pad sit cleanly at the top).
  - `Scanner.java` recursively scans subdirectories inside `Custom layouts/<folder>/` and inherits folder names when JSON `"folder"` is omitted.
  - Added collapsible folder rows and long-press **`Move to Folder...`** on Android; added **`Folder:`** selector + subfolder save/load in `LayoutEditorActivity`.
  - Added PC sidebar folder filter (`[All Folders]`, `(Root)`, subfolders), **`+ Folder`**, right-click **`Move to Folder...`**, and subfolder-preserving ADB push (`PHONE_REMOTE_LAYOUT_DIR/<folder>`). Never auto-copies layouts or folders between phones.
- **Bug Fix**: Fixed stray canvas drawing lines inside `_lm_export_xml()` (HUD widgets are cleanly skipped in XML export).
- **Updated `About Fastroller`** & `Fastroller-Setup.iss` version to **`v3.1.0`**.
- **Release artifacts (`Fastroller/releases/v3.1.0/` and root `C:\Users\hirth\Downloads\DroidPad\`)**:
  - `Fastroller.apk` (`968,357` bytes, SHA-256 `B50E60106B8286798362EEFE5F21A3DB92C9AE1634D2FC14E5C9A0BAAFD07954`) — `versionCode=228`, `versionName=3.1.0-fastroller`, `zipalign -c 4` & `apksigner verify --min-sdk-version 7` OK.
  - `Fastroller.exe` (`15,536,617` bytes, SHA-256 `6CDCB127B28423676457DDBC407C75BA40276060DED41AF4A20B485C8F6AD2D2`) — PyInstaller `6.22.3` standalone EXE (`ViGEmClient.dll` x64/x86 bundled). Verified live launch (`Fastroller PC — Low-Latency Controller & Layout Maker`, `Responding=True`).
  - `Fastroller-Setup.exe` (`21,898,772` bytes, SHA-256 `B12AD73593AB5F677CECF2618D02EF96EFEB46A6592097C8281206D2E2732C1D`) — Inno Setup `6.7.3` installer.

## 0n. About Fastroller Page (v3.0.1)

- Merged **Credits** into one unified **`About Fastroller`** page/card on both **Android `Settings`** and **PC `Help & Guides`** (`SettingsMenu.java`, `settingsmenu.xml`, `fastroller_gui.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`):
  - **`Fastroller v3.0.1`** · **`Made With Love, Hirthick Diyan V`** · **`hirthickdiyan.v@gmail.com`**
  - Overview, local-only Privacy note, Credits (**William Shackleton** — original DroidPad, **Sascha Lücking** — app icon / Noun Project, **ViGEmBus** — Nefarius), and **GPL v3** license notice.
- Rebuilt & verified all 3 release artifacts (`Fastroller.apk` `964,261B` `0BADE03E3ED0AE805095EE57C98E4EDEC27DFE926FBD5C4D8EFECEE64A31B21F`, `Fastroller.exe` `19,709,041B` `D9ED27082E59FBD216D155F895F25520BEBB620EED6DA5AAE02EE55620EAF1A8`, `Fastroller-Setup.exe` `26,066,132B` `68A5A0700402622018A792664023C77BAE6F54C645E5A6186FD969D9D79B565F`).

## 0m. Standalone `Fastroller.exe` & `Fastroller-Setup.exe` Installer (v3.0.0)

- **Committed & tagged `fastroller-v3.0.0`** (`fastroller-android`: `409eb09`, `fastroller-pc`: `91609f6`).
- **Frozen-path safety** (`fastroller_pc.py`, `fastroller_gui.py`): resolves bundled icons & `adb\` via `sys._MEIPASS` and stores writable `settings.json` / `layouts\` next to `Fastroller.exe` (falling back to `%APPDATA%\Fastroller\` if installed in a read-only folder).
- **Release artifacts in `C:\Users\hirth\Downloads\DroidPad\`**:
  - `Fastroller.exe` (`19,710,097` bytes, SHA-256 `A9D9F4EA727BA86FE00DF1000CC53D931F2A3846FD27246A1D99D4CE1F37E64D`) — PyInstaller `6.22.3` standalone Windows app (`--onefile --windowed`, bundles `vgamepad`/`ViGEmClient.dll`, modern `adb`, and black/white wheel icon; zero Python required). Verified live launch (`Fastroller PC — Low-Latency Controller & Layout Maker`, Responding: `True`).
  - `Fastroller-Setup.exe` (`26,066,559` bytes, SHA-256 `24506CA47886EEA6C43D403AEAC2AE88B706756F49246FC8C8BF3455A04BCCD4`) — Inno Setup `6.7.3` installer (`Fastroller-Setup.iss`) bundling `Fastroller.exe`, modern `adb`, `ViGEmBusSetup_x64.msi` (auto-skipped if ViGEmBus is already installed), `Fastroller.apk`, Start Menu/Desktop shortcuts, and clean uninstaller.
  - `Fastroller.apk` (`964,261` bytes, SHA-256 `E077670F7CE2A642CE3324B977DA3036C89E67EF54E77C83BB3B0A78346A8031`).

## 0l. Monochrome Black / White Icon, Zero Blue Tint & Switchable Theme (v3.0.0)

- **Pure black & white icon** (`fastroller.svg`, `fastroller.png`, `fastroller.ico`, `drawable-ldpi/mdpi/hdpi/xhdpi/icon.png`): removed all blue/cyan tint — crisp white F1 wheel and outline on pure `#000000` black rounded badge (zero credit text).
- **PC app (`fastroller_gui.py`)**: changed only the `FASTROLLER` header title from `#60a5fa` blue to pure `#ffffff` white (plus updated black/white icon).
- **Android monochrome Black / White theme** (`AppTheme.java`, `Item.java`, `ButtonView.java`, `HudWidget.java`, `LayoutEditorActivity.java`, `DroidPad.java`, `SettingsMenu.java`, `settingsmenu.xml`, `main2.xml`):
  - Removed all blue/cyan tints across the entire app (gameplay canvas, buttons, toggles, pedals, sliders, editor, drawer, HUD cards, and `+ Custom Layout Maker` button).
  - Added **`Appearance → Theme (Black / White)`** switcher inside **Settings** (`black` default). Switching theme updates **Settings**, main screen, gameplay controls, and Layout Editor cleanly between pure AMOLED `#000000` black and crisp `#FFFFFF` white. (Functional green/red RPM shift LEDs kept for readability.)

## 0k. New Global Fastroller Icon (Credit-Free) & Settings Credits (v2.9.3)

- **Extracted clean vector path from `ico.svg` (stripped `<text>` credits)** and rendered into a sleek dark-navy/cyan rounded badge:
  - PC: `fastroller.svg`, `fastroller.png` (`256×256`), multi-resolution `fastroller.ico` (`16/32/48/64/128/256`), applied via `iconbitmap`/`iconphoto` in `fastroller_gui.py`, plus `Fastroller.lnk` shortcut.
  - Android: replaced `drawable-ldpi/mdpi/hdpi/xhdpi/icon.png` (`36/48/72/96`).
- **Added Credits inside Settings** (`SettingsMenu.java`, `settingsmenu.xml`, `fastroller_gui.py`):
  - **William Shackleton** (`digitalsquid.co.uk`, GPL v3) — original DroidPad creator.
  - **Sascha Lücking** (from the Noun Project) — controller app icon.

## 0j. Built-in Guides, Setting Tooltips & Clean Phone Settings Tab (v2.9.1)

- **PC version (`fastroller_gui.py`)**:
  - Added dark hover tooltips (`_ToolTip`) explaining every setting, slider, checkbox, and button on the **Controller & Connection** tab.
  - Added scrollable **`Help & Guides`** tab covering: every connection/steering/haptic setting, F1 25 UDP Telemetry & Curb/Shift haptics, and a complete **Custom Layout Maker Guide** (phone panels & `✎` renaming, drag/resize, pedals, dual-axis `Axis X`/`Axis Y`, `STEER`, `Vol Keys`, F1 25 HUD widgets, and live PC test mode).
- **Android phone (`menu.xml`, `DroidPad.java`, `SettingsMenu.java`, `settingsmenu.xml`)**:
  - Removed clutter: **About**, **Website**, **Getting Started**, **Pair new device (QR)**, and the first-launch welcome popup; **v2.9.2** removes the 3-dot overflow menu completely (`SHOW_AS_ACTION_ALWAYS` wrench icon only) and opens **Settings** directly from the top-right wrench icon instead of duplicating a 4th tab.
  - **Settings** screen contains **Guides & Custom Layout** (`Open Custom Layout Maker`, `Custom Layout Guide`, `PC & F1 25 Telemetry Setup Guide`, `Developer Options / USB Debugging`) plus clearly explained **Controls**, **Display**, and **Connection** settings.

## 0i. Live Test Mode on PC & Physical Volume Up/Down Button Mapping (v2.9.0)

- **Live Test Mode reflects straight on PC** (`LayoutEditorActivity.java`, `Buttons.java`):
  - Replaced local-only test mode with **`Test LIVE on PC`**, which builds a real `ModeSpec` straight from the editor's current in-memory layout (even unsaved changes!) via `JsonDecoder.decodeLayout(buildLayoutJson(...))` and launches `Buttons` (`EXTRA_TEST_MODE = true`).
  - Every touch button, toggle (`STEER`), pedal (`LT`/`RT`), joystick (`LX/LY/RX/RY`), **Volume Up/Down** key, gyro/tilt, rumble, and F1 25 HUD reflects **live** on the PC app & virtual Xbox 360 controller. Press **Back** on the phone to return right to the editor.
- **Physical Volume Up / Volume Down button mapping** (`Layout.java`, `BinarySerialiser.java`, `JsonDecoder.java`, `Buttons.java`, `LayoutEditorActivity.java`, `fastroller_gui.py`):
  - Added per-layout `"volumeUp"` and `"volumeDown"` Xbox 360 mappings (e.g. **Vol Up → `RB` Upshift**, **Vol Down → `LB` Downshift**) editable via **`Vol Keys`** in both the Android editor drawer and PC Layout Maker top bar.
  - Intercepted cleanly in `Buttons.dispatchKeyEvent()` (suppresses Android volume popup only when mapped, releases cleanly in `onPause()`), and emitted as virtual `FLAG_BUTTON` elements in `BinarySerialiser` with zero protocol break and instant `notifyInputChanged()` wakeup.
- **F1 25 Telemetry Setup Guide & missing-data alert** (`fastroller_gui.py`):
  - When telemetry is enabled and connected but no UDP packets arrive after `4s`, the telemetry bar turns amber (`⚠ No F1 25 UDP telemetry on port <port>`) and shows a **one-time** Setup Guide dialog with exact F1 25 in-game settings (`On`, `Off`, `127.0.0.1`, `<port>`, `30 Hz`, `2025`). Also accessible anytime via the **`Setup Guide`** button.

## 0h. Editable F1 25 Telemetry HUD Widgets in Layout Editor (v2.8.0)

- **New local-only `HudWidget`** (`HudWidget.java`, `Item.java`, `BinarySerialiser.java`, `ClassicSerialiser.java`, `JsonDecoder.java`, `ButtonView.java`):
  - `Item.isSendable()` returns `false` on `HudWidget` so HUD widgets are skipped by both `BinarySerialiser` and `ClassicSerialiser` (zero TCP/ViGEmBus overhead) and pass touches straight through during gameplay.
  - Supports 5 editable HUD element types: **`hud_rpm`** (15-LED shift lights), **`hud_pod`** (Gear/Speed/DRS/PIT/ERS bar), **`hud_gear`** (big Gear), **`hud_speed`** (Speed + DRS), and **`hud_ers`** (ERS battery bar), plus **`alwaysShow`** toggle (keep visible when F1 25 is offline).
  - Smart fallback: layouts with custom `HudWidget` items draw them at their exact edited positions/sizes; older layouts without any keep the automatic top-bar + center-pod overlay.
- **Android & PC Layout Editors** (`App.java`, `LayoutEditorActivity.java`, `fastroller_gui.py`):
  - Added all 5 F1 25 HUD elements to the Android right-side drawer and PC `F1 25 HUD:` palette strip, with live visual previews, cyan dashed edit boxes, scaled gear icons + touch padding (easy to grab even slim `2.6%` RPM bars!), **HUD Type** picker, **Always Show** toggle, and JSON `"alwaysShow"` persistence.
  - Default **Racing Wheel (Pedals + Gyro)** template now includes editable `hud_rpm` `(0.25, 0.002, 0.50, 0.026)` and `hud_pod` `(0.405, 0.286, 0.19, 0.068)` with **0 overlaps across all 18 elements**.
- **Fixed Test Mode & `Test HUD` (v2.8.1)** (`LayoutEditorActivity.java`, `Connection.java`, `fastroller_gui.py`):
  - Android Layout Editor **test mode** now supports full multi-touch (`ACTION_POINTER_DOWN`/`UP`), resets non-held buttons/sliders on every event (never sticks), initializes sliders to their rest value on enter, flips toggles cleanly on newly pressed pointer only, ignores touches on HUD widgets, keeps `MENU` on top, and shows a **`TEST MODE (tap MENU to exit)`** indicator.
  - PC **`Test HUD`** now cleanly resets `test_telemetry_start` after `3.2s` even when disconnected (never gets stuck blank) and `Connection.java` reads `DCMD` signatures with `readFully()` instead of dropping split `'D'` bytes.
- **Friendly phone names in PC Layout Panel (v2.8.1)** (`fastroller_pc.py`, `fastroller_gui.py`, `settings.json`):
  - Auto-reads each connected phone's marketing name / model via ADB (`ro.product.marketname` → e.g. `Redmi Note 13 5G`) and persists custom nicknames under `"phone_names"` in `settings.json`.
  - Added **`✎` Rename** button beside the Phone Layout Panel dropdown; friendly names appear across the dropdown, ADB status bar, Copy dialog, and Delete prompts while preserving isolated `layouts/<serial>/` folders.

## 0g. Option 2 — F1 25 UDP Telemetry HUD, RPM Shift Lights & Targeted Haptics (v2.7.0)

- **Committed & tagged prior working baseline** as `fastroller-v2.6.2` (`fastroller-android`: `f7cdc0e`, `fastroller-pc`: `243c16a`).
- **PC UDP Telemetry listener (`fastroller_pc.py`, `fastroller_gui.py`, `settings.json`)**:
  - Background UDP listener on port `20777` (configurable & persisted) parsing **Car Telemetry (`packetId=6`)** — auto-detecting both 22-car (`1352B`, 60B/car) and 24-car (`1424B`, 58B/car 2026 Season Pack) formats — and **Car Status (`packetId=7`, `1239B`, 55B/car)**.
  - Forwards compact 18-byte `DCMD` `cmd=3` packets (`>4sIHbBBBBHb`) over the existing `TCP_NODELAY` socket at max ~30 Hz (zero steering lag).
  - Added **F1 25 Telemetry (UDP)** panel in the PC GUI with Enable toggle, Port box, **Curb/Shift Haptics** toggle, live 15-LED RPM shift bar + readout (`km/h | G | RPM% | ERS% | DRS / PIT / CURB / OFF-TRACK`), and one-click **Test HUD** preview sweep.
- **Android Live HUD & Targeted Haptics (`ConnectionCallbacks.java`, `Connection.java`, `BGService.java`, `ButtonView.java`)**:
  - Sleek **15-LED RPM shift light bar** (5 green → 5 red → 5 cyan, flashing on upshift) along the top edge + compact zero-overlap **Gear / Speed / DRS / PIT / ERS bar** pod in the dead-center gap (`x=0.405..0.595, y=0.286..0.354`). Auto-hides when F1 25 isn't sending telemetry (`> 2.5s` timeout).
  - Targeted cooldown-gated haptics: **upshift edge** crisp click (`22ms`, amp `210`), **curb rumble strip** (`45ms`, amp `130`), and **off-track** buzz (`65ms`, amp `185`).

## 0f. Fixed PC Visualizer Button Order & Dual-Axis Joystick X/Y Mapping (v2.6.1)

- **Fixed PC app Xbox 360 visualizer button & axis mismatch** (`fastroller_pc.py`, `fastroller_gui.py`):
  - Extracted shared `resolve_xbox_buttons()` and `resolve_xbox_axes()` helpers used by **both** `XboxOutput.send()` and the PC GUI visualizer (`on_state()`), so buttons no longer show raw layout order.
  - Added `GD` (Guide) and `▲ ▼ ◄ ►` D-Pad indicators alongside `A B X Y LB RB BK ST L3 R3`, and fixed stick Y visualizer polarity (`up = +1.0`).
- **Dual-axis Joystick `Axis X` & `Axis Y` mapping** (`Slider.java`, `JsonDecoder.java`, `LayoutEditorActivity.java`, `fastroller_pc.py`, `fastroller_gui.py`):
  - Encoded `axisX` (low byte) and `axisY` (second byte) in the previously unused `Slider.getData3()` 32-bit int (`0=Default, 1=LX, 2=LY, 3=RX, 4=RY, 5=LT, 6=RT, 7=NONE`). Zero wire-format change.
  - Editing any dual-axis joystick (`orientation="both"`) on Android or PC now shows independent **Axis X** and **Axis Y** pickers (`LX`, `LY`, `RX`, `RY`, `LT`, `RT`, `None`) plus a cyan `RX/RY` preview tag on the canvas.
- **Wired `STEER` toggle switch (v2.6.2)** (`Button.java`, `ToggleButton.java`, `JsonDecoder.java`, `App.java`, `LayoutEditorActivity.java`, `fastroller_pc.py`, `fastroller_gui.py`):
  - Fixed `LayoutEditorActivity` "+ Add toggle switch" leaving `xbox=""` (which fell into positional fallback and pressed Xbox **B**).
  - Added target code `17` = `"STEER"` (**Enable/Disable Steering**): starts **ON** automatically on load, **never presses any Xbox button** (ignored by `resolve_xbox_buttons()`), turns Gyro/Tilt steering cleanly **ON** (`lx = steer`, `ly = 0.0`) or **OFF** (`lx = 0.0, ly = 0.0`), and auto-upgrades legacy saved toggles named `"STEER"` with empty `xbox`.
  - Added live **`STEER: ON` / `STEER: OFF`** badge in the PC visualizer stats bar.
- **Pure side-to-side steering (`lock_steer_y: true` default)** (`fastroller_pc.py`, `fastroller_gui.py`, `settings.json`):
  - In both **Tilt** and **Gyro** steering modes, Left Stick Y (`ly`) is locked to `0.0` by default (never mixes forward/back pitch or steals an unmapped mini-joystick's X axis into `ly`).
  - Added **Side-to-side steering only (Lock Left Stick Y = 0)** checkbox in the PC app, persisted in `settings.json`. Unmapped mini-joystick axes now route cleanly to Right Stick (`RX`/`RY`).

## 0e. Invert X Default, Fixed Button Mapping UI, Unjumbled Racing Layout, Long-Press/Right-Click Edit & Per-Phone Layout Panels (v2.6.0)

- **Invert X enabled by default** (`fastroller_pc.py`, `fastroller_gui.py`, `settings.json`):
  - `LiveConfig.invert_x` defaults to `True`, `settings.json` updated to `"invert_x": true`, and GUI defaults `invert_x` to `True` so turning the phone right steers right.
- **Fixed button/axis mapping UI in Custom Layout Maker** (`LayoutEditorActivity.java`, `fastroller_gui.py`):
  - Android: replaced low-contrast dark-theme `Spinner`s with high-contrast clickable cyan picker buttons opening `AlertDialog.Builder.setSingleChoiceItems(...)` (immediately updates button label & canvas).
  - PC: replaced raw `tk.OptionMenu` with dark-styled `Dark.TCombobox` (`state="readonly"`) + live `Selected:` readout + `Axis Target` dropdown for sliders.
  - Both Android and PC canvases now display cyan `-> <XBOX>` tags on mapped buttons/toggles and `[LT]`/`[RT]` tags on pedal sliders.
- **Zero-overlap Racing Wheel layout** (`App.java`, `LayoutEditorActivity.java`, `fastroller_gui.py`):
  - Re-arranged all 16 controls (`BRAKE`, `GAS`, `LB`, `Guide`, `RB`, `Back`, `RST`, `Start`, `LS`, `RS`, `Y`, `X`, `B`, `A`, `STEER`, mini `STICK`) with clean spacing and verified zero bounding-box overlaps.
- **Long-press (Android) & Right-click (PC) to edit layouts** (`Layout.java`, `Scanner.java`, `DroidPad.java`, `LayoutEditorActivity.java`, `fastroller_gui.py`):
  - Android: long-press a custom layout to **Edit** (opens directly in `LayoutEditorActivity` via `EXTRA_EDIT_FILE`) or **Delete**; long-press a built-in layout to **Edit Copy**.
  - PC: right-click any saved layout in the sidebar for **Edit Layout**, **Duplicate in This Phone**, **Push to THIS Phone (ADB)**, **Copy to Another Phone...** (manual only), or **Delete Layout**; right-click any control on the canvas to open its edit dialog.
- **Separate per-phone isolated layout panels** (`fastroller_gui.py`, `fastroller_pc.py`, `Scanner.java`):
  - PC layouts are stored in `Fastroller/fastroller-pc/layouts/<device_id>/` (e.g. `nr559pemvskjm7lj/` vs `default/`). Newly detected ADB phones get their own empty folder — layouts are **never** automatically copied to a new or unknown phone.
  - Added `Scanner.java` support for `getExternalFilesDir("Custom layouts")` (`/sdcard/Android/data/uk.digitalsquid.fastroller/files/Custom layouts`) so per-phone ADB pushes work on Android 15 with zero root or storage permissions.
  - Verified live `push_file_to_device` onto `nr559pemvskjm7lj` and moved ADB phone-list refresh onto the main Tk thread (`_phone_list_dirty` flag consumed in `_ui_tick()`).

## 0d. Persistent `settings.json` & Per-Button Xbox 360 Mapping (v2.5.0)

- **PC `settings.json` persistence** (`Fastroller/fastroller-pc/fastroller_gui.py`, `settings.json`):
  - Auto-loads on startup and auto-saves on every change and on exit: `conn_mode`, `ip`, `port`, `steering_mode`, `tilt_angle`, `rot_angle` (tracked separately!), `deadzone`, `gamma`, `invert_x`, `invert_y`, `swap_sticks`, `rumble_enabled`, `rumble_strength`.
- **Per-button Xbox 360 input mapping** (`Button.java`, `JsonDecoder.java`, `LayoutEditorActivity.java`, `App.java`, `fastroller_pc.py`, `fastroller_gui.py`):
  - Zero-break encoding in existing binary button `data2` field (previously always `0`): `0` = positional fallback, `1..15` = explicit `A/B/X/Y/LB/RB/BACK/START/L3/R3/GUIDE/DPAD_UP/DPAD_DOWN/DPAD_LEFT/DPAD_RIGHT`, `16` = `NONE` (local-only, e.g., `RST` / `STEER`).
  - Added **Xbox 360 Button** dropdown inside both the Android `LayoutEditorActivity` left-docked settings panel and the PC Layout Maker gear dialog.
  - Pre-assigned exact Xbox 360 targets in the default `Racing Wheel (Pedals + Gyro)` template (`A->A`, `B->B`, `X->X`, `Y->Y`, `LB->LB`, `RB->RB`, `Back->BACK`, `Start->START`, `LS->L3`, `RS->R3`, `Guide->GUIDE`, `RST->NONE`, `STEER->NONE`).
- **Pending Reminder (deferred by user):** **Option 2 — F1 25 UDP Telemetry (port `20777`)**: live RPM shift lights, gear/speed/DRS/ERS HUD on phone between pedals, and targeted curb/lockup/upshift haptic pulses.

## 0c. Xbox 360 Rumble (Option 1) & `Ref SS/update 2` Settings Panel (v2.4.0)

- **Bidirectional Xbox 360 Rumble → Phone Vibration over USB ADB & Wi-Fi:**
  - `fastroller_pc.py`: Registers `VX360Gamepad.register_notification()` to capture `(large_motor, small_motor)` and sends 10-byte `DCMD` packets (`>4sIBB`, `cmd = 2`) back over the same `TCP_NODELAY` socket (with rate limiting, instant `(0, 0)` stop, strength scaling, and disconnect cleanup).
  - `fastroller_gui.py`: Added **Phone Rumble (Xbox FFB)** checkbox, **Rumble Strength %** slider, and one-click **Test Rumble** button.
  - `AndroidManifest.xml`, `ConnectionCallbacks.java`, `BGService.java`, `Connection.java`, `SecureConnection.java`: Added `VIBRATE` permission, raw `DataInputStream` command parsing (handles `<BINARY>`, `<STOP>`, and binary `DCMD` rumble packets without UTF-8 corruption), and `Vibrator` + API 26+ `VibrationEffect.createOneShot(..., amplitude)` haptics (cancels cleanly on stop/disconnect).
- **`Ref SS/update 2` Left-Docked Settings Panel in `LayoutEditorActivity.java`:**
  - **Slider settings:** Axis mapping dropdown (`Default`, `Xbox 360 LEFT TRIGGER`, `Xbox 360 RIGHT TRIGGER`, `Left/Right Stick X/Y`), **Auto Reset Position** toggle + `Pedal 0%->100%` toggle + live `-1.00..+1.00` slider, **Rotation** (`0°–360°`), **Position & Size** (`Left`, `Top`, `Width`, `Height` normalized `0–1`, live-updating), and red pill **Remove** button.
  - **Button settings:** Label, **Need confirmation before send keystroke** (double-tap guard), **Enable long press to keep down** (≥ 450 ms latch), **Enable repeat mode** (auto-pulse), **Reset / Re-center gyro**, **Position & Size** (`0–1`), and red pill **Remove** button.
  - Real runtime support added in `Slider.java`, `Button.java`, and `JsonDecoder.java`.
- Verified end-to-end: exact 10-byte `DCMD` packet format, ViGEmBus `register_notification()` callback, `<BINARY>` + `DCMD(220,180)` + `DCMD(0,0)` over loopback TCP, `Fastroller.apk` built & verified with `VIBRATE` permission.

## 0b. Ref SS Redesign, Spring-Return Pedals (0–100%), & Landscape Tilt Fix (v2.3.0)

- **Fixed side-to-side tilt moving Left Stick up/down** (`BGService.java`):
  - Now reads real `Display.getRotation()` (`Surface.ROTATION_0 / 90 / 180 / 270`) and remaps both accelerometer/gravity and gyroscope axes properly so tilting left/right in landscape always moves Left Stick **LEFT / RIGHT**.
  - Updated `fastroller_pc.py` so **Re-center** (`RST` button or PC button) zeroes both **Gyro** and **Tilt** offsets.
- **Added spring-return-to-0 Pedal mode (`0% → 100%`)** (`Item.java`, `Slider.java`, `ButtonView.java`, `JsonDecoder.java`, `XmlDecoder.java`, `fastroller_pc.py`):
  - Added binary flag `FLAG_IS_PEDAL = 0x80` and JSON/XML `"pedal": true` attribute.
  - Tall rounded pill vertical pedal slider rests at `0%` at the bottom, slides smoothly up to `100%`, and **immediately snaps back to `0%` on release**.
  - Fixed `ButtonView.java` multi-touch release using `getActionMasked()` / `getActionIndex()` and always recomputing active pointers (prevents pedals from sticking at `100%` when lifting a finger slightly outside the control) + fixed inverted `axesfloat` preference check.
  - Mapped pedal sliders directly to Xbox 360 **`LT` (1st / BRAKE)** and **`RT` (2nd / GAS)** triggers (`0.0–1.0`).
- **Dark cyan `Ref SS` visual theme & free-form Layout Maker** (`Item.java`, `Button.java`, `ToggleButton.java`, `Slider.java`, `ButtonView.java`, `LayoutEditorActivity.java`, `App.java`, `fastroller_gui.py`):
  - Deep dark cyan/navy gradient backdrop, translucent rounded controls with glowing cyan borders, pill-shaped `STEER` toggle switch, circular mini joystick, and glowing cyan pedal bars.
  - Rebuilt `LayoutEditorActivity.java` with **free-form drag & drop**, **dashed white bounding boxes**, **white gear icon** per control (label, width/height %, **Pedal 0→100% spring-return**, orientation, reset flag, delete), **right slide-out drawer menu** (Add button/joystick/pedal/slider/toggle/touchpad, Gyro steering toggle, **live Test mode**, Save/Save as/Load/Clear/Exit), and a default **Racing Wheel (Pedals + Gyro)** template matching `Ref SS`.
  - Updated `fastroller_gui.py` Layout Maker tab with the same free-form drag, dashed boxes, gear icon, and Pedal `0→100%` support.
- **Fixed ADB server crash/pipe loop** (`fastroller_pc.py`, `Start-Fastroller.bat`):
  - Replaced `subprocess.run(..., capture_output=True)` ADB polling with detached `ensure_adb_server()` + direct TCP queries to `127.0.0.1:5037` (eliminates flashing terminal windows and `cannot write ACK` crashes).

## 1. Android App (`fastroller-android`) — 12 Files Modified

### Android 15 Compatibility (applied to both `DroidPad-original.apk` and `Fastroller.apk`)

#### `fastroller-android/AndroidManifest.xml`
- Bumped `android:targetSdkVersion` from `"17"` to `"25"` (keeps `minSdkVersion="7"`) so Android 15 (`>= 24` requirement) allows normal installation without `INSTALL_FAILED_DEPRECATED_SDK_VERSION`.
- Added explicit `android:exported="true"` on `DroidPad` (launcher/deep-link activity) and `android:exported="false"` on `Buttons`, `SettingsMenu`, `AboutActivity`, `WebActivity`, and `BGService`.

#### `fastroller-android/src/uk/digitalsquid/droidpad/Vec3.java`
- Replaced removed `android.util.FloatMath.sqrt(...)` with `(float) Math.sqrt(...)` and removed the `FloatMath` import.

#### `fastroller-android/src/uk/digitalsquid/droidpad/buttons/TouchPanel.java`
- Replaced removed `android.util.FloatMath.sqrt(...)` with `(float) Math.sqrt(...)` and removed the `FloatMath` import.

### Low-Latency Changes (`Fastroller.apk` / `Fastroller/` only)

### `fastroller-android/res/xml/settingsmenu.xml`
- Changed default `updateinterval` preference from `"20"` ms (50 Hz) to `"10"` ms (100 Hz).

### `fastroller-android/src/uk/digitalsquid/droidpad/ConnectionInfo.java`
- Added `sendSignal` monitor object and `inputDirty` flag.
- Added `notifyInputChanged()` to mark input dirty and wake any waiting send loop immediately.
- Added `waitForNextSend(long nextSendNs, long earliestNs)` to sleep until the next deadline or wake early on input while enforcing a minimum cooldown interval (prevents missed wakeups and TCP flooding).

### `fastroller-android/src/uk/digitalsquid/droidpad/BGService.java`
- Added `activeConnectionInfo` field pointing to the current `ConnectionInfo`.
- Upgraded `WifiLock` from `WIFI_MODE_FULL` to `WIFI_MODE_FULL_HIGH_PERF` on API ≥ 12 (`HONEYCOMB_MR1`) to prevent Wi-Fi DTIM power-save latency spikes.
- Lowered fallback default `updateinterval` from `20` ms to `10` ms.
- Selected `SensorManager.SENSOR_DELAY_FASTEST` when `interval <= 15` ms (otherwise `SENSOR_DELAY_GAME`) for accelerometer/gravity and gyroscope registration.
- Added `notifyInputChanged()` delegating to `activeConnectionInfo.notifyInputChanged()`.

### `fastroller-android/src/uk/digitalsquid/droidpad/Buttons.java`
- Upgraded `WifiLock` from `WIFI_MODE_FULL` to `WIFI_MODE_FULL_HIGH_PERF` on API ≥ 12 (`HONEYCOMB_MR1`).
- Added `notifyInputChanged()` delegating to `boundService.notifyInputChanged()`.

### `fastroller-android/src/uk/digitalsquid/droidpad/ButtonView.java`
- Called `parent.notifyInputChanged()` immediately after `finaliseItemState()` in `onTouchEvent()` so button taps, releases, and slider/trackpad moves bypass the remaining sleep interval.

### `fastroller-android/src/uk/digitalsquid/droidpad/buttons/Item.java`
- Added `writeBinary(ByteBuffer buf)` to pack each 16-byte item directly into a big-endian `ByteBuffer` (kept existing `writeBinary(DataOutputStream os)` for compatibility).

### `fastroller-android/src/uk/digitalsquid/droidpad/serialise/BinarySerialiser.java`
- Added `HEADER_SIZE = 52`, `ITEM_SIZE = 16`, and a reusable `ThreadLocal<ByteBuffer>` (`PACKET_BUFFER`, `acquireBuffer(int)`).
- Rewrote `writeBinary()` and `writeHeader()` to serialize the full packet into one `ByteBuffer` and issue a single `out.write(buf.array(), 0, totalBytes)` + `out.flush()` per frame instead of dozens of synchronized `DataOutputStream` calls.
- Added null-safety check for `layout`.

### `fastroller-android/src/uk/digitalsquid/droidpad/Connection.java`
- Added `bufferedOutput.flush()` immediately after sending the `<MODE>...<SUPPORTSBINARY>\n` handshake line.
- Added null-safety check around `screenData.resetOverrides()`.
- Moved `inputReader.ready()` check **before** sleeping so `<BINARY>` and `<STOP>` commands take effect immediately.
- Replaced post-send `safeSleep()` with drift-compensated `System.nanoTime()` deadline pacing and `info.waitForNextSend(nextSendNs, earliestNs)` (minimum burst cooldown: `Math.min(intervalNs, 4_000_000L)` = 4 ms / max 250 Hz).

### `fastroller-android/src/uk/digitalsquid/droidpad/SecureConnection.java`
- Added null-safety check around `screenData.resetOverrides()`.
- Moved `clientMessages.poll()` check **before** sleeping so `CMD_STOP` reacts immediately.
- Replaced post-send `safeSleep()` with drift-compensated `System.nanoTime()` deadline pacing and `info.waitForNextSend(nextSendNs, earliestNs)` (minimum burst cooldown: `Math.min(intervalNs, 4_000_000L)` = 4 ms / max 250 Hz).

---

## 2. PC Client (`droidpad-pc`) — 10 Files Modified

### `droidpad-pc/src/lib/net/connection.hpp`
- Increased `CONN_BUFFER_SIZE` from `64` bytes to `4096` bytes so complete binary packets fit in a single `Read()` call.
- Added `size_t inDataPos` read cursor and `ReadExact(void *dest, size_t n)` declaration.

### `droidpad-pc/src/lib/net/connection.cpp`
- Initialized `inDataPos(0)` in `DPConnection` constructor.
- Updated `GetLine()`, `ParseFromNet()`, `PeekChar()`, and `GetBytes()` to advance `inDataPos` (O(1) consumption) and only clear/compact `inData` when drained or past `CONN_BUFFER_SIZE`, eliminating O(n) `substr()` shifts on every read.
- Implemented `ReadExact()` to copy directly into caller buffers.
- Updated `GetData()` binary path to read the header into a stack buffer, validate `header.numElements >= 0`, and read element bytes directly into a pre-sized vector without intermediate `std::string` allocations.

### `droidpad-pc/src/lib/net/secureConnection.hpp`
- Added `#include <vector>`, `ReadExact(void *buf, size_t len)`, and reusable `std::vector<char> elementsBuf`.

### `droidpad-pc/src/lib/net/secureConnection.cpp`
- Added socket headers (`<winsock2.h>` on Windows; `<sys/socket.h>`, `<netinet/in.h>`, `<netinet/tcp.h>` on Unix).
- Enabled `TCP_NODELAY` via `setsockopt()` on the fd returned by `BIO_get_fd(netBio, NULL)` immediately after `BIO_do_connect()`.
- Added missing `return START_SUCCESS;` at the end of `SecureConnection::Start()`.
- Implemented looping `ReadExact()` around `SSL_read()` to properly handle partial reads and throw cleanly on EOF/error.
- Updated `GetMode()` and `getSignature()` to use `ReadExact()`.
- Updated `GetData()` to use a stack `headerBuf`, validate `header.numElements >= 0`, and reuse `elementsBuf` (eliminates 2 `malloc`/`free` calls per packet and fixes memory leak on throw).

### `droidpad-pc/src/lib/output/outputSmoothBuffer.hpp`
- Lowered `TOUCHSCREEN_MOVING_AVG_NUM` from `10` to `2` (reduces moving-average delay ~5×).

### `droidpad-pc/src/lib/output/outputSmoothBuffer.cpp`
- Lowered `SLEEP_TIME` from `15` ms to `5` ms.
- Initialized `firstIteration(false)` in the constructor and added `return NULL;` at the end of `Entry()`.
- Stopped re-sending stale `MODE_MOUSE` deltas inside `Entry()` (eliminates overshoot and trailing drift after input stops) and updated `SendMouseData()` scaling to `/ 3` to preserve typical cursor speed.
- Updated `SendTouchData()` to forward `mgr->SendTouchData(touchCurrentSmoothed2, true)` immediately on arrival instead of waiting for the next timer tick.
- Guarded `Entry()`'s `MODE_ABSMOUSE` send with `if(firstIteration)` so unchanged positions aren't re-emitted.

### `droidpad-pc/src/lib/output/win32/winOutputs.cpp`
- Updated `SendMouseEvent()` and `SendAbsMouseEvent()` to append `INPUT` structs only for changed button states, non-zero wheel clicks, and non-zero/changed coordinates.
- Added early `if(count == 0) return true;` to skip redundant `SendInput()` calls and checked `SendInput(...) == count`.
- Tracked `hasPrevAbs`, `prevAbsX`, and `prevAbsY` in `SendAbsMouseEvent()`.

### `droidpad-pc/src/lib/output/linux/dpinput.h`
- Declared `dpinput_sync()`, `dpinput_sendPosNoSync()`, `dpinput_send2PosNoSync()`, `dpinput_sendNPosNoSync()`, `dpinput_sendButtonsNoSync()`, and `dpinput_sendButtonNoSync()`.

### `droidpad-pc/src/lib/output/linux/dpinput.c`
- Implemented `dpinput_sync()` and the five `*NoSync` functions.
- Refactored existing `dpinput_send*` helpers to delegate to `*NoSync` + `dpinput_sync()` to preserve backward compatibility.

### `droidpad-pc/src/lib/output/linux/outputMgr.cpp`
- Updated `SendJSData()`, `SendMouseData()`, `SendTouchData()`, and `SendSlideData()` to batch writes with `*NoSync` calls and emit a single `dpinput_sync(dpinput)` per frame.
- Skipped `REL_WHEEL` / `ABS_WHEEL` writes when wheel delta is `0`.

---

## 3. Windows Kernel HID Driver (`droidpad-pc-driver`) — 3 Files Modified

### `droidpad-pc-driver/sys/droidpad.h`
- Lowered `READ_REPORT_MILLIS` from `50` ms (20 Hz) to `4` ms (250 Hz fallback heartbeat).
- Declared `VOID dpCompletePendingReadReport(IN PDEVICE_EXTENSION devContext);`.

### `droidpad-pc-driver/sys/driver.c`
- Implemented non-paged `dpCompletePendingReadReport()` to retrieve and complete a queued `IOCTL_HID_READ_REPORT` immediately with the latest `devContext->inputs`.
- Fixed the pre-existing status check bug (`status = WdfIoQueueRetrieveNextRequest(...)`) and initialized `size_t bytesReturned = 0;`.
- Updated `dpEvtTimerFunction()` to delegate to `dpCompletePendingReadReport(devContext)`.

### `droidpad-pc-driver/sys/input.c`
- Called `dpCompletePendingReadReport(pDevContext)` in `dpEvtIoDeviceControl()` (`IOCTL_DP_SEND_INPUT_DATA`) immediately after `copyInputData()`, making joystick updates event-driven instead of waiting up to 50 ms for the timer tick.

---

## 4. Known Pre-Existing Issues (Not Changed)

- `fastroller-android/src/uk/digitalsquid/droidpad/buttons/AnalogueData.java`: `getGyroscope()` returns `accelerometer` instead of `gyroscope`.
- `fastroller-android/src/uk/digitalsquid/droidpad/BGService.java`: `gyroIntegrationTime - System.nanoTime()` produces a negative `timeDiff`.
- `droidpad-pc/src/lib/net/connection.cpp` (`DPConnection`): wxWidgets 2.8 `wxSocketClient` does not expose a portable `SetOption(TCP_NODELAY)`, so `TCP_NODELAY` on the PC side was only added in `SecureConnection` (Android already calls `setTcpNoDelay(true)` on both sockets).
- `fastroller-android/bin/classes/`: Original pre-existing compiled `.class` files in the workspace are Java major version 69 (unsupported by `d8`); APKs were compiled fresh from source.

---

## 5. Runtime Recommendations

- Set `updateinterval` in Android settings to `5`–`10` ms for lowest latency.
- Prefer **USB (ADB)** mode over Wi-Fi when possible.
- On a trusted local/USB link, insecure mode avoids SpongyCastle TLSv1 CPU overhead on Android.
- Rebuild and reinstall `Fastroller/droidpad-pc` and `Fastroller/droidpad-pc-driver` (in addition to installing `Fastroller.apk`) to get the full end-to-end latency improvement.


---

## v4.7.1 (2026-12-30) — Themed Auto-Hiding Scrollbars & QR Server Resilience

- **PC UI (`fastroller_gui.py`):**
  - Styled `Vertical.TScrollbar` and `Horizontal.TScrollbar` under `clam` using the active theme palette (`troughcolor=PANEL`, `background=BORDER`, `arrowcolor=MUTED`, hover/pressed `BORDER_HOVER`/`ACCENT`), live-recolored across all 6 themes (eliminates bright white scrollbars on dark themes).
  - Added `_bind_autohide_scrollbar()` across Connection, Controller, Community, and Help scroll containers so scrollbars hide cleanly whenever content fits and only appear when scrolling is actually needed.
  - QR card now detects if port `3146` failed to bind, retries binding on **Refresh IP**, and shows a clear same-Wi-Fi hint (disable mobile data/VPN/guest isolation if unreachable).
- **QR Server (`fastroller_qr.py`):**
  - Added `do_HEAD` support, `204 No Content` for `/favicon.ico`, explicit `allow_reuse_address = True`, and safe `OSError` guards around socket writes.
- **Version Sync (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`):**
  - Bumped PC & installer to `4.7.1` and Android to `versionCode="282"` / `4.7.1-fastroller`.
- **Latency impact:** `0 ms` (UI styling + idle HTTP handler only).


---

## v4.7.2 (2026-12-30) — Android 16 (API 36) Support

- **Android 16 SDK & Manifest (`AndroidManifest.xml`, `build-tools;36.0.0`, `platforms;android-36`):**
  - Bumped `targetSdkVersion` from `25` → `36` (Android 16), compiled directly against `android-36.jar` (Java 8 target, `--min-api 7` via `d8`).
  - Scoped `WRITE_EXTERNAL_STORAGE` with `android:maxSdkVersion="28"`.
  - Added `android:configChanges="orientation|screenSize|smallestScreenSize|keyboardHidden"` on `Buttons` so Android 16 large-screen/foldable rotation never interrupts an active controller session.
- **Android 14–16 Crash Fix (`Buttons.java`):**
  - Passed `Context.RECEIVER_NOT_EXPORTED` to both `registerReceiver()` calls (`statusReceiver` and `wifiReceiver`) on `Build.VERSION.SDK_INT >= 33`.
- **Android 15/16 Mandatory Edge-to-Edge (`EdgeToEdgeHelper.java` + all Activities):**
  - Added zero-dependency `EdgeToEdgeHelper` padding `android.R.id.content` by `WindowInsets.Type.systemBars() | displayCutout()` on API 30+ (fallback to `getSystemWindowInset*()` on API 20–29), skipping embedded `TabActivity` children automatically so tabs never double-pad.
  - Added light/dark status & navigation bar icon appearance (`APPEARANCE_LIGHT_STATUS_BARS` / `APPEARANCE_LIGHT_NAVIGATION_BARS`) matching the active theme.
  - Upgraded `Buttons.java` fullscreen mode to `WindowInsetsController` (`BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE`) + `LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES` on API 28/30+.
- **Low-Latency Wi-Fi Lock (`BGService.java`, `Buttons.java`):**
  - Upgraded `WIFI_MODE_FULL_HIGH_PERF` (deprecated in API 29) → `WIFI_MODE_FULL_LOW_LATENCY` on Android 10–16.
- **Java 11+ / API 33+ Compatibility (`DNSOutgoing.java`):**
  - Changed `void writeBytes(byte data[])` → `public void writeBytes(byte data[])` to satisfy `ByteArrayOutputStream.writeBytes(byte[])` override visibility.
- **Version Sync (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`):**
  - Bumped to `4.7.2` (`versionCode="283"`, `4.7.2-fastroller`).
- **Latency impact:** `0 ms` (or **lower Wi-Fi jitter** on Android 10–16 via `WIFI_MODE_FULL_LOW_LATENCY`).


---

## v4.7.3 (2026-12-30) — Mic Permission Settings Popup, Status Overlay Fix, Wake Locks & VB-CABLE Clarity

- **Mic Permission Popup → App Settings (`MicStreamer.java`, `MicActivity.java`, `Buttons.java`, `DroidPad.java`):**
  - Added `MicStreamer.promptPermissionOrSettings()` and `handlePermissionResult()`: first tap shows the system `RECORD_AUDIO` prompt; if denied (or permanently denied), pops **"Microphone Permission Required"** with an **Open Settings** button linking directly to `ACTION_APPLICATION_DETAILS_SETTINGS`.
  - Fixed `TabActivity` callback routing by forwarding `onRequestPermissionsResult()` in `DroidPad.java` so permission prompts from the **Mic** tab actually fire the callback.
- **Connection Status Overlay Fix (`BGService.java`, `Buttons.java`):**
  - Added `intent.setPackage(getPackageName())` to `broadcastState()` and `broadcastAlert()` so Android 14–16 `RECEIVER_NOT_EXPORTED` receivers never drop updates.
  - Added `BGService.getConnectedPc()` and passed it in `Buttons.onServiceConnected()` / `onResume()`.
  - Called `connectionContainer.clearAnimation()` and updated text before animating in `updateStatus()` so `"Waiting for connection..."` never sticks on screen after connecting.
- **Keep Phone Awake While Mic / App Is Active (`MicStreamer.java`, `MicActivity.java`, `Buttons.java`):**
  - `MicStreamer` acquires a `PARTIAL_WAKE_LOCK` + `WIFI_MODE_FULL_LOW_LATENCY` (API 29+) `WifiLock` while streaming and releases both on `stop()` — audio keeps streaming even if the screen locks.
  - Added **"Keep screen on while Mic is running"** checkbox (default ON, targets parent `TabActivity` window so it works on HyperOS / Android 15–16!).
  - Added `FLAG_KEEP_SCREEN_ON` in `Buttons.java` alongside the legacy wake lock.
- **VB-CABLE Labeling & Explanation (`fastroller_mic.py`, `fastroller_gui.py`):**
  - Updated dropdown label to `VB-CABLE (mic bridge → pick CABLE Output)` and clarified in the Mic tab why Windows shows both `CABLE Input` (Playback) and `CABLE Output` (Recording).
- **Version Sync (`AndroidManifest.xml`, `fastroller_pc.py`, `Fastroller-Setup.iss`):**
  - Bumped to `4.7.3` (`versionCode="284"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` over USB; steadier Wi-Fi audio when screen dims/locks thanks to `PARTIAL_WAKE_LOCK` + `WIFI_MODE_FULL_LOW_LATENCY`.


---

## v4.7.4 (2026-12-30) — Larger MIC Pill, Removed Bottom-Right Menu Button & Whole-App Stay Awake

- **Larger MIC & Link Pills (`res/layout/buttons.xml`):**
  - Enlarged `micOverlayBtn` (`13sp`, `14dp`×`7dp` padding, `minHeight="36dp"`, `8dp` margins) and `linkBadge` (`12sp`, `10dp`×`7dp` padding, `minHeight="36dp"`) so toggling MIC mid-race is effortless.
- **Removed Bottom-Right Calibrate/Stop Button (`res/layout/buttons.xml`, `Buttons.java`):**
  - Removed `softMenuButton` and its click/visibility handlers since Android's Back gesture/button cleanly disconnects and exits the layout (`Buttons.onDestroy()` stops `BGService`).
- **Whole-App Stay Awake (`EdgeToEdgeHelper.java`, `MicActivity.java`):**
  - Added `FLAG_KEEP_SCREEN_ON` in `EdgeToEdgeHelper.apply()` so every screen in Fastroller (Home tabs, Community, Custom Layout Maker, Settings, About, Web, Mic, Controller) stays awake while open.
  - Removed the now-redundant per-Mic checkbox from `MicActivity.java`.
- **Version Sync (`AndroidManifest.xml`, `fastroller_pc.py`, `Fastroller-Setup.iss`):**
  - Bumped to `4.7.4` (`versionCode="285"`, `targetSdk="36"`).
- **Latency impact:** `0 ms`.


---

## v4.7.5 (2026-12-30) — Dynamic About Dialog Version

- **Android (`SettingsMenu.java`, `res/xml/settingsmenu.xml`):**
  - Replaced hardcoded `"Fastroller v3.3.3"` inside the **About Fastroller** dialog with `AppUpdater.getCurrentVersionName(SettingsMenu.this)` (matching the dynamic summary already shown in Settings).
  - Removed stale hardcoded `"Version 3.3.3"` fallback text from `res/xml/settingsmenu.xml`.
- **Version Sync (`AndroidManifest.xml`, `fastroller_pc.py`, `Fastroller-Setup.iss`):**
  - Bumped to `4.7.5` (`versionCode="286"`, `targetSdk="36"`).
- **Latency impact:** `0 ms`.


---

## v4.7.6 (2026-12-30) — Android Connect Page & Clean Version Name

- **Clean Version Name (`AndroidManifest.xml`):**
  - Dropped the `-fastroller` suffix from `android:versionName` → now cleanly `"4.7.6"` (`versionCode="287"`, `targetSdk="36"`).
- **Dedicated Android Connection Tab (`ConnectActivity.java`, `DroidPad.java`, `AndroidManifest.xml`):**
  - Added **Connect** as the 6th top-level tab with swipe/PowerPoint Push transitions and single-line tab sizing (`8.5sp`).
  - Displays live **Phone Wi-Fi IP** (with **Copy IP** & **Refresh** buttons), **USB Connection & Debugging Guide** with a direct **Open Developer Options** button, and **Wi-Fi Connection Guide** (including QR pairing & auto-fallback tip).
- **Moved Developer Options out of Settings (`SettingsMenu.java`, `res/xml/settingsmenu.xml`):**
  - Removed the duplicate `Developer Options (USB Debugging)` entry from Settings and updated the telemetry summary accordingly.
- **Version Sync (`fastroller_pc.py`, `Fastroller-Setup.iss`):**
  - Bumped to `4.7.6`.
- **Latency impact:** `0 ms`.


---

## v4.7.7 (2026-12-30) — Connect Tab First (Android) & Raised Bookmark Tabs (PC)

- **Android (`DroidPad.java`):**
  - Moved **Connect** to the front (first tab, matching PC): `Connect | Joystick | Mouse | Slide | Mic | Hub`.
- **PC (`fastroller_gui.py`):**
  - Inverted and raised the active `TNotebook.Tab` (`selected` padding `(18, 10)`, `expand=(2, 4, 2, 0)`, `background=ACCENT`, `foreground=on_acc` vs unselected `(16, 6)`, `PANEL`/`MUTED`, hover `CARD`/`FG`) so the active tab rises taller like an open bookmark across all 6 themes instead of looking smaller than inactive tabs.
- **Version Sync (`AndroidManifest.xml`, `fastroller_pc.py`, `Fastroller-Setup.iss`):**
  - Bumped to `4.7.7` (`versionCode="288"`, `targetSdk="36"`).
- **Latency impact:** `0 ms`.


---

## v4.7.8 (2026-12-30) — Fixed Phantom Black Bars Inside Embedded Tabs & IP Contrast

- **Android Embedded Tab Bar Fix (`EdgeToEdgeHelper.java`):**
  - Android 15/16 (`targetSdk=36`) attached phantom `android.R.id.statusBarBackground` and `android.R.id.navigationBarBackground` views to embedded `TabActivity` child `DecorView`s (`Connect`, `Mic`, `Hub`), drawing two solid black horizontal stripes across tab content.
  - Added `hideEmbeddedSystemBarViews()` (sets transparent color, hides both overlay views, plus `OnHierarchyChangeListener` + `post()` guard so they stay hidden even if re-attached later).
- **Connect Tab IP Readability (`ConnectActivity.java`):**
  - Changed the Wi-Fi IP text color from `accent` (low contrast on `Soft Dark`) to `fg` (`24sp` bold monospace) so it pops cleanly on all 6 themes.
- **Version Sync (`AndroidManifest.xml`, `fastroller_pc.py`, `Fastroller-Setup.iss`):**
  - Bumped to `4.7.8` (`versionCode="289"`, `targetSdk="36"`).
- **Latency impact:** `0 ms`.


---

## v4.7.9 (2026-12-30) — Completely Removed Child DecorView Bar Views in Tabs

- **Android (`EdgeToEdgeHelper.java`):**
  - Cleared `FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS`, disabled status/nav bar contrast enforcement (API 29+), enabled `setDecorFitsSystemWindows(false)` (API 30+), returned `WindowInsets.CONSUMED` on child `TabActivity` `DecorView`s, set `vg.setWillNotDraw(true)`, and physically called `removeView()` on any `statusBarBackground` / `navigationBarBackground` views.
  - Verified live via `adb shell dumpsys activity top` on Redmi Note 13 5G: zero `statusBarBackground` or `navigationBarBackground` views remain inside the embedded `Connect` `DecorView`.
- **Version Sync (`AndroidManifest.xml`, `fastroller_pc.py`, `Fastroller-Setup.iss`):**
  - Bumped to `4.7.9` (`versionCode="290"`, `targetSdk="36"`).
- **Latency impact:** `0 ms`.


---

## v4.8.0 (2026-12-30) — Real 3D Top-Edge Laser Ray, 4-Corner Projector Calibration & Gyro Steering Removal

- **Removed Gyro Steering (kept Accelerometer):**
  - Removed the `Gyro Steering (Wheel)` option from the PC Controller tab (`fastroller_gui.py`) and `apply_steering_override()` (`fastroller_pc.py`). Old saved `"gyro"` configs auto-switch to drift-free `"accel"`.
  - Stopped registering `Sensor.TYPE_GYROSCOPE` in Joystick mode (`BGService.java`) to save phone CPU/battery while racing.
- **Real 3D Top-Edge Laser Ray (`BGService.java`, `AnalogueData.java`, `BinarySerialiser.java`, `Connection.java`, `SecureConnection.java`):**
  - Uses hardware-fused `Sensor.TYPE_GAME_ROTATION_VECTOR` (zero magnetometer interference near monitors/PCs; falls back to `TYPE_ROTATION_VECTOR` / legacy gyro) to compute the exact **3D unit ray straight out of the phone's top center edge (`+Y` axis, mic jack/earpiece)**.
  - Packed as three `int16` components (`0.0017°` precision) + `0x5259` (`"RY"`) marker inside existing unused `DPAD` header bytes `44..51` — zero extra bytes, zero conflict with UDP `seq` (`40..43`), 100% backward compatible.
- **4-Corner Projector Homography & 2-Corner Tangent-Plane Calibration (`fastroller_pc.py`, `fastroller_gui.py`):**
  - Added pure-Python `8×8` projective homography solver (`_solve_homography_8x8`) + `map_ray_to_abs()`.
  - **4-Corner Mode (`TL → TR → BR → BL`, default):** cancels 100% of perspective/keystone distortion even when standing **45° off to the side** of a projector screen (unit-tested: exact `err=(0,0)` on TL/TR/BR/BL/Center!).
  - **2-Corner Quick Mode (`TL → BR`):** exact `tan(θ)` ray–plane intersection immune to wrist roll/twist.
  - Persists `pointer_cal_mode` and `pointer_cal_rays` per player slot in `settings.json`.
- **Version Sync (`AndroidManifest.xml`, `fastroller_pc.py`, `Fastroller-Setup.iss`):**
  - Bumped to `4.8.0` (`versionCode="291"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` (packed into existing unused header bytes; saves CPU/battery in Joystick mode).


---

## v4.8.1 (2026-12-31) — Dedicated Slideshow & Laser Tab + Custom Color Picker

- **Dedicated `Slideshow` Tab (PC — `fastroller_gui.py`):**
  - Moved all Slideshow Laser Pointer controls off the `Controller` tab into a clean, presentation-ready **`Slideshow`** tab (no Xbox/gaming UI visible when presenting!).
  - Added **6 one-click color swatches** (`Red`, `Green`, `Cyan`, `Yellow`, `Magenta`, `White`), a **`Pick Color...`** native Windows color wheel (`tkinter.colorchooser`) supporting **any `#rrggbb` hex color**, a live glowing dot preview, `Laser Radius`, `Pointer Stability %`, **`Preview Laser`**, **`Calibrate Pointer (4-Corner Projector)`**, **`Re-center Beam`**, and a concise presenter checklist.
- **Custom Hex Glow Renderer (`_resolve_laser_palette`):**
  - Preset names use curated palettes; any custom `#rrggbb` hex color auto-generates a 4-layer glowing laser halo on the click-through Windows overlay.
- **Calibration UX Fixes:**
  - Shows a clear **`⚠ Phone NOT connected! Connect in Slideshow / Pointing Mouse first.`** warning inside the calibration wizard when idle.
  - Accurately distinguishes **`4-Corner Projector 3D Ray ✓`**, **`2-Corner 3D Ray ✓`**, and **`Legacy Gyro ✓`**.
- **Version Sync (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`):**
  - Bumped to `4.8.1` (`versionCode="292"`, `targetSdk="36"`).
- **Latency impact:** `0 ms`.


---

## v4.8.2 (2026-12-31) — Cleaned Up Controller Tab

- **PC (`fastroller_gui.py`):**
  - Removed the redundant `Calibrate Pointer` & `Re-center` buttons from the **Controller** tab player bar (now live exclusively on the **Slideshow** tab).
  - Removed the `"· 3D Gyro used for Laser & Air Mouse"` note from the **Controller** tab steering card.
- **Version Sync (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`):**
  - Bumped to `4.8.2` (`versionCode="293"`, `targetSdk="36"`).
- **Latency impact:** `0 ms`.

---

## v4.9.0 (2026-12-31) — Phone Webcam (Unity Capture) + Simultaneous Mic & Layout Maker Cleanup

- **Phone Webcam via Unity Capture (MIT license, zero extra pip dependencies):**
  - **PC (`fastroller-pc/fastroller_cam.py`, `fastroller_gui.py`):**
    - Added dedicated **`Webcam`** tab with live preview (auto-paused when tab is hidden), Start/Stop Webcam, **`Front` / `Back`** camera switch, **`Torch`** toggle (back camera), **Resolution selector (`480p` / `720p` default / `1080p`)**, horizontal **`Mirror`** checkbox (default ON), and **simultaneous `Start Mic` / `Mute` controls** synced with the Mic tab.
    - Pure Win32 `ctypes` + built-in `gdiplus.dll` JPEG decoder + direct **Unity Capture** shared-memory IPC (`Fastroller Webcam`) so Zoom, Google Meet, Discord, Teams, and OBS see your phone as a real webcam.
    - Dedicated TCP port **`3147`** + local MJPEG HTTP stream **`http://127.0.0.1:3148/cam`** (OBS Browser Source ready, works even without installing the virtual camera driver).
    - Bundled MIT-licensed `UnityCaptureFilter64.dll`, `UnityCaptureFilter32.dll`, and `LICENSE-MIT.txt` inside `Fastroller-Setup.exe` with 1-click **`Install Virtual Camera`** (1 UAC prompt).
  - **Android (`CamStreamer.java`, `CamActivity.java`, `DroidPad.java`, `AndroidManifest.xml`):**
    - Added **`Cam`** tab (`Connect | Pad | Mouse | Slide | Mic | Cam | Hub`; shortened `Joystick` → `Pad` so all 7 tabs fit on one row).
    - Live camera preview with Start/Stop Webcam, simultaneous **Mic ON/OFF** toggle, Front/Back flip, Torch, and `480p` / `720p` (default) / `1080p` selector.
    - Added `CAMERA` runtime permission flow opening App Settings if needed, plus `PARTIAL_WAKE_LOCK` + `WIFI_MODE_FULL_LOW_LATENCY`.
- **Removed Steering Gyro from Custom Layout Maker:**
  - Removed the Gyro Steering toggle from both PC (`fastroller_gui.py`) and Android (`LayoutEditorActivity.java`) Layout Makers — steering always uses drift-free accelerometer tilt.
  - Added null-guard on `gyroToggleDrawerBtn` in `LayoutEditorActivity.java` when loading saved layouts.
- **Version Sync (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`):**
  - Bumped to `4.9.0` (`versionCode="294"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` on controller/steering path (Webcam runs on dedicated TCP port `3147` and its own thread/GDI+ decoder, completely separate from controller port `3141` and mic port `3145`; preview PNG encoding stops automatically whenever the Webcam tab is not visible).

---

## v4.9.1 (2026-12-31) — Front Screen Flash, Mirror Fix & Preview Aspect/Rotation Fix

- **Front Camera White-Screen Flash (`CamActivity.java`, `CamStreamer.java`, `fastroller_gui.py`):**
  - Enabled the `Flash` / `Torch` button on the **Front** camera (still **OFF by default**).
  - Toggling Front Flash ON opens a full-screen pure white overlay (`#FFFFFF`) at 100% screen brightness with a dark **`Turn Off Flash`** button at the bottom while the webcam stream keeps running. Works from both the phone button and PC button; auto-dismisses when switched off, switching cameras, stopping webcam, or leaving the `Cam` tab.
  - Back camera continues to use the real hardware LED flash.
- **Mirror Fix + Rotate Control (`fastroller_cam.py`, `fastroller_gui.py`):**
  - Fixed **`Mirror horizontally (selfie view)`** so it now immediately mirrors both the **PC live preview** and the **Unity Capture virtual camera output** (baked directly in GDI+ without relying on the driver mirror flag).
  - Added a **`Rotate: 0° / 90° / 180° / 270°`** button on the PC Webcam tab (default `0°` landscape) for vertical/portrait phone mounts.
- **Phone Preview Aspect Ratio & Orientation Fix (`CamActivity.java`, `CamStreamer.java`):**
  - Fixed the stretched/squished phone preview (`SurfaceView` now matches the camera sensor's true aspect ratio centered inside a black frame instead of a fixed landscape box).
  - Added `OrientationEventListener` in `CamActivity` so the phone preview stays upright whether you hold the phone portrait or sideways (even with Auto-Rotate turned off).
- **Version Sync:** Bumped to `4.9.1` (`versionCode="295"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` on controller/steering latency (front flash is a static white overlay; GDI+ `RotateFlip` adds <0.3 ms on the webcam thread only).

---

## v4.9.2 (2026-12-31) — Adaptive Webcam Preview Aspect & Multi-Touch Trackpad Gestures

- **Orientation-Aware Webcam Preview (`CamActivity.java`, `CamStreamer.java`):**
  - `SurfaceView` now adapts its aspect ratio automatically to match the active `displayOrientation` (`9:16` in portrait, `16:9` in landscape, `4:3` at `480p`) using `FIT_CENTER` scaling — zero horizontal or vertical stretching in any orientation.
- **Multi-Touch Trackpad Gestures (`fastroller_pc.py`, `TouchPanel.java`):**
  - **Two-finger scroll (vertical & horizontal):** Natural laptop-style scrolling (`MOUSEEVENTF_WHEEL` / `MOUSEEVENTF_HWHEEL`) with smooth fractional accumulation.
  - **Two-finger pinch-to-zoom:** Spread/pinch emits `Ctrl + MouseWheel` (works in browsers, VS Code, PDF viewers, Photoshop, Figma, Windows Photos, etc.) with hysteresis so scrolling doesn't accidentally trigger zoom.
  - **Two-finger tap:** Fires a **Right-click** pulse; lifting from multi-touch never triggers an accidental left-click or cursor jump.
- **Cleaner Trackpad Layout (`App.java`):**
  - Removed the redundant mini scroll pad underneath the main Trackpad surface and expanded the main Trackpad (`8×4` on an `8×6` grid) with clean full-height **`Left`**, **`Middle`**, and **`Right`** buttons below.
- **Version Sync:** Bumped to `4.9.2` (`versionCode="296"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` (uses the existing dual-finger `tp_f1`/`tp_f2` fields already sent in every DPAD packet — zero extra bytes or protocol changes).

---

## v4.9.3 (2026-12-31) — Trackpad Idle Drift Fix

- **Trackpad Idle Drift Fix (`fastroller_pc.py`):**
  - Fixed a regression from `v4.9.2` where removing the redundant mini scroll strip changed the Trackpad element count from `3` → `2`, causing idle frames (`tp_f1 is None`) to fall through into the accelerometer tilt branch (`len(frame.axes) >= 2`) and drift the cursor while resting on a table.
  - Now guards the tilt fallback behind `len(frame.touchpad) < 2`, keeping Trackpad layouts rock-solid and zero-drift whenever no finger is touching (Simple Mouse tilt layouts continue to work normally).
- **Version Sync:** Bumped PC & installer to `4.9.3` (Android APK stays `v4.9.2`, unchanged).
- **Latency impact:** `0 ms`.

---

## v4.9.4 (2026-12-31) — Pixel-Smooth Trackpad Scrolling & Coasting Inertia

- **High-Resolution Sub-Notch Scrolling (`fastroller_pc.py`):**
  - Added `wheel_raw` / `hwheel_raw` parameters to `WinInput.send_mouse()` so Trackpad two-finger scrolling sends smooth sub-notch deltas (`±1..±40` per frame) instead of chunky discrete `120`-unit wheel clicks (= 3-line jumps).
  - Works natively with Windows 10/11 smooth scrolling across Chrome, Edge, Firefox, VS Code, Electron apps, Office, and PDF viewers.
- **Coasting Inertia:**
  - Tracks EMA scroll velocity while dragging; flicking and lifting your fingers glides smoothly to a stop (`exp(-dt * 6.5)` decay).
  - Touching the trackpad again cancels inertia immediately so scrolling stays locked to your hand.
  - Slightly gentler pinch-to-zoom threshold (`0.075`) keeping discrete `Ctrl + Wheel` clicks for broad app compatibility.
- **Version Sync:** Bumped PC & installer to `4.9.4` (Android APK stays `v4.9.2`, unchanged).
- **Latency impact:** `0 ms` (runs inside the existing mouse packet loop; no extra threads, timers, or wire bytes).

---

## v4.9.5 (2026-12-31) — Precision + Velocity-Accelerated Trackpad Scrolling

- **MacBook / Precision Touchpad Scroll Curve (`fastroller_pc.py`):**
  - Replaced constant linear scroll gain with a continuous EMA-smoothed velocity curve: `clamp(0.60 + 0.45 * (speed ** 1.45), 0.60, 4.5)`.
  - **Slow drags** scale down to `~0.6–0.7×` for crisp, line-by-line precision and stop cleanly with zero unwanted coasting.
  - **Fast flicks** accelerate smoothly up to `4.5×` and glide longer (`exp(-dt * 5.2)` decay) so flying through long pages/PDFs feels effortless.
- **Version Sync:** Bumped **all** targets (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`) together to `4.9.5` (`versionCode="298"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` (pure math inside the existing mouse packet loop; zero extra threads or wire bytes).

---

## v5.0.0 (2026-12-31) — Modern Navigation Redesign (PC Left Sidebar + Android Bottom Bar & Slide-Out Drawer)

- **PC — Permanent Left Vertical Sidebar (`fastroller_gui.py`):**
  - Replaced the crowded top bookmark tab bar with a sleek **186 px permanent vertical left sidebar** grouped into clean sections:
    - **PLAY:** `Connection`, `Controller`, `Layout Maker`, `Community`
    - **PRESENT:** `Slideshow`
    - **MEDIA:** `Microphone`, `Webcam`
    - **MORE:** `Help & Guides`
  - Features active left accent indicator bar, hover highlights, full theme switching across all 6 themes, and zero-flicker `tkraise()` page switching (frees vertical space on 1080p screens!).
  - Ready for upcoming `Keyboard`, `PC Files`, `PC Speaker`, and `Stylus Board` pages without ever crowding a tab bar.
- **Android — Bottom Bar (Top 4 + `☰ More`) & Slide-Out Left Drawer (`main2.xml`, `DroidPad.java`):**
  - Hid the crowded 7-tab top `TabWidget` and added a thumb-friendly **`56 dp` Bottom Navigation Bar**: **`Connect | Pad | Mouse | Slide | ☰ More`**.
  - Added a smooth animated **Slide-Out Left Drawer** (`260 dp` wide) with dimmed backdrop tap-to-close, Android Back button support, version header, and grouped sections (`PLAY`, `PRESENT`, `MEDIA`, `APP` — matching PC's exact mental model).
  - Horizontal PowerPoint-push swipe seamlessly switches across the Top 4 bottom-bar pages; `☰ More` lights up whenever a drawer page (`Microphone`, `Webcam`, `Community Hub`) is active.
  - Preserves 100% of existing `TabActivity` child views, permission forwarders, and `EdgeToEdgeHelper` bar fixes.
- **Version Sync:** Bumped **all** targets (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`) together to **`5.0.0`** (`versionCode="299"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` (UI navigation shell only — zero changes to `DPAD` input processing, threads, or network ports).

---

## v5.0.1 (2026-12-31) — Standalone Connection, Right-Side Drawer & Live MRU Bottom Bar

- **Standalone `Connection` Item (PC & Android):**
  - Moved `Connection` out of `PLAY` to the very top of both the **PC left sidebar** and the **Android navigation drawer**, separated by a subtle divider line since connection is global across every mode.
- **Right-Side Slide-Out Drawer (Android — `main2.xml`, `DroidPad.java`):**
  - Anchored the drawer to the **right edge** (`layout_gravity="right"`) so it opens directly above the bottom-right **`☰ More`** button with a mirrored right-edge accent indicator.
- **Smart Live MRU Bottom Bar (Android — `DroidPad.java`):**
  - Slot 0 is **permanently `Connect`**; slot 4 is **`☰ More`**.
  - Slots 1–3 automatically show your **3 most recently used pages** (persisted in `SharedPreferences`). Opening a page not currently on the bar (e.g. `Cam`, `Mic`, `Hub`) swaps out the **least recently used** slot **in place** so the other buttons never shuffle around.
  - Horizontal PowerPoint-push swipe automatically follows the **live bottom bar order**.
- **Version Sync:** Bumped **all** targets (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`) together to **`5.0.1`** (`versionCode="300"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` (navigation UI only).

---

## v5.0.2 (2026-12-31) — Swipe Direction Fix & Animated `More` Sidepanel

- **Fixed Reversed Swipe Animation (`DroidPad.java`):**
  - `switchTabWithPush()` previously computed `dir` from raw `TabHost` index (`targetIdx > curIdx`) instead of the live MRU bottom-bar slot order, causing swapped tabs (e.g. `Cam` → `Pad`) to slide in from the wrong side.
  - Now passes explicit `dir` from bottom-bar position (`+1` for next from right, `-1` for prev from left) and tracks `lastBarPos` in `onTabChanged()`.
- **Smooth Animated `☰ More` Sidepanel (`DroidPad.java`):**
  - Fixed first-open drawer jump by setting initial `translationX` before showing and launching the `220 ms` slide animation via `drawer.post(...)`.
  - **Swipe LEFT** past the rightmost bottom-bar tab smoothly slides open the `☰ More` right sidepanel.
  - **Swipe RIGHT** anywhere on the open drawer smoothly slides it closed (`190 ms` accelerate ease-out + backdrop fade).
- **Version Sync:** Bumped **all** targets (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`) together to **`5.0.2`** (`versionCode="301"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` (UI animations only).

---

## v5.0.3 (2026-12-31) — Stationary Tab When Pulling `☰ More` Drawer

- **Android (`DroidPad.java`):**
  - Swiping left on the rightmost bottom-bar tab now keeps the underlying tab **completely stationary** (`translationX = 0`) and drags **only** the `☰ More` right-side panel + dimmed backdrop directly under your finger (no more tab wiggle/bounce before the drawer opens).
- **Version Sync:** Bumped **all** targets (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`) together to **`5.0.3`** (`versionCode="302"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` (UI touch gesture only).

---

## v5.1.0 (2026-12-31) — Instant Photo Snap (Clipboard + Custom Folder)

- **Instant Photo Snap (`fastroller_cam.py`, `CamStreamer.java`, `CamActivity.java`, `fastroller_gui.py`):**
  - Added full-resolution photo capture over existing port **`3147`** using a new **`FSNP`** packet signature (zero extra ports, zero extra pip packages).
  - Trigger from either the PC **`Snap Photo`** button or the Android **`Snap Photo to PC`** button (uses `camera.takePicture()` with live-frame fallback and automatically resumes webcam streaming right after).
  - **Optional Copy to Clipboard (`Ctrl+V`):** Pure Win32 `ctypes` `CF_DIB` clipboard copy via built-in `gdiplus.dll` (works in WhatsApp, Discord, PowerPoint, Word, OneNote, Paint, etc.).
  - **Optional Save to Folder:** Default `%USERPROFILE%\Pictures\Fastroller\Fastroller_YYYY-MM-DD_HH-MM-SS.jpg`, changeable with **`Browse...`** + **`Open`** button. Both options saved in `settings.json`.
  - Respects PC `Rotate` setting without mirroring text/whiteboards.
- **Discoverable Menu Naming:**
  - Renamed PC left sidebar entry `Webcam` → **`Camera`** (`"Phone Camera (Webcam & Photo Snap)"`).
  - Renamed Android drawer entry `Webcam` → **`Camera & Photo`** (short bottom-bar MRU slot stays `Cam`).
- **Version Sync:** Bumped **all** targets (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`) together to **`5.1.0`** (`versionCode="303"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` on controller/steering latency (runs on dedicated camera port `3147` and camera thread; snapping a photo only pauses video preview for ~200 ms).

---

## v5.1.1 (2026-12-31) — OneDrive Pictures Fix, `Space` Snap, Auto-Connect & Snipping-Tool Toast

- **Fixed Save Folder Resolution (`fastroller_cam.py`):**
  - On Windows systems where **Pictures** is redirected (e.g. `OneDrive\Pictures`), `~/Pictures/Fastroller` pointed to an unmonitored local folder instead of the real Pictures library.
  - Now resolves Windows' real Pictures folder via `SHGetFolderPathW(CSIDL_MYPICTURES)` (so photos appear right inside `Pictures\Fastroller` in File Explorer).
- **Consistent `Camera / Photo` Naming (PC & Android):**
  - PC sidebar, PC header, Android right drawer, and Android Camera title all now use **`Camera / Photo`** (bottom-bar MRU slot stays short `Cam`).
- **`Space` Key Shortcut & Auto-Connect (`fastroller_gui.py`, `fastroller_cam.py`):**
  - Pressing **`Space`** on the **Camera / Photo** tab snaps immediately (ignored while typing in text fields).
  - Clicking **`Snap Photo (Space)`** while the webcam isn't running yet now **auto-connects port `3147` and snaps automatically** once connected.
- **Snipping-Tool-Style Photo Notification Toast (`fastroller_gui.py`, `fastroller_cam.py`):**
  - Pops up in the bottom-right corner above the taskbar with a **real clickable photo thumbnail**, status summary (`Saved` / `Copied (Ctrl+V)`), **`Open Folder`** button, **`✕`** close button, and 5.5 s auto-dismiss — works from any tab or even when minimized to tray.
- **Version Sync:** Bumped **all** targets (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`) together to **`5.1.1`** (`versionCode="304"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` on controller/steering latency.

---

## v5.1.2 (2026-12-31) — Zero-Black-Bar `TextureView`, Auto-Orientation (`FROT`) & `Camera & Photo` Naming

- **Zero Black Bars & Always-Upright Phone Preview (`CamActivity.java`, `CamStreamer.java`):**
  - Replaced letterboxed `SurfaceView` with a full-width edge-to-edge **`TextureView`** using a `CENTER_CROP` + real-world gravity rotation `Matrix`.
  - **Zero side black bars** and **zero stretching** in portrait OR when rotated sideways.
  - Rotates instantaneously with your wrist (no camera restart or black flash!) so you always see yourself upright and selfie-facing.
- **Automatic PC Orientation & Selfie Mirror (`CamStreamer.java`, `fastroller_cam.py`):**
  - Sends a lightweight 12-byte **`FROT`** packet whenever physical phone tilt or Front/Back camera changes (using the official Android `CameraInfo` rotation formula).
  - PC automatically rotates live webcam video, preview, and snapped photos to stay **always upright**, and keeps the **front camera mirrored** (`mirror=True`) so you always face yourself on PC too.
- **Naming Convention (`&` = both work together, `/` = alternatives):**
  - Updated back to **`Camera & Photo`** consistently across PC sidebar, PC card header, Android right drawer, and Android Camera screen.
- **Version Sync:** Bumped **all** targets (`fastroller_pc.py`, `Fastroller-Setup.iss`, `AndroidManifest.xml`) together to **`5.1.2`** (`versionCode="305"`, `targetSdk="36"`).
- **Latency impact:** `0 ms` on controller/steering latency (`FROT` is a single 12-byte packet sent only when phone orientation or lens changes).
