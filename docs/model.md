# Model and inference

The repository ships no large or proprietary model. The baseline consumes four
deterministic summary features (mean, RMS, zero crossings, peak) and is useful
only for wiring and regression checks. A production estimator is supplied
externally through `MODEL_ARTIFACT_PATH` and should expose `predict` and,
preferably, `predict_proba`.

Artifacts are loaded once per process under a lock. A configured missing or
unreadable artifact is an error. Only when no artifact path is configured can
the deterministic mock run; it returns `quality_flag=model_unavailable` and
confidence 0.51, never a high-confidence claim. CPU-only execution is the
supported deployment target; no model download is performed.
