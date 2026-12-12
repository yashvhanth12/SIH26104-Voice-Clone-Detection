"""Detection-only corpus importer. Review source terms before running."""
import argparse, csv, hashlib, io, os, time
from pathlib import Path
from collections import Counter
import numpy as np
import librosa
import soundfile as sf
from datasets import load_dataset, Audio
from huggingface_hub import HfApi

REPO = "ishands/commonvoice-indian_accent"
ROOT = Path(__file__).resolve().parent / "data_v3"
FIELDS = ["file","label","split","group","source","accent","text_id","sha256","duration_seconds","revision","license"]

def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--count", type=int, default=5000)
    p.add_argument("--accept-source-terms", action="store_true")
    a = p.parse_args()
    if not a.accept_source_terms:
        p.error("Review dataset and original Common Voice terms first; then pass --accept-source-terms.")
    if a.count < 1: p.error("count must be positive")
    folder = ROOT / "human/indian_english"
    folder.mkdir(parents=True, exist_ok=True)
    manifest = ROOT / "indian_english_manifest.csv"
    rows = list(csv.DictReader(manifest.open(encoding="utf8"))) if manifest.exists() else []
    revision = rows[0]["revision"] if rows else HfApi().dataset_info(REPO).sha
    counts = Counter(r["group"] for r in rows)
    seen = {r["sha256"] for r in rows}
    def save():
        tmp = manifest.with_suffix(".tmp")
        with tmp.open("w", newline="", encoding="utf8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)
        for attempt in range(10):
            try:
                os.replace(tmp, manifest)
                return
            except PermissionError:
                if attempt == 9: raise
                time.sleep(2)
    if len(rows) >= a.count:
        print("Already collected", len(rows))
        return
    for attempt in range(5):
        try:
            ds = load_dataset(REPO, split="train", streaming=True, revision=revision)
            ds = ds.cast_column("audio", Audio(decode=False)).shuffle(seed=42, buffer_size=512)
            for r in ds:
                accent = str(r.get("accents") or "")
                if "India and South Asia" not in accent: continue
                if not r.get("client_id") or not r.get("sentence_id"): continue
                if not 4000 <= (r.get("duration_ms") or 0) <= 20000: continue
                if (r.get("up_votes") or 0) <= (r.get("down_votes") or 0): continue
                group = "cv_indian:" + digest(r["client_id"])
                if counts[group] >= 20: continue
                try:
                    audio = r["audio"]
                    inp = io.BytesIO(audio["bytes"]) if audio.get("bytes") else audio["path"]
                    y, _ = librosa.load(inp, sr=16000, mono=True)
                    if not 64000 <= len(y) <= 320000 or not np.isfinite(y).all(): continue
                    if np.sqrt(np.mean(y*y)) < .0005: continue
                    pcm = (np.clip(y,-1,32767/32768)*32768).astype("<i2")
                except Exception as e:
                    print("Skipped audio:", str(e)[:150])
                    continue
                h = hashlib.sha256(pcm.tobytes()).hexdigest()
                if h in seen: continue
                f = folder / (h+".wav")
                sf.write(f, pcm, 16000, subtype="PCM_16")
                bucket = int(digest(group)[:8],16) % 100
                split = "train" if bucket < 70 else "val" if bucket < 85 else "test"
                rows.append(dict(file=f.relative_to(ROOT).as_posix(),label=0,split=split,group=group,source="common_voice_indian",accent=accent,text_id=r["sentence_id"],sha256=h,duration_seconds=len(pcm)/16000,revision=revision,license="Common Voice source terms; verify derivative provenance"))
                save()
                counts[group]+=1
                seen.add(h)
                if len(rows)%25==0: print(f"{len(rows)}/{a.count}; speakers={len(counts)}",flush=True)
                if len(rows)>=a.count: break
            break
        except (OSError, ConnectionError) as e:
            if attempt==4: raise
            print("Retrying stream:",e,flush=True)
            time.sleep(5*(attempt+1))
    print("Collected",len(rows),"recordings;",len(counts),"speakers")
    print("Splits:",dict(Counter(r["split"] for r in rows)))
    if len(rows)<a.count: print("Target not reached.")
    print("Credit: Mozilla Common Voice contributors; derivative uploaded by ishands.")
    print("Source: https://huggingface.co/datasets/"+REPO)
    print("Before merging: check cross-corpus speaker, text and audio overlap.")
if __name__ == "__main__":
    main()
