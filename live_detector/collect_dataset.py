"""Collect a small English-first corpus; requires network and FFmpeg."""
import asyncio, csv, pathlib, subprocess
import edge_tts
from datasets import load_dataset, Audio
import soundfile as sf
ROOT=pathlib.Path(__file__).resolve().parent
DATA=ROOT/'data'
async def main():
    DATA.mkdir(exist_ok=True)
    rows=[]
    ds=load_dataset('openslr/librispeech_asr','clean',split='train.100',streaming=True,trust_remote_code=True)
    ds=ds.cast_column('audio',Audio(sampling_rate=16000))
    for i,r in enumerate(ds.take(400)):
        p=DATA/f'human_{i}.wav'
        sf.write(p,r['audio']['array'],16000)
        rows.append([p.name,0,str(r['speaker_id']),'librispeech',str(r['id'])])
        voice=['en-IN-NeerjaNeural','en-IN-PrabhatNeural','en-US-AriaNeural','en-GB-RyanNeural'][i%4]
        q=DATA/f'ai_{i}.mp3'
        await edge_tts.Communicate(r['text'],voice).save(str(q))
        rows.append([q.name,1,voice,'edge',str(r['id'])])
    with (DATA/'manifest.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f);w.writerow(['file','label','speaker','source','text_id']);w.writerows(rows)
if __name__=='__main__': asyncio.run(main())
