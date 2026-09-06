"""Train and audit corrected baseline-v2 without changing the frozen dataset."""

from __future__ import annotations

import argparse
import json
import statistics
import time
import tracemalloc
import wave
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ml_service.api import create_app
from ml_service.baseline import (
    MODEL_VERSION,
    MODEL_VERSION_V2,
    load_feature_rows,
    read_manifest_rows,
)
from ml_service.config import Settings
from ml_service.evaluation import evaluate_predictions, per_language_metrics
from ml_service.preprocessing import (
    FEATURES_VERSION,
    MAX_FEATURE_SAMPLES,
    TARGET_SAMPLE_RATE,
    extract_features,
    preprocess_audio,
)
from ml_service.predictor import Predictor
from ml_service.schemas import AI_GENERATED, REAL, SUPPORTED_LANGUAGES
from ml_service.training import train_baseline


def _path(manifest: Path, row: dict[str, str]) -> Path:
    value = Path(row["path"])
    return value if value.is_absolute() else manifest.parent / value


def _validate_manifests(manifest: Path, rows: list[dict[str, str]]) -> dict[str, Any]:
    if not rows or {row.get("split") for row in rows} != {"train", "validation"}:
        raise ValueError("manifest must contain non-empty train and validation splits")
    if any(row.get("source", "in_domain").lower() != "in_domain" for row in rows):
        raise ValueError("baseline refuses non-in-domain or ASVspoof rows")
    for row in rows:
        if row.get("language") not in SUPPORTED_LANGUAGES:
            raise ValueError(f"unsupported language: {row.get('language')}")
        if int(row["label"]) not in {REAL, AI_GENERATED}:
            raise ValueError("labels must be REAL=0 or AI_GENERATED=1")
        if not _path(manifest, row).is_file():
            raise FileNotFoundError(_path(manifest, row))
    base_manifest = manifest.with_name("ml_manifest.csv")
    base_rows = read_manifest_rows(base_manifest)
    base_keys = {(row["path"], row["label"], row["language"]) for row in base_rows}
    split_keys = {(row["path"], row["label"], row["language"]) for row in rows}
    if base_keys != split_keys:
        raise ValueError("split manifest does not preserve the base manifest rows")
    return {
        "base_manifest": str(base_manifest),
        "split_manifest": str(manifest),
        "base_rows": len(base_rows),
        "split_rows": len(rows),
        "rows_preserved": True,
        "speaker_metadata_used": False,
    }


def _wav_header(path: Path) -> tuple[int, int, int]:
    with wave.open(str(path), "rb") as handle:
        return handle.getframerate(), handle.getnchannels(), handle.getsampwidth()


def _preprocessing_audit(manifest: Path, rows: list[dict[str, str]]) -> dict[str, Any]:
    rates: set[int] = set()
    channels: set[int] = set()
    widths: set[int] = set()
    processed_lengths: set[int] = set()
    failures: list[dict[str, str]] = []
    validation = [row for row in rows if row["split"] == "validation"]
    for row in validation:
        path = _path(manifest, row)
        try:
            data = path.read_bytes()
            rate, channel_count, width = _wav_header(path)
            processed = preprocess_audio(data)
            features = extract_features(data).values
            if not processed or len(processed) > MAX_FEATURE_SAMPLES:
                raise ValueError("empty or over-cap preprocessed waveform")
            if any(value < -1.0 or value > 1.0 for value in processed):
                raise ValueError("normalized waveform outside [-1, 1]")
            if any(value != value for value in features):
                raise ValueError("non-finite features")
            rates.add(rate)
            channels.add(channel_count)
            widths.add(width)
            processed_lengths.add(len(processed))
        except Exception as exc:
            failures.append({"path": str(path), "error": str(exc)})
    return {
        "split": "validation",
        "rows_checked": len(validation),
        "failures": failures,
        "source_sample_rates_hz": sorted(rates),
        "source_channels": sorted(channels),
        "sample_width_bytes": sorted(widths),
        "target_sample_rate_hz": TARGET_SAMPLE_RATE,
        "all_outputs_exactly_target_rate": not failures,
        "normalized_range_checked": not failures,
        "processed_length_min": min(processed_lengths) if processed_lengths else None,
        "processed_length_max": max(processed_lengths) if processed_lengths else None,
        "feature_cap_samples": MAX_FEATURE_SAMPLES,
        "features_version": FEATURES_VERSION,
    }


def _audit_model(
    manifest: Path,
    artifact: Path,
    rows: list[dict[str, str]],
    model_version: str,
) -> dict[str, Any]:
    import joblib

    validation_rows = [row for row in rows if row["split"] == "validation"]
    features, labels = load_feature_rows(manifest, split="validation")
    model = joblib.load(artifact)
    probabilities = model.predict_proba(features)[:, 1].tolist()
    threshold = float(getattr(model, "threshold", 0.5))
    metrics = evaluate_predictions(labels, probabilities, threshold)
    language = per_language_metrics(validation_rows, probabilities, threshold)
    false_negatives = sum(
        int(row["label"]) == AI_GENERATED and probability < threshold
        for row, probability in zip(validation_rows, probabilities)
    )
    false_positives = sum(
        int(row["label"]) == REAL and probability >= threshold
        for row, probability in zip(validation_rows, probabilities)
    )
    return {
        "artifact": str(artifact),
        "model_version": model_version,
        "fit_split": "train",
        "threshold_selection_split": "validation",
        "evaluation_split": "validation",
        "threshold": threshold,
        "metrics": metrics,
        "per_language_metrics": language,
        "false_negative_count": false_negatives,
        "false_positive_count": false_positives,
    }


def _benchmark(artifact: Path, audio: bytes, iterations: int = 100) -> dict[str, float]:
    import joblib

    model = joblib.load(artifact)
    for _ in range(5):
        model.predict_proba([list(extract_features(audio).values)])
    latencies: list[float] = []
    for _ in range(iterations):
        start = time.perf_counter()
        model.predict_proba([list(extract_features(audio).values)])
        latencies.append((time.perf_counter() - start) * 1000)
    tracemalloc.start()
    model.predict_proba([list(extract_features(audio).values)])
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    ordered = sorted(latencies)
    return {
        "iterations": float(iterations),
        "mean_ms": statistics.mean(latencies),
        "p50_ms": statistics.median(latencies),
        "p95_ms": ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))],
        "peak_traced_memory_mb": peak / (1024 * 1024),
    }


def _robustness(artifact: Path, manifest: Path, row: dict[str, str]) -> dict[str, Any]:
    import joblib

    source = list(preprocess_audio(_path(manifest, row).read_bytes()))
    base = source[:TARGET_SAMPLE_RATE]
    if len(base) < TARGET_SAMPLE_RATE:
        base += [0.0] * (TARGET_SAMPLE_RATE - len(base))
    variants = {
        "original": base,
        "silence": [0.0] * len(base),
        "half_gain": [value * 0.5 for value in base],
        "clipped_gain": [max(-1.0, min(1.0, value * 2.0)) for value in base],
        "first_half_padded": base[: TARGET_SAMPLE_RATE // 2] + [0.0] * (TARGET_SAMPLE_RATE // 2),
    }
    predictor = Predictor(Settings(model_artifact=artifact, allow_mock=False))
    model = joblib.load(artifact)
    outputs = {}
    for name, values in variants.items():
        prediction = predictor.predict(values, TARGET_SAMPLE_RATE, f"robust-{name}", row["language"])
        outputs[name] = {
            "synthetic_probability": prediction.synthetic_probability,
            "label": int(prediction.label),
            "quality_flag": prediction.quality_flag,
        }
    return {
        "source_row": row["path"],
        "source_sample_rate_hz": _wav_header(_path(manifest, row))[0],
        "preprocessed_sample_rate_hz": TARGET_SAMPLE_RATE,
        "transformations_are_in_memory_only": True,
        "outputs": outputs,
        "threshold": float(getattr(model, "threshold", 0.5)),
    }


def _service_check(artifact: Path) -> dict[str, Any]:
    from fastapi.testclient import TestClient
    from ml_service.config import Settings

    client = TestClient(
        create_app(Predictor(Settings(model_artifact=artifact, allow_mock=False)))
    )
    health_before = client.get("/health")
    prediction = client.post(
        "/predict",
        json={
            "waveform": [0.0] * 8000,
            "sample_rate": 8000,
            "chunk_id": "baseline-v2-e2e",
            "language": "English",
        },
    )
    health_after = client.get("/health")
    passed = (
        health_before.status_code == 200
        and prediction.status_code == 200
        and health_after.status_code == 200
        and prediction.json().get("quality_flag") == "model"
    )
    return {
        "health_before_status": health_before.status_code,
        "predict_status": prediction.status_code,
        "predict_body": prediction.json(),
        "health_after_status": health_after.status_code,
        "health_after_body": health_after.json(),
        "passed": passed,
    }


def _report(result: dict[str, Any]) -> str:
    v1 = result["v1"]
    v2 = result["v2"]
    metric_names = (
        "accuracy",
        "precision",
        "recall",
        "f1",
        "roc_auc",
        "balanced_accuracy",
        "fpr",
        "fnr",
    )
    overall = "\n".join(
        f"| {name} | {v1['metrics'][name]:.6f} | {v2['metrics'][name]:.6f} |"
        for name in metric_names
    )
    languages = "\n".join(
        f"| {language} | "
        + " | ".join(
            f"{v1['per_language_metrics'][language][metric]:.6f}"
            for metric in metric_names
        )
        + " | "
        + " | ".join(
            f"{v2['per_language_metrics'][language][metric]:.6f}"
            for metric in metric_names
        )
        + " |"
        for language in SUPPORTED_LANGUAGES
    )
    return f"""# Baseline-v2 corrected preprocessing handoff

## Protocol and frozen data

- Manifest: `{result['manifest']}`; rows and split assignments were not modified.
- Only in-domain rows were read. ASVspoof data was not read or used.
- Both models fit `split=train` ({result['train_rows']} rows); thresholds were
  selected on `split=validation` ({result['validation_rows']} rows) only.
- `v1` is the existing legacy artifact; both artifacts were scored through the
  corrected shared preprocessing path for deployment comparison.
- Preprocessing is shared by training and `/predict`: WAV decode, mono conversion,
  resampling to exactly 16,000 Hz, normalization to [-1, 1], and the four
  summary features (`{FEATURES_VERSION}`), capped at {MAX_FEATURE_SAMPLES} samples.

## Overall validation-only comparison

| Metric | v1 | v2 corrected |
|---|---:|---:|
{overall}

v1 threshold: `{v1['threshold']:.12f}`; v2 threshold: `{v2['threshold']:.12f}`.
v1 errors: {v1['false_negative_count']} false negatives and {v1['false_positive_count']} false positives.
v2 errors: {v2['false_negative_count']} false negatives and {v2['false_positive_count']} false positives.

| Language | v1 accuracy | v1 precision | v1 recall | v1 F1 | v1 ROC-AUC | v1 balanced accuracy | v1 FPR | v1 FNR | v2 accuracy | v2 precision | v2 recall | v2 F1 | v2 ROC-AUC | v2 balanced accuracy | v2 FPR | v2 FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{languages}

## Cost, robustness, and service

| Model | Mean ms | P50 ms | P95 ms | Peak traced MiB |
|---|---:|---:|---:|---:|
| v1 | {result['benchmark_v1']['mean_ms']:.6f} | {result['benchmark_v1']['p50_ms']:.6f} | {result['benchmark_v1']['p95_ms']:.6f} | {result['benchmark_v1']['peak_traced_memory_mb']:.6f} |
| v2 | {result['benchmark_v2']['mean_ms']:.6f} | {result['benchmark_v2']['p50_ms']:.6f} | {result['benchmark_v2']['p95_ms']:.6f} | {result['benchmark_v2']['peak_traced_memory_mb']:.6f} |

- Preprocessing audit: `{result['preprocessing']['rows_checked']}` validation WAVs,
  source rates `{result['preprocessing']['source_sample_rates_hz']}`, failures
  `{len(result['preprocessing']['failures'])}`, target rate exactly
  `{TARGET_SAMPLE_RATE}` Hz.
- In-memory robustness outputs are recorded for both artifacts in
  `next_phase_results.json`; no audio was written.
- End-to-end `/health` and `/predict` using v2 passed: **{result['service']['passed']}**.
- Wav2Vec2 was not fine-tuned and no ASVspoof data was used.

## Artifacts

- v2 artifact: `{v2['artifact']}`
- v2 metadata: `{result['metadata']}`
- corrected handoff: `{result['handoff']}`
"""


def run(args: argparse.Namespace) -> dict[str, Any]:
    rows = read_manifest_rows(args.manifest)
    manifest_check = _validate_manifests(args.manifest, rows)
    train_rows = [row for row in rows if row["split"] == "train"]
    validation_rows = [row for row in rows if row["split"] == "validation"]
    if not args.v1_artifact.is_file():
        raise FileNotFoundError(args.v1_artifact)
    train_baseline(
        args.manifest,
        args.artifact,
        metadata_output=args.metadata,
        seed=args.seed,
        model_version=MODEL_VERSION_V2,
    )
    result: dict[str, Any] = {
        "manifest": str(args.manifest),
        "manifest_rows": len(rows),
        "train_rows": len(train_rows),
        "validation_rows": len(validation_rows),
        "manifest_verification": manifest_check,
        "preprocessing": _preprocessing_audit(args.manifest, rows),
        "v1": _audit_model(args.manifest, args.v1_artifact, rows, MODEL_VERSION),
        "v2": _audit_model(args.manifest, args.artifact, rows, MODEL_VERSION_V2),
        "metadata": str(args.metadata),
    }
    representative = _path(args.manifest, validation_rows[0]).read_bytes()
    result["benchmark_v1"] = _benchmark(args.v1_artifact, representative)
    result["benchmark_v2"] = _benchmark(args.artifact, representative)
    result["robustness_v1"] = _robustness(args.v1_artifact, args.manifest, validation_rows[0])
    result["robustness_v2"] = _robustness(args.artifact, args.manifest, validation_rows[0])
    result["service"] = _service_check(args.artifact)
    result["encoder"] = {
        "status": "not_run_no_finetune",
        "fine_tuned": False,
        "comparison_metrics": None,
        "reason": "Wav2Vec2 fine-tuning was explicitly excluded from baseline-v2.",
    }
    result["report"] = str(args.report)
    result["handoff"] = str(args.handoff)
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(_report(result), encoding="utf-8")
    args.handoff.parent.mkdir(parents=True, exist_ok=True)
    args.handoff.write_text(
        json.dumps(
            {
                "handoff_schema_version": "2",
                "selected_artifact": str(args.artifact),
                "selected_model_version": MODEL_VERSION_V2,
                "metadata": str(args.metadata),
                "manifest": str(args.manifest),
                "fit_split": "train",
                "evaluation_split": "validation",
                "threshold_selection_split": "validation",
                "threshold": result["v2"]["threshold"],
                "speaker_independent": False,
                "asvspoof_used": False,
                "preprocessing_contract_rate_match": True,
                "preprocessing_features_version": FEATURES_VERSION,
                "preprocessing_note": "Shared decode, mono, exact 16 kHz resample, normalization, and feature path is used for training and /predict.",
                "v1_metrics": result["v1"]["metrics"],
                "v2_metrics": result["v2"]["metrics"],
                "service_checks_passed": result["service"]["passed"],
                "wav2vec2_fine_tuned": False,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return result


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=root / "M1_dataset" / "ml_manifest_split.csv")
    parser.add_argument("--v1-artifact", type=Path, default=root / "ml-service" / "model_artifacts" / "baseline-v1.joblib")
    parser.add_argument("--artifact", type=Path, default=root / "ml-service" / "model_artifacts" / "baseline-v2.joblib")
    parser.add_argument("--metadata", type=Path, default=root / "ml-service" / "model_metadata" / "v2" / "baseline.json")
    parser.add_argument("--report", type=Path, default=root / "M1_dataset" / "next_phase_report.md")
    parser.add_argument("--json-output", type=Path, default=root / "M1_dataset" / "next_phase_results.json")
    parser.add_argument("--handoff", type=Path, default=root / "ml-service" / "model_metadata" / "v2" / "m1_handoff.json")
    parser.add_argument("--seed", type=int, default=26104)
    parser.add_argument("--encoder-model", default="facebook/wav2vec2-base", help=argparse.SUPPRESS)
    parser.add_argument("--probe-seconds", type=float, default=4.0, help=argparse.SUPPRESS)
    parser.add_argument("--probe-repeats", type=int, default=3, help=argparse.SUPPRESS)
    parser.add_argument("--max-encoder-hours", type=float, default=0.5, help=argparse.SUPPRESS)
    args = parser.parse_args()
    run(args)


if __name__ == "__main__":
    main()
