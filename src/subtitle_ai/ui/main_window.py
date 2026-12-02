from __future__ import annotations

import sys
from PySide6.QtCore import Signal, QTimer
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QFormLayout, QComboBox, QSpinBox,
    QPushButton, QLabel, QCheckBox, QHBoxLayout, QGroupBox, QMessageBox,
    QProgressBar
)
from subtitle_ai.audio.devices import list_devices
from subtitle_ai.audio.windows_loopback import list_windows_loopbacks

LANGS = [
    ("Auto detect",  "auto"),
    ("English",      "en"),
    ("Hindi",        "hi"),
    ("Nepali",       "ne"),
    ("Japanese",     "ja"),
    ("Korean",       "ko"),
    ("Chinese",      "zh"),
]


class MainWindow(QMainWindow):
    start_requested = Signal()
    stop_requested = Signal()
    preview_requested = Signal()
    language_changed = Signal(str, str)

    def __init__(self, settings):
        super().__init__()
        self.s = settings
        self._last_level = 0.0
        self._capture_status = "Ready"
        self._audio_warning = (
            "● No audio — play media on the selected playback device"
            if sys.platform == "win32"
            else "● No audio — play media and check macOS Multi-Output routing"
        )
        self.setWindowTitle("Subtitle AI")
        self.setMinimumWidth(620)
        self._build()
        self._meter_timer = QTimer(self)
        self._meter_timer.timeout.connect(self._watch_audio)
        self._meter_elapsed = 0

    def _build(self):
        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(22, 22, 22, 22)
        outer.setSpacing(14)

        title = QLabel("Subtitle AI")
        title.setStyleSheet("font-size:24px;font-weight:700;")
        outer.addWidget(title)
        self.status = QLabel("● Ready")
        outer.addWidget(self.status)

        box = QGroupBox("Audio & subtitles")
        form = QFormLayout(box)

        self.device = QComboBox()
        self.devices = []
        self._refresh_capture_devices()
        self.device.setToolTip(
            "Capture BlackHole only. Multi-Output Device belongs in macOS Sound Output, "
            "not here. Device numbers can change when headphones reconnect."
        )
        if sys.platform == "win32":
            self.device.setToolTip("Select the speakers or headphones playing the audio.")
        form.addRow("Capture source", self.device)

        self.engine = QComboBox()
        self.engine.addItem("Faster-Whisper live accuracy", "faster_whisper")
        if sys.platform != "win32":
            self.engine.addItem("Whisper.cpp native stream", "whispercpp_stream")
        self.engine.setToolTip(
            "Native SDL streaming requires a specific input language. "
            "Auto detect uses Faster-Whisper so it can detect language changes."
        )
        self.engine.setCurrentIndex(
            max(0, self.engine.findData(self.s.asr_engine))
        )
        form.addRow("ASR engine", self.engine)

        self.level = QProgressBar()
        self.level.setRange(0, 100)
        self.level.setValue(0)
        self.level.setTextVisible(False)
        form.addRow("Audio level", self.level)

        self.input = QComboBox()
        for a, b in LANGS:
            self.input.addItem(a, b)
        self.input.setCurrentIndex(max(0, self.input.findData(self.s.input_language)))
        self.input.currentIndexChanged.connect(self._on_language_changed)
        form.addRow("Input language", self.input)

        self.output = QComboBox()
        self.output.addItem("Original", "original")
        for a, b in LANGS[1:]:
            self.output.addItem(a, b)
        self.output.setCurrentIndex(max(0, self.output.findData(self.s.subtitle_language)))
        self.output.currentIndexChanged.connect(self._on_language_changed)
        form.addRow("Subtitle language", self.output)

        self.model = QComboBox()
        for x in ["tiny", "base", "small", "medium", "large-v3"]:
            self.model.addItem(x)
        self.model.setCurrentText(self.s.whisper_model)
        form.addRow("Whisper model", self.model)

        self.provider = QComboBox()
        self.provider.addItem("Whisper native → English", "identity")
        self.provider.addItem("LibreTranslate (other targets)", "libretranslate")
        self.provider.setCurrentIndex(
            1 if self.s.translation_provider == "libretranslate" else 0
        )
        form.addRow("Translation", self.provider)
        outer.addWidget(box)

        advanced = QGroupBox("Overlay")
        af = QFormLayout(advanced)
        self.position = QComboBox()
        for x in ["bottom-center", "bottom-left", "bottom-right", "middle-center", "top-center"]:
            self.position.addItem(x.replace("-", " ").title(), x)
        self.position.setCurrentText(self.s.overlay_position)
        af.addRow("Position", self.position)

        self.font = QSpinBox()
        self.font.setRange(16, 64)
        self.font.setValue(self.s.font_size)
        af.addRow("Font size", self.font)

        self.width = QSpinBox()
        self.width.setRange(480, 1600)
        self.width.setValue(self.s.overlay_width)
        af.addRow("Width", self.width)

        self.desktop = QComboBox()
        self.desktop.addItem("All desktops / Spaces", "all")
        self.desktop.addItem("Current desktop / Space", "current")
        self.desktop.setCurrentIndex(0 if self.s.desktop_mode == "all" else 1)
        self.desktop.setToolTip(
            "All desktops / Spaces: The subtitle overlay appears on every macOS Space\n"
            "simultaneously, including the Space where Brave or your video app is running.\n"
            "This is the recommended setting and uses the standard macOS overlay API.\n\n"
            "Current desktop / Space: The overlay only appears on the Space where\n"
            "Subtitle AI itself is running. Use this if you prefer not to see the overlay\n"
            "when you switch to other Spaces."
        )
        if sys.platform != "win32":
            af.addRow("Desktop", self.desktop)
        else:
            self.desktop.hide()

        self.display_combo = QComboBox()
        self.display_combo.addItem("Auto (screen with mouse)", -1)
        screens = QApplication.screens()
        for i, sc in enumerate(screens):
            name = sc.name() or f"Display {i+1}"
            geom = sc.geometry()
            self.display_combo.addItem(f"{name} ({geom.width()}x{geom.height()})", i)
        cur_display = getattr(self.s, "target_display", -1)
        idx = self.display_combo.findData(cur_display)
        self.display_combo.setCurrentIndex(max(0, idx))
        af.addRow("Target display", self.display_combo)

        self.click = QCheckBox("Click-through overlay")
        self.click.setChecked(self.s.click_through)
        af.addRow("Interaction", self.click)
        outer.addWidget(advanced)

        integration = QGroupBox("Browser / player integration")
        inf = QFormLayout(integration)
        self.integration = QComboBox()
        self.integration.addItem("Auto", "auto")
        self.integration.addItem("Universal system audio", "universal")
        self.integration.addItem("Predictive (only when source supports prefetch)", "predictive")
        self.integration.setCurrentIndex(max(0, self.integration.findData(self.s.integration_mode)))
        inf.addRow("Mode", self.integration)
        self.lead = QSpinBox()
        self.lead.setRange(500, 5000)
        self.lead.setSingleStep(250)
        self.lead.setValue(int(self.s.predictive_target_lead_s * 1000))
        self.lead.setSuffix(" ms")
        inf.addRow("Target lead", self.lead)
        outer.addWidget(integration)

        row = QHBoxLayout()
        self.preview = QPushButton("Preview overlay")
        self.preview.clicked.connect(self._preview)
        row.addWidget(self.preview)

        self.start = QPushButton("Start subtitles")
        self.start.setDefault(True)
        self.start.clicked.connect(self._start)
        row.addWidget(self.start)

        self.stop = QPushButton("Stop")
        self.stop.setEnabled(False)
        self.stop.clicked.connect(self._stop)
        row.addWidget(self.stop)
        outer.addLayout(row)

        self.note = QLabel(
            "v3.0: universal system-audio subtitles plus an optional Chromium/Brave bridge. "
            "Browser capture can reduce capture overhead, while true predictive playback is only enabled "
            "when a source proves it can prefetch future media.\n\nmacOS: set Sound Output to a Multi-Output Device containing your "
            "speakers/headphones + BlackHole 2ch. Subtitle AI captures BlackHole while macOS continues "
            "playing through your normal audio device."
        )
        if sys.platform == "win32":
            self.note.setText(
                "Choose your playback device, start subtitles, then play a video. "
                "On first use, Subtitle AI may need to download the speech model."
            )
        self.note.setWordWrap(True)
        self.note.setStyleSheet("color:#777;")
        outer.addWidget(self.note)

        self.setCentralWidget(root)

    def current_audio_device(self):
        return self.device.currentData()

    def _refresh_capture_devices(self):
        wanted = self.s.audio_device_name
        for device in self.devices:
            if device.index == self.current_audio_device():
                wanted = device.name
                break
        if sys.platform == "win32":
            self.devices = list_windows_loopbacks()
        else:
            self.devices = list_devices(input_only=(sys.platform == "darwin"))
        if sys.platform == "darwin":
            # System-audio subtitles must never silently capture a microphone.
            self.devices = [d for d in self.devices if d.name.casefold().startswith("blackhole")]
        self.device.clear()
        for d in self.devices:
            self.device.addItem(f"{d.name}  ·  {d.hostapi}", d.index)
        for i, d in enumerate(self.devices):
            if d.name == wanted:
                self.device.setCurrentIndex(i)
                break
        else:
            # Legacy numeric selection is only used outside the BlackHole route.
            if not wanted and sys.platform not in ("darwin", "win32"):
                ix = self.device.findData(self.s.audio_device)
                if ix >= 0:
                    self.device.setCurrentIndex(ix)
        self.device.setEnabled(self.device.count() > 1)

    def _on_language_changed(self):
        in_lang = self.input.currentData() or "auto"
        sub_lang = self.output.currentData() or "original"
        self.s.input_language = in_lang
        self.s.subtitle_language = sub_lang
        self.s.save()
        self.language_changed.emit(in_lang, sub_lang)

    def collect(self):
        self._refresh_capture_devices()
        self.s.audio_device = self.current_audio_device()
        self.s.audio_device_name = next(
            (d.name for d in self.devices if d.index == self.s.audio_device), ""
        )
        self.s.input_language = self.input.currentData()
        self.s.subtitle_language = self.output.currentData()
        self.s.whisper_model = self.model.currentText()
        self.s.asr_engine = self.engine.currentData()
        self.s.translation_provider = self.provider.currentData()
        self.s.overlay_position = self.position.currentData()
        self.s.font_size = self.font.value()
        self.s.overlay_width = self.width.value()
        self.s.desktop_mode = self.desktop.currentData()
        self.s.target_display = int(self.display_combo.currentData() if self.display_combo.currentData() is not None else -1)
        self.s.click_through = self.click.isChecked()
        self.s.integration_mode = self.integration.currentData()
        self.s.predictive_target_lead_s = self.lead.value() / 1000.0
        self.s.predictive_min_lead_s = min(self.s.predictive_min_lead_s, self.s.predictive_target_lead_s)
        self.s.save()
        return self.s

    def _preview(self):
        self.collect()
        self.preview_requested.emit()

    def _start(self):
        self.collect()
        if self.s.audio_device is None:
            if sys.platform == "win32":
                QMessageBox.warning(
                    self, "Audio source unavailable",
                    "Connect speakers or headphones, then try Start subtitles again.",
                )
                return
            QMessageBox.warning(
                self, "Audio source unavailable",
                "BlackHole 2ch input was not found.\n\n"
                "Steps to fix:\n"
                "1. Install BlackHole 2ch (existingblackhole.com)\n"
                "2. Open Audio MIDI Setup → create a Multi-Output Device\n"
                "   containing your headphones/speakers AND BlackHole 2ch\n"
                "3. Set macOS Sound → Output to that Multi-Output Device\n"
                "4. Restart Subtitle AI",
            )
            return
        self.start.setEnabled(False)
        self.stop.setEnabled(True)
        self.set_status("Loading model… (may take 20–60 s first time)")
        self._last_level = 0.0
        self._meter_elapsed = 0
        # NOTE: do NOT start _meter_timer here — model warmup can take 30+ s
        # and would trigger the spurious "No audio" warning before capture opens.
        self.start_requested.emit()

    def _stop(self):
        self.stop_requested.emit()
        self.set_idle()

    def set_running(self):
        self.set_status("Listening")
        # Loading/warming a model is not an audio-routing failure. Start the
        # watchdog only after the worker has opened the capture source.
        self._meter_elapsed = 0
        self._meter_timer.start(500)

    def set_status(self, text):
        self._capture_status = text
        self.status.setText("● " + text)

    def set_level(self, value):
        self._last_level = value
        self.level.setValue(max(0, min(100, int(value * 100))))
        if value >= 0.001:
            self._meter_elapsed = 0
            if self.status.text() == self._audio_warning:
                self.set_status(self._capture_status)

    def _watch_audio(self):
        self._meter_elapsed += 500
        if self._meter_elapsed >= 4000 and self._last_level < 0.001 and self.stop.isEnabled():
            self.status.setText(self._audio_warning)

    def set_idle(self):
        self._meter_timer.stop()
        self.start.setEnabled(True)
        self.stop.setEnabled(False)
        self.status.setText("● Ready")

    def set_error(self, msg):
        self._meter_timer.stop()
        QMessageBox.critical(self, "Subtitle AI", msg)
        self.set_idle()
        self.status.setText("● Error")
