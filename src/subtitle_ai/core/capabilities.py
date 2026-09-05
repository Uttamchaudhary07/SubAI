from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceCapabilities:
    source: str
    can_read_playback_state: bool = False
    can_control_playback: bool = False
    can_capture_tab_audio: bool = False
    privacy_mode: str = "system_audio"

    @property
    def predictive_ready(self) -> bool:
        return self.can_read_playback_state and self.can_control_playback and self.can_capture_tab_audio
