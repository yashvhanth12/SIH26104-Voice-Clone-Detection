# AetherVoice — voice authenticity research prototype

A React/Vite dashboard and FastAPI WebSocket service for acoustic human versus synthetic speech classification. This is a research prototype, not proof of identity or fraud.

## Local setup
Use Python 3.11, Node.js and FFmpeg. From the repository root run `npm ci`. In `live_detector`, create and activate a virtual environment, install requirements and the additional packages in requirements-v2.txt. Obtain datasets and models separately under their applicable terms (see DATASET_LICENSES.md and THIRD_PARTY_NOTICES.md).

## Training
Run from live_detector:
1. python prepare_dataset.py
2. python train_acoustic_v2.py
3. python train_cnn_v2.py
4. python calibrate_v2.py
5. python evaluate_robustness_v2.py

Optional expansion: run expand_ai.py with --engine kokoro or --engine piper using separately installed generators. Keep evaluation groups isolated. Do not treat repeated evaluation as independent testing.

## Run
Backend: `python -m uvicorn server_v2:app --host 127.0.0.1 --port 8000` from live_detector.
Frontend: `npm run dev` from the repository root. Open localhost:5173 and grant microphone access.

The backend processes 16 kHz mono audio in four-second windows. Scores are raw logits, not probabilities. The dashboard may retain legacy fusion labels. Model weights and datasets are not supplied. Local microphone connection and expanded-dataset performance require verification.

## Rights
See RIGHTS.md, DATASET_LICENSES.md and THIRD_PARTY_NOTICES.md. No blanket license is granted for third-party material or team contributions.
