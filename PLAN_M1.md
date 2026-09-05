# SIH26104 Member 1 — AI/ML implementation plan

## Objective

Deliver a CPU-runnable voice authenticity service that classifies recordings as
`REAL=0` or `AI_GENERATED=1`, while keeping data preparation, training and
evaluation reproducible.  The service is deliberately conservative: a missing
trained artifact is reported as `model_unavailable` with low confidence rather
than presented as a successful model prediction.

## Scope and decisions

1. **Contract first:** `ml-service/ml_service/schemas.py` is the single source
   of label, language, confidence and quality-flag definitions.
2. **Audio validation:** only bounded, non-empty audio is accepted.  WAV/PCM
   parsing is dependency-free; `soundfile` is optional for additional formats.
3. **Inference:** `Predictor` loads an artifact once per process.  An artifact
   can be a joblib/pickle estimator exposing `predict` (and optionally
   `predict_proba`).  With no configured path only, a deterministic low-quality
   mock is available for schema/service tests.
4. **Data hygiene:** speaker-aware splits prevent speaker leakage.  ASVspoof is
   recorded as out-of-distribution evaluation data and is never placed in
   train/validation.
5. **Languages:** manifests and validation allow English, Hindi and Tamil.
   Language is metadata and a required input; it is not inferred from audio.
6. **Reproducibility:** CLI arguments override environment variables; manifests,
   split seeds and model metadata are versioned and serialisable.

## Work packages

- `ml_service/config.py`, `schemas.py`, `audio_validation.py`,
  `preprocessing.py`: shared configuration, contract and deterministic features.
- `ml_service/predictor.py`, `api.py`: one-load inference and FastAPI endpoints.
- `scripts/inspect_dataset.py`, `make_manifest.py`, `split_manifest.py`:
  dataset inspection and speaker-aware preparation.
- `baseline.py`, `training.py`, `evaluation.py`, `robustness.py`,
  `benchmark.py`: optional-dependency-light experiment entry points.
- `model_metadata/v1/`: versioned artifact metadata example.
- `tests/`: targeted contract, predictor and API tests.

## Validation

From `ml-service/` run:

```powershell
python -m pytest -q
python -m compileall -q ml_service scripts tests
```

The project does not download large models.  Training examples use extracted
summary features and are CPU-only; production-quality acoustic models require
an externally supplied artifact and should be benchmarked on the target CPU.

## Integration status

- M1 -> M3 is frozen at `POST /analyze`; M3 owns risk scoring.
- M3 -> M4 -> M5 is implemented with a static frontend and a validated
  prototype security-action layer. M5 does not claim to block real banking
  transactions.
- Full-system testing and SIH demo hardening are complete. The measured
  local multi-process flow is demo-ready after warm-up; cold-start latency and
  simulated prevention remain documented limitations.
- Safe repository cleanup audit is complete in `CLEANUP_AUDIT.md`; no runtime
  or evidence files were deleted. Only generated caches are proposed for
  optional later removal.
- Generated cache cleanup is complete: `__pycache__`, `*.pyc`, `.pytest_cache`,
  and cache markers were removed. No model, manifest, dataset, runtime,
  documentation, or evidence files were changed.
- Final repository structure audit is complete in
  `FINAL_REPO_STRUCTURE_AUDIT.md`. The integrated package is `ml-service/`;
  root `m4_frontend/` is an intentionally shared static asset directory.
  Dataset WAVs and the ASVspoof archive should not be committed.
