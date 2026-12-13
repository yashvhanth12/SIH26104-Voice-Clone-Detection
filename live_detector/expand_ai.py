import argparse,csv,hashlib,random,time,io
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from math import gcd

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"data_v4"
TRAIN=["af_heart","af_bella","af_sarah","am_adam","am_michael","bf_emma","bf_isabella","bm_george"]
VAL=["af_nicole","bm_lewis"]
FIELDS=["file","label","split","group","source","voice","text_id","transcript","sha256","duration_seconds"]
TOPICS=["library","railway station","college","market","garden","hospital","office","museum","bus stop","sports ground","kitchen","workshop","airport","school","beach","village","city centre","bookshop","restaurant","park"]
ACTIONS=["met a friend","asked for directions","noticed a change","made a short visit","finished some work","waited for a while","learned something new","helped a visitor","made a phone call","discussed a plan","checked the schedule","looked for information","took a few notes","spoke with a colleague","found a useful resource","arranged a meeting","prepared a report","shared an idea","solved a small problem","returned home"]
ENDS=["The experience was quite different from what I had expected.","We decided to discuss the details again later in the week.","It was useful to hear another person's opinion about the situation.","I wanted to remember the details before making another decision.","There was enough time to consider several different possibilities.","Everything worked out after we spent a little time checking the details.","I explained what happened and asked whether anyone had a suggestion.","The conversation helped me understand why the original plan had changed.","We agreed to keep the information available for future reference.","It seemed sensible to take a little more time before continuing."]
TIMES=["Yesterday morning","Last Tuesday","Earlier this week","On Saturday afternoon","A few days ago","During the lunch break","Last month","This morning","On my way home","Before the evening meeting"]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--engine",choices=["kokoro","piper"],required=True)
    p.add_argument("--device",default="cpu")
    p.add_argument("--limit",type=int,default=0)
    a=p.parse_args()
    OUT.mkdir(exist_ok=True)
    manifest=OUT/("expansion_"+a.engine+"_manifest.csv")
    def read(path):
        if not path.exists(): return []
        with path.open(encoding="utf-8-sig") as f: return list(csv.DictReader(f))
    base=read(ROOT/"prepared_dataset"/"manifest.csv")
    if not base: raise RuntimeError("Run prepare_dataset.py first")
    done=read(manifest)
    existing={r.get("sha256") for r in base+done}
    included={r.get("sha256") for r in base}
    for r in done:
        if not (OUT/r["file"]).is_file(): raise RuntimeError("Missing expansion audio: "+r["file"])
    groups={}
    for r in base+done:
        groups[r["group"]]=r["split"]
    targets={}
    for split in ("train","val","test"):
        h=sum(r["split"]==split and r["label"]=="0" for r in base)
        s=sum(r["split"]==split and r["label"]=="1" for r in base)
        extra=sum(r["split"]==split and r["sha256"] not in included for r in done)
        targets[split]=max(0,h-s-extra)
    if a.engine=="kokoro":
        from kokoro import KPipeline
        pipelines={}
        voices={"train":TRAIN,"val":VAL}
        def synth(text,voice,speed):
            lang=voice[0]
            if lang not in pipelines: pipelines[lang]=KPipeline(lang_code=lang,device=a.device)
            parts=[np.asarray(audio) for _,_,audio in pipelines[lang](text,voice=voice,speed=speed)]
            return np.concatenate(parts),24000
    else:
        from piper import PiperVoice
        models=sorted((ROOT/"vendor"/"piper_voices").rglob("*.onnx"))
        if not models: raise RuntimeError("No Piper ONNX models found")
        voices={"test":[m.stem for m in models]}
        loaded={}
        def synth(text,voice,speed):
            if voice not in loaded: loaded[voice]=PiperVoice.load(next(m for m in models if m.stem==voice))
            b=io.BytesIO()
            import wave
            with wave.open(b,"wb") as wav: loaded[voice].synthesize_wav(text,wav)
            b.seek(0)
            return sf.read(b,dtype="float32")
    dest=OUT/"synthetic"/("expansion_"+a.engine)
    dest.mkdir(parents=True,exist_ok=True)
    used={r["text_id"] for r in done}
    total=0
    for split,vs in voices.items():
        remaining=targets[split]
        print(split,"remaining",remaining,flush=True)
        for i in range(40000):
            if remaining<=0 or (a.limit and total>=a.limit): break
            rng=random.Random(i+{"train":100000,"val":200000,"test":300000}[split])
            text=f"{rng.choice(TIMES)}, I {rng.choice(ACTIONS)} near the {rng.choice(TOPICS)}. {rng.choice(ENDS)}"
            tid=hashlib.sha256(text.encode()).hexdigest()
            if tid in used: continue
            voice=vs[i%len(vs)]
            group=a.engine+":"+voice
            if group in groups and groups[group]!=split: raise RuntimeError("Group overlap "+group)
            y,sr=synth(text,voice,rng.uniform(.85,1.15))
            y=np.asarray(y,dtype=np.float32)
            if y.ndim!=1 or not np.isfinite(y).all(): continue
            if sr!=16000:
                g=gcd(sr,16000); y=resample_poly(y,16000//g,sr//g)
            if len(y)<64000 or np.sqrt(np.mean(y*y))<.0005 or np.std(y)<.0001 or np.mean(np.abs(y)>=.999)>.05: continue
            pcm=np.clip(np.rint(y*32768),-32768,32767).astype("<i2")
            digest=hashlib.sha256(pcm.tobytes()).hexdigest()
            if digest in existing: continue
            path=dest/(digest+".wav")
            sf.write(path,pcm,16000,subtype="PCM_16")
            done.append(dict(file=path.relative_to(OUT).as_posix(),label=1,split=split,group=group,source=a.engine,voice=voice,text_id=tid,transcript=text,sha256=digest,duration_seconds=len(y)/16000))
            tmp=manifest.with_suffix(".tmp")
            with tmp.open("w",newline="",encoding="utf8") as f:
                w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader(); w.writerows(done)
            for attempt in range(10):
                try: tmp.replace(manifest); break
                except PermissionError:
                    if attempt==9: raise
                    time.sleep(2)
            used.add(tid); existing.add(digest); groups[group]=split
            remaining-=1; total+=1
            print(split,"added",total,"remaining",remaining,voice,flush=True)
        if remaining and not (a.limit and total>=a.limit): raise RuntimeError("Candidate texts exhausted")
    print("Added",total,"recordings",flush=True)
if __name__=="__main__": main()
