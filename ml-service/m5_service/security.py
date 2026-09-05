"""Validated, privacy-preserving security actions driven by M3 output."""

from __future__ import annotations

import hashlib
import logging
import math
from dataclasses import dataclass
from enum import Enum

from m3_service.schemas import RiskLevel, RiskResponse

logger = logging.getLogger("m5.security")


class SecurityAction(str, Enum):
    ALLOW = "allow"
    WARN_VERIFY = "warn_and_recommend_verification"
    REQUIRE_SECONDARY_VERIFICATION = "require_secondary_verification"
    HOLD_ESCALATE = "hold_and_escalate"


@dataclass(frozen=True)
class SecurityDecision:
    action: SecurityAction
    message: str
    sensitive_action_allowed: bool
    retention: str = "no_audio_retained"


def decide_action(result: RiskResponse, *, authorized: bool = True) -> SecurityDecision:
    """Choose an action from M3 output without changing that output."""
    if not authorized:
        raise PermissionError("caller is not authorized for security decisions")
    _validate_m3_result(result)
    if result.risk_level is RiskLevel.LOW:
        return SecurityDecision(SecurityAction.ALLOW, "Normal voice risk; allow.", True)
    if result.risk_level is RiskLevel.MEDIUM:
        return SecurityDecision(
            SecurityAction.WARN_VERIFY,
            "Caution: recommend independent verification.",
            True,
        )
    if result.risk_score >= 90.0:
        return SecurityDecision(
            SecurityAction.HOLD_ESCALATE,
            "Strong impersonation warning; hold and escalate for verification.",
            False,
        )
    return SecurityDecision(
        SecurityAction.REQUIRE_SECONDARY_VERIFICATION,
        "Strong impersonation warning; require secondary verification.",
        False,
    )


def audit_event(chunk_id: str, result: RiskResponse, decision: SecurityDecision) -> None:
    """Log metadata only; never log waveform/audio or raw sensitive content."""
    safe_id = hashlib.sha256(chunk_id.encode("utf-8")).hexdigest()[:16]
    logger.info(
        "security_decision chunk_hash=%s risk_level=%s action=%s model=%s",
        safe_id,
        result.risk_level.value,
        decision.action.value,
        result.model_version,
    )


def _validate_m3_result(result: RiskResponse) -> None:
    values = (result.ai_probability, result.risk_score, result.confidence)
    if any(not math.isfinite(value) for value in values):
        raise ValueError("M3 result contains a non-finite numeric value")
    if not 0.0 <= result.ai_probability <= 1.0:
        raise ValueError("M3 ai_probability is outside [0, 1]")
    if not 0.0 <= result.risk_score <= 100.0:
        raise ValueError("M3 risk_score is outside [0, 100]")
    if not math.isclose(
        result.risk_score,
        result.ai_probability * 100.0,
        rel_tol=0.0,
        abs_tol=1e-9,
    ):
        raise ValueError("M3 risk_score does not match M3 ai_probability")
    expected_level = (
        RiskLevel.LOW
        if result.risk_score < 35.0
        else RiskLevel.MEDIUM
        if result.risk_score < 65.0
        else RiskLevel.HIGH
    )
    if result.risk_level is not expected_level:
        raise ValueError("M3 risk_level does not match M3 risk_score")
