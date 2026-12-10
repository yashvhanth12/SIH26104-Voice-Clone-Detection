import argparse,csv,hashlib,itertools,random
from pathlib import Path
import numpy as np
import soundfile as sf
import librosa
from kokoro import KPipeline

ROOT=Path(__file__).resolve().parent
VOICES=["af_heart","af_bella","af_nicole","af_sarah","am_adam","am_michael","bf_emma","bf_isabella","bm_george","bm_lewis"]
SUBJECTS=["public transport","gardening","cooking","reading","walking","learning a language","photography","music","travel","working from home"]
OPEN=["Well, I have been thinking about","Recently I started learning more about","One thing I really enjoy is","I often talk with friends about","I never expected to become interested in","I have always wanted to understand","These days I spend more time on","When I was younger I knew very little about","I find it quite interesting to learn about","My favorite conversation lately has been about"]
END=["It takes patience, but the small improvements make a difference.","There is always something new to discover if you pay attention.","I think the experience is different for everyone.","Sometimes the simplest approach works better than expected.","It is worth trying something different every now and then.","I usually prefer to take my time rather than rush.","The best part is sharing what you learn with other people.","At first it seemed difficult, but eventually it became familiar.","I would like to explore it further when I have some free time.","There are many ways to approach it, and none is perfect."]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--count",type=int,default=1000)
    a=p.parse_args()
    if not 1<=a.count<=1000: raise ValueError("count must be 1..1000")
    out=ROOT/"data_v3"
    dest=out/"synthetic"/"kokoro"
    dest.mkdir(parents=True,exist_ok=True)
    manifest=out/"kokoro_manifest.csv"
    fields=["file","label","split","group","source","voice","text_id","transcript","speed","model","sha256"]
    done={}
    if manifest.exists():
        with manifest.open(encoding="utf8",newline="") as f:
            done={r["text_id"]:r for r in csv.DictReader(f)}
    texts=[" ".join([x,y+".",z]) for x,y,z in itertools.product(OPEN,SUBJECTS,END)]
    rng=random.Random(42)
    rng.shuffle(texts)
    pipelines={}
    for i,text in enumerate(texts[:a.count]):
        voice=VOICES[i%len(VOICES)]
        speed=random.Random(1000+i).uniform(.85,1.15)
        tid=hashlib.sha256(text.encode()).hexdigest()
        path=dest/(tid+".wav")
        if tid in done and path.is_file() and sf.info(path).frames>=64000: continue
        lang="a" if voice.startswith("a") else "b"
        if lang not in pipelines: pipelines[lang]=KPipeline(lang_code=lang,device="cpu")
        parts=[np.asarray(audio) for _,_,audio in pipelines[lang](text,voice=voice,speed=speed)]
        if not parts: raise RuntimeError("No audio generated")
        y=librosa.resample(np.concatenate(parts),orig_sr=24000,target_sr=16000)
        if len(y)<64000 or not np.isfinite(y).all(): raise RuntimeError("Invalid audio")
        pcm=np.clip(np.rint(y*32768),-32768,32767).astype("<i2")
        digest=hashlib.sha256(pcm.tobytes()).hexdigest()
        if any(r["sha256"]==digest and k!=tid for k,r in done.items()): raise RuntimeError("Duplicate audio")
        tmp=path.with_suffix(".tmp.wav")
        sf.write(tmp,pcm,16000,subtype="PCM_16")
        tmp.replace(path)
        done[tid]=dict(file=path.relative_to(out).as_posix(),label=1,split="train",group="kokoro:"+voice,source="kokoro",voice=voice,text_id=tid,transcript=text,speed=speed,model="hexgrad/Kokoro-82M",sha256=digest)
        tmp=manifest.with_suffix(".tmp")
        with tmp.open("w",encoding="utf8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=fields)
            w.writeheader()
            w.writerows(done.values())
        tmp.replace(manifest)
        print(f"{i+1}/{a.count} {voice}",flush=True)
    print("Manifest:",manifest)
if __name__=="__main__": main()
