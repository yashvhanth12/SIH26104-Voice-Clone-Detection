import argparse,csv,hashlib,pathlib,os
from collections import Counter
import librosa,numpy as np,soundfile as sf
ROOT=pathlib.Path(__file__).resolve().parent
BASE=ROOT/'data_v4'
MAN=BASE/'manifest.csv'
FIELDS='file label split group source generator language verification permission original sha256 duration_seconds'.split()
def rows(path):
    if not path.exists(): return []
    with path.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def all_rows():
    for folder in ('data_v2','data_v3','data_v4'):
        for p in sorted((ROOT/folder).glob('*manifest.csv')):
            for r in rows(p): yield p,r
def audit():
    counts=Counter(); seen=set(); missing=0; groups={}
    for p,r in all_rows():
        f=pathlib.Path(r['file'])
        if not f.is_absolute():
            f=next((x for x in (ROOT/f,p.parent/f) if x.exists()),ROOT/f)
        if not f.exists(): missing+=1;continue
        key=str(f.resolve())
        if key in seen: continue
        seen.add(key)
        split=r.get('split') or 'train'
        if p.parent.name=='data_v3' and r.get('source')=='kokoro' and r.get('voice') in ('af_nicole','bm_lewis'): split='val'
        counts[split,int(r['label'])]+=1
        group=r.get('group') or (r.get('source','')+':'+r.get('speaker','') if r.get('speaker') else '')
        if group: groups.setdefault(group,set()).add(split)
    for split in ('train','val','test'):
        h,a=counts[split,0],counts[split,1]
        print(f'{split}: human={h} AI={a} additional AI needed={max(0,h-a)} additional human needed={max(0,a-h)}')
    h=sum(v for (s,l),v in counts.items() if l==0);a=sum(v for (s,l),v in counts.items() if l==1)
    print(f'Total: human={h} AI={a}; gap={abs(h-a)}; missing files={missing}')
    print('Exact group IDs crossing splits:',sum(len(s)>1 for s in groups.values()))
    print('Audit counts unique paths, not cross-corpus acoustic duplicates.')
def add(a):
    if not all(v.strip() for v in (a.group,a.source,a.generator,a.language,a.verification,a.permission)): raise SystemExit('Metadata must not be blank')
    f=pathlib.Path(a.audio).resolve()
    w,_=librosa.load(str(f),sr=16000,mono=True)
    if len(w)<64000 or not np.isfinite(w).all() or np.sqrt(np.mean(w*w))<.0005: raise SystemExit('Audio must contain at least four seconds and sufficient signal')
    pcm=np.clip(np.rint(w*32768),-32768,32767).astype('<i2')
    digest=hashlib.sha256(pcm.tobytes()).hexdigest()
    group=a.group.strip()
    for p,r in all_rows():
        if r.get('sha256')==digest: raise SystemExit('Duplicate PCM hash in '+str(p))
        if r.get('group')==group and (r.get('split') or 'train')!=a.split: raise SystemExit('Group already assigned to another split')
    current=rows(MAN)
    dest=BASE/('synthetic' if a.label else 'human')/(digest+'.wav')
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists(): raise SystemExit('Audio already exists; inspect manifest')
    sf.write(dest,pcm,16000,subtype='PCM_16')
    current.append(dict(file=str(dest),label=a.label,split=a.split,group=group,source=a.source,generator=a.generator,language=a.language,verification=a.verification,permission=a.permission,original=a.original or f.name,sha256=digest,duration_seconds=round(len(pcm)/16000,3)))
    tmp=MAN.with_suffix('.tmp')
    try:
        with tmp.open('w',encoding='utf-8',newline='') as out:
            writer=csv.DictWriter(out,fieldnames=FIELDS);writer.writeheader();writer.writerows(current)
        os.replace(tmp,MAN)
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    print('Imported',dest)
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('audit')
    a=sub.add_parser('add');a.add_argument('audio');a.add_argument('--label',type=int,choices=[0,1],required=True);a.add_argument('--split',choices=['train','val','test'],required=True)
    for k in ('group','source','generator','language','verification','permission'): a.add_argument('--'+k,required=True)
    a.add_argument('--original')
    args=p.parse_args()
    if args.cmd=='audit': audit()
    else: add(args)
if __name__=='__main__': main()
