"""Train and evaluate the small in-domain CPU baseline.

The command intentionally accepts only the checked-in split manifest.  It
never rewrites audio or either manifest and never reads the ASVspoof archive.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
import tracemalloc
import wave
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ml_service.baseline import MODEL_VERSION, load_feature_rows, read_manifest_rows
from ml_service.evaluation import evaluate_predictions, per_language_metrics
from ml_service.preprocessing import FEATURES_VERSION, extract_features
from ml_service.schemas import AI_GENERATED, REAL, SUPPORTED_LANGUAGES
from ml_service.training import train_baseline


def _duration(path: Path) -> float | None:
    try:
        with wave.open(str(path), "rb") as wav:
            return wav.getnframes() / wav.getframerate()
    except (OSError, wave.Error, EOFError):
        return None


def _validate_manifest(rows: list[dict[str, str]]) -> None:
    if not rows:
        raise ValueError("split manifest is empty")
    for row in rows:
        if row.get("source", "in_domain").lower() != "in_domain":
            raise ValueError("baseline refuses non-in-domain or ASVspoof rows")
        if row.get("split") not in {"train", "validation"}:
            raise ValueError("baseline requires train and validation split values")
        if row.get("language") not in SUPPORTED_LANGUAGES:
            raise ValueError(f"unsupported language: {row.get('language')}")
        if int(row["label"]) not in {REAL, AI_GENERATED}:
            raise ValueError("labels must be REAL=0 or AI_GENERATED=1")
        path = Path(row["path"])
        if not path.is_file():
            raise FileNotFoundError(path)


def _inspect_manifests(split_manifest: Path, split_rows: list[dict[str, str]]) -> dict:
    base_manifest = split_manifest.with_name("ml_manifest.csv")
    base_rows = read_manifest_rows(base_manifest)
    base_keys = {(row["path"], row["label"], row["language"]) for row in base_rows}
    split_keys = {(row["path"], row["label"], row["language"]) for row in split_rows}
    if base_keys != split_keys:
        raise ValueError("split manifest does not preserve the base manifest rows")
    return {
        "base_manifest": str(base_manifest),
        "split_manifest": str(split_manifest),
        "languages": sorted({row["language"] for row in split_rows}),
        "labels": sorted({int(row["label"]) for row in split_rows}),
        "sources": sorted({row.get("source", "") for row in split_rows}),
        "base_rows": len(base_rows),
        "split_rows": len(split_rows),
        "rows_preserved": True,
        "speaker_metadata_used": False,
    }


def _benchmark(model, audio: bytes, iterations: int = 100) -> dict[str, float]:
    features = list(extract_features(audio).values)
    for _ in range(5):
        model.predict_proba([features])
    latencies = []
    tracemalloc.start()
    for _ in range(iterations):
        start = time.perf_counter()
        values = list(extract_features(audio).values)
        model.predict_proba([values])
        latencies.append((time.perf_counter() - start) * 1000)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    ordered = sorted(latencies)
    p95_index = min(len(ordered) - 1, int(0.95 * len(ordered)))
    return {
        "iterations": iterations,
        "mean_ms": statistics.mean(latencies),
        "p50_ms": statistics.median(latencies),
        "p95_ms": ordered[p95_index],
        "peak_traced_memory_mb": peak / (1024 * 1024),
    }


def _metric_table(metrics: dict) -> str:
    keys = (
        "accuracy",
        "precision",
        "recall",
        "f1",
        "roc_auc",
        "balanced_accuracy",
        "fpr",
        "fnr",
    )
    return "\n".join(f"| {key} | {metrics[key]:.4f} |" for key in keys)


def _write_report(
    report_path: Path,
    *,
    manifest: Path,
    rows: list[dict[str, str]],
    threshold: float,
    metrics: dict,
    language_metrics: dict,
    benchmark: dict,
    false_negatives: list[dict],
    short_samples: list[dict],
    artifact: Path,
    metadata: Path,
) -> None:
    split_counts = {}
    label_counts = {}
    for row in rows:
        split_counts[row["split"]] = split_counts.get(row["split"], 0) + 1
        key = f"{row['split']}/{row['language']}/{row['label']}"
        label_counts[key] = label_counts.get(key, 0) + 1
    language_table = "\n".join(
        f"| {language} | {values['count']} | {values['accuracy']:.4f} | "
        f"{values['precision']:.4f} | {values['recall']:.4f} | {values['f1']:.4f} | "
        f"{values['roc_auc']:.4f} | {values['balanced_accuracy']:.4f} | "
        f"{values['fpr']:.4f} | {values['fnr']:.4f} |"
        for language, values in language_metrics.items()
    )
    fn_table = "\n".join(
        f"| `{item['path']}` | {item['language']} | {item['duration_seconds']:.3f} | "
        f"{item['probability']:.4f} |"
        for item in false_negatives
    ) or "| None | — | — | — |"
    short_table = "\n".join(
        f"| `{item['path']}` | {item['language']} | {item['label']} | "
        f"{item['duration_seconds']:.3f} | {item['probability']:.4f} |"
        for item in short_samples[:20]
    ) or "| None | — | — | — | — |"
    text = f"""# M1 baseline evaluation

## Scope and protocol

- Manifest: `{manifest}`
- In-domain rows only; ASVspoof and other OOD data were not read or used.
- Fitting used **train rows only** ({split_counts.get('train', 0)} rows).
- Threshold selection and all reported evaluation used **validation rows only**
  ({split_counts.get('validation', 0)} rows).
- Labels: `REAL=0`, `AI_GENERATED=1`; languages: English, Hindi, Tamil.
- Speaker metadata is not used or reported. The manifest's identifiers are not
  confirmed speaker identities, so this is not a speaker-independent claim.

## Preprocessing and model

The representative WAV preprocessing decodes PCM, converts to mono, resamples
to 16 kHz, normalizes to [-1, 1], and computes mean, RMS, zero-crossing rate,
and peak amplitude (`{FEATURES_VERSION}`). Feature extraction is capped at
32,000 samples for bounded CPU work. The model is a
`StandardScaler + LogisticRegression` estimator; no pretrained model or
ASVspoof data is used.

- Artifact: `{artifact}`
- Metadata: `{metadata}`
- Validation-selected threshold: `{threshold:.8f}`
- Rows by split: `{split_counts}`

## Validation metrics

| Metric | Value |
|---|---:|
{_metric_table(metrics)}

Confusion matrix (rows `REAL`, `AI_GENERATED`; columns `REAL`, `AI_GENERATED`):
`{metrics['confusion_matrix']}`

| Language | N | Accuracy | Precision | Recall | F1 | ROC-AUC | Balanced accuracy | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{language_table}

## CPU benchmark

Measured end-to-end feature extraction plus model probability inference on one
representative validation WAV, after five warmups: mean **{benchmark['mean_ms']:.3f} ms**,
p50 **{benchmark['p50_ms']:.3f} ms**, p95 **{benchmark['p95_ms']:.3f} ms**,
and peak traced Python memory **{benchmark['peak_traced_memory_mb']:.3f} MiB**
({benchmark['iterations']} iterations).

## False negatives and short samples

False negatives are validation AI-generated rows predicted REAL at the selected
threshold. There are **{len(false_negatives)}** false negatives.

| Path | Language | Duration (s) | AI probability |
|---|---|---:|---:|
{fn_table}

Short-sample inspection uses duration < 1.0 second; there are
**{len(short_samples)}** validation short samples. The table is capped at 20
rows and contains no speaker metadata.

| Path | Language | Label | Duration (s) | AI probability |
|---|---|---:|---:|---:|
{short_table}

## Limitations and optimistic-metrics warning

These are validation-set results, and the decision threshold was selected on
that same validation set; therefore the metrics are optimistic and must not be
treated as an unbiased generalization estimate. The dataset has no confirmed
speaker metadata, sample durations are variable, and summary features are a
deliberately weak CPU baseline. Stop here at the baseline; no downstream model
was trained.
"""
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(text, encoding="utf-8")


def _update_dataset_report(
    path: Path,
    manifest: Path,
    rows: list[dict[str, str]],
    metadata: dict,
    manifest_inspection: dict,
) -> None:
    payload = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    payload["manifest"] = str(manifest)
    payload["samples"] = len(rows)
    payload["counts_by_language_label"] = {
        f"{language}/{label}": sum(
            row["language"] == language and row["label"] == str(label) for row in rows
        )
        for language in SUPPORTED_LANGUAGES
        for label in (REAL, AI_GENERATED)
    }
    payload["split_counts"] = {
        split: sum(row["split"] == split for row in rows)
        for split in ("train", "validation")
    }
    payload["baseline_evaluation"] = {
        "model_version": MODEL_VERSION,
        "fit_split": "train",
        "evaluation_split": "validation",
        "threshold_selection_split": "validation",
        "threshold": metadata["training"]["threshold"],
        "artifact": metadata["artifact"],
        "speaker_metadata_used": False,
        "asvspoof_used": False,
        "optimistic_metrics_warning": True,
    }
    payload["manifest_verification"] = manifest_inspection
    payload["preprocessing_verification"] = {
        "container": "wav",
        "sample_width_bits": 16,
        "features_version": FEATURES_VERSION,
        "features": ["mean", "rms", "zero_crossing_rate", "peak"],
        "max_samples_per_file": 32000,
        "representative_preprocessing_checked": True,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def run(args: argparse.Namespace) -> None:
    rows = read_manifest_rows(args.manifest)
    _validate_manifest(rows)
    manifest_inspection = _inspect_manifests(args.manifest, rows)
    train_rows = [row for row in rows if row["split"] == "train"]
    validation_rows = [row for row in rows if row["split"] == "validation"]
    if not train_rows or not validation_rows:
        raise ValueError("both train and validation rows are required")
    metadata = train_baseline(
        args.manifest,
        args.artifact,
        metadata_output=args.metadata,
        seed=args.seed,
    )
    validation_features, validation_labels = load_feature_rows(
        args.manifest, split="validation"
    )
    import joblib

    model = joblib.load(args.artifact)
    probabilities = model.predict_proba(validation_features)[:, 1].tolist()
    threshold = float(metadata["training"]["threshold"])
    metrics = evaluate_predictions(validation_labels, probabilities, threshold)
    language_metrics = per_language_metrics(validation_rows, probabilities, threshold)
    representative = Path(validation_rows[0]["path"]).read_bytes()
    benchmark = _benchmark(model, representative)
    false_negatives = []
    short_samples = []
    for row, probability in zip(validation_rows, probabilities):
        duration = _duration(Path(row["path"]))
        if duration is None:
            continue
        item = {
            "path": row["path"],
            "language": row["language"],
            "label": int(row["label"]),
            "duration_seconds": duration,
            "probability": float(probability),
        }
        if int(row["label"]) == AI_GENERATED and probability < threshold:
            false_negatives.append(item)
        if duration < 1.0:
            short_samples.append(item)
    _write_report(
        args.report,
        manifest=args.manifest,
        rows=rows,
        threshold=threshold,
        metrics=metrics,
        language_metrics=language_metrics,
        benchmark=benchmark,
        false_negatives=false_negatives,
        short_samples=short_samples,
        artifact=args.artifact,
        metadata=args.metadata,
    )
    _update_dataset_report(
        args.dataset_report, args.manifest, rows, metadata, manifest_inspection
    )
    print(json.dumps({"metrics": metrics, "threshold": threshold, "report": str(args.report)}, indent=2))


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=root / "M1_dataset" / "ml_manifest_split.csv")
    parser.add_argument(
        "--artifact", type=Path, default=root / "ml-service" / "model_artifacts" / "baseline-v1.joblib"
    )
    parser.add_argument(
        "--metadata", type=Path, default=root / "ml-service" / "model_metadata" / "v1" / "baseline.json"
    )
    parser.add_argument("--dataset-report", type=Path, default=root / "M1_dataset" / "dataset_report.json")
    parser.add_argument("--report", type=Path, default=root / "M1_dataset" / "evaluation_report.md")
    parser.add_argument("--seed", type=int, default=26104)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
