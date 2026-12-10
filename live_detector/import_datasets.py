import argparse,csv,hashlib,json
from pathlib import Path
import numpy as np
import librosa
import soundfile as sf
from sklearn.model_selection import GroupShuffleSplit

def rows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--common-voice",type=Path,required=True)
    p.add_argument("--librispeech",type=Path,required=True)
    p.add_argument("--output",type=Path,default=Path(__file__).parent/"data_v3")
    a=p.parse_args()
    cv=a.common_voice
    ls=a.librispeech
    out=a.output
    if (out/"human_manifest.csv").exists():
        raise SystemExit("Manifest already exists; choose a new output directory.")
    reported={r["audio_file"] for r in rows(cv/"ss-reported-audios-en.tsv")}
    candidates=[]
    groups={}
    for r in rows(cv/"ss-corpus-en.tsv"):
        s={"train":"train","dev":"val","test":"test"}.get(r["split"])
        f=cv/"audios"/r["audio_file"]
        if not s or not r["client_id"] or float(r["duration_ms"])<4000 or r["audio_file"] in reported or not f.is_file():
            continue
        g="cv:"+hashlib.sha256(r["client_id"].encode()).hexdigest()
        if groups.setdefault(g,s)!=s:
            raise ValueError("Common Voice speaker overlap")
        candidates.append((f,"common_voice",g,s,"CC0-1.0",r["audio_file"]))
    files=sorted((ls/"dev-clean").rglob("*.flac"))
    if not files: raise ValueError("No LibriSpeech dev-clean audio found")
    speakers=[f.parent.parent.name for f in files]
    v,t=next(GroupShuffleSplit(n_splits=1,test_size=.5,random_state=42).split(files,groups=speakers))
    val=set(v)
    for i,f in enumerate(files):
        candidates.append((f,"librispeech","ls:"+speakers[i],"val" if i in val else "test","CC-BY-4.0",f.name))
    out.mkdir(parents=True,exist_ok=True)
    seen={}
    accepted=[]
    skipped=0
    for f,source,g,s,license_id,original in candidates:
        try:
            y,_=librosa.load(f,sr=16000,mono=True)
            if len(y)<64000 or not np.isfinite(y).all() or np.sqrt(np.mean(y*y))<.0005:
                skipped+=1
                continue
            pcm=np.clip(np.rint(y*32768),-32768,32767).astype("<i2")
            digest=hashlib.sha256(pcm.tobytes()).hexdigest()
            if digest in seen:
                skipped+=1
                continue
            seen[digest]=s
            rel=Path("human")/source/(digest+".wav")
            dest=out/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            sf.write(dest,pcm,16000,subtype="PCM_16")
            accepted.append(dict(file=rel.as_posix(),label=0,split=s,group=g,source=source,license=license_id,original=original,sha256=digest,duration_seconds=len(y)/16000))
            if len(accepted)%100==0: print("Imported",len(accepted),flush=True)
        except Exception as e:
            skipped+=1
            print("Skipped",f.name,str(e),flush=True)
    if not accepted: raise ValueError("No usable audio")
    tmp=out/"human_manifest.tmp"
    with tmp.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(accepted[0]))
        w.writeheader()
        w.writerows(accepted)
    tmp.replace(out/"human_manifest.csv")
    counts={}
    for r in accepted:
        k=r["source"]+"/"+r["split"]
        counts[k]=counts.get(k,0)+1
    print(json.dumps({"counts":counts,"accepted":len(accepted),"skipped":skipped},indent=2))
if __name__=="__main__":
    main()
