# Fastroller for iPhone and iPad

1. Join the same trusted local network as your Windows PC. Open **Connection**, choose a free player slot, and select **iPhone** above the QR.
2. Scan the QR with Camera and open the page in Safari. Check that the six-digit code matches the prompt on Windows. Approve only your device. For additional players, select another slot and scan its code.
3. In Safari use **Share → Add to Home Screen** for a shortcut. If the shortcut needs pairing, enter the eight-digit PIN displayed below the current PC QR. Scan again if the PC address changes. Each new session requires approval.
4. Tap **Disconnect** to leave one session or **Stop iPhone sharing** on Windows to close the server and invalidate all links. Switching QR tabs alone keeps sessions running.

The web client runs on the Windows PC on TCP 3152. The default HTTP link is unencrypted. Use only on a trusted private network. Keep the QR, PIN and copied link private. Leave Safari in the foreground while controlling the PC. If Windows requests firewall access, use the private network profile.

## Modes

- **Gamepad** creates an Xbox 360 or DS4 virtual controller using the PC's ViGEmBus installation. Both Classic and Racing work with touch. DS4 also supports two touch points and a touchpad click. Tilt steering uses accelerometer data.
- **Edit** lets you reposition, resize, add and remove controls. Save a named layout locally in Safari. PC layouts and Community import compatible controls. Unsupported dashboard items and complex mappings are skipped. Community browsing needs internet access on the PC.
- **Mouse** supports taps, two-finger taps, scrolling, pinch zoom and dragging with Left held. **Slides** supports presentation keys and a touch laser pointer. Enable laser display in the PC slide settings.
- **Media** can play PC audio after you enable Wi-Fi sharing in PC Speaker on Windows. Photo uses the iPhone photo picker or system camera and the current PC save and clipboard settings.
- **PC power** requires Windows PC power controls to be enabled and separate approval on Windows for each request. Save open work first.
- **Live media and motion** need a secure origin and Safari permissions. Set the PC Mic output to the desired audio device, such as VB-CABLE, before starting the web microphone. Select Fastroller Webcam in the receiving app for live video. Start live media on the phone while the corresponding Android stream is stopped. Backgrounding the page stops live capture.

## Optional HTTPS

Use an existing trusted TLS certificate whose subject alternative names include the PC's active Wi-Fi IPv4 address. The iPhone must trust its issuer. Set the following environment variables before launching Fastroller. Exit the existing tray instance first. Replace the sample paths with your own PEM files.

```powershell
$env:FASTROLLER_WEB_CERT = 'C:\certs\fastroller-chain.pem'
$env:FASTROLLER_WEB_KEY = 'C:\certs\fastroller-key.pem'
& "$env:LOCALAPPDATA\Programs\Fastroller\Fastroller.exe"
```

Protect the private key on Windows. Select iPhone and scan the HTTPS QR. If the PC address changes, the certificate must cover the new address. A certificate warning indicates a trust or address problem.

## Build and limits

Install websockets==15.0.1 with the PC dependencies and build using Fastroller.spec. The web app uses local WebSockets. USB ADB, browser vibration, F1 haptics, direct Wake-on-LAN and reliable background operation are unavailable in this version. This release was tested with a desktop browser and simulated Windows input. Real iPhone performance and media permissions need device verification.