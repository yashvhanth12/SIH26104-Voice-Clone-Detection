# Dataset licenses

## Mozilla Common Voice Spontaneous Speech, English
Release: sps-corpus-5.0-2026-09-11. Credit: Mozilla Common Voice and its contributors.
Source: https://commonvoice.mozilla.org/
License: CC0 1.0 Universal — https://creativecommons.org/publicdomain/zero/1.0/
The release README prohibits determining speaker identities. Anonymous identifiers are used only for split isolation. Reported recordings are excluded.

## LibriSpeech ASR corpus
LibriSpeech (c) 2014 by Vassil Panayotov. Subsets: train-clean-100 and dev-clean.
Source: https://www.openslr.org/12/
License: Creative Commons Attribution 4.0 International — https://creativecommons.org/licenses/by/4.0/
Reference: V. Panayotov, G. Chen, D. Povey and S. Khudanpur, "LibriSpeech: An ASR corpus based on public domain audio books", ICASSP 2015.

## Modifications
The importer selects recordings, decodes and resamples to 16 kHz mono PCM WAV, filters short or near-silent recordings and checks exact decoded duplicates. Original recordings remain unchanged. Split assignments and provenance are recorded locally. Training augmentation, if used, is applied separately. No endorsement by dataset creators is implied.
Raw recordings and speaker metadata should not be committed to GitHub. Synthetic sources require separate license review.
