from __future__ import annotations

import sys
from PySide6.QtCore import Signal, QTimer
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QFormLayout, QComboBox, QSpinBox,
    QPushButton, QLabel, QCheckBox, QHBoxLayout, QGroupBox, QMessageBox,
    QProgressBar
)
from subtitle_ai.audio.devices import list_devices

LANGS = [
    ("Auto detect", "auto"), ("English", "en"), ("Hindi", "hi"), ("Nepali", "ne"),
    ("Spanish", "es"), ("French", "fr"), ("German", "de"), ("Japanese", "ja"),
    ("Korean", "ko"), ("Chinese", "zh"),
]


class MainWindow(QMainWindow):
    start_requested = Signal()
    stop_requested = Signal()
    preview_requested = Signal()

    def __init__(self, settings):
        super().__init__()
        self.s = settings
        self._last_level = 0.0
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
        self.devices = list_devices(input_only=(sys.platform == "darwin"))
        for d in self.devices:
            self.device.addItem(f"{d.name}  ·  {d.hostapi}", d.index)

        if self.s.audio_device is not None:
            ix = self.device.findData(self.s.audio_device)
            if ix >= 0:
                self.device.setCurrentIndex(ix)
        elif sys.platform == "darwin":
            for i in range(self.device.count()):
                if "blackhole" in self.device.itemText(i).lower():
                    self.device.setCurrentIndex(i)
                    break
        form.addRow("Capture source", self.device)

        self.engine = QComboBox()
        self.engine.addItem("Faster-Whisper live accuracy", "faster_whisper")
        self.engine.addItem("Whisper.cpp native stream", "whispercpp_stream")
        self.engine.setCurrentIndex(
            0 if self.s.asr_engine == "faster_whisper" else 1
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
        form.addRow("Input language", self.input)

        self.output = QComboBox()
        self.output.addItem("Original", "original")
        for a, b in LANGS[1:]:
            self.output.addItem(a, b)
        self.output.setCurrentIndex(max(0, self.output.findData(self.s.subtitle_language)))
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
        af.addRow("Desktop", self.desktop)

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
        self.note.setWordWrap(True)
        self.note.setStyleSheet("color:#777;")
        outer.addWidget(self.note)

        self.setCentralWidget(root)

    def current_audio_device(self):
        return self.device.currentData()

    def collect(self):
        self.s.audio_device = self.current_audio_device()
        self.s.input_language = self.input.currentData()
        self.s.subtitle_language = self.output.currentData()
        self.s.whisper_model = self.model.currentText()
        self.s.asr_engine = self.engine.currentData()
        self.s.translation_provider = self.provider.currentData()
        self.s.overlay_position = self.position.currentData()
        self.s.font_size = self.font.value()
        self.s.overlay_width = self.width.value()
        self.s.desktop_mode = self.desktop.currentData()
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
        self.start.setEnabled(False)
        self.stop.setEnabled(True)
        self.status.setText("● Starting…")
        self._last_level = 0.0
        self._meter_elapsed = 0
        self._meter_timer.start(500)
        self.start_requested.emit()

    def _stop(self):
        self.stop_requested.emit()
        self.set_idle()

    def set_running(self):
        self.status.setText("● Listening")

    def set_status(self, text):
        self.status.setText("● " + text)

    def set_level(self, value):
        self._last_level = value
        self.level.setValue(max(0, min(100, int(value * 100))))

    def _watch_audio(self):
        self._meter_elapsed += 500
        if self._meter_elapsed >= 4000 and self._last_level < 0.001 and self.stop.isEnabled():
            self.status.setText("● No audio received — check capture/routing")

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
