# M1 backend handoff report for M3/M6

## 1. M1 service overview

The current M1 service is the FastAPI application in `ml-service/ml_service/api.py`. It exposes:

- `GET /health`
- `POST /predict`

The service loads the frozen artifact lazily on the first prediction and is designed to run on CPU only. The active production model is the logistic baseline stored at:

- `ml-service/model_artifacts/baseline-v2.joblib`

with model version:

- `baseline-logistic-v2`

and preprocessing version:

- `summary-v2`

## 2. Actual architecture and data flow

The live implementation is:

1. `ml_service.api.create_app()` creates the FastAPI app.
2. `Predictor` loads the configured model artifact once, lazily.
3. `POST /predict` accepts a waveform payload.
4. The service validates the request schema.
5. `extract_features_from_waveform()` applies the shared preprocessing pipeline.
6. The model emits `predict_proba` for the AI probability.
7. The service returns the ML prediction object:
   - `chunk_id`
   - `synthetic_probability`
   - `label`
   - `confidence`
   - `quality_flag`
   - `language`
   - `model_version`
   - `features_version`

The service does not compute M3 risk or security action logic. That is intentionally separate from the M1 ML contract.

## 3. Exact API contract

### 3.1 `GET /health`

Actual endpoint in code:

```python
@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        model_configured=service_predictor.model_configured,
        model_loaded=service_predictor.model_loaded,
        model_version=service_predictor.model_version,
        cpu_only=settings.cpu_only,
    )
```

Actual response model:

```json
{
  "status": "ok",
  "model_configured": true,
  "model_loaded": true,
  "model_version": "baseline-logistic-v2",
  "cpu_only": true
}
```

Observed actual behavior:

- Before the first successful prediction, `model_loaded` can be `false` and `model_version` can still be `mock-v1` if no artifact is loaded yet.
- After a successful prediction, `model_loaded` becomes `true` and `model_version` resolves to `baseline-logistic-v2`.

### 3.2 `POST /predict`

Actual endpoint in code:

```python
@app.post("/predict", response_model=Prediction)
def predict(request: PredictRequest) -> Prediction:
    try:
        return service_predictor.predict(
            request.waveform,
            request.sample_rate,
            request.chunk_id,
            request.language,
        )
    except (ValueError, ModelUnavailableError) as exc:
        status = 503 if isinstance(exc, ModelUnavailableError) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc
```

### Request schema

The live request model is `PredictRequest` from `ml_service/schemas.py`:

```python
class PredictRequest(BaseModel):
    waveform: list[float] = Field(..., min_length=1, description="Mono float waveform")
    sample_rate: int = Field(..., description="Waveform sample rate in Hz")
    chunk_id: str = Field(..., min_length=1)
    language: Language
```

`language` is an enum with the fixed set:

- `English`
- `Hindi`
- `Tamil`

The request forbids extra fields.

### Response schema

The live response model is `Prediction`:

```python
class Prediction(BaseModel):
    chunk_id: str
    synthetic_probability: float = Field(..., ge=0.0, le=1.0)
    label: Label
    confidence: float = Field(..., ge=0.0, le=1.0)
    quality_flag: QualityFlag
    language: Language
    model_version: str
    features_version: str
```

`label` values are:

- `0` = `REAL`
- `1` = `AI_GENERATED`

`quality_flag` values are:

- `model`
- `model_unavailable`
- `low_quality_input`
- `invalid_input`

## 4. HTTP status and error behavior

From the actual implementation:

- `200 OK`: successful prediction
- `422 Unprocessable Entity`: invalid request schema / invalid values / unsupported language / empty waveform
- `503 Service Unavailable`: configured artifact missing, unreadable, or inference fails

The error behavior is not silent. When the configured artifact is missing or invalid and `ALLOW_MOCK_PREDICTOR=0`, the service does not fall back to a mock predictor.

## 5. Supported audio requirements

The actual repository contract is:

- non-empty list of float samples
- mono float waveform (the service accepts a waveform list; it converts to mono internally if needed during DSP input processing)
- `sample_rate` must be a positive integer
- language must be one of `English`, `Hindi`, or `Tamil`
- the service internally resamples to `16,000` Hz for the fixed shared preprocessing pipeline

The DSP integration should preferably provide a normalized mono 16 kHz waveform chunk, but the current service accepts a waveform list for the request and performs the internal resampling path.

## 6. Startup command

From the project root or service directory, the current service startup used in the repo is:

```powershell
Set-Location 'D:\SIH_AIML\ml-service'
$env:MODEL_ARTIFACT_PATH = "D:\SIH_AIML\ml-service\model_artifacts\baseline-v2.joblib"
$env:ALLOW_MOCK_PREDICTOR = "0"
python -m uvicorn ml_service.api:app --host 0.0.0.0 --port 8000
```

The service is CPU-only and loads the model artifact through `MODEL_ARTIFACT_PATH`.

## 7. Model loading behavior

Actual behavior from `ml_service/predictor.py`:

- model is loaded lazily, not at import time
- the model is loaded exactly once under a lock
- if the artifact is missing and `allow_mock` is false, the service raises `ModelUnavailableError`
- this is the production-safe behavior expected by M3/M6 integration

There is no silent fallback in production configuration.

## 8. Frozen model information

Actual frozen model metadata from `ml-service/model_metadata/v2/baseline.json`:

- `model_version`: `baseline-logistic-v2`
- artifact: `D:\SIH_AIML\ml-service\model_artifacts\baseline-v2.joblib`
- label mapping:
  - `REAL`: `0`
  - `AI_GENERATED`: `1`
- languages:
  - `English`
  - `Hindi`
  - `Tamil`
- features version: `summary-v2`
- estimator: `StandardScaler + LogisticRegression`
- fit split: `train`
- evaluation split: `validation`
- threshold selection split: `validation`

Frozen threshold:

`0.5396616505249373`

This threshold is the actual decision boundary used by the frozen model and must remain unchanged.

## 9. Preprocessing information

The actual preprocessing is in `ml-service/ml_service/preprocessing.py`.

The live shared path is:

1. decode WAV / waveform
2. convert to mono
3. resample to exactly `16 kHz`
4. normalize waveform to finite values in `[-1, 1]`
5. cap feature length to `32000` samples
6. extract summary features:
   - mean
   - RMS
   - zero-crossing rate
   - peak amplitude

This is the `summary-v2` version used for both training and inference.

## 10. SHA-256 checksum of the frozen artifact

Actual checksum of `ml-service/model_artifacts/baseline-v2.joblib`:

```text
d3b687e45b3dc952b75fd3f564dc48e8f540e0278fd40889d46c188959799b38
```

This checksum should be treated as the frozen model identity for the handoff.

## 11. Latency and memory benchmark

Actual measured benchmark values are in `M1_dataset/next_phase_results.json` for the frozen v2 path:

```json
{
  "iterations": 100,
  "mean_ms": 35.09874100185698,
  "p50_ms": 34.717800008365884,
  "p95_ms": 38.46830001566559,
  "peak_traced_memory_mb": 8.85234546661377
}
```

These are the only measured values available from the repository and they are the values to report in the M1 handoff.

## 12. DSP → M1 integration instructions

The repository includes a deterministic fixture at:

- `docs/fixtures/m1_to_m3_predict.json`

This fixture defines a 1 second, 16 kHz, mono 440 Hz sine-wave request and records the expected response from the frozen model.

Actual verified response from the repository-backed app:

```json
{
  "chunk_id": "m1-fixture-001",
  "synthetic_probability": 0.4167296917585005,
  "label": 0,
  "confidence": 0.5832703082414995,
  "quality_flag": "model",
  "language": "English",
  "model_version": "baseline-logistic-v2",
  "features_version": "summary-v2"
}
```

The actual decision rule is:

- if `synthetic_probability >= 0.5396616505249373`: label is `1` (`AI_GENERATED`)
- otherwise: label is `0` (`REAL`)

This is the contract M3/M6 must consume. M3 is responsible for risk-scoring and security interpretation; M1 is only responsible for the underlying ML probability/label output.

## 13. Example request and response

Example request:

```json
{
  "waveform": [0.0, 0.01, -0.01],
  "sample_rate": 16000,
  "chunk_id": "abc-001",
  "language": "English"
}
```

Example response:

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

## 14. Existing integration fixture reference

The handoff fixture in the repo is:

- `docs/fixtures/m1_to_m3_predict.json`

It is the deterministic DSP-to-ML fixture for M3 integration, and it matches the live M1 service behavior.

## 15. M3/M6 handoff instructions

1. Use the current frozen artifact and keep it unchanged.
2. Call `POST /predict` on the M1 service.
3. Consume, but do not re-interpret, the ML fields:
   - `synthetic_probability`
   - `label`
   - `confidence`
   - `model_version`
   - `features_version`
4. Do not modify the M1 model, preprocessing, threshold, manifests, or validation data.
5. Treat M1 as the ML source of truth and M3 as the risk engine.
6. Keep ASVspoof and speaker-metadata analysis outside the current M1 production contract.

## 16. Known limitations

- Speaker metadata is not available in the current dataset, so no speaker-independent claim is supported.
- The validation split was used for threshold selection, so the reported validation metrics are not an unbiased estimate of unseen generalization.
- ASVspoof OOD evaluation is blocked in the current workspace because the official label/key files are missing.
- The service is CPU-only and intentionally lightweight; it does not include a large pretrained encoder.

## 17. ASVspoof OOD evaluation blocker

The local ASVspoof archive is present, but the official ground-truth label/key bundle is not. The current workspace contains the audio files and trial list, but not the label mapping required to produce valid OOD metrics. This is a separate dataset limitation and must not be mixed into the M1 baseline-v2 production contract.

## 18. Speaker-metadata limitation

The current IndicTTS subset does not provide confirmed speaker metadata, so the split cannot be explicitly validated as speaker-aware or speaker-independent. The existing implementation and handoff documentation intentionally avoid asserting speaker independence.

## 19. Verification summary

The frozen model and service were verified in the repository:

- `pytest -q` passed in `ml-service` with `27 passed`
- the actual `GET /health` response returned the expected structure
- the actual `POST /predict` response matched the expected frozen model output for the deterministic M1 fixture
- the artifact checksum matched the repository handoff metadata
- the frozen threshold remained `0.5396616505249373`

This document is the frozen M1 backend handoff package for M3/M6 integration.
