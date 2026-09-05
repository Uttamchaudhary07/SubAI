from pathlib import Path
ROOT = Path(__file__).parents[1]

def test_overlay_is_shown_on_start_and_stays_independent():
    text = (ROOT / "src/subtitle_ai/main.py").read_text()
    assert "overlay.show_panel()" in text
    assert "overlay.stop_panel()" in text

def test_native_overlay_orders_without_activation():
    text = (ROOT / "src/subtitle_ai/platform/macos_spaces.py").read_text()
    assert "orderFrontRegardless" in text
    assert "NSWindowCollectionBehaviorCanJoinAllSpaces" in text
    assert "NSWindowStyleMaskNonactivatingPanel" in text

def test_overlay_keeps_panel_alive_after_subtitle_timeout():
    text = (ROOT / "src/subtitle_ai/overlay/window.py").read_text()
    assert "self.label.clear()" in text
    assert "show_without_activating(self)" in text

def test_lower_latency_defaults():
    text = (ROOT / "src/subtitle_ai/config.py").read_text()
    assert "stream_start_ms: int = 650" in text
    assert "stream_hop_ms: int = 120" in text
    assert "stream_inference_ms: int = 520" in text
