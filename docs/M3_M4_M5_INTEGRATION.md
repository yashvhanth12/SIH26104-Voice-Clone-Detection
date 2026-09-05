# M3 -> M4 -> M5 integration

## Flow

`Audio -> M4 browser -> POST M3 /analyze -> M1 /predict -> M3 risk result ->
M4 alert display and M5 security action`.

M3 remains the only source of truth for `ai_probability`, `risk_score`, and
`risk_level`. M4 only displays those fields. M5 validates and acts on the M3
response; it never modifies the ML prediction.

## M4 contract and states

The static frontend is in `m4_frontend/`. It calls the same-origin M4
`/analyze` gateway, which forwards to M3 and applies M5. This avoids browser
CORS problems. For a direct M3 deployment, set `window.M3_ANALYZE_URL` before
loading it.

M4 displays `ai_probability`, `risk_score`, `risk_level`, `predicted_label`,
`model_version`, and analysis status. It renders:

- `LOW`: normal / safe indication
- `MEDIUM`: caution warning
- `HIGH`: strong impersonation warning

M4 reports non-2xx M3 responses as unavailable and does not invent a result.

## M5 contract and actions

`m5_service.security.decide_action()` consumes the complete M3
`RiskResponse`. Its prototype actions are:

- LOW: allow
- MEDIUM: warn and recommend verification
- HIGH with score `< 90`: require secondary verification
- HIGH with score `>= 90`: hold and escalate

The hold action is a simulated prevention workflow. It does not block a bank
transaction or claim access to a transaction system.

The M4 gateway supports optional `M4_API_KEY` authentication via the
`X-API-Key` header. For production, configure `M3_BASE_URL` with HTTPS and
use a secret manager; local development may use HTTP on loopback only.

M5 validates finite ranges, verifies `risk_score == ai_probability * 100`, and
verifies that the risk level matches the score bands. Tampered or internally
inconsistent M3 responses are rejected.
Authorization is required (`authorized=True`); unauthorized callers are
rejected. Audit logs hash the chunk ID and omit audio, waveform, and raw
sensitive content. Audio is not persisted by this prototype.

## Errors and operational notes

M3 422/502/504 errors are surfaced by M4 as analysis unavailable. M1's lazy
startup/warm-up limitation remains: the first request can be slower, and M3's
default M1 timeout is 5 seconds (`M1_TIMEOUT_SECONDS`).

## Verification

`python -m pytest -q` from `ml-service` covers M1, M3, M4/M5 decision
integration, REAL/medium/AI cases, invalid requests, M1 timeout/connection
failure, malformed responses, authorization, and tamper detection.

Run the M4 gateway with:

```powershell
$env:M3_BASE_URL = "http://127.0.0.1:8001"
python -m uvicorn m4_service.api:app --host 0.0.0.0 --port 8002
```
