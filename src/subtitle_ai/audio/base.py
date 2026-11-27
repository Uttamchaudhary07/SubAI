from __future__ import annotations
from dataclasses import dataclass
from typing import Callable, Protocol
import numpy as np

@dataclass(frozen=True)
class AudioDevice:
    index: int
    name: str
    hostapi: str
    max_input_channels: int
    max_output_channels: int
    default_samplerate: float

    @property
    def host_api(self) -> str:
        return self.hostapi

class AudioSource(Protocol):
    def start(self, callback: Callable[[np.ndarray], None]) -> None: ...
    def stop(self) -> None: ...
    def close(self) -> None: ...
