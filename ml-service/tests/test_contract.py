import io
import wave

import pytest

from ml_service.audio_validation import AudioValidationError, validate_audio_bytes
from ml_service.config import Settings
from ml_service.predictor import ModelUnavailableError, Predictor
from ml_service.preprocessing import (
    TARGET_SAMPLE_RATE,
    extract_features,
    extract_features_from_waveform,
    preprocess_audio,
)
from ml_service.schemas import AI_GENERATED, REAL


def wav_bytes(value: int = 0) -> bytes:
    stream = io.BytesIO()
    with wave.open(stream, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(8000)
        handle.writeframes((value.to_bytes(2, "little", signed=True)) * 80)
    return stream.getvalue()


def test_labels_and_languages_are_explicit():
    assert REAL == 0
    assert AI_GENERATED == 1
    assert validate_audio_bytes(wav_bytes()).container == "wav"


def test_empty_audio_is_rejected():
    with pytest.raises(AudioValidationError):
        validate_audio_bytes(b"")


def test_no_artifact_is_low_quality_and_deterministic():
    predictor = Predictor()
    first = predictor.predict([0.01] * 80, 16000, "a", "Hindi")
    second = predictor.predict([0.01] * 80, 16000, "a", "Hindi")
    assert first == second
    assert first.quality_flag == "model_unavailable"
    assert first.confidence < 0.6
    assert predictor.model_loaded


def test_configured_missing_artifact_never_falls_back(tmp_path):
    predictor = Predictor(Settings(model_artifact=tmp_path / "missing.joblib"))
    with pytest.raises(ModelUnavailableError):
        predictor.predict([0.0] * 80, 16000, "missing", "English")


def test_preprocessing_is_mono_resampled_and_shared():
    stream = io.BytesIO()
    with wave.open(stream, "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(8000)
        handle.writeframes(
            b"".join(
                value.to_bytes(2, "little", signed=True) * 2
                for value in (0, 16384, -16384, 32767)
            )
        )
    data = stream.getvalue()
    processed = preprocess_audio(data)
    assert len(processed) == 8
    assert all(-1.0 <= value <= 1.0 for value in processed)
    assert extract_features(data).values == extract_features_from_waveform(
        list(processed), TARGET_SAMPLE_RATE
    ).values
