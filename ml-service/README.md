# ML service

Run from this directory:

```powershell
python -m uvicorn ml_service.api:app --host 0.0.0.0 --port 8000
```

`MODEL_ARTIFACT_PATH` points at a pickled/joblib estimator. With no path, the
service exposes a deterministic test-only heuristic and marks every result
`quality_flag=model_unavailable` with confidence `0.51`. A configured but
missing or invalid artifact returns HTTP 503; it never silently falls back.

Useful environment variables are `DATA_ROOT`, `MANIFEST_PATH`, `MAX_AUDIO_BYTES`,
`DEFAULT_LANGUAGE`, `CPU_ONLY`, and `ALLOW_MOCK_PREDICTOR`. Audio requests use
the frozen JSON waveform contract (`waveform`, `sample_rate=16000`, `chunk_id`,
and `language`, which must be English, Hindi, or Tamil). The service is CPU-only
and intentionally does not download large models.

Install `requirements.txt` for the service and tests. Install
`requirements-ml.txt` only when training or optional non-WAV decoding is needed.

## Baseline-only evaluation

From the repository root, run:

```powershell
python ml-service\scripts\run_baseline.py
```

This fits only `split=train` rows, selects the threshold and evaluates only
`split=validation` rows, then writes the CPU artifact and
`M1_dataset\evaluation_report.md`. It refuses OOD/ASVspoof rows and does not
modify audio or manifests.

## M1 baseline-v2 correction and handoff

From the repository root, run:

```powershell
python ml-service\scripts\run_next_phase.py
```

This retrains `baseline-v2` using train rows only and writes
`ml-service\model_artifacts\baseline-v2.joblib`,
`ml-service\model_metadata\v2\baseline.json`,
`M1_dataset\next_phase_report.md`, `M1_dataset\next_phase_results.json`, and
`ml-service\model_metadata\v2\m1_handoff.json`. Training and `/predict` share
WAV decode, mono conversion, exact 16 kHz resampling, normalization, and feature
extraction. It compares v1/v2 on untouched validation rows, measures latency,
memory and robustness, and runs an end-to-end service check. It does not
fine-tune Wav2Vec2 or read ASVspoof data.
