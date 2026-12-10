"""Evaluate official AASIST checkpoint on labeled local recordings.
Clone upstream clovaai/aasist into vendor/aasist first. CSV: file,label (0 human, 1 synthetic).
Use independent recordings, not the baseline training corpus.
"""
import argparse
import csv
import importlib.util
import json
from pathlib import Path
import time
import numpy as np
import librosa
import torch
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parent

class Detector:
    def __init__(self):
        root = ROOT / "vendor" / "aasist"
        config = json.loads((root / "config/AASIST.conf").read_text())
        spec = importlib.util.spec_from_file_location("upstream_aasist", root / "models/AASIST.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = module.Model(config["model_config"]).to(self.device)
        self.model.load_state_dict(torch.load(root / "models/weights/AASIST.pth", map_location=self.device, weights_only=True))
        self.model.eval()

    @torch.inference_mode()
    def score(self, y):
        n = 64600
        y = np.asarray(y, dtype=np.float32)
        if len(y) < 16000 or not np.isfinite(y).all():
            raise ValueError("Need at least one second of valid audio")
        y = np.tile(y, int(np.ceil(n / len(y))))[:n]
        _, logits = self.model(torch.from_numpy(y.copy()).unsqueeze(0).to(self.device))
        return float((logits[0, 0] - logits[0, 1]).cpu())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    detector = Detector()
    print("Device:", detector.device, flush=True)
    rows = list(csv.DictReader(args.manifest.open(encoding="utf-8-sig")))
    results = []
    for row in rows:
        path = args.manifest.parent / row["file"]
        y, _ = librosa.load(path, sr=16000, mono=True)
        start = time.perf_counter()
        chunks = [y[i:i+64600] for i in range(0, len(y), 64600) if len(y[i:i+64600]) >= 16000]
        scores = [detector.score(c) for c in chunks if np.sqrt(np.mean(c*c)) >= 0.0005]
        if not scores:
            print("Skipped insufficient audio:", path, flush=True)
            continue
        result = {"file": str(path), "label": int(row["label"]), "spoof_margin": float(np.median(scores)), "seconds": time.perf_counter()-start}
        results.append(result)
        print(result, flush=True)
    report = {"results": results, "skipped": len(rows)-len(results)}
    if len({r["label"] for r in results}) == 2:
        report["recording_auc"] = roc_auc_score([r["label"] for r in results], [r["spoof_margin"] for r in results])
    (ROOT / "aasist_evaluation.json").write_text(json.dumps(report, indent=2))
    print("Recording AUC:", report.get("recording_auc", "requires both classes"))
if __name__ == "__main__":
    main()
