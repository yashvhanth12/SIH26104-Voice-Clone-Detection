# Final Repository Structure Audit

Date: 2026-09-05

This audit is read-only. No files were deleted, moved, renamed, or modified.
The existing test suite and the live M1 -> M3 -> M4 -> M5 smoke path were
verified before producing this report.

## Executive conclusion

`ml-service/` is the integrated deployment package, not merely an M1
development area. It contains the runnable M1 package plus the active M3,
M4-gateway, and M5 packages:

`ml-service/ml_service` -> `ml-service/m3_service` ->
`ml-service/m4_service` -> `ml-service/m5_service`

`root/m4_frontend/` is not a duplicate implementation. It is the static UI
asset directory intentionally served by `ml-service/m4_service/api.py` through
the path calculation `Path(__file__).parents[2] / "m4_frontend"`.

There is no `root/m5_service/` directory and no `root/m3_service/` directory
in the current workspace. The only active M3/M5 implementations are inside
`ml-service/`.

## Required directory decisions

| Directory | Decision | Reason |
|---|---|---|
| `root/m4_frontend/` | **KEEP** | Active frontend assets; M4 serves them at `/`, `/app.js`, and `/styles.css`. |
| `root/m5_service/` | **DELETE** | Does not exist; no action required. |
| `root/ml-service/m3_service/` | **KEEP** | Active M3 `/analyze`, M1 client, risk engine, and schemas. Imported by M4/M5/tests. |
| `root/ml-service/m4_service/` | **KEEP** | Active integrated M4 gateway; serves frontend, calls M3, invokes M5. |
| `root/ml-service/m5_service/` | **KEEP** | Active M5 validation and simulated prevention action layer. |
| `root/ml-service/ml_service/` | **KEEP** | Active M1 `/health` and `/predict`, frozen preprocessing, artifact loading, and schemas. |
| `root/ml-service/` | **KEEP** | Actual integrated deployment, test, model metadata, and startup package. |

## KEEP

### Runtime and integration

- `ml-service/ml_service/`
- `ml-service/m3_service/`
- `ml-service/m4_service/`
- `ml-service/m5_service/`
- `m4_frontend/`
- `ml-service/model_artifacts/baseline-v2.joblib`
- `ml-service/model_metadata/v2/`

### Tests and configuration

- `ml-service/tests/`
- `ml-service/requirements.txt`
- `ml-service/requirements-ml.txt`
- `ml-service/README.md`
- `.gitignore` files

### Dataset and evidence required for this project handoff

- `M1_dataset/manifest.csv`
- `M1_dataset/ml_manifest.csv`
- `M1_dataset/ml_manifest_split.csv`
- `M1_dataset/dataset_report.json`
- `docs/`
- `PLAN_M1.md`
- `CLEANUP_AUDIT.md`
- `M1_dataset/*report*.md`
- `M1_dataset/*results*.json`
- `M1_dataset/*integration*.md`
- `M1_dataset/full_system_test_report.md`

The v1 artifact, metadata, reports, and evaluation scripts should remain until
the shared repository explicitly decides to drop historical reproducibility
evidence.

## MOVE

No move is recommended before push.

The current relative-path relationship between `ml-service/m4_service/api.py`
and `root/m4_frontend/` is intentional. Moving the frontend into
`ml-service/` would require changing runtime path resolution and deployment
documentation, which is outside this audit and could alter behavior.

## MERGE

No merge is recommended.

- `ml_service` and `m3_service` are different services with different contracts.
- `m4_service` is the gateway and `m5_service` is the security decision layer;
  merging them would blur ownership and make the current tests/contracts less
  clear.
- Root `m4_frontend` is static presentation, not another M4 backend.

## DELETE

No directory or active file should be deleted based on this audit.

The earlier generated-cache cleanup has already removed `__pycache__`,
`.pytest_cache`, `*.pyc`, and cache markers. No duplicate active directory was
found.

## DO NOT COMMIT

These should not be pushed to the shared Git repository unless the team
explicitly uses a separate data/artifact store:

- `M1_dataset/English/`, `M1_dataset/Hindi/`, `M1_dataset/Tamil/` WAV files
  (2,360 local dataset files).
- `ASVspoof2021_DF_eval_part00.tar.gz` (large OOD archive).
- Any `__pycache__/`, `.pytest_cache/`, `*.pyc`, or cache markers if regenerated.
- Temporary smoke-test logs, local process logs, downloaded scratch files, and
  ad-hoc benchmark outputs not referenced by evidence.
- `.venv/`, local environment directories, and local machine configuration.
- `.env` files, API keys, tokens, certificates, or other local secrets.
- Untracked generated model files not listed in the v2 handoff.

The repository `.gitignore` already excludes common Python caches and local
data/artifact directories, but it does not by itself exclude the root dataset
or ASVspoof archive; those should be handled by repository policy or a
separate data-storage workflow before push.

## Trace evidence

### Startup commands

- M1: `python -m uvicorn ml_service.api:app --host 0.0.0.0 --port 8000`
- M3: `python -m uvicorn m3_service.api:app --host 0.0.0.0 --port 8001`
- M4: `python -m uvicorn m4_service.api:app --host 0.0.0.0 --port 8002`

All are documented in `ml-service/README.md`,
`docs/M1_M3_INTEGRATION.md`, and `docs/M3_M4_M5_INTEGRATION.md`.

### Imports and routes

- `m3_service.api` imports `m3_service.client`, `m3_service.risk`, and
  `m3_service.schemas`; route: `POST /analyze`.
- `m4_service.api` imports `m3_service.schemas` and
  `m5_service.security`; routes: `GET /`, `GET /styles.css`, `GET /app.js`,
  `POST /analyze`.
- `m5_service.security` imports M3 `RiskLevel` and `RiskResponse`.
- `ml_service.api` exposes M1 `GET /health` and `POST /predict`.
- The frontend calls same-origin `/analyze` and displays M3 fields without
  calculating risk.

### Tests and documentation

- `tests/test_m3_integration.py` verifies M1 -> M3.
- `tests/test_m4_m5_integration.py` verifies M3 -> M4 -> M5, actions,
  tampering, and authentication.
- `tests/test_api.py` and `tests/test_contract.py` verify M1.
- `docs/M1_M3_INTEGRATION.md` and `docs/M3_M4_M5_INTEGRATION.md` document the
  active contracts and timeout behavior.

## Verification performed

### Existing suite

```text
python -m pytest -q -p no:cacheprovider
27 passed, 1 existing Starlette/httpx deprecation warning
```

### End-to-end network flow

Fresh M1, M3, and M4 processes were started with the frozen v2 artifact.
`POST http://127.0.0.1:8402/analyze` returned:

- `model_version`: `baseline-logistic-v2`
- `preprocessing_version`: `summary-v2`
- `risk_level`: `medium`
- `security.action`: `warn_and_recommend_verification`
- `analysis_status`: `complete`

This confirms the current integrated path:

`M4 frontend/gateway -> M3 /analyze -> M1 /predict -> M3 risk -> M5 action`.

## Final recommendation before shared push

Keep the current directory structure. Do not move or merge the requested
directories. Before committing, exclude the local WAV dataset and ASVspoof
archive, confirm no secrets or regenerated caches are staged, and commit the
active `ml-service` package, root frontend, tests, configuration, model
metadata, and SIH evidence documentation.
