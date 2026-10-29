from __future__ import annotations

import time
from collections import deque

import numpy as np

STARTED = time.time()
WINDOW = 500
_latencies: deque[float] = deque(maxlen=WINDOW)
_counts = {"requests_total": 0, "errors_total": 0}


def record(path: str, status: int, ms: float) -> None:
    if path.startswith("/api/v2/health"):
        return
    _counts["requests_total"] += 1
    if status >= 500:
        _counts["errors_total"] += 1
    if path.startswith("/api/"):
        _latencies.append(ms)


def snapshot() -> dict:
    lat = np.array(_latencies) if _latencies else None
    return {
        "uptime_s": round(time.time() - STARTED, 1),
        **_counts,
        "latency_ms": None if lat is None else {
            "p50": round(float(np.percentile(lat, 50)), 2),
            "p95": round(float(np.percentile(lat, 95)), 2),
            "max": round(float(lat.max()), 2),
            "samples": int(len(lat)),
            "window": WINDOW,
        },
    }
