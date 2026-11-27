# Security & Privacy Policy (SECURITY.md)

## Subtitle AI Mac v3.0

---

## 1. Zero-Cloud Privacy Guarantee

Subtitle AI Mac is engineered with an absolute commitment to user privacy:
- **100% On-Device Inference**: Audio recognition and translation run entirely locally on your Mac's CPU/NEON hardware via Faster-Whisper and ONNX Runtime.
- **Zero Audio Streaming**: Audio samples, transcriptions, and metadata are **never** transmitted to cloud APIs, remote servers, or third-party telemetry systems.
- **Zero Telemetry**: No usage metrics, user behaviors, or tracking beacons are collected.

---

## 2. macOS Permissions & System Privileges

### Microphone / Input Audio Access
- **Permission**: Required on macOS 10.14+ to access virtual audio input devices (BlackHole) and physical microphones.
- **Grant Path**: `System Settings → Privacy & Security → Microphone → enable Subtitle AI (or Terminal)`.
- **Handling**: If access is denied, PortAudio returns error `-9996` (`paInvalidDevice`). The application catches this specifically and displays a guided step-by-step resolution dialog rather than crashing.

### macOS Accessibility / Window Management
- Subtitle AI does **not** require Accessibility or Screen Recording permissions. Floating overlay behavior is achieved strictly through sanctioned AppKit `NSPanel` properties.

---

## 3. Local IPC & WebSocket Interface Security

### Localhost WebSocket PCM Ingress (`ws://127.0.0.1:8765`)
- Bound strictly to the loopback interface (`127.0.0.1`).
- Denies connections originating from non-local IP addresses.
- Used solely for local browser tab audio streaming.

### UNIX Domain Socket (`~/.subtitle-ai/v3.sock`)
- File permissions restricted to the running user (`chmod 0600`).
- Prevents inter-user process snooping on multi-user macOS workstations.

---

## 4. Vulnerability Reporting

If you discover a security issue or unexpected network activity:
1. Do not open a public GitHub issue.
2. Submit details securely to the repository maintainer.
3. Fixes will be reviewed and released with high priority.
