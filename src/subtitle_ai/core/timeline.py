from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class SubtitleCue:
    start: float
    end: float
    text: str
    language: str = "unknown"
    stable: bool = False

    def normalized(self) -> "SubtitleCue":
        start = max(0.0, float(self.start))
        end = max(start, float(self.end))
        return SubtitleCue(start, end, " ".join(self.text.split()), self.language, self.stable)


class SubtitleTimeline:
    """Small bounded timeline used by both live and playback-aware modes."""

    def __init__(self, max_cues: int = 512):
        self.max_cues = max(32, int(max_cues))
        self._cues: list[SubtitleCue] = []

    def add(self, cue: SubtitleCue) -> None:
        cue = cue.normalized()
        if not cue.text:
            return
        self._cues.append(cue)
        if len(self._cues) > self.max_cues:
            del self._cues[: len(self._cues) - self.max_cues]

    def extend(self, cues: Iterable[SubtitleCue]) -> None:
        for cue in cues:
            self.add(cue)

    def at(self, position: float) -> SubtitleCue | None:
        p = float(position)
        for cue in reversed(self._cues):
            if cue.start <= p <= max(cue.end, cue.start + 0.05):
                return cue
        return None

    def ready_until(self) -> float:
        return max((c.end for c in self._cues), default=0.0)

    def clear(self) -> None:
        self._cues.clear()

    def snapshot(self) -> tuple[SubtitleCue, ...]:
        return tuple(self._cues)
