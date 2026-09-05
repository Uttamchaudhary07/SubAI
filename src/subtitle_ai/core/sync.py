from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class SyncMode(str, Enum):
    UNIVERSAL = "universal"
    PLAYBACK_AWARE = "playback_aware"


@dataclass(frozen=True)
class BufferHealth:
    playback_position: float
    ready_until: float
    lead_seconds: float
    target_lead: float
    minimum_lead: float
    action: str


class PlaybackCoordinator:
    """Decides whether a controllable player should continue, pause or recover.

    The coordinator never assumes future audio exists. It only issues a pause
    when a player adapter reports that playback is controllable and the subtitle
    timeline is not sufficiently prepared. This makes the feature safe to use
    with system-audio fallback and protected media.
    """

    def __init__(self, target_lead: float = 1.5, minimum_lead: float = 0.35):
        self.target_lead = max(0.25, float(target_lead))
        self.minimum_lead = max(0.10, min(self.target_lead, float(minimum_lead)))
        self.mode = SyncMode.UNIVERSAL
        self.last_position = 0.0
        self.ready_until = 0.0
        self.paused_for_sync = False

    def set_mode(self, mode: SyncMode | str) -> None:
        self.mode = SyncMode(mode)

    def update(self, playback_position: float, ready_until: float) -> BufferHealth:
        self.last_position = max(0.0, float(playback_position))
        self.ready_until = max(self.last_position, float(ready_until))
        lead = self.ready_until - self.last_position

        if self.mode is SyncMode.UNIVERSAL:
            action = "none"
        elif lead < self.minimum_lead:
            action = "pause"
            self.paused_for_sync = True
        elif self.paused_for_sync and lead >= self.target_lead:
            action = "resume"
            self.paused_for_sync = False
        else:
            action = "none"

        return BufferHealth(
            self.last_position,
            self.ready_until,
            lead,
            self.target_lead,
            self.minimum_lead,
            action,
        )

    def seek(self, position: float) -> None:
        self.last_position = max(0.0, float(position))
        self.ready_until = self.last_position
        self.paused_for_sync = False
