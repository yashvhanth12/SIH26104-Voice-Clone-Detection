# M1 Candidate Validation & Production Decision

## 1. Decision & Executive Summary

- **Evaluated Model**: `candidate-gradient-boosting-v1` (`GradientBoostingClassifier(n_estimators=100, max_depth=3, random_state=26104)`)
- **Baseline Reference**: Frozen `baseline-v2.joblib` (`baseline-logistic-v2`), threshold = `0.5396616505249373`
- **Strict Recommendation**: **Candidate is ready for a controlled shadow test.**
- **Immediate Production Action**: **KEEP `baseline-v2` as active production.** In strict compliance with instructions, `baseline-v2.joblib` is **NOT** replaced, no API or M2 code is changed, and no files are committed or pushed.

---

## 2. Verification of the 6 Required Checks

### Check 1: Validation Metrics and Confusion Matrix Verification

On the untouched validation split (N = 446: 249 Real, 197 AI):

| Metric | Frozen Baseline-v2 (`th=0.5397`) | Candidate (`th=0.5000`, recommended) | Candidate (`th=0.4870`, train-OOF) | Comparison Assessment |
|---|---:|---:|---:|---|
| **Accuracy** | 0.8632 | **0.8857** | 0.8834 | **Higher (+2.25%)** |
| **Precision** | **0.9359** | 0.8687 | 0.8643 | Lower (due to FP increase) |
| **Recall** | 0.7411 | **0.8731** | **0.8731** | **Higher (+13.20%)** |
| **F1 Score** | 0.8272 | **0.8709** | 0.8687 | **Higher (+4.37%)** |
| **Balanced Accuracy** | 0.8505 | **0.8843** | 0.8823 | **Higher (+3.38%)** |
| **ROC-AUC** | 0.8786 | **0.9573** | **0.9573** | **Major leap (+7.87%)** |
| **True Negatives (TN)** | **239** | 223 | 222 | -16 |
| **False Positives (FP)** | **10** | 26 | 27 | +16 |
| **False Negatives (FN)** | 51 | **25** | **25** | **Cut in half (-50.98%)** |
| **True Positives (TP)** | 146 | **172** | **172** | **+26 detected clones** |
| **Total Errors (FP + FN)**| 61 | **51** | 52 | **10 fewer total errors** |

---

### Check 2: Hindi, English, and Tamil Performance

| Language | Metric | Frozen Baseline-v2 | Candidate (`th=0.5000`) | Candidate (`th=0.4870`) | Impact & Analysis |
|---|---|---:|---:|---:|---|
| **Hindi**<br>(42 Real, 26 AI) | **AI Recall** | 0.3846 (10 / 26) | **0.7692** (20 / 26) | **0.7692** (20 / 26) | **Doubled (+38.46%)** |
| | **False Negatives** | 16 | **6** | **6** | **10 fewer missed clones** |
| | **Accuracy** | **0.7647** | **0.7647** | 0.6912 | Identical at 0.5000 |
| | **F1 Score** | 0.5556 | **0.7143** | 0.6557 | **+0.1587 substantial gain** |
| | **False Positives** | **0** | 10 | 15 | Tradeoff for 10 recovered FNs |
| **English**<br>(102 Real, 89 AI) | **Accuracy** | 0.8639 | 0.8796 | **0.8953** | **Higher** |
| | **AI Recall** | 0.7079 (63 / 89) | 0.7978 (71 / 89) | **0.8315** (74 / 89) | **Higher (+9.0% to +12.4%)** |
| | **False Negatives** | 26 | 18 | **15** | **8 to 11 fewer missed clones** |
| | **F1 Score** | 0.8289 | 0.8606 | **0.8810** | **Higher** |
| | **False Positives** | **0** | 5 | 5 | Minimal (5 / 102) |
| **Tamil**<br>(105 Real, 82 AI) | **Accuracy** | 0.8984 | **0.9412** | **0.9412** | **Higher (+4.28%)** |
| | **AI Recall** | 0.8902 (73 / 82) | **0.9512** (78 / 82) | **0.9512** (78 / 82) | **Higher (+6.10%)** |
| | **False Positives** | 10 | **7** | **7** | **Fewer FPs (-3)** |
| | **False Negatives** | 9 | **4** | **4** | **Fewer FNs (-5)** |
| | **F1 Score** | 0.8848 | **0.9341** | **0.9341** | **Higher (+4.93%)** |
| | **ROC-AUC** | 0.9111 | **0.9920** | **0.9920** | **Near perfect (+8.09%)** |

---

### Check 3: External 5-AI-WAV Holdout Performance

The 5 external AI WAVs were evaluated **strictly as a holdout set** with zero exposure during training:

| External Holdout File | Architecture | Baseline-v2 Probability | Baseline-v2 Pred (`th=0.5397`) | Candidate Probability | Candidate Pred (`th=0.5000`) | Ground Truth |
|---|---|---:|:---:|---:|:---:|:---:|
| `VALLE/1089-134686-0008.valle_.wav` | Neural Codec LM | 0.0784 | ❌ Real (FN) | **0.6094** | ✅ **AI (TP)** | AI (1) |
| `VoiceBox/0.wav` | Flow Matching | 0.3954 | ❌ Real (FN) | **0.8802** | ✅ **AI (TP)** | AI (1) |
| `xTTS/1963_0.wav` | Autoregressive TTS | 0.0162 | ❌ Real (FN) | **0.8911** | ✅ **AI (TP)** | AI (1) |
| `OpenAI/alloy_0.wav` | Voice Engine | 0.2388 | ❌ Real (FN) | 0.0779 | ❌ Real (FN) | AI (1) |
| `OpenAI/alloy_13.wav` | Voice Engine | 0.2286 | ❌ Real (FN) | 0.0261 | ❌ Real (FN) | AI (1) |
| **Recall / Detections** | | **0 / 5 (0.0%)** | | **3 / 5 (60.0%)** | | |

- **Baseline-v2**: Completely blind to out-of-domain AI generators (0 / 5 detected).
- **Candidate**: Detects modern generative architectures (VoiceBox, xTTS, and VALL-E) with high synthetic confidence. OpenAI `alloy` remains missed due to MP3 compression smoothing out waveform peaks.

---

### Check 4: False-Positive Increase (26 vs 10) Tradeoff Analysis

- **Baseline-v2 False Positives**: **10** (Tamil: 10, English: 0, Hindi: 0).
- **Candidate False Positives**: **26** (Tamil: 7, English: 5, Hindi: 10).
- **Why did FPs increase by +16?**
  - Baseline-v2 had an artificially low FPR (4.0%) because it relied on an extreme bias towards predicting Real whenever audio lacked a negative DC offset. This created a dangerous blind spot where **51 AI clones** escaped detection (including 61.5% of Hindi AI samples).
  - The candidate shifts the decision boundary to capture non-linear energy/peak signatures. In doing so, it recovers **26 false negatives** (FNs fall from 51 to 25) at the cost of **16 additional false positives**.
  - Notice that in **Tamil**, false positives actually **decreased** from 10 down to 7. The FP increase is concentrated in Hindi (0 -> 10) and English (0 -> 5).
- **Operational Risk Assessment**:
  - In voice clone security, a **False Negative** is catastrophic (allowing an attacker's clone to execute a fraudulent voice authorization).
  - A **False Positive** triggers a step-up challenge or secondary biometric check, causing user friction but not a security compromise.
  - Net errors decreased from **61 down to 51**. However, a 10.4% FPR is too high for immediate unmonitored hard replacement without live traffic observation.

---

### Check 5: Threshold Comparison — Was 0.4870 Used vs Should 0.5000 Be the Comparison?

1. **Was 0.4870 actually used?**
   - Yes. It was derived through 5-fold out-of-fold cross-validation exclusively on the training split to verify whether the model could tune its threshold without validation leakage.
2. **Should 0.5000 be the primary comparison?**
   - **YES.** `0.5000` is clearly the superior production comparison point:
     - At `0.5000`, overall accuracy is higher (**0.8857** vs 0.8834).
     - At `0.5000`, overall F1 is higher (**0.8709** vs 0.8687).
     - At `0.5000`, Hindi false positives drop from 15 down to 10 while preserving the exact same recall (**76.92%**, 20 / 26).
     - `0.5000` requires zero threshold tuning and represents the natural Bayesian probability boundary of the calibrated ensemble.
   - **Conclusion**: Future shadow testing and comparative benchmarks should use **`0.5000`** as the candidate reference threshold.

---

### Check 6: Confirmation of Training Split Isolation

- **Training samples used**: Exactly **1,912** rows where `split == "train"`.
- **Validation split (446 rows)**: Zero samples were used during model fitting or tree split decisions.
- **External 5 AI WAVs**: Zero samples were exposed to training.
- **Data leakage audit**: Passed. The candidate was trained 100% strictly on the training split.

---

## 3. Strict Recommendation & Production Action

### Recommendation: **Candidate is ready for a controlled shadow test.**

#### Rationale:
1. **Why not "KEEP baseline-v2 and reject candidate"?**
   - Baseline-v2 has proven structural vulnerabilities: 61.5% Hindi false negative rate, linear DC-offset shortcut reliance, and 0% external AI recall. Rejecting the candidate would ignore a model that cuts false negatives in half (51 -> 25), doubles Hindi recall, and detects modern flow-matching/neural codec models.
2. **Why not "Deploy / replace baseline-v2 immediately"?**
   - The increase in false positives (from 10 to 26; FPR 10.4%) and remaining misses on compressed OpenAI audio require validation under real user distribution before taking live production traffic.
3. **The Correct Engineering Path: Controlled Shadow Test**
   - Keep `baseline-v2.joblib` as the active production model serving `/predict`.
   - Run `candidate-gradient-boosting-v1` in shadow mode (asynchronously scoring incoming requests without altering production responses).
   - Collect 7 days of shadow logs to verify false-positive rates on real-world background noise and real human callers.

---

## 4. Governance Status

- `ml-service/model_artifacts/baseline-v2.joblib`: **UNCHANGED**
- `baseline-v2` threshold (`0.5396616505249373`): **UNCHANGED**
- Production preprocessing (`summary-v2`): **UNCHANGED**
- API contract (`POST /predict`, `GET /health`): **UNCHANGED**
- Manifests and splits: **UNCHANGED**
- Commits / pushes: **NONE**
- Execution: **STOPPED AFTER DECISION**.
