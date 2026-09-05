from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_macos_overlay_uses_public_spaces_behaviors():
    text = (ROOT / "src/subtitle_ai/platform/macos_spaces.py").read_text()
    assert "NSWindowCollectionBehaviorCanJoinAllSpaces" in text
    assert "NSWindowCollectionBehaviorFullScreenAuxiliary" in text
    assert "NSWindowCollectionBehaviorDefault" in text
    assert "NSWindowStyleMaskNonactivatingPanel" in text


def test_macos_overlay_does_not_activate_app():
    text = (ROOT / "src/subtitle_ai/platform/macos_spaces.py").read_text()
    assert "orderFrontRegardless" in text
    assert "activateIgnoringOtherApps" not in text
    assert "activateWindow" not in text


def test_macos_overlay_is_click_through_at_native_level():
    text = (ROOT / "src/subtitle_ai/platform/macos_spaces.py").read_text()
    assert "setIgnoresMouseEvents_" in text


def test_overlay_still_uses_existing_visual_and_positioning_path():
    text = (ROOT / "src/subtitle_ai/overlay/window.py").read_text()
    assert "setStyleSheet" in text
    assert "_position_if_needed" in text
    assert "show_subtitle" in text
    assert "set_click_through" in text


def test_no_electron_window_api_was_introduced():
    for rel in [
        "src/subtitle_ai/platform/macos_spaces.py",
        "src/subtitle_ai/overlay/window.py",
    ]:
        text = (ROOT / rel).read_text()
        assert "browserwindow" not in text.lower()
        assert "electron" not in text.lower()


def test_overlay_stays_visible_when_qt_tool_app_becomes_inactive():
    text = (ROOT / "src/subtitle_ai/overlay/window.py").read_text()
    assert "WA_MacAlwaysShowToolWindow" in text
