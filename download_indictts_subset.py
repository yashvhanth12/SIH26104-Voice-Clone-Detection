"""
IndicTTS-Deepfake-Challenge-Data selective downloader
------------------------------------------------------
Downloads ONLY English, Hindi, and Tamil samples (both REAL and AI/TTS)
from SherryT997/IndicTTS-Deepfake-Challenge-Data using streaming, so the
full 18.3 GB dataset is never pulled down.

Run in two stages:
  1) python download_indictts_subset.py --inspect
     -> prints the exact unique language strings + is_tts values found
        in the first N samples, so you can confirm spelling/casing
        before committing to a full run.

  2) python download_indictts_subset.py --download
     -> streams the full split, saves matching audio + a manifest CSV
        into the folder structure below, optionally capping samples
        per (language, is_tts) bucket for balance.

Output structure:
  M1_dataset/
    English/REAL/*.wav   English/AI/*.wav
    Hindi/REAL/*.wav     Hindi/AI/*.wav
    Tamil/REAL/*.wav     Tamil/AI/*.wav
    manifest.csv
"""

import argparse
import csv
import os
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

DATASET_NAME = "SherryT997/IndicTTS-Deepfake-Challenge-Data"
OUT_ROOT = "M1_dataset"

# Placeholder until confirmed via --inspect. Do NOT assume these are
# correct spellings/casing — the PDF guide explicitly warns about this.
REQUIRED_LANGUAGES = {"English", "Hindi", "Tamil"}


def fetch_audio(item):
    import requests

    audio_url, out_path = item
    for attempt in range(5):
        try:
            response = requests.get(audio_url, timeout=(30, 180))
            response.raise_for_status()
            break
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
    with open(out_path, "wb") as audio_file:
        audio_file.write(response.content)
    return out_path


def get_audio_bytes(sample, audio_field="audio"):
    """Best-effort extraction of raw bytes or decoded array from a HF sample."""
    audio = sample.get(audio_field)
    if audio is None:
        return None, None
    # HF Audio feature typically decodes to {"array":..., "sampling_rate":...}
    if isinstance(audio, dict):
        if audio.get("bytes") is not None:
            return audio["bytes"], audio.get("sampling_rate")
        return audio.get("array"), audio.get("sampling_rate")
    return None, None


def inspect(limit=500):
    from datasets import Audio, load_dataset

    print(f"Loading '{DATASET_NAME}' in streaming mode for inspection...")
    ds = load_dataset(DATASET_NAME, split="train", streaming=True)
    # Schema inspection must not decode audio; this keeps --inspect lightweight
    # and avoids requiring an audio decoder before the audio field is verified.
    if "audio" in ds.features:
        from datasets import Audio

        ds = ds.cast_column("audio", Audio(decode=False))

    lang_counter = Counter()
    is_tts_counter = Counter()
    field_names = None
    checked = 0

    for i, sample in enumerate(ds):
        if field_names is None:
            field_names = list(sample.keys())
            print("\nFields found in each sample:")
            for f in field_names:
                print(f"  - {f}")
            print()

        lang_counter[sample.get("language")] += 1
        is_tts_counter[sample.get("is_tts")] += 1
        checked += 1
        if checked >= limit:
            break

    print(f"Inspected {checked} samples.\n")
    print("Unique 'language' values seen (with counts):")
    for lang, count in lang_counter.most_common():
        print(f"  {lang!r}: {count}")

    print("\nUnique 'is_tts' values seen (with counts):")
    for val, count in is_tts_counter.most_common():
        print(f"  {val!r}: {count}")

    print(
        "\nNext: update REQUIRED_LANGUAGES in this script (if needed) to "
        "match the exact strings above, then run with --download."
    )


def download(max_per_bucket=None, audio_field="audio", languages=None, append=False):
    import requests

    print(f"Reading metadata pages for '{DATASET_NAME}'...")
    languages = set(languages or REQUIRED_LANGUAGES)

    # Build output dirs
    for lang in REQUIRED_LANGUAGES:
        for bucket in ("REAL", "AI"):
            os.makedirs(os.path.join(OUT_ROOT, lang, bucket), exist_ok=True)

    counts = defaultdict(int)
    manifest_path = os.path.join(OUT_ROOT, "manifest.csv")
    manifest_exists = append and os.path.exists(manifest_path)
    manifest_file = open(manifest_path, "a" if manifest_exists else "w", newline="")
    writer = csv.writer(manifest_file)
    if not manifest_exists:
        writer.writerow(["language", "is_tts", "bucket", "filename", "source_index", "id"])

    saved_total = 0
    seen_total = 0
    if manifest_exists:
        with open(manifest_path, newline="", encoding="utf-8") as existing:
            for row in csv.DictReader(existing):
                if row.get("language") in languages:
                    counts[(row["language"], row["bucket"])] += 1

    try:
        # The official train rows are language-blocked. These starts were
        # verified through the dataset-server rows endpoint; returned language
        # values are still checked before saving any sample.
        target_ranges = (
            [(30000, 31102)] if languages == {"Tamil"}
            else [(18000, 22000), (22000, 24000), (30000, 31102)]
        )
        range_index = 0
        offset = target_ranges[0][0]
        page_size = 100
        total_rows = None
        while range_index < len(target_ranges):
            range_end = target_ranges[range_index][1]
            if offset >= range_end:
                range_index += 1
                if range_index >= len(target_ranges):
                    break
                offset = target_ranges[range_index][0]
                continue
            for attempt in range(10):
                try:
                    response = requests.get(
                        "https://datasets-server.huggingface.co/rows",
                        params={
                            "dataset": DATASET_NAME,
                            "config": "default",
                            "split": "train",
                            "offset": offset,
                            "length": page_size,
                        },
                        timeout=(30, 180),
                    )
                    response.raise_for_status()
                    break
                except requests.RequestException:
                    if attempt == 9:
                        raise
                    delay = 30 if getattr(response, "status_code", 0) == 429 else 2 ** min(attempt, 5)
                    time.sleep(delay)
            payload = response.json()
            total_rows = payload["num_rows_total"]
            rows = payload.get("rows", [])
            if not rows:
                break
            pending = []
            for row_payload in rows:
                idx = row_payload["row_idx"]
                sample = row_payload["row"]
                seen_total += 1
                lang = sample.get("language")
                if lang not in languages:
                    continue

                is_tts = sample.get("is_tts")
                if is_tts not in (0, 1):
                    continue
                bucket = "AI" if is_tts == 1 else "REAL"
                key = (lang, bucket)
                if max_per_bucket is not None and counts[key] >= max_per_bucket:
                    continue

                audio_entries = sample.get(audio_field) or []
                audio_url = audio_entries[0].get("src") if audio_entries else None
                if not audio_url:
                    print(
                        f"WARNING: no audio URL for sample {idx} "
                        f"(check the audio field name — expected '{audio_field}')."
                    )
                    continue

                counts[key] += 1
                filename = f"{lang}_{bucket}_{counts[key]:06d}.wav"
                out_path = os.path.join(OUT_ROOT, lang, bucket, filename)
                pending.append((audio_url, out_path, lang, is_tts, bucket, idx, sample.get("id", "")))

            with ThreadPoolExecutor(max_workers=16) as pool:
                futures = [
                    (pool.submit(fetch_audio, (audio_url, out_path)), lang, is_tts, bucket, idx, source_id)
                    for audio_url, out_path, lang, is_tts, bucket, idx, source_id in pending
                ]
                for future, lang, is_tts, bucket, idx, source_id in futures:
                    filename = os.path.basename(future.result())
                    writer.writerow([lang, is_tts, bucket, filename, idx, source_id])
                    saved_total += 1

            if saved_total and saved_total % 100 < len(pending):
                print(f"Saved {saved_total} samples so far... (seen {seen_total})")

                if max_per_bucket is not None and all(
                    counts[(l, b)] >= max_per_bucket
                    for l in languages
                    for b in ("REAL", "AI")
                ):
                    print("All buckets reached max_per_bucket cap. Stopping early.")
                    break
            if max_per_bucket is not None and all(
                counts[(l, b)] >= max_per_bucket
                for l in languages
                for b in ("REAL", "AI")
            ):
                break
            offset += len(rows)
            time.sleep(2)
        if total_rows is not None:
            print(f"Scanned {seen_total} metadata rows.")
    finally:
        manifest_file.close()

    print(f"\nDone. Saved {saved_total} samples out of {seen_total} streamed.")
    print("Per-bucket counts:")
    for (lang, bucket), c in sorted(counts.items()):
        print(f"  {lang} / {bucket}: {c}")
    print(f"\nManifest written to: {manifest_path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--inspect", action="store_true",
        help="Stream a small sample and print exact language/is_tts values."
    )
    parser.add_argument(
        "--download", action="store_true",
        help="Stream the full dataset and save only required-language samples."
    )
    parser.add_argument(
        "--limit", type=int, default=500,
        help="Number of samples to check during --inspect (default 500)."
    )
    parser.add_argument(
        "--max-per-bucket", type=int, default=None,
        help="Cap samples saved per (language, REAL/AI) bucket, for balancing."
    )
    parser.add_argument(
        "--audio-field", type=str, default="audio",
        help="Name of the audio column in the dataset (default 'audio')."
    )
    parser.add_argument("--languages", nargs="+", choices=sorted(REQUIRED_LANGUAGES),
                        help="Download only these languages; useful for resuming a subset.")
    parser.add_argument("--append", action="store_true",
                        help="Append to an existing manifest instead of replacing it.")
    args = parser.parse_args()

    if not args.inspect and not args.download:
        parser.print_help()
        sys.exit(1)

    if args.inspect:
        inspect(limit=args.limit)

    if args.download:
        download(
            max_per_bucket=args.max_per_bucket,
            audio_field=args.audio_field,
            languages=args.languages,
            append=args.append,
        )


if __name__ == "__main__":
    main()
