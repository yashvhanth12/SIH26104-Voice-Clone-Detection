"""Generate the SIH26104 M1 architecture and implementation status PDF."""

from pathlib import Path
import textwrap

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "SIH26104_M1_Architecture_and_Status.pdf"


def text_page(pdf: PdfPages, title: str, sections: list[tuple[str, str]]) -> None:
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.patch.set_facecolor("white")
    y = 0.94
    fig.text(0.07, y, title, fontsize=20, weight="bold", color="#16324F")
    y -= 0.06
    for heading, body in sections:
        fig.text(0.07, y, heading, fontsize=12, weight="bold", color="#246A73")
        y -= 0.028
        for paragraph in body.split("\n"):
            lines = textwrap.wrap(paragraph, width=91)
            for line in lines:
                fig.text(0.08, y, line, fontsize=9.5, color="#222222")
                y -= 0.021
            y -= 0.012
    fig.text(0.07, 0.035, "SIH26104 | Member 1 AI/ML Lead | Status date: 2026-09-05", fontsize=8, color="#666666")
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


def architecture_page(pdf: PdfPages) -> None:
    fig, ax = plt.subplots(figsize=(11.69, 8.27))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 8)
    ax.axis("off")
    ax.text(0.4, 7.45, "SIH26104 Member 1 AI/ML Architecture", fontsize=20, weight="bold", color="#16324F")

    boxes = [
        (0.5, 5.6, 2.1, 1.0, "Member 2 DSP\n16 kHz mono chunks"),
        (3.1, 5.6, 2.1, 1.0, "ML API\nPOST /predict"),
        (5.7, 5.6, 2.1, 1.0, "Input validation\nwaveform + schema"),
        (8.3, 5.6, 3.0, 1.0, "Predictor\nmodel loaded once"),
        (8.3, 3.8, 3.0, 1.0, "Output\nprobability + label"),
        (5.7, 3.8, 2.1, 1.0, "Member 3 Backend\nrisk engine"),
        (0.5, 1.8, 2.3, 1.0, "IndicTTS\nprimary training"),
        (3.4, 1.8, 2.3, 1.0, "Inspect + manifest\nlabels/languages/audio"),
        (6.3, 1.8, 2.3, 1.0, "Speaker-aware split\ntrain/val/test"),
        (9.2, 1.8, 2.1, 1.0, "Train/evaluate\nversion artifact"),
        (0.5, 0.35, 3.0, 0.8, "ASVspoof 2021 DF\nOOD evaluation only"),
        (4.2, 0.35, 3.0, 0.8, "Docs + tests\ncontract and handoff"),
    ]
    for x, y, w, h, label in boxes:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.08",
                                    facecolor="#E8F1F2", edgecolor="#246A73", linewidth=1.4))
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=9)

    arrows = [
        ((2.6, 6.1), (3.1, 6.1)), ((5.2, 6.1), (5.7, 6.1)),
        ((7.8, 6.1), (8.3, 6.1)), ((9.8, 5.6), (9.8, 4.8)),
        ((8.3, 4.3), (7.8, 4.3)), ((6.3, 3.8), (6.3, 2.8)),
        ((2.8, 2.3), (3.4, 2.3)), ((5.7, 2.3), (6.3, 2.3)),
        ((8.6, 2.3), (9.2, 2.3)),
    ]
    for start, end in arrows:
        ax.annotate("", xy=end, xytext=start, arrowprops={"arrowstyle": "->", "color": "#D06B32", "lw": 1.6})
    ax.text(0.5, 7.0, "Production path: DSP -> validation -> one-load predictor -> structured result -> Backend",
            fontsize=10, color="#D06B32")
    ax.text(0.5, 3.15, "Data path: primary metadata/audio -> inspection -> leakage-safe splits -> experiments",
            fontsize=10, color="#D06B32")
    ax.text(7.7, 0.65, "No frontend direct access; Backend owns risk levels.", fontsize=9, color="#555555")
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    with PdfPages(OUTPUT) as pdf:
        architecture_page(pdf)
        text_page(pdf, "What was implemented", [
            ("Service boundary", "Created a FastAPI service with GET /health and POST /predict. The service accepts a frozen 16 kHz mono float waveform contract and returns chunk_id, synthetic_probability, label, confidence, model_version, features_version, language, and quality_flag."),
            ("Inference", "Predictor loads a configured joblib/pickle estimator once per process under a lock. Missing configured artifacts fail explicitly with HTTP 503. Without an artifact, only a deterministic low-confidence test fallback is allowed and is marked model_unavailable."),
            ("Data pipeline", "Added dataset inspection, manifest generation, and speaker-aware split scripts. Labels are explicit REAL=0 and AI_GENERATED=1. English, Hindi, and Tamil are the supported metadata values. ASVspoof is kept OOD-only."),
            ("ML modules", "Added deterministic baseline features, optional CPU baseline training, evaluation, robustness, benchmarking, and versioned metadata helpers. Large models are not downloaded automatically."),
            ("Quality and documentation", "Added contract tests, API tests, model/data/contract documentation, requirements files, README instructions, and PLAN_M1.md."),
        ])
        text_page(pdf, "Current difficulties and limitations", [
            ("Dataset is not yet available", "The workspace contains the IndicTTS download guide, not the actual audio and metadata. Therefore the real schema, label values, language spellings, speaker fields, corrupt files, class balance, split counts, and dataset report cannot yet be verified."),
            ("No trained production model", "There is no trained checkpoint or fine-tuning result. The shipped fallback is deliberately not evidence of detection quality and must not be presented as accuracy."),
            ("CPU-only hardware", "The available laptop has an Intel i5-1334U, 16 GB RAM, and Intel Iris Xe graphics without CUDA. Large pretrained encoder fine-tuning may be too slow locally; production inference must be benchmarked on the target environment."),
            ("Audio contract migration", "The service now follows the requested waveform/sample_rate/chunk_id contract. Member 2 must provide normalized mono float chunks at exactly 16 kHz; resampling and DSP remain outside this service."),
            ("OOD archive size", "The ASVspoof archive is approximately 8.6 GB. It remains separate and was not unpacked or mixed into training. Storage and extraction time may affect robustness evaluation."),
        ])
        text_page(pdf, "Next steps before final M1 completion", [
            ("1. Supply data", "Download/extract IndicTTS audio and metadata and provide its root path. Keep ASVspoof at D:\\SIH_AIML\\ASVspoof2021_DF_eval_part00.tar.gz as a separate OOD resource."),
            ("2. Verify", "Run inspect_dataset.py, confirm label semantics and exact English/Hindi/Tamil values, then generate and review the manifest and speaker-aware splits."),
            ("3. Train and evaluate", "Train the lightweight baseline first, then fine-tune a suitable pretrained encoder only if CPU/runtime constraints permit. Report held-out overall and per-language metrics, threshold, confusion matrix, robustness, and latency."),
            ("4. Handoff", "Start the service with `python -m uvicorn ml_service.api:app --host 0.0.0.0 --port 8000` from ml-service. Member 3 calls POST /predict; Member 2 supplies the agreed waveform; Member 6 receives artifact and benchmark metadata."),
        ])
    print(OUTPUT)


if __name__ == "__main__":
    main()
