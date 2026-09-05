"""Train the reproducible, CPU-only baseline without data leakage."""

from __future__ import annotations

import json
from pathlib import Path

from .baseline import MODEL_VERSION, fit_baseline, load_feature_rows
from .evaluation import evaluate_predictions, select_threshold
from .metadata import build_metadata


def train_baseline(
    manifest: Path,
    output: Path,
    metadata_output: Path | None = None,
    seed: int = 26104,
    model_version: str = MODEL_VERSION,
) -> dict:
    """Fit on ``split=train`` and select the decision threshold on validation only."""
    try:
        import joblib
    except ImportError as exc:
        raise RuntimeError("install joblib to save the baseline artifact") from exc

    train_features, train_labels = load_feature_rows(manifest, split="train")
    validation_features, validation_labels = load_feature_rows(manifest, split="validation")
    if not train_features or not validation_features:
        raise ValueError("manifest must contain readable train and validation rows")
    model = fit_baseline(
        train_features,
        train_labels,
        seed=seed,
        model_version=model_version,
    )
    validation_probabilities = model.predict_proba(validation_features)[:, 1].tolist()
    model.threshold = select_threshold(validation_labels, validation_probabilities)
    validation_metrics = evaluate_predictions(
        validation_labels, validation_probabilities, model.threshold
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, output)
    metadata = build_metadata(
        model_version=model_version,
        artifact=str(output),
        languages=["English", "Hindi", "Tamil"],
        seed=seed,
        metrics=validation_metrics,
    )
    metadata["training"].update(
        {
            "fit_split": "train",
            "evaluation_split": "validation",
            "threshold_selection_split": "validation",
            "threshold": model.threshold,
            "estimator": "StandardScaler + LogisticRegression",
        }
    )
    if metadata_output is not None:
        metadata_output.parent.mkdir(parents=True, exist_ok=True)
        metadata_output.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata
