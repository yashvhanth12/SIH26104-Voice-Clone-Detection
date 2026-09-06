# SIH26104 Safe Cleanup and Architecture Audit

Date: 2026-09-05

## Scope and method

This is an audit only. No files were deleted and no runtime behavior, model,
preprocessing, threshold, API contract, or security behavior was changed.

Imports, FastAPI routes, startup commands, environment variables, artifact
loading, frontend references, tests, and documentation references were traced
with repository search. Files are grouped where a family contains many
identical data/cache files; the family row covers every member in that path.

## Inventory summary

| Inventory item | Count |
|---|---:|
| All files currently present | 2,481 |
| Dataset WAV files | 2,360 |
| Python source files | 36 |
| JavaScript/HTML/CSS source files | 3 |
| Markdown documentation files | 15 |
| JSON metadata/result files | 8 |
| CSV manifests | 3 |
| PDF evidence/reference files | 4 |
| Joblib model artifacts | 2 |
| ASVspoof archive | 1 |
| Python/test cache files | 39 |
| Other small metadata/cache marker files | 10 |
| Total size | approximately 10.0 GB |

LOC is reported in two useful forms:

- Runtime source (`.py`, `.js`, `.html`, `.css`, excluding caches): **3,246**
- Documentation/config/result/manifest text (`.md`, `.json`, `.txt`, `.csv`,
  excluding caches): **8,623**
- Combined counted text LOC: **11,869**

Binary audio, PDFs, the joblib files, and the compressed OOD archive are not
meaningfully represented by LOC.

## File classification

| File | Purpose | Used by | Classification | Safe to remove? |
|---|---|---|---|---|
| `ml-service/ml_service/__init__.py` | M1 package marker | Python imports | REQUIRED_RUNTIME | No |
| `ml-service/ml_service/api.py` | M1 `/health` and `/predict` | Uvicorn, M1 tests | REQUIRED_RUNTIME | No |
| `ml-service/ml_service/config.py` | M1 environment/config loading | M1 API and predictor | REQUIRED_CONFIG | No |
| `ml-service/ml_service/schemas.py` | Frozen M1 request/response schema | M1 API, tests, M3 client | REQUIRED_RUNTIME | No |
| `ml-service/ml_service/predictor.py` | Artifact loading and inference | M1 API | REQUIRED_RUNTIME | No |
| `ml-service/ml_service/preprocessing.py` | Frozen `summary-v2` preprocessing | M1 predictor, training, tests | REQUIRED_RUNTIME | No |
| `ml-service/ml_service/audio_validation.py` | Audio validation helpers | M1 tests/scripts | REQUIRED_RUNTIME | No |
| `ml-service/ml_service/baseline.py` | Baseline model wrapper/training helper | Training/evaluation scripts | REQUIRED_RUNTIME | No |
| `ml-service/ml_service/training.py` | Artifact training/persistence | Baseline scripts | REQUIRED_RUNTIME | No |
| `ml-service/ml_service/evaluation.py` | Evaluation metrics | Baseline scripts | REQUIRED_RUNTIME | No |
| `ml-service/ml_service/benchmark.py` | Latency/memory benchmark | Evaluation scripts | REQUIRED_RUNTIME | No |
| `ml-service/ml_service/robustness.py` | In-memory robustness checks | Evaluation scripts | REQUIRED_TEST | No |
| `ml-service/ml_service/metadata.py` | Versioned metadata helpers | Evaluation scripts | REQUIRED_CONFIG | No |
| `ml-service/m3_service/__init__.py` | M3 package marker | Python imports | REQUIRED_RUNTIME | No |
| `ml-service/m3_service/api.py` | M3 `/analyze` risk API | M3 Uvicorn/tests | REQUIRED_RUNTIME | No |
| `ml-service/m3_service/client.py` | Strict M3 -> M1 client | M3 API/tests | REQUIRED_RUNTIME | No |
| `ml-service/m3_service/risk.py` | M3 risk calculation | M3 API/tests | REQUIRED_RUNTIME | No |
| `ml-service/m3_service/schemas.py` | M3 request/risk response schema | M3, M4, M5, tests | REQUIRED_RUNTIME | No |
| `ml-service/m4_service/__init__.py` | M4 package marker | Python imports | REQUIRED_RUNTIME | No |
| `ml-service/m4_service/api.py` | M4 same-origin gateway/frontend host | M4 Uvicorn/tests | REQUIRED_RUNTIME | No |
| `ml-service/m5_service/__init__.py` | M5 package marker | Python imports | REQUIRED_RUNTIME | No |
| `ml-service/m5_service/security.py` | M5 validation and security actions | M4, tests | REQUIRED_RUNTIME | No |
| `m4_frontend/index.html` | SIH demo UI | M4 static route | REQUIRED_RUNTIME | No |
| `m4_frontend/app.js` | Calls M4 `/analyze`, renders M3 fields | Browser UI | REQUIRED_RUNTIME | No |
| `m4_frontend/styles.css` | UI risk-state styling | Browser UI | REQUIRED_RUNTIME | No |
| `ml-service/tests/test_api.py` | M1 API/preprocessing tests | Pytest | REQUIRED_TEST | No |
| `ml-service/tests/test_contract.py` | M1 contract tests | Pytest | REQUIRED_TEST | No |
| `ml-service/tests/test_m3_integration.py` | M1 -> M3 tests/failure cases | Pytest | REQUIRED_TEST | No |
| `ml-service/tests/test_m4_m5_integration.py` | M3 -> M4 -> M5 tests | Pytest | REQUIRED_TEST | No |
| `ml-service/tests/__init__.py` | Test package marker | Pytest/imports | REQUIRED_TEST | No |
| `ml-service/scripts/inspect_dataset.py` | Dataset inspection | Dataset maintenance | REQUIRED_TEST | No |
| `ml-service/scripts/make_manifest.py` | Manifest generation | Dataset maintenance | REQUIRED_TEST | No |
| `ml-service/scripts/convert_indictts_manifest.py` | IndicTTS conversion | Dataset maintenance | REQUIRED_TEST | No |
| `ml-service/scripts/split_manifest.py` | Split generation | Dataset maintenance | REQUIRED_TEST | No |
| `ml-service/scripts/run_baseline.py` | Reproduce v1 baseline | Historical evaluation | REQUIRED_TEST | No |
| `ml-service/scripts/run_next_phase.py` | Reproduce v1/v2 comparison and handoff | Historical evaluation | REQUIRED_TEST | No |
| `ml-service/scripts/__init__.py` | Script package marker | Script imports | REQUIRED_RUNTIME | No |
| `download_indictts_subset.py` | Dataset acquisition/resume tool | Dataset maintenance | REQUIRED_TEST | No |
| `ml-service/model_artifacts/baseline-v2.joblib` | Frozen production MVP model | M1 predictor, handoff/tests | REQUIRED_MODEL_ARTIFACT | **No, protected** |
| `ml-service/model_artifacts/baseline-v1.joblib` | Prior baseline comparison | v1/v2 reports and scripts | REQUIRED_MODEL_ARTIFACT | No; retain for evidence |
| `ml-service/model_metadata/v2/baseline.json` | v2 metadata/threshold/metrics | Handoff and audit | REQUIRED_CONFIG | No |
| `ml-service/model_metadata/v2/m1_handoff.json` | v2 integration metadata | Handoff evidence | REQUIRED_CONFIG | No |
| `ml-service/model_metadata/v1/baseline.json` | v1 metadata | v1 report/reproduction | REQUIRED_DOCUMENTATION | No; historical evidence |
| `ml-service/model_metadata/v1/m1_handoff.json` | v1 handoff metadata | Historical evidence | REQUIRED_DOCUMENTATION | No; historical evidence |
| `ml-service/model_metadata/v1/example.json` | Metadata schema example | No runtime import found | REQUIRED_DOCUMENTATION | No without approval |
| `ml-service/requirements.txt` | Runtime/test dependencies | Installation/startup | REQUIRED_CONFIG | No |
| `ml-service/requirements-ml.txt` | Training/optional decode dependencies | Training scripts | REQUIRED_CONFIG | No |
| `ml-service/README.md` | Service startup and reproduction docs | Developers/demo | REQUIRED_DOCUMENTATION | No |
| `PLAN_M1.md` | Project plan/status | Project evidence | REQUIRED_DOCUMENTATION | No |
| `docs/ml_contract.md` | M1 API contract | M3/backend integration | REQUIRED_DOCUMENTATION | No |
| `docs/model.md` | Model loading contract | Operators | REQUIRED_DOCUMENTATION | No |
| `docs/data.md` | Dataset/split caveats | Evaluation/handoff | REQUIRED_DOCUMENTATION | No |
| `docs/M1_M3_M6_HANDOFF.md` | Frozen M1 handoff | M3/M6 consumers | REQUIRED_DOCUMENTATION | No |
| `docs/M1_M3_INTEGRATION.md` | M1 -> M3 contract | M3 consumers | REQUIRED_DOCUMENTATION | No |
| `docs/M3_M4_M5_INTEGRATION.md` | M3/M4/M5 contract | M4/M5 consumers | REQUIRED_DOCUMENTATION | No |
| `docs/fixtures/m1_to_m3_predict.json` | DSP-to-ML fixture | Handoff smoke test | REQUIRED_TEST | No |
| `docs/generate_architecture_pdf.py` | PDF generation source | Architecture evidence regeneration | REQUIRED_DOCUMENTATION | No |
| `docs/SIH26104_M1_Architecture_and_Status.pdf` | Architecture evidence | SIH review | REQUIRED_DOCUMENTATION | No |
| `M1_dataset/manifest.csv` | Original dataset manifest | Dataset provenance | REQUIRED_CONFIG | No |
| `M1_dataset/ml_manifest.csv` | Frozen ML manifest | Dataset/evaluation docs | REQUIRED_CONFIG | **No, protected** |
| `M1_dataset/ml_manifest_split.csv` | Frozen train/validation split | Training/evaluation | REQUIRED_CONFIG | **No, protected** |
| `M1_dataset/dataset_report.json` | Dataset inspection evidence | Dataset docs | REQUIRED_DOCUMENTATION | No |
| `M1_dataset/evaluation_report.md` | v1 baseline evidence | Historical report | REQUIRED_DOCUMENTATION | No |
| `M1_dataset/next_phase_report.md` | v1/v2 audit and comparison | Handoff evidence | REQUIRED_DOCUMENTATION | No |
| `M1_dataset/next_phase_results.json` | Machine-readable v1/v2 results | Handoff/evidence | REQUIRED_DOCUMENTATION | No |
| `M1_dataset/m1_m3_integration_results.md` | M1/M3 evidence | SIH review | REQUIRED_DOCUMENTATION | No |
| `M1_dataset/m3_m4_m5_integration_results.md` | M3/M4/M5 evidence | SIH review | REQUIRED_DOCUMENTATION | No |
| `M1_dataset/full_system_test_report.md` | Full-system evidence | SIH demo readiness | REQUIRED_DOCUMENTATION | No |
| `M1_dataset/English`, `Hindi`, `Tamil` REAL/AI WAVs (2,360) | Frozen audio dataset | Manifests/training/evaluation | REQUIRED_CONFIG | **No, protected** |
| `IndicTTS_Required_Languages_Download_Guide.pdf` | Dataset source guide | Acquisition provenance | REQUIRED_DOCUMENTATION | No |
| `M1_Audio_ML_Pipeline_Explained.pdf` | Architecture/reference evidence | SIH review | REQUIRED_DOCUMENTATION | No |
| `SIH26104_Member1_AI_ML_Antigravity_Prompt.pdf` | Original requirements evidence | Project traceability | REQUIRED_DOCUMENTATION | No |
| `ASVspoof2021_DF_eval_part00.tar.gz` | Separate OOD evaluation resource | Documentation/future OOD work | REQUIRED_DOCUMENTATION | No; do not mix into training |
| `.gitignore` files (root and service) | Ignore generated/local files | Git hygiene | REQUIRED_CONFIG | No |
| `__pycache__` directories and `*.pyc` files (39) | Python bytecode cache | Python interpreter only | GENERATED/CACHE | **Yes, after approval** |
| `.pytest_cache` directories/files | Pytest cache | Pytest only | GENERATED/CACHE | **Yes, after approval** |
| `CACHEDIR.TAG` and cache README files | Cache markers | Cache tools | GENERATED/CACHE | Yes with cache cleanup |
| Root `__pycache__` | Downloader bytecode cache | Python interpreter only | GENERATED/CACHE | Yes with cache cleanup |

## Architecture and reference findings

### Runtime graph

1. M4 serves the static frontend and `/analyze`.
2. M4 validates the request, calls M3, validates M3's `RiskResponse`, then
   invokes M5.
3. M3 calls M1 `/predict` with the frozen waveform contract.
4. M1 loads `baseline-v2.joblib` and uses shared `summary-v2` preprocessing.
5. M5 validates score/level consistency and selects a simulated security
   action.

### Startup/configuration references

- M1: `MODEL_ARTIFACT_PATH`, `ALLOW_MOCK_PREDICTOR`, `CPU_ONLY`.
- M3: `M1_BASE_URL`, `M1_TIMEOUT_SECONDS` (default 5 seconds).
- M4: `M3_BASE_URL`, `M3_TIMEOUT_SECONDS`, optional `M4_API_KEY`.
- Startup commands are documented in the handoff/integration Markdown files.

### Model loading

Only `ml_service/predictor.py` loads the runtime artifact. The v1 and v2
artifacts are loaded by historical evaluation scripts as well. No second
production predictor implementation was found.

### Frontend dependencies

The frontend has no package manager or external CDN dependency. It uses browser
`fetch`, one local JavaScript file, and one local stylesheet. Its default
endpoint is the same-origin M4 `/analyze` route.

## Duplicates and consolidation opportunities

1. **No duplicate active implementation found.** M1, M3, M4, and M5 each have
   one active implementation.
2. `baseline-v1` and `baseline-v2` are versioned artifacts, not duplicates;
   v1 is required to support the recorded comparison reports.
3. `manifest.csv`, `ml_manifest.csv`, and `ml_manifest_split.csv` have
   different provenance/split roles and must not be consolidated without
   changing evidence.
4. The PDF files and Markdown reports overlap in subject matter but serve
   different review/evidence formats; consolidation is documentation-only and
   should not remove either format before SIH review.
5. A future cleanup could consolidate startup instructions into one operator
   guide, but this is not safe during the current MVP freeze.

## Dependency audit

- Runtime dependencies in `requirements.txt` are used by the services/tests,
  except `python-multipart`, for which no active upload route was found. It is
  currently harmless but is a **candidate for removal only after confirming
  no downstream multipart endpoint is planned**.
- `requirements-ml.txt` dependencies are used by training/evaluation or
  optional decoding: NumPy/SciPy paths support resampling, joblib loads/saves
  artifacts, and scikit-learn trains/evaluates the baseline. `soundfile` is
  optional and not required by the WAV-only MVP path.
- No unused large pretrained-model dependency is present.

## Proposed deletion list (not executed)

### Safe after explicit approval

- All `__pycache__` directories and `*.pyc` files.
- All `.pytest_cache` directories and their cache marker files.
- Root-generated downloader bytecode cache.

These are generated files and are already excluded by `.gitignore`.

### Do not delete in this cleanup

- `baseline-v2.joblib`, manifests, dataset audio, v2 metadata.
- Active M1/M3/M4/M5 packages and tests.
- v1 artifact, v1 metadata, historical reports, and evaluation scripts.
- PDFs, handoff files, integration reports, fixtures, and OOD archive.

They are either protected runtime inputs or evidence/reproducibility assets.

## Files that must remain

At minimum, preserve all rows classified as REQUIRED_RUNTIME,
REQUIRED_CONFIG, REQUIRED_MODEL_ARTIFACT, REQUIRED_TEST, or
REQUIRED_DOCUMENTATION until the SIH handoff is formally accepted. In
particular, the frozen M1 artifact, three manifests, all active service
packages, all integration tests, v2 metadata, and all system-test evidence
must remain.

## Final recommendation

No functionality-preserving consolidation is necessary now. The only
low-risk cleanup is removal of generated caches, and that deletion was
intentionally **not performed** per request. The repository is architecture-
consistent for the current MVP; the main future cleanup opportunity is
documentation consolidation after SIH review, not code deletion.
