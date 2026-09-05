"""Bounded audio validation shared by scripts and the HTTP service."""

from __future__ import annotations

import io
import wave
from dataclasses import dataclass


@dataclass(frozen=True)
class AudioInfo:
    byte_length: int
    sample_rate: int | None
    channels: int | None
    duration_seconds: float | None
    container: str


class AudioValidationError(ValueError):
    """Raised when an input cannot safely be processed."""


def validate_audio_bytes(data: bytes, max_bytes: int = 25 * 1024 * 1024) -> AudioInfo:
    if not data:
        raise AudioValidationError("audio is empty")
    if len(data) > max_bytes:
        raise AudioValidationError(f"audio exceeds {max_bytes} byte limit")
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        try:
            with wave.open(io.BytesIO(data), "rb") as wav:
                frames = wav.getnframes()
                rate = wav.getframerate()
                if wav.getnchannels() < 1 or rate < 1 or frames < 1:
                    raise AudioValidationError("WAV has no usable audio frames")
                return AudioInfo(
                    len(data), rate, wav.getnchannels(), frames / rate, "wav"
                )
        except (wave.Error, EOFError) as exc:
            raise AudioValidationError("invalid WAV audio") from exc
    # Decoding is intentionally optional.  The predictor can still use a
    # deterministic byte summary for mock tests, while production artifacts
    # should validate their accepted formats before deployment.
    return AudioInfo(len(data), None, None, None, "unknown")
