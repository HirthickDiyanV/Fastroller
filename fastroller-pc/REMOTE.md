# Remote Connect (beta) and PC power

Both features start off. The PC must be awake with Fastroller running. Pair one phone per Windows user. Use **Forget phone** on the PC to revoke access before pairing a different device.

## Pairing

1. On the PC, choose a free player slot in Connection, then **Remote Connect**. Select the permissions you want and click **Enable Remote Connect / Apply**. For offline power controls alone, choose **Local power only** instead.
2. Scan the private QR with a trusted scanner that opens Fastroller links, or use **Pair PC** in the phone's Connect tab to type the displayed 32-character key. Do not share the key, screenshots or scan history. The QR contains a long-term credential. Initial approval expires in two minutes. Use only trusted devices and keep both clocks synchronized.
3. Choose **Connect** for internet use or **Local only** for power over the LAN. Enter the PC's private IPv4 address for local Wi-Fi. For USB, select USB on the PC before enabling power and enter 127.0.0.1 on the phone. USB requires authorized ADB and reverse forwarding on port 3146.
4. Compare the six characters shown on the phone and PC. Approve only if they match. Fastroller saves one key under Windows DPAPI and in Android app-private storage. On later sessions enable the feature on the PC and tap **Connect** on the phone. Close the PC settings dialog to keep it active. **Turn off** ends access and cancels pending timers.
5. Open a controller, mouse or slides layout. The PC retries until the service is available. To use the microphone or webcam, allow the corresponding option on both ends and start its service on the phone and PC. Start the remote webcam before taking photos. Disconnect the existing USB or Wi-Fi controller session before switching the same player to Remote.

## Power controls

Tap the power icon beside the Wi-Fi address. Lock, sleep, hibernate, restart and shutdown use a 10-second delay. Timed shutdown offers 15, 30 or 60 minutes. Cancel on the phone or in the PC dialog. Timers are managed by the app and require it to remain running. A new action replaces the previous one. Save work first. Windows may decline a command, including hibernation if unsupported. Wake PC sends a local Wake-on-LAN broadcast and requires a compatible, configured network adapter and firmware.

Local commands use time-limited HMAC-SHA256 authentication with a replay check on the QR HTTP server. Local messages are authenticated but not encrypted. Never forward Fastroller ports to the public internet.

## Network and limitations

The opt-in beta uses Windows Edge in a temporary headless profile, Android System WebView (Android 8 or newer), [IoT Bhai public MQTT](https://iotbhai.io/free-public-mqtt-broker/) for encrypted session negotiation and Google STUN for address discovery. Third parties can see connection metadata. No Fastroller account or paid service is required. The public test broker offers no availability guarantee. The MQTT connection closes after WebRTC opens. Only the private controller, audio, camera and control channels carry application traffic.

Some carrier networks and restrictive firewalls block direct connections. There is no bundled TURN service. Users with their own TURN service can optionally set FASTROLLER_TURN_URL, FASTROLLER_TURN_USERNAME and FASTROLLER_TURN_PASSWORD in the PC process environment before launch. Provider charges may apply. Keep credentials private. The PC uses these settings during ICE negotiation. No credentials ship with Fastroller.

This beta needs Fastroller open on Android. Power saving, leaving the app, weak uplink or heavy camera traffic can interrupt sessions. Remote input is subject to internet latency. Use USB for timing-sensitive play.

## Build

Install websockets==15.0.1 alongside the existing PC dependencies. Use PyInstaller with fastroller-pc/Fastroller.spec and set its output directory to the workspace root for the installer. Keep fastroller-android/assets/remote.js in the source tree. Android builds use Java 8 source/target and android.jar on javac's classpath, then D8 with desugaring. Package with the manifest package override uk.digitalsquid.fastroller. The source package remains uk.digitalsquid.droidpad.

Run python -m unittest test_remote in fastroller-pc for the mocked power tests.
