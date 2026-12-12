from pathlib import Path
from collections import Counter, defaultdict
import csv
import hashlib
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "prepared_dataset" / "manifest.csv"
FIELDS = ["file","label","split","group","source","voice","voice_gender","accent","language","text_id","duration_seconds","sample_rate","rms","clipping_fraction","sha256","license","permission","verification"]
rows = []
seen = {}
groups = defaultdict(set)
rejected = Counter()
manifests = [p for d in ("data_v2","data_v3","data_v4") for p in sorted((ROOT/d).glob("*manifest.csv"))]
if not manifests:
    raise RuntimeError("No manifests found")
for manifest in manifests:
    print("Processing:", manifest)
    before = len(rows)
    with manifest.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            try:
                raw = r.get("file","").strip()
                if not raw:
                    raise ValueError("missing_path")
                p = Path(raw)
                if not p.is_absolute():
                    p = next((x for x in (ROOT/p,manifest.parent/p) if x.is_file()),ROOT/p)
                p = p.resolve()
                if not p.is_file():
                    raise ValueError("missing_file")
                label = int(r["label"])
                source = r.get("source","").strip()
                voice = r.get("voice") or r.get("speaker") or r.get("speaker_id") or ""
                group = r.get("group") or (f"{source}:{voice}" if voice else "")
                split = r.get("split","").strip().lower()
                if manifest.parent.name == "data_v2":
                    split = "train"
                if source.lower() == "kokoro":
                    split = "val" if voice in {"af_nicole","bm_lewis"} else "train"
                if split in {"dev","validation"}:
                    split = "val"
                if label not in (0,1) or not source or not group or split not in {"train","val","test"}:
                    raise ValueError("invalid_metadata")
                a,sr = sf.read(p,dtype="float32",always_2d=True)
                if sr != 16000 or a.shape[1] != 1:
                    raise ValueError("incorrect_audio_format")
                a = a[:,0]
                if len(a)<64000 or not np.isfinite(a).all():
                    raise ValueError("short_or_invalid_audio")
                rms = float(np.sqrt(np.mean(a*a)))
                clip = float(np.mean(np.abs(a)>=.999))
                if rms<.0005 or np.std(a)<.0001 or clip>.05:
                    raise ValueError("poor_audio")
                digest = hashlib.sha256(np.clip(np.round(a*32768),-32768,32767).astype("<i2").tobytes()).hexdigest()
                if digest in seen:
                    old = seen[digest]
                    if old["label"] != label or old["split"] != split:
                        raise RuntimeError(f"Conflicting duplicate: {p} and {old['file']}")
                    rejected["duplicate_audio"] += 1
                    continue
                row = dict(file=str(p),label=label,split=split,group=group,source=source,voice=voice,voice_gender=r.get("voice_gender") or "unknown",accent=r.get("accent") or "unknown",language=r.get("language") or "en",text_id=r.get("text_id",""),duration_seconds=round(len(a)/sr,3),sample_rate=sr,rms=round(rms,8),clipping_fraction=round(clip,8),sha256=digest,license=r.get("license",""),permission=r.get("permission",""),verification=r.get("verification",""))
                rows.append(row)
                seen[digest]=row
                groups[group].add(split)
            except RuntimeError:
                raise
            except Exception as e:
                rejected[str(e)] += 1
    print("Accepted:",len(rows)-before)
leaks = {g:s for g,s in groups.items() if len(s)>1}
if leaks:
    raise RuntimeError(f"Group leakage: {leaks}")
counts = Counter((r["split"],r["label"]) for r in rows)
for s in ("train","val","test"):
    if not counts[s,0] or not counts[s,1]:
        raise RuntimeError(f"Missing class in {s}")
OUT.parent.mkdir(exist_ok=True)
tmp = OUT.with_suffix(".tmp")
with tmp.open("w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,fieldnames=FIELDS)
    w.writeheader()
    w.writerows(rows)
tmp.replace(OUT)
print("\nUNIFIED DATASET SUMMARY")
print("Total:",len(rows))
print("Human:",sum(r["label"]==0 for r in rows))
print("AI:",sum(r["label"]==1 for r in rows))
print("Sources:",dict(Counter(r["source"] for r in rows)))
for s in ("train","val","test"):
    print(s,"Human:",counts[s,0],"AI:",counts[s,1])
print("Rejected:",dict(rejected))
print("Overlapping groups:",len(leaks))
print("XGBoost scale_pos_weight:",counts["train",0]/counts["train",1])
print("Total hours:",round(sum(r["duration_seconds"] for r in rows)/3600,2))
print("Manifest:",OUT)
