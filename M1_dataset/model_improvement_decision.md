# M1 model improvement decision analysis

## Decision

B. Do not proceed yet; collect/resolve the specified evidence first.

## Why this is the correct decision

The frozen baseline-v2 model is materially strong on the untouched validation split, but the evidence base is not yet sufficient to justify a controlled M1 improvement experiment under the stated rules.

### 1) Current baseline strengths

The frozen model remains the strongest measured M1 baseline in the repository:

- Accuracy: 0.8632
- Precision: 0.9359
- Recall: 0.7411
- F1: 0.8272
- ROC-AUC: 0.8786
- FPR: 0.0402
- FNR: 0.2589
- Confusion matrix: [[239, 10], [51, 146]]

This is a sound production MVP candidate for the current frozen M1 release, especially given the CPU-only target environment and the requirement to preserve the existing API contract.

### 2) Current baseline weaknesses

The error analysis shows the main remaining issues are concentrated and interpretable:

- Hindi: 16 false negatives out of 68 samples; FNR = 0.6154
- English: 26 false negatives out of 191 samples; FNR = 0.2921
- Tamil: 10 false positives out of 187 samples; FPR = 0.0952

This produces a clear pattern:

- the model is good at real-vs-AI separation for most of the dataset
- it misses many AI-generated Hindi samples
- it sometimes over-predicts AI on Tamil real samples

These are not random failures; they are structured and therefore plausible targets for a future controlled experiment. However, the analysis is still limited to one validation split, and the threshold was chosen on that same split.

### 3) Probability separation evidence

The error analysis summary shows that the model's probability distributions are separated but not fully clean:

- True positive median probability: 0.8297
- True negative median probability: 0.3057
- False negative median probability: 0.3883
- False positive median probability: 0.7384

This tells us the model is not failing entirely at random. Some incorrect predictions are near the decision boundary and some are confidently wrong, especially false positives in Tamil and false negatives in Hindi.

This is useful evidence for a future improvement experiment, but it is not enough by itself to justify a change because we still lack a proper held-out or nested evaluation plan and we do not yet know whether the problem is model miscalibration, class imbalance, language-specific shift, or audio-content mismatch.

### 4) Difficulty and uncertainty in the feature-level evidence

The repository contains `error_analysis_report.md` and `error_analysis_results.json`, which are usable and informative. However, the feature investigation artifact is not present in the current workspace:

- `M1_dataset/feature_investigation_report.md`: missing
- `M1_dataset/feature_investigation_results.json`: missing

Because that feature-level diagnosis is absent, we cannot make a high-confidence causal claim about which summary features are driving the Hindi false negatives or Tamil false positives. We should not proceed under the assumption that the root cause is understood.

### 5) ASVspoof OOD limitation

The ASVspoof OOD analysis is explicitly blocked by missing official label/key metadata. The local archive contains audio and a trial list, but not the required bonafide/spoof ground-truth labels. Therefore:

- no valid ASVspoof OOD performance claim can be made
- no external robustness claim can be made from ASVspoof in this workspace
- no claim about out-of-distribution generalization should be added to the improvement decision

This matters because a model-improvement decision should not be made on in-domain validation alone when OOD robustness is still unresolved.

### 6) CPU-only resource constraint

This project remains CPU-only. The available evidence and the target environment discourage jumping to large pretrained encoders or computationally expensive strategies without a clear, measured need.

This does not rule out a controlled experiment, but it does require the candidate strategy to remain CPU-feasible and to be evaluated fairly against the frozen baseline-v2 on the same untouched validation split.

## Candidate strategies and their status

| Candidate strategy | Expected benefit | Expected risk | Computational cost | Data requirements | Changes preprocessing? | Changes API? | Additional labeled data? | Fair evaluation vs baseline-v2? |
|---|---|---|---|---|---|---|---|---|
| Rebalance class weights / stronger cost-sensitive logistic model | Moderate gain on Hindi FNs and Tamil FPs if the issue is class boundary calibration | May worsen calibration or improve one language at the expense of the other | Low | Existing train split only | No | No | No | Yes, if evaluated on same untouched validation split and same fixed features |
| Language-aware calibration from train-only data | Helps Hindi/Tamil language-specific operating points | Risk of overfitting to validation or using language as a leakage vector if labels are misapplied | Low | Existing train split only, language labels already present | No | No | No | Yes, if implemented without using validation for threshold tuning |
| Feature engineering using a small set of derived waveform statistics | Could improve separation if current summary features are insufficient | Can increase noise or reduce interpretability; may shift threshold behavior | Low to moderate | Existing train split only | Possibly, if the same production feature pipeline is updated intentionally | No, if feature output stays compatible | No | Yes, if the same validation set is used only for final reporting |
| Small alternative shallow model (e.g., gradient boosting, linear SVM) on summary-v2 features | Potential improvement on difficult language-specific patterns | Higher complexity and possible instability; still bounded by current feature space | Low to moderate | Existing train split only | No | No | No | Yes, if hold-out rules are respected |
| Add a second-stage rule based on language or probability calibration | Could improve Hindi recall or Tamil FPR specifically | Hard to justify without a separate tuning split; risk of overfitting language patterns | Low | Existing train split and language labels | No | No | No | Yes, only if language-specific rules are derived from train only and validated on untouched validation |
| Large pretrained encoder (Wav2Vec2) | Potentially higher raw detection quality | High cost, strong CPU mismatch, training risk, operational complexity, and long evaluation cycle | Very high | Requires additional labeled data and likely GPU/cloud compute | Yes, major | Likely yes if input contract changes | Usually yes | Not fair or realistic under current constraints |
| ASVspoof-based OOD evaluation with official labels | Could improve robustness understanding | Not possible without official label files; current dataset is blocked | Moderate | Requires official external dataset and label mapping | No | No | Yes, external dataset needed | Only if official labels are provided and kept OOD-separated |

## Most realistic next step if a controlled experiment is allowed

The most defensible near-term strategy is a small, train-only experiment on the current summary-v2 features without changing preprocessing or API:

1. Compare a small set of shallow classifiers on the same train split using the same summary-v2 feature vector.
2. Keep the same frozen validation split untouched for final comparison.
3. Do not tune threshold on validation; if thresholding is needed, select it from a nested train-only split or from the training fold only.
4. Report both calibration and language-specific metrics.
5. Use the decision to proceed only if the improvement is clearly above the frozen baseline-v2 and not just a marginal change in one language while worsening another.

This is the type of controlled experiment that could be justified, but it is not currently approved and not yet supported by the missing OOD evidence.

## Evidence gaps that must be closed before any improvement experiment

The following evidence is still missing or insufficient:

1. A direct feature-investigation report explaining why Hindi false negatives and Tamil false positives occur.
2. A clear, train-only calibration or model-selection protocol that does not leak validation information.
3. A valid ASVspoof OOD evaluation path with official labels, if external robustness is required.
4. A decision about whether the goal is overall balance, Hindi recall, or Tamil FPR reduction.
5. A measured CPU feasibility check for any candidate model beyond the current baseline.

Without these, the project would be making improvement decisions on incomplete evidence.

## Final conclusion

B. Do not proceed yet; collect/resolve the specified evidence first.

Rationale:

- The frozen baseline-v2 is already a strong CPU baseline and is a valid M1 production candidate.
- The remaining weaknesses are real but localized and not yet fully explained.
- The feature-level investigation is incomplete because the key report files are missing.
- The ASVspoof OOD evaluation is blocked by missing official labels.
- The validation split is already being used for threshold selection, which makes any unprotected improvement experiment risky without an additional nested tuning protocol.

The prudent next step is to resolve the missing evidence and define a strict train-only, validation-safe improvement protocol before changing the frozen M1 model.
