# M1 baseline-v2 error analysis

## Scope

- Artifact: `D:\SIH_AIML\ml-service\model_artifacts\baseline-v2.joblib`
- Model version: `baseline-logistic-v2`
- Features version: `summary-v2`
- Frozen threshold (unchanged): `0.5396616505249373`
- Manifest: `D:\SIH_AIML\M1_dataset\ml_manifest_split.csv`
- Split scored: **validation only** (train rows were not used to fit or retune).
- The joblib artifact, manifests, threshold, and preprocessing code were not modified.
- ASVspoof / OOD rows were not read.

## Overall validation metrics (frozen threshold)

- N = 446
- Accuracy = 0.8632
- Precision = 0.9359
- Recall = 0.7411
- F1 = 0.8272
- ROC-AUC = 0.8786
- FPR = 0.0402
- FNR = 0.2589
- Confusion matrix [[TN, FP], [FN, TP]] = `[[239, 10], [51, 146]]`
- False positives: **10**
- False negatives: **51**

## FP/FN counts and error rate by language

| Language | N | Errors | Error rate | FP | FN | FP/N | FN/N |
|---|---:|---:|---:|---:|---:|---:|---:|
| English | 191 | 26 | 0.1361 | 0 | 26 | 0.0000 | 0.1361 |
| Hindi | 68 | 16 | 0.2353 | 0 | 16 | 0.0000 | 0.2353 |
| Tamil | 187 | 19 | 0.1016 | 10 | 9 | 0.0535 | 0.0481 |

Per-language classification metrics at the frozen threshold:

| Language | N | Accuracy | Precision | Recall | F1 | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|
| English | 191 | 0.8639 | 1.0000 | 0.7079 | 0.8289 | 0.0000 | 0.2921 |
| Hindi | 68 | 0.7647 | 1.0000 | 0.3846 | 0.5556 | 0.0000 | 0.6154 |
| Tamil | 187 | 0.8984 | 0.8795 | 0.8902 | 0.8848 | 0.0952 | 0.1098 |

## Error rate by audio duration bucket

Duration is source WAV duration (frames / sample rate), not the 32,000-sample feature cap.

| Bucket | N | Errors | Error rate | FP | FN |
|---|---:|---:|---:|---:|---:|
| <1.0s | 1 | 0 | 0.0000 | 0 | 0 |
| 1.0-2.0s | 0 | 0 | 0.0000 | 0 | 0 |
| 2.0-5.0s | 130 | 12 | 0.0923 | 4 | 8 |
| 5.0-10.0s | 272 | 45 | 0.1654 | 6 | 39 |
| >=10.0s | 43 | 4 | 0.0930 | 0 | 4 |

Duration-bucket error rates by language:

| Language | Bucket | N | Errors | Error rate | FP | FN |
|---|---|---:|---:|---:|---:|---:|
| English | 2.0-5.0s | 32 | 6 | 0.1875 | 0 | 6 |
| English | 5.0-10.0s | 145 | 19 | 0.1310 | 0 | 19 |
| English | >=10.0s | 14 | 1 | 0.0714 | 0 | 1 |
| Hindi | 2.0-5.0s | 1 | 0 | 0.0000 | 0 | 0 |
| Hindi | 5.0-10.0s | 49 | 13 | 0.2653 | 0 | 13 |
| Hindi | >=10.0s | 18 | 3 | 0.1667 | 0 | 3 |
| Tamil | <1.0s | 1 | 0 | 0.0000 | 0 | 0 |
| Tamil | 2.0-5.0s | 97 | 6 | 0.0619 | 4 | 2 |
| Tamil | 5.0-10.0s | 78 | 13 | 0.1667 | 6 | 7 |
| Tamil | >=10.0s | 11 | 0 | 0.0000 | 0 | 0 |

## Probability distribution: correct vs incorrect

| Group | N | min | p05 | median | mean | p95 | max | stdev |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| correct | 385 | 0.0005 | 0.1305 | 0.4185 | 0.4963 | 0.9616 | 1.0000 | 0.2794 |
| incorrect | 61 | 0.0328 | 0.0801 | 0.4130 | 0.4175 | 0.9405 | 1.0000 | 0.2162 |
| true_negative | 239 | 0.0005 | 0.1165 | 0.3057 | 0.3009 | 0.4833 | 0.5155 | 0.1226 |
| true_positive | 146 | 0.5397 | 0.5936 | 0.8297 | 0.8161 | 0.9869 | 1.0000 | 0.1286 |
| false_negative | 51 | 0.0328 | 0.0682 | 0.3883 | 0.3443 | 0.5004 | 0.5055 | 0.1336 |
| false_positive | 10 | 0.5507 | 0.5823 | 0.7384 | 0.7909 | 1.0000 | 1.0000 | 0.1652 |

Frozen threshold = `0.5396616505249373`. False negatives are AI-generated rows with probability below that value; false positives are real rows at or above it.

## Unusually short and long samples

- Duration summary: min `0.139` s, median `6.577` s, p95 `10.734` s, max `12.538` s.
- Short samples (< 1.0 s): **1**.
- Long samples (>= 10.0 s): **43**.

### Short samples (< 1.0 s)

| Sample ID | Language | True | Predicted | Probability | Duration (s) | Error type |
|---|---|---|---|---:|---:|---|
| `Tamil_AI_000064` | Tamil | AI_GENERATED | AI_GENERATED | 0.9916 | 0.139 | true_positive |

### Long samples (>= 10.0 s)

| Sample ID | Language | True | Predicted | Probability | Duration (s) | Error type |
|---|---|---|---|---:|---:|---|
| `Tamil_REAL_000156` | Tamil | REAL | REAL | 0.2252 | 12.538 | true_negative |
| `Hindi_REAL_000169` | Hindi | REAL | REAL | 0.4749 | 12.405 | true_negative |
| `English_REAL_000338` | English | REAL | REAL | 0.2262 | 11.930 | true_negative |
| `English_REAL_000262` | English | REAL | REAL | 0.1457 | 11.814 | true_negative |
| `English_REAL_000366` | English | REAL | REAL | 0.1887 | 11.540 | true_negative |
| `Tamil_REAL_000376` | Tamil | REAL | REAL | 0.0779 | 11.413 | true_negative |
| `Hindi_REAL_000138` | Hindi | REAL | REAL | 0.3986 | 11.400 | true_negative |
| `Hindi_REAL_000093` | Hindi | REAL | REAL | 0.3790 | 11.285 | true_negative |
| `English_AI_000194` | English | AI_GENERATED | AI_GENERATED | 0.9330 | 11.250 | true_positive |
| `Hindi_REAL_000134` | Hindi | REAL | REAL | 0.4458 | 11.243 | true_negative |
| `English_AI_000419` | English | AI_GENERATED | AI_GENERATED | 0.6016 | 11.204 | true_positive |
| `Tamil_AI_000297` | Tamil | AI_GENERATED | AI_GENERATED | 0.9617 | 11.180 | true_positive |
| `Tamil_REAL_000351` | Tamil | REAL | REAL | 0.4085 | 11.117 | true_negative |
| `English_AI_000220` | English | AI_GENERATED | AI_GENERATED | 0.5657 | 11.099 | true_positive |
| `Hindi_REAL_000030` | Hindi | REAL | REAL | 0.4322 | 11.019 | true_negative |
| `Hindi_AI_000063` | Hindi | AI_GENERATED | REAL | 0.3604 | 10.995 | false_negative |
| `Tamil_REAL_000361` | Tamil | REAL | REAL | 0.2415 | 10.976 | true_negative |
| `English_AI_000422` | English | AI_GENERATED | AI_GENERATED | 0.7580 | 10.925 | true_positive |
| `Hindi_REAL_000157` | Hindi | REAL | REAL | 0.4581 | 10.912 | true_negative |
| `Hindi_AI_000020` | Hindi | AI_GENERATED | REAL | 0.4202 | 10.855 | false_negative |
| `Tamil_AI_000252` | Tamil | AI_GENERATED | AI_GENERATED | 0.8403 | 10.820 | true_positive |
| `Hindi_REAL_000155` | Hindi | REAL | REAL | 0.4131 | 10.820 | true_negative |
| `Tamil_AI_000164` | Tamil | AI_GENERATED | AI_GENERATED | 0.7946 | 10.739 | true_positive |
| `Tamil_REAL_000223` | Tamil | REAL | REAL | 0.4972 | 10.718 | true_negative |
| `English_REAL_000242` | English | REAL | REAL | 0.1421 | 10.650 | true_negative |
| `Tamil_AI_000358` | Tamil | AI_GENERATED | AI_GENERATED | 0.7960 | 10.507 | true_positive |
| `English_AI_000082` | English | AI_GENERATED | AI_GENERATED | 0.9243 | 10.484 | true_positive |
| `Hindi_REAL_000037` | Hindi | REAL | REAL | 0.4695 | 10.453 | true_negative |
| `Tamil_AI_000345` | Tamil | AI_GENERATED | AI_GENERATED | 0.9786 | 10.403 | true_positive |
| `Tamil_AI_000366` | Tamil | AI_GENERATED | AI_GENERATED | 0.9348 | 10.356 | true_positive |
| `Hindi_AI_000012` | Hindi | AI_GENERATED | REAL | 0.5041 | 10.344 | false_negative |
| `English_REAL_000073` | English | REAL | REAL | 0.1913 | 10.310 | true_negative |
| `Hindi_REAL_000150` | Hindi | REAL | REAL | 0.3985 | 10.293 | true_negative |
| `English_REAL_000350` | English | REAL | REAL | 0.2588 | 10.250 | true_negative |
| `Hindi_REAL_000176` | Hindi | REAL | REAL | 0.4505 | 10.200 | true_negative |
| `English_AI_000232` | English | AI_GENERATED | AI_GENERATED | 0.9800 | 10.136 | true_positive |
| `Hindi_AI_000004` | Hindi | AI_GENERATED | AI_GENERATED | 0.5553 | 10.136 | true_positive |
| `Hindi_REAL_000175` | Hindi | REAL | REAL | 0.4039 | 10.112 | true_negative |
| `Hindi_REAL_000017` | Hindi | REAL | REAL | 0.4299 | 10.100 | true_negative |
| `English_REAL_000474` | English | REAL | REAL | 0.1538 | 10.080 | true_negative |
| `Hindi_REAL_000173` | Hindi | REAL | REAL | 0.3829 | 10.077 | true_negative |
| `English_AI_000282` | English | AI_GENERATED | REAL | 0.4274 | 10.019 | false_negative |
| `Hindi_REAL_000099` | Hindi | REAL | REAL | 0.4328 | 10.005 | true_negative |

## Preprocessing and audio-quality measurements

These are header and shared-preprocessing measurements, not causal claims.

- Source sample rates (Hz): `[44100]`
- Channels: `[1]`
- Sample width (bytes): `[2]`
- Features version on scored rows: `['summary-v2']`
- Rows truncated to the 32,000-sample feature cap: 445 (errors 61, error rate 0.1371)
- Rows not truncated: 1 (errors 0, error rate 0.0000)
- Processed sample count: min 2229.0, median 32000.0, max 32000.0
- Peak feature: min 0.0112, median 0.4879, max 0.9992
- RMS feature: min 0.0006, median 0.0909, max 0.2283

## Feature summaries associated with errors

Values are the four `summary-v2` features. Differences are observed means only.

| Feature | Correct mean | Incorrect mean | Incorrect − correct |
|---|---:|---:|---:|
| peak | 0.5766 | 0.5386 | -0.0381 |
| rms | 0.0972 | 0.0897 | -0.0075 |
| zero_crossing_rate | 0.0792 | 0.0776 | -0.0015 |
| mean | -0.0002 | -0.0002 | 0.0000 |

Class-conditional feature means:

| Group | N | mean | RMS | ZCR | peak |
|---|---:|---:|---:|---:|---:|
| true_negative | 239 | -0.0001 | 0.0995 | 0.0848 | 0.6045 |
| true_positive | 146 | -0.0004 | 0.0933 | 0.0700 | 0.5310 |
| false_negative | 51 | -0.0001 | 0.0920 | 0.0800 | 0.5551 |
| false_positive | 10 | -0.0006 | 0.0782 | 0.0654 | 0.4544 |
| correct | 385 | -0.0002 | 0.0972 | 0.0792 | 0.5766 |
| incorrect | 61 | -0.0002 | 0.0897 | 0.0776 | 0.5386 |

## Hindi focus

- Hindi validation N = 68
- Hindi errors = 16 (error rate 0.2353)
- Hindi FP = 0
- Hindi FN = 16
- Hindi AI-generated N = 26; Hindi REAL N = 42
- Hindi AI recall at frozen threshold = 0.3846
- Hindi AI FN probability: mean 0.4430, median 0.4469, max 0.5055
- Hindi AI TP probability: mean 0.6102, median 0.6042, min 0.5403

Hindi AI-generated feature means (FN vs TP):

| Group | N | mean | RMS | ZCR | peak |
|---|---:|---:|---:|---:|---:|
| Hindi false_negative | 16 | -0.0000 | 0.0174 | 0.0828 | 0.1387 |
| Hindi true_positive | 10 | -0.0001 | 0.0196 | 0.0746 | 0.1179 |

Hindi vs other languages, AI-generated rows only (feature means):

| Language | AI N | AI error rate (FN/N_AI) | mean | RMS | ZCR | peak |
|---|---:|---:|---:|---:|---:|---:|
| English | 89 | 0.2921 | -0.0004 | 0.1593 | 0.0866 | 0.9165 |
| Hindi | 26 | 0.6154 | -0.0001 | 0.0183 | 0.0797 | 0.1307 |
| Tamil | 82 | 0.1098 | -0.0003 | 0.0447 | 0.0551 | 0.2546 |

### Hindi false negatives

| Sample ID | Language | True | Predicted | Probability | Duration (s) | mean | RMS | ZCR | peak | Truncated |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| `Hindi_AI_000012` | Hindi | AI_GENERATED | REAL | 0.5041 | 10.344 | -0.0001 | 0.0227 | 0.0903 | 0.1718 | yes |
| `Hindi_AI_000020` | Hindi | AI_GENERATED | REAL | 0.4202 | 10.855 | -0.0000 | 0.0219 | 0.0693 | 0.1248 | yes |
| `Hindi_AI_000028` | Hindi | AI_GENERATED | REAL | 0.3087 | 7.976 | 0.0001 | 0.0006 | 0.0510 | 0.0112 | yes |
| `Hindi_AI_000033` | Hindi | AI_GENERATED | REAL | 0.4433 | 9.857 | -0.0000 | 0.0146 | 0.0782 | 0.1193 | yes |
| `Hindi_AI_000040` | Hindi | AI_GENERATED | REAL | 0.4676 | 9.276 | -0.0001 | 0.0235 | 0.0674 | 0.2354 | yes |
| `Hindi_AI_000063` | Hindi | AI_GENERATED | REAL | 0.3604 | 10.995 | -0.0000 | 0.0242 | 0.1539 | 0.1487 | yes |
| `Hindi_AI_000076` | Hindi | AI_GENERATED | REAL | 0.5055 | 8.719 | -0.0001 | 0.0134 | 0.0729 | 0.1224 | yes |
| `Hindi_AI_000081` | Hindi | AI_GENERATED | REAL | 0.4572 | 8.893 | -0.0001 | 0.0170 | 0.0811 | 0.1893 | yes |
| `Hindi_AI_000082` | Hindi | AI_GENERATED | REAL | 0.4506 | 6.293 | -0.0000 | 0.0205 | 0.0755 | 0.1317 | yes |
| `Hindi_AI_000083` | Hindi | AI_GENERATED | REAL | 0.4130 | 9.706 | -0.0000 | 0.0145 | 0.0423 | 0.2118 | yes |
| `Hindi_AI_000087` | Hindi | AI_GENERATED | REAL | 0.4367 | 5.236 | -0.0000 | 0.0177 | 0.0617 | 0.1543 | yes |
| `Hindi_AI_000096` | Hindi | AI_GENERATED | REAL | 0.4546 | 9.985 | -0.0000 | 0.0139 | 0.1160 | 0.1251 | yes |
| `Hindi_AI_000116` | Hindi | AI_GENERATED | REAL | 0.4976 | 7.616 | -0.0000 | 0.0127 | 0.1260 | 0.0543 | yes |
| `Hindi_AI_000134` | Hindi | AI_GENERATED | REAL | 0.4939 | 6.281 | -0.0001 | 0.0222 | 0.1039 | 0.1639 | yes |
| `Hindi_AI_000163` | Hindi | AI_GENERATED | REAL | 0.4333 | 7.837 | -0.0000 | 0.0184 | 0.0723 | 0.1232 | yes |
| `Hindi_AI_000178` | Hindi | AI_GENERATED | REAL | 0.4406 | 6.989 | -0.0000 | 0.0212 | 0.0635 | 0.1325 | yes |

### Hindi false positives

| Sample ID | Language | True | Predicted | Probability | Duration (s) | mean | RMS | ZCR | peak | Truncated |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| _(none)_ |  |  |  |  |  |  |  |  |  |  |

## All false negatives

| Sample ID | Language | True | Predicted | Probability | Duration (s) | mean | RMS | ZCR | peak | Truncated |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| `English_AI_000017` | English | AI_GENERATED | REAL | 0.2695 | 6.989 | -0.0002 | 0.1718 | 0.1145 | 0.9695 | yes |
| `English_AI_000042` | English | AI_GENERATED | REAL | 0.3746 | 2.508 | -0.0002 | 0.1078 | 0.1039 | 0.8121 | yes |
| `English_AI_000084` | English | AI_GENERATED | REAL | 0.4738 | 6.246 | -0.0003 | 0.1974 | 0.0744 | 0.9658 | yes |
| `English_AI_000086` | English | AI_GENERATED | REAL | 0.3989 | 9.973 | -0.0003 | 0.1390 | 0.1002 | 0.9660 | yes |
| `English_AI_000089` | English | AI_GENERATED | REAL | 0.2675 | 6.026 | -0.0002 | 0.1318 | 0.1022 | 0.9897 | yes |
| `English_AI_000114` | English | AI_GENERATED | REAL | 0.0563 | 6.211 | 0.0001 | 0.1651 | 0.0831 | 0.9791 | yes |
| `English_AI_000129` | English | AI_GENERATED | REAL | 0.1751 | 4.957 | -0.0001 | 0.1566 | 0.0708 | 0.9501 | yes |
| `English_AI_000140` | English | AI_GENERATED | REAL | 0.1961 | 7.361 | -0.0001 | 0.1650 | 0.0609 | 0.9949 | yes |
| `English_AI_000211` | English | AI_GENERATED | REAL | 0.3822 | 4.946 | -0.0002 | 0.1604 | 0.0583 | 0.9897 | yes |
| `English_AI_000218` | English | AI_GENERATED | REAL | 0.4736 | 7.825 | -0.0003 | 0.1575 | 0.0850 | 0.9739 | yes |
| `English_AI_000273` | English | AI_GENERATED | REAL | 0.3987 | 9.776 | -0.0003 | 0.1491 | 0.0901 | 0.9943 | yes |
| `English_AI_000282` | English | AI_GENERATED | REAL | 0.4274 | 10.019 | -0.0002 | 0.1211 | 0.0776 | 0.8622 | yes |
| `English_AI_000296` | English | AI_GENERATED | REAL | 0.0335 | 7.964 | 0.0002 | 0.1489 | 0.0657 | 0.6738 | yes |
| `English_AI_000319` | English | AI_GENERATED | REAL | 0.1753 | 8.824 | -0.0001 | 0.1411 | 0.0987 | 0.9683 | yes |
| `English_AI_000353` | English | AI_GENERATED | REAL | 0.2797 | 4.853 | -0.0002 | 0.1962 | 0.0803 | 0.9949 | yes |
| `English_AI_000354` | English | AI_GENERATED | REAL | 0.1938 | 4.865 | -0.0001 | 0.1552 | 0.1363 | 0.9545 | yes |
| `English_AI_000367` | English | AI_GENERATED | REAL | 0.0328 | 2.786 | 0.0001 | 0.1928 | 0.0596 | 0.9614 | yes |
| `English_AI_000380` | English | AI_GENERATED | REAL | 0.4050 | 6.676 | -0.0002 | 0.1643 | 0.0606 | 0.8280 | yes |
| `English_AI_000427` | English | AI_GENERATED | REAL | 0.2320 | 9.276 | -0.0001 | 0.1544 | 0.0755 | 0.9314 | yes |
| `English_AI_000444` | English | AI_GENERATED | REAL | 0.1879 | 8.173 | -0.0001 | 0.1859 | 0.0978 | 0.9804 | yes |
| `English_AI_000445` | English | AI_GENERATED | REAL | 0.3720 | 6.792 | -0.0002 | 0.1487 | 0.1335 | 0.8673 | yes |
| `English_AI_000451` | English | AI_GENERATED | REAL | 0.4679 | 9.485 | -0.0003 | 0.1502 | 0.1046 | 0.9666 | yes |
| `English_AI_000452` | English | AI_GENERATED | REAL | 0.2471 | 5.341 | -0.0002 | 0.1809 | 0.1143 | 0.9832 | yes |
| `English_AI_000460` | English | AI_GENERATED | REAL | 0.2514 | 7.361 | -0.0002 | 0.1609 | 0.0877 | 0.9918 | yes |
| `English_AI_000463` | English | AI_GENERATED | REAL | 0.1431 | 6.502 | -0.0001 | 0.2283 | 0.0683 | 0.9992 | yes |
| `English_AI_000493` | English | AI_GENERATED | REAL | 0.3609 | 5.596 | -0.0002 | 0.1592 | 0.1025 | 0.9862 | yes |
| `Hindi_AI_000012` | Hindi | AI_GENERATED | REAL | 0.5041 | 10.344 | -0.0001 | 0.0227 | 0.0903 | 0.1718 | yes |
| `Hindi_AI_000020` | Hindi | AI_GENERATED | REAL | 0.4202 | 10.855 | -0.0000 | 0.0219 | 0.0693 | 0.1248 | yes |
| `Hindi_AI_000028` | Hindi | AI_GENERATED | REAL | 0.3087 | 7.976 | 0.0001 | 0.0006 | 0.0510 | 0.0112 | yes |
| `Hindi_AI_000033` | Hindi | AI_GENERATED | REAL | 0.4433 | 9.857 | -0.0000 | 0.0146 | 0.0782 | 0.1193 | yes |
| `Hindi_AI_000040` | Hindi | AI_GENERATED | REAL | 0.4676 | 9.276 | -0.0001 | 0.0235 | 0.0674 | 0.2354 | yes |
| `Hindi_AI_000063` | Hindi | AI_GENERATED | REAL | 0.3604 | 10.995 | -0.0000 | 0.0242 | 0.1539 | 0.1487 | yes |
| `Hindi_AI_000076` | Hindi | AI_GENERATED | REAL | 0.5055 | 8.719 | -0.0001 | 0.0134 | 0.0729 | 0.1224 | yes |
| `Hindi_AI_000081` | Hindi | AI_GENERATED | REAL | 0.4572 | 8.893 | -0.0001 | 0.0170 | 0.0811 | 0.1893 | yes |
| `Hindi_AI_000082` | Hindi | AI_GENERATED | REAL | 0.4506 | 6.293 | -0.0000 | 0.0205 | 0.0755 | 0.1317 | yes |
| `Hindi_AI_000083` | Hindi | AI_GENERATED | REAL | 0.4130 | 9.706 | -0.0000 | 0.0145 | 0.0423 | 0.2118 | yes |
| `Hindi_AI_000087` | Hindi | AI_GENERATED | REAL | 0.4367 | 5.236 | -0.0000 | 0.0177 | 0.0617 | 0.1543 | yes |
| `Hindi_AI_000096` | Hindi | AI_GENERATED | REAL | 0.4546 | 9.985 | -0.0000 | 0.0139 | 0.1160 | 0.1251 | yes |
| `Hindi_AI_000116` | Hindi | AI_GENERATED | REAL | 0.4976 | 7.616 | -0.0000 | 0.0127 | 0.1260 | 0.0543 | yes |
| `Hindi_AI_000134` | Hindi | AI_GENERATED | REAL | 0.4939 | 6.281 | -0.0001 | 0.0222 | 0.1039 | 0.1639 | yes |
| `Hindi_AI_000163` | Hindi | AI_GENERATED | REAL | 0.4333 | 7.837 | -0.0000 | 0.0184 | 0.0723 | 0.1232 | yes |
| `Hindi_AI_000178` | Hindi | AI_GENERATED | REAL | 0.4406 | 6.989 | -0.0000 | 0.0212 | 0.0635 | 0.1325 | yes |
| `Tamil_AI_000002` | Tamil | AI_GENERATED | REAL | 0.3703 | 3.100 | -0.0000 | 0.0439 | 0.0842 | 0.2833 | yes |
| `Tamil_AI_000147` | Tamil | AI_GENERATED | REAL | 0.1948 | 3.692 | 0.0001 | 0.0216 | 0.0308 | 0.1507 | yes |
| `Tamil_AI_000172` | Tamil | AI_GENERATED | REAL | 0.4761 | 6.745 | -0.0000 | 0.0134 | 0.0339 | 0.0924 | yes |
| `Tamil_AI_000184` | Tamil | AI_GENERATED | REAL | 0.4654 | 5.538 | -0.0000 | 0.0203 | 0.0310 | 0.1186 | yes |
| `Tamil_AI_000201` | Tamil | AI_GENERATED | REAL | 0.3883 | 5.550 | -0.0000 | 0.0353 | 0.0578 | 0.2087 | yes |
| `Tamil_AI_000215` | Tamil | AI_GENERATED | REAL | 0.3164 | 7.419 | 0.0001 | 0.0192 | 0.0277 | 0.1207 | yes |
| `Tamil_AI_000312` | Tamil | AI_GENERATED | REAL | 0.5032 | 7.245 | -0.0001 | 0.0223 | 0.0564 | 0.2127 | yes |
| `Tamil_AI_000319` | Tamil | AI_GENERATED | REAL | 0.0801 | 5.143 | 0.0002 | 0.0262 | 0.0568 | 0.2380 | yes |
| `Tamil_AI_000324` | Tamil | AI_GENERATED | REAL | 0.4032 | 9.787 | -0.0000 | 0.0217 | 0.0710 | 0.1304 | yes |

## All false positives

| Sample ID | Language | True | Predicted | Probability | Duration (s) | mean | RMS | ZCR | peak | Truncated |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| `Tamil_REAL_000063` | Tamil | REAL | AI_GENERATED | 0.6209 | 2.531 | -0.0002 | 0.1069 | 0.0535 | 0.4920 | yes |
| `Tamil_REAL_000312` | Tamil | REAL | AI_GENERATED | 1.0000 | 6.200 | -0.0016 | 0.0663 | 0.0437 | 0.3458 | yes |
| `Tamil_REAL_000316` | Tamil | REAL | AI_GENERATED | 0.6991 | 6.906 | -0.0003 | 0.0632 | 0.0567 | 0.4352 | yes |
| `Tamil_REAL_000317` | Tamil | REAL | AI_GENERATED | 0.9839 | 9.800 | -0.0007 | 0.0732 | 0.0729 | 0.4719 | yes |
| `Tamil_REAL_000321` | Tamil | REAL | AI_GENERATED | 0.9405 | 8.422 | -0.0005 | 0.0705 | 0.0627 | 0.3918 | yes |
| `Tamil_REAL_000345` | Tamil | REAL | AI_GENERATED | 0.7778 | 5.643 | -0.0003 | 0.0564 | 0.0712 | 0.4909 | yes |
| `Tamil_REAL_000358` | Tamil | REAL | AI_GENERATED | 1.0000 | 6.972 | -0.0022 | 0.0659 | 0.0590 | 0.4904 | yes |
| `Tamil_REAL_000427` | Tamil | REAL | AI_GENERATED | 0.6823 | 2.254 | -0.0003 | 0.1014 | 0.0648 | 0.4965 | yes |
| `Tamil_REAL_000459` | Tamil | REAL | AI_GENERATED | 0.6536 | 4.523 | -0.0002 | 0.0977 | 0.0873 | 0.4900 | yes |
| `Tamil_REAL_000475` | Tamil | REAL | AI_GENERATED | 0.5507 | 3.240 | -0.0002 | 0.0801 | 0.0823 | 0.4396 | yes |

## English / Hindi / Tamil comparison notes (measured only)

- Validation error rate is highest for Hindi (0.2353) and lowest for Tamil (0.1016).
- All measured false positives are in: Tamil.
- Hindi false-positive count is 0; Hindi errors are all false negatives.
- AI-generated miss rate (FN / AI N) is English 0.2921, Hindi 0.6154, Tamil 0.1098.
- Error rate among feature-capped rows is 0.1371 (445 rows) versus 0.0000 (1 rows) among uncapped rows.

## Limitations

- Validation was also used earlier to select the frozen threshold, so these error counts are not an unbiased generalization estimate.
- Feature-mean differences are descriptive; they are not a causal attribution.
- `speaker_id` values remain unconfirmed sample/corpus keys.
