import pytest
from PySide6.QtWidgets import QApplication

from subtitle_ai.audio.base import AudioDevice
from subtitle_ai.config import Settings
from subtitle_ai.ui import main_window


@pytest.fixture(scope="session")
def qt_app():
    return QApplication.instance() or QApplication([])


def device(index, name):
    return AudioDevice(index, name, "Core Audio", 2, 2, 48000)


def test_macos_ignores_stale_numeric_id_and_shows_only_blackhole(qt_app, monkeypatch):
    monkeypatch.setattr(main_window.sys, "platform", "darwin")
    monkeypatch.setattr(main_window, "list_devices", lambda **_: [
        device(2, "Headset microphone"), device(7, "BlackHole 2ch"),
    ])
    window = main_window.MainWindow(Settings(audio_device=2))
    assert window.device.count() == 1
    assert window.current_audio_device() == 7
    assert not window.device.isEnabled()
    window.close()


def test_capture_refreshes_id_by_name_before_start(qt_app, monkeypatch, tmp_path):
    monkeypatch.setenv("SUBTITLE_AI_CONFIG", str(tmp_path / "settings.json"))
    monkeypatch.setattr(main_window.sys, "platform", "darwin")
    devices = [device(2, "BlackHole 2ch")]
    monkeypatch.setattr(main_window, "list_devices", lambda **_: devices)
    window = main_window.MainWindow(Settings(audio_device=2))
    devices[:] = [device(2, "Headset microphone"), device(7, "BlackHole 2ch")]
    settings = window.collect()
    assert settings.audio_device == 7
    assert settings.audio_device_name == "BlackHole 2ch"
    assert Settings.load().audio_device_name == "BlackHole 2ch"
    window.close()


def test_missing_blackhole_never_starts_microphone(qt_app, monkeypatch, tmp_path):
    monkeypatch.setenv("SUBTITLE_AI_CONFIG", str(tmp_path / "settings.json"))
    monkeypatch.setattr(main_window.sys, "platform", "darwin")
    monkeypatch.setattr(main_window, "list_devices", lambda **_: [device(2, "Microphone")])
    warnings = []
    monkeypatch.setattr(main_window.QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    window = main_window.MainWindow(Settings(audio_device=2))
    started = []
    window.start_requested.connect(lambda: started.append(True))
    window._start()
    assert window.device.count() == 0
    assert warnings and "BlackHole" in warnings[0]
    assert not started
    window.close()


def test_audio_warning_clears_when_capture_recovers(qt_app, monkeypatch):
    monkeypatch.setattr(main_window, "list_devices", lambda **_: [device(2, "BlackHole 2ch")])
    window = main_window.MainWindow(Settings())
    window.stop.setEnabled(True)
    window.set_status("Native streaming ASR · BlackHole 2ch")
    for _ in range(8):
        window._watch_audio()
    assert window.status.text() == window._audio_warning
    window.set_level(.2)
    assert window.status.text() == "● Native streaming ASR · BlackHole 2ch"
    assert window._meter_elapsed == 0
    window.set_level(0)
    window._watch_audio()
    assert window.status.text() != window._audio_warning
    window.close()
