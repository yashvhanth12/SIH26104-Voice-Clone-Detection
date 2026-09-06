"""Stable API and dataset schemas."""

from __future__ import annotations

from enum import Enum, IntEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

REAL = 0
AI_GENERATED = 1
SUPPORTED_LANGUAGES = ("English", "Hindi", "Tamil")
QualityFlag = Literal["model", "model_unavailable", "low_quality_input", "invalid_input"]


class Label(IntEnum):
    REAL = REAL
    AI_GENERATED = AI_GENERATED


class Language(str, Enum):
    ENGLISH = "English"
    HINDI = "Hindi"
    TAMIL = "Tamil"


class PredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    waveform: list[float] = Field(..., min_length=1, description="Mono float waveform")
    sample_rate: int = Field(..., description="Waveform sample rate in Hz")
    chunk_id: str = Field(..., min_length=1)
    language: Language


class Prediction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    synthetic_probability: float = Field(..., ge=0.0, le=1.0)
    label: Label
    confidence: float = Field(..., ge=0.0, le=1.0)
    quality_flag: QualityFlag
    language: Language
    model_version: str
    features_version: str

    @field_validator("confidence")
    @classmethod
    def finite_confidence(cls, value: float) -> float:
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("confidence must be finite")
        return value


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    model_configured: bool
    model_loaded: bool
    model_version: str
    cpu_only: bool


class ManifestRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    label: Label
    speaker_id: str
    language: Language
    source: str = "in_domain"
    split: str | None = None


def validate_language(language: str) -> str:
    """Validate language metadata for scripts that do not use Pydantic."""
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"language must be one of {SUPPORTED_LANGUAGES}")
    return language
