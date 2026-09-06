# M3 -> M4 -> M5 integration results

Date: 2026-09-05

## Implemented

- M4 frontend: `m4_frontend/index.html`, `app.js`, and `styles.css`.
- M4 same-origin gateway: `ml-service/m4_service/api.py`.
- M5 validated action layer: `ml-service/m5_service/security.py`.
- Contract and operating notes: `docs/M3_M4_M5_INTEGRATION.md`.

The M4 gateway calls M3 `/analyze`, returns the M3 risk fields unchanged, and
adds the M5 security decision. M4 never calculates a risk score. M5 never
changes the M3 prediction.

## Security behavior

| M3 risk | M4 alert | M5 action |
|---|---|---|
| low | Normal / safe | allow |
| medium | Caution warning | warn and recommend verification |
| high, score < 90 | Strong impersonation warning | require secondary verification |
| high, score >= 90 | Strong impersonation warning | hold and escalate |

The hold path is a simulated prevention workflow; it does not block a banking
transaction or call a transaction system.

## Verification

`python -m pytest -q` from `ml-service`:

- **28 passed**
- 1 existing Starlette/httpx deprecation warning

Covered:

- M3 result consumed by M4 and M5
- low, medium, high, and highest-risk actions
- M4 response field preservation
- invalid input
- M1 timeout, connection failure, and malformed response through M3
- M5 tamper detection and authorization
- M4 API-key authentication
- no-audio-retention security decision metadata

The M4 frontend JavaScript also passes `node --check`.

## Three-process network smoke test

Separate M1, M3, and M4 Uvicorn processes were exercised over HTTP. The
response reached M4 with M3's fields intact and included the M5 action:

```json
{
  "ai_probability": 0.41724031206761225,
  "predicted_label": 0,
  "risk_score": 41.724031206761225,
  "risk_level": "medium",
  "analysis_status": "complete",
  "security": {
    "action": "warn_and_recommend_verification",
    "sensitive_action_allowed": true,
    "retention": "no_audio_retained"
  }
}
```

The measured request included cold-start model loading, so its latency was
`5930.34 ms`; this is why M1 warm-up and the documented five-second timeout
limitation remain operational concerns.

## Operational limitations

M1's lazy warm-up limitation remains documented. M3's default M1 timeout is
5 seconds. M4 has its own configurable M3 timeout and should be deployed
behind HTTPS; `M4_API_KEY` is available for gateway authentication.
