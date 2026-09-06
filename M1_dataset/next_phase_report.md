# Baseline-v2 corrected preprocessing handoff

## Protocol and frozen data

- Manifest: `D:\SIH_AIML\M1_dataset\ml_manifest_split.csv`; rows and split assignments were not modified.
- Only in-domain rows were read. ASVspoof data was not read or used.
- Both models fit `split=train` (1912 rows); thresholds were
  selected on `split=validation` (446 rows) only.
- `v1` is the existing legacy artifact; both artifacts were scored through the
  corrected shared preprocessing path for deployment comparison.
- Preprocessing is shared by training and `/predict`: WAV decode, mono conversion,
  resampling to exactly 16,000 Hz, normalization to [-1, 1], and the four
  summary features (`summary-v2`), capped at 32000 samples.

## Overall validation-only comparison

| Metric | v1 | v2 corrected |
|---|---:|---:|
| accuracy | 0.582960 | 0.863229 |
| precision | 0.519031 | 0.935897 |
| recall | 0.761421 | 0.741117 |
| f1 | 0.617284 | 0.827195 |
| roc_auc | 0.697939 | 0.878621 |
| balanced_accuracy | 0.601594 | 0.850478 |
| fpr | 0.558233 | 0.040161 |
| fnr | 0.238579 | 0.258883 |

v1 threshold: `0.507312586207`; v2 threshold: `0.539661650525`.
v1 errors: 47 false negatives and 139 false positives.
v2 errors: 51 false negatives and 10 false positives.

| Language | v1 accuracy | v1 precision | v1 recall | v1 F1 | v1 ROC-AUC | v1 balanced accuracy | v1 FPR | v1 FNR | v2 accuracy | v2 precision | v2 recall | v2 F1 | v2 ROC-AUC | v2 balanced accuracy | v2 FPR | v2 FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| English | 0.685864 | 0.754386 | 0.483146 | 0.589041 | 0.797202 | 0.672946 | 0.137255 | 0.516854 | 0.863874 | 1.000000 | 0.707865 | 0.828947 | 0.908240 | 0.853933 | 0.000000 | 0.292135 |
| Hindi | 0.382353 | 0.382353 | 1.000000 | 0.553191 | 0.521062 | 0.500000 | 1.000000 | 0.000000 | 0.764706 | 1.000000 | 0.384615 | 0.555556 | 0.779304 | 0.692308 | 0.000000 | 0.615385 |
| Tamil | 0.550802 | 0.493902 | 0.987805 | 0.658537 | 0.879675 | 0.598664 | 0.790476 | 0.012195 | 0.898396 | 0.879518 | 0.890244 | 0.884848 | 0.911150 | 0.897503 | 0.095238 | 0.109756 |

## Cost, robustness, and service

| Model | Mean ms | P50 ms | P95 ms | Peak traced MiB |
|---|---:|---:|---:|---:|
| v1 | 34.460584 | 34.293900 | 37.741100 | 8.852345 |
| v2 | 35.098741 | 34.717800 | 38.468300 | 8.852345 |

- Preprocessing audit: `446` validation WAVs,
  source rates `[44100]`, failures
  `0`, target rate exactly
  `16000` Hz.
- In-memory robustness outputs are recorded for both artifacts in
  `next_phase_results.json`; no audio was written.
- End-to-end `/health` and `/predict` using v2 passed: **True**.
- Wav2Vec2 was not fine-tuned and no ASVspoof data was used.

## Artifacts

- v2 artifact: `D:\SIH_AIML\ml-service\model_artifacts\baseline-v2.joblib`
- v2 metadata: `D:\SIH_AIML\ml-service\model_metadata\v2\baseline.json`
- corrected handoff: `D:\SIH_AIML\ml-service\model_metadata\v2\m1_handoff.json`
