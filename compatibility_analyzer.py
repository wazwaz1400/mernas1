"""compatibility_analyzer.py

Compatibility analysis module based on Jaberian "Law of Opposites".

Core idea:
- Heat (Fire) balances Cold (Water)
- Dryness (Earth) balances Humidity (Air)

Perfect compatibility is approached when the combined profile of two names achieves
I'tidal (equilibrium): Heat≈Cold and Dryness≈Humidity.

This module uses MawazinEngine's sexagesimal arithmetic. Values are compared using
the smallest supported unit (fourths), but outputs are formatted in degrees+minutes
for Level 1.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import math
import random
import time
from typing import Dict, List, Optional, Sequence, Tuple

from mawazin_engine import MawazinEngine, Sexagesimal, SEVEN_METALS_AR, SEVEN_METALS_VECTORS


# Avoid repeating the same rhetorical opening back-to-back (helps UI/PDF feel fresh).
_LAST_INSIGHT_OPENING: Optional[str] = None
_LAST_INSIGHT_TEXT: Optional[str] = None
_LAST_INSIGHT_SEAL: Optional[str] = None


def generate_jaberean_insight(
    name1: str,
    name2: str,
    *,
    engine: Optional[MawazinEngine] = None,
    kingdom: Optional[str] = None,
    temporal: bool = True,
    when: Optional[datetime] = None,
) -> str:
    """Generate a Jābirian narrative interpretation (مساعد التحليل الكيميائي).

    Output is Arabic prose intended for UI/PDF surfaces. Callers should apply
    Arabic shaping/bidi fixes at display time (e.g., `fix_ar` in the UI).

    The text is derived from already-implemented manuscript metrics:
    - Constant 17 stability (Page 135)
    - Saturation/Corruption guard (Page 10)
    - Zahir/Batin gap (Page 193)
    - Kingdom Matrix comparison (Page 9)
    - Spiritual Essence (Page 281)
    - Sensory / Temporal signatures
    """

    n1 = str(name1 or "").strip()
    n2 = str(name2 or "").strip()
    if not n1 or not n2:
        return "أدخل اسمين لاستخراج بصيرة الميزان."  # UI-safe default

    base_engine = engine or MawazinEngine(strict=True)
    if kingdom is not None:
        try:
            base_engine.set_kingdom(str(kingdom))
        except Exception:
            # Fall back silently; narrative should still render.
            pass

    merged = f"{n1}{n2}"
    # We need per-letter rank contributions for the Rank Influence law.
    bal = base_engine.total_balance(merged, detailed=True)

    st = bal.get("stability") if isinstance(bal, dict) else None
    st_score = float(st.get("score", 0.0)) if isinstance(st, dict) else 0.0
    st_percent = float(st.get("percent", 0.0)) if isinstance(st, dict) else 0.0
    st_deriv = float(st.get("derivative_percent", 0.0)) if isinstance(st, dict) else 0.0

    cr = bal.get("corruption_risk") if isinstance(bal, dict) else None
    corruption_triggered = bool(cr.get("triggered")) if isinstance(cr, dict) else False
    corruption_nature = str(cr.get("nature", "")) if isinstance(cr, dict) else ""
    corruption_share = float(cr.get("share_percent", 0.0)) if isinstance(cr, dict) else 0.0

    nature_ar = {
        "heat": "الحرارة",
        "cold": "البرودة",
        "dryness": "اليبوسة",
        "humidity": "الرطوبة",
    }

    diag = diagnose_hidden_corruption(n1, n2, engine=base_engine)
    manifest_itidal = float(diag.get("manifest_itidal_percent", 0.0))
    hidden_itidal = float(diag.get("hidden_itidal_percent", 0.0))
    abs_balance = float(diag.get("absolute_balance_percent", 0.0))
    batin_gap = abs(manifest_itidal - hidden_itidal)

    # Identity signatures
    comp = check_compatibility(n1, n2, engine=base_engine, temporal=temporal, when=when)
    metal_key, metal_ar, metal_sim = identify_nature_affinity(merged, engine=base_engine, temporal=temporal, when=when)
    essence_ar, _ess_desc, essence_conf = detect_spiritual_essence(merged, engine=base_engine, temporal=temporal, when=when)
    sense_ar = (comp.sensory or {}).get("sense_ar") if getattr(comp, "sensory", None) else None
    planet_ar = (comp.temporal or {}).get("planet_ar") if getattr(comp, "temporal", None) else None

    # New: binary divider (نوراني/ترابي) + primary sensory gate sentence
    try:
        t = bal.get("totals") if isinstance(bal, dict) else None
        if isinstance(t, dict):
            merged_units = {
                "heat": int(t["heat"]["value"].total_fourth_units),
                "cold": int(t["cold"]["value"].total_fourth_units),
                "dryness": int(t["dryness"]["value"].total_fourth_units),
                "humidity": int(t["humidity"]["value"].total_fourth_units),
            }
        else:
            merged_units = {}
    except Exception:
        merged_units = {}

    divider = spiritual_essence_divider_from_vector(_vector_from_units(merged_units))
    divider_ar = str(divider.get("essence_ar") or "ترابي")
    gate_ar = str(sense_ar or "لمس")

    # Kingdom comparison (best/worst by I'tidal under each kingdom)
    kingdom_names = {"plant": "نبات", "animal": "حيوان", "stone": "حجر"}
    kingdom_itidal: Dict[str, float] = {}
    for k in ("plant", "animal", "stone"):
        try:
            kb = base_engine.total_balance(merged, detailed=False, kingdom=k)
            ku = {
                "heat": int(kb["totals"]["heat"]["value"].total_fourth_units),
                "cold": int(kb["totals"]["cold"]["value"].total_fourth_units),
                "dryness": int(kb["totals"]["dryness"]["value"].total_fourth_units),
                "humidity": int(kb["totals"]["humidity"]["value"].total_fourth_units),
            }
            kingdom_itidal[k] = float(_itidal_percent_from_units(ku))
        except Exception:
            continue

    selected_kingdom = "plant"
    try:
        kmeta = bal.get("kingdom") if isinstance(bal, dict) else None
        if isinstance(kmeta, dict) and str(kmeta.get("selected", "")):
            selected_kingdom = str(kmeta.get("selected"))
    except Exception:
        pass

    def _pick_opening() -> str:
        """Weighted rhetorical openings with light context steering."""

        # Base pool (weighted)
        pool: List[Tuple[str, float]] = [
            ("اعلم يا رعاك الله", 4.0),
            ("لقد استبان لنا من أسرار الميزان", 3.0),
            ("انظر كيف وضع الميزان حكماً", 2.5),
            ("نقول وبالله التوفيق في استخراج", 2.0),
            ("يا طالب العلم، تأمل في موازين هذا الاسم", 2.0),
        ]

        # Context steering
        if st_score < 0.70 - 1e-12 or corruption_triggered:
            # Prefer exhortation/observation when warning.
            pool = [(p, w * (1.35 if p.startswith("يا طالب العلم") or p.startswith("انظر") else 1.0)) for p, w in pool]
        if batin_gap > 50.0 + 1e-12:
            # Prefer "secrets" wording when hidden gap is high.
            pool = [(p, w * (1.4 if p.startswith("لقد استبان") else 1.0)) for p, w in pool]

        phrases, weights = zip(*pool)
        chosen = random.choices(list(phrases), weights=list(weights), k=1)[0]

        # Try to avoid repeating the previous opening verbatim.
        global _LAST_INSIGHT_OPENING
        if _LAST_INSIGHT_OPENING and len(phrases) > 1:
            for _ in range(6):
                if chosen != _LAST_INSIGHT_OPENING:
                    break
                chosen = random.choices(list(phrases), weights=list(weights), k=1)[0]

        _LAST_INSIGHT_OPENING = chosen
        return chosen

    def _opening_line(opening_phrase: str) -> str:
        if opening_phrase == "اعلم يا رعاك الله":
            return f"اعلم يا رعاك الله أن ميزان هذا التركيب قد نطق بما فيه على اسمين: {n1} + {n2}."
        if opening_phrase == "لقد استبان لنا من أسرار الميزان":
            return f"لقد استبان لنا من أسرار الميزان أن هذا الجمع على اسمين: {n1} + {n2} له شأنٌ في الطبائع والرتب."
        if opening_phrase == "انظر كيف وضع الميزان حكماً":
            return f"انظر كيف وضع الميزان حكماً على {n1} مع {n2}، فبانت مقادير الطبائع وتعارضاتها."
        if opening_phrase == "نقول وبالله التوفيق في استخراج":
            return f"نقول وبالله التوفيق في استخراج بصيرة هذا الميزان: إن {n1} مع {n2} قد أظهر ما كان يُحسب خافياً."
        return f"يا طالب العلم، تأمل في موازين هذا الاسم: {n1} + {n2}، فإنها تُريك مواضع القوة والضعف."

    lines: List[str] = []

    # Classical opening (diverse)
    opening = _pick_opening()
    lines.append(_opening_line(opening))

    # Identity Statement (Page 281 synthesis)
    # Example style: "نوراني الروح، بصري المشاكلة"
    sense_style = "" if not sense_ar else {
        "بصر": "بصري المشاكلة",
        "سمع": "سمعي الدلالة",
        "شم": "شمّي الأثر",
        "ذوق": "ذوقي التقدير",
        "لمس": "لمسي المقاربة",
    }.get(str(sense_ar), f"{sense_ar} المشاكلة")
    essence_style = {
        "النوراني": "نوراني الروح",
        "الجوهري": "جوهري الثبات",
        "الأثيري": "أثيري الحدة",
        "السيّال": "سيّال الانقياد",
        "الأرضي": "أرضي الترسيم",
    }.get(str(essence_ar), f"{essence_ar}")
    identity = f"هوية الميزان: {essence_style}" + (f"، {sense_style}" if sense_style else "") + "."
    lines.append(identity)

    # Required line (user spec)
    lines.append(f"هذا الاسم يغلب عليه جوهرٌ {divider_ar}، وتنفذ قواه عبر بوابة {gate_ar}.")

    # Metal + temporal stamp
    stamp_parts: List[str] = []
    stamp_parts.append(f"وقد أشبهت طبيعته معدن {metal_ar} بنسبة {metal_sim:.1f}%."
                      )
    if planet_ar:
        stamp_parts.append(f"وعليه توقيع الساعة: {planet_ar}.")
    lines.append(" ".join(stamp_parts))

    # Zawa'id catalysis (Page 3): explain activation when present.
    try:
        letters = bal.get("letters") if isinstance(bal, dict) else None
        if isinstance(letters, list) and letters:
            catalysts_used: List[str] = []
            catalyzed_count = 0
            for item in letters:
                if not isinstance(item, dict):
                    continue
                if bool(item.get("catalyzed")):
                    catalyzed_count += 1
                    c = item.get("catalyst_letter")
                    if isinstance(c, str) and c:
                        catalysts_used.append(c)
            if catalyzed_count > 0:
                uniq = "، ".join(sorted(set(catalysts_used))) if catalysts_used else "حروف الزوائد"
                lines.append(
                    f"ومن سنن الزوائد (ص ٣): قد فعَّلت {uniq} جوهر التركيب، فحُفِّزَت {catalyzed_count} حروفٍ بزيادة ستِّ دقائق قبل الوزن بالرتب."
                )
    except Exception:
        pass

    # Stability reading (Page 135): warn if score < 0.70
    if st_score < 0.70 - 1e-12:
        lines.append("واحذر من وهنٍ طرأ على الأركان وضغف في حوامل الطبيعة...")
        lines.append(
            f"وقد بان لنا من ثابت ١٧ وهنٌ في الأركان وهشاشةٌ في حوامل الطبائع؛ فإن الثبات {st_percent:.2f}% (درجة {st_score:.3f})، فلا تُدخل عليه عنفاً ولا تُكثر من الزيادة دفعة واحدة."
        )
    elif st_score < 0.85 - 1e-12:
        lines.append(
            f"الثبات متوسطٌ يميل إلى السلامة: ثابت ١٧ = {st_percent:.2f}% (درجة {st_score:.3f})، فليكن الإصلاح على جرعات.")
    else:
        lines.append(
            f"الثبات قويٌّ ظاهر: ثابت ١٧ = {st_percent:.2f}% (درجة {st_score:.3f})، والمشتق {st_deriv:.2f}%؛ فالبناء يقبل التقويم بلا اضطراب كبير.")

    # Batin/Zahir gap (Page 193): "Deceptive Essence" if significant
    if batin_gap > 50.0 + 1e-12:
        lines.append("وقد خفي عن الحواس ما ظهر للميزان من الجوهر الباطن الذي لا يشبه الظاهر...")
        lines.append("فإياك أن تحكم بالظاهر وحده.")
        lines.append(
            f"ثم انظر إلى باطنه مع ظاهره: إعتدال الظاهر {manifest_itidal:.2f}% وإعتدال الباطن {hidden_itidal:.2f}%، وبينهما فرق {batin_gap:.2f}%. فهذا هو الجوهر الباطن الذي لا يشبه الظاهر؛ فلا تُغترَّ بحسن وجهٍ دون آخر."
        )
    else:
        lines.append(f"والظاهر مع الباطن على قربٍ في الجملة (اتزان الظاهر+الباطن: {abs_balance:.2f}%).")

    # Corruption Warning (Page 10): severe phrase
    if corruption_triggered:
        dom_ar = nature_ar.get(corruption_nature, corruption_nature or "—")
        lines.append(
            f"تحذير الاحتراق والفساد: لقد غلبت {dom_ar} على الإناء حتى بلغت {corruption_share:.2f}% من الحصة، فغمرت الوعاء وكادت تحرق الميزان. اكسر سلطان الغالب قبل كل زيادة، وإلا انقلبت الصناعة إلى فساد."
        )

    # Kingdom Conflict (Page 9)
    if kingdom_itidal:
        plant_v = float(kingdom_itidal.get("plant", 0.0))
        animal_v = float(kingdom_itidal.get("animal", 0.0))
        stone_v = float(kingdom_itidal.get("stone", 0.0))
        sel_v = float(kingdom_itidal.get(selected_kingdom, 0.0))
        lines.append(
            "مصفوفة الممالك: "
            + " | ".join(
                [
                    f"نبات {plant_v:.2f}%",
                    f"حيوان {animal_v:.2f}%",
                    f"حجر {stone_v:.2f}%",
                    f"(المختارة: {kingdom_names.get(selected_kingdom, selected_kingdom)} {sel_v:.2f}%)",
                ]
            )
            + "."
        )

        try:
            best_k = max(kingdom_itidal.keys(), key=lambda k: float(kingdom_itidal.get(k, 0.0)))
            worst_k = min(kingdom_itidal.keys(), key=lambda k: float(kingdom_itidal.get(k, 0.0)))
            best_v = float(kingdom_itidal.get(best_k, 0.0))
            worst_v = float(kingdom_itidal.get(worst_k, 0.0))
            if best_k != worst_k and (best_v - worst_v) >= 3.0 - 1e-12:
                lines.append(
                    f"فهو أثبت في ميزان {kingdom_names.get(best_k, best_k)}، وأسرع اضطراباً إذا سيق إلى ميزان {kingdom_names.get(worst_k, worst_k)}."
                )
        except Exception:
            pass

        # Phrase the contrast: "stable as a stone" vs "volatile as a spirit" when stone context is clearly better.
        if (stone_v - max(plant_v, animal_v)) >= 3.0 - 1e-12:
            lines.append("قد يستقيم في ميزان الحجر استقامة الثابت كالحجر، ثم يقع عليه إجهادٌ إذا أُكره على سياقٍ لا يلائم طبائعه.")
        if (animal_v + 3.0) <= stone_v - 1e-12:
            lines.append("وقد يظهر عليه إجهادٌ جزيئيٌّ إذا نُسب إلى ميزان الحيوان، كأنه متقلقل كالروح وإن كان راسخاً إذا أُقيم في ميزان الحجر.")

        # More explicit mismatch explanation based on kingdom factors vs dominant nature.
        try:
            from mawazin_engine import KINGDOM_FACTORS

            totals_obj = bal.get("totals") if isinstance(bal, dict) else None
            if isinstance(totals_obj, dict):
                tu = {
                    "heat": int(totals_obj["heat"]["value"].total_fourth_units),
                    "cold": int(totals_obj["cold"]["value"].total_fourth_units),
                    "dryness": int(totals_obj["dryness"]["value"].total_fourth_units),
                    "humidity": int(totals_obj["humidity"]["value"].total_fourth_units),
                }
                total_u = float(sum(max(0, int(v)) for v in tu.values()))
                shares = {k: (float(tu[k]) / total_u) if total_u > 0 else 0.0 for k in tu.keys()}
                dominant = max(shares.keys(), key=lambda k: float(shares[k])) if shares else "heat"
                dom_share = float(shares.get(dominant, 0.0)) * 100.0

                def support_score(k: str) -> float:
                    f = KINGDOM_FACTORS.get(k, KINGDOM_FACTORS["plant"])
                    return sum(float(shares[n]) * float(f.get(n, 1.0)) for n in ("heat", "cold", "dryness", "humidity"))

                best_k = max(("plant", "animal", "stone"), key=support_score)
                if best_k != selected_kingdom and (support_score(best_k) - support_score(selected_kingdom)) >= 0.05 - 1e-12:
                    lines.append(
                        f"وأما إجهاد التركيب في الممالك: فالطبيعة الغالبة {nature_ar.get(dominant, dominant)} ({dom_share:.1f}%)، وهي أرفق بمملكة «{kingdom_names.get(best_k, best_k)}» من «{kingdom_names.get(selected_kingdom, selected_kingdom)}»؛ فمتى أُكرهت على غير موضعها ظهر الإجهاد واضطربت الموازين."
                    )

                # Explicit multipliers explanation per manuscript factors.
                if dominant in ("cold", "dryness"):
                    lines.append(
                        "وبيان ذلك بالأضلاع: فإن مملكة الحجر تُضاعف البرودة واليبوسة (١٫٥×)، "
                        "ومملكة الحيوان تُقوّي الحرارة والرطوبة (١٫٢×). "
                        "فمتى كانت الغلبة للبرودة/اليبوسة استقامت في الحجر، واضطربت إذا سيقت إلى الحيوان."
                    )
                elif dominant in ("heat", "humidity"):
                    lines.append(
                        "وبيان ذلك بالأضلاع: فإن مملكة الحيوان تُقوّي الحرارة والرطوبة (١٫٢×)، "
                        "ومملكة الحجر تُضاعف البرودة واليبوسة (١٫٥×). "
                        "فمتى كانت الغلبة للحرارة/الرطوبة استقامت في الحيوان، وتثقّلت إذا سيقت إلى الحجر."
                    )
        except Exception:
            pass

    # Rank Influence (Pages 43, 280): where the power comes from (rank 1 vs higher ranks)
    try:
        letters = bal.get("letters") if isinstance(bal, dict) else None
        if isinstance(letters, list) and letters:
            by_rank: Dict[int, int] = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
            total_w = 0
            for item in letters:
                if not isinstance(item, dict):
                    continue
                r = int(item.get("rank", 0) or 0)
                wv = item.get("weighted_sexagesimal")
                if r not in by_rank or not isinstance(wv, Sexagesimal):
                    continue
                u = int(wv.total_fourth_units)
                by_rank[r] += u
                total_w += u

            if total_w > 0:
                body_share = (float(by_rank[1]) / float(total_w)) * 100.0
                high_share = (float(by_rank[4] + by_rank[5]) / float(total_w)) * 100.0
                lines.append(
                    f"وأما أثر الرتب: فحصة الجسد (الرتبة الأولى) {body_share:.2f}%، وحصة الرتب العالية (الرابعة والخامسة) {high_share:.2f}%."
                )
                if high_share >= body_share + 10.0:
                    lines.append(
                        "فدلّ ذلك على أن القوة أكثرها من الرتب العالية؛ فهي شديدة الأثر سريعة الانقلاب إن لم يُحكم الثبات."
                    )
                elif body_share >= high_share + 10.0:
                    lines.append(
                        "فدلّ ذلك على أن القوة أكثرها من الجسد (رتبة أولى)؛ وهي أثبت وأقرب إلى الدوام، وإن قلّ لمعانها من جهة الرتب العالية."
                    )
                else:
                    lines.append("فالسلطان موزون بين الجسد والرتب العالية؛ وهذه علامة قبولٍ للتقويم مع حذر.")
    except Exception:
        pass

    # Closing line: final verdict synthesizing essence + sensory
    verdict = f"وخاتمة القول: نسبة التوافق (إعتدال) في هذا الجمع {float(comp.percent):.2f}%."
    verdict += f" والحكم عندنا: {essence_style}" + (f"، {sense_style}" if sense_style else "") + "."
    # Golden equilibrium praise
    try:
        if float(comp.percent) >= 92.0 - 1e-12 and str(metal_key) == "Gold" and float(metal_sim) >= 92.0 - 1e-12:
            verdict += " فطوبى لمن اعتدل ميزانه ووافق الذهب في سمتِه، فإن ذلك أمارة صفاء المزاج وحسن القبول."
    except Exception:
        pass
    lines.append(verdict)

    # A short rhetorical seal to keep reports from becoming linguistically identical.
    def _pick_seal() -> str:
        pool: List[str] = [
            "وهذا آخر ما بان من هذا الميزان، والله أعلم.",
            "فهذه إشاراته على قدر ما يحتمله المقام، وبالله التوفيق.",
            "وقد أودعناك خلاصة القول، فاحفظها وجرّبها على تؤدة.",
            "والميزان شاهدٌ لا يُحابي، وإنما يُخبر بما وُضع له.",
            "فخذ من ذلك ما يصلح لك، ودع ما يُورث اضطراباً.",
        ]
        # Time-based jitter prevents repeated picks under identical inputs.
        idx = int(time.time_ns()) % len(pool)
        chosen = pool[idx]

        global _LAST_INSIGHT_SEAL
        if _LAST_INSIGHT_SEAL and chosen == _LAST_INSIGHT_SEAL and len(pool) > 1:
            chosen = pool[(idx + 1) % len(pool)]
        _LAST_INSIGHT_SEAL = chosen
        return chosen

    lines.append(_pick_seal())

    # Ensure consecutive calls are not linguistically identical (best-effort).
    global _LAST_INSIGHT_TEXT
    final_text = "\n".join(lines)
    if _LAST_INSIGHT_TEXT is not None and final_text.strip() == _LAST_INSIGHT_TEXT.strip():
        for _ in range(6):
            alt_opening = _pick_opening()
            if alt_opening == opening:
                continue
            lines[0] = _opening_line(alt_opening)
            final_text = "\n".join(lines)
            if final_text.strip() != _LAST_INSIGHT_TEXT.strip():
                break

    _LAST_INSIGHT_TEXT = final_text
    return final_text


# Backward-compatible alias (older UI code may import this name)
def generate_jaberean_advice(
    name1: str,
    name2: str,
    *,
    engine: Optional[MawazinEngine] = None,
    kingdom: Optional[str] = None,
    temporal: bool = True,
    when: Optional[datetime] = None,
) -> str:
    return generate_jaberean_insight(
        name1,
        name2,
        engine=engine,
        kingdom=kingdom,
        temporal=temporal,
        when=when,
    )


@dataclass(frozen=True)
class CompatibilityResult:
    name1: str
    name2: str
    profile1: Dict[str, str]
    profile2: Dict[str, str]
    combined: Dict[str, str]
    deviations: Dict[str, str]
    percent: float
    description: str
    temporal: Optional[Dict[str, str]] = None
    sensory: Optional[Dict[str, str]] = None
    essence_divider: Optional[Dict[str, object]] = None
    net_forces: Optional[Dict[str, str]] = None


def spiritual_essence_divider_from_vector(v: Dict[str, float]) -> Dict[str, object]:
    """Binary essence divider (نوراني/ترابي) by axis dominance.

    Spec (user request):
    - نوراني if (heat + humidity) > 50%
    - ترابي otherwise (cold + dryness >= 50%)

    Returns a small dict suited for UI + narrative.
    """

    heat = max(0.0, float(v.get("heat", 0.0)))
    cold = max(0.0, float(v.get("cold", 0.0)))
    dryness = max(0.0, float(v.get("dryness", 0.0)))
    humidity = max(0.0, float(v.get("humidity", 0.0)))
    total = heat + cold + dryness + humidity
    if total <= 0.0:
        return {
            "essence_ar": "ترابي",
            "luminous_percent": 0.0,
            "earthly_percent": 0.0,
            "reason_ar": "عدم كفاية المقادير",
        }

    luminous = (heat + humidity) / total
    luminous_pct = max(0.0, min(100.0, luminous * 100.0))
    earthly_pct = max(0.0, min(100.0, 100.0 - luminous_pct))
    essence_ar = "نوراني" if luminous_pct > 50.0 + 1e-12 else "ترابي"
    reason_ar = "غلبة محور الحرارة+الرطوبة" if essence_ar == "نوراني" else "غلبة محور البرودة+اليبوسة"
    return {
        "essence_ar": essence_ar,
        "luminous_percent": float(luminous_pct),
        "earthly_percent": float(earthly_pct),
        "reason_ar": reason_ar,
    }


@dataclass(frozen=True)
class RemedyStep:
    pair: str
    deficit_nature: str
    needed: str
    chosen_addition: str
    letters: List[str]
    word: str
    percent_after: float


@dataclass(frozen=True)
class RemedyResult:
    name1: str
    name2: str
    initial_percent: float
    target_percent: float
    final_percent: float
    steps: List[RemedyStep]


@dataclass(frozen=True)
class HiddenElixirResult:
        """Hidden Elixir Extraction System (نظام استخراج الإكسير الباطن).

        Ref:
            - Page 193 (Dual Nature / Zahir vs Batin)
            - Pages 156, 165 (High-rank manipulation)
            - Page 135 (Constant 17 stability)
        """

        name1: str
        name2: str
        merged: str
        word: str
        letters: List[str]
        manifest_percent_before: float
        manifest_percent_after: float
        hidden_percent_before: float
        hidden_percent_after: float
        absolute_balance_before: float
        absolute_balance_after: float
        stability_score_after: float
        stability_percent_after: float
        high_rank_ratio: float
        ok: bool
        reason: str = ""


def _abs_diff(a: Sexagesimal, b: Sexagesimal) -> Sexagesimal:
    au = a.total_fourth_units
    bu = b.total_fourth_units
    if au >= bu:
        return Sexagesimal.from_total_fourth_units(au - bu)
    return Sexagesimal.from_total_fourth_units(bu - au)


def _score_pair(left: Sexagesimal, right: Sexagesimal) -> float:
    """Return a 0..1 score for how balanced a pair is.

    score = 1 - |L-R|/(L+R)

    If both are 0, returns 1.0 (no imbalance).
    """
    total = left.total_fourth_units + right.total_fourth_units
    if total == 0:
        return 1.0
    deviation = abs(left.total_fourth_units - right.total_fourth_units)
    return max(0.0, 1.0 - (deviation / total))


def _compat_percent(heat: Sexagesimal, cold: Sexagesimal, dryness: Sexagesimal, humidity: Sexagesimal) -> float:
    score_fire_water = _score_pair(heat, cold)
    score_earth_air = _score_pair(dryness, humidity)
    return ((score_fire_water + score_earth_air) / 2.0) * 100.0


def _units_profile(engine: MawazinEngine, name: str) -> Dict[str, int]:
    b = engine.total_balance(name, detailed=False)
    heat: Sexagesimal = b["totals"]["heat"]["value"]  # type: ignore[assignment]
    cold: Sexagesimal = b["totals"]["cold"]["value"]  # type: ignore[assignment]
    dry: Sexagesimal = b["totals"]["dryness"]["value"]  # type: ignore[assignment]
    hum: Sexagesimal = b["totals"]["humidity"]["value"]  # type: ignore[assignment]
    return {
        "heat": heat.total_fourth_units,
        "cold": cold.total_fourth_units,
        "dryness": dry.total_fourth_units,
        "humidity": hum.total_fourth_units,
    }


def _swap_hidden(units: Dict[str, int]) -> Dict[str, int]:
    """Ref: Page 193 (Dual Nature)."""

    return {
        "heat": int(units.get("cold", 0)),
        "cold": int(units.get("heat", 0)),
        "dryness": int(units.get("humidity", 0)),
        "humidity": int(units.get("dryness", 0)),
    }


def _absolute_balance_percent_from_units(units: Dict[str, int]) -> float:
    """Absolute Balance (Zahir+Batin convergence axis).

    Ref: Page 193 (Dual Nature)
    """

    pair_a = int(units.get("heat", 0)) + int(units.get("cold", 0))
    pair_b = int(units.get("dryness", 0)) + int(units.get("humidity", 0))
    denom = float(pair_a + pair_b)
    if denom <= 0:
        return 100.0
    score = max(0.0, 1.0 - (abs(pair_a - pair_b) / denom))
    return round(score * 100.0, 2)


def _count_letters(engine: MawazinEngine, text: str) -> int:
    return sum(1 for _ in engine.iter_letters(text))


def _weighted_units_for_suffix(engine: MawazinEngine, suffix: str, *, start_rank: int) -> Tuple[Dict[str, int], int, int]:
    """Compute weighted units for a suffix, aligned to an external word.

    Ref: Pages 156, 165 (High-rank manipulation)
    Scaling: Weight × 60^(Rank-1) for ranks 1..5.
    """

    rank_multipliers = (1, 60, 3600, 216000, 12960000)
    units = {"heat": 0, "cold": 0, "dryness": 0, "humidity": 0}
    high_rank_count = 0
    total_letters = 0

    if start_rank < 1 or start_rank > 5:
        raise ValueError("start_rank must be in [1, 5]")

    for i, ch in enumerate(engine.iter_letters(suffix)):
        total_letters += 1
        rank = ((start_rank - 1 + i) % 5) + 1
        mult = int(rank_multipliers[rank - 1])

        nature = engine.nature_of(ch)
        if nature is None:
            continue
        lv = engine.letter_value(ch)
        units[nature] += int(lv.sexagesimal.total_fourth_units) * mult
        if rank in (4, 5):
            high_rank_count += 1

    return units, high_rank_count, total_letters


def _physical_fourth_units(engine: MawazinEngine, text: str) -> int:
    total = 0
    for ch in engine.iter_letters(text):
        lv = engine.letter_value(ch)
        total += int(lv.sexagesimal.total_fourth_units)
    return int(total)


def _stability_17_from_physical_fourths(total_fourth_units: int) -> Tuple[float, float]:
    """Ref: Page 135 (Constant 17). Returns (score_0_1, percent_0_100)."""

    total_deg = float(Sexagesimal.from_total_fourth_units(int(total_fourth_units)).to_degrees_float())
    base = 17.0
    score = max(0.0, 1.0 - (abs(total_deg - base) / base))
    return score, round(score * 100.0, 2)


def diagnose_hidden_corruption(
    name1: str,
    name2: str,
    *,
    engine: Optional[MawazinEngine] = None,
) -> Dict[str, float]:
    """Diagnose internal imbalance (Hidden Corruption) for a merged profile.

    Returns a minimal numeric payload for UI.
    """

    engine = engine or MawazinEngine(strict=True)
    merged = f"{(name1 or '').strip()}{(name2 or '').strip()}"
    units = _units_profile(engine, merged)
    itidal = round(_itidal_percent_from_units(units), 2)
    hidden = round(_itidal_percent_from_units(_swap_hidden(units)), 2)
    abs_bal = _absolute_balance_percent_from_units(units)
    st_score, st_pct = _stability_17_from_physical_fourths(_physical_fourth_units(engine, merged))
    return {
        "manifest_itidal_percent": itidal,
        "hidden_itidal_percent": hidden,
        "absolute_balance_percent": abs_bal,
        "stability_score": round(float(st_score), 6),
        "stability_percent": float(st_pct),
    }


def suggest_hidden_elixir(
    name1: str,
    name2: str,
    *,
    max_letters: int = 8,
    beam_width: int = 260,
    stability_threshold: float = 0.95,
    engine: Optional[MawazinEngine] = None,
) -> HiddenElixirResult:
    """Extract a Hidden Elixir that repairs both Zahir and Batin alignment.

    Ref:
      - Page 193 (Dual Nature / Zahir vs Batin)
      - Pages 156, 165 (High-rank manipulation via 60^(Rank-1))
      - Page 135 (Constant 17 stability validation)

    Notes:
      - The objective is a unified improvement: I'tidal (Page 214) + Absolute Balance (Page 193).
      - Candidates are constrained by Constant-17 stability (> stability_threshold).
    """

    engine = engine or MawazinEngine(strict=True)

    n1 = (name1 or "").strip()
    n2 = (name2 or "").strip()
    merged = f"{n1}{n2}" if (n1 or n2) else ""
    if not merged:
        return HiddenElixirResult(
            name1=n1,
            name2=n2,
            merged=merged,
            word="",
            letters=[],
            manifest_percent_before=0.0,
            manifest_percent_after=0.0,
            hidden_percent_before=0.0,
            hidden_percent_after=0.0,
            absolute_balance_before=0.0,
            absolute_balance_after=0.0,
            stability_score_after=0.0,
            stability_percent_after=0.0,
            high_rank_ratio=0.0,
            ok=False,
            reason="empty input",
        )

    base_units = _units_profile(engine, merged)
    base_manifest = round(_itidal_percent_from_units(base_units), 2)
    base_hidden = round(_itidal_percent_from_units(_swap_hidden(base_units)), 2)
    base_abs = _absolute_balance_percent_from_units(base_units)

    merged_len = _count_letters(engine, merged)
    start_rank = (merged_len % 4) + 1

    base_physical_fourths = _physical_fourth_units(engine, merged)

    def _internal_conflict_ratio(units: Dict[str, int]) -> float:
        total = float(sum(max(0, int(v)) for v in units.values()))
        if total <= 0:
            return 0.0
        h = float(units.get("heat", 0))
        c = float(units.get("cold", 0))
        d = float(units.get("dryness", 0))
        u = float(units.get("humidity", 0))
        return (abs(h - c) + abs(d - u)) / total

    def _candidate_pool(current_units: Dict[str, int]) -> List[str]:
        v = _vector_from_units(current_units)
        deficits = {k: float(ITIDAL_VECTOR[k]) - float(v.get(k, 0.0)) for k in ITIDAL_VECTOR.keys()}
        ordered = sorted(deficits.keys(), key=lambda k: deficits[k], reverse=True)

        # Also prioritize balancing the pair-sums axis (heat+cold) vs (dryness+humidity).
        pair_a = float(current_units.get("heat", 0) + current_units.get("cold", 0))
        pair_b = float(current_units.get("dryness", 0) + current_units.get("humidity", 0))
        if pair_a > pair_b:
            ordered = ["dryness", "humidity"] + ordered
        elif pair_b > pair_a:
            ordered = ["heat", "cold"] + ordered

        top = ordered[:2]
        opposites = {"heat": "cold", "cold": "heat", "dryness": "humidity", "humidity": "dryness"}
        natures = list(dict.fromkeys(top + [opposites.get(n, n) for n in top]))

        prioritized: List[str] = []
        for n in natures:
            prioritized.extend([ch for ch, _ in _letters_for_nature(engine, n)])

        prioritized = list(dict.fromkeys(prioritized))
        all_letters = list(engine.ARABIC_28)
        remainder = [ch for ch in all_letters if ch not in prioritized]
        return prioritized + remainder

    pool = _candidate_pool(base_units)

    best_word = ""
    best_score = -1e18
    best_payload: Optional[Tuple[float, float, float, float, float, float, float]] = None

    beams: List[Tuple[str, float]] = [("", 0.0)]
    for _ in range(int(max_letters)):
        next_beams: List[Tuple[str, float]] = []
        for prefix, _ in beams:
            for ch in pool:
                cand = prefix + ch

                suffix_units, high_rank_count, total_letters = _weighted_units_for_suffix(engine, cand, start_rank=start_rank)
                combined_units = _combine_units(base_units, suffix_units)

                manifest_after = float(_itidal_percent_from_units(combined_units))
                hidden_after = float(_itidal_percent_from_units(_swap_hidden(combined_units)))
                unified_after = (manifest_after + hidden_after) / 2.0
                abs_after = float(_absolute_balance_percent_from_units(combined_units))

                # Stability constraint (Constant 17) is evaluated on the physical (unweighted) sum.
                cand_physical = _physical_fourth_units(engine, cand)
                st_score, st_pct = _stability_17_from_physical_fourths(base_physical_fourths + cand_physical)
                if float(st_score) + 1e-12 < float(stability_threshold):
                    continue

                conflict = _internal_conflict_ratio(suffix_units)
                high_ratio = (float(high_rank_count) / float(total_letters)) if total_letters > 0 else 0.0

                # Dual optimization: unified I'tidal + Absolute Balance + high-rank preference.
                score = (
                    (unified_after * 900.0)
                    + (abs_after * 250.0)
                    + (float(st_score) * 500.0)
                    + (high_ratio * 90.0)
                    - (conflict * 140.0)
                    - (len(cand) * 0.35)
                )

                next_beams.append((cand, float(score)))

                if float(score) > float(best_score) + 1e-12:
                    best_word = cand
                    best_score = float(score)
                    best_payload = (
                        float(manifest_after),
                        float(hidden_after),
                        float(unified_after),
                        float(abs_after),
                        float(st_score),
                        float(st_pct),
                        float(high_ratio),
                    )

        next_beams.sort(key=lambda x: float(x[1]), reverse=True)
        beams = next_beams[: max(1, int(beam_width))]
        if not beams:
            break

    if not best_word or best_payload is None:
        return HiddenElixirResult(
            name1=n1,
            name2=n2,
            merged=merged,
            word="",
            letters=[],
            manifest_percent_before=float(base_manifest),
            manifest_percent_after=float(base_manifest),
            hidden_percent_before=float(base_hidden),
            hidden_percent_after=float(base_hidden),
            absolute_balance_before=float(base_abs),
            absolute_balance_after=float(base_abs),
            stability_score_after=0.0,
            stability_percent_after=0.0,
            high_rank_ratio=0.0,
            ok=False,
            reason=f"no candidate met stability>{stability_threshold:.2f}",
        )

    man_after, hid_after, _unified_after, abs_after, st_score, st_pct, high_ratio = best_payload
    return HiddenElixirResult(
        name1=n1,
        name2=n2,
        merged=merged,
        word=best_word,
        letters=list(best_word),
        manifest_percent_before=float(base_manifest),
        manifest_percent_after=round(float(man_after), 2),
        hidden_percent_before=float(base_hidden),
        hidden_percent_after=round(float(hid_after), 2),
        absolute_balance_before=float(base_abs),
        absolute_balance_after=round(float(abs_after), 2),
        stability_score_after=round(float(st_score), 6),
        stability_percent_after=float(st_pct),
        high_rank_ratio=round(float(high_ratio), 4),
        ok=True,
        reason="",
    )


_CHALDEAN_ORDER: Tuple[str, ...] = ("Saturn", "Jupiter", "Mars", "Sun", "Venus", "Mercury", "Moon")

# Weekday mapping for the ruling planet of the day.
# Python: Monday=0 .. Sunday=6
_WEEKDAY_PLANET: Dict[int, str] = {
    0: "Moon",  # Monday
    1: "Mars",  # Tuesday
    2: "Mercury",  # Wednesday
    3: "Jupiter",  # Thursday
    4: "Venus",  # Friday
    5: "Saturn",  # Saturday
    6: "Sun",  # Sunday
}

_PLANET_AR: Dict[str, str] = {
    "Sun": "الشمس",
    "Moon": "القمر",
    "Mars": "المريخ",
    "Mercury": "عطارد",
    "Jupiter": "المشتري",
    "Venus": "الزهرة",
    "Saturn": "زحل",
}

# Temporal Law (Page 301): 7 Metals <-> 7 Planets
_PLANET_TO_METAL: Dict[str, str] = {
    "Sun": "Gold",
    "Moon": "Silver",
    "Mars": "Iron",
    "Mercury": "Mercury",
    "Jupiter": "Tin",
    "Venus": "Copper",
    "Saturn": "Lead",
}


def current_hour_influence(*, when: Optional[datetime] = None) -> Dict[str, str]:
    """Return metadata for the current planetary hour based on the system clock.

    Note: Traditional planetary hours begin at sunrise; the manuscript requirement here
    only states "system's clock". This implementation uses the local weekday + clock hour.
    """

    dt = when or datetime.now()
    day_planet = _WEEKDAY_PLANET.get(dt.weekday(), "Sun")
    start = _CHALDEAN_ORDER.index(day_planet)
    planet = _CHALDEAN_ORDER[(start + int(dt.hour)) % 7]
    metal_key = _PLANET_TO_METAL.get(planet, "Gold")
    metal_ar = SEVEN_METALS_VECTORS.get(metal_key, (SEVEN_METALS_AR.get(metal_key, ""), (0.25, 0.25, 0.25, 0.25)))[0]
    return {
        "planet": planet,
        "planet_ar": _PLANET_AR.get(planet, planet),
        "metal": metal_key,
        "metal_ar": metal_ar,
        "hour": f"{dt.hour:02d}",
        "weekday": str(dt.weekday()),
    }


def _apply_temporal_influence(
    units: Dict[str, int],
    *,
    when: Optional[datetime] = None,
    strength: float = 0.03,
) -> Tuple[Dict[str, int], Dict[str, str]]:
    """Blend the nature distribution slightly toward the current planetary-hour metal."""

    meta = current_hour_influence(when=when)
    total = int(sum(int(v) for v in units.values()))
    if total <= 0:
        return dict(units), meta

    a = float(max(0.0, min(0.20, strength)))
    v = _vector_from_units(units)
    metal_key = meta.get("metal", "Gold")
    metal_tuple = SEVEN_METALS_VECTORS.get(metal_key, ("الذهب", (0.25, 0.25, 0.25, 0.25)))[1]
    mv = _vector_from_metal_tuple(metal_tuple)
    blended = {k: (1.0 - a) * float(v.get(k, 0.0)) + a * float(mv.get(k, 0.0)) for k in ITIDAL_VECTOR.keys()}

    scaled = {k: int(round(float(blended.get(k, 0.0)) * float(total))) for k in ITIDAL_VECTOR.keys()}
    diff = total - int(sum(scaled.values()))
    if diff != 0:
        # Put the rounding residue into the largest component to preserve totals.
        kmax = max(scaled.keys(), key=lambda k: scaled[k])
        scaled[kmax] += diff
    meta["strength"] = f"{a:.3f}"
    return scaled, meta


def apply_temporal_influence(
    units: Dict[str, int],
    *,
    when: Optional[datetime] = None,
    strength: float = 0.03,
) -> Tuple[Dict[str, int], Dict[str, str]]:
    """Public wrapper for Temporal Law influence (Page 301)."""

    return _apply_temporal_influence(units, when=when, strength=strength)


def sensory_profile_from_vector(v: Dict[str, float]) -> Dict[str, str]:
    """Map the dominant balance to a sensory profile (Page 15)."""

    itidal = _itidal_percent_from_vector(v)
    if itidal >= 92.0:
        return {"sense_ar": "لمس", "reason_ar": "قرب من الاعتدال الجابري"}

    dominant = max(("heat", "cold", "humidity", "dryness"), key=lambda k: float(v.get(k, 0.0)))
    mapping = {
        "heat": "بصر",
        "cold": "سمع",
        "humidity": "ذوق",
        "dryness": "شم",
    }
    return {"sense_ar": mapping.get(dominant, "لمس"), "reason_ar": f"غلبة {dominant}"}


def _net_forces_from_units(units: Dict[str, int]) -> Dict[str, str]:
    h = int(units.get("heat", 0))
    c = int(units.get("cold", 0))
    d = int(units.get("dryness", 0))
    u = int(units.get("humidity", 0))

    def fmt(x: int) -> str:
        return Sexagesimal.from_total_fourth_units(max(0, int(x))).format(include_subminutes=False)

    hw = "heat" if h >= c else "cold"
    dw = "dryness" if d >= u else "humidity"
    return {
        "heat_vs_cold_winner": hw,
        "heat_vs_cold_net": fmt(abs(h - c)),
        "dryness_vs_humidity_winner": dw,
        "dryness_vs_humidity_net": fmt(abs(d - u)),
    }


def _combine_units(a: Dict[str, int], b: Dict[str, int]) -> Dict[str, int]:
    return {
        "heat": int(a.get("heat", 0)) + int(b.get("heat", 0)),
        "cold": int(a.get("cold", 0)) + int(b.get("cold", 0)),
        "dryness": int(a.get("dryness", 0)) + int(b.get("dryness", 0)),
        "humidity": int(a.get("humidity", 0)) + int(b.get("humidity", 0)),
    }


def _vector_from_units(units: Dict[str, int]) -> Dict[str, float]:
    total = float(sum(max(0, int(v)) for v in units.values()))
    if total <= 0:
        return {"heat": 0.0, "cold": 0.0, "dryness": 0.0, "humidity": 0.0}
    return {k: max(0.0, float(int(units.get(k, 0)))) / total for k in ("heat", "cold", "dryness", "humidity")}


def _l1_distance(a: Dict[str, float], b: Dict[str, float]) -> float:
    return sum(abs(float(a.get(k, 0.0)) - float(b.get(k, 0.0))) for k in ("heat", "cold", "dryness", "humidity"))


def _l2_distance(a: Dict[str, float], b: Dict[str, float]) -> float:
    return math.sqrt(
        sum(
            (float(a.get(k, 0.0)) - float(b.get(k, 0.0))) ** 2
            for k in ("heat", "cold", "dryness", "humidity")
        )
    )


# Ref: Kitab al-Hasil, Page 214 (Equilibrium)
ITIDAL_VECTOR: Dict[str, float] = {"heat": 0.25, "cold": 0.25, "dryness": 0.25, "humidity": 0.25}


# Reference: Kitab al-Hasil, Page 281 - The Scale of Spiritual Essences.
# This implementation follows the spec: essences are assigned from dominant nature ratios.
# The five supported essences:
# - نوراني: high heat + high humidity
# - جوهري: perfect equilibrium (1:1:1:1)
# - أثيري: high heat + high dryness
# - سيّال: high cold + high humidity
# - أرضي: absolute dryness (dominant dryness)
SPIRITUAL_ESSENCE_DESCRIPTIONS: Dict[str, str] = {
    "النوراني": "غلبة الحرارة والرطوبة؛ يرمز للإشراق والطاقة.",
    "الجوهري": "حالة الاعتدال الجابري التام (١:١:١:١)؛ يرمز للكمال والثبات.",
    "الأثيري": "غلبة الحرارة واليبوسة؛ يرمز للحدة والنفاذ.",
    "السيّال": "غلبة البرودة والرطوبة؛ يرمز للمرونة والاحتواء.",
    "الأرضي": "غلبة اليبوسة؛ يرمز للتجسد والواقعية.",
}


def _itidal_percent_from_vector(v: Dict[str, float]) -> float:
    # Max L2 distance in the simplex from uniform is sqrt(0.75).
    max_dist = math.sqrt(0.75)
    dist = _l2_distance(v, ITIDAL_VECTOR)
    return max(0.0, 1.0 - (dist / max_dist)) * 100.0


def _itidal_percent_from_units(units: Dict[str, int]) -> float:
    return _itidal_percent_from_vector(_vector_from_units(units))


def _vector_from_metal_tuple(t: Tuple[float, float, float, float]) -> Dict[str, float]:
    h, c, d, u = t
    return {"heat": float(h), "cold": float(c), "dryness": float(d), "humidity": float(u)}


def _affinity_from_vector(v: Dict[str, float]) -> Tuple[str, str, float]:
    # Euclidean distance between distributions. Maximum possible L2 between two simplex vertices is sqrt(2).
    max_dist = math.sqrt(2.0)
    best_key = "Gold"
    best_name_ar = SEVEN_METALS_VECTORS["Gold"][0]
    best_dist = 10.0
    for metal_key, (metal_ar, vec4) in SEVEN_METALS_VECTORS.items():
        mv = _vector_from_metal_tuple(vec4)
        d = _l2_distance(v, mv)
        if d < best_dist:
            best_dist = d
            best_key = metal_key
            best_name_ar = metal_ar
    similarity = max(0.0, 1.0 - (best_dist / max_dist)) * 100.0
    return best_key, best_name_ar, similarity


def _pair_confidence(v: Dict[str, float], a: str, b: str) -> float:
    """0..100 confidence based on the shared dominance of two natures."""
    # min(a,b) is maximized at 0.5 (when a=b=0.5). Scale to 0..100.
    return max(0.0, min(float(v.get(a, 0.0)), float(v.get(b, 0.0))) * 2.0) * 100.0


def _spiritual_essence_from_vector(v: Dict[str, float]) -> Tuple[str, str, float]:
    """Return (essence_ar, description_ar, confidence_percent).

    Rule-based classifier (Page 281, spec): dominant nature ratios.
    """
    v = {k: float(v.get(k, 0.0)) for k in ("heat", "cold", "dryness", "humidity")}

    itidal_conf = _itidal_percent_from_vector(v)
    earthly_conf = max(0.0, min(1.0, v.get("dryness", 0.0))) * 100.0
    luminous_conf = _pair_confidence(v, "heat", "humidity")
    ethereal_conf = _pair_confidence(v, "heat", "dryness")
    flowing_conf = _pair_confidence(v, "cold", "humidity")

    # If we are very close to perfect equilibrium, prefer the "Substantial" essence.
    if itidal_conf >= 92.0:
        return "الجوهري", SPIRITUAL_ESSENCE_DESCRIPTIONS["الجوهري"], itidal_conf

    candidates: List[Tuple[str, float]] = [
        ("النوراني", luminous_conf),
        ("الأثيري", ethereal_conf),
        ("السيّال", flowing_conf),
        ("الأرضي", earthly_conf),
        ("الجوهري", itidal_conf),
    ]
    name_ar, conf = max(candidates, key=lambda x: float(x[1]))
    return name_ar, SPIRITUAL_ESSENCE_DESCRIPTIONS[name_ar], float(conf)


def detect_spiritual_essence(
    name: str,
    *,
    engine: Optional[MawazinEngine] = None,
    temporal: bool = False,
    when: Optional[datetime] = None,
    temporal_strength: float = 0.03,
) -> Tuple[str, str, float]:
    """Detect the spiritual essence (Page 281) from dominant nature ratios.

    Returns: (essence_name_ar, short_description_ar, confidence_percent)
    """
    engine = engine or MawazinEngine(strict=True)
    if not str(name).strip():
        raise ValueError("name must be non-empty")
    units = _units_profile(engine, name)
    if temporal:
        units, _meta = _apply_temporal_influence(units, when=when, strength=temporal_strength)
    v = _vector_from_units(units)
    return _spiritual_essence_from_vector(v)


def identify_nature_affinity(
    name: str,
    *,
    engine: Optional[MawazinEngine] = None,
    temporal: bool = False,
    when: Optional[datetime] = None,
    temporal_strength: float = 0.03,
) -> Tuple[str, str, float]:
    """Classify a substance by the closest of the Seven Metals (Page 11).

    Returns: (metal_key_english, metal_name_arabic, similarity_percent)
    """

    engine = engine or MawazinEngine(strict=True)

    # If the input is exactly one of the metals' Arabic names, treat it as the canonical vector.
    normalized = engine.normalize(name).strip()
    for metal_key, ar_name in SEVEN_METALS_AR.items():
        if normalized == engine.normalize(ar_name):
            metal_ar, vec4 = SEVEN_METALS_VECTORS.get(metal_key, (ar_name, (0.25, 0.25, 0.25, 0.25)))
            return metal_key, metal_ar, 100.0

    units = _units_profile(engine, name)
    if temporal:
        units, _meta = _apply_temporal_influence(units, when=when, strength=temporal_strength)
    v = _vector_from_units(units)
    return _affinity_from_vector(v)


def _pair_scores(heat: Sexagesimal, cold: Sexagesimal, dryness: Sexagesimal, humidity: Sexagesimal) -> Dict[str, float]:
    return {
        "heat_cold": _score_pair(heat, cold) * 100.0,
        "dryness_humidity": _score_pair(dryness, humidity) * 100.0,
    }


def _deficit_for_pair(
    pair: str,
    heat: Sexagesimal,
    cold: Sexagesimal,
    dryness: Sexagesimal,
    humidity: Sexagesimal,
) -> Tuple[str, Sexagesimal]:
    if pair == "heat_cold":
        if heat.total_fourth_units <= cold.total_fourth_units:
            return ("heat", _abs_diff(heat, cold))
        return ("cold", _abs_diff(heat, cold))
    if pair == "dryness_humidity":
        if dryness.total_fourth_units <= humidity.total_fourth_units:
            return ("dryness", _abs_diff(dryness, humidity))
        return ("humidity", _abs_diff(dryness, humidity))
    raise ValueError(f"Unknown pair: {pair}")


def _letters_for_nature(engine: MawazinEngine, nature: str) -> List[Tuple[str, Sexagesimal]]:
    letters: List[Tuple[str, Sexagesimal]] = []
    for ch in engine.ARABIC_28:
        if engine.nature_of(ch) == nature:
            letters.append((ch, engine.letter_value(ch).sexagesimal))
    # Sort ascending by weight for stable search and nicer words
    letters.sort(key=lambda x: x[1].total_fourth_units)
    return letters


def _sum_letters(letters: Sequence[Tuple[str, Sexagesimal]], combo: Sequence[int]) -> Sexagesimal:
    total = Sexagesimal(0, 0, 0, 0, 0)
    for idx in combo:
        total = total + letters[idx][1]
    return total


def _search_best_combo(
    *,
    letters: Sequence[Tuple[str, Sexagesimal]],
    apply_addition,  # callable(addition: Sexagesimal) -> float(percent)
    max_len: int,
    prefer_close_to: Optional[Sexagesimal] = None,
) -> Tuple[List[int], float]:
    """Enumerate combinations with repetition up to max_len.

        Tie-breakers:
            1) higher percent
            2) smaller absolute deviation to prefer_close_to (if provided)
            3) fewer letters
            4) smaller added weight
            5) lexicographically smaller word
    """

    best_combo: List[int] = []
    best_percent = apply_addition(Sexagesimal(0, 0, 0, 0, 0))
    best_dev_units: Optional[int] = None
    best_added_units: int = 0

    def combo_word(idxs: Sequence[int]) -> str:
        return "".join(letters[i][0] for i in idxs)

    def consider(idxs: List[int]) -> None:
        nonlocal best_combo, best_percent, best_dev_units, best_added_units
        addition = _sum_letters(letters, idxs)
        percent = apply_addition(addition)
        added_units = addition.total_fourth_units

        dev_units = None
        if prefer_close_to is not None:
            dev_units = _abs_diff(addition, prefer_close_to).total_fourth_units

        if percent > best_percent + 1e-9:
            best_combo = list(idxs)
            best_percent = percent
            best_dev_units = dev_units
            best_added_units = added_units
            return

        if abs(percent - best_percent) <= 1e-9 and prefer_close_to is not None:
            if best_dev_units is None or (dev_units is not None and dev_units < best_dev_units):
                best_combo = list(idxs)
                best_dev_units = dev_units
                return
            if dev_units == best_dev_units:
                if len(idxs) < len(best_combo):
                    best_combo = list(idxs)
                    best_added_units = added_units
                    return
                if len(idxs) == len(best_combo):
                    if added_units < best_added_units:
                        best_combo = list(idxs)
                        best_added_units = added_units
                        return
                    if added_units == best_added_units and combo_word(idxs) < combo_word(best_combo):
                        best_combo = list(idxs)
                        return

        if abs(percent - best_percent) <= 1e-9 and prefer_close_to is None:
            if len(idxs) < len(best_combo):
                best_combo = list(idxs)
                best_added_units = added_units
                return
            if len(idxs) == len(best_combo):
                if added_units < best_added_units:
                    best_combo = list(idxs)
                    best_added_units = added_units
                    return
                if added_units == best_added_units and combo_word(idxs) < combo_word(best_combo):
                    best_combo = list(idxs)
                    return

    # Depth-first enumeration of combinations with repetition (non-decreasing indices)
    def rec(start: int, remaining: int, current: List[int]) -> None:
        consider(current)
        if remaining == 0:
            return
        for i in range(start, len(letters)):
            current.append(i)
            rec(i, remaining - 1, current)
            current.pop()

    rec(0, max_len, [])
    return best_combo, best_percent


def _qualitative_description(
    heat: Sexagesimal,
    cold: Sexagesimal,
    dryness: Sexagesimal,
    humidity: Sexagesimal,
    percent: float,
) -> str:
    # Overall label by percent
    if percent >= 90:
        base = "Harmonious"
    elif percent >= 75:
        base = "Mostly Harmonious"
    elif percent >= 55:
        base = "Mixed"
    else:
        base = "Volatile"

    # Add dominant imbalance hints
    hints = []

    if heat.total_fourth_units > cold.total_fourth_units:
        hints.append("Oppressive Heat")
    elif cold.total_fourth_units > heat.total_fourth_units:
        hints.append("Excessive Cold")

    if dryness.total_fourth_units > humidity.total_fourth_units:
        hints.append("Harsh Dryness")
    elif humidity.total_fourth_units > dryness.total_fourth_units:
        hints.append("Excessive Humidity")

    # If both pairs are near-equal, keep it clean
    if percent >= 90:
        return base

    # If there is no clear hint (rare), return base.
    if not hints:
        return base

    return f"{base}: " + ", ".join(hints)


def check_compatibility(
    name1: str,
    name2: str,
    *,
    engine: Optional[MawazinEngine] = None,
    temporal: bool = False,
    when: Optional[datetime] = None,
    temporal_strength: float = 0.03,
) -> CompatibilityResult:
    """Check compatibility of two names based on the Law of Opposites.

    Steps:
    - Compute individual total_balance profiles
    - Sum into a combined profile
    - Compute deviation for opposite pairs (Heat vs Cold, Dryness vs Humidity)
    - Convert deviations into a compatibility percentage (0..100)

    Returns a structured result plus a qualitative description.
    """

    engine = engine or MawazinEngine(strict=True)

    b1 = engine.total_balance(name1, detailed=False)
    b2 = engine.total_balance(name2, detailed=False)

    v1_heat: Sexagesimal = b1["totals"]["heat"]["value"]  # type: ignore[assignment]
    v1_cold: Sexagesimal = b1["totals"]["cold"]["value"]  # type: ignore[assignment]
    v1_dry: Sexagesimal = b1["totals"]["dryness"]["value"]  # type: ignore[assignment]
    v1_hum: Sexagesimal = b1["totals"]["humidity"]["value"]  # type: ignore[assignment]

    v2_heat: Sexagesimal = b2["totals"]["heat"]["value"]  # type: ignore[assignment]
    v2_cold: Sexagesimal = b2["totals"]["cold"]["value"]  # type: ignore[assignment]
    v2_dry: Sexagesimal = b2["totals"]["dryness"]["value"]  # type: ignore[assignment]
    v2_hum: Sexagesimal = b2["totals"]["humidity"]["value"]  # type: ignore[assignment]

    combined_heat = v1_heat + v2_heat
    combined_cold = v1_cold + v2_cold
    combined_dry = v1_dry + v2_dry
    combined_hum = v1_hum + v2_hum

    dev_fire_water = _abs_diff(combined_heat, combined_cold)
    dev_earth_air = _abs_diff(combined_dry, combined_hum)

    # Ref: Kitab al-Hasil, Page 214 (Equilibrium)
    # True I'tidal is the 1:1:1:1 normalized ratio across the Four Natures.
    combined_units = {
        "heat": combined_heat.total_fourth_units,
        "cold": combined_cold.total_fourth_units,
        "dryness": combined_dry.total_fourth_units,
        "humidity": combined_hum.total_fourth_units,
    }

    temporal_meta: Optional[Dict[str, str]] = None
    if temporal:
        combined_units, temporal_meta = _apply_temporal_influence(
            combined_units,
            when=when,
            strength=temporal_strength,
        )

    percent = round(_itidal_percent_from_units(combined_units), 2)

    description = _qualitative_description(combined_heat, combined_cold, combined_dry, combined_hum, percent)

    metal_key, metal_ar, metal_similarity = _affinity_from_vector(_vector_from_units(combined_units))
    description = f"{description} | Affinity: This nature resembles {metal_key} ({metal_ar}) {metal_similarity:.1f}%"

    v_combined = _vector_from_units(combined_units)
    sensory = sensory_profile_from_vector(v_combined)
    essence_divider = spiritual_essence_divider_from_vector(v_combined)
    net_forces = _net_forces_from_units(combined_units)

    profile1 = {
        "heat": b1["totals"]["heat"]["formatted"],
        "cold": b1["totals"]["cold"]["formatted"],
        "dryness": b1["totals"]["dryness"]["formatted"],
        "humidity": b1["totals"]["humidity"]["formatted"],
    }
    profile2 = {
        "heat": b2["totals"]["heat"]["formatted"],
        "cold": b2["totals"]["cold"]["formatted"],
        "dryness": b2["totals"]["dryness"]["formatted"],
        "humidity": b2["totals"]["humidity"]["formatted"],
    }

    combined = {
        "heat": combined_heat.format(include_subminutes=False),
        "cold": combined_cold.format(include_subminutes=False),
        "dryness": combined_dry.format(include_subminutes=False),
        "humidity": combined_hum.format(include_subminutes=False),
    }

    deviations = {
        "heat_vs_cold": dev_fire_water.format(include_subminutes=False),
        "dryness_vs_humidity": dev_earth_air.format(include_subminutes=False),
        "itidal_distance": f"{100.0 - percent:.2f}%",
    }

    return CompatibilityResult(
        name1=name1,
        name2=name2,
        profile1=profile1,
        profile2=profile2,
        combined=combined,
        deviations=deviations,
        percent=percent,
        description=description,
        temporal=temporal_meta,
        sensory=sensory,
        essence_divider=essence_divider,
        net_forces=net_forces,
    )


def suggest_remedy(
    name1: str,
    name2: str,
    *,
    target_percent: float = 90.0,
    max_letters_per_step: int = 6,
    max_steps: int = 4,
    engine: Optional[MawazinEngine] = None,
) -> RemedyResult:
    """Suggest a balancing suffix (لقب موازن) to improve compatibility.

        Great Elixir Algorithm (Page 254, refined):
        - Construct a "Balanced Word" (كلمة موزونة) rather than a random letter bag.
        - The word is searched as an ordered sequence (important because rank multipliers
          are positional; Page 10).
        - Objective: maximize I'tidal improvement on the combined profile, while
          minimizing the word's internal conflict (Opposition; Pages 4–6) and
          maximizing affinity to Gold (Page 11) as a perfection anchor.
    """

    def _internal_conflict_ratio(units: Dict[str, int]) -> float:
        total = float(sum(max(0, int(v)) for v in units.values()))
        if total <= 0:
            return 0.0
        h = float(units.get("heat", 0))
        c = float(units.get("cold", 0))
        d = float(units.get("dryness", 0))
        u = float(units.get("humidity", 0))
        return (abs(h - c) + abs(d - u)) / total

    def _gold_similarity_percent(v: Dict[str, float]) -> float:
        max_dist = math.sqrt(2.0)
        gold_tuple = SEVEN_METALS_VECTORS.get("Gold", ("الذهب", (0.25, 0.25, 0.25, 0.25)))[1]
        gv = _vector_from_metal_tuple(gold_tuple)
        d = _l2_distance(v, gv)
        return max(0.0, 1.0 - (d / max_dist)) * 100.0

    def _units_from_word(w: str) -> Dict[str, int]:
        b = engine.total_balance(w, detailed=False)
        t = b["totals"]
        return {
            "heat": int(t["heat"]["value"].total_fourth_units),
            "cold": int(t["cold"]["value"].total_fourth_units),
            "dryness": int(t["dryness"]["value"].total_fourth_units),
            "humidity": int(t["humidity"]["value"].total_fourth_units),
        }

    def _candidate_pool(current_units: Dict[str, int]) -> List[str]:
        v = _vector_from_units(current_units)
        deficits = {k: float(ITIDAL_VECTOR[k]) - float(v.get(k, 0.0)) for k in ITIDAL_VECTOR.keys()}
        # Top deficit natures + their opposites to allow internal conflict minimization.
        ordered = sorted(deficits.keys(), key=lambda k: deficits[k], reverse=True)
        top = ordered[:2]
        opposites = {"heat": "cold", "cold": "heat", "dryness": "humidity", "humidity": "dryness"}
        natures = list(dict.fromkeys(top + [opposites.get(n, n) for n in top]))

        prioritized: List[str] = []
        for n in natures:
            prioritized.extend([ch for ch, _ in _letters_for_nature(engine, n)])

        # Always allow the full alphabet; prioritize deficit/opposite letters first.
        prioritized = list(dict.fromkeys(prioritized))
        all_letters = list(engine.ARABIC_28)
        remainder = [ch for ch in all_letters if ch not in prioritized]
        return prioritized + remainder

    def _search_balanced_word(
        *,
        current_units: Dict[str, int],
        target: float,
        max_len: int,
        beam_width: int = 220,
    ) -> Tuple[str, float]:
        pool = _candidate_pool(current_units)
        best_word = ""
        best_after = _itidal_percent_from_units(current_units)
        best_score = -1e18

        # Beam search over ordered words (order matters under rank multipliers).
        beams: List[Tuple[str, float]] = [("", 0.0)]

        for _ in range(max_len):
            next_beams: List[Tuple[str, float]] = []
            for prefix, _ in beams:
                for ch in pool:
                    cand = prefix + ch
                    remedy_units = _units_from_word(cand)
                    combined_after = _combine_units(current_units, remedy_units)
                    after = _itidal_percent_from_units(combined_after)

                    # Secondary objectives
                    conflict = _internal_conflict_ratio(remedy_units)
                    gold_remedy = _gold_similarity_percent(_vector_from_units(remedy_units))
                    gold_after = _gold_similarity_percent(_vector_from_units(combined_after))

                    # Score: prioritize reaching/approaching target, then reduce conflict, then gold.
                    score = (
                        (after * 1000.0)
                        - (conflict * 120.0)
                        + (gold_after * 3.0)
                        + (gold_remedy * 1.5)
                        - (len(cand) * 0.25)
                    )

                    next_beams.append((cand, score))

                    if after > best_after + 1e-9 or (abs(after - best_after) <= 1e-9 and score > best_score):
                        best_word = cand
                        best_after = after
                        best_score = score
                        if best_after >= target:
                            # Early exit if we already meet the target.
                            pass

            next_beams.sort(key=lambda x: float(x[1]), reverse=True)
            beams = next_beams[: max(1, int(beam_width))]

        return best_word, float(best_after)

    engine = engine or MawazinEngine(strict=True)
    base = check_compatibility(name1, name2, engine=engine)

    # Work in units for stability; order-specific effects are handled when evaluating candidate words.
    u1 = _units_profile(engine, name1)
    u2 = _units_profile(engine, name2)
    current_units = _combine_units(u1, u2)

    steps: List[RemedyStep] = []
    current_percent = float(base.percent)

    for _ in range(int(max_steps)):
        if current_percent >= float(target_percent) - 1e-9:
            break

        word, best_after = _search_balanced_word(
            current_units=current_units,
            target=float(target_percent),
            max_len=int(max_letters_per_step),
        )

        if not word:
            break

        remedy_units = _units_from_word(word)
        if sum(remedy_units.values()) <= 0:
            break

        current_units = _combine_units(current_units, remedy_units)
        current_percent = round(_itidal_percent_from_units(current_units), 2)

        steps.append(
            RemedyStep(
                pair="great_elixir",
                deficit_nature="itidal",
                needed="-",
                chosen_addition=Sexagesimal.from_total_fourth_units(sum(remedy_units.values())).format(include_subminutes=False),
                letters=list(word),
                word=word,
                percent_after=float(current_percent),
            )
        )

        # Stop early if the search does not improve.
        if current_percent <= float(base.percent) + 1e-9 and len(steps) >= 1:
            break

    final_percent = float(current_percent)

    return RemedyResult(
        name1=name1,
        name2=name2,
        initial_percent=float(base.percent),
        target_percent=float(target_percent),
        final_percent=final_percent,
        steps=steps,
    )
    if current_percent < target_percent and len(steps) < max_steps:
        for _ in range(max_steps - len(steps)):
            if current_percent >= target_percent:
                break

            scores = _pair_scores(heat, cold, dryness, humidity)
            pair = min(scores, key=lambda k: scores[k])
            deficit_nature, needed = _deficit_for_pair(pair, heat, cold, dryness, humidity)
            if needed.total_fourth_units == 0:
                break

            candidates = _letters_for_nature(engine, deficit_nature)
            if not candidates:
                break

            def apply(addition: Sexagesimal) -> float:
                nh = heat
                nc = cold
                nd = dryness
                nu = humidity
                if deficit_nature == "heat":
                    nh = nh + addition
                elif deficit_nature == "cold":
                    nc = nc + addition
                elif deficit_nature == "dryness":
                    nd = nd + addition
                elif deficit_nature == "humidity":
                    nu = nu + addition
                units = {
                    "heat": nh.total_fourth_units,
                    "cold": nc.total_fourth_units,
                    "dryness": nd.total_fourth_units,
                    "humidity": nu.total_fourth_units,
                }
                return _itidal_percent_from_units(units)

            best_combo_idxs, best_after = _search_best_combo(
                letters=candidates,
                apply_addition=apply,
                max_len=max_letters_per_step,
                prefer_close_to=needed,
            )

            addition = _sum_letters(candidates, best_combo_idxs)
            chosen_letters = [candidates[i][0] for i in best_combo_idxs]
            word = "".join(chosen_letters) if chosen_letters else ""

            if deficit_nature == "heat":
                heat = heat + addition
            elif deficit_nature == "cold":
                cold = cold + addition
            elif deficit_nature == "dryness":
                dryness = dryness + addition
            elif deficit_nature == "humidity":
                humidity = humidity + addition

            current_percent = round(float(best_after), 2)

            steps.append(
                RemedyStep(
                    pair=pair,
                    deficit_nature=deficit_nature,
                    needed=needed.format(include_subminutes=False),
                    chosen_addition=addition.format(include_subminutes=False),
                    letters=chosen_letters,
                    word=word,
                    percent_after=current_percent,
                )
            )

    return RemedyResult(
        name1=name1,
        name2=name2,
        initial_percent=base.percent,
        target_percent=target_percent,
        final_percent=current_percent,
        steps=steps,
    )


def format_remedy_report(result: RemedyResult) -> str:
    lines: List[str] = []
    # Ref: Kitab al-Hasil, Page 214 (Equilibrium)
    lines.append("الاعتدال الجابري التام (إعتدال)")
    lines.append(f"Names: {result.name1} + {result.name2}")
    lines.append(f"Initial compatibility: {result.initial_percent:.2f}%")
    lines.append(f"Target compatibility : {result.target_percent:.2f}%")
    if not result.steps:
        lines.append("No remedy found within configured limits.")
        lines.append(f"Final compatibility  : {result.final_percent:.2f}%")
        return "\n".join(lines)

    for i, step in enumerate(result.steps, start=1):
        lines.append(f"Step {i}: Repair pair = {step.pair}")
        lines.append(
            f"  Deficit nature: {step.deficit_nature} | Needed: {step.needed}"
        )
        lines.append(
            f"  Chosen addition: {step.chosen_addition} | Letters: {step.letters}"
        )
        lines.append(f"  Suggested balancing word: {step.word}")
        lines.append(f"  Compatibility after step: {step.percent_after:.2f}%")

    lines.append(f"Final compatibility: {result.final_percent:.2f}%")
    return "\n".join(lines)


def format_compatibility_report(result: CompatibilityResult) -> str:
    lines = []
    lines.append(f"Name 1: {result.name1}")
    lines.append(f"  Heat     : {result.profile1['heat']}")
    lines.append(f"  Cold     : {result.profile1['cold']}")
    lines.append(f"  Dryness  : {result.profile1['dryness']}")
    lines.append(f"  Humidity : {result.profile1['humidity']}")

    lines.append(f"Name 2: {result.name2}")
    lines.append(f"  Heat     : {result.profile2['heat']}")
    lines.append(f"  Cold     : {result.profile2['cold']}")
    lines.append(f"  Dryness  : {result.profile2['dryness']}")
    lines.append(f"  Humidity : {result.profile2['humidity']}")

    lines.append("Combined profile:")
    lines.append(f"  Heat     : {result.combined['heat']}")
    lines.append(f"  Cold     : {result.combined['cold']}")
    lines.append(f"  Dryness  : {result.combined['dryness']}")
    lines.append(f"  Humidity : {result.combined['humidity']}")

    lines.append("Equilibrium deviation (opposites):")
    lines.append(f"  |Heat-Cold|        : {result.deviations['heat_vs_cold']}")
    lines.append(f"  |Dryness-Humidity| : {result.deviations['dryness_vs_humidity']}")

    if "itidal_distance" in result.deviations:
        lines.append(f"I'tidal distance (Page 214): {result.deviations['itidal_distance']}")

    lines.append(f"Compatibility: {result.percent:.2f}%")
    lines.append(f"Assessment   : {result.description}")

    return "\n".join(lines)


if __name__ == "__main__":
    r = check_compatibility("أحمد", "نبيل")
    print(format_compatibility_report(r))

    remedy = suggest_remedy("أحمد", "نبيل")
    print("\n--- Remedy Suggestion ---")
    print(format_remedy_report(remedy))
