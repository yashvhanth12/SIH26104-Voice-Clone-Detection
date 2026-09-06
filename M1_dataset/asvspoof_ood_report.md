# ASVspoof 2021 DF OOD robustness report

## Scope
- Archive present locally: `D:\SIH_AIML\ASVspoof2021_DF_eval_part00.tar.gz`
- Model artifact: `D:\SIH_AIML\ml-service\model_artifacts\baseline-v2.joblib`
- Threshold: `0.5396616505249373`
- Pipeline: frozen production preprocessing (`summary-v2`) with no retraining and no threshold change
- Evaluation mode: OOD-only probe of the local ASVspoof FLAC set, not mixed into in-domain validation

## Required dataset blocker
The local ASVspoof 2021 DF archive does not include the required bonafide/spoof label mapping or attack metadata bundle. The extracted files contain `ASVspoof2021.DF.cm.eval.trl.txt` trial IDs, but no matching ground-truth `key` or label file. Because of this, the following metrics remain unavailable from the local dataset copy:

- REAL/bonafide count
- AI/spoof count
- Accuracy
- Precision
- Recall
- F1
- ROC-AUC
- Balanced accuracy
- FPR
- FNR
- Confusion matrix
- Per-attack/system/category metrics

## Probe results on a representative local subset
- Files examined: 200
- Successful decodes + predictions: 113
- Decode/preprocessing failures: 87
- Predicted REAL: 113
- Predicted AI: 0

### Probability summary
```json
{
  "min": 0.03837342715097461,
  "max": 0.4972673161727135,
  "mean": 0.0995330377193309,
  "median": 0.08862545606660976,
  "p05": 0.04753077547928394,
  "p95": 0.18498213103287584
}
```

### Audio duration summary
```json
{
  "min": 0.645,
  "max": 7.66,
  "mean": 2.959709623893805,
  "median": 2.752
}
```

### Inference latency summary (ms)
```json
{
  "min": 9.087299999919196,
  "max": 79.89919999999984,
  "mean": 34.61296106186927,
  "median": 33.10879999935423,
  "p95": 54.751300000134506
}
```

## Interpretation
This is a probability-only OOD check using the frozen baseline-v2 model and the same production preprocessing path. It does not qualify as a label-validated ASVspoof benchmark because the local archive lacks the required ground-truth labels. The OOD test therefore documents the model behavior on the available archive and explicitly flags the missing ground-truth metadata as the blocker for complete metric reporting.

## File outputs
- `M1_dataset/asvspoof_ood_results.json`
- `M1_dataset/asvspoof_ood_report.md`
