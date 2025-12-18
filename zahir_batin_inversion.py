"""zahir_batin_inversion.py

The Zahir–Batin Inversion Engine (محرك الانعكاس الجوهري)

Principle of Complementary Opposites (مبدأ الأضداد المتكاملة):
- The magnitude (شدّة المقدار) is conserved.
- Only polarity (القطبية/الصفة) is inverted:
    Heat  <-> Cold
    Dry   <-> Moist (Humidity)

This module provides:
- DualNatureProfile: a dual container holding manifest and hidden state vectors.
- derive_hidden_essence: exact complementary inversion (swap opposites).
- calculate_divergence: detect "Great Divergence" candidates.
- mirror_chart_data: prepare butterfly/mirror chart payload.
- example_gold: a concrete example using the engine's "Gold" (ذهب).

Notes:
- The engine's canonical natures are: heat, cold, dryness, humidity.
- For exactness, the internal representation uses integer fourth-units
  (see Sexagesimal.total_fourth_units).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Mapping, MutableMapping, Optional, Tuple, Union

from mawazin_engine import MawazinEngine, Sexagesimal


NatureValue = Union[int, Sexagesimal]


_NATURES: Tuple[str, ...] = ("heat", "cold", "dryness", "humidity")
_OPPOSITES: Dict[str, str] = {
    "heat": "cold",
    "cold": "heat",
    "dryness": "humidity",
    "humidity": "dryness",
}


def _to_units(value: NatureValue) -> int:
    if isinstance(value, Sexagesimal):
        return int(value.total_fourth_units)
    return int(value)


def _ensure_vector_units(weights: Mapping[str, NatureValue]) -> Dict[str, int]:
    out: Dict[str, int] = {k: 0 for k in _NATURES}
    for k in _NATURES:
        if k in weights:
            out[k] = _to_units(weights[k])
    return out


def derive_hidden_essence(manifest_weights: Mapping[str, NatureValue]) -> Dict[str, int]:
    """Derive the Hidden vector from the Manifest vector.

    Logic: exact inverse complement with conserved magnitude.
    """

    m = _ensure_vector_units(manifest_weights)
    h: Dict[str, int] = {k: 0 for k in _NATURES}
    for k, v in m.items():
        h[_OPPOSITES[k]] = int(v)
    return h


def _share(units: Mapping[str, int], keys: Tuple[str, ...]) -> float:
    total = float(sum(int(units[k]) for k in _NATURES))
    if total <= 0:
        return 0.0
    return float(sum(int(units[k]) for k in keys)) / total


def calculate_divergence(
    manifest: Mapping[str, NatureValue],
    hidden: Mapping[str, NatureValue],
    *,
    threshold: float = 0.80,
) -> Dict[str, object]:
    """Detect the "Great Divergence" between Manifest and Hidden.

    Rule:
    - If Manifest is > threshold cold+dryness (stone-like)
      AND Hidden is > threshold heat+humidity (life-like), flag.
    """

    m = _ensure_vector_units(manifest)
    h = _ensure_vector_units(hidden)

    m_stone = _share(m, ("cold", "dryness"))
    h_life = _share(h, ("heat", "humidity"))

    flagged = bool((m_stone > threshold) and (h_life > threshold))

    return {
        "threshold": float(threshold),
        "manifest_cold_dry_share": round(m_stone * 100.0, 2),
        "hidden_heat_moist_share": round(h_life * 100.0, 2),
        "flagged": flagged,
        "label": "Philosopher's Stone Candidate" if flagged else "none",
    }


def mirror_chart_data(
    manifest: Mapping[str, NatureValue],
    hidden: Mapping[str, NatureValue],
) -> Dict[str, object]:
    """Prepare a Mirror/Butterfly chart payload.

    Convention:
    - Left side (manifest): negative values
    - Right side (hidden): positive values

    Returned keys are intentionally generic so the UI layer can render
    with any charting library.
    """

    m = _ensure_vector_units(manifest)
    h = _ensure_vector_units(hidden)

    labels = list(_NATURES)
    manifest_values = [-int(m[k]) for k in labels]
    hidden_values = [int(h[k]) for k in labels]

    return {
        "labels": labels,
        "left": {"name": "manifest", "values": manifest_values},
        "right": {"name": "hidden", "values": hidden_values},
    }


@dataclass(frozen=True)
class DualNatureProfile:
    """Dual container holding Manifest and Hidden state."""

    manifest_state_units: Dict[str, int]
    hidden_state_units: Dict[str, int]

    @classmethod
    def from_manifest(cls, manifest_weights: Mapping[str, NatureValue]) -> "DualNatureProfile":
        m = _ensure_vector_units(manifest_weights)
        h = derive_hidden_essence(m)
        return cls(manifest_state_units=m, hidden_state_units=h)

    @classmethod
    def from_engine_result(
        cls,
        result: Mapping[str, object],
        *,
        use_weighted_totals: bool = True,
    ) -> "DualNatureProfile":
        """Build a profile from MawazinEngine.total_balance() output.

        use_weighted_totals=True uses the rank-scaled totals (res['totals']).
        use_weighted_totals=False uses physical totals before rank scaling.
        """

        key = "totals" if use_weighted_totals else "physical_totals"
        totals = result.get(key)
        if not isinstance(totals, Mapping):
            raise TypeError(f"Expected result['{key}'] to be a mapping")

        m: Dict[str, int] = {k: 0 for k in _NATURES}
        for nature in _NATURES:
            entry = totals.get(nature)
            if not isinstance(entry, Mapping):
                raise TypeError(f"Expected result['{key}']['{nature}'] to be a mapping")
            value = entry.get("value")
            if not isinstance(value, Sexagesimal):
                raise TypeError(f"Expected Sexagesimal at result['{key}']['{nature}']['value']")
            m[nature] = int(value.total_fourth_units)

        h = derive_hidden_essence(m)
        return cls(manifest_state_units=m, hidden_state_units=h)

    def divergence(self, *, threshold: float = 0.80) -> Dict[str, object]:
        return calculate_divergence(self.manifest_state_units, self.hidden_state_units, threshold=threshold)

    def mirror_data(self) -> Dict[str, object]:
        return mirror_chart_data(self.manifest_state_units, self.hidden_state_units)


def example_gold(*, engine: Optional[MawazinEngine] = None) -> Dict[str, object]:
    """Concrete example using "Gold" (ذهب) mapped in the engine."""

    eng = engine or MawazinEngine(strict=True)
    # In this codebase, the Arabic canonical name for Gold is "ذهب".
    res = eng.total_balance("ذهب", detailed=False)

    profile = DualNatureProfile.from_engine_result(res, use_weighted_totals=True)

    divergence = profile.divergence(threshold=0.80)

    return {
        "input": "Gold",
        "arabic": "ذهب",
        "engine_warnings": res.get("warnings", []),
        "manifest_units": dict(profile.manifest_state_units),
        "hidden_units": dict(profile.hidden_state_units),
        "divergence": divergence,
        "mirror": profile.mirror_data(),
    }


if __name__ == "__main__":
    payload = example_gold()
    print(payload)
