"""Inspect an audio tree without reading the 8GB ASVspoof archive into memory."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ml_service.audio_validation import validate_audio_bytes

AUDIO_SUFFIXES = {".wav", ".flac", ".mp3", ".ogg", ".m4a"}


def inspect(root: Path) -> dict:
    rows = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in AUDIO_SUFFIXES:
            try:
                info = validate_audio_bytes(path.read_bytes())
                rows.append({"path": str(path), "container": info.container, "valid": True})
            except Exception as exc:
                rows.append({"path": str(path), "valid": False, "error": str(exc)})
    return {
        "root": str(root),
        "audio_files": len(rows),
        "valid_files": sum(row["valid"] for row in rows),
        "containers": dict(Counter(row.get("container", "invalid") for row in rows)),
        "files": rows,
    }


def inspect_manifest(manifest: Path) -> dict:
    import csv

    rows = list(csv.DictReader(manifest.open(newline="", encoding="utf-8")))
    counts = Counter((row.get("language", ""), row.get("label", "")) for row in rows)
    missing = []
    invalid = []
    durations = []
    for row in rows:
        path_value = row.get("path", "")
        if not path_value:
            missing.append({"row": row, "field": "path"})
            continue
        path = Path(path_value)
        if not path.is_absolute():
            path = manifest.parent / path
        if not path.is_file():
            missing.append({"path": path_value, "field": "file"})
            continue
        try:
            info = validate_audio_bytes(path.read_bytes())
            if info.duration_seconds is not None:
                durations.append(info.duration_seconds)
            if not row.get("language") or not row.get("label") or not row.get("speaker_id"):
                missing.append({"path": path_value, "field": "metadata"})
        except Exception as exc:
            invalid.append({"path": path_value, "error": str(exc)})
    return {
        "manifest": str(manifest),
        "samples": len(rows),
        "counts_by_language_label": {
            f"{language}/{label}": count for (language, label), count in sorted(counts.items())
        },
        "missing_fields_or_files": missing,
        "corrupt_or_unreadable": invalid,
        "duration_seconds": {
            "min": min(durations) if durations else None,
            "max": max(durations) if durations else None,
            "count": len(durations),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = inspect_manifest(args.manifest) if args.manifest else inspect(args.root)
    text = json.dumps(result, indent=2)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
