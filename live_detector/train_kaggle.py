import argparse
import hashlib
import random
import tempfile
import time
from pathlib import Path
import numpy as np
import soundfile as sf
import librosa
import torch
from kaggle.api.kaggle_api_extended import KaggleApi
from train_cnn_v2 import Net, mel, AudioDataset

ROOT = Path(__file__).resolve().parent
DATASET = "jayjoshi37/deepfake-audio-dataset-fake-vs-real-speech"

def field(obj, *names):
    for name in names:
        value = obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)
        if value is not None:
            return value
    return None

def discover(api, dataset):
    pools = [[], []]
    token = None
    seen = set()
    while True:
        page = api.dataset_list_files(dataset, page_token=token, page_size=200)
        files = field(page, "files", "dataset_files", "datasetFiles")
        if files is None:
            raise RuntimeError("Unknown Kaggle listing response: " + str(type(page)))
        for f in files:
            name = field(f, "name")
            if not name or not name.lower().endswith((".wav", ".flac", ".mp3")):
                continue
            parts = set(name.lower().split("/")[:-1])
            if ("real" in parts) == ("fake" in parts):
                continue
            pools[int("fake" in parts)].append(name)
        token = field(page, "next_page_token", "nextPageToken")
        if not token:
            break
        if token in seen:
            raise RuntimeError("Repeated pagination token")
        seen.add(token)
        if len(seen) % 20 == 0:
            print("Discovered", list(map(len, pools)), flush=True)
    return [sorted(set(p)) for p in pools]

def sample(api, dataset, name, rng, hashes):
    with tempfile.TemporaryDirectory(prefix="aethervoice_") as folder:
        for attempt in range(3):
            try:
                api.dataset_download_file(dataset, name, path=folder, force=True, quiet=True, unzip=True)
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        paths = [p for p in Path(folder).rglob("*") if p.suffix.lower() in (".wav", ".flac", ".mp3")]
        if len(paths) != 1:
            raise ValueError("Expected exactly one audio file")
        x, sr = sf.read(paths[0], dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if sr != 16000:
        x = librosa.resample(x, orig_sr=sr, target_sr=16000)
    if len(x) < 16000 or not np.isfinite(x).all() or np.sqrt(np.mean(x*x)) < .0005:
        raise ValueError("Invalid or short audio")
    digest = hashlib.sha256(np.clip(x*32768,-32768,32767).astype("<i2").tobytes()).hexdigest()
    if digest in hashes:
        raise ValueError("Duplicate audio")
    if len(x) < 64000:
        left = int(rng.integers(0, 64001-len(x)))
        x = np.pad(x, (left, 64000-len(x)-left))
    else:
        start = int(rng.integers(0, len(x)-64000+1))
        x = x[start:start+64000]
    hashes.add(digest)
    return mel(x)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dataset", default=DATASET)
    p.add_argument("--count", type=int, default=1000)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--inspect", action="store_true")
    p.add_argument("--accept-license", action="store_true")
    a = p.parse_args()
    if a.count < 2 or a.count % 2 or a.batch < 2 or a.batch % 2:
        p.error("Count and batch must be positive even integers")
    api = KaggleApi()
    api.authenticate()
    pools = discover(api, a.dataset)
    print("Human / AI file counts:", list(map(len,pools)), flush=True)
    print("Example paths:", [v[:3] for v in pools], flush=True)
    if a.inspect:
        return
    if not a.accept_license:
        p.error("Review dataset license and provenance before training")
    target = a.count // 2
    if min(map(len,pools)) < target:
        raise RuntimeError("Insufficient listed files")
    out = ROOT / "cnn_kaggle_candidate.pt"
    if out.exists():
        raise RuntimeError("Candidate already exists; move it before a new run")
    random.seed(42)
    rng = np.random.default_rng(42)
    torch.manual_seed(42)
    torch.set_num_threads(4)
    for pool in pools:
        random.shuffle(pool)
    it = [iter(v) for v in pools]
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("Device:", device, flush=True)
    model = Net().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=.0001)
    loss = torch.nn.BCEWithLogitsLoss()
    hashes = set()
    counts = [0,0]
    step = 0
    def save():
        tmp = out.with_suffix(".tmp")
        torch.save(dict(model=model.state_dict(), optimizer=opt.state_dict(), counts=counts, step=step, dataset=a.dataset), tmp)
        tmp.replace(out)
    while counts[0] < target:
        n = min(a.batch//2, target-counts[0])
        X, Y = [], []
        for y in (0,1):
            accepted = 0
            while accepted < n:
                name = next(it[y], None)
                if name is None:
                    raise RuntimeError("Exhausted class " + str(y))
                try:
                    X.append(sample(api,a.dataset,name,rng,hashes))
                except Exception as exc:
                    print("Skip",name,str(exc),flush=True)
                    continue
                Y.append(y)
                accepted += 1
        ds = AudioDataset(np.asarray(X),np.asarray(Y),training=True)
        batch = [ds[i] for i in range(len(ds))]
        x = torch.stack([v[0] for v in batch]).to(device)
        y = torch.stack([v[1] for v in batch]).to(device)
        opt.zero_grad(set_to_none=True)
        l = loss(model(x),y)
        l.backward()
        opt.step()
        counts = [c+n for c in counts]
        step += 1
        print("Step",step,"counts",counts,"loss",round(l.item(),5),flush=True)
        if step % 25 == 0:
            save()
    save()
    print("Saved candidate:",out,flush=True)

if __name__ == "__main__":
    main()
