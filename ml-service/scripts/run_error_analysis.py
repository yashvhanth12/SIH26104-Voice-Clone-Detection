"""Read-only error analysis of frozen baseline-v2 on untouched validation rows."""

from __future__ import annotations

import argparse
import json
import wave
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ml_service.baseline import MODEL_VERSION_V2, read_manifest_rows
from ml_service.evaluation import (
    FEATURE_NAMES,
    duration_bucket,
    error_type,
    evaluate_predictions,
    group_feature_summaries,
    numeric_summary,
    per_language_metrics,
)
from ml_service.preprocessing import (
    FEATURES_VERSION,
    MAX_FEATURE_SAMPLES,
    TARGET_SAMPLE_RATE,
    extract_features,
    preprocess_audio,
)
from ml_service.schemas import AI_GENERATED, REAL, SUPPORTED_LANGUAGES

FROZEN_THRESHOLD = 0.5396616505249373
SHORT_SECONDS = 1.0
LONG_SECONDS = 10.0


def _path(manifest: Path, row: dict[str, str]) -> Path:
    value = Path(row["path"])
    return value if value.is_absolute() else manifest.parent / value


def _wav_info(path: Path) -> dict[str, float | int]:
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        frames = handle.getnframes()
        return {
            "source_sample_rate_hz": rate,
            "channels": handle.getnchannels(),
            "sample_width_bytes": handle.getsampwidth(),
            "source_frames": frames,
            "duration_seconds": frames / rate if rate else 0.0,
        }


def _validate_rows(manifest: Path, rows: list[dict[str, str]]) -> None:
    if not rows:
        raise ValueError("split manifest is empty")
    splits = {row.get("split") for row in rows}
    if splits != {"train", "validation"}:
        raise ValueError("manifest must contain only train and validation splits")
    for row in rows:
        if row.get("source", "in_domain").lower() != "in_domain":
            raise ValueError("error analysis refuses non-in-domain or ASVspoof rows")
        if row.get("language") not in SUPPORTED_LANGUAGES:
            raise ValueError(f"unsupported language: {row.get('language')}")
        if int(row["label"]) not in {REAL, AI_GENERATED}:
            raise ValueError("labels must be REAL=0 or AI_GENERATED=1")
        path = _path(manifest, row)
        if not path.is_file():
            raise FileNotFoundError(path)


def _feature_map(values: tuple[float, ...]) -> dict[str, float]:
    return {name: float(value) for name, value in zip(FEATURE_NAMES, values)}


def _score_validation(manifest: Path, artifact: Path, rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    import joblib

    model = joblib.load(artifact)
    model_version = str(getattr(model, "model_version", artifact.stem))
    threshold = float(getattr(model, "threshold"))
    if model_version != MODEL_VERSION_V2:
        raise ValueError(f"refusing to analyze non-frozen model version: {model_version}")
    if abs(threshold - FROZEN_THRESHOLD) > 1e-12:
        raise ValueError(f"refusing to analyze non-frozen threshold: {threshold}")

    scored: list[dict[str, Any]] = []
    for row in rows:
        if row["split"] != "validation":
            continue
        path = _path(manifest, row)
        audio = path.read_bytes()
        info = _wav_info(path)
        processed = preprocess_audio(audio)
        features = extract_features(audio)
        feature_values = _feature_map(features.values)
        probability = float(model.predict_proba([list(features.values)])[0][AI_GENERATED])
        predicted = AI_GENERATED if probability >= threshold else REAL
        actual = int(row["label"])
        duration = float(info["duration_seconds"])
        resampled_uncapped = duration * TARGET_SAMPLE_RATE
        record = {
            "sample_id": path.stem,
            "path": str(path),
            "speaker_id": row.get("speaker_id", ""),
            "language": row["language"],
            "true_label": actual,
            "true_label_name": "AI_GENERATED" if actual == AI_GENERATED else "REAL",
            "predicted_label": predicted,
            "predicted_label_name": "AI_GENERATED" if predicted == AI_GENERATED else "REAL",
            "predicted_probability": probability,
            "threshold": threshold,
            "correct": actual == predicted,
            "error_type": error_type(actual, predicted),
            "duration_seconds": duration,
            "duration_bucket": duration_bucket(duration),
            "source_sample_rate_hz": int(info["source_sample_rate_hz"]),
            "channels": int(info["channels"]),
            "sample_width_bytes": int(info["sample_width_bytes"]),
            "processed_samples": len(processed),
            "feature_cap_samples": MAX_FEATURE_SAMPLES,
            "truncated_by_feature_cap": len(processed) >= MAX_FEATURE_SAMPLES,
            "estimated_resampled_samples_uncapped": resampled_uncapped,
            "features": feature_values,
            "features_version": features.version,
            "model_version": model_version,
        }
        scored.append(record)
    return scored


def _filter(rows: list[dict[str, Any]], **equals: Any) -> list[dict[str, Any]]:
    selected = rows
    for key, value in equals.items():
        selected = [row for row in selected if row[key] == value]
    return selected


def _error_rate(rows: list[dict[str, Any]]) -> dict[str, int | float]:
    total = len(rows)
    errors = sum(not row["correct"] for row in rows)
    fps = sum(row["error_type"] == "false_positive" for row in rows)
    fns = sum(row["error_type"] == "false_negative" for row in rows)
    return {
        "count": total,
        "errors": errors,
        "false_positives": fps,
        "false_negatives": fns,
        "error_rate": errors / total if total else 0.0,
        "false_positive_rate": fps / total if total else 0.0,
        "false_negative_rate": fns / total if total else 0.0,
    }


def _by_language(rows: list[dict[str, Any]]) -> dict[str, dict[str, int | float]]:
    return {language: _error_rate(_filter(rows, language=language)) for language in SUPPORTED_LANGUAGES}


def _by_duration(rows: list[dict[str, Any]]) -> dict[str, dict[str, int | float]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["duration_bucket"]].append(row)
    from ml_service.evaluation import DURATION_BUCKETS

    return {name: _error_rate(grouped.get(name, [])) for name, _, _ in DURATION_BUCKETS}


def _probability_groups(rows: list[dict[str, Any]]) -> dict[str, dict[str, float | int | None]]:
    groups = {
        "all": rows,
        "correct": _filter(rows, correct=True),
        "incorrect": _filter(rows, correct=False),
        "true_positive": _filter(rows, error_type="true_positive"),
        "true_negative": _filter(rows, error_type="true_negative"),
        "false_positive": _filter(rows, error_type="false_positive"),
        "false_negative": _filter(rows, error_type="false_negative"),
    }
    return {
        name: numeric_summary([row["predicted_probability"] for row in group])
        for name, group in groups.items()
    }


def _feature_groups(rows: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, float | int | None]]]:
    groups = {
        "all": rows,
        "correct": _filter(rows, correct=True),
        "incorrect": _filter(rows, correct=False),
        "true_positive": _filter(rows, error_type="true_positive"),
        "true_negative": _filter(rows, error_type="true_negative"),
        "false_positive": _filter(rows, error_type="false_positive"),
        "false_negative": _filter(rows, error_type="false_negative"),
        "real": [row for row in rows if row["true_label"] == REAL],
        "ai_generated": [row for row in rows if row["true_label"] == AI_GENERATED],
    }
    return {name: group_feature_summaries(group) for name, group in groups.items()}


def _feature_associations(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    correct = _filter(rows, correct=True)
    incorrect = _filter(rows, correct=False)
    ranked: list[dict[str, Any]] = []
    if not correct or not incorrect:
        return ranked
    correct_stats = group_feature_summaries(correct)
    incorrect_stats = group_feature_summaries(incorrect)
    for name in FEATURE_NAMES:
        correct_mean = correct_stats[name]["mean"]
        incorrect_mean = incorrect_stats[name]["mean"]
        if correct_mean is None or incorrect_mean is None:
            continue
        ranked.append(
            {
                "feature": name,
                "correct_mean": correct_mean,
                "incorrect_mean": incorrect_mean,
                "mean_difference_incorrect_minus_correct": incorrect_mean - correct_mean,
                "absolute_mean_difference": abs(incorrect_mean - correct_mean),
            }
        )
    ranked.sort(key=lambda item: item["absolute_mean_difference"], reverse=True)
    return ranked


def _language_feature_means(rows: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, float | int | None]]]:
    payload: dict[str, dict[str, dict[str, float | int | None]]] = {}
    for language in SUPPORTED_LANGUAGES:
        language_rows = _filter(rows, language=language)
        payload[language] = {
            "all": group_feature_summaries(language_rows),
            "false_negative": group_feature_summaries(_filter(language_rows, error_type="false_negative")),
            "false_positive": group_feature_summaries(_filter(language_rows, error_type="false_positive")),
            "true_positive": group_feature_summaries(_filter(language_rows, error_type="true_positive")),
            "true_negative": group_feature_summaries(_filter(language_rows, error_type="true_negative")),
        }
    return payload


def _audio_quality(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "source_sample_rates_hz": sorted({row["source_sample_rate_hz"] for row in rows}),
        "channels": sorted({row["channels"] for row in rows}),
        "sample_width_bytes": sorted({row["sample_width_bytes"] for row in rows}),
        "features_version": sorted({row["features_version"] for row in rows}),
        "truncated_by_feature_cap": {
            "count": sum(row["truncated_by_feature_cap"] for row in rows),
            "errors": sum(row["truncated_by_feature_cap"] and not row["correct"] for row in rows),
            "error_rate": _error_rate([row for row in rows if row["truncated_by_feature_cap"]])["error_rate"],
        },
        "not_truncated_by_feature_cap": {
            "count": sum(not row["truncated_by_feature_cap"] for row in rows),
            "errors": sum((not row["truncated_by_feature_cap"]) and (not row["correct"]) for row in rows),
            "error_rate": _error_rate([row for row in rows if not row["truncated_by_feature_cap"]])["error_rate"],
        },
        "processed_samples": numeric_summary([float(row["processed_samples"]) for row in rows]),
        "peak_feature": numeric_summary([row["features"]["peak"] for row in rows]),
        "rms_feature": numeric_summary([row["features"]["rms"] for row in rows]),
    }


def _unusual_durations(rows: list[dict[str, Any]]) -> dict[str, Any]:
    durations = [row["duration_seconds"] for row in rows]
    summary = numeric_summary(durations)
    short = [row for row in rows if row["duration_seconds"] < SHORT_SECONDS]
    long = [row for row in rows if row["duration_seconds"] >= LONG_SECONDS]
    return {
        "duration_summary": summary,
        "short_threshold_seconds": SHORT_SECONDS,
        "long_threshold_seconds": LONG_SECONDS,
        "short_samples": [
            {
                "sample_id": row["sample_id"],
                "language": row["language"],
                "true_label_name": row["true_label_name"],
                "predicted_label_name": row["predicted_label_name"],
                "predicted_probability": row["predicted_probability"],
                "duration_seconds": row["duration_seconds"],
                "error_type": row["error_type"],
            }
            for row in sorted(short, key=lambda item: item["duration_seconds"])
        ],
        "long_samples": [
            {
                "sample_id": row["sample_id"],
                "language": row["language"],
                "true_label_name": row["true_label_name"],
                "predicted_label_name": row["predicted_label_name"],
                "predicted_probability": row["predicted_probability"],
                "duration_seconds": row["duration_seconds"],
                "error_type": row["error_type"],
            }
            for row in sorted(long, key=lambda item: item["duration_seconds"], reverse=True)
        ],
    }


def _compact_error(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "sample_id": row["sample_id"],
        "language": row["language"],
        "true_label": row["true_label"],
        "true_label_name": row["true_label_name"],
        "predicted_label": row["predicted_label"],
        "predicted_label_name": row["predicted_label_name"],
        "predicted_probability": row["predicted_probability"],
        "duration_seconds": row["duration_seconds"],
        "duration_bucket": row["duration_bucket"],
        "truncated_by_feature_cap": row["truncated_by_feature_cap"],
        "processed_samples": row["processed_samples"],
        "source_sample_rate_hz": row["source_sample_rate_hz"],
        "channels": row["channels"],
        "sample_width_bytes": row["sample_width_bytes"],
        "features": row["features"],
        "speaker_id": row["speaker_id"],
        "path": row["path"],
    }


def _fmt(value: float | int | None, digits: int = 4) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, int):
        return str(value)
    return f"{value:.{digits}f}"


def _error_table(rows: list[dict[str, Any]]) -> str:
    header = (
        "| Sample ID | Language | True | Predicted | Probability | Duration (s) | "
        "mean | RMS | ZCR | peak | Truncated |"
    )
    lines = [header, "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|"]
    for row in rows:
        features = row["features"]
        lines.append(
            "| `{id}` | {lang} | {true} | {pred} | {prob:.4f} | {dur:.3f} | "
            "{mean:.4f} | {rms:.4f} | {zcr:.4f} | {peak:.4f} | {trunc} |".format(
                id=row["sample_id"],
                lang=row["language"],
                true=row["true_label_name"],
                pred=row["predicted_label_name"],
                prob=row["predicted_probability"],
                dur=row["duration_seconds"],
                mean=features["mean"],
                rms=features["rms"],
                zcr=features["zero_crossing_rate"],
                peak=features["peak"],
                trunc="yes" if row["truncated_by_feature_cap"] else "no",
            )
        )
    if len(lines) == 2:
        lines.append("| _(none)_ |  |  |  |  |  |  |  |  |  |  |")
    return "\n".join(lines)


def _write_report(path: Path, payload: dict[str, Any]) -> None:
    metrics = payload["metrics"]
    language = payload["by_language"]
    duration = payload["by_duration_bucket"]
    probs = payload["probability_distribution"]
    features = payload["feature_summaries"]
    assoc = payload["feature_mean_differences_incorrect_vs_correct"]
    unusual = payload["unusual_durations"]
    quality = payload["audio_quality"]
    hindi = payload["hindi"]
    lines = [
        "# M1 baseline-v2 error analysis",
        "",
        "## Scope",
        "",
        f"- Artifact: `{payload['artifact']}`",
        f"- Model version: `{payload['model_version']}`",
        f"- Features version: `{payload['features_version']}`",
        f"- Frozen threshold (unchanged): `{payload['threshold']}`",
        f"- Manifest: `{payload['manifest']}`",
        "- Split scored: **validation only** (train rows were not used to fit or retune).",
        "- The joblib artifact, manifests, threshold, and preprocessing code were not modified.",
        "- ASVspoof / OOD rows were not read.",
        "",
        "## Overall validation metrics (frozen threshold)",
        "",
        f"- N = {metrics['count']}",
        f"- Accuracy = {_fmt(metrics['accuracy'])}",
        f"- Precision = {_fmt(metrics['precision'])}",
        f"- Recall = {_fmt(metrics['recall'])}",
        f"- F1 = {_fmt(metrics['f1'])}",
        f"- ROC-AUC = {_fmt(metrics['roc_auc'])}",
        f"- FPR = {_fmt(metrics['fpr'])}",
        f"- FNR = {_fmt(metrics['fnr'])}",
        f"- Confusion matrix [[TN, FP], [FN, TP]] = `{metrics['confusion_matrix']}`",
        f"- False positives: **{payload['false_positive_count']}**",
        f"- False negatives: **{payload['false_negative_count']}**",
        "",
        "## FP/FN counts and error rate by language",
        "",
        "| Language | N | Errors | Error rate | FP | FN | FP/N | FN/N |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name in SUPPORTED_LANGUAGES:
        item = language[name]
        lines.append(
            f"| {name} | {item['count']} | {item['errors']} | {_fmt(item['error_rate'])} | "
            f"{item['false_positives']} | {item['false_negatives']} | "
            f"{_fmt(item['false_positive_rate'])} | {_fmt(item['false_negative_rate'])} |"
        )
    lines.extend(
        [
            "",
            "Per-language classification metrics at the frozen threshold:",
            "",
            "| Language | N | Accuracy | Precision | Recall | F1 | FPR | FNR |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for name in SUPPORTED_LANGUAGES:
        item = payload["per_language_metrics"][name]
        lines.append(
            f"| {name} | {item['count']} | {_fmt(item['accuracy'])} | {_fmt(item['precision'])} | "
            f"{_fmt(item['recall'])} | {_fmt(item['f1'])} | {_fmt(item['fpr'])} | {_fmt(item['fnr'])} |"
        )
    lines.extend(
        [
            "",
            "## Error rate by audio duration bucket",
            "",
            "Duration is source WAV duration (frames / sample rate), not the 32,000-sample feature cap.",
            "",
            "| Bucket | N | Errors | Error rate | FP | FN |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    from ml_service.evaluation import DURATION_BUCKETS

    for name, _, _ in DURATION_BUCKETS:
        item = duration[name]
        lines.append(
            f"| {name} | {item['count']} | {item['errors']} | {_fmt(item['error_rate'])} | "
            f"{item['false_positives']} | {item['false_negatives']} |"
        )
    lines.extend(
        [
            "",
            "Duration-bucket error rates by language:",
            "",
            "| Language | Bucket | N | Errors | Error rate | FP | FN |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for language_name in SUPPORTED_LANGUAGES:
        buckets = payload["by_language_duration_bucket"][language_name]
        for name, _, _ in DURATION_BUCKETS:
            item = buckets[name]
            if item["count"] == 0:
                continue
            lines.append(
                f"| {language_name} | {name} | {item['count']} | {item['errors']} | "
                f"{_fmt(item['error_rate'])} | {item['false_positives']} | {item['false_negatives']} |"
            )
    lines.extend(
        [
            "",
            "## Probability distribution: correct vs incorrect",
            "",
            "| Group | N | min | p05 | median | mean | p95 | max | stdev |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for name in (
        "correct",
        "incorrect",
        "true_negative",
        "true_positive",
        "false_negative",
        "false_positive",
    ):
        item = probs[name]
        lines.append(
            f"| {name} | {item['count']} | {_fmt(item['min'])} | {_fmt(item['p05'])} | "
            f"{_fmt(item['median'])} | {_fmt(item['mean'])} | {_fmt(item['p95'])} | "
            f"{_fmt(item['max'])} | {_fmt(item['stdev'])} |"
        )
    lines.extend(
        [
            "",
            f"Frozen threshold = `{payload['threshold']}`. False negatives are AI-generated rows with "
            "probability below that value; false positives are real rows at or above it.",
            "",
            "## Unusually short and long samples",
            "",
            f"- Duration summary: min `{_fmt(unusual['duration_summary']['min'], 3)}` s, "
            f"median `{_fmt(unusual['duration_summary']['median'], 3)}` s, "
            f"p95 `{_fmt(unusual['duration_summary']['p95'], 3)}` s, "
            f"max `{_fmt(unusual['duration_summary']['max'], 3)}` s.",
            f"- Short samples (< {SHORT_SECONDS:.1f} s): **{len(unusual['short_samples'])}**.",
            f"- Long samples (>= {LONG_SECONDS:.1f} s): **{len(unusual['long_samples'])}**.",
            "",
            "### Short samples (< 1.0 s)",
            "",
            "| Sample ID | Language | True | Predicted | Probability | Duration (s) | Error type |",
            "|---|---|---|---|---:|---:|---|",
        ]
    )
    if unusual["short_samples"]:
        for row in unusual["short_samples"]:
            lines.append(
                f"| `{row['sample_id']}` | {row['language']} | {row['true_label_name']} | "
                f"{row['predicted_label_name']} | {_fmt(row['predicted_probability'])} | "
                f"{_fmt(row['duration_seconds'], 3)} | {row['error_type']} |"
            )
    else:
        lines.append("| _(none)_ |  |  |  |  |  |  |")
    lines.extend(
        [
            "",
            "### Long samples (>= 10.0 s)",
            "",
            "| Sample ID | Language | True | Predicted | Probability | Duration (s) | Error type |",
            "|---|---|---|---|---:|---:|---|",
        ]
    )
    if unusual["long_samples"]:
        for row in unusual["long_samples"]:
            lines.append(
                f"| `{row['sample_id']}` | {row['language']} | {row['true_label_name']} | "
                f"{row['predicted_label_name']} | {_fmt(row['predicted_probability'])} | "
                f"{_fmt(row['duration_seconds'], 3)} | {row['error_type']} |"
            )
    else:
        lines.append("| _(none)_ |  |  |  |  |  |  |")
    lines.extend(
        [
            "",
            "## Preprocessing and audio-quality measurements",
            "",
            "These are header and shared-preprocessing measurements, not causal claims.",
            "",
            f"- Source sample rates (Hz): `{quality['source_sample_rates_hz']}`",
            f"- Channels: `{quality['channels']}`",
            f"- Sample width (bytes): `{quality['sample_width_bytes']}`",
            f"- Features version on scored rows: `{quality['features_version']}`",
            f"- Rows truncated to the 32,000-sample feature cap: {quality['truncated_by_feature_cap']['count']} "
            f"(errors {quality['truncated_by_feature_cap']['errors']}, "
            f"error rate {_fmt(quality['truncated_by_feature_cap']['error_rate'])})",
            f"- Rows not truncated: {quality['not_truncated_by_feature_cap']['count']} "
            f"(errors {quality['not_truncated_by_feature_cap']['errors']}, "
            f"error rate {_fmt(quality['not_truncated_by_feature_cap']['error_rate'])})",
            f"- Processed sample count: min {quality['processed_samples']['min']}, "
            f"median {_fmt(quality['processed_samples']['median'], 1)}, "
            f"max {quality['processed_samples']['max']}",
            f"- Peak feature: min {_fmt(quality['peak_feature']['min'])}, "
            f"median {_fmt(quality['peak_feature']['median'])}, "
            f"max {_fmt(quality['peak_feature']['max'])}",
            f"- RMS feature: min {_fmt(quality['rms_feature']['min'])}, "
            f"median {_fmt(quality['rms_feature']['median'])}, "
            f"max {_fmt(quality['rms_feature']['max'])}",
            "",
            "## Feature summaries associated with errors",
            "",
            "Values are the four `summary-v2` features. Differences are observed means only.",
            "",
            "| Feature | Correct mean | Incorrect mean | Incorrect − correct |",
            "|---|---:|---:|---:|",
        ]
    )
    for item in assoc:
        lines.append(
            f"| {item['feature']} | {_fmt(item['correct_mean'])} | {_fmt(item['incorrect_mean'])} | "
            f"{_fmt(item['mean_difference_incorrect_minus_correct'])} |"
        )
    lines.extend(
        [
            "",
            "Class-conditional feature means:",
            "",
            "| Group | N | mean | RMS | ZCR | peak |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for name in (
        "true_negative",
        "true_positive",
        "false_negative",
        "false_positive",
        "correct",
        "incorrect",
    ):
        item = features[name]
        count = next(iter(item.values()))["count"]
        lines.append(
            f"| {name} | {count} | {_fmt(item['mean']['mean'])} | {_fmt(item['rms']['mean'])} | "
            f"{_fmt(item['zero_crossing_rate']['mean'])} | {_fmt(item['peak']['mean'])} |"
        )
    lines.extend(
        [
            "",
            "## Hindi focus",
            "",
            f"- Hindi validation N = {hindi['counts']['count']}",
            f"- Hindi errors = {hindi['counts']['errors']} (error rate {_fmt(hindi['counts']['error_rate'])})",
            f"- Hindi FP = {hindi['counts']['false_positives']}",
            f"- Hindi FN = {hindi['counts']['false_negatives']}",
            f"- Hindi AI-generated N = {hindi['ai_count']}; Hindi REAL N = {hindi['real_count']}",
            f"- Hindi AI recall at frozen threshold = {_fmt(payload['per_language_metrics']['Hindi']['recall'])}",
            f"- Hindi AI FN probability: mean {_fmt(hindi['fn_probability']['mean'])}, "
            f"median {_fmt(hindi['fn_probability']['median'])}, "
            f"max {_fmt(hindi['fn_probability']['max'])}",
            f"- Hindi AI TP probability: mean {_fmt(hindi['tp_probability']['mean'])}, "
            f"median {_fmt(hindi['tp_probability']['median'])}, "
            f"min {_fmt(hindi['tp_probability']['min'])}",
            "",
            "Hindi AI-generated feature means (FN vs TP):",
            "",
            "| Group | N | mean | RMS | ZCR | peak |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for name, group in (("false_negative", hindi["fn_features"]), ("true_positive", hindi["tp_features"])):
        count = next(iter(group.values()))["count"]
        lines.append(
            f"| Hindi {name} | {count} | {_fmt(group['mean']['mean'])} | {_fmt(group['rms']['mean'])} | "
            f"{_fmt(group['zero_crossing_rate']['mean'])} | {_fmt(group['peak']['mean'])} |"
        )
    lines.extend(
        [
            "",
            "Hindi vs other languages, AI-generated rows only (feature means):",
            "",
            "| Language | AI N | AI error rate (FN/N_AI) | mean | RMS | ZCR | peak |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for name in SUPPORTED_LANGUAGES:
        item = payload["ai_by_language"][name]
        feats = item["features"]
        lines.append(
            f"| {name} | {item['count']} | {_fmt(item['fn_rate'])} | {_fmt(feats['mean']['mean'])} | "
            f"{_fmt(feats['rms']['mean'])} | {_fmt(feats['zero_crossing_rate']['mean'])} | "
            f"{_fmt(feats['peak']['mean'])} |"
        )
    lines.extend(
        [
            "",
            "### Hindi false negatives",
            "",
            _error_table(payload["hindi_false_negatives"]),
            "",
            "### Hindi false positives",
            "",
            _error_table(payload["hindi_false_positives"]),
            "",
            "## All false negatives",
            "",
            _error_table(payload["false_negatives"]),
            "",
            "## All false positives",
            "",
            _error_table(payload["false_positives"]),
            "",
            "## English / Hindi / Tamil comparison notes (measured only)",
            "",
        ]
    )
    for note in payload["measured_notes"]:
        lines.append(f"- {note}")
    lines.extend(
        [
            "",
            "## Limitations",
            "",
            "- Validation was also used earlier to select the frozen threshold, so these error counts are not an unbiased generalization estimate.",
            "- Feature-mean differences are descriptive; they are not a causal attribution.",
            "- `speaker_id` values remain unconfirmed sample/corpus keys.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def run(args: argparse.Namespace) -> dict[str, Any]:
    rows = read_manifest_rows(args.manifest)
    _validate_rows(args.manifest, rows)
    scored = _score_validation(args.manifest, args.artifact, rows)
    labels = [row["true_label"] for row in scored]
    probabilities = [row["predicted_probability"] for row in scored]
    metrics = evaluate_predictions(labels, probabilities, FROZEN_THRESHOLD)
    language_rows = [
        {"language": row["language"], "label": str(row["true_label"])} for row in scored
    ]
    false_negatives = [_compact_error(row) for row in scored if row["error_type"] == "false_negative"]
    false_positives = [_compact_error(row) for row in scored if row["error_type"] == "false_positive"]
    hindi_rows = _filter(scored, language="Hindi")
    hindi_fn = [row for row in hindi_rows if row["error_type"] == "false_negative"]
    hindi_tp = [row for row in hindi_rows if row["error_type"] == "true_positive"]
    hindi_fp = [row for row in hindi_rows if row["error_type"] == "false_positive"]
    ai_by_language: dict[str, Any] = {}
    for language in SUPPORTED_LANGUAGES:
        ai_rows = [row for row in scored if row["language"] == language and row["true_label"] == AI_GENERATED]
        fn_count = sum(row["error_type"] == "false_negative" for row in ai_rows)
        ai_by_language[language] = {
            "count": len(ai_rows),
            "false_negatives": fn_count,
            "fn_rate": fn_count / len(ai_rows) if ai_rows else 0.0,
            "features": group_feature_summaries(ai_rows),
            "probability": numeric_summary([row["predicted_probability"] for row in ai_rows]),
        }
    language_duration = {
        language: _by_duration(_filter(scored, language=language)) for language in SUPPORTED_LANGUAGES
    }
    by_language = _by_language(scored)
    notes: list[str] = []
    rates = {language: by_language[language]["error_rate"] for language in SUPPORTED_LANGUAGES}
    highest = max(rates, key=rates.get)
    lowest = min(rates, key=rates.get)
    notes.append(
        f"Validation error rate is highest for {highest} ({rates[highest]:.4f}) and lowest for {lowest} ({rates[lowest]:.4f})."
    )
    fp_languages = sorted({row["language"] for row in scored if row["error_type"] == "false_positive"})
    notes.append(
        "All measured false positives are in: "
        + (", ".join(fp_languages) if fp_languages else "none")
        + "."
    )
    notes.append(
        "Hindi false-positive count is "
        f"{by_language['Hindi']['false_positives']}; Hindi errors are "
        f"{'all false negatives' if by_language['Hindi']['false_positives'] == 0 and by_language['Hindi']['false_negatives'] else 'mixed FP/FN'}."
    )
    notes.append(
        "AI-generated miss rate (FN / AI N) is "
        + ", ".join(f"{name} {ai_by_language[name]['fn_rate']:.4f}" for name in SUPPORTED_LANGUAGES)
        + "."
    )
    truncated = _error_rate([row for row in scored if row["truncated_by_feature_cap"]])
    untruncated = _error_rate([row for row in scored if not row["truncated_by_feature_cap"]])
    notes.append(
        f"Error rate among feature-capped rows is {truncated['error_rate']:.4f} "
        f"({truncated['count']} rows) versus {untruncated['error_rate']:.4f} "
        f"({untruncated['count']} rows) among uncapped rows."
    )
    payload = {
        "artifact": str(args.artifact),
        "model_version": MODEL_VERSION_V2,
        "features_version": FEATURES_VERSION,
        "threshold": FROZEN_THRESHOLD,
        "threshold_source": "loaded from frozen baseline-v2.joblib; not retuned",
        "manifest": str(args.manifest),
        "evaluation_split": "validation",
        "train_rows_scored": False,
        "asvspoof_used": False,
        "artifact_modified": False,
        "manifest_modified": False,
        "metrics": metrics,
        "per_language_metrics": per_language_metrics(language_rows, probabilities, FROZEN_THRESHOLD),
        "false_positive_count": len(false_positives),
        "false_negative_count": len(false_negatives),
        "by_language": by_language,
        "by_duration_bucket": _by_duration(scored),
        "by_language_duration_bucket": language_duration,
        "probability_distribution": _probability_groups(scored),
        "feature_summaries": _feature_groups(scored),
        "feature_mean_differences_incorrect_vs_correct": _feature_associations(scored),
        "feature_summaries_by_language": _language_feature_means(scored),
        "audio_quality": _audio_quality(scored),
        "unusual_durations": _unusual_durations(scored),
        "ai_by_language": ai_by_language,
        "hindi": {
            "counts": by_language["Hindi"],
            "ai_count": sum(row["true_label"] == AI_GENERATED for row in hindi_rows),
            "real_count": sum(row["true_label"] == REAL for row in hindi_rows),
            "fn_probability": numeric_summary([row["predicted_probability"] for row in hindi_fn]),
            "tp_probability": numeric_summary([row["predicted_probability"] for row in hindi_tp]),
            "fn_features": group_feature_summaries(hindi_fn),
            "tp_features": group_feature_summaries(hindi_tp),
            "fp_features": group_feature_summaries(hindi_fp),
        },
        "false_negatives": false_negatives,
        "false_positives": false_positives,
        "hindi_false_negatives": [_compact_error(row) for row in hindi_fn],
        "hindi_false_positives": [_compact_error(row) for row in hindi_fp],
        "label_counts_validation": dict(Counter(labels)),
        "measured_notes": notes,
    }
    args.results.parent.mkdir(parents=True, exist_ok=True)
    args.results.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    _write_report(args.report, payload)
    return payload


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=root / "M1_dataset" / "ml_manifest_split.csv")
    parser.add_argument(
        "--artifact",
        type=Path,
        default=root / "ml-service" / "model_artifacts" / "baseline-v2.joblib",
    )
    parser.add_argument("--report", type=Path, default=root / "M1_dataset" / "error_analysis_report.md")
    parser.add_argument("--results", type=Path, default=root / "M1_dataset" / "error_analysis_results.json")
    args = parser.parse_args()
    payload = run(args)
    print(
        json.dumps(
            {
                "false_positives": payload["false_positive_count"],
                "false_negatives": payload["false_negative_count"],
                "report": str(args.report),
                "results": str(args.results),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
