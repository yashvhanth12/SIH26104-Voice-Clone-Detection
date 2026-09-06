import math
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from m3_service.api import create_app
from m3_service.client import M1Client
from m3_service.risk import calculate_risk
from ml_service.api import create_app as create_m1_app
from ml_service.config import Settings
from ml_service.predictor import Predictor


class AppTransport:
    def __init__(self, app):
        self.client = TestClient(app)

    def post(self, url, *, json, timeout):
        return self.client.post("/predict", json=json)


def sine_wave() -> list[float]:
    return [0.1 * math.sin(2 * math.pi * 440 * i / 16000) for i in range(16000)]


def test_real_pipeline_receives_m1_output_and_scores_risk():
    m1 = create_m1_app(
        Predictor(
            Settings(
                model_artifact=Path(__file__).parents[1]
                / "model_artifacts"
                / "baseline-v2.joblib",
                allow_mock=False,
            )
        )
    )
    m3 = create_app(M1Client(transport=AppTransport(m1)))
    response = TestClient(m3).post(
        "/analyze",
        json={
            "waveform": sine_wave(),
            "sample_rate": 16000,
            "chunk_id": "integration-001",
            "language": "English",
        },
    )
    body = response.json()
    assert response.status_code == 200
    assert body["ai_probability"] == pytest.approx(0.4167296917585005, abs=1e-12)
    assert body["predicted_label"] == 0
    assert body["model_version"] == "baseline-logistic-v2"
    assert body["preprocessing_version"] == "summary-v2"
    assert body["risk_score"] == pytest.approx(body["ai_probability"] * 100)
    assert body["risk_level"] == "medium"
    assert body["inference_latency_ms"] >= 0


@pytest.mark.parametrize(
    ("probability", "level"),
    [(0.10, "low"), (0.35, "medium"), (0.64, "medium"), (0.65, "high"), (0.99, "high")],
)
def test_risk_thresholds_are_explicit(probability, level):
    assert calculate_risk(probability).risk_level.value == level


class StaticTransport:
    def __init__(self, response):
        self.response = response

    def post(self, url, *, json, timeout):
        return self.response


def test_ai_generated_and_borderline_m1_outputs_are_consumed():
    for probability, expected in ((0.9, "high"), (0.35, "medium")):
        response = httpx.Response(
            200,
            json={
                "synthetic_probability": probability,
                "label": 1 if probability >= 0.5396616505249373 else 0,
                "confidence": 0.9,
                "model_version": "baseline-logistic-v2",
                "features_version": "summary-v2",
                "chunk_id": "case",
                "language": "Hindi",
            },
        )
        result = TestClient(
            create_app(M1Client(transport=StaticTransport(response)))
        ).post(
            "/analyze",
            json={
                "waveform": [0.0],
                "sample_rate": 16000,
                "chunk_id": "case",
                "language": "Hindi",
            },
        )
        assert result.status_code == 200
        assert result.json()["risk_level"] == expected


def test_invalid_audio_is_rejected_before_m1_call():
    response = TestClient(create_app(M1Client())).post(
        "/analyze",
        json={
            "waveform": [],
            "sample_rate": 16000,
            "chunk_id": "bad",
            "language": "English",
        },
    )
    assert response.status_code == 422


def test_m1_timeout_maps_to_gateway_timeout():
    class TimeoutTransport:
        def post(self, url, *, json, timeout):
            raise httpx.ReadTimeout("timed out")

    response = TestClient(
        create_app(M1Client(transport=TimeoutTransport()))
    ).post(
        "/analyze",
        json={
            "waveform": [0.0],
            "sample_rate": 16000,
            "chunk_id": "timeout",
            "language": "English",
        },
    )
    assert response.status_code == 504


def test_m1_connection_failure_maps_to_bad_gateway():
    class ConnectionTransport:
        def post(self, url, *, json, timeout):
            raise httpx.ConnectError("connection refused")

    response = TestClient(
        create_app(M1Client(transport=ConnectionTransport()))
    ).post(
        "/analyze",
        json={
            "waveform": [0.0],
            "sample_rate": 16000,
            "chunk_id": "connection",
            "language": "English",
        },
    )
    assert response.status_code == 502


@pytest.mark.parametrize(
    "body",
    [
        {"confidence": 0.5},
        {
            "synthetic_probability": 1.5,
            "label": 1,
            "confidence": 0.5,
            "model_version": "v",
            "features_version": "summary-v2",
            "chunk_id": "bad",
            "language": "English",
        },
    ],
)
def test_malformed_m1_response_maps_to_bad_gateway(body):
    response = httpx.Response(200, json=body)
    client = M1Client(transport=StaticTransport(response))
    result = TestClient(create_app(client)).post(
        "/analyze",
        json={
            "waveform": [0.0],
            "sample_rate": 16000,
            "chunk_id": "bad",
            "language": "English",
        },
    )
    assert result.status_code == 502
