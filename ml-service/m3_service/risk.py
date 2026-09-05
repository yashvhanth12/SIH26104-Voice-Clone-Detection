"""M3 cybersecurity risk scoring, separate from M1 classification."""

from __future__ import annotations

from dataclasses import dataclass

from .client import M1Result
from .schemas import RiskLevel


@dataclass(frozen=True)
class RiskAssessment:
    risk_score: float
    risk_level: RiskLevel


def calculate_risk(ai_probability: float) -> RiskAssessment:
    """Map M1 probability to a 0-100 M3 risk score.

    This is intentionally not the M1 decision threshold. M3 uses:
    [0, 35) = low, [35, 65) = medium, [65, 100] = high.
    """
    if not 0.0 <= ai_probability <= 1.0:
        raise ValueError("ai_probability must be in [0, 1]")
    score = ai_probability * 100.0
    if score < 35.0:
        level = RiskLevel.LOW
    elif score < 65.0:
        level = RiskLevel.MEDIUM
    else:
        level = RiskLevel.HIGH
    return RiskAssessment(risk_score=score, risk_level=level)


def assess_m1_result(result: M1Result) -> RiskAssessment:
    return calculate_risk(result.ai_probability)
