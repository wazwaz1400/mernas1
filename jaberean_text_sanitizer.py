"""jaberean_text_sanitizer.py

A Jaberean (Kitab al-Hasil) text cleaning + parsing module.

This is intentionally NOT modern NLP. It is a rule-driven pre-processor intended
for the Mawazin calculation engine.

Key outputs:
- A normalized Arabic-only string suitable for MawazinEngine.iter_letters.
- A token stream where each retained/dropped character is annotated as ROOT vs ZIYADA.

Important: Classical Arabic root extraction is not solvable purely by heuristics
without a lexicon. This module therefore uses conservative, manuscript-oriented
rules and exposes toggles ("esoteric level") to control aggressive drops.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Dict, List, Literal, Optional, Sequence


# Page 3: the ten Zawa'id (Incremental/Catalyst letters)
ZAWAID_LETTERS = {"ا", "ل", "ي", "ه", "و", "ن", "س", "م", "ح", "د"}


Tag = Literal["ROOT", "ZIYADA"]


# Arabic diacritics + tatweel
_DIACRITICS_RE = re.compile(
    r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]"
)

# Keep Arabic letters only (basic range; engine will do strict validation later)
_AR_LETTER_RE = re.compile(r"[\u0621-\u064A\u0660-\u0669\u0671-\u06D3\u06FA-\u06FC]", re.UNICODE)


def _strip_diacritics(s: str) -> str:
    return _DIACRITICS_RE.sub("", s)


def _normalize_hamza_carriers(s: str) -> str:
    """Normalize common hamza/alif variants to base letters.

    - أ, إ, آ, ٱ -> ا
    - ؤ -> و
    - ئ, ى -> ي
    - ء is dropped (hamza seat is handled by carrier)

    This matches typical abjad-style base-letter normalization.
    """

    table = {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ؤ": "و",
        "ئ": "ي",
        "ى": "ي",
        "ء": "",
        "ة": "ة",  # handled separately via ta_marbuta_mode
    }
    return "".join(table.get(ch, ch) for ch in s)


def _keep_arabic_letters_only(s: str) -> str:
    return "".join(ch for ch in s if _AR_LETTER_RE.match(ch))


@dataclass(frozen=True)
class SanitizerConfig:
    """Configuration knobs for manuscript-oriented parsing."""

    # 0: conservative (do not drop alif beyond basic normalization)
    # 1: drop alif of the definite article (الـ)
    # 2: also drop likely hamzat-wasl alif at word start for known patterns
    esoteric_level: int = 0

    # Ta marbuta handling:
    # - "ta": treat as ت (common abjad school choice in calculations)
    # - "ha": treat as ه
    ta_marbuta_mode: Literal["ta", "ha"] = "ta"


class JabereanTextSanitizer:
    """Prepare raw text for Mawazin calculation with Jaberean manuscript rules."""

    def __init__(self, *, config: Optional[SanitizerConfig] = None):
        self.config = config or SanitizerConfig()

    # ---- Public API ----

    def clean_text(self, raw_input: str) -> str:
        """Basic sanitization.

        - removes diacritics (tashkeel) + tatweel
        - normalizes hamza carriers to base letters
        - strips non-Arabic characters and whitespace
        - applies ta marbuta conversion mode

        NOTE: Does NOT apply Isqat al-Alif drops; those are applied in
        parse_zawaid() / analyze_morphology() because the decision is contextual.
        """

        s = str(raw_input or "")
        s = _strip_diacritics(s)
        s = _normalize_hamza_carriers(s)
        s = _keep_arabic_letters_only(s)
        s = self._normalize_ta_marbuta(s)
        return s

    def analyze_morphology(self, word: str) -> List[Dict[str, object]]:
        """Return a per-letter analysis for a single word.

        Output is a list of dict tokens:
        {
            "char": original_char,
            "norm": normalized_char,
            "index": position,
            "tag": "ROOT"|"ZIYADA",
            "dropped": bool,
            "reason": short Arabic/English reason
        }

        Heuristics focus on identifying non-essential alif additions.
        """

        cleaned = self.clean_text(word)
        if not cleaned:
            return []

        # Track whether the original started with hamza-on-alif: a strong signal
        # the initial alif is NOT hamzat-wasl.
        raw = _strip_diacritics(str(word or ""))
        raw_initial = raw[:1]
        initial_is_hamzat_qat = raw_initial in {"أ", "إ", "آ"}

        tokens = []
        for i, ch in enumerate(cleaned):
            tokens.append(
                {
                    "char": ch,
                    "norm": ch,
                    "index": i,
                    "tag": "ROOT",
                    "dropped": False,
                    "reason": "",
                }
            )

        # Apply Isqat al-Alif rules at word-initial positions.
        self._apply_isqat_alif(tokens, cleaned, initial_is_hamzat_qat=initial_is_hamzat_qat)

        # Tag Zawa'id conservatively (affix-biased).
        self._tag_zawaid(tokens)

        return tokens

    def parse_zawaid(self, cleaned_text: str) -> List[Dict[str, object]]:
        """Tokenize a cleaned string into tagged units.

        This splits the string into words *implicitly* by recognizing that the
        input is already stripped of spaces; therefore the safest interpretation
        is: treat the entire string as a single unit.

        If you need true word boundaries, call analyze_morphology() per word
        before concatenation.
        """

        s = self.clean_text(cleaned_text)
        return self.analyze_morphology(s)

    # ---- Internals ----

    def _normalize_ta_marbuta(self, s: str) -> str:
        if self.config.ta_marbuta_mode == "ha":
            return s.replace("ة", "ه")
        # default "ta"
        return s.replace("ة", "ت")

    def _apply_isqat_alif(self, tokens: List[Dict[str, object]], cleaned: str, *, initial_is_hamzat_qat: bool) -> None:
        lvl = int(self.config.esoteric_level)
        if lvl <= 0:
            return
        if not tokens:
            return

        # Rule 1 (lvl>=1): definite article alif drop: الـ
        if cleaned.startswith("ال") and len(tokens) >= 2 and tokens[0]["norm"] == "ا" and tokens[1]["norm"] == "ل":
            tokens[0]["dropped"] = True
            tokens[0]["tag"] = "ZIYADA"
            tokens[0]["reason"] = "Isqat al-Alif: definite article (الـ)"

        # Rule 2 (lvl>=2): hamzat-wasl likely patterns for verbs/nouns.
        # Conservative: only if the raw initial is NOT hamzat-qat (أ/إ/آ).
        if lvl < 2 or initial_is_hamzat_qat:
            return

        # Known wasl nouns (very common in manuscript-era lists)
        wasl_nouns = {
            "اسم",
            "ابن",
            "ابنة",
            "اثنان",
            "اثنين",
            "امرؤ",
            "امرأة",
        }
        if cleaned in wasl_nouns and tokens[0]["norm"] == "ا":
            tokens[0]["dropped"] = True
            tokens[0]["tag"] = "ZIYADA"
            tokens[0]["reason"] = "Isqat al-Alif: hamzat-wasl noun"
            return

        # Verb-form patterns that typically begin with hamzat-wasl:
        # استفعل / انفعل / افتعل / افعلّ
        if cleaned.startswith("است") and tokens[0]["norm"] == "ا":
            tokens[0]["dropped"] = True
            tokens[0]["tag"] = "ZIYADA"
            tokens[0]["reason"] = "Isqat al-Alif: wasl-pattern (استفعل)"
            return
        if cleaned.startswith("ان") and len(cleaned) >= 4 and tokens[0]["norm"] == "ا":
            tokens[0]["dropped"] = True
            tokens[0]["tag"] = "ZIYADA"
            tokens[0]["reason"] = "Isqat al-Alif: wasl-pattern (انفعل)"
            return
        if cleaned.startswith("ات") and len(cleaned) >= 4 and tokens[0]["norm"] == "ا":
            tokens[0]["dropped"] = True
            tokens[0]["tag"] = "ZIYADA"
            tokens[0]["reason"] = "Isqat al-Alif: wasl-pattern (افتعل)"
            return

    def _tag_zawaid(self, tokens: List[Dict[str, object]]) -> None:
        """Tag Zawa'id letters.

        Conservative heuristic:
        - mark as ZIYADA if the letter is in the ZAWAID set AND
          (a) it is already dropped, OR
          (b) it appears at common affix positions (prefix/suffix), OR
          (c) the previous decision already tagged it.

        Otherwise keep as ROOT (ambiguous mid-root position).
        """

        n = len(tokens)
        if n == 0:
            return

        for i, t in enumerate(tokens):
            ch = str(t.get("norm") or "")
            if not ch:
                continue
            if bool(t.get("dropped")):
                t["tag"] = "ZIYADA"
                if not t.get("reason"):
                    t["reason"] = "ZIYADA (dropped)"
                continue

            if ch not in ZAWAID_LETTERS:
                continue

            # Affix-biased checks
            is_prefix = i == 0
            is_suffix = i == n - 1

            # Common derivational prefixes in Arabic that often include Zawa'id
            prefixish = is_prefix and ch in {"ا", "س", "م", "ن", "ي", "و"}

            # Common suffixes
            suffixish = is_suffix and ch in {"ه", "ي", "و", "ن", "ا"}

            # Definite-article lam is typically ZIYADA when used as article.
            lam_article = i == 1 and tokens[0].get("norm") == "ا" and ch == "ل"

            if prefixish or suffixish or lam_article:
                t["tag"] = "ZIYADA"
                if not t.get("reason"):
                    t["reason"] = "ZIYADA (affix heuristic)"


__all__ = [
    "JabereanTextSanitizer",
    "SanitizerConfig",
    "ZAWAID_LETTERS",
]
