import pytest
from fastapi.testclient import TestClient

from m4_service.api import create_app as create_m4_app
from m3_service.api import create_app as create_m3_app
from m3_service.client import M1Client
from m3_service.schemas import RiskLevel, RiskResponse
from m5_service.security import SecurityAction, decide_action


def m3_result(probability: float, level: RiskLevel) -> RiskResponse:
    return RiskResponse(
        chunk_id="security-test",
        language="English",
        ai_probability=probability,
        predicted_label=1 if probability >= 0.5396616505249373 else 0,
        confidence=0.9,
        model_version="baseline-logistic-v2",
        preprocessing_version="summary-v2",
        inference_latency_ms=35.0,
        risk_score=probability * 100,
        risk_level=level,
    )


@pytest.mark.parametrize(
    ("probability", "level", "action", "allowed"),
    [
        (0.10, RiskLevel.LOW, SecurityAction.ALLOW, True),
        (0.40, RiskLevel.MEDIUM, SecurityAction.WARN_VERIFY, True),
        (0.70, RiskLevel.HIGH, SecurityAction.REQUIRE_SECONDARY_VERIFICATION, False),
        (0.95, RiskLevel.HIGH, SecurityAction.HOLD_ESCALATE, False),
    ],
)
def test_m5_actions_are_driven_by_m3_result(probability, level, action, allowed):
    decision = decide_action(m3_result(probability, level))
    assert decision.action is action
    assert decision.sensitive_action_allowed is allowed


def test_m5_rejects_tampered_m3_score_and_unauthorized_call():
    result = m3_result(0.4, RiskLevel.MEDIUM).model_copy(update={"risk_score": 90.0})
    with pytest.raises(ValueError):
        decide_action(result)
    mismatched_level = m3_result(0.4, RiskLevel.LOW)
    with pytest.raises(ValueError):
        decide_action(mismatched_level)
    with pytest.raises(PermissionError):
        decide_action(m3_result(0.1, RiskLevel.LOW), authorized=False)


class StaticM1Transport:
    def post(self, url, *, json, timeout):
        from httpx import Response

        return Response(
            200,
            json={
                "synthetic_probability": 0.7,
                "label": 1,
                "confidence": 0.8,
                "model_version": "baseline-logistic-v2",
                "features_version": "summary-v2",
                "chunk_id": json["chunk_id"],
                "language": json["language"],
            },
        )


def test_complete_m3_to_m5_flow_preserves_m3_result():
    m3 = create_m3_app(M1Client(transport=StaticM1Transport()))
    m3_response = TestClient(m3).post(
        "/analyze",
        json={
            "waveform": [0.0],
            "sample_rate": 16000,
            "chunk_id": "e2e-001",
            "language": "English",
        },
    )
    assert m3_response.status_code == 200
    m3_result_body = m3_response.json()
    result = RiskResponse.model_validate(m3_result_body)
    decision = decide_action(result)
    assert decision.action is SecurityAction.REQUIRE_SECONDARY_VERIFICATION
    assert result.ai_probability == 0.7
    assert result.risk_score == 70.0
    assert result.risk_level is RiskLevel.HIGH


def test_m4_gateway_returns_m3_fields_and_m5_action(monkeypatch):
    from m4_service import api

    captured = {}

    def fake_m3(request, *, base_url, timeout):
        captured["base_url"] = base_url
        return m3_result(0.1, RiskLevel.LOW)

    monkeypatch.setattr(api, "_m3_result", fake_m3)
    response = TestClient(create_m4_app()).post(
        "/analyze",
        json={
            "waveform": [0.0],
            "sample_rate": 16000,
            "chunk_id": "gateway-001",
            "language": "English",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["risk_score"] == 10.0
    assert body["risk_level"] == "low"
    assert body["security"]["action"] == "allow"
    assert body["analysis_status"] == "complete"


def test_m4_gateway_requires_configured_api_key(monkeypatch):
    monkeypatch.setenv("M4_API_KEY", "integration-secret")
    response = TestClient(create_m4_app()).post(
        "/analyze",
        json={
            "waveform": [0.0],
            "sample_rate": 16000,
            "chunk_id": "auth-001",
            "language": "English",
        },
    )
    assert response.status_code == 401
