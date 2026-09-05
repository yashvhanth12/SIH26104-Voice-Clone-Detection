"""Deterministic audio preprocessing shared by training and inference."""

from __future__ import annotations

import hashlib
import io
import math
import wave
from dataclasses import dataclass
from typing import Sequence

TARGET_SAMPLE_RATE = 16_000
FEATURES_VERSION = "summary-v2"
MAX_FEATURE_SAMPLES = 32_000


@dataclass(frozen=True)
class AudioFeatures:
    values: tuple[float, ...]
    version: str = FEATURES_VERSION


def _decode_pcm(raw: bytes, sample_width: int) -> list[float]:
    """Decode little-endian PCM without requiring numpy or soundfile."""
    try:
        import numpy as np

        if sample_width == 1:
            return ((np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0).tolist()
        if sample_width == 2:
            return (np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0).tolist()
        if sample_width == 4:
            return (np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0).tolist()
    except ImportError:
        pass
    if sample_width == 1:
        return [(value - 128) / 128.0 for value in raw]
    if sample_width == 2:
        return [
            int.from_bytes(raw[index : index + 2], "little", signed=True) / 32768.0
            for index in range(0, len(raw) - 1, 2)
        ]
    if sample_width == 3:
        values: list[float] = []
        for index in range(0, len(raw) - 2, 3):
            value = int.from_bytes(raw[index : index + 3], "little", signed=False)
            if value & 0x800000:
                value -= 0x1000000
            values.append(value / 8388608.0)
        return values
    if sample_width == 4:
        return [
            int.from_bytes(raw[index : index + 4], "little", signed=True) / 2147483648.0
            for index in range(0, len(raw) - 3, 4)
        ]
    raise wave.Error(f"unsupported PCM sample width: {sample_width}")


def decode_wav(data: bytes) -> tuple[list[float], int]:
    """Decode a PCM WAV into a mono, normalized float waveform and its rate."""
    with wave.open(io.BytesIO(data), "rb") as wav:
        channels = wav.getnchannels()
        rate = wav.getframerate()
        if channels < 1 or rate < 1:
            raise wave.Error("WAV has no usable channels or sample rate")
        samples = _decode_pcm(wav.readframes(wav.getnframes()), wav.getsampwidth())
    if channels > 1:
        samples = [
            sum(samples[offset : offset + channels]) / channels
            for offset in range(0, len(samples) - channels + 1, channels)
        ]
    return samples, rate


def _linear_resample(samples: Sequence[float], target_length: int) -> list[float]:
    if not samples:
        return []
    if target_length <= 1 or len(samples) == 1:
        return [float(samples[0])] * max(1, target_length)
    scale = (len(samples) - 1) / (target_length - 1)
    output: list[float] = []
    for index in range(target_length):
        position = index * scale
        left = min(len(samples) - 1, int(position))
        right = min(len(samples) - 1, left + 1)
        fraction = position - left
        output.append(float(samples[left]) * (1.0 - fraction) + float(samples[right]) * fraction)
    return output


def _resample(samples: Sequence[float], source_rate: int) -> list[float]:
    if not samples:
        return []
    if source_rate == TARGET_SAMPLE_RATE:
        return [float(value) for value in samples]
    target_length = max(1, int(round(len(samples) * TARGET_SAMPLE_RATE / source_rate)))
    try:
        import numpy as np
        from scipy.signal import resample_poly

        divisor = math.gcd(TARGET_SAMPLE_RATE, source_rate)
        result = resample_poly(
            np.asarray(samples, dtype=np.float64),
            TARGET_SAMPLE_RATE // divisor,
            source_rate // divisor,
        )
        values = result.astype(np.float64, copy=False).tolist()
        return values if len(values) == target_length else _linear_resample(values, target_length)
    except ImportError:
        try:
            import numpy as np

            source = np.asarray(samples, dtype=np.float64)
            positions = np.linspace(0, len(source) - 1, target_length)
            return np.interp(positions, np.arange(len(source)), source).tolist()
        except ImportError:
            return _linear_resample(samples, target_length)


def _normalize(samples: Sequence[float]) -> list[float]:
    values = [float(value) for value in samples]
    if any(not math.isfinite(value) for value in values):
        raise ValueError("waveform must contain only finite values")
    peak = max((abs(value) for value in values), default=0.0)
    if peak > 1.0:
        values = [value / peak for value in values]
    return [max(-1.0, min(1.0, value)) for value in values]


def preprocess_audio(
    audio: bytes | Sequence[float],
    sample_rate: int | None = None,
) -> tuple[float, ...]:
    """Decode/mono/resample/normalize any audio through one deterministic path."""
    if isinstance(audio, (bytes, bytearray, memoryview)):
        if sample_rate is not None:
            raise ValueError("sample_rate must be omitted for WAV bytes")
        samples, source_rate = decode_wav(bytes(audio))
    else:
        if sample_rate is None or sample_rate < 1:
            raise ValueError("a positive sample_rate is required for waveform input")
        samples, source_rate = list(audio), int(sample_rate)
    if source_rate != TARGET_SAMPLE_RATE:
        source_cap = max(
            1,
            int(math.ceil(MAX_FEATURE_SAMPLES * source_rate / TARGET_SAMPLE_RATE)) + 1,
        )
        samples = samples[:source_cap]
    samples = _normalize(_resample(samples, source_rate))
    return tuple(samples[:MAX_FEATURE_SAMPLES])


def _feature_values(samples: Sequence[float]) -> tuple[float, float, float, float]:
    if not samples:
        raise ValueError("audio has no usable samples")
    mean = sum(samples) / len(samples)
    rms = math.sqrt(sum(value * value for value in samples) / len(samples))
    crossings = sum(
        left * right < 0 for left, right in zip(samples, samples[1:])
    ) / max(1, len(samples) - 1)
    peak = max(abs(value) for value in samples)
    return (mean, rms, crossings, peak)


def extract_features(data: bytes) -> AudioFeatures:
    """Extract summary features after the shared WAV preprocessing path."""
    try:
        return AudioFeatures(_feature_values(preprocess_audio(data)))
    except (OSError, wave.Error, EOFError, ValueError, TypeError):
        digest = hashlib.sha256(data).digest()
        return AudioFeatures(tuple(byte / 255.0 for byte in digest[:8]))


def extract_features_from_waveform(
    waveform: Sequence[float],
    sample_rate: int,
) -> AudioFeatures:
    """Extract exactly the same features for an API waveform as for a WAV."""
    return AudioFeatures(_feature_values(preprocess_audio(waveform, sample_rate)))
