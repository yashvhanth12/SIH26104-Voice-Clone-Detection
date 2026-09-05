"""Versioned model metadata helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .preprocessing import FEATURES_VERSION

METADATA_SCHEMA_VERSION = "1"


def build_metadata(
    *,
    model_version: str,
    artifact: str,
    languages: list[str],
    seed: int,
    metrics: dict[str, float] | None = None,
) -> dict[str, Any]:
    return {
        "metadata_schema_version": METADATA_SCHEMA_VERSION,
        "model_version": model_version,
        "artifact": artifact,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "labels": {"REAL": 0, "AI_GENERATED": 1},
        "languages": languages,
        "features_version": FEATURES_VERSION,
        "preprocessing": {
            "input": "PCM WAV or mono float waveform",
            "mono": True,
            "sample_rate_hz": 16_000,
            "normalization": "finite float waveform clipped/scaled to [-1, 1]",
            "max_feature_samples": 32_000,
        },
        "training": {"seed": seed, "device": "cpu"},
        "metrics": metrics or {},
    }
