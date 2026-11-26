# Runbook: camera offline

**Alert:** "<camera> is offline" (warning). Raised when a switched-on camera has delivered no frames for 10 s.

## Check first
1. Open the camera wall on the **Command Centre**: the tile shows the last error (for example "Could not open stream" or "No frames").
2. Phone camera (IP Webcam): is the app still running and the phone awake? Phones stop streaming when the
   screen locks or the app is closed. Open `http://<phone-ip>:8080` in a browser on the same Wi-Fi.
3. Network: phone and Mac must be on the same Wi-Fi. Use `http://`, not `https://` (the phone's
   certificate is self-signed and is refused).
4. Mac camera: macOS camera permission belongs to the app that started the API (Terminal). Check System
   Settings → Privacy & Security → Camera.

## Fix
- Restart the stream on the phone, or switch the camera off and on in the camera wall on the **Command Centre**.
- If the phone's IP address changed, remove the camera and add it again with the new address.
- The pipeline reconnects by itself with back-off (up to 10 s between tries); the alert clears 5 s after
  frames return.

## Impact while offline
Zones on that camera show as offline, Re-ID cannot follow people through it, and occupancy history has a gap.
