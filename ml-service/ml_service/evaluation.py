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
