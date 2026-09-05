"""Configuration loaded from environment variables with explicit CLI-friendly defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _optional_path(value: str | None) -> Path | None:
    return Path(value).expanduser() if value else None


@dataclass(frozen=True)
class Settings:
    model_artifact: Path | None = None
    data_root: Path = Path("data")
    manifest_path: Path | None = None
    max_audio_bytes: int = 25 * 1024 * 1024
    default_language: str = "English"
    cpu_only: bool = True
    allow_mock: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        raw_cpu = os.getenv("CPU_ONLY", "1").strip().lower()
        raw_mock = os.getenv("ALLOW_MOCK_PREDICTOR", "1").strip().lower()
        return cls(
            model_artifact=_optional_path(os.getenv("MODEL_ARTIFACT_PATH")),
            data_root=Path(os.getenv("DATA_ROOT", "data")).expanduser(),
            manifest_path=_optional_path(os.getenv("MANIFEST_PATH")),
            max_audio_bytes=int(os.getenv("MAX_AUDIO_BYTES", str(25 * 1024 * 1024))),
            default_language=os.getenv("DEFAULT_LANGUAGE", "English"),
            cpu_only=raw_cpu not in {"0", "false", "no"},
            allow_mock=raw_mock not in {"0", "false", "no"},
        )

    def resolved_model_artifact(self) -> Path | None:
        return self.model_artifact.resolve() if self.model_artifact else None
