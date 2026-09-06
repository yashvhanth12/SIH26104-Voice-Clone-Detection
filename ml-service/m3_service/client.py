"""Strict synchronous client for the frozen M1 /predict endpoint."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Any, Protocol

import httpx


class M1IntegrationError(RuntimeError):
    """Base error for failures crossing the M3 -> M1 boundary."""


class M1TimeoutError(M1IntegrationError):
    """M1 did not answer within the configured timeout."""


class M1ConnectionError(M1IntegrationError):
    """M3 could not connect to M1."""


class M1ResponseError(M1IntegrationError):
    """M1 answered, but its response violated the frozen contract."""


class PostTransport(Protocol):
    def post(self, url: str, *, json: dict[str, Any], timeout: float) -> Any:
        ...


@dataclass(frozen=True)
class M1Result:
    ai_probability: float
    predicted_label: int
    confidence: float
    model_version: str
    preprocessing_version: str
    inference_latency_ms: float
    chunk_id: str
    language: str


class M1Client:
    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        timeout_seconds: float = 5.0,
        transport: PostTransport | None = None,
    ) -> None:
        if timeout_seconds <= 0 or not math.isfinite(timeout_seconds):
            raise ValueError("timeout_seconds must be finite and positive")
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._client = transport or httpx.Client()

    def predict(
        self,
        waveform: list[float],
        sample_rate: int,
        chunk_id: str,
        language: str,
    ) -> M1Result:
        payload = {
            "waveform": waveform,
            "sample_rate": sample_rate,
            "chunk_id": chunk_id,
            "language": language,
        }
        started = time.perf_counter()
        try:
            response = self._client.post(
                f"{self.base_url}/predict",
                json=payload,
                timeout=self.timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise M1TimeoutError("M1 /predict timed out") from exc
        except httpx.HTTPError as exc:
            raise M1ConnectionError(f"unable to reach M1 /predict: {exc}") from exc
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        if response.status_code != 200:
            raise M1ResponseError(
                f"M1 /predict returned HTTP {response.status_code}: {response.text[:200]}"
            )
        try:
            body = response.json()
            result = M1Result(
                ai_probability=_finite_probability(body["synthetic_probability"]),
                predicted_label=_label(body["label"]),
                confidence=_finite_unit(body["confidence"], "confidence"),
                model_version=_required_text(body["model_version"], "model_version"),
                preprocessing_version=_required_text(
                    body["features_version"], "features_version"
                ),
                inference_latency_ms=elapsed_ms,
                chunk_id=_required_text(body["chunk_id"], "chunk_id"),
                language=_required_text(body["language"], "language"),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise M1ResponseError(
                f"M1 /predict returned a malformed response: {exc}"
            ) from exc
        if result.chunk_id != chunk_id or result.language != language:
            raise M1ResponseError("M1 response identity does not match the request")
        return result


def _required_text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{name} must be a non-empty string")
    return value


def _finite_unit(value: Any, name: str) -> float:
    result = float(value)
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError(f"{name} must be finite and in [0, 1]")
    return result


def _finite_probability(value: Any) -> float:
    return _finite_unit(value, "synthetic_probability")


def _label(value: Any) -> int:
    result = int(value)
    if result not in (0, 1):
        raise ValueError("label must be 0 (REAL) or 1 (AI_GENERATED)")
    return result
