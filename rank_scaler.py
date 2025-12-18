"""rank_scaler.py

Exponential Rank Matrix (مصفوفة المراتب) for Jaberean-style sexagesimal weighting.

This module is independent from MawazinEngine's existing rank *amplification* law.
Here we implement the manuscript-style *fractional decay* by position:

For a token sequence L_0..L_{n-1} with base Abjad value V(L_i):

  W = Σ V(L_i) × 60^{-i}  (in degrees)

To avoid floating point, we use atomic units of "fourths":
  1 degree = 60 minutes = 60^2 seconds = 60^3 thirds = 60^4 fourths

So contribution in fourth-units is:
  units_i = V(L_i) × 60^(4-i)                  for i <= 4
  units_i = floor(V(L_i) / 60^(i-4))           for i > 4  (below fourth precision)

Zawa'id shift toggle:
- If apply_zawaid_shift=True, tokens tagged ZIYADA do NOT advance the rank counter.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Literal, Optional, Sequence, Tuple

from mawazin_engine import MawazinEngine


Tag = Literal["ROOT", "ZIYADA"]


_ATOMIC_BASE = 60
_ATOMIC_DEPTH = 4  # fourths
_ATOMIC_PER_DEGREE = _ATOMIC_BASE**_ATOMIC_DEPTH


@dataclass(frozen=True)
class RankedContribution:
    index: int
    letter: str
    abjad: int
    rank_index: int
    tag: Tag
    dropped: bool
    units: int


class RankScaler:
    def __init__(
        self,
        *,
        engine: Optional[MawazinEngine] = None,
        apply_zawaid_shift: bool = True,
    ) -> None:
        self.engine = engine or MawazinEngine(strict=True)
        self.apply_zawaid_shift = bool(apply_zawaid_shift)

    def scale_tokens(self, tokens: Sequence[Dict[str, object]]) -> Tuple[int, List[RankedContribution]]:
        """Compute total weight in atomic fourth-units.

        Tokens are expected to contain at least:
        - norm: normalized Arabic letter
        - tag: ROOT/ZIYADA
        - dropped: bool

        Dropped tokens contribute 0 and do not advance rank.
        """

        rank_i = 0
        total_units = 0
        details: List[RankedContribution] = []

        for idx, t in enumerate(tokens):
            norm = str(t.get("norm") or t.get("char") or "")
            tag: Tag = "ZIYADA" if str(t.get("tag") or "ROOT") == "ZIYADA" else "ROOT"
            dropped = bool(t.get("dropped", False))

            if not norm or dropped:
                details.append(
                    RankedContribution(
                        index=idx,
                        letter=norm,
                        abjad=0,
                        rank_index=rank_i,
                        tag=tag,
                        dropped=True,
                        units=0,
                    )
                )
                continue

            abjad = int(self.engine.letter_value(norm).abjad)
            units = self._contribution_units(abjad, rank_i)
            total_units += units

            details.append(
                RankedContribution(
                    index=idx,
                    letter=norm,
                    abjad=abjad,
                    rank_index=rank_i,
                    tag=tag,
                    dropped=False,
                    units=units,
                )
            )

            # Rank advance rule
            if tag == "ZIYADA" and self.apply_zawaid_shift:
                # Zawa'id acts as a modifier and does not consume the next slot
                continue
            rank_i += 1

        return int(total_units), details

    def scale_text(self, text: str) -> int:
        """Convenience method: iterate engine-normalized letters and scale."""

        # Treat the raw string as ROOT letters; this is for quick experiments.
        tokens = [{"norm": ch, "tag": "ROOT", "dropped": False} for ch in self.engine.iter_letters(text)]
        total, _details = self.scale_tokens(tokens)
        return total

    def format_result(self, total_units: int) -> str:
        """Format an atomic-units total as classical sexagesimal components.

        Output example:
        - "5 Degrees, 30 Minutes"
        - "1 Degrees, 2 Minutes, 0 Seconds" (zeros are omitted by default)
        """

        u = max(0, int(total_units))
        deg = u // (_ATOMIC_BASE**4)
        u %= (_ATOMIC_BASE**4)
        mins = u // (_ATOMIC_BASE**3)
        u %= (_ATOMIC_BASE**3)
        secs = u // (_ATOMIC_BASE**2)
        u %= (_ATOMIC_BASE**2)
        thirds = u // _ATOMIC_BASE
        fourths = u % _ATOMIC_BASE

        parts: List[str] = []

        def add(value: int, singular: str, plural: str) -> None:
            if value == 0:
                return
            parts.append(f"{value} {singular if value == 1 else plural}")

        add(int(deg), "Degree", "Degrees")
        add(int(mins), "Minute", "Minutes")
        add(int(secs), "Second", "Seconds")
        add(int(thirds), "Third", "Thirds")
        add(int(fourths), "Fourth", "Fourths")

        return ", ".join(parts) if parts else "0 Degrees"

    def _contribution_units(self, abjad: int, rank_index: int) -> int:
        # abjad is degrees at rank 0, minutes at rank 1, ...
        i = int(rank_index)
        v = int(max(0, abjad))
        if i <= _ATOMIC_DEPTH:
            return v * (_ATOMIC_BASE ** (_ATOMIC_DEPTH - i))
        # Beyond fourths precision: truncate toward 0
        denom_pow = i - _ATOMIC_DEPTH
        denom = _ATOMIC_BASE**denom_pow
        return v // denom


__all__ = ["RankScaler", "RankedContribution"]
