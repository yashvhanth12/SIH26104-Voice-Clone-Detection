from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd
import librosa


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "M1_dataset" / "ml_manifest_split.csv"
OUTPUT_JSON = ROOT / "M1_dataset" / "feature_investigation_results.json"
OUTPUT_MD = ROOT / "M1_dataset" / "feature_investigation_report.md"

TARGET_SR = 16000


def safe_stats(values):
    values = np.asarray(values, dtype=np.float64)
    values = values[np.isfinite(values)]

    if len(values) == 0:
        return {
            "mean": None,
            "std": None,
            "median": None,
            "min": None,
            "max": None,
        }

    return {
        "mean": float(np.mean(values)),
        "std": float(np.std(values)),
        "median": float(np.median(values)),
        "min": float(np.min(values)),
        "max": float(np.max(values)),
    }


def extract_features(audio_path):
    y, sr = librosa.load(
        str(audio_path),
        sr=TARGET_SR,
        mono=True,
    )

    if len(y) == 0:
        raise ValueError("Empty audio")

    duration = len(y) / TARGET_SR

    rms = librosa.feature.rms(y=y)[0]
    zcr = librosa.feature.zero_crossing_rate(y)[0]

    centroid = librosa.feature.spectral_centroid(
        y=y,
        sr=TARGET_SR,
    )[0]

    bandwidth = librosa.feature.spectral_bandwidth(
        y=y,
        sr=TARGET_SR,
    )[0]

    rolloff = librosa.feature.spectral_rolloff(
        y=y,
        sr=TARGET_SR,
    )[0]

    contrast = librosa.feature.spectral_contrast(
        y=y,
        sr=TARGET_SR,
    )

    flatness = librosa.feature.spectral_flatness(
        y=y,
    )[0]

    mfcc = librosa.feature.mfcc(
        y=y,
        sr=TARGET_SR,
        n_mfcc=13,
    )

    result = {
        "duration_sec": duration,

        "rms_mean": safe_stats(rms)["mean"],
        "rms_std": safe_stats(rms)["std"],

        "zcr_mean": safe_stats(zcr)["mean"],
        "zcr_std": safe_stats(zcr)["std"],

        "spectral_centroid_mean": safe_stats(centroid)["mean"],
        "spectral_centroid_std": safe_stats(centroid)["std"],

        "spectral_bandwidth_mean": safe_stats(bandwidth)["mean"],
        "spectral_bandwidth_std": safe_stats(bandwidth)["std"],

        "spectral_rolloff_mean": safe_stats(rolloff)["mean"],
        "spectral_rolloff_std": safe_stats(rolloff)["std"],

        "spectral_flatness_mean": safe_stats(flatness)["mean"],
        "spectral_flatness_std": safe_stats(flatness)["std"],

        "spectral_contrast_mean": float(np.mean(contrast)),
        "spectral_contrast_std": float(np.std(contrast)),
    }

    for i in range(13):
        stats = safe_stats(mfcc[i])
        result[f"mfcc_{i+1}_mean"] = stats["mean"]
        result[f"mfcc_{i+1}_std"] = stats["std"]

    return result


def load_manifest():
    df = pd.read_csv(MANIFEST)

    required = {
        "audio",
        "language",
        "is_tts",
        "split",
    }

    missing = required - set(df.columns)

    if missing:
        raise RuntimeError(
            f"Manifest missing columns: {sorted(missing)}"
        )

    df = df[df["split"] == "validation"].copy()

    return df


def resolve_audio_path(value):
    path = Path(str(value))

    if path.is_absolute():
        return path

    candidates = [
        ROOT / path,
        ROOT / "M1_dataset" / path,
        ROOT / "ml-service" / path,
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate

    return path


def main():
    print("Loading validation manifest...")
    df = load_manifest()

    print(f"Validation samples: {len(df)}")

    rows = []
    errors = []

    for index, row in df.iterrows():
        audio_path = resolve_audio_path(row["audio"])

        try:
            features = extract_features(audio_path)

            output = {
                "index": int(index),
                "audio": str(row["audio"]),
                "language": str(row["language"]),
                "is_tts": int(row["is_tts"]),
                **features,
            }

            rows.append(output)

        except Exception as exc:
            errors.append({
                "index": int(index),
                "audio": str(row["audio"]),
                "error": str(exc),
            })

        if len(rows) % 50 == 0:
            print(f"Processed: {len(rows)}/{len(df)}")

    result_df = pd.DataFrame(rows)

    print(f"Successfully processed: {len(result_df)}")
    print(f"Errors: {len(errors)}")

    numeric_columns = [
        c for c in result_df.columns
        if c not in {
            "index",
            "audio",
            "language",
            "is_tts",
        }
    ]

    aggregate = {}

    for language in sorted(result_df["language"].unique()):

        language_df = result_df[
            result_df["language"] == language
        ]

        aggregate[language] = {}

        for label_name, label_value in [
            ("REAL", 0),
            ("AI", 1),
        ]:

            subset = language_df[
                language_df["is_tts"] == label_value
            ]

            aggregate[language][label_name] = {
                feature: safe_stats(subset[feature].dropna())
                for feature in numeric_columns
            }

    # Hindi FN/TP analysis cannot be calculated here unless
    # predictions are available in the manifest/results.
    # We therefore deliberately do not fabricate FN/TP assignments.

    result = {
        "description": (
            "Read-only feature investigation on the existing "
            "validation audio. No model or production pipeline modified."
        ),
        "target_sample_rate": TARGET_SR,
        "validation_samples": int(len(df)),
        "processed_samples": int(len(result_df)),
        "processing_errors": errors,
        "features": numeric_columns,
        "aggregate_by_language_and_label": aggregate,
    }

    OUTPUT_JSON.write_text(
        json.dumps(result, indent=2),
        encoding="utf-8",
    )

    # Markdown report
    lines = [
        "# M1 Feature Investigation",
        "",
        "## Scope",
        "",
        "Read-only analysis of the existing validation audio.",
        "",
        f"- Validation samples: {len(df)}",
        f"- Successfully processed: {len(result_df)}",
        f"- Processing errors: {len(errors)}",
        f"- Analysis sample rate: {TARGET_SR} Hz",
        "",
        "No model, threshold, manifest, validation split, "
        "production preprocessing, or API contract was modified.",
        "",
        "## Language / Label Analysis",
        "",
    ]

    for language in sorted(result_df["language"].unique()):

        lines.append(f"### {language}")
        lines.append("")

        language_df = result_df[
            result_df["language"] == language
        ]

        for label_name, label_value in [
            ("REAL", 0),
            ("AI", 1),
        ]:

            subset = language_df[
                language_df["is_tts"] == label_value
            ]

            lines.append(
                f"#### {label_name} ({len(subset)} samples)"
            )
            lines.append("")

            for feature in numeric_columns:
                stats = safe_stats(subset[feature].dropna())

                lines.append(
                    f"- `{feature}`: "
                    f"mean={stats['mean']:.6f}, "
                    f"std={stats['std']:.6f}"
                )

            lines.append("")

    lines.extend([
        "## Interpretation Rules",
        "",
        "- These are descriptive measurements.",
        "- Feature differences do not establish causality.",
        "- Language-dependent differences must not automatically "
          "be interpreted as synthesis artifacts.",
        "- FN/TP analysis is intentionally omitted unless prediction "
          "results can be joined reliably to the exact validation rows.",
        "",
        "## Recommendation",
        "",
        "Use these measurements to decide whether a controlled "
        "baseline-v3 feature experiment is justified.",
    ])

    OUTPUT_MD.write_text(
        "\n".join(lines),
        encoding="utf-8",
    )

    print()
    print("Feature investigation completed.")
    print(f"Report: {OUTPUT_MD}")
    print(f"JSON:   {OUTPUT_JSON}")


if __name__ == "__main__":
    main()