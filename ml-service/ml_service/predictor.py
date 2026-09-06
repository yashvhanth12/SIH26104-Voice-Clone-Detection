"""Thread-safe, one-load predictor with an explicitly low-quality test fallback."""

from __future__ import annotations

import json
import pickle
import threading
import time
from pathlib import Path
from typing import Any

from .config import Settings
from .preprocessing import extract_features_from_waveform
from .schemas import AI_GENERATED, Label, Language, Prediction

try:
    from .shadow import run_shadow as _run_shadow
except Exception:  # pragma: no cover
    _run_shadow = None  # type: ignore


class ModelUnavailableError(RuntimeError):
    """Configured artifact is unavailable or cannot be loaded."""


class Predictor:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings.from_env()
        self._model: Any = None
        self._loaded = False
        self._lock = threading.Lock()
        self._version = "mock-v1"

    @property
    def model_configured(self) -> bool:
        return self.settings.resolved_model_artifact() is not None

    @property
    def model_loaded(self) -> bool:
        return self._loaded

    @property
    def model_version(self) -> str:
        return self._version

    def _load_once(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            path = self.settings.resolved_model_artifact()
            if path is None:
                if not self.settings.allow_mock:
                    raise ModelUnavailableError("no model artifact configured")
                self._loaded = True
                return
            if not path.is_file():
                raise ModelUnavailableError(f"model artifact does not exist: {path}")
            try:
                if path.suffix.lower() == ".json":
                    payload = json.loads(path.read_text(encoding="utf-8"))
                    if payload.get("metadata_schema_version") != "1":
                        raise ValueError("unsupported metadata schema")
                    self._model = payload
                    self._version = str(payload.get("model_version", path.stem))
                else:
                    if path.suffix.lower() == ".joblib":
                        try:
                            import joblib
                        except ImportError:
                            joblib = None
                        if joblib is not None:
                            self._model = joblib.load(path)
                        else:
                            with path.open("rb") as handle:
                                self._model = pickle.load(handle)
                    else:
                        with path.open("rb") as handle:
                            self._model = pickle.load(handle)
                    self._version = str(getattr(self._model, "model_version", path.stem))
            except Exception as exc:
                raise ModelUnavailableError(f"unable to load model artifact: {exc}") from exc
            self._loaded = True

    def predict(
        self,
        waveform: list[float],
        sample_rate: int,
        chunk_id: str,
        language: Language | str,
    ) -> Prediction:
        self._load_once()
        language = Language(language)
        t_baseline_start = time.perf_counter()
        features = extract_features_from_waveform(waveform, sample_rate)
        if self._model is None:
            # This is intentionally deterministic and visibly not a model
            # result.  Never return a deceptively high-confidence prediction.
            score = sum(features.values) / len(features.values)
            label = Label.AI_GENERATED if score >= 0.5 else Label.REAL
            return Prediction(
                chunk_id=chunk_id,
                synthetic_probability=score,
                label=label,
                confidence=0.51,
                quality_flag="model_unavailable",
                language=language,
                model_version=self._version,
                features_version=features.version,
            )
        if isinstance(self._model, dict):
            # JSON artifacts are metadata-only until a real estimator is supplied.
            raise ModelUnavailableError("metadata artifact has no executable estimator")
        values = [list(features.values)]
        try:
            raw_label = int(self._model.predict(values)[0])
            probabilities = getattr(self._model, "predict_proba", None)
            confidence = 0.5
            synthetic_probability = 1.0 if raw_label == AI_GENERATED else 0.0
            if probabilities is not None:
                probability_row = probabilities(values)[0]
                synthetic_probability = float(probability_row[AI_GENERATED])
                confidence = float(max(probability_row))
            baseline_latency_ms = (time.perf_counter() - t_baseline_start) * 1000
            prediction = Prediction(
                chunk_id=chunk_id,
                synthetic_probability=max(0.0, min(1.0, synthetic_probability)),
                label=Label(raw_label),
                confidence=max(0.0, min(1.0, confidence)),
                quality_flag="model",
                language=language,
                model_version=self._version,
                features_version=features.version,
            )
            # --- non-blocking shadow: fires AFTER baseline result is built ---
            if _run_shadow is not None:
                try:
                    _run_shadow(
                        chunk_id=chunk_id,
                        waveform=list(waveform),
                        sample_rate=sample_rate,
                        language=str(language.value),
                        baseline_prob=float(synthetic_probability),
                        baseline_label=int(raw_label),
                        baseline_latency_ms=baseline_latency_ms,
                    )
                except Exception:  # pragma: no cover
                    pass  # shadow must never affect production
            return prediction
        except ModelUnavailableError:
            raise
        except Exception as exc:
            raise ModelUnavailableError(f"model inference failed: {exc}") from exc
