"""Resumable paired corpus. Requires network; legacy files are never overwritten."""
import asyncio, csv, pathlib, time
import numpy as np
import soundfile as sf
import librosa
import edge_tts
from datasets import load_dataset, Audio

ROOT = pathlib.Path(__file__).resolve().parent
LEGACY = ROOT / 'data'
DATA = ROOT / 'data_v2'
REV = '71cacbfb7e2354c4226d01e70d77d5fca3d04ba1'
VOICES = ['en-IN-NeerjaNeural','en-IN-PrabhatNeural','en-US-AriaNeural','en-GB-RyanNeural']
FIELDS = ['file','label','speaker','source','text_id']

def read_audio(p):
    try:
        y, sr = librosa.load(p, sr=16000, mono=True)
        if len(y) >= 64000 and np.isfinite(y).all() and np.max(np.abs(y)) > 0.001:
            return y
    except Exception:
        pass
    return None

def write_audio(p, y):
    tmp = p.with_suffix('.tmp.wav')
    sf.write(tmp, y, 16000)
    tmp.replace(p)

def save(rows):
    tmp = DATA / 'manifest.tmp'
    with tmp.open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(DATA / 'manifest.csv')

async def generate(text, voice, p):
    tmp = p.with_suffix('.tmp.mp3')
    for attempt in range(5):
        try:
            tmp.unlink(missing_ok=True)
            await asyncio.wait_for(edge_tts.Communicate(text, voice).save(str(tmp)), timeout=45)
            y = read_audio(tmp)
            if y is None:
                raise ValueError('Invalid or shorter than four seconds')
            write_audio(p, y)
            return True
        except Exception as e:
            print(f'  attempt {attempt+1}/5: {e}', flush=True)
            if attempt < 4:
                await asyncio.sleep(2**attempt)
        finally:
            tmp.unlink(missing_ok=True)
    return False

async def main():
    DATA.mkdir(exist_ok=True)
    manifest = DATA / 'manifest.csv'
    rows = []
    if manifest.exists():
        with manifest.open(encoding='utf8', newline='') as f:
            rows = list(csv.DictReader(f))
    completed = {}
    for row in rows:
        completed.setdefault(row['text_id'], []).append(row)
    rows = [r for pair in completed.values() if len(pair)==2 and {r['label'] for r in pair}=={'0','1'} and all(read_audio(DATA/r['file']) is not None for r in pair) for r in pair]
    done = {r['text_id'] for r in rows}
    save(rows)
    start = time.monotonic()
    initial = len(done)
    print(f'Resuming with {initial}/400 verified pairs', flush=True)
    if initial >= 400:
        return
    ds = load_dataset('openslr/librispeech_asr','clean',split='train.100',streaming=True,revision=REV,trust_remote_code=True)
    ds = ds.cast_column('audio', Audio(sampling_rate=16000))
    counts = {}
    index = 0
    for r in ds:
        speaker = str(r['speaker_id'])
        if counts.get(speaker,0)>=10:
            continue
        y = np.asarray(r['audio']['array'])
        if y.size<64000:
            continue
        counts[speaker] = counts.get(speaker,0)+1
        i = index
        index += 1
        tid = str(r['id'])
        if tid in done:
            continue
        voice = VOICES[int(speaker)%4]
        p = DATA / f'human_{tid}.wav'
        q = DATA / f'ai_{tid}.wav'
        # Legacy MP3s have no provenance manifest. Do not silently assign labels
        # or transcripts to them. Reuse human audio only if PCM matches exactly.
        old = LEGACY / f'human_{i}.wav'
        if old.exists():
            try:
                a, sr = sf.read(old, dtype='int16')
                expected = np.clip(np.floor(y*32768),-32768,32767).astype(np.int16)
                if sr==16000 and a.shape==expected.shape and np.array_equal(a,expected):
                    y = a.astype(np.float32)/32768
            except Exception:
                pass
        print(f'Collecting {len(done)+1}/400 (source index {i}, {voice})', flush=True)
        if not await generate(r['text'],voice,q):
            print('Skipping failed pair; it can be retried on next run.', flush=True)
            continue
        write_audio(p,y)
        rows.extend([dict(zip(FIELDS,[p.name,'0',speaker,'librispeech',tid])),
                     dict(zip(FIELDS,[q.name,'1',voice,'edge',tid]))])
        save(rows)
        done.add(tid)
        elapsed = time.monotonic()-start
        eta = elapsed/max(1,len(done)-initial)*(400-len(done))
        print(f'{len(done)}/400 pairs | {len(done)/4:.1f}% | ETA {eta/60:.1f} min',flush=True)
        if len(done)>=400:
            break
    print(f'Saved {len(done)} pairs to {manifest}',flush=True)

if __name__=='__main__':
    asyncio.run(main())
