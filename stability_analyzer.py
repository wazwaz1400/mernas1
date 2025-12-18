"""stability_analyzer.py

Constant of 17 Algorithm (ثابت ١٧) as a standalone analysis module.

This module is designed to sit *after* a weight calculation step (e.g. the
Exponential Rank Matrix) and evaluate "Existential Stability" by measuring the
distance to the nearest harmonic (multiple) of 17.

Key idea:
- Work in exact sexagesimal atomic units (fourths) to avoid floating error.
- 1 degree = 60^4 fourth-units.
- 17 degrees = 17 * 60^4 fourth-units (the stability period).

Public API:
- StabilityAnalyzer.analyze(total_weight) -> dict

`total_weight` can be:
- an int: interpreted as total fourth-units
- a dict with keys: degrees, minutes, seconds, thirds, fourths (missing keys default to 0)
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Dict, Literal, Mapping, Optional, Tuple, Union


StabilityClass = Literal[
    "Perfect Equilibrium (Iksir Grade)",
    "Stable Element",
    "Volatile/Reactive",
    "Corrupt Composition",
]


_ATOMIC_BASE = 60
_ATOMIC_DEPTH = 4
_UNITS_PER_DEGREE = _ATOMIC_BASE**_ATOMIC_DEPTH
_PERIOD_UNITS = 17 * _UNITS_PER_DEGREE


def _to_fourth_units(total_weight: Union[int, Mapping[str, Any]]) -> int:
    if isinstance(total_weight, int):
        return max(0, int(total_weight))

    if not isinstance(total_weight, Mapping):
        raise TypeError("total_weight must be an int fourth-units or a mapping of components")

    deg = int(total_weight.get("degrees", 0) or 0)
    mins = int(total_weight.get("minutes", 0) or 0)
    secs = int(total_weight.get("seconds", 0) or 0)
    thirds = int(total_weight.get("thirds", 0) or 0)
    fourths = int(total_weight.get("fourths", 0) or 0)

    # Normalize component ranges loosely (accept out-of-range by carrying).
    # Convert everything into fourth-units.
    u = 0
    u += deg * (_ATOMIC_BASE**4)
    u += mins * (_ATOMIC_BASE**3)
    u += secs * (_ATOMIC_BASE**2)
    u += thirds * _ATOMIC_BASE
    u += fourths
    return max(0, int(u))


@dataclass(frozen=True)
class StabilityReport:
    score: float  # 0..1
    class_name: StabilityClass
    deviation: float  # in degrees
    is_harmonic: bool
    gauge: Dict[str, Any]


class StabilityAnalyzer:
    """Constant of 17 stability analyzer.

    The deviation is measured to the nearest multiple of 17 degrees.
    Score is computed via an exponential penalty: exp(-k * deviation).
    """

    def __init__(self, *, k: float = 0.5) -> None:
        if not (isinstance(k, (int, float)) and float(k) > 0):
            raise ValueError("k must be a positive number")
        self.k = float(k)

    def analyze(self, total_weight: Union[int, Mapping[str, Any]]) -> Dict[str, Any]:
        units = _to_fourth_units(total_weight)

        # Harmonic deviation computed exactly in integer units.
        rem = units % _PERIOD_UNITS
        dev_units = min(rem, _PERIOD_UNITS - rem)
        deviation_deg = float(dev_units) / float(_UNITS_PER_DEGREE)

        is_harmonic = dev_units == 0

        score = math.exp(-self.k * deviation_deg)
        score = float(max(0.0, min(1.0, score)))

        class_name: StabilityClass
        if score > 0.95:
            class_name = "Perfect Equilibrium (Iksir Grade)"
        elif 0.80 <= score <= 0.95:
            class_name = "Stable Element"
        elif 0.50 <= score <= 0.79:
            class_name = "Volatile/Reactive"
        else:
            class_name = "Corrupt Composition"

        # Visualization zones (0..1) -> suitable for a red/yellow/green gauge
        gauge = {
            "value": score,
            "value_percent": score * 100.0,
            "zones": [
                {"from": 0.0, "to": 0.50, "label": "Corrupt", "color": "red"},
                {"from": 0.50, "to": 0.80, "label": "Volatile", "color": "yellow"},
                {"from": 0.80, "to": 0.95, "label": "Stable", "color": "yellowgreen"},
                {"from": 0.95, "to": 1.0, "label": "Iksir", "color": "green"},
            ],
        }

        report = StabilityReport(
            score=score,
            class_name=class_name,
            deviation=deviation_deg,
            is_harmonic=is_harmonic,
            gauge=gauge,
        )

        return {
            "score": report.score,
            "class": report.class_name,
            "deviation": report.deviation,
            "is_harmonic": report.is_harmonic,
            "gauge": report.gauge,
        }


__all__ = ["StabilityAnalyzer", "StabilityReport"]
