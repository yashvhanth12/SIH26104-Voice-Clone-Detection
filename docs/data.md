# Data protocol

The manifest CSV columns are `path`, `label`, `speaker_id`, `language`, `source`,
and `split`. Labels are explicit and stable: `REAL=0`, `AI_GENERATED=1`.
Supported validation languages are English, Hindi and Tamil.

`split_manifest.py` groups by `speaker_id` before assigning train or
validation, so one speaker cannot leak across those sets. Rows marked
`source=ood` are excluded from both and receive `split=ood`. ASVspoof is
OOD-only and must not be used to tune thresholds or train the in-domain model.
The 8GB reference archive is intentionally not unpacked or modified.

Paths are configurable with CLI arguments and `DATA_ROOT`/`MANIFEST_PATH`.
Validate license, consent, codec, duration and speaker metadata before adding
new data. Keep a held-out language/speaker report for every experiment.

## Current subset status

The selective IndicTTS download currently contains 2,358 tracked samples:
English 1,000, Hindi 358, and Tamil 1,000. Each language has both labels,
with no corrupt or unreadable files in the generated report. Durations range
from 0.046 to 14.826 seconds, so production chunking is still required.

The dataset exposes `id`, but no speaker metadata field. Observed IDs encode
language/gender or corpus-style tokens (for example `en_f_EN_O_2405`,
`hi_f_health_02047`, and `TAM_F_FEAR_00791`); they are not confirmed speaker
identifiers. The generated `speaker_id` values are therefore marked
`unconfirmed:<id>`. The split tool reports zero overlap for these sample-key
groups, but this is not proof of speaker leakage prevention. A confirmed
speaker field or external speaker mapping is still required before claiming
speaker-aware evaluation.

## Baseline evaluation

The lightweight baseline uses only `M1_dataset/ml_manifest_split.csv`: the
`train` rows fit a CPU `StandardScaler + LogisticRegression` model, while the
`validation` rows alone select its decision threshold and provide evaluation.
It uses four bounded summary features (mean, RMS, zero-crossing rate and peak)
from 16-bit WAV PCM (capped at 32,000 samples per file). No M1 audio or manifest is rewritten, and ASVspoof is not
used.

See `M1_dataset/evaluation_report.md` for the artifact, latency/memory
benchmark, false-negative and short-sample inspection, and overall/per-language
metrics. The threshold and metrics are validation-selected/reported, so they
carry an optimistic-metrics warning and are not an unbiased generalization
estimate. Speaker metadata is not used or reported; the existing identifiers
are unconfirmed sample/corpus keys.
