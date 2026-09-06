# M1 -> M3/M6 Handoff: Frozen baseline-v2 MVP

Status: frozen and verified 2026-09-05.

## Frozen model and preprocessing

- Artifact: `ml-service/model_artifacts/baseline-v2.joblib`
- Model version: `baseline-logistic-v2`
- SHA-256: `d3b687e45b3dc952b75fd3f564dc48e8f540e0278fd40889d46c188959799b38`
- Decision threshold: `0.5396616505249373` (display as `0.5397`)
- Feature version: `summary-v2`
- Preprocessing: decode waveform, mono conversion, exact 16 kHz resampling, normalization, then summary feature extraction.
- Labels: `0 = REAL`, `1 = AI_GENERATED`
- Training split: `train` only
- Evaluation and threshold-selection split: untouched `validation`
- Speaker-independent claim: not supported; the dataset has no confirmed speaker metadata.
- ASVspoof: not used.

Do not replace the artifact, threshold, manifests, validation rows, or preprocessing as part of this handoff.

## Service startup

From `D:\SIH_AIML\ml-service`:

```powershell
$env:MODEL_ARTIFACT_PATH = "D:\SIH_AIML\ml-service\model_artifacts\baseline-v2.joblib"
$env:ALLOW_MOCK_PREDICTOR = "0"
python -m uvicorn ml_service.api:app --host 0.0.0.0 --port 8000
```

The service is CPU-only. The artifact path must be explicitly configured in
deployment; there is no silent model fallback when `ALLOW_MOCK_PREDICTOR=0`.

## API contract

### `GET /health`

Returns:

```json
{
  "status": "ok",
  "model_configured": true,
  "model_loaded": true,
  "model_version": "baseline-logistic-v2",
  "cpu_only": true
}
```

The model is loaded lazily on the first prediction. Therefore, before the first
prediction `model_loaded` may be `false` and `model_version` may be `mock-v1`;
after a successful prediction it must report the frozen model.

### `POST /predict`

Request:

```json
{
  "waveform": [0.0, 0.01, -0.01],
  "sample_rate": 16000,
  "chunk_id": "abc-001",
  "language": "English"
}
```

`waveform` is a non-empty list of mono float samples. The service accepts
source rates and resamples them to 16 kHz, while the DSP integration contract
should provide normalized mono 16 kHz chunks. `language` must be `English`,
`Hindi`, or `Tamil`.

Response:

```json
{
  "chunk_id": "abc-001",
  "synthetic_probability": 0.42,
  "label": 0,
  "confidence": 0.58,
  "quality_flag": "model",
  "language": "English",
  "model_version": "baseline-logistic-v2",
  "features_version": "summary-v2"
}
```

The `label` is produced by the frozen threshold. Backend risk levels are not
part of this ML response.

## Error and timeout behavior

- Invalid JSON, missing fields, empty waveform, unsupported language, or
  malformed field values: HTTP `422`.
- Configured artifact missing, unreadable, or inference failure: HTTP `503`.
- No mock fallback is permitted in deployment (`ALLOW_MOCK_PREDICTOR=0`).
- The service is synchronous and CPU-bound. M3 should enforce its request
  timeout at the integration boundary; the measured single-chunk inference
  p95 is `38.4683 ms` on the development CPU.

## Measured performance

Measured on the frozen v2 path with 100 iterations:

| Metric | Result |
|---|---:|
| Mean latency | 35.0987 ms |
| P50 latency | 34.7178 ms |
| P95 latency | 38.4683 ms |
| Peak traced Python memory | 8.852 MiB |

Validation metrics are recorded in
`M1_dataset/next_phase_report.md` and are not a production guarantee:
accuracy `0.8632`, F1 `0.8272`, ROC-AUC `0.8786`, balanced accuracy `0.8505`,
FPR `0.0402`, and FNR `0.2589`.

## DSP-to-ML integration fixture

Fixture: `docs/fixtures/m1_to_m3_predict.json`.

It describes a deterministic 1-second, 16 kHz, mono 440 Hz sine chunk. The
verified output is:

- `chunk_id`: `m1-fixture-001`
- `language`: `English`
- `synthetic_probability`: `0.4167296917585005`
- `label`: `0` (`REAL`)
- `confidence`: `0.5832703082414995`
- `quality_flag`: `model`
- `model_version`: `baseline-logistic-v2`
- `features_version`: `summary-v2`

This fixture verifies:

`DSP waveform -> shared preprocessing -> baseline-v2 -> probability ->
threshold -> REAL/AI label`.

