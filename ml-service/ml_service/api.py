"""FastAPI application for the audio authenticity contract."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from .config import Settings
from .predictor import ModelUnavailableError, Predictor
from .schemas import HealthResponse, PredictRequest, Prediction


def create_app(predictor: Predictor | None = None) -> FastAPI:
    settings = predictor.settings if predictor else Settings.from_env()
    service_predictor = predictor or Predictor(settings)
    app = FastAPI(title="SIH26104 Audio Authenticity ML Service", version="1.0")

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            model_configured=service_predictor.model_configured,
            model_loaded=service_predictor.model_loaded,
            model_version=service_predictor.model_version,
            cpu_only=settings.cpu_only,
        )

    @app.post("/predict", response_model=Prediction)
    def predict(request: PredictRequest) -> Prediction:
        try:
            return service_predictor.predict(
                request.waveform,
                request.sample_rate,
                request.chunk_id,
                request.language,
            )
        except (ValueError, ModelUnavailableError) as exc:
            status = 503 if isinstance(exc, ModelUnavailableError) else 422
            raise HTTPException(status_code=status, detail=str(exc)) from exc

    return app


app = create_app()
