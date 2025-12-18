"""mawazin_engine.py

Level 1 Core Calculation Engine for "Ilm al-Mawazin" (Science of Balances).

This module implements:
- Sexagesimal (base-60) arithmetic up to Fourths (Rawabi) precision.
- Arabic string handling (UTF-8), normalization, and safe tokenization.
- The Four Natures mapping (Heat/Cold/Dryness/Humidity).
- A comprehensive mapping for the 28 Arabic letters to manuscript-style values
    represented as degrees and sub-units.

Manuscript table (Level 1):
--------------------------
This repository implements the 28-letter mapping as provided by the user (Abjad
magnitudes) and converts them to a sexagesimal Deg/Min form by:

    degrees = value // 60
    minutes = value % 60

Subminute components (seconds/thirds/fourths) default to 0 for Level 1, but the
Sexagesimal arithmetic supports them for future levels.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import unicodedata


# Manuscript anchors (Kitab al-Hasil)
# - Pages 4–6: the 28 letters and their Four Natures grouping
# - Pages 9–10: sexagesimal precision (Degree/Minute/Second/Third/Fourth)
# - Page 11: Seven Metals (reference points)
MANUSCRIPT_PAGES = {
    "letters_and_natures": "4-6",
    "precision_levels": "9-10",
    "seven_metals": "11",
}


SEVEN_METALS: Tuple[str, ...] = (
    "Gold",
    "Silver",
    "Copper",
    "Iron",
    "Mercury",
    "Lead",
    "Tin (Asrub)",
)


# Canonical Arabic names for the Seven Metals.
# These are used to derive their profiles using the same 28-letter/natures tables.
SEVEN_METALS_AR: Dict[str, str] = {
    "Gold": "ذهب",
    "Silver": "فضة",
    "Copper": "نحاس",
    "Iron": "حديد",
    "Mercury": "زئبق",
    "Lead": "رصاص",
    "Tin": "أسرب",
}


# Ref: Kitab al-Hasil, Page 11 (Metals)
# Normalized nature profiles [heat, cold, dryness, humidity].
SEVEN_METALS_VECTORS: Dict[str, Tuple[str, Tuple[float, float, float, float]]] = {
    "Gold": ("الذهب", (0.25, 0.25, 0.25, 0.25)),
    "Silver": ("الفضة", (0.15, 0.35, 0.15, 0.35)),
    "Copper": ("النحاس", (0.40, 0.10, 0.40, 0.10)),
    "Iron": ("الحديد", (0.20, 0.10, 0.60, 0.10)),
    "Mercury": ("الزئبق", (0.10, 0.20, 0.10, 0.60)),
    "Lead": ("الرصاص", (0.10, 0.40, 0.40, 0.10)),
    "Tin": ("الأسرب", (0.10, 0.30, 0.10, 0.50)),
}


# Four Natures letter sets (Kitab al-Hasil, pages 4–6)
HEAT_LETTERS: Tuple[str, ...] = ("ا", "ه", "ط", "م", "ف", "ش", "ذ")
COLD_LETTERS: Tuple[str, ...] = ("ب", "و", "ي", "ن", "ص", "ت", "ض")
DRYNESS_LETTERS: Tuple[str, ...] = ("ج", "ز", "ك", "س", "ق", "ث", "ظ")
HUMIDITY_LETTERS: Tuple[str, ...] = ("د", "ح", "ل", "ع", "ر", "خ", "غ")


@dataclass(frozen=True, order=True)
class Sexagesimal:
    """A base-60 number with Seconds (Thawani), Thirds (Thawalith), and Fourths (Rawabi).

        Representation (base-60):
            - 1 degree = 60 minutes
            - 1 minute = 60 seconds
            - 1 second = 60 thirds
            - 1 third  = 60 fourths

        Numeric interpretation:
            Total = Deg + Min/60 + Sec/3600 + Third/216000 + Fourth/12960000

        The internal canonical form is always normalized:
            minutes, seconds, thirds, fourths in [0, 59]
            degrees >= 0 (for Level 1)

        This class is intentionally minimal but scalable for future levels.
    """

    degrees: int
    minutes: int = 0
    seconds: int = 0
    thirds: int = 0
    fourths: int = 0

    def __post_init__(self) -> None:
        if self.degrees < 0:
            raise ValueError("degrees must be >= 0")
        if not (0 <= self.minutes <= 59):
            raise ValueError("minutes must be in [0, 59]")
        if not (0 <= self.seconds <= 59):
            raise ValueError("seconds must be in [0, 59]")
        if not (0 <= self.thirds <= 59):
            raise ValueError("thirds must be in [0, 59]")
        if not (0 <= self.fourths <= 59):
            raise ValueError("fourths must be in [0, 59]")

    @staticmethod
    def from_total_fourth_units(total_units: int) -> "Sexagesimal":
        """Create a Sexagesimal value from the smallest unit: fourths (Rawabi).

        1 degree = 60^4 fourths.
        """
        if total_units < 0:
            raise ValueError("total_units must be >= 0")
        thirds_total, fourths = divmod(total_units, 60)
        seconds_total, thirds = divmod(thirds_total, 60)
        minutes_total, seconds = divmod(seconds_total, 60)
        degrees, minutes = divmod(minutes_total, 60)
        return Sexagesimal(
            degrees=degrees,
            minutes=minutes,
            seconds=seconds,
            thirds=thirds,
            fourths=fourths,
        )

    @property
    def total_fourth_units(self) -> int:
        return (
            (
                (
                    (
                        (self.degrees * 60 + self.minutes) * 60 + self.seconds
                    )
                    * 60
                    + self.thirds
                )
                * 60
                + self.fourths
            )
        )

    def to_degrees_float(self) -> float:
        """Return the numeric value in degrees as a float."""
        # Total = Deg + Min/60 + Sec/3600 + Third/216000 + Fourth/12960000
        return (
            float(self.degrees)
            + (float(self.minutes) / 60.0)
            + (float(self.seconds) / 3600.0)
            + (float(self.thirds) / 216000.0)
            + (float(self.fourths) / 12960000.0)
        )

    def __add__(self, other: "Sexagesimal") -> "Sexagesimal":
        return Sexagesimal.from_total_fourth_units(self.total_fourth_units + other.total_fourth_units)

    def __sub__(self, other: "Sexagesimal") -> "Sexagesimal":
        if self.total_fourth_units < other.total_fourth_units:
            raise ValueError("result would be negative")
        return Sexagesimal.from_total_fourth_units(self.total_fourth_units - other.total_fourth_units)

    def to_components(self) -> Tuple[int, int, int, int, int]:
        return (self.degrees, self.minutes, self.seconds, self.thirds, self.fourths)

    def format(self, *, include_subminutes: bool = True) -> str:
        """Human-friendly formatting.

        - When include_subminutes is False: 2° 05'
        - When include_subminutes is True:  2° 05' 03\" 12:34

        (12 are thirds and 34 are fourths).
        """
        if not include_subminutes or (self.seconds == 0 and self.thirds == 0 and self.fourths == 0):
            return f"{self.degrees}° {self.minutes:02d}'"
        return (
            f"{self.degrees}° {self.minutes:02d}' "
            f"{self.seconds:02d}\" {self.thirds:02d}:{self.fourths:02d}"
        )


@dataclass(frozen=True)
class LetterValue:
    """Per-letter value record.

    - abjad: conventional integer magnitude used as a default reference
    - sexagesimal: manuscript-style value in Deg/Min/Sec/Third/Fourth
    """

    abjad: int
    sexagesimal: Sexagesimal


class KingdomType(str, Enum):
    """Existential context (المواليد الثلاثة)."""

    ANIMAL = "animal"
    PLANT = "plant"
    MINERAL = "mineral"


class KingdomStrategy:
    type: KingdomType

    def factors(self) -> Dict[str, float]:
        raise NotImplementedError


class PlantStrategy(KingdomStrategy):
    type = KingdomType.PLANT

    def factors(self) -> Dict[str, float]:
        return {"heat": 1.0, "cold": 1.0, "dryness": 1.0, "humidity": 1.0}


class AnimalStrategy(KingdomStrategy):
    type = KingdomType.ANIMAL

    def factors(self) -> Dict[str, float]:
        return {"heat": 1.2, "cold": 1.0, "dryness": 1.0, "humidity": 1.2}


class MineralStrategy(KingdomStrategy):
    type = KingdomType.MINERAL

    def factors(self) -> Dict[str, float]:
        # Mineral/stone: increases cold+dryness, suppresses heat.
        return {"heat": 0.8, "cold": 1.5, "dryness": 1.5, "humidity": 1.0}


_KINGDOM_STRATEGIES: Dict[str, KingdomStrategy] = {
    "plant": PlantStrategy(),
    "animal": AnimalStrategy(),
    "mineral": MineralStrategy(),
    # Backward-compat alias used by UI
    "stone": MineralStrategy(),
}


def _kingdom_factors_for(kingdom: str) -> Dict[str, float]:
    k = str(kingdom or "").strip().lower()
    strat = _KINGDOM_STRATEGIES.get(k) or _KINGDOM_STRATEGIES["plant"]
    return strat.factors()


# Ref: Kitab al-Hasil, Page 9 (Kingdom Matrix / المواليد الثلاثة)
# Domain factors applied to the Four Natures.
KINGDOM_FACTORS: Dict[str, Dict[str, float]] = {k: _kingdom_factors_for(k) for k in _KINGDOM_STRATEGIES.keys()}


# Ref: Kitab al-Hasil, Page 3 (Law of Catalytic Increment / الحروف الزوائد)
# Ten catalyst letters: {ا، ل، ي، هـ، و، ن، س، م، ح، د}
# Engine uses normalized base letters, so "هـ" is represented as "ه".
ZAWAID_LETTERS: Tuple[str, ...] = ("ا", "ل", "ي", "ه", "و", "ن", "س", "م", "ح", "د")
CATALYTIC_BONUS = Sexagesimal(0, 6, 0, 0, 0)


_ABJAD_VALUES: Dict[str, int] = {
    "ا": 1,
    "ب": 2,
    "ج": 3,
    "د": 4,
    "ه": 5,
    "و": 6,
    "ز": 7,
    "ح": 8,
    "ط": 9,
    "ي": 10,
    "ك": 20,
    "ل": 30,
    "م": 40,
    "ن": 50,
    "س": 60,
    "ع": 70,
    "ف": 80,
    "ص": 90,
    "ق": 100,
    "ر": 200,
    "ش": 300,
    "ت": 400,
    "ث": 500,
    "خ": 600,
    "ذ": 700,
    "ض": 800,
    "ظ": 900,
    "غ": 1000,
}


def _sexagesimal_from_abjad(value: int) -> Sexagesimal:
    """Convert an Abjad magnitude to sexagesimal Deg/Min (subminutes=0).

    Requirement: degrees = value // 60, minutes = value % 60.
    """
    degrees, minutes = divmod(value, 60)
    return Sexagesimal(degrees, minutes, 0, 0, 0)


def _is_arabic_letter(ch: str) -> bool:
    if not ch.isalpha():
        return False
    return "ARABIC" in unicodedata.name(ch, "")


class MawazinEngine:
    """Level 1 Core Calculation Engine.

    Responsibilities:
    - Normalize Arabic input to base letters.
    - Lookup letter values (Deg/Min/Sec/Third/Fourth).
    - Aggregate by the Four Natures and produce clean output.

    The engine is designed so that future "levels" can add:
    - equilibrium recommendations
    - compound balancing rules
    - weighting by position, repetition, or ligatures
    """

    # Four Natures (as provided)
    HEAT: Tuple[str, ...] = HEAT_LETTERS
    COLD: Tuple[str, ...] = COLD_LETTERS
    DRYNESS: Tuple[str, ...] = DRYNESS_LETTERS
    HUMIDITY: Tuple[str, ...] = HUMIDITY_LETTERS

    NATURES: Tuple[str, ...] = ("heat", "cold", "dryness", "humidity")

    # Arabic diacritics and kashida
    _DIACRITICS: Tuple[str, ...] = (
        "\u064b",  # tanwin fath
        "\u064c",  # tanwin damm
        "\u064d",  # tanwin kasr
        "\u064e",  # fatha
        "\u064f",  # damma
        "\u0650",  # kasra
        "\u0651",  # shadda
        "\u0652",  # sukun
        "\u0653",  # madda above
        "\u0654",  # hamza above
        "\u0655",  # hamza below
        "\u0670",  # dagger alif
    )
    _KASHIDA: str = "\u0640"

    # Normalization map: common variants → base letters used in tables
    _NORMALIZE_MAP: Dict[str, str] = {
        # Alif family
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        # Ya / Alif Maqsura
        "ى": "ي",
        "ئ": "ي",
        # Waw with hamza
        "ؤ": "و",
        # Ta marbuta: manuscript conventions vary; default to ه for balance tables
        "ة": "ه",
        # Persian/Urdu variants (optional; safe defaults)
        "ک": "ك",
        "ی": "ي",
    }

    # Base 28 letters (for strict validation)
    ARABIC_28: Tuple[str, ...] = (
        "ا", "ب", "ج", "د", "ه", "و", "ز", "ح", "ط", "ي", "ك", "ل", "م", "ن",
        "س", "ع", "ف", "ص", "ق", "ر", "ش", "ت", "ث", "خ", "ذ", "ض", "ظ", "غ",
    )

    # Default values: finalized Abjad magnitudes table (Level 1).
    # Conversion rule: degrees = value // 60, minutes = value % 60.
    DEFAULT_LETTER_TABLE: Dict[str, LetterValue] = {
        # Heat (Fire)
        "ا": LetterValue(1, _sexagesimal_from_abjad(1)),
        "ه": LetterValue(5, _sexagesimal_from_abjad(5)),
        "ط": LetterValue(9, _sexagesimal_from_abjad(9)),
        "م": LetterValue(40, _sexagesimal_from_abjad(40)),
        "ف": LetterValue(80, _sexagesimal_from_abjad(80)),
        "ش": LetterValue(300, _sexagesimal_from_abjad(300)),
        "ذ": LetterValue(700, _sexagesimal_from_abjad(700)),
        # Cold (Water)
        "ب": LetterValue(2, _sexagesimal_from_abjad(2)),
        "و": LetterValue(6, _sexagesimal_from_abjad(6)),
        "ي": LetterValue(10, _sexagesimal_from_abjad(10)),
        "ن": LetterValue(50, _sexagesimal_from_abjad(50)),
        "ص": LetterValue(90, _sexagesimal_from_abjad(90)),
        "ت": LetterValue(400, _sexagesimal_from_abjad(400)),
        "ض": LetterValue(800, _sexagesimal_from_abjad(800)),
        # Dryness (Earth)
        "ج": LetterValue(3, _sexagesimal_from_abjad(3)),
        "ز": LetterValue(7, _sexagesimal_from_abjad(7)),
        "ك": LetterValue(20, _sexagesimal_from_abjad(20)),
        "س": LetterValue(60, _sexagesimal_from_abjad(60)),
        "ق": LetterValue(100, _sexagesimal_from_abjad(100)),
        "ث": LetterValue(500, _sexagesimal_from_abjad(500)),
        "ظ": LetterValue(900, _sexagesimal_from_abjad(900)),
        # Humidity (Air)
        "د": LetterValue(4, _sexagesimal_from_abjad(4)),
        "ح": LetterValue(8, _sexagesimal_from_abjad(8)),
        "ل": LetterValue(30, _sexagesimal_from_abjad(30)),
        "ع": LetterValue(70, _sexagesimal_from_abjad(70)),
        "ر": LetterValue(200, _sexagesimal_from_abjad(200)),
        "خ": LetterValue(600, _sexagesimal_from_abjad(600)),
        "غ": LetterValue(1000, _sexagesimal_from_abjad(1000)),
    }

    def __init__(
        self,
        *,
        letter_table: Optional[Mapping[str, LetterValue]] = None,
        strict: bool = True,
        kingdom: str = "plant",
    ) -> None:
        """Create a MawazinEngine.

        Args:
            letter_table:
                Mapping for the 28 Arabic letters to LetterValue (Deg/Min/Sec/Third/Fourth).
                If omitted, DEFAULT_LETTER_TABLE is used.
            strict:
                If True (default), raise if any Arabic letter is not mapped.
                Non-letters (spaces/punctuation) are ignored.
        """
        self._strict = strict
        self.kingdom = "plant"
        table = dict(letter_table) if letter_table is not None else dict(self.DEFAULT_LETTER_TABLE)

        missing = [ch for ch in self.ARABIC_28 if ch not in table]
        if missing:
            raise ValueError(f"letter_table is missing required letters: {missing}")

        self._letter_table: Dict[str, LetterValue] = table
        self._nature_by_letter: Dict[str, str] = self._build_nature_index()

        # Manuscript integrity checks: the Four Nature sets must be disjoint and cover ARABIC_28.
        heat = set(self.HEAT)
        cold = set(self.COLD)
        dry = set(self.DRYNESS)
        hum = set(self.HUMIDITY)
        union = heat | cold | dry | hum

        overlaps = (heat & cold) | (heat & dry) | (heat & hum) | (cold & dry) | (cold & hum) | (dry & hum)
        if overlaps:
            raise ValueError(f"Nature letter sets overlap (manuscript pages {MANUSCRIPT_PAGES['letters_and_natures']}): {sorted(overlaps)}")

        expected = set(self.ARABIC_28)
        if union != expected:
            missing_letters = sorted(expected - union)
            extra_letters = sorted(union - expected)
            raise ValueError(
                "Nature letter sets do not match the 28-letter manuscript table "
                f"(pages {MANUSCRIPT_PAGES['letters_and_natures']}): missing={missing_letters}, extra={extra_letters}"
            )

        # Ref: Kitab al-Hasil, Page 9 (Kingdom Matrix)
        self.set_kingdom(kingdom)

    def set_kingdom(self, kingdom: str) -> None:
        """Set the active existential domain (Kingdom Matrix).

        Ref: Page 9 (Kingdom Matrix)
        """

        k = str(kingdom or "").strip().lower()
        if k not in KINGDOM_FACTORS:
            raise ValueError(f"Unknown kingdom: {kingdom!r}. Expected one of {sorted(KINGDOM_FACTORS.keys())}")
        self.kingdom = k

    def kingdom_factors(self, kingdom: Optional[str] = None) -> Dict[str, float]:
        k = str((kingdom or self.kingdom or "plant")).strip().lower()
        return dict(KINGDOM_FACTORS.get(k, KINGDOM_FACTORS["plant"]))

    def _build_nature_index(self) -> Dict[str, str]:
        index: Dict[str, str] = {}
        for ch in self.HEAT:
            index[ch] = "heat"
        for ch in self.COLD:
            index[ch] = "cold"
        for ch in self.DRYNESS:
            index[ch] = "dryness"
        for ch in self.HUMIDITY:
            index[ch] = "humidity"
        return index

    def normalize(self, text: str) -> str:
        """Normalize Arabic text to base letters used by the engine.

        - removes diacritics and kashida
        - normalizes common variants (hamza forms, ta marbuta, etc.)
        """
        if not isinstance(text, str):
            raise TypeError("text must be a str")

        # Remove diacritics and kashida
        out_chars: List[str] = []
        for ch in text:
            if ch == self._KASHIDA or ch in self._DIACRITICS:
                continue
            out_chars.append(self._NORMALIZE_MAP.get(ch, ch))
        return "".join(out_chars)

    def iter_letters(self, text: str) -> Iterable[str]:
        """Yield normalized Arabic base letters from text."""
        normalized = self.normalize(text)
        for ch in normalized:
            if ch in self._letter_table:
                yield ch
            else:
                if self._strict and _is_arabic_letter(ch):
                    raise ValueError(f"Unmapped Arabic letter after normalization: {repr(ch)}")

    def letter_value(self, letter: str) -> LetterValue:
        letter = self._NORMALIZE_MAP.get(letter, letter)
        try:
            return self._letter_table[letter]
        except KeyError as e:
            raise KeyError(f"Unknown letter: {letter}") from e

    def nature_of(self, letter: str) -> Optional[str]:
        """Return nature label for a letter, or None if unmapped."""
        letter = self._NORMALIZE_MAP.get(letter, letter)
        return self._nature_by_letter.get(letter)

    # Ref: Kitab al-Hasil, Pages 43, 280 (Rank Scaling Law)
    # Rank 1..5 multipliers: 60^(rank-1)
    _RANK_MULTIPLIERS: Tuple[int, ...] = (
        1,  # 60^0 (Body)
        60,  # 60^1 (Soul)
        3600,  # 60^2 (Spirit)
        216000,  # 60^3 (Mind)
        12960000,  # 60^4 (Universal)
    )

    def apply_rank_scaling(self, value: Sexagesimal, *, rank: int) -> Tuple[Sexagesimal, int]:
        """Apply exponential rank scaling to a Sexagesimal value.

        Ref: Kitab al-Hasil (Pages 43, 280)

        Rank hierarchy multipliers:
          - Rank 1 (Body/الجسم):       60^0 = 1
          - Rank 2 (Soul/النفس):       60^1 = 60
          - Rank 3 (Spirit/الروح):     60^2 = 3,600
          - Rank 4 (Mind/العقل):       60^3 = 216,000
          - Rank 5 (Universal/المرتبة الكلية): 60^4 = 12,960,000

        Implementation detail:
          Uses exact integer arithmetic on Sexagesimal fourth-units to preserve
          minute-level granularity even at very large scales.
        """

        if rank < 1 or rank > 5:
            raise ValueError("rank must be in [1, 5]")
        mult = int(self._RANK_MULTIPLIERS[rank - 1])
        if mult <= 0:
            raise ValueError("rank multiplier must be > 0")
        scaled_units = int(value.total_fourth_units) * mult
        return Sexagesimal.from_total_fourth_units(int(scaled_units)), mult

    def total_balance(
        self,
        word: str,
        *,
        detailed: bool = True,
        kingdom: Optional[str] = None,
        ranks: Optional[Sequence[int]] = None,
    ) -> Dict[str, object]:
        """Compute the Total Balance of a word.

        Returns a dictionary with:
          - input
          - normalized
          - totals: per-nature Sexagesimal totals + grand total
          - letters: optional per-letter breakdown (if detailed=True)

        The aggregation is by Four Natures as per the prompt.

        Additional manuscript laws implemented:
        - Rank Scaling Law (Pages 43, 280): each letter's value is multiplied by its rank
          in the word using multipliers 60^(Rank-1) across five ranks.
          Default ranks are assigned cyclically by position: 1..5, then repeat.
          Optional `ranks` can override the per-letter ranks (must match the counted letters).
        - Law of Opposition (Pages 4–6): Heat cancels Cold, and Dryness cancels Humidity.
          The result includes the net effective force (القوة الصافية) for each pair.
        """
        normalized = self.normalize(word)

        letters_in = list(self.iter_letters(word))
        if ranks is not None:
            if len(ranks) != len(letters_in):
                raise ValueError("ranks length must match the number of counted letters")
            for r in ranks:
                if int(r) < 1 or int(r) > 5:
                    raise ValueError("each rank must be in [1, 5]")

        physical_totals: Dict[str, Sexagesimal] = {
            "heat": Sexagesimal(0, 0, 0),
            "cold": Sexagesimal(0, 0, 0),
            "dryness": Sexagesimal(0, 0, 0),
            "humidity": Sexagesimal(0, 0, 0),
        }
        totals: Dict[str, Sexagesimal] = {
            "heat": Sexagesimal(0, 0, 0),
            "cold": Sexagesimal(0, 0, 0),
            "dryness": Sexagesimal(0, 0, 0),
            "humidity": Sexagesimal(0, 0, 0),
        }
        letters_out: List[Dict[str, object]] = []

        trinity_totals: Dict[str, Sexagesimal] = {
            "body": Sexagesimal(0, 0, 0),
            "spirit": Sexagesimal(0, 0, 0),
            "soul": Sexagesimal(0, 0, 0),
        }

        # Domain totals for the five existential tiers.
        rank_domain_totals: Dict[str, Sexagesimal] = {
            "body": Sexagesimal(0, 0, 0),
            "soul": Sexagesimal(0, 0, 0),
            "spirit": Sexagesimal(0, 0, 0),
            "mind": Sexagesimal(0, 0, 0),
            "universal": Sexagesimal(0, 0, 0),
        }

        rank_weight_sum = 0

        factors = self.kingdom_factors(kingdom)

        selected_kingdom = str((kingdom or self.kingdom) or "plant").strip().lower()
        canonical_kingdom = "mineral" if selected_kingdom == "stone" else selected_kingdom
        warnings: List[str] = []
        if kingdom is None and str(self.kingdom or "plant").strip().lower() == "plant":
            warnings.append("Assuming Neutral Context - Specificity Low")

        def _scale_float(value: Sexagesimal, factor: float) -> Sexagesimal:
            if factor <= 0:
                raise ValueError("factor must be > 0")
            u = int(value.total_fourth_units)
            return Sexagesimal.from_total_fourth_units(int(round(float(u) * float(factor))))

        def _rank_for_index(i: int) -> int:
            if ranks is not None:
                return int(ranks[i])
            return (int(i) % 5) + 1

        def _domain_bucket(rank: int) -> str:
            # Five-tier hierarchy (Pages 43, 280)
            if rank == 1:
                return "body"
            if rank == 2:
                return "soul"
            if rank == 3:
                return "spirit"
            if rank == 4:
                return "mind"
            return "universal"

        def _trinity_bucket(rank: int) -> str:
            # Tripartite analysis (Page 281) preserved for UI:
            #   - Body (الجسد): Rank 1
            #   - Spirit (الروح): Ranks 3 & 4 (spirit + mind)
            #   - Soul (النفس): Rank 2 & 5 (soul + universal)
            if rank == 1:
                return "body"
            if rank in (3, 4):
                return "spirit"
            return "soul"

        prev: Optional[str] = None
        for i, ch in enumerate(letters_in):
            lv = self._letter_table[ch]
            nature = self._nature_by_letter.get(ch)
            if nature is None:
                # In Level 1 we silently ignore letters that aren't assigned a nature,
                # but given the prompt's 4 lists cover 28 letters, this should not happen.
                if self._strict:
                    raise ValueError(f"Letter has no assigned nature: {ch}")
                continue

            rank = _rank_for_index(i)

            base = lv.sexagesimal

            catalyzed = False
            catalyst_letter: Optional[str] = None
            # Ref: Kitab al-Hasil, Page 3 (Law of Catalytic Increment)
            # Rule: if a letter is immediately preceded by a catalyst letter,
            # it receives +6 minutes BEFORE rank scaling.
            # Exception: catalyst letters do NOT catalyze each other.
            if prev is not None and prev in ZAWAID_LETTERS and ch not in ZAWAID_LETTERS:
                base = base + CATALYTIC_BONUS
                catalyzed = True
                catalyst_letter = prev

            # Ref: Kitab al-Hasil, Page 9 (Kingdom Matrix)
            base = _scale_float(base, float(factors.get(nature, 1.0)))

            physical_totals[nature] = physical_totals[nature] + base
            weighted, mult = self.apply_rank_scaling(base, rank=rank)
            rank_weight_sum += int(mult)
            totals[nature] = totals[nature] + weighted

            bucket = _trinity_bucket(rank)
            trinity_totals[bucket] = trinity_totals[bucket] + weighted

            domain_bucket = _domain_bucket(rank)
            rank_domain_totals[domain_bucket] = rank_domain_totals[domain_bucket] + weighted

            if detailed:
                letters_out.append(
                    {
                        "index": i,
                        "letter": ch,
                        "nature": nature,
                        "rank": rank,
                        "multiplier": mult,
                        "trinity": bucket,
                        "rank_domain": domain_bucket,
                        "catalyzed": catalyzed,
                        "catalyst_letter": catalyst_letter,
                        "abjad": lv.abjad,
                        "physical_sexagesimal": base,
                        "physical_sexagesimal_str": base.format(include_subminutes=False),
                        "weighted_sexagesimal": weighted,
                        "weighted_sexagesimal_str": weighted.format(include_subminutes=False),
                    }
                )

            prev = ch

        physical_grand = Sexagesimal.from_total_fourth_units(sum(v.total_fourth_units for v in physical_totals.values()))
        grand = Sexagesimal.from_total_fourth_units(sum(v.total_fourth_units for v in totals.values()))

        # Normalize rank-scaled total back to degree-level scale before applying Constant 17.
        # This keeps the universal equilibrium target meaningful even under exponential scaling.
        if rank_weight_sum > 0:
            normalized_units = int((int(grand.total_fourth_units) + (rank_weight_sum // 2)) // int(rank_weight_sum))
        else:
            normalized_units = int(physical_grand.total_fourth_units)
        normalized_grand = Sexagesimal.from_total_fourth_units(int(normalized_units))

        def _net_pair(left_key: str, right_key: str) -> Dict[str, object]:
            left = totals[left_key]
            right = totals[right_key]
            lu = left.total_fourth_units
            ru = right.total_fourth_units
            if lu >= ru:
                winner = left_key
                loser = right_key
                net_u = lu - ru
            else:
                winner = right_key
                loser = left_key
                net_u = ru - lu
            net = Sexagesimal.from_total_fourth_units(net_u)
            return {
                "winner": winner,
                "loser": loser,
                "net": {"value": net, "formatted": net.format(include_subminutes=False)},
            }

        net_forces = {
            "heat_vs_cold": _net_pair("heat", "cold"),
            "dryness_vs_humidity": _net_pair("dryness", "humidity"),
        }

        # Ref: Page 193 (Dual Nature)
        # Manifest vs Hidden: Hidden is the direct inverse of Manifest (swap opposites)
        hidden_totals = {
            "heat": totals["cold"],
            "cold": totals["heat"],
            "dryness": totals["humidity"],
            "humidity": totals["dryness"],
        }
        hidden_physical_totals = {
            "heat": physical_totals["cold"],
            "cold": physical_totals["heat"],
            "dryness": physical_totals["humidity"],
            "humidity": physical_totals["dryness"],
        }

        # Ref: Page 135 (Constant 17)
        # Constant of 17: stability is computed AFTER rank scaling is normalized to degree-level.
        total_deg = float(normalized_grand.to_degrees_float())
        base = 17.0
        # Primary formula (as stated): Stability = 1 - |Total - 17|/17
        stability_17_raw = max(0.0, 1.0 - (abs(total_deg - base) / base))

        # Ref: Kitab al-Hasil, Page 10 (Saturation & Corruption Guard)
        # If any single nature exceeds 75% of the total weight (after kingdom multipliers), trigger corruption risk.
        total_u = float(grand.total_fourth_units)
        shares = {
            "heat": (float(totals["heat"].total_fourth_units) / total_u) if total_u > 0 else 0.0,
            "cold": (float(totals["cold"].total_fourth_units) / total_u) if total_u > 0 else 0.0,
            "dryness": (float(totals["dryness"].total_fourth_units) / total_u) if total_u > 0 else 0.0,
            "humidity": (float(totals["humidity"].total_fourth_units) / total_u) if total_u > 0 else 0.0,
        }
        sat_nature = max(shares.keys(), key=lambda k: float(shares[k])) if shares else "heat"
        sat_share = float(shares.get(sat_nature, 0.0))
        corruption_risk = bool(sat_share >= 0.75 - 1e-12)
        # Penalty ramps from 0 at 75% to 1 at 100%.
        sat_penalty = min(1.0, max(0.0, (sat_share - 0.75) / 0.25)) if corruption_risk else 0.0
        stability_penalty_mult = 1.0 - sat_penalty

        stability_17 = max(0.0, float(stability_17_raw) * float(stability_penalty_mult))
        stability_17_percent = round(stability_17 * 100.0, 2)

        # Derivative-aware variant: pick the closest multiple of 17 (for "derivatives")
        n = max(1, int(round(total_deg / base)))
        target = base * float(n)
        stability_derivative_raw = max(0.0, 1.0 - (abs(total_deg - target) / target))
        stability_derivative = max(0.0, float(stability_derivative_raw) * float(stability_penalty_mult))
        stability_derivative_percent = round(stability_derivative * 100.0, 2)

        # Trinity score: closeness to equal distribution across (body/spirit/soul)
        tu = {
            "body": trinity_totals["body"].total_fourth_units,
            "spirit": trinity_totals["spirit"].total_fourth_units,
            "soul": trinity_totals["soul"].total_fourth_units,
        }
        t_total = float(sum(int(v) for v in tu.values()))
        if t_total <= 0:
            trinity_percent = 100.0
            trinity_shares = {"body": 0.0, "spirit": 0.0, "soul": 0.0}
        else:
            tv = {k: float(tu[k]) / t_total for k in tu.keys()}
            uniform = 1.0 / 3.0
            dist = ((tv["body"] - uniform) ** 2 + (tv["spirit"] - uniform) ** 2 + (tv["soul"] - uniform) ** 2) ** 0.5
            max_dist = (2.0 / 3.0) ** 0.5
            trinity_percent = round(max(0.0, 1.0 - (dist / max_dist)) * 100.0, 2)
            trinity_shares = {
                "body": round(tv["body"] * 100.0, 2),
                "spirit": round(tv["spirit"] * 100.0, 2),
                "soul": round(tv["soul"] * 100.0, 2),
            }

        # Ref: Page 193 (Dual Nature)
        # Absolute Balance: evaluate Zahir+Batin combined field.
        # Since Batin is the direct inverse (swap opposites), the combined field always satisfies:
        #   (heat == cold) and (dryness == humidity). The remaining equilibrium axis is whether
        #   (heat+cold) == (dryness+humidity).
        pair_a = totals["heat"].total_fourth_units + totals["cold"].total_fourth_units
        pair_b = totals["dryness"].total_fourth_units + totals["humidity"].total_fourth_units
        if (pair_a + pair_b) <= 0:
            zahir_batin_equilibrium = 1.0
        else:
            zahir_batin_equilibrium = max(0.0, 1.0 - (abs(pair_a - pair_b) / float(pair_a + pair_b)))
        zahir_batin_equilibrium_percent = round(zahir_batin_equilibrium * 100.0, 2)

        result: Dict[str, object] = {
            "input": word,
            "normalized": normalized,
            "warnings": warnings,
            "kingdom": {
                "selected": selected_kingdom,
                "canonical": canonical_kingdom,
                "factors": dict(factors),
            },
            "rank_scaling": {
                "cycle": 5,
                "weight_sum": int(rank_weight_sum),
                "multipliers": {i + 1: int(self._RANK_MULTIPLIERS[i]) for i in range(5)},
                "normalized_grand_total": {
                    "value": normalized_grand,
                    "formatted": normalized_grand.format(include_subminutes=False),
                },
            },
            "physical_totals": {
                "heat": {
                    "value": physical_totals["heat"],
                    "formatted": physical_totals["heat"].format(include_subminutes=False),
                },
                "cold": {
                    "value": physical_totals["cold"],
                    "formatted": physical_totals["cold"].format(include_subminutes=False),
                },
                "dryness": {
                    "value": physical_totals["dryness"],
                    "formatted": physical_totals["dryness"].format(include_subminutes=False),
                },
                "humidity": {
                    "value": physical_totals["humidity"],
                    "formatted": physical_totals["humidity"].format(include_subminutes=False),
                },
                "grand_total": {
                    "value": physical_grand,
                    "formatted": physical_grand.format(include_subminutes=False),
                },
            },
            "totals": {
                "heat": {"value": totals["heat"], "formatted": totals["heat"].format(include_subminutes=False)},
                "cold": {"value": totals["cold"], "formatted": totals["cold"].format(include_subminutes=False)},
                "dryness": {"value": totals["dryness"], "formatted": totals["dryness"].format(include_subminutes=False)},
                "humidity": {"value": totals["humidity"], "formatted": totals["humidity"].format(include_subminutes=False)},
                "grand_total": {"value": grand, "formatted": grand.format(include_subminutes=False)},
            },
            "rank_domain_totals": {
                "body": {"value": rank_domain_totals["body"], "formatted": rank_domain_totals["body"].format(include_subminutes=False)},
                "soul": {"value": rank_domain_totals["soul"], "formatted": rank_domain_totals["soul"].format(include_subminutes=False)},
                "spirit": {"value": rank_domain_totals["spirit"], "formatted": rank_domain_totals["spirit"].format(include_subminutes=False)},
                "mind": {"value": rank_domain_totals["mind"], "formatted": rank_domain_totals["mind"].format(include_subminutes=False)},
                "universal": {"value": rank_domain_totals["universal"], "formatted": rank_domain_totals["universal"].format(include_subminutes=False)},
            },
            "net_forces": net_forces,
            "hidden_totals": {
                "heat": {"value": hidden_totals["heat"], "formatted": hidden_totals["heat"].format(include_subminutes=False)},
                "cold": {"value": hidden_totals["cold"], "formatted": hidden_totals["cold"].format(include_subminutes=False)},
                "dryness": {
                    "value": hidden_totals["dryness"],
                    "formatted": hidden_totals["dryness"].format(include_subminutes=False),
                },
                "humidity": {
                    "value": hidden_totals["humidity"],
                    "formatted": hidden_totals["humidity"].format(include_subminutes=False),
                },
            },
            "hidden_physical_totals": {
                "heat": {
                    "value": hidden_physical_totals["heat"],
                    "formatted": hidden_physical_totals["heat"].format(include_subminutes=False),
                },
                "cold": {
                    "value": hidden_physical_totals["cold"],
                    "formatted": hidden_physical_totals["cold"].format(include_subminutes=False),
                },
                "dryness": {
                    "value": hidden_physical_totals["dryness"],
                    "formatted": hidden_physical_totals["dryness"].format(include_subminutes=False),
                },
                "humidity": {
                    "value": hidden_physical_totals["humidity"],
                    "formatted": hidden_physical_totals["humidity"].format(include_subminutes=False),
                },
            },
            "stability": {
                "total_degrees": round(total_deg, 6),
                "target": 17.0,
                "score_raw": round(float(stability_17_raw), 6),
                "score": round(float(stability_17), 6),
                "percent": stability_17_percent,
                "derivative_target": round(target, 6),
                "derivative_score_raw": round(float(stability_derivative_raw), 6),
                "derivative_score": round(float(stability_derivative), 6),
                "derivative_percent": stability_derivative_percent,
                "saturation_penalty": round(float(sat_penalty), 6),
                "corruption_risk": corruption_risk,
            },
            "corruption_risk": {
                "triggered": corruption_risk,
                "nature": sat_nature,
                "share_percent": round(sat_share * 100.0, 2),
                "threshold_percent": 75.0,
                "warning": "تحذير: إفراط طبعي - خطر فساد الميزان",
            },
            "trinity": {
                "body": {"value": trinity_totals["body"], "formatted": trinity_totals["body"].format(include_subminutes=False)},
                "spirit": {"value": trinity_totals["spirit"], "formatted": trinity_totals["spirit"].format(include_subminutes=False)},
                "soul": {"value": trinity_totals["soul"], "formatted": trinity_totals["soul"].format(include_subminutes=False)},
                "percent": trinity_percent,
                "shares": trinity_shares,
            },
            "zahir_batin": {
                "equilibrium_percent": zahir_batin_equilibrium_percent,
            },
        }

        if detailed:
            result["letters"] = letters_out

        return result

    def analyze_substance(self, name: str) -> Dict[str, object]:
        """Analyze whether a substance is "Balanced" (Equilibrium).

        Manuscript criterion (as provided):
        - Balanced if the Four Natures are in absolute equality, OR
        - Balanced if they match the exact ratio 1:3:5:8.

        This implementation interprets the ratio order as:
          (heat, cold, dryness, humidity) = (1, 3, 5, 8) * k

        Returns a dict with totals, unit values, and the detected equilibrium mode.
        """
        res = self.total_balance(name, detailed=False)
        totals_obj: Mapping[str, Mapping[str, object]] = res["totals"]  # type: ignore[assignment]

        values: Dict[str, Sexagesimal] = {
            "heat": totals_obj["heat"]["value"],  # type: ignore[assignment]
            "cold": totals_obj["cold"]["value"],  # type: ignore[assignment]
            "dryness": totals_obj["dryness"]["value"],  # type: ignore[assignment]
            "humidity": totals_obj["humidity"]["value"],  # type: ignore[assignment]
        }

        units: Dict[str, int] = {k: v.total_fourth_units for k, v in values.items()}

        # Absolute equality
        equality = len(set(units.values())) == 1

        # Ratio 1:3:5:8 across (heat, cold, dryness, humidity)
        ratio = {"heat": 1, "cold": 3, "dryness": 5, "humidity": 8}
        ratio_ok = False
        k_value: Optional[int] = None
        if not all(u == 0 for u in units.values()):
            for nature, r in ratio.items():
                u = units[nature]
                if u % r != 0:
                    k_value = None
                    break
                candidate = u // r
                if k_value is None:
                    k_value = candidate
                elif candidate != k_value:
                    k_value = None
                    break
            ratio_ok = k_value is not None and k_value > 0

        mode = "none"
        is_balanced = False
        if equality:
            is_balanced = True
            mode = "equality"
        elif ratio_ok:
            is_balanced = True
            mode = "ratio_1_3_5_8"

        return {
            "input": name,
            "normalized": res["normalized"],
            "totals": {
                "heat": {"formatted": values["heat"].format(include_subminutes=False), "units": units["heat"]},
                "cold": {"formatted": values["cold"].format(include_subminutes=False), "units": units["cold"]},
                "dryness": {"formatted": values["dryness"].format(include_subminutes=False), "units": units["dryness"]},
                "humidity": {"formatted": values["humidity"].format(include_subminutes=False), "units": units["humidity"]},
            },
            "balanced": is_balanced,
            "mode": mode,
            "ratio": {"heat": 1, "cold": 3, "dryness": 5, "humidity": 8},
            "k": k_value,
        }

    def format_report(self, word: str) -> str:
        """Return a clean, formatted, human-readable report."""
        res = self.total_balance(word, detailed=True)
        totals = res["totals"]

        lines: List[str] = []
        lines.append(f"Input      : {res['input']}")
        lines.append(f"Normalized : {res['normalized']}")
        lines.append("Totals (Four Natures):")
        lines.append(f"  Heat     : {totals['heat']['formatted']}")
        lines.append(f"  Cold     : {totals['cold']['formatted']}")
        lines.append(f"  Dryness  : {totals['dryness']['formatted']}")
        lines.append(f"  Humidity : {totals['humidity']['formatted']}")
        lines.append(f"  Grand    : {totals['grand_total']['formatted']}")

        letters: Sequence[Mapping[str, object]] = res.get("letters", [])  # type: ignore[assignment]
        if letters:
            lines.append("Letters:")
            for item in letters:
                lines.append(
                    "  "
                    f"{item['letter']}  "
                    f"({item['nature']})  "
                    f"abjad={item['abjad']}  "
                    f"value={item['sexagesimal_str']}"
                )

        return "\n".join(lines)


def compare_contexts(
    word: str,
    *,
    detailed: bool = False,
    ranks: Optional[Sequence[int]] = None,
    engine: Optional[MawazinEngine] = None,
) -> Dict[str, object]:
    """Compare balances across the three existential kingdoms.

    Returns a dict keyed by canonical kingdom: plant, animal, mineral.
    """

    eng = engine or MawazinEngine(strict=False)
    contexts: Dict[str, object] = {}
    for k in ("plant", "animal", "mineral"):
        contexts[k] = eng.total_balance(word, detailed=detailed, kingdom=k, ranks=ranks)

    return {
        "input": word,
        "normalized": eng.normalize(word),
        "contexts": contexts,
    }


if __name__ == "__main__":
    engine = MawazinEngine()
    # Example: run `python3 mawazin_engine.py` to see a sample output.
    print(engine.format_report("ميزان"))
