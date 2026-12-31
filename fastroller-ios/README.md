# Fastroller for iPhone and iPad

## Listen now in Safari

On Windows, open **Connection → PC Speaker → Start Wi-Fi sharing**. Connect to the same trusted Wi-Fi, scan the QR using Camera, open Safari and tap **Play PC audio**. Keep the player open. Use the phone volume controls. Windows continues playing through its selected output.

Fastroller captures all playback on the default Windows output in stereo at 48 kHz. The session URL changes each time sharing starts. Anyone with that link and network access can listen. HTTP audio is unencrypted. Use **Stop sharing** on Windows when finished. If Windows prompts for firewall access, choose a trusted private network.

On Android, the same QR works in a browser. For native playback paste the link into **Connect → PC Speaker**. Android USB sharing requires an authorized USB debugging connection and uses ADB reverse on port 3150. Scan the USB QR with that same Android phone.

## Native iOS preview

The SwiftUI project contains the speaker player and a local Wi-Fi controller with accelerometer steering and eight buttons. This source preview needs a Mac build and real-device testing. The remaining Android modes are outside this preview.

1. Install Xcode and XcodeGen on macOS. From this directory run `xcodegen generate` and open `Fastroller.xcodeproj`.
2. Choose your signing team and a unique bundle identifier under Signing & Capabilities. Select your iPhone or iPad running iOS 16 or later, then run the app.
3. For audio, paste the Windows Wi-Fi sharing link into PC Speaker and tap **Open player**, then **Play PC audio**.
4. For input, tap **Start controller** and allow local network access. Enter the displayed IP in Windows Fastroller under **Wi-Fi IP** and click **Connect**. The controller accepts one connection on TCP 3141. Use a trusted LAN and keep the app in the foreground.
