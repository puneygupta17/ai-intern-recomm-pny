"""API response times per endpoint (NFR-01 to NFR-03), for the admin's Analytics tab.

Kept in memory for this process only: the figures start again when the server restarts or wakes from sleep.
The log line of each request (app/core/logging.py) is the longer record.
"""

from __future__ import annotations

import math
import threading
from collections import deque
from datetime import datetime, timezone

from app.core.config import API_PREFIX

SAMPLES_PER_ROUTE = 500  # the newest requests of each endpoint; enough for a steady p95, small in memory
MIN_SAMPLES = 20  # with fewer requests, one slow one would decide the p95
DEFAULT_TARGET_MS = 500  # NFR-02
TARGETS_MS = {("GET", f"{API_PREFIX}/students/me/recommendations"): 2000,  # NFR-01
              ("POST", f"{API_PREFIX}/students/me/resume"): 3000}  # NFR-03


def target_ms(method: str, route: str) -> int:
    return TARGETS_MS.get((method, route), DEFAULT_TARGET_MS)


def percentile(values: list[float], share: float) -> float:
    """Nearest-rank percentile: the smallest value that at least `share` of the values do not exceed."""
    ordered = sorted(values)
    return ordered[max(math.ceil(share * len(ordered)), 1) - 1]


class LatencyMonitor:
    """`route` is the path template (/internships/{internship_id}), so the number of entries stays small."""

    def __init__(self) -> None:
        self.since = datetime.now(timezone.utc)
        self._lock = threading.Lock()
        self._samples: dict[tuple[str, str], deque[tuple[float, bool]]] = {}

    def record(self, method: str, route: str, ms: float, status: int) -> None:
        with self._lock:
            samples = self._samples.setdefault((method, route), deque(maxlen=SAMPLES_PER_ROUTE))
            samples.append((ms, status >= 500))

    def report(self) -> dict:
        """Slowest p95 first. `within_target` is null until an endpoint has MIN_SAMPLES requests."""
        with self._lock:
            copy = {key: list(samples) for key, samples in self._samples.items()}
        rows = []
        for (method, route), samples in copy.items():
            times = [ms for ms, _ in samples]
            p95, target = percentile(times, 0.95), target_ms(method, route)
            rows.append({"method": method, "route": route, "requests": len(samples),
                         "server_errors": sum(failed for _, failed in samples),
                         "p50_ms": round(percentile(times, 0.5), 1), "p95_ms": round(p95, 1), "target_ms": target,
                         "within_target": p95 < target if len(samples) >= MIN_SAMPLES else None})
        rows.sort(key=lambda row: -row["p95_ms"])
        return {"since": self.since, "samples_per_route": SAMPLES_PER_ROUTE, "min_samples": MIN_SAMPLES, "routes": rows}
