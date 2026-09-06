"""Non-blocking shadow predictor -- candidate-gradient-boosting-v1.

Rules
-----
* Runs AFTER the production baseline-v2 returns its response.
* Never raises or blocks the caller -- all errors are swallowed and logged.
* Does NOT modify the Prediction returned to the user.
* Threshold: 0.5000  (candidate default).
* Logs every prediction and every disagreement to m2_shadow_log.jsonl.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

_CANDIDATE_THRESHOLD = 0.5000
_CANDIDATE_ARTIFACT = (
    Path(__file__).resolve().parents[1]
    / "model_artifacts"
    / "candidate-gradient-boosting-v1.joblib"
)
_LOG_PATH = (
    Path(__file__).resolve().parents[2]
    / "M1_dataset"
    / "m2_shadow_log.jsonl"
)

# ---- lazy model load --------------------------------------------------------

_lock = threading.Lock()
_model: Any = None
_load_error: str | None = None
_loaded = False


def _load_candidate() -> None:
    global _model, _load_error, _loaded
    if _loaded:
        return
    with _lock:
        if _loaded:
            return
        try:
            import joblib  # type: ignore

            _model = joblib.load(_CANDIDATE_ARTIFACT)
            print(f"[shadow] candidate loaded: {_CANDIDATE_ARTIFACT}")
        except Exception as exc:
            _load_error = str(exc)
            print(f"[shadow] WARNING -- candidate load failed: {exc}")
        finally:
            _loaded = True


# ---- logging ----------------------------------------------------------------

def _write_log(record: dict) -> None:
    try:
        _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with _LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
    except Exception:
        pass  # logging must never crash the caller


# ---- public API -------------------------------------------------------------

def run_shadow(
    *,
    chunk_id: str,
    waveform: list[float],
    sample_rate: int,
    language: str,
    baseline_prob: float,
    baseline_label: int,
    baseline_latency_ms: float,
) -> None:
    """Fire-and-forget: run candidate inference and log results (non-blocking)."""
    threading.Thread(
        target=_shadow_worker,
        kwargs=dict(
            chunk_id=chunk_id,
            waveform=waveform,
            sample_rate=sample_rate,
            language=language,
            baseline_prob=baseline_prob,
            baseline_label=baseline_label,
            baseline_latency_ms=baseline_latency_ms,
        ),
        daemon=True,
        name=f"shadow-{chunk_id}",
    ).start()


def _shadow_worker(
    *,
    chunk_id: str,
    waveform: list[float],
    sample_rate: int,
    language: str,
    baseline_prob: float,
    baseline_label: int,
    baseline_latency_ms: float,
) -> None:
    _load_candidate()
    record: dict = {
        "chunk_id": chunk_id,
        "language": language,
        "baseline_prob": round(baseline_prob, 6),
        "baseline_label": baseline_label,
        "baseline_latency_ms": round(baseline_latency_ms, 3),
        "candidate_prob": None,
        "candidate_label": None,
        "candidate_latency_ms": None,
        "agree": None,
        "disagreement_type": None,
        "error": None,
    }

    if _model is None:
        record["error"] = _load_error or "model unavailable"
        _write_log(record)
        return

    try:
        from ml_service.preprocessing import extract_features_from_waveform

        t0 = time.perf_counter()
        feats = extract_features_from_waveform(waveform, sample_rate)
        X = [list(feats.values)]
        prob_row = _model.predict_proba(X)[0]
        # class index 1 == AI_GENERATED
        candidate_prob = float(prob_row[1])
        candidate_label = 1 if candidate_prob >= _CANDIDATE_THRESHOLD else 0
        latency_ms = (time.perf_counter() - t0) * 1000

        record["candidate_prob"] = round(candidate_prob, 6)
        record["candidate_label"] = candidate_label
        record["candidate_latency_ms"] = round(latency_ms, 3)
        record["agree"] = candidate_label == baseline_label

        if not record["agree"]:
            if candidate_label == 1 and baseline_label == 0:
                record["disagreement_type"] = "candidate_extra_ai_flag"
            elif candidate_label == 0 and baseline_label == 1:
                record["disagreement_type"] = "candidate_missed_ai"

    except Exception as exc:
        record["error"] = str(exc)

    _write_log(record)
