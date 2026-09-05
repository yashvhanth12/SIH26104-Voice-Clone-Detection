"""Small benchmark utility for measuring service predictor latency."""

from __future__ import annotations

import time
from typing import Callable


def benchmark(predict: Callable[[], object], iterations: int = 10) -> dict[str, float]:
    if iterations < 1:
        raise ValueError("iterations must be positive")
    start = time.perf_counter()
    for _ in range(iterations):
        predict()
    elapsed = time.perf_counter() - start
    return {
        "iterations": float(iterations),
        "total_seconds": elapsed,
        "mean_ms": elapsed * 1000 / iterations,
    }
