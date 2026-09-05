from fastapi.testclient import TestClient

from ml_service.api import create_app
from ml_service.predictor import Predictor


def test_predict_endpoint_contract():
    client = TestClient(create_app(Predictor()))
    response = client.post(
        "/predict",
        json={
            "waveform": [0.0] * 80,
            "sample_rate": 16000,
            "chunk_id": "abc-001",
            "language": "Tamil",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["chunk_id"] == "abc-001"
    assert 0.0 <= body["synthetic_probability"] <= 1.0
    assert body["quality_flag"] == "model_unavailable"
    assert body["label"] in (0, 1)
    assert body["confidence"] < 0.6


def test_health_does_not_claim_model_loaded():
    client = TestClient(create_app(Predictor()))
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["model_configured"] is False
    assert body["cpu_only"] is True
