# M1 -> M3 integration results

Date: 2026-09-05

## Automated verification

`python -m pytest -q` from `ml-service`:

- **19 passed**
- 1 existing Starlette/httpx deprecation warning

Covered cases:

- Frozen baseline-v2 M1 endpoint called by M3
- REAL audio and AI-generated/borderline M1 responses
- M3 risk threshold boundaries
- Invalid audio (HTTP 422)
- M1 timeout (HTTP 504)
- M1 connection failure (HTTP 502)
- Malformed M1 fields and invalid probability (HTTP 502)
- Field mapping and risk-score calculation

## Network smoke test

Two separate Uvicorn processes were started:

- M1: `127.0.0.1:8100`, frozen `baseline-v2.joblib`
- M3: `127.0.0.1:8101`, `M1_BASE_URL=http://127.0.0.1:8100`

For a 1,600-sample, 16 kHz sine chunk:

```json
{
  "chunk_id": "network-001",
  "language": "English",
  "ai_probability": 0.41697139107503556,
  "predicted_label": 0,
  "confidence": 0.5830286089249644,
  "model_version": "baseline-logistic-v2",
  "preprocessing_version": "summary-v2",
  "inference_latency_ms": 2149.1849000158254,
  "risk_score": 41.69713910750355,
  "risk_level": "medium"
}
```

This proves the actual network path:

`Audio -> M3 /analyze -> M1 /predict -> M1 result -> M3 risk engine`.

The first network request included M1 lazy artifact loading. The M3 default
timeout is 5 seconds; deployments should still warm M1 and enforce an
integration timeout appropriate to their chunk size.
