# M1 direct AI diagnostic report

## Scope

- Frozen artifact: `ml-service/model_artifacts/baseline-v2.joblib`
- Model version: `baseline-logistic-v2`
- Frozen threshold: `0.5396616505249373`
- Preprocessing pipeline: `mono -> 16 kHz -> normalization -> summary-v2`
- Analysis type: read-only direct diagnostic of the frozen model and API behavior
- No retraining, threshold changes, manifest edits, preprocessing changes, or API changes

## Artifact and metadata verification

- Artifact path: `ml-service/model_artifacts/baseline-v2.joblib`
- Expected SHA-256: `D3B687E45B3DC952B75FD3F564DC48E8F540E0278FD40889D46C188959799B38`
- Actual SHA-256: `D3B687E45B3DC952B75FD3F564DC48E8F540E0278FD40889D46C188959799B38`
- SHA match: `True`
- Model version: `baseline-logistic-v2`
- Threshold: `0.5396616505249373`
- Threshold match: `True`
- `0 = REAL` and `1 = AI_GENERATED` throughout the model and API contract: `True`

## Preprocessing parity check

A known real sample was checked across the same extraction path used during training vs the exact inference path used by `Predictor.predict()`.

- Training bytes path vs inference waveform path match: `True`
- Pipeline order observed: `mono -> 16 kHz -> normalization -> summary-v2 -> feature order (mean, rms, crossings, peak)`

## Direct AI fixture status

The following M2-reported AI file names were checked:

- OpenAI alloy_0.wav
- OpenAI alloy_13.wav
- xTTS 1963_0.wav
- VoiceBox 0.wav
- VALLE 1089-134686-0008.valle_.wav

Observed result:

- Missing locally: `OpenAI alloy_0.wav, OpenAI alloy_13.wav, xTTS 1963_0.wav, VoiceBox 0.wav, VALLE 1089-134686-0008.valle_.wav`
- Matched files: `none`

Because the actual AI fixtures are absent, the named direct AI challenge set could not be executed in this repository snapshot.

## M1 /predict results on known REAL files

The following real files were invoked through the frozen M1 `/predict` endpoint using the actual model artifact:

- `M1_dataset/English/REAL/English_REAL_000001.wav`
- `M1_dataset/English/REAL/English_REAL_000002.wav`
- `M1_dataset/English/REAL/English_REAL_000003.wav`

Measured outputs:

- d:\SIH_AIML\M1_dataset\English\REAL\English_REAL_000001.wav: synthetic_probability=0.2587439855604778, label=0, confidence=0.7412560144395222, model_version=baseline-logistic-v2, features_version=summary-v2, latency_ms=194.241
- d:\SIH_AIML\M1_dataset\English\REAL\English_REAL_000002.wav: synthetic_probability=0.30160487039141454, label=0, confidence=0.6983951296085855, model_version=baseline-logistic-v2, features_version=summary-v2, latency_ms=297.584
- d:\SIH_AIML\M1_dataset\English\REAL\English_REAL_000003.wav: synthetic_probability=0.24477389012342485, label=0, confidence=0.7552261098765751, model_version=baseline-logistic-v2, features_version=summary-v2, latency_ms=273.465

## Conclusion

Classification: `D) still unresolved`

Reason:

- The frozen baseline-v2 artifact is valid and its checksum matches the recorded value.
- The model version and label mapping are consistent with the training/inference contract.
- The inference and training preprocessing path matches, so there is no evidence of a preprocessing mismatch.
- The named direct AI fixtures are missing locally, so the direct M2 challenge cannot be evaluated honestly and the root cause of the AI failure remains unresolved.

This is not a confirmed artifact/configuration problem, and it is not a proven label/preprocessing mismatch. The remaining issue is an unresolved direct-fixture gap.
