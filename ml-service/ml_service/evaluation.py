"""Validation-only metrics and threshold selection for the CPU baseline."""

from __future__ import annotations

from collections import Counter
from typing import Iterable, Sequence

from .schemas import AI_GENERATED, REAL


def _confusion(actual: Sequence[int], predicted: Sequence[int]) -> dict[str, int]:
    return {
        "true_negative": sum(a == REAL and p == REAL for a, p in zip(actual, predicted)),
        "false_positive": sum(a == REAL and p == AI_GENERATED for a, p in zip(actual, predicted)),
        "false_negative": sum(a == AI_GENERATED and p == REAL for a, p in zip(actual, predicted)),
        "true_positive": sum(a == AI_GENERATED and p == AI_GENERATED for a, p in zip(actual, predicted)),
    }


def _metrics(actual: Sequence[int], predicted: Sequence[int], probabilities: Sequence[float]) -> dict:
    matrix = _confusion(actual, predicted)
    total = max(1, len(actual))
    positives = matrix["true_positive"] + matrix["false_negative"]
    negatives = matrix["true_negative"] + matrix["false_positive"]
    precision = matrix["true_positive"] / max(1, matrix["true_positive"] + matrix["false_positive"])
    recall = matrix["true_positive"] / max(1, positives)
    specificity = matrix["true_negative"] / max(1, negatives)
    f1 = 2 * precision * recall / max(1e-12, precision + recall)
    try:
        from sklearn.metrics import roc_auc_score

        roc_auc = float(roc_auc_score(actual, probabilities))
    except (ImportError, ValueError):
        roc_auc = 0.0
    return {
        "count": len(actual),
        "accuracy": sum(a == p for a, p in zip(actual, predicted)) / total,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "roc_auc": roc_auc,
        "balanced_accuracy": (recall + specificity) / 2,
        "fpr": matrix["false_positive"] / max(1, negatives),
        "fnr": matrix["false_negative"] / max(1, positives),
        "confusion_matrix": [
            [matrix["true_negative"], matrix["false_positive"]],
            [matrix["false_negative"], matrix["true_positive"]],
        ],
    }


def select_threshold(actual: Sequence[int], probabilities: Sequence[float]) -> float:
    """Select the threshold on validation rows only, maximizing validation F1."""
    if not actual or len(actual) != len(probabilities):
        raise ValueError("threshold selection requires aligned non-empty validation data")
    candidates = sorted({0.0, 0.5, 1.0, *(float(value) for value in probabilities)})
    best = None
    for threshold in candidates:
        predicted = [AI_GENERATED if value >= threshold else REAL for value in probabilities]
        metrics = _metrics(actual, predicted, probabilities)
        key = (metrics["f1"], metrics["balanced_accuracy"], -abs(threshold - 0.5), -threshold)
        if best is None or key > best[0]:
            best = (key, threshold)
    return float(best[1])


def classification_metrics(actual: Iterable[int], predicted: Iterable[int]) -> dict[str, float]:
    pairs = list(zip(actual, predicted))
    if not pairs:
        return {"accuracy": 0.0, "balanced_accuracy": 0.0}
    values = _metrics(
        [a for a, _ in pairs],
        [p for _, p in pairs],
        [float(p) for _, p in pairs],
    )
    return {
        "accuracy": values["accuracy"],
        "balanced_accuracy": values["balanced_accuracy"],
    }


def evaluate_predictions(
    actual: Sequence[int],
    probabilities: Sequence[float],
    threshold: float,
) -> dict:
    if len(actual) != len(probabilities) or not actual:
        raise ValueError("evaluation requires aligned non-empty data")
    predicted = [
        AI_GENERATED if float(probability) >= threshold else REAL
        for probability in probabilities
    ]
    return _metrics(actual, predicted, probabilities)


def per_language_metrics(rows: Sequence[dict], probabilities: Sequence[float], threshold: float) -> dict:
    grouped: dict[str, list[int]] = {}
    grouped_probabilities: dict[str, list[float]] = {}
    for row, probability in zip(rows, probabilities):
        language = row["language"]
        grouped.setdefault(language, []).append(int(row["label"]))
        grouped_probabilities.setdefault(language, []).append(float(probability))
    return {
        language: evaluate_predictions(grouped[language], grouped_probabilities[language], threshold)
        for language in sorted(grouped)
    }


def label_counts(labels: Iterable[int]) -> dict[int, int]:
    return dict(Counter(labels))


FEATURE_NAMES = ("mean", "rms", "zero_crossing_rate", "peak")
DURATION_BUCKETS = (
    ("<1.0s", 0.0, 1.0),
    ("1.0-2.0s", 1.0, 2.0),
    ("2.0-5.0s", 2.0, 5.0),
    ("5.0-10.0s", 5.0, 10.0),
    (">=10.0s", 10.0, None),
)


def error_type(actual: int, predicted: int) -> str:
    if actual == REAL and predicted == REAL:
        return "true_negative"
    if actual == REAL and predicted == AI_GENERATED:
        return "false_positive"
    if actual == AI_GENERATED and predicted == REAL:
        return "false_negative"
    return "true_positive"


def duration_bucket(duration_seconds: float) -> str:
    for name, start, end in DURATION_BUCKETS:
        if end is None:
            if duration_seconds >= start:
                return name
            continue
        if start <= duration_seconds < end:
            return name
    return DURATION_BUCKETS[-1][0]


def numeric_summary(values: Sequence[float]) -> dict[str, float | int | None]:
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return {"count": 0, "min": None, "max": None, "mean": None, "median": None, "p05": None, "p95": None, "stdev": None}

    def percentile(fraction: float) -> float:
        if len(ordered) == 1:
            return ordered[0]
        position = (len(ordered) - 1) * fraction
        left = int(position)
        right = min(len(ordered) - 1, left + 1)
        weight = position - left
        return ordered[left] * (1.0 - weight) + ordered[right] * weight

    mean = sum(ordered) / len(ordered)
    variance = sum((value - mean) ** 2 for value in ordered) / len(ordered)
    return {
        "count": len(ordered),
        "min": ordered[0],
        "max": ordered[-1],
        "mean": mean,
        "median": percentile(0.5),
        "p05": percentile(0.05),
        "p95": percentile(0.95),
        "stdev": variance ** 0.5,
    }


def group_feature_summaries(rows: Sequence[dict]) -> dict[str, dict[str, float | int | None]]:
    summaries: dict[str, dict[str, float | int | None]] = {}
    for name in FEATURE_NAMES:
        summaries[name] = numeric_summary([float(row["features"][name]) for row in rows])
    return summaries
