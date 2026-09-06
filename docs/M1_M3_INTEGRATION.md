# Actual M1 -> M3 integration

## Data flow

`Audio` -> `POST M3 /analyze` -> `POST M1 /predict` -> M1 response ->
M3 field mapping -> M3 risk engine -> risk response.

M1 remains the classifier. Its frozen `synthetic_probability` is exposed by M3
as `ai_probability`; M1 `label`, `confidence`, `model_version`, and
`features_version` become `predicted_label`, `confidence`, `model_version`, and
`preprocessing_version`. M3 measures the M1 call duration as
`inference_latency_ms`.

## M3 contract

`POST /analyze` accepts the M1 audio request shape:

```json
{
  "waveform": [0.0, 0.01],
  "sample_rate": 16000,
  "chunk_id": "chunk-001",
  "language": "English"
}
```

It returns the M1 result plus:

```json
{
  "ai_probability": 0.4,
  "predicted_label": 0,
  "confidence": 0.6,
  "model_version": "baseline-logistic-v2",
  "preprocessing_version": "summary-v2",
  "inference_latency_ms": 35.1,
  "risk_score": 40.0,
  "risk_level": "medium"
}
```

## Risk thresholds

M3 risk is `risk_score = ai_probability * 100`. This is distinct from the M1
decision threshold `0.5396616505249373`.

- `[0, 35)`: `low`
- `[35, 65)`: `medium`
- `[65, 100]`: `high`

## Failure behavior

- Invalid M3 request/audio: HTTP 422.
- M1 timeout: HTTP 504.
- M1 connection failure or malformed/non-200 response: HTTP 502.
- Missing M1 fields, non-finite/out-of-range probability/confidence, invalid
  label, or mismatched chunk/language: treated as malformed M1 response (502).

## Running

From `D:\SIH_AIML\ml-service`:

```powershell
$env:M1_BASE_URL = "http://127.0.0.1:8000"
python -m uvicorn m3_service.api:app --host 0.0.0.0 --port 8001
```

The M1 service must be running on the configured URL with the frozen
`baseline-v2.joblib` artifact. Integration tests are in
`tests/test_m3_integration.py`.

The default M1 call timeout is 5 seconds and can be changed with
`M1_TIMEOUT_SECONDS`. A cold M1 process may spend roughly 2 seconds loading
the artifact on the first request; subsequent requests should be assessed
against service latency separately from this cold-start cost.
