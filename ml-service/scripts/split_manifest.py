"""Deterministically split a manifest by speaker, excluding ASVspoof OOD rows."""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from collections import defaultdict
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def split_manifest(input_path: Path, output_path: Path, validation_fraction: float = 0.2, seed: int = 26104) -> int:
    if not 0 < validation_fraction < 1:
        raise ValueError("validation fraction must be between zero and one")
    with input_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    groups = defaultdict(list)
    for row in rows:
        if row.get("source", "in_domain").lower() == "ood":
            row["split"] = "ood"
            continue
        speaker = row.get("speaker_id", "").strip()
        if not speaker:
            raise ValueError("every in-domain row needs a confirmed speaker_id before splitting")
        groups[speaker].append(row)
    for speaker, speaker_rows in groups.items():
        digest = hashlib.sha256(f"{seed}:{speaker}".encode()).digest()
        is_validation = int.from_bytes(digest[:8], "big") / 2**64 < validation_fraction
        for row in speaker_rows:
            row["split"] = "validation" if is_validation else "train"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["path", "label", "speaker_id", "language", "source", "split"]
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--validation-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=26104)
    args = parser.parse_args()
    print(split_manifest(args.input, args.output, args.validation_fraction, args.seed))
