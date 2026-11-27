# Tech Stack (TECH_STACK.md)

## Subtitle AI Mac v3.0

---

## 1. Programming Languages & Runtimes

| Component | Technology | Version | Purpose |
|---|---|---|---|
| Primary Runtime | **Python** | `3.10.x` / `3.11.x` | Core application logic, pipeline, and UI |
| Native macOS Bridge | **PyObjC / AppKit** | `10.x+` | Direct Cocoa NSWindow manipulation for Spaces & Non-Activating panels |
| C / C++ Extensions | **C / C++** | C++17 | Underneath PortAudio, CTranslate2, and ONNX Runtime |
| Browser Extension | **JavaScript (ES2022)** | Manifest V3 | Chromium/Brave playback synchronization & audio capture bridge |

---

## 2. Core Libraries & Frameworks

### GUI & Presentation Layer
- **PySide6 (Qt for Python 6.7+)**:
  - `QtWidgets`: Main control panel (`MainWindow`), settings forms, device comboboxes.
  - `QtCore`: `QThread`, `Signal`, `Slot`, `QTimer`, `QPropertyAnimation` for thread-safe cross-thread UI messaging.
  - `QtGui`: `QPainter`, `QPainterPath`, `QColor` for custom anti-aliased rounded translucent overlay rendering.

### Machine Learning & Speech Recognition
- **Faster-Whisper**:
  - Implementation of OpenAI Whisper using **CTranslate2** engine.
  - Quantization: `int8` on CPU (optimized with ARM NEON SIMD instructions on Apple Silicon).
  - Models: `tiny`, `base`, `small`, `medium`, `large-v3`.
- **Silero VAD**:
  - Neural voice activity detection packaged with **ONNX Runtime**.
  - Sub-1ms per-hop voice detection on 16 kHz audio.

### Audio Processing Subsystem
- **SoundDevice (PortAudio binding)**:
  - Low-latency CoreAudio input streaming (`sd.InputStream`).
  - Threaded real-time C callback execution.
- **NumPy**:
  - High-performance vector operations: RMS energy estimation, channel downmixing, dynamic gain adjustment, and ring buffer management.

### Networking & IPC
- **WebSockets (`websockets`)**:
  - Localhost WebSocket server (`127.0.0.1:8765`) for PCM audio streaming from browser extensions.
- **UNIX Domain Sockets (`asyncio`)**:
  - Local IPC server at `~/.subtitle-ai/v3.sock` for bidirectional playback state coordination.

### System Audio Driver
- **BlackHole 2ch (Existential Audio)**:
  - Virtual macOS audio loopback kernel extension / HAL plugin.
  - Zero-latency lossless audio routing from macOS system output to Subtitle AI capture input.

---

## 3. Testing & Tooling

- **Testing Framework**: `pytest` (`pytest-qt`, `pytest-asyncio`).
- **Packaging**: `py2app` / `PyInstaller` for standalone `.app` bundle creation.
- **Virtual Environment Management**: standard Python `venv`.
