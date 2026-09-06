"""Retrain and save candidate-gradient-boosting-v1 to model_artifacts/.

Reproducible — uses the frozen training split only (same seed/config as
the candidate_validation_decision experiment).  Does NOT touch baseline-v2.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml_service.baseline import read_manifest_rows
from ml_service.preprocessing import extract_features

MANIFEST = Path("d:/SIH_AIML/M1_dataset/ml_manifest_split.csv")
ARTIFACT_PATH = Path("d:/SIH_AIML/ml-service/model_artifacts/candidate-gradient-boosting-v1.joblib")

SEED = 26104


def _path(manifest: Path, row: dict) -> Path:
    value = Path(row["path"])
    return value if value.is_absolute() else manifest.parent / value


def main() -> None:
    print("[save_candidate] Reading manifest …")
    rows = read_manifest_rows(MANIFEST)
    train_rows = [r for r in rows if r.get("split") == "train"]
    print(f"[save_candidate] Training rows: {len(train_rows)}")

    X, y = [], []
    skipped = 0
    for row in train_rows:
        path = _path(MANIFEST, row)
        if not path.is_file():
            skipped += 1
            continue
        try:
            feats = extract_features(path.read_bytes())
            X.append(list(feats.values))
            y.append(int(row["label"]))
        except Exception as exc:
            print(f"  WARN: {path.name}: {exc}")
            skipped += 1

    print(f"[save_candidate] Loaded {len(X)} samples ({skipped} skipped)")

    X_arr = np.array(X, dtype=np.float32)
    y_arr = np.array(y, dtype=np.int32)

    clf = GradientBoostingClassifier(
        n_estimators=100,
        max_depth=3,
        random_state=SEED,
    )
    clf.fit(X_arr, y_arr)

    # Attach version attribute so predictor.py can read it
    clf.model_version = "candidate-gradient-boosting-v1"

    ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(clf, ARTIFACT_PATH)
    print(f"[save_candidate] Saved -> {ARTIFACT_PATH}")

    # Quick sanity check on training accuracy
    preds = clf.predict(X_arr)
    acc = float((preds == y_arr).mean())
    print(f"[save_candidate] Training accuracy (sanity): {acc:.4f}")


if __name__ == "__main__":
    main()
