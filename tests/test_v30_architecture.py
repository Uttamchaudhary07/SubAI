from pathlib import Path
import json

ROOT = Path(__file__).parents[1]

def test_v3_modules_exist():
    for rel in [
        "src/subtitle_ai/core/media.py",
        "src/subtitle_ai/core/timeline.py",
        "src/subtitle_ai/core/sync.py",
        "src/subtitle_ai/core/capabilities.py",
        "src/subtitle_ai/ipc/server.py",
        "src/subtitle_ai/ipc/native_host.py",
        "src/subtitle_ai/ipc/audio_server.py",
        "browser_extension/manifest.json",
    ]:
        assert (ROOT / rel).exists(), rel

def test_browser_manifest_is_mv3_and_native_messaging():
    data = json.loads((ROOT / "browser_extension/manifest.json").read_text())
    assert data["manifest_version"] == 3
    assert "nativeMessaging" in data["permissions"]
    assert "tabCapture" in data["permissions"]
    assert data["background"]["service_worker"] == "service_worker.js"

def test_sync_never_claims_predictive_without_prefetch():
    from subtitle_ai.core.sync import PlaybackCoordinator, SyncMode
    c = PlaybackCoordinator(1.5, 0.35)
    c.set_mode(SyncMode.PLAYBACK_AWARE)
    health = c.update(10.0, 10.0)
    assert health.action == "pause"
    c.ready_until = 12.0
    health = c.update(10.0, 12.0)
    assert health.action == "resume"

def test_timeline_is_bounded_and_queryable():
    from subtitle_ai.core.timeline import SubtitleCue, SubtitleTimeline
    t = SubtitleTimeline(max_cues=32)
    for i in range(40):
        t.add(SubtitleCue(i, i + 1, f"word {i}"))
    assert len(t.snapshot()) == 32
    assert t.at(39.5).text == "word 39"
