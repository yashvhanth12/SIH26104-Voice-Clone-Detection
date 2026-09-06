# ASVspoof 2021 DF OOD robustness check report

## Status

STOPPED: required ground-truth label/key files are missing, so this OOD evaluation cannot be completed with valid ASVspoof metrics without inventing labels.

## Required verification

The following checks were performed on the local workspace copy:

- ASVspoof archive exists locally: yes
- Archive path: `D:\SIH_AIML\ASVspoof2021_DF_eval_part00.tar.gz`
- Extracted ASVspoof directory exists: yes
- Audio files exist: yes
- Total audio files found in the extracted FLAC directory: 152,955
- Trial list file exists: yes (`ASVspoof2021.DF.cm.eval.trl.txt`)
- Official label/key metadata exists: no

## Critical blocker

The local ASVspoof 2021 DF package contains only the trial list and audio files. It does not include the required ground-truth mapping between each sample and its `REAL`/`AI` label, nor the official attack/system metadata needed for robust OOD analysis.

The file present is:

- `ASVspoof2021_DF_eval/ASVspoof2021.DF.cm.eval.trl.txt`

This file is not sufficient for evaluation because it is a trial list, not a label/key file.

## Required files that are missing

To compute valid OOD metrics, the archive must include the official label/key file(s) that map each sample ID to:

- `REAL` / `AI` ground truth
- attack or system metadata, if required by the challenge specification

At minimum, the evaluation needs the official ASVspoof challenge label/key metadata for the DF evaluation set. Without it, a valid confusion matrix, accuracy, precision, recall, F1, ROC-AUC, balanced accuracy, FPR, FNR, and per-attack/system metrics cannot be computed honestly.

## What was not done

The following operations were intentionally not performed because the dataset is not valid for label-based OOD evaluation in the current workspace:

- no retraining of the model
- no threshold tuning
- no modification to the validation set
- no manifest changes
- no production preprocessing changes
- no ASVspoof contamination in the training workflow
- no invented labels or fabricated metrics

## Required next step

Provide the official ASVspoof 2021 DF label/key bundle or the exact challenge metadata file set that contains the ground-truth mapping for the evaluation audio. Once that file is present, the frozen baseline-v2 model can be evaluated strictly as an OOD-only test using the existing production-compatible preprocessing and the unchanged threshold `0.5396616505249373`.

## Output file

- `M1_dataset/ood_robustness_results.json`
