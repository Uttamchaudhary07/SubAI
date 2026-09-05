from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import time


@dataclass(frozen=True)
class PlaybackState:
    """A normalized player clock snapshot sent by a browser/player adapter."""
    source: str
    media_id: str = ""
    position: float = 0.0
    duration: float | None = None
    playing: bool = False
    playback_rate: float = 1.0
    captured_at: float = field(default_factory=time.monotonic)
    fullscreen: bool = False
    tab_id: int | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PlaybackState":
        return cls(
            source=str(data.get("source", "browser")),
            media_id=str(data.get("media_id", "")),
            position=max(0.0, float(data.get("position", 0.0))),
            duration=(None if data.get("duration") in (None, "") else max(0.0, float(data["duration"]))),
            playing=bool(data.get("playing", False)),
            playback_rate=max(0.05, min(8.0, float(data.get("playback_rate", 1.0)))),
            captured_at=float(data.get("captured_at", time.monotonic())),
            fullscreen=bool(data.get("fullscreen", False)),
            tab_id=(None if data.get("tab_id") is None else int(data["tab_id"])),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "media_id": self.media_id,
            "position": self.position,
            "duration": self.duration,
            "playing": self.playing,
            "playback_rate": self.playback_rate,
            "captured_at": self.captured_at,
            "fullscreen": self.fullscreen,
            "tab_id": self.tab_id,
        }


class MediaClock:
    """Maps monotonic time to the most recently observed media position."""

    def __init__(self):
        self.state: PlaybackState | None = None

    def update(self, state: PlaybackState) -> None:
        self.state = state

    def media_position_at(self, monotonic_time: float | None = None) -> float | None:
        if self.state is None:
            return None
        t = time.monotonic() if monotonic_time is None else float(monotonic_time)
        if not self.state.playing:
            return self.state.position
        delta = max(0.0, t - self.state.captured_at)
        return self.state.position + delta * self.state.playback_rate

    @property
    def source(self) -> str | None:
        return self.state.source if self.state else None
