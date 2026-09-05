"""Robustness checks for language and simple audio perturbations."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from .schemas import SUPPORTED_LANGUAGES


def language_coverage(languages: Iterable[str]) -> dict[str, bool]:
    observed = set(languages)
    return {language: language in observed for language in SUPPORTED_LANGUAGES}


def perturbation_suite(
    predict: Callable[[bytes, str], object], audio: bytes, language: str
) -> dict[str, object]:
    variants = {
        "original": audio,
        "truncated": audio[: max(1, len(audio) // 2)],
        "padded": audio + b"\0" * min(128, len(audio)),
    }
    return {name: predict(value, language) for name, value in variants.items()}
