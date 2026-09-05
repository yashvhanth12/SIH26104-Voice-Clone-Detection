# SIH26104 Full-System Test and Demo Hardening Report

Date: 2026-09-05

## Scope

The frozen path was tested without retraining or modifying M1:

`Audio -> M4 -> M3 /analyze -> M1 /predict -> M3 risk engine -> M4 alert -> M5 action`

Frozen components retained:

- `baseline-v2.joblib`
- M1 threshold `0.5396616505249373`
- `summary-v2` preprocessing
- M1 manifests and validation data
- M1 and M1 -> M3 contracts

## Test results

| Scenario | Result | Observed behavior |
|---|---|---|
| Genuine / REAL | PASS | HTTP 200, `allow` |
| Medium risk | PASS | HTTP 200, `warn_and_recommend_verification` |
| AI / high risk | PASS | HTTP 200, `require_secondary_verification` |
| Highest risk | PASS | HTTP 200, `hold_and_escalate` |
| Invalid audio | PASS | HTTP 422 |
| Empty request | PASS | HTTP 422 |
| Unsupported waveform value | PASS | HTTP 422 |
| M1 timeout | PASS | Gateway error, no fabricated result |
| M1 unavailable | PASS | Gateway error, no fabricated result |
| Malformed M1/M3 response | PASS | HTTP 502 |
| Authentication failure | PASS | HTTP 401 |
| Tampered score/level | PASS | Rejected by M5 validation |
| Ten consecutive requests | PASS | 10/10 HTTP 200 |
| M1/M3/M4 restart recovery | PASS | All services restarted and final request succeeded |

The controlled scenario matrix produced statuses:

```text
real=200, medium=200, ai_high=200, hold_high=200
invalid_audio=422, empty_request=422, unsupported_audio=422
auth_failure=401, m1_timeout=502, m1_unavailable=502
malformed_response=502, tampered_response=502
```

## Security behavior

- LOW: `allow`
- MEDIUM: warning plus verification recommendation
- HIGH with score `< 90`: secondary verification required
- HIGH with score `>= 90`: simulated hold and escalation

The hold path is explicitly a prototype decision. It does not block a real
banking transaction and has no transaction-system integration.

## Automated tests

From `ml-service`:

```text
27 passed
1 existing Starlette/httpx deprecation warning
```

The suite covers M1, M3, M4, M5, all risk states, invalid input, timeout,
connection failure, malformed responses, authentication, authorization,
tamper detection, and cross-module field preservation.

## Measured performance

Measured with separate local Uvicorn processes and a 1,600-sample, 16 kHz
fixture:

| Measurement | Result |
|---|---:|
| M1 startup to `/health` | 1077.18 ms |
| M3 startup to `/docs` | 526.39 ms |
| M4 startup to `/` | 62.28 ms |
| Cold M4 end-to-end request | 2007.04 ms |
| Cold M1 inference latency reported by M3 | 1677.77 ms |
| Warm M4 requests (5) | 258.09–275.63 ms |
| Warm M4 mean | 264.05 ms |
| M1 restart startup | 1039.32 ms |
| M3 restart startup | 1016.45 ms |
| M4 restart startup | 1069.08 ms |
| RSS after recovery: M1 / M3 / M4 | 190.50 / 64.77 / 65.19 MiB |

Cold-start timing includes lazy artifact loading and process startup. It is not
representative of warmed steady-state inference.

## Privacy and logging checks

- No audio or waveform files were written by the tested services.
- Security audit logging contained no raw waveform or audio terms.
- Raw chunk IDs were not logged; only a truncated SHA-256 hash was emitted.
- M5 response states `no_audio_retained`.
- M4/M5 responses contain metadata and decisions, not audio content.

## Demo scenario

1. An incoming suspicious call supplies a short audio chunk to M4.
2. M4 forwards the request to M3.
3. M3 calls frozen M1 and receives the AI probability.
4. M3 produces the cybersecurity risk result.
5. M4 displays the probability, risk score, risk level, label, model version,
   and analysis status.
6. For a medium-risk result, M4 shows a caution warning.
7. M5 recommends independent secondary verification.
8. If risk is high, M5 requires verification; at score `>= 90`, it simulates a
   hold and escalation.

## Known limitations and readiness

- M1 lazy warm-up can consume roughly 1.6–2.0 seconds on this machine.
- M3/M4 timeouts remain configurable; services should be warmed before a live
  demo.
- M5 prevention is simulated and cannot block banking transactions.
- The frontend currently demonstrates a deterministic fixture waveform rather
  than capturing microphone input.
- The API uses loopback HTTP for local testing. Production deployment requires
  HTTPS, secret-managed authentication, and an external transaction-control
  integration if actual blocking is required.

**SIH demo readiness: READY for a controlled local demo, with the limitations
above disclosed.**
