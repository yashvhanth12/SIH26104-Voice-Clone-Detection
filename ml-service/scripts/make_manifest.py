"""Create a CSV manifest from a labelled directory tree.

Expected layout is flexible; labels and language can be supplied in path names
or explicitly.  ASVspoof paths are marked OOD and remain eligible only for
evaluation, never for the speaker-aware train/validation split command.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ml_service.schemas import AI_GENERATED, REAL, SUPPORTED_LANGUAGES, validate_language

LABEL_ALIASES = {"real": REAL, "bonafide": REAL, "human": REAL, "ai": AI_GENERATED, "fake": AI_GENERATED, "spoof": AI_GENERATED}


def _match_label(path: Path, default: int | None) -> int:
    for part in reversed(path.parts):
        value = LABEL_ALIASES.get(part.lower())
        if value is not None:
            return value
    if default is None:
        raise ValueError(f"cannot infer label from {path}; pass --default-label")
    return default


def _language(path: Path, default: str) -> str:
    for part in path.parts:
        if part in SUPPORTED_LANGUAGES:
            return part
    return validate_language(default)


def make_manifest(root: Path, output: Path, default_label: int | None, default_language: str, source: str) -> int:
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".wav", ".flac", ".mp3", ".ogg", ".m4a"}:
            continue
        row_source = "ood" if "asvspoof" in str(path).lower() else source
        speaker = re.split(r"[_\-]", path.stem, maxsplit=1)[0] or "unknown"
        rows.append({
            "path": str(path.resolve()),
            "label": _match_label(path, default_label),
            "speaker_id": speaker,
            "language": _language(path, default_language),
            "source": row_source,
            "split": "",
        })
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["path", "label", "speaker_id", "language", "source", "split"])
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--default-label", type=int, choices=[REAL, AI_GENERATED])
    parser.add_argument("--default-language", default="English", choices=SUPPORTED_LANGUAGES)
    parser.add_argument("--source", default="in_domain")
    args = parser.parse_args()
    print(make_manifest(args.root, args.output, args.default_label, args.default_language, args.source))
