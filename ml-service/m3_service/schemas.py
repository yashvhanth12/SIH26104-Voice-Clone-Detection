"""M3 request, response, and risk schemas."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AudioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    waveform: list[float] = Field(..., min_length=1)
    sample_rate: int = Field(..., ge=1)
    chunk_id: str = Field(..., min_length=1)
    language: str


class RiskResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    language: str
    ai_probability: float = Field(..., ge=0.0, le=1.0)
    predicted_label: int = Field(..., ge=0, le=1)
    confidence: float = Field(..., ge=0.0, le=1.0)
    model_version: str
    preprocessing_version: str
    inference_latency_ms: float = Field(..., ge=0.0)
    risk_score: float = Field(..., ge=0.0, le=100.0)
    risk_level: RiskLevel
