# M1 baseline evaluation

## Scope and protocol

- Manifest: `D:\SIH_AIML\M1_dataset\ml_manifest_split.csv`
- In-domain rows only; ASVspoof and other OOD data were not read or used.
- Fitting used **train rows only** (1912 rows).
- Threshold selection and all reported evaluation used **validation rows only**
  (446 rows).
- Labels: `REAL=0`, `AI_GENERATED=1`; languages: English, Hindi, Tamil.
- Speaker metadata is not used or reported. The manifest's identifiers are not
  confirmed speaker identities, so this is not a speaker-independent claim.

## Preprocessing and model

The representative WAV preprocessing decodes signed 16-bit PCM and computes
mean, RMS, zero-crossing rate, and peak amplitude (`summary-v1`). Feature
extraction is capped at 32,000 samples for bounded CPU work. The model is a
`StandardScaler + LogisticRegression` estimator; no pretrained model or
ASVspoof data is used.

- Artifact: `D:\SIH_AIML\ml-service\model_artifacts\baseline-v1.joblib`
- Metadata: `D:\SIH_AIML\ml-service\model_metadata\v1\baseline.json`
- Validation-selected threshold: `0.50731259`
- Rows by split: `{'train': 1912, 'validation': 446}`

## Validation metrics

| Metric | Value |
|---|---:|
| accuracy | 0.6682 |
| precision | 0.5961 |
| recall | 0.7716 |
| f1 | 0.6726 |
| roc_auc | 0.7382 |
| balanced_accuracy | 0.6790 |
| fpr | 0.4137 |
| fnr | 0.2284 |

Confusion matrix (rows `REAL`, `AI_GENERATED`; columns `REAL`, `AI_GENERATED`):
`[[146, 103], [45, 152]]`

| Language | N | Accuracy | Precision | Recall | F1 | ROC-AUC | Balanced accuracy | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| English | 191 | 0.7277 | 0.8033 | 0.5506 | 0.6533 | 0.7932 | 0.7165 | 0.1176 | 0.4494 |
| Hindi | 68 | 0.4265 | 0.4000 | 1.0000 | 0.5714 | 0.4963 | 0.5357 | 0.9286 | 0.0000 |
| Tamil | 187 | 0.6952 | 0.5969 | 0.9390 | 0.7299 | 0.7990 | 0.7219 | 0.4952 | 0.0610 |

## CPU benchmark

Measured end-to-end feature extraction plus model probability inference on one
representative validation WAV, after five warmups: mean **0.946 ms**,
p50 **0.806 ms**, p95 **1.935 ms**,
and peak traced Python memory **0.341 MiB**
(100 iterations).

## False negatives and short samples

False negatives are validation AI-generated rows predicted REAL at the selected
threshold. There are **45** false negatives.

| Path | Language | Duration (s) | AI probability |
|---|---|---:|---:|
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000011.wav` | English | 7.686 | 0.3766 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000017.wav` | English | 6.989 | 0.3694 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000025.wav` | English | 5.492 | 0.3443 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000042.wav` | English | 2.508 | 0.4033 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000066.wav` | English | 8.313 | 0.4014 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000073.wav` | English | 7.140 | 0.3631 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000089.wav` | English | 6.026 | 0.1635 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000098.wav` | English | 5.074 | 0.3453 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000105.wav` | English | 5.619 | 0.4681 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000114.wav` | English | 6.211 | 0.4397 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000120.wav` | English | 7.198 | 0.3592 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000129.wav` | English | 4.957 | 0.4826 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000140.wav` | English | 7.361 | 0.1479 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000150.wav` | English | 7.419 | 0.3678 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000211.wav` | English | 4.946 | 0.4932 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000240.wav` | English | 4.598 | 0.3598 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000273.wav` | English | 9.776 | 0.4666 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000276.wav` | English | 9.683 | 0.4688 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000281.wav` | English | 8.824 | 0.4715 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000282.wav` | English | 10.019 | 0.4673 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000289.wav` | English | 8.580 | 0.3766 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000302.wav` | English | 7.721 | 0.4283 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000303.wav` | English | 7.814 | 0.4388 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000314.wav` | English | 5.097 | 0.4425 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000317.wav` | English | 7.639 | 0.4754 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000353.wav` | English | 4.853 | 0.3609 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000354.wav` | English | 4.865 | 0.4289 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000356.wav` | English | 5.468 | 0.4445 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000383.wav` | English | 6.594 | 0.3041 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000391.wav` | English | 5.515 | 0.5007 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000418.wav` | English | 3.599 | 0.4950 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000419.wav` | English | 11.204 | 0.4298 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000444.wav` | English | 8.173 | 0.3907 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000445.wav` | English | 6.792 | 0.4369 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000452.wav` | English | 5.341 | 0.4858 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000460.wav` | English | 7.361 | 0.3915 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000463.wav` | English | 6.502 | 0.4465 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000474.wav` | English | 4.946 | 0.4240 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000493.wav` | English | 5.596 | 0.4681 |
| `D:\SIH_AIML\M1_dataset\English\AI\English_AI_000499.wav` | English | 8.359 | 0.4601 |
| `D:\SIH_AIML\M1_dataset\Tamil\AI\Tamil_AI_000103.wav` | Tamil | 4.435 | 0.4297 |
| `D:\SIH_AIML\M1_dataset\Tamil\AI\Tamil_AI_000147.wav` | Tamil | 3.692 | 0.4639 |
| `D:\SIH_AIML\M1_dataset\Tamil\AI\Tamil_AI_000201.wav` | Tamil | 5.550 | 0.4560 |
| `D:\SIH_AIML\M1_dataset\Tamil\AI\Tamil_AI_000358.wav` | Tamil | 10.507 | 0.5000 |
| `D:\SIH_AIML\M1_dataset\Tamil\AI\Tamil_AI_000464.wav` | Tamil | 4.865 | 0.4321 |

Short-sample inspection uses duration < 1.0 second; there are
**1** validation short samples. The table is capped at 20
rows and contains no speaker metadata.

| Path | Language | Label | Duration (s) | AI probability |
|---|---|---:|---:|---:|
| `D:\SIH_AIML\M1_dataset\Tamil\AI\Tamil_AI_000064.wav` | Tamil | 1 | 0.139 | 0.7230 |

## Limitations and optimistic-metrics warning

These are validation-set results, and the decision threshold was selected on
that same validation set; therefore the metrics are optimistic and must not be
treated as an unbiased generalization estimate. The dataset has no confirmed
speaker metadata, sample durations are variable, and summary features are a
deliberately weak CPU baseline. Stop here at the baseline; no downstream model
was trained.
