# ML service contract

`POST /predict` accepts JSON:

```json
{"waveform": [0.0, 0.01, -0.01], "sample_rate": 16000, "chunk_id": "abc-001", "language": "English"}
```

The response contains `chunk_id`, `synthetic_probability` in `[0,1]`, `label`
(`0` = `REAL`, `1` = `AI_GENERATED`), `confidence` in `[0,1]`, `quality_flag`,
`language`, `model_version`, and `features_version`. `quality_flag=model` means an external estimator produced
the result. `model_unavailable` means the deterministic test fallback was used;
its confidence is deliberately low. Invalid input returns 422. A configured
but unavailable artifact returns 503.

`GET /health` reports whether an artifact is configured/loaded and confirms
`cpu_only`. The API does not infer language: callers must declare English,
Hindi or Tamil. The waveform must be mono float samples in `[-1,1]` at exactly
16 kHz; empty or malformed input is rejected.
