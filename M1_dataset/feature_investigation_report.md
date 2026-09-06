# M1 feature investigation (frozen baseline-v2)

## Scope

- Artifact: `ml-service/model_artifacts/baseline-v2.joblib`
- Model version: `baseline-logistic-v2`
- Frozen threshold: `0.5396616505249373`
- Features version: `summary-v2`
- Validation manifest: `M1_dataset/ml_manifest_split.csv`
- Analysis set: untouched validation split only
- Action taken: read-only analysis only; model, threshold, manifests, preprocessing, and API were not modified

## Summary of the frozen feature vector

The shared summary-v2 feature vector has four dimensions:

1. `mean`
2. `rms`
3. `crossings`
4. `peak`

The frozen logistic-regression coefficients are:

- mean: `-2.6562`
- rms: `0.0295`
- crossings: `-0.0481`
- peak: `-0.7684`

This is a measured model property, not a causal claim.

## Measured observations

### 1) TP vs FN

Observed counts on the untouched validation set:

- TP count: 146
- FN count: 51

Probability summary:

- TP probability mean: `0.8161`
- FN probability mean: `0.3443`
- TP probability median: `0.8297`
- FN probability median: `0.3883`

Duration summary:

- TP duration mean: `6.30 s`
- FN duration mean: `7.22 s`
- TP duration median: `6.14 s`
- FN duration median: `7.24 s`

Feature means by group:

- TP mean feature values: `mean=-0.000419`, `rms=0.09335`, `crossings=0.06998`, `peak=0.5310`
- FN mean feature values: `mean=-0.000085`, `rms=0.09201`, `crossings=0.08003`, `peak=0.5551`

Observed pattern:

- FNs are not random errors; they cluster below the decision threshold, with mean probability well below the threshold and longer mean duration than TPs.
- The FN group has higher mean peak than the TP group, while mean is closer to zero for the FN group.

### 2) TN vs FP

Observed counts:

- TN count: 239
- FP count: 10

Probability summary:

- TN probability mean: `0.3009`
- FP probability mean: `0.7909`
- TN probability median: `0.3057`
- FP probability median: `0.7384`

Duration summary:

- TN duration mean: `6.76 s`
- FP duration mean: `5.65 s`
- TN duration median: `6.69 s`
- FP duration median: `5.92 s`

Feature means by group:

- TN mean feature values: `mean=-0.000076`, `rms=0.09954`, `crossings=0.08478`, `peak=0.6045`
- FP mean feature values: `mean=-0.000644`, `rms=0.07818`, `crossings=0.06540`, `peak=0.4544`

Observed pattern:

- FPs are high-probability REAL samples that cross the threshold. The probability separation is large, but the summary feature difference is not large enough to indicate a single dominant summary feature causing the FPs.
- The strongest observed signal is the probability magnitude, not the feature gap.

### 3) English vs Hindi vs Tamil

Validation counts by language:

- English: 191
- Hindi: 68
- Tamil: 187

Overall feature means by language:

- English: `mean=-0.000258`, `rms=0.15307`, `crossings=0.09357`, `peak=0.92452`
- Hindi: `mean=-0.000045`, `rms=0.02091`, `crossings=0.08378`, `peak=0.14171`
- Tamil: `mean=-0.000203`, `rms=0.06544`, `crossings=0.06229`, `peak=0.36707`

Observed language-level pattern:

- English samples have a much higher RMS and peak distribution than Hindi or Tamil in the validation set.
- Hindi is the weakest language on the current validation split, with 16 FNs out of 68 Hindi rows.
- Tamil contributes 10 FPs out of 187 Tamil rows.

### 4) Hindi FN patterns

Hindi FN observations:

- Count: 16
- Share of Hindi validation rows: `0.2353`
- Probability mean: `0.44295`
- Duration mean: `8.55 s`

Hindi FN feature means:

- `mean=-0.000035`
- `rms=0.01744`
- `crossings=0.08284`
- `peak=0.13873`

Hindi TP feature means:

- `mean=-0.000115`
- `rms=0.01962`
- `crossings=0.07455`
- `peak=0.11793`

Observed pattern:

- Hindi FNs have a slightly higher peak and slightly lower mean than Hindi TPs, but the summary-v2 separation remains limited.
- The strongest measured signal is the probability gap: these are below-threshold AI samples.

### 5) Tamil FP patterns

Tamil FP observations:

- Count: 10
- Share of Tamil validation rows: `0.0535`
- Probability mean: `0.7909`
- Duration mean: `5.65 s`

Tamil FP feature means:

- `mean=-0.000644`
- `rms=0.07818`
- `crossings=0.06540`
- `peak=0.45441`

Tamil TN feature means:

- `mean=-0.000055`
- `rms=0.08197`
- `crossings=0.06818`
- `peak=0.45498`

Observed pattern:

- Tamil FP and TN groups are numerically close in summary-v2 feature means, especially in RMS and peak.
- The measured separation is stronger in probability than in the four summary features themselves.

### 6) Probability and duration relationship

Measured overall probability summary on the validation split:

- overall min: `0.000456`
- overall max: `0.9999999`
- overall mean: `0.4963`
- overall median: `0.4185`

Group-wise probability summary:

- TN mean: `0.3009`
- FP mean: `0.7909`
- FN mean: `0.3443`
- TP mean: `0.8161`

Duration summary:

- FN mean: `7.22 s`
- TP mean: `6.30 s`
- FP mean: `5.65 s`
- TN mean: `6.76 s`

Observed pattern:

- FNs are generally lower-probability AI samples, while FPs are higher-probability REAL samples.
- Duration is not a clean separator; it varies by language and by error direction and does not show a single monotonic rule.

## Hypotheses (not claims)

1. The Hindi FN pattern may be related to lower probability separation in the summary-v2 feature space for Hindi AI samples, but the measured summary feature differences are small and do not prove a single cause.
2. The Tamil FP pattern may reflect threshold calibration rather than a strong shift in the summary-v2 features, because the TN and FP groups remain numerically close in RMS and peak.
3. English samples have markedly higher RMS and peak values in the validation set, but this is a hypothesis that should be tested under a separate train-only protocol before any model decision is made.
4. The probability margin around the threshold appears more informative than any single summary feature in the current model, but this is still a measured hypothesis rather than a causal conclusion.

## Stop condition

This analysis was read-only and did not modify the frozen model, threshold, manifests, preprocessing, or API contract. The task is complete.
