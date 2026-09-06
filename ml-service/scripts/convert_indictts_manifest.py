"""Convert the selective downloader manifest to the ML manifest schema."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def convert(source: Path, output: Path, audio_root: Path) -> int:
    with source.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = ["path", "label", "speaker_id", "language", "source", "split"]
    converted = []
    for row in rows:
        relative = Path(row["language"]) / row["bucket"] / row["filename"]
        path = (audio_root / relative).resolve()
        label = int(row["is_tts"])
        source_name = "ood" if "asvspoof" in str(path).lower() else "in_domain"
        # IndicTTS exposes no speaker column. Keep the dataset ID traceable but
        # mark it as a sample key, not as a confirmed speaker identity.
        sample_id = row.get("id", "").strip()
        speaker_id = f"unconfirmed:{sample_id or path.stem}"
        converted.append({
            "path": str(path),
            "label": label,
            "speaker_id": speaker_id,
            "language": row["language"],
            "source": source_name,
            "split": "",
        })
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(converted)
    return len(converted)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("audio_root", type=Path)
    args = parser.parse_args()
    print(convert(args.source, args.output, args.audio_root))
