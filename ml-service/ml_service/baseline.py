"""Leakage-aware, dependency-light CPU baseline helpers."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .preprocessing import extract_features
from .schemas import AI_GENERATED, REAL

MODEL_VERSION = "baseline-logistic-v1"
MODEL_VERSION_V2 = "baseline-logistic-v2"


def read_manifest_rows(manifest: Path) -> list[dict[str, str]]:
    with manifest.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _row_path(manifest: Path, row: dict[str, str]) -> Path:
    path = Path(row["path"])
    return path if path.is_absolute() else manifest.parent / path


def load_feature_rows(
    manifest: Path,
    *,
    split: str | None = None,
) -> tuple[list[list[float]], list[int]]:
    """Read only the requested split and return deterministic summary features."""
    features, labels = [], []
    for row in read_manifest_rows(manifest):
        if split is not None and row.get("split") != split:
            continue
        path = _row_path(manifest, row)
        if path.is_file():
            features.append(list(extract_features(path.read_bytes()).values))
            labels.append(int(row["label"]))
    return features, labels


@dataclass
class BaselineModel:
    """Small sklearn wrapper that persists the validation-selected threshold."""

    estimator: object
    threshold: float = 0.5
    model_version: str = MODEL_VERSION

    def predict_proba(self, values: list[list[float]]):
        return self.estimator.predict_proba(values)

    def predict(self, values: list[list[float]]):
        probabilities = self.predict_proba(values)[:, 1]
        return (probabilities >= self.threshold).astype(int)


def fit_baseline(
    features: list[list[float]],
    labels: list[int],
    seed: int = 26104,
    model_version: str = MODEL_VERSION,
) -> BaselineModel:
    """Fit on train features only; no pretrained or external model is used."""
    if not features or not labels:
        raise ValueError("training data is empty")
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
    except ImportError as exc:
        raise RuntimeError("install scikit-learn to train the CPU baseline") from exc
    estimator = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=1.0, max_iter=1000, random_state=seed, solver="lbfgs"),
    )
    estimator.fit(features, labels)
    return BaselineModel(estimator=estimator, model_version=model_version)


def majority_baseline(labels: Iterable[int]) -> int:
    values = list(labels)
    return AI_GENERATED if sum(values) * 2 >= len(values) else REAL


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--split", default=None)
    args = parser.parse_args()
    _, labels = load_feature_rows(args.manifest, split=args.split)
    print({"rows": len(labels), "majority_label": majority_baseline(labels)})
