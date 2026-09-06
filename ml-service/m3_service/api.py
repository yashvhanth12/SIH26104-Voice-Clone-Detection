"""M3 endpoint that calls M1 and returns a cybersecurity risk assessment."""

from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException

from .client import M1Client, M1IntegrationError, M1TimeoutError
from .risk import assess_m1_result
from .schemas import AudioRequest, RiskResponse


def create_app(m1_client: M1Client | None = None) -> FastAPI:
    client = m1_client or M1Client(
        base_url=os.getenv("M1_BASE_URL", "http://127.0.0.1:8000"),
        timeout_seconds=float(os.getenv("M1_TIMEOUT_SECONDS", "5.0")),
    )
    app = FastAPI(title="SIH26104 M3 Risk Integration", version="1.0")

    @app.post("/analyze", response_model=RiskResponse)
    def analyze(request: AudioRequest) -> RiskResponse:
        try:
            result = client.predict(
                request.waveform,
                request.sample_rate,
                request.chunk_id,
                request.language,
            )
        except M1IntegrationError as exc:
            status = 504 if isinstance(exc, M1TimeoutError) else 502
            raise HTTPException(status_code=status, detail=str(exc)) from exc
        assessment = assess_m1_result(result)
        return RiskResponse(
            chunk_id=result.chunk_id,
            language=result.language,
            ai_probability=result.ai_probability,
            predicted_label=result.predicted_label,
            confidence=result.confidence,
            model_version=result.model_version,
            preprocessing_version=result.preprocessing_version,
            inference_latency_ms=result.inference_latency_ms,
            risk_score=assessment.risk_score,
            risk_level=assessment.risk_level,
        )

    return app


app = create_app()
