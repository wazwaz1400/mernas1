"""mawazin_web.py

NiceGUI web dashboard for the Jaberian Mawāzīn system.

Goals (per spec):
- Luxury alchemical dashboard aesthetic
- Two floating-label inputs (Name 1 / Name 2)
- Nature cards with high-end progress bars
- Spiritual essence badge (Page 281) via detect_spiritual_essence
- Plotly radar chart
- Manuscript View tab: digitized tables (Pages 4–6) and formulas (Pages 9–10)

Run:
  python3 mawazin_web.py

Then open the printed URL (default: http://localhost:8080).
"""

from __future__ import annotations

from dataclasses import dataclass
import argparse
from datetime import datetime
import io
import os
import re
import math
from typing import Dict, List, Optional, Tuple

from nicegui import ui

from compatibility_analyzer import (
    apply_temporal_influence,
    check_compatibility,
    current_hour_influence,
    diagnose_hidden_corruption,
    detect_spiritual_essence,
    generate_jaberean_insight,
    identify_nature_affinity,
    sensory_profile_from_vector,
    spiritual_essence_divider_from_vector,
    suggest_hidden_elixir,
    suggest_remedy,
)
from mawazin_engine import MawazinEngine, Sexagesimal


# Theme (requested)
BG = "#111111"
SIDEBAR = "#1a1a1a"
ACCENT = "#D4AF37"  # Gold
TEXT = "#f0f0f0"
MUTED = "#b8b8b8"
EMERALD = "#2e8b57"
DANGER = "#e05a5a"
BATIN_ACCENT = "#6d28d9"  # Deep violet for the Hidden realm
PARCHMENT = "#f3e7c3"  # Parchment-style panel (requested)


_AR_RE = re.compile(r"[\u0600-\u06FF]")


def ar(text: str) -> str:
    """Arabic rendering helper for the WEB UI.

    Browsers handle Arabic shaping + bidi correctly when the DOM is RTL.
    Applying `arabic_reshaper`/`python-bidi` here often causes double shaping/reversal,
    which shows up as "أحرف مقطعة" or mirrored punctuation.

    So for the NiceGUI web UI we return the raw string unchanged.
    """

    return str(text)


def fix_ar(text: str, *, target: str = "web") -> str:
    """Fix Arabic shaping + bidi.

    - target='web': return raw text (browser handles shaping/bidi; avoids double reversal)
    - target='pdf': apply arabic_reshaper + bidi (ReportLab/Matplotlib need it)
    """

    s = str(text)
    if target != "pdf":
        return s
    if not _AR_RE.search(s):
        return s
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        return get_display(arabic_reshaper.reshape(s))
    except Exception:
        return s


def fix_ar_pdf(text: str) -> str:
    """Compatibility wrapper for older code paths."""

    return fix_ar(text, target="pdf")


def _find_arabic_font_path() -> Optional[str]:
    """Find a system TTF font with Arabic glyphs.

    Prefers Amiri/Cairo if installed, otherwise falls back to DejaVuSans.
    """

    candidates = [
        # Common Linux locations
        "/usr/share/fonts/truetype/amiri/Amiri-Regular.ttf",
        "/usr/share/fonts/truetype/amiri/AmiriQuran-Regular.ttf",
        "/usr/share/fonts/truetype/cairo/Cairo-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def _build_radar_png(values: Dict[str, float]) -> bytes:
    """Render a radar chart image (PNG) for the PDF."""

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    keys = ["heat", "cold", "dryness", "humidity"]
    labels = [fix_ar("الحرارة", target="pdf"), fix_ar("البرودة", target="pdf"), fix_ar("اليبوسة", target="pdf"), fix_ar("الرطوبة", target="pdf")]
    raw = [max(0.0, float(values.get(k, 0.0))) for k in keys]
    total = sum(raw)
    vals = [v / total for v in raw] if total > 0 else [0.0, 0.0, 0.0, 0.0]

    angles = np.linspace(0, 2 * np.pi, len(vals), endpoint=False).tolist()
    vals = vals + [vals[0]]
    angles = angles + [angles[0]]
    labels_closed = labels + [labels[0]]

    plt.rcParams["font.family"] = "DejaVu Sans"
    fig = plt.figure(figsize=(4.0, 4.0), dpi=150)
    ax = plt.subplot(111, polar=True)
    fig.patch.set_facecolor("#f3e7c3")
    ax.set_facecolor("#f3e7c3")
    ax.plot(angles, vals, color="#2e8b57", linewidth=2)
    ax.fill(angles, vals, color="#2e8b57", alpha=0.25)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels_closed[:-1], fontsize=10)
    ax.set_yticklabels([])
    ax.set_ylim(0, 1)
    ax.grid(color="#b8b0a0", alpha=0.6)

    buf = io.BytesIO()
    plt.tight_layout(pad=1.0)
    fig.savefig(buf, format="png", transparent=False)
    plt.close(fig)
    return buf.getvalue()


def _generate_pdf_report(
    *,
    engine: MawazinEngine,
    name1: str,
    name2: str,
) -> bytes:
    """Generate a professional PDF report as bytes."""

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    n1 = str(name1).strip()
    n2 = str(name2).strip()
    if not n1 or not n2:
        raise ValueError("name1 and name2 must be non-empty")

    merged = f"{n1}{n2}"
    comp = check_compatibility(n1, n2, engine=engine, temporal=True)
    dist_to_itidal = max(0.0, 100.0 - float(comp.percent))
    metal_key, metal_ar, metal_sim = identify_nature_affinity(merged, engine=engine, temporal=True)
    essence_ar, essence_desc, essence_conf = detect_spiritual_essence(merged, engine=engine, temporal=True)
    remedy = suggest_remedy(n1, n2, target_percent=90.0, engine=engine)
    jaberean = generate_jaberean_insight(n1, n2, engine=engine, temporal=True)

    bal = engine.total_balance(merged, detailed=False)
    totals = bal["totals"]
    physical_totals = bal.get("physical_totals") or {}
    heat: Sexagesimal = totals["heat"]["value"]
    cold: Sexagesimal = totals["cold"]["value"]
    dry: Sexagesimal = totals["dryness"]["value"]
    hum: Sexagesimal = totals["humidity"]["value"]

    # Temporal Law influences the distribution slightly; use it for the radar.
    totals_u = {
        "heat": int(heat.total_fourth_units),
        "cold": int(cold.total_fourth_units),
        "dryness": int(dry.total_fourth_units),
        "humidity": int(hum.total_fourth_units),
    }
    radar_units, _radar_meta = apply_temporal_influence(totals_u)

    # Fonts
    font_name = "Helvetica"
    font_path = _find_arabic_font_path()
    if font_path:
        try:
            pdfmetrics.registerFont(TTFont("AR", font_path))
            font_name = "AR"
        except Exception:
            font_name = "Helvetica"

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    w, h = A4

    parchment = (0.953, 0.906, 0.765)  # ~ #f3e7c3
    gold = (0.831, 0.686, 0.216)  # ~ #d4af37
    ink = (0.12, 0.12, 0.12)

    # Background
    c.setFillColorRGB(*parchment)
    c.rect(0, 0, w, h, fill=1, stroke=0)

    def right_text(x_right: float, y: float, text: str, size: int = 12, color=ink) -> None:
        c.setFont(font_name, size)
        c.setFillColorRGB(*color)
        c.drawRightString(x_right, y, fix_ar(text, target="pdf"))

    def left_text(x: float, y: float, text: str, size: int = 12, color=ink) -> None:
        c.setFont(font_name, size)
        c.setFillColorRGB(*color)
        c.drawString(x, y, fix_ar(text, target="pdf"))

    margin = 40
    y = h - 50

    # Header
    c.setFillColorRGB(*gold)
    c.setFont(font_name, 20)
    c.drawCentredString(w / 2, y, fix_ar("تقرير ميزان جابر - مستخرج من كتاب الحاصل", target="pdf"))
    y -= 28
    c.setStrokeColorRGB(*gold)
    c.setLineWidth(1.2)
    c.line(margin, y, w - margin, y)
    y -= 20

    # Summary
    right_text(w - margin, y, f"المدخلات: {n1} + {n2}", 12)
    y -= 16
    right_text(w - margin, y, f"تاريخ الحساب: {datetime.now().strftime('%Y-%m-%d %H:%M')}", 11)
    y -= 22

    # Ref: Kitab al-Hasil, Page 9 (Kingdom Matrix)
    kmeta = bal.get("kingdom") if isinstance(bal, dict) else None
    if isinstance(kmeta, dict):
        selected = str(kmeta.get("selected", "plant"))
        k_ar = {"plant": "نبات", "animal": "حيوان", "stone": "حجر"}.get(selected, selected)
        factors = kmeta.get("factors") if isinstance(kmeta.get("factors"), dict) else {}
        right_text(w - margin, y, f"المملكة المختارة: {k_ar}", 11)
        y -= 14
        try:
            right_text(
                w - margin,
                y,
                f"معاملات الطبائع: حرارة×{float(factors.get('heat', 1.0)):.2f} | برودة×{float(factors.get('cold', 1.0)):.2f} | يبوسة×{float(factors.get('dryness', 1.0)):.2f} | رطوبة×{float(factors.get('humidity', 1.0)):.2f}",
                10,
            )
            y -= 18
        except Exception:
            y -= 6

    # Ref: Kitab al-Hasil, Page 10 (Saturation & Corruption Guard)
    cr = bal.get("corruption_risk") if isinstance(bal, dict) else None
    if isinstance(cr, dict) and bool(cr.get("triggered")):
        right_text(w - margin, y, "تحذير: إفراط طبعي - خطر فساد الميزان", 10, color=(0.75, 0.18, 0.18))
        y -= 18

    # Temporal / Sensory / Net forces
    if getattr(comp, "temporal", None):
        t = comp.temporal or {}
        right_text(
            w - margin,
            y,
            f"تأثير الساعة: {t.get('planet_ar','—')} | المعدن: {t.get('metal_ar','—')} | قوة: {t.get('strength','—')}",
            10,
        )
        y -= 14
    if getattr(comp, "sensory", None):
        s = comp.sensory or {}
        right_text(w - margin, y, f"الملف الحسي: {s.get('sense_ar','—')}", 10)
        y -= 14
    if getattr(comp, "net_forces", None):
        nf = comp.net_forces or {}
        right_text(
            w - margin,
            y,
            f"القوة الصافية: (حرارة/برودة) {nf.get('heat_vs_cold_winner','—')} {nf.get('heat_vs_cold_net','—')} | (يبوسة/رطوبة) {nf.get('dryness_vs_humidity_winner','—')} {nf.get('dryness_vs_humidity_net','—')}",
            10,
        )
        y -= 18

    # Physical weights summary (before rank multipliers)
    try:
        p_heat = physical_totals.get("heat", {}).get("formatted", "—")
        p_cold = physical_totals.get("cold", {}).get("formatted", "—")
        p_dry = physical_totals.get("dryness", {}).get("formatted", "—")
        p_hum = physical_totals.get("humidity", {}).get("formatted", "—")
        right_text(w - margin, y, f"الأوزان الأصلية: حرارة {p_heat} | برودة {p_cold} | يبوسة {p_dry} | رطوبة {p_hum}", 10)
        y -= 18
    except Exception:
        pass

    # Compatibility
    right_text(w - margin, y, "التوافق (الاعتدال الجابري التام - إعتدال)", 14, color=gold)
    y -= 18
    right_text(w - margin, y, f"نسبة التوافق: {float(comp.percent):.2f}%", 12)
    y -= 16
    right_text(w - margin, y, f"المسافة إلى الاعتدال الجابري: {dist_to_itidal:.2f}%", 11)
    y -= 18

    # Simple gauge bar
    bar_x = margin
    bar_y = y
    bar_w = w - 2 * margin
    bar_h = 12
    c.setStrokeColorRGB(0.2, 0.2, 0.2)
    c.setFillColorRGB(0.92, 0.88, 0.78)
    c.rect(bar_x, bar_y, bar_w, bar_h, fill=1, stroke=1)
    c.setFillColorRGB(*gold)
    c.rect(bar_x, bar_y, bar_w * (float(comp.percent) / 100.0), bar_h, fill=1, stroke=0)
    y -= 26

    # Nature analysis table
    right_text(w - margin, y, "جدول الطبائع (دقة ستينية حتى الروابع)", 14, color=gold)
    y -= 16

    table_x0 = margin
    table_x1 = w - margin
    row_h = 18
    col_w = (table_x1 - table_x0) / 6.0
    headers = ["الطبيعة", "درجة", "دقيقة", "ثانية", "ثالثة", "رابعة"]
    c.setStrokeColorRGB(0.25, 0.22, 0.18)
    c.setLineWidth(0.8)
    c.setFillColorRGB(0.96, 0.93, 0.82)
    c.rect(table_x0, y - row_h, table_x1 - table_x0, row_h, fill=1, stroke=1)
    for i, head in enumerate(headers):
        right_text(table_x0 + col_w * (i + 1) - 6, y - 13, head, 10)
        c.line(table_x0 + col_w * i, y - row_h, table_x0 + col_w * i, y)
    c.line(table_x1, y - row_h, table_x1, y)
    y -= row_h

    def row(nature_ar: str, s: Sexagesimal) -> None:
        nonlocal y
        d, m_, s_, t_, f_ = s.to_components()
        c.setFillColorRGB(0.97, 0.95, 0.86)
        c.rect(table_x0, y - row_h, table_x1 - table_x0, row_h, fill=1, stroke=1)
        cells = [nature_ar, str(d), str(m_), str(s_), str(t_), str(f_)]
        for i, cell in enumerate(cells):
            right_text(table_x0 + col_w * (i + 1) - 6, y - 13, cell, 10)
        for i in range(7):
            c.line(table_x0 + col_w * i, y - row_h, table_x0 + col_w * i, y)
        y -= row_h

    row("الحرارة", heat)
    row("البرودة", cold)
    row("اليبوسة", dry)
    row("الرطوبة", hum)
    y -= 12

    # Visuals: radar image
    right_text(w - margin, y, "الرسوم", 14, color=gold)
    y -= 12
    radar_png = _build_radar_png({k: float(v) for k, v in radar_units.items()})
    img = ImageReader(io.BytesIO(radar_png))
    img_size = 220
    c.drawImage(img, margin, y - img_size + 10, width=img_size, height=img_size, mask='auto')

    # Visual summary (right side)
    right_text(w - margin, y, f"طبيعة مشابهة لـ: {metal_ar} ({float(metal_sim):.1f}%)", 12)
    y -= 16
    right_text(w - margin, y, f"الجوهر الروحاني: {essence_ar} ({essence_conf:.0f}%)", 12)
    y -= 14
    # wrap essence description roughly
    desc = str(essence_desc)
    for chunk in [desc[i:i+52] for i in range(0, len(desc), 52)][:4]:
        right_text(w - margin, y, chunk, 10)
        y -= 12
    y -= 6

    # Remedy / Elixir
    right_text(w - margin, y, "الإكسير (للوصول إلى الاعتدال الجابري التام)", 14, color=gold)
    y -= 16
    if remedy.steps:
        last = remedy.steps[-1]
        right_text(w - margin, y, f"الإضافة المقترحة: {last.word}", 12)
        y -= 14
        right_text(w - margin, y, f"الحروف: {' '.join(last.letters)}", 11)
        y -= 14
        right_text(w - margin, y, f"النسبة بعد العلاج: {remedy.final_percent:.2f}%", 11)
        y -= 14
    else:
        right_text(w - margin, y, "لا يوجد اقتراح علاج ضمن الحدود الحالية.", 11)
        y -= 14

    # Jaberean Assistant (Master's Summary)
    right_text(w - margin, y, "خلاصة الأستاذ", 14, color=gold)
    y -= 16
    try:
        # Keep it short to fit the page; wrap by rough character count.
        insight = str(jaberean).strip()
        insight_lines: List[str] = []
        for raw_line in insight.splitlines():
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            for chunk in [raw_line[i : i + 64] for i in range(0, len(raw_line), 64)]:
                insight_lines.append(chunk)
        for chunk in insight_lines[:10]:
            right_text(w - margin, y, chunk, 10)
            y -= 12
        y -= 6
    except Exception:
        y -= 6

    # Footer references
    c.setStrokeColorRGB(*gold)
    c.line(margin, 70, w - margin, 70)
    right_text(
        w - margin,
        52,
        "مراجع: كتاب الحاصل ص ٤–٦ (الطبائع والحروف) | ص ٩–١٠ (الدقة الستينية) | ص ١١ (المعادن السبعة) | ص ٢١٤ (الإعتدال) | ص ٢٨١ (الجواهر)",
        9,
        color=ink,
    )

    c.showPage()
    c.save()
    return buf.getvalue()


def _sex_to_minutes_value(x: Sexagesimal) -> float:
    d, m, s, t, f = x.to_components()
    # Base-60 precision depth (Degree > Minute > Second > Third > Fourth/Rawabi)
    # Total = Deg + Min/60 + Sec/3600 + Third/216000 + Fourth/12960000
    # Convert the 5-tier sexagesimal value (in degrees) to total minutes.
    # deg_total = Deg + Min/60 + Sec/3600 + Third/216000 + Fourth/12960000
    # minutes_total = deg_total * 60
    return (d * 60.0) + m + (s / 60.0) + (t / 3600.0) + (f / 216000.0)


def _safe_total_balance(engine: MawazinEngine, name: str) -> Optional[dict]:
    name = (name or "").strip()
    if not name:
        return None
    return engine.total_balance(name, detailed=False)


def _combined_active_name(n1: str, n2: str) -> Tuple[str, str]:
    n1 = (n1 or "").strip()
    n2 = (n2 or "").strip()
    if n1 and n2:
        return f"{n1}{n2}", f"{n1} + {n2}"
    if n1:
        return n1, n1
    return n2, n2


def _nature_minutes_from_balance(balance: dict) -> Dict[str, float]:
    totals = balance["totals"]
    heat: Sexagesimal = totals["heat"]["value"]
    cold: Sexagesimal = totals["cold"]["value"]
    dryness: Sexagesimal = totals["dryness"]["value"]
    humidity: Sexagesimal = totals["humidity"]["value"]
    return {
        "heat": _sex_to_minutes_value(heat),
        "cold": _sex_to_minutes_value(cold),
        "dryness": _sex_to_minutes_value(dryness),
        "humidity": _sex_to_minutes_value(humidity),
    }


@dataclass
class NatureCardWidgets:
    value_label: ui.label
    physical_label: ui.label
    bar: ui.linear_progress


def _make_radar_plot(values: Dict[str, float], *, batin: bool = False):
    import plotly.graph_objects as go

    keys = ["heat", "cold", "dryness", "humidity"]
    labels_ar = {
        "heat": fix_ar("الحرارة"),
        "cold": fix_ar("البرودة"),
        "dryness": fix_ar("اليبوسة"),
        "humidity": fix_ar("الرطوبة"),
    }

    raw = [max(0.0, float(values.get(k, 0.0))) for k in keys]
    total = sum(raw)
    vals = [v / total for v in raw] if total > 0 else [0.0, 0.0, 0.0, 0.0]

    # Critical thresholds (I'tirād, Page 165): 75% and 90% of capacity.
    # Here, capacity is interpreted as share of the total (0..1).
    mx = max(vals) if vals else 0.0
    severity = "none"
    if mx >= 0.90:
        severity = "critical"
    elif mx >= 0.75:
        severity = "warning"

    if severity == "critical":
        line_color = DANGER
        fill_color = "rgba(224, 90, 90, 0.22)"
        note = fix_ar("إعتراض: عتبة ٩٠٪")
    elif severity == "warning":
        line_color = ACCENT
        fill_color = "rgba(212, 175, 55, 0.18)"
        note = fix_ar("إعتراض: عتبة ٧٥٪")
    else:
        line_color = BATIN_ACCENT if batin else EMERALD
        fill_color = "rgba(109, 40, 217, 0.22)" if batin else "rgba(46, 139, 87, 0.25)"
        note = ""

    theta = [labels_ar[k] for k in keys] + [labels_ar[keys[0]]]
    r = vals + [vals[0]]

    fig = go.Figure()
    fig.add_trace(
        go.Scatterpolar(
            r=r,
            theta=theta,
            fill="toself",
            line=dict(color=line_color, width=2),
            fillcolor=fill_color,
            name="",
        )
    )

    annotations = []
    if note:
        annotations.append(
            dict(
                text=note,
                x=0.98,
                y=0.98,
                xref="paper",
                yref="paper",
                xanchor="right",
                yanchor="top",
                showarrow=False,
                font=dict(color=line_color, size=12),
            )
        )

    fig.update_layout(
        margin=dict(l=20, r=20, t=20, b=20),
        paper_bgcolor=BG,
        plot_bgcolor=BG,
        font=dict(color=TEXT, size=14),
        annotations=annotations,
        polar=dict(
            bgcolor=BG,
            radialaxis=dict(visible=True, range=[0, 1], gridcolor="#2a2a2a", tickfont=dict(color=MUTED)),
            angularaxis=dict(gridcolor="#2a2a2a", tickfont=dict(color=TEXT)),
        ),
        showlegend=False,
    )
    return fig


def _make_compatibility_gauge(percent: float):
    import plotly.graph_objects as go

    p = float(max(0.0, min(100.0, percent)))
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=p,
            number={"suffix": "%", "font": {"color": TEXT, "size": 28}},
            gauge={
                "axis": {"range": [0, 100], "tickcolor": MUTED},
                "bar": {"color": ACCENT},
                "bgcolor": BG,
                "bordercolor": "#262626",
                "steps": [
                    {"range": [0, 50], "color": "#1c1c1c"},
                    {"range": [50, 75], "color": "#202020"},
                    {"range": [75, 100], "color": "#242424"},
                ],
            },
        )
    )
    fig.update_layout(
        margin=dict(l=20, r=20, t=10, b=10),
        paper_bgcolor=BG,
        plot_bgcolor=BG,
        font=dict(color=TEXT, size=14),
        height=260,
    )
    return fig


def _make_power_shift_gauge(log10_shift: float):
    """Gauge for exponential power shift (log scale).

    Value is log10(shift) where shift is a multiplier (e.g., ×1, ×10, ×1000).
    """

    import plotly.graph_objects as go

    v = max(0.0, float(log10_shift))
    vmax = 8.0
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=v,
            number={"suffix": " log10×"},
            gauge={
                "axis": {"range": [0, vmax]},
                "bar": {"color": ACCENT},
                "bgcolor": BG,
                "borderwidth": 1,
                "bordercolor": SIDEBAR,
                "steps": [
                    {"range": [0, 2], "color": "rgba(46, 139, 87, 0.35)"},
                    {"range": [2, 4], "color": "rgba(46, 139, 87, 0.20)"},
                    {"range": [4, 8], "color": "rgba(224, 90, 90, 0.18)"},
                ],
            },
            title={"text": "Power Shift"},
        )
    )
    fig.update_layout(
        paper_bgcolor=BG,
        plot_bgcolor=BG,
        font={"color": TEXT},
        margin=dict(l=10, r=10, t=35, b=10),
        height=220,
    )
    return fig


def _make_spiritual_gauge(luminous_percent: float):
    """Gauge for the نوراني/ترابي divider.

    Value is luminous percent (heat+humidity axis) on 0..100.
    """

    import plotly.graph_objects as go

    p = float(max(0.0, min(100.0, luminous_percent)))
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=p,
            number={"suffix": "%", "font": {"color": TEXT, "size": 26}},
            gauge={
                "axis": {"range": [0, 100], "tickcolor": MUTED},
                "bar": {"color": ACCENT},
                "bgcolor": BG,
                "bordercolor": "#262626",
                "steps": [
                    {"range": [0, 50], "color": "rgba(224, 90, 90, 0.18)"},
                    {"range": [50, 100], "color": "rgba(46, 139, 87, 0.25)"},
                ],
            },
            title={"text": "Spiritual Axis"},
        )
    )
    fig.update_layout(
        margin=dict(l=15, r=15, t=35, b=10),
        paper_bgcolor=BG,
        plot_bgcolor=BG,
        font=dict(color=TEXT, size=14),
        height=220,
    )
    return fig


def _make_spiritual_bullet_gauge(luminous_percent: float):
    """Horizontal (bullet) gauge for luminous axis percent."""

    import plotly.graph_objects as go

    p = float(max(0.0, min(100.0, luminous_percent)))
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=p,
            number={"suffix": "%", "font": {"color": TEXT, "size": 22}},
            gauge={
                "shape": "bullet",
                "axis": {"range": [0, 100]},
                "bar": {"color": ACCENT},
                "bgcolor": BG,
                "bordercolor": "#262626",
                "steps": [
                    {"range": [0, 50], "color": "rgba(224, 90, 90, 0.18)"},
                    {"range": [50, 100], "color": "rgba(46, 139, 87, 0.25)"},
                ],
            },
            title={"text": "Luminous Axis"},
        )
    )
    fig.update_layout(
        margin=dict(l=20, r=20, t=35, b=10),
        paper_bgcolor=BG,
        plot_bgcolor=BG,
        font=dict(color=TEXT, size=14),
        height=160,
    )
    return fig


def main(*, host: str = "0.0.0.0", port: int = 8080) -> None:
    engine = MawazinEngine(strict=True)

    ui.add_head_html(
        """
        <!-- Tailwind (CDN) -->
        <script src="https://cdn.tailwindcss.com"></script>
        <style>
                    html { direction: rtl; }
                    body { direction: rtl; }
          body { background: #111111; }
          .mw-bg { background: #111111; }
          .mw-sidebar { background: #1a1a1a; }
          .mw-card { background: #171717; border: 1px solid #262626; }
                    .mw-parchment { background: #f3e7c3 !important; border: 1px solid #D4AF37 !important; }
                    .mw-parchment-text { color: #111111 !important; }
          .mw-gold { color: #D4AF37; }
          .mw-muted { color: #b8b8b8; }
          .mw-border-gold { border-color: #D4AF37; }
          .mw-shadow { box-shadow: 0 14px 40px rgba(0,0,0,0.55); }
          /* Quasar input tweaks for dark look */
          .q-field--dark .q-field__control { background: #171717 !important; }
          .q-field--dark .q-field__native, .q-field--dark .q-field__label { color: #f0f0f0 !important; }
                    /* Ensure better Arabic rendering inside SVG/Plotly areas */
                    .js-plotly-plot text { font-family: inherit !important; }
        </style>
        """
    )

    # --- Layout scaffold ---
    # NOTE: NiceGUI top-level layout elements (like LeftDrawer) must not be nested.
    with ui.left_drawer(value=True).classes("mw-sidebar").props("width=280 bordered"):
        ui.label(ar("ميزان جابر")).classes("text-2xl font-bold mw-gold mt-6 mr-4 text-right")
        ui.label("Luxury Alchemical Dashboard").classes("text-sm mw-muted mr-4 text-right mb-6")

        nav = ui.radio(
            {
                "dashboard": ar("⚗  لوحة الميزان"),
                "manuscript": ar("📜  عرض المخطوط"),
            },
            value="dashboard",
        ).props("dense dark").classes("mr-4")

        ui.separator().classes("my-4")
        ui.label(ar("المظهر")).classes("text-sm mw-muted mr-4 text-right")
        ui.label(ar("ذهب / زمرد / فحم")).classes("text-xs mw-muted mr-4 text-right")

    with ui.column().classes("mw-bg w-full min-h-screen p-6"):
        title = ui.label(ar("لوحة الميزان")).classes("text-2xl font-bold mw-gold text-right")
        subtitle = ui.label(ar("طبيعة مشابهة لـ: —")).classes("text-sm mw-muted text-right")

        # Shared inputs (used by both Dashboard and Compatibility tabs)
        with ui.card().classes("mw-card mw-shadow w-full p-4 mt-4"):
            ui.label(ar("المدخلات")).classes("text-lg font-bold mw-gold text-right")
            ui.label(ar("أدخل اسماً واحداً أو اسمين للتحليل")).classes("text-sm mw-muted text-right")
            with ui.row().classes("w-full gap-4 mt-3"):
                name1 = ui.input(label=ar("الاسم/المادة ١")).props(
                    "filled dark clearable debounce=250"
                ).classes("flex-1")
                name2 = ui.input(label=ar("الاسم/المادة ٢")).props(
                    "filled dark clearable debounce=250"
                ).classes("flex-1")
            with ui.row().classes("w-full items-center justify-end mt-3"):
                kingdom_select = ui.select(
                    {
                        "plant": fix_ar("نبات"),
                        "animal": fix_ar("حيوان"),
                        "stone": fix_ar("حجر"),
                    },
                    value="plant",
                    label=fix_ar("المملكة"),
                ).props("dense filled dark")
                kingdom_badge = ui.badge(fix_ar("الوسط الوجودي: نبات")).props("outline").classes("mw-border-gold mw-gold").style(
                    "direction: rtl; unicode-bidi: plaintext;"
                )
                # Ref: Page 193 (Dual Nature)
                batin_toggle = ui.switch(ar("عرض ميزان الباطن"), value=False).props("dense")

        with ui.tabs().classes("w-full") as tabs:
            dashboard_tab = ui.tab("dashboard", label=ar("اللوحة"))
            compat_tab = ui.tab("compat", label=ar("التوافق"))
            manuscript_tab = ui.tab("manuscript", label=ar("المخطوط"))

        with ui.tab_panels(tabs, value="dashboard").classes("w-full"):
            # --- Dashboard ---
            with ui.tab_panel(dashboard_tab):
                with ui.row().classes("w-full gap-4 mt-4"):
                    # Nature cards
                    with ui.column().classes("flex-1 gap-4"):
                        ui.label(ar("الطبائع الأربعة")).classes("text-lg font-bold mw-gold text-right")

                        cards: Dict[str, NatureCardWidgets] = {}

                        def add_card(key: str, title_ar: str) -> None:
                            with ui.card().classes("mw-card mw-shadow p-4"):
                                ui.label(ar(title_ar)).classes("text-base font-bold mw-gold text-right")
                                value_label = ui.label("—").classes("text-xl font-bold text-right")
                                physical_label = ui.label(ar("الأصل: —")).classes("text-xs mw-muted text-right")
                                bar = ui.linear_progress(value=0.0).props("instant-feedback").classes("mt-2")
                                cards[key] = NatureCardWidgets(value_label=value_label, physical_label=physical_label, bar=bar)

                        add_card("heat", "الحرارة")
                        add_card("cold", "البرودة")
                        add_card("dryness", "اليبوسة")
                        add_card("humidity", "الرطوبة")

                    # Radar + Essence
                    with ui.column().classes("flex-1 gap-4"):
                        with ui.card().classes("mw-card mw-shadow p-4"):
                            ui.label(ar("مخطط الطبائع (Radar) — نسب")).classes("text-base font-bold mw-gold text-right")
                            radar = ui.plotly(_make_radar_plot({"heat": 0, "cold": 0, "dryness": 0, "humidity": 0}))

                        with ui.card().classes("mw-card mw-shadow p-4"):
                            ui.label(fix_ar("تفصيل الحروف (الزوائد والتحفيز)")) .classes("text-base font-bold mw-gold text-right")
                            letters_breakdown = ui.column().classes("w-full gap-2 mt-2")
                            saturation_warning = ui.label("").classes("text-sm text-right mt-2")

                        with ui.card().classes("mw-card mw-shadow p-4"):
                            ui.label(ar("الجوهرة الروحانية")).classes("text-base font-bold mw-gold text-right")
                            essence_badge = ui.badge("—").props("outline").classes("text-lg mw-border-gold mw-gold")
                            essence_desc = ui.label(ar("أدخل اسماً لاستخراج الجوهر الروحاني.")).classes("text-sm mw-muted text-right mt-2")
                            stability_line = ui.label(ar("الثبات (ثابت ١٧): —")).classes("text-sm mw-muted text-right mt-2")
                            # Ref: Page 135 (Constant 17)
                            stability_bar = ui.linear_progress(value=0.0).props("instant-feedback").classes("mt-2")
                            trinity_line = ui.label(ar("ميزان التثليث (الجسد/الروح/النفس): —")).classes("text-sm mw-muted text-right")

                        with ui.card().classes("mw-parchment mw-shadow p-4"):
                            ui.label(fix_ar("بصيرة الجوهر والحواس")).classes("text-base font-bold text-right").style("color: #111111")
                            dash_spiritual_gauge = ui.plotly(_make_spiritual_bullet_gauge(0.0))
                            dash_batin_prefix = ui.label(fix_ar("")) .classes(
                                "text-xs text-right mt-2 mw-parchment-text font-bold"
                            ).style(f"direction: rtl; unicode-bidi: plaintext; color: {BATIN_ACCENT};")
                            dash_gate_line = ui.label(fix_ar("✋ البوابة الأولى: —")).classes(
                                "text-sm text-right mt-2 mw-parchment-text"
                            ).style("direction: rtl; unicode-bidi: plaintext;")
                            dash_detail_line = ui.label(fix_ar("نوراني: —% | ترابي: —%")) .classes(
                                "text-xs text-right mt-1 mw-parchment-text"
                            ).style("direction: rtl; unicode-bidi: plaintext;")
                            dash_verdict = ui.label(fix_ar("—")).classes(
                                "text-sm text-right mt-2 whitespace-pre-line mw-parchment-text"
                            ).style("direction: rtl; unicode-bidi: plaintext;")

                        dash_state: Dict[str, object] = {"essence_timer": None, "verdict": ""}

                        with ui.card().classes("mw-card mw-shadow p-4"):
                            ui.label(ar("تحليل التثليث")) .classes("text-base font-bold mw-gold text-right")
                            trinity_body = ui.label(ar("الجسد: —")) .classes("text-sm mw-muted text-right")
                            trinity_spirit = ui.label(ar("الروح: —")) .classes("text-sm mw-muted text-right")
                            trinity_soul = ui.label(ar("النفس: —")) .classes("text-sm mw-muted text-right")
                            zahir_batin_line = ui.label(ar("اتزان الظاهر+الباطن: —")) .classes("text-sm mw-muted text-right mt-2")

            # --- Compatibility ---
            with ui.tab_panel(compat_tab):
                compat_state: Dict[str, object] = {
                    "result": None,
                    "remedy": None,
                    "hidden_elixir": None,
                    "metal": None,
                    "distance": None,
                    "error": None,
                    "jaberean": "",
                    "jaberean_timer": None,
                }

                with ui.card().classes("mw-card mw-shadow w-full p-4 mt-4"):
                    ui.label(ar("التوافق والعلاج")).classes("text-lg font-bold mw-gold text-right")
                    ui.label(ar("اضغط \"تحقق التوافق\" لعرض النتيجة وإظهار الإكسير الموازن تلقائياً.")).classes(
                        "text-sm mw-muted text-right"
                    )
                    with ui.row().classes("w-full items-center gap-4 mt-3"):
                        ui.button(ar("تحقق التوافق"), on_click=lambda: _compute_compat(full=True)).props("unelevated").classes(
                            "mw-border-gold mw-gold"
                        )
                        ui.button(ar("تصدير التقرير (PDF)"), on_click=lambda: _export_pdf()).props("unelevated").classes(
                            "mw-border-gold mw-gold"
                        )
                        ui.label(ar("الهدف: الاعتدال الجابري التام (إعتدال)"))

                with ui.row().classes("w-full gap-4 mt-4"):
                    with ui.column().classes("flex-1 gap-4"):
                        with ui.card().classes("mw-card mw-shadow p-4"):
                            ui.label(ar("مقياس التوافق (إعتدال)")) .classes("text-base font-bold mw-gold text-right")
                            compat_gauge = ui.plotly(_make_compatibility_gauge(0.0))
                            compat_text = ui.label(ar("أدخل اسمين ثم تحقق التوافق.")).classes("text-sm mw-muted text-right mt-2").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )
                            distance_text = ui.label(ar("المسافة إلى الاعتدال الجابري: —")).classes("text-sm mw-muted text-right").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )
                            metal_text = ui.label(ar("أقرب معدن: —")).classes("text-sm mw-muted text-right").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )

                        with ui.card().classes("mw-card mw-shadow p-4"):
                            ui.label(ar("الإكسير الموازن")) .classes("text-base font-bold mw-gold text-right")
                            elixir_box = ui.label(ar("—")).classes("text-sm mw-muted text-right").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )

                        with ui.card().classes("mw-card mw-shadow p-4"):
                            ui.label(fix_ar("محراب الإكسير الباطن")).classes("text-base font-bold mw-gold text-right")
                            ui.label(
                                fix_ar("يعرض تصحيح الظاهر واصطفاف الباطن جنباً إلى جنب.")
                            ).classes("text-sm mw-muted text-right").style("direction: rtl; unicode-bidi: plaintext;")

                            with ui.row().classes("w-full gap-4 mt-3"):
                                with ui.column().classes("flex-1 gap-1"):
                                    ui.label(fix_ar("تصحيح الظاهر")).classes("text-sm mw-gold text-right")
                                    batin_manifest_line = ui.label(fix_ar("—")).classes("text-sm mw-muted text-right").style(
                                        "direction: rtl; unicode-bidi: plaintext;"
                                    )
                                with ui.column().classes("flex-1 gap-1"):
                                    ui.label(fix_ar("اصطفاف الباطن")).classes("text-sm mw-gold text-right")
                                    batin_hidden_line = ui.label(fix_ar("—")).classes("text-sm mw-muted text-right").style(
                                        "direction: rtl; unicode-bidi: plaintext;"
                                    )

                            batin_stability_line = ui.label(fix_ar("الثبات (ثابت ١٧): —")).classes("text-sm mw-muted text-right mt-2").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )
                            batin_corruption_line = ui.label(fix_ar("تشخيص الفساد الباطن: —")).classes("text-sm mw-muted text-right").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )
                            batin_elixir_line = ui.label(fix_ar("الإكسير الباطن: —")).classes("text-sm mw-muted text-right mt-2").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )

                    with ui.column().classes("flex-1 gap-4"):
                        with ui.card().classes("mw-card mw-shadow p-4"):
                            ui.label(ar("مخطط الطبائع (Radar) — المجموع")) .classes("text-base font-bold mw-gold text-right")
                            compat_radar = ui.plotly(_make_radar_plot({"heat": 0, "cold": 0, "dryness": 0, "humidity": 0}))

                        with ui.card().classes("mw-card mw-shadow p-4"):
                            ui.label(fix_ar("انزياح القوة (Power Shift)")) .classes("text-base font-bold mw-gold text-right")
                            power_shift_gauge = ui.plotly(_make_power_shift_gauge(0.0))
                            power_shift_text = ui.label(fix_ar("القوة الكلية: — | الانزياح: —")) .classes("text-sm mw-muted text-right mt-2").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )
                            ui.label(fix_ar("تعديل الرتبة لكل حرف (١..٥)")) .classes("text-xs mw-muted text-right mt-2")
                            rank_controls = ui.column().classes("w-full gap-2 mt-2")

                        with ui.card().classes("mw-parchment mw-shadow p-4"):
                            ui.label(fix_ar("بصيرة الميزان")) .classes("text-base font-bold text-right").style("color: #111111")
                            jaberean_box = ui.label(
                                fix_ar("أدخل اسمين ثم تحقق التوافق لاستخراج البصيرة.")
                            ).classes("text-sm text-right mt-2 whitespace-pre-line mw-parchment-text").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )

                        with ui.card().classes("mw-card mw-shadow p-4"):
                            ui.label(fix_ar("بصيرة الجوهر والحواس")).classes("text-base font-bold mw-gold text-right")
                            spiritual_gauge = ui.plotly(_make_spiritual_gauge(0.0))
                            spiritual_line = ui.label(fix_ar("الجوهر: — | البوابة: —")).classes("text-sm mw-muted text-right mt-2").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )
                            spiritual_detail = ui.label(fix_ar("نوراني: —% | ترابي: —%")) .classes("text-xs mw-muted text-right").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )

                        with ui.card().classes("mw-card mw-shadow p-4"):
                            ui.label(ar("تقرير التوافق")) .classes("text-base font-bold mw-gold text-right")
                            report_box = ui.label(ar("—")).classes("text-sm mw-muted text-right").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )
                            temporal_box = ui.label(ar("تأثير الساعة: —")).classes("text-sm mw-muted text-right mt-2").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )
                            sensory_box = ui.label(ar("الملف الحسي: —")).classes("text-sm mw-muted text-right").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )
                            netforce_box = ui.label(ar("القوة الصافية: —")).classes("text-sm mw-muted text-right").style(
                                "direction: rtl; unicode-bidi: plaintext;"
                            )

                # --- Manuscript View ---
                with ui.tab_panel(manuscript_tab):
                    with ui.card().classes("mw-card mw-shadow w-full p-4"):
                        ui.label(ar("عرض المخطوط")).classes("text-lg font-bold mw-gold text-right")
                        ui.label(ar("جداول الصفحات ٤–٦ وصيغ الصفحات ٩–١٠")).classes("text-sm mw-muted text-right")

                    # Digitized table: letters and natures (Pages 4–6)
                    letters_rows: List[Dict[str, str]] = []
                    for ch in engine.ARABIC_28:
                        lv = engine.letter_value(ch)
                        nature = engine.nature_of(ch) or ""
                        nature_ar = {
                            "heat": "حرارة",
                            "cold": "برودة",
                            "dryness": "يبوسة",
                            "humidity": "رطوبة",
                        }.get(nature, "")
                        letters_rows.append(
                            {
                                "الحرف": ch,
                                "الطبيعة": nature_ar,
                                "أبجد": str(lv.abjad),
                                "درجة/دقيقة": lv.sexagesimal.format(include_subminutes=False),
                            }
                        )

                    with ui.card().classes("mw-card mw-shadow w-full p-4 mt-4"):
                        ui.label(ar("جداول الحروف والطبائع (ص ٤–٦)")).classes("text-base font-bold mw-gold text-right")
                        ui.table(
                            columns=[
                                {"name": "الحرف", "label": ar("الحرف"), "field": "الحرف", "align": "right"},
                                {"name": "الطبيعة", "label": ar("الطبيعة"), "field": "الطبيعة", "align": "right"},
                                {"name": "أبجد", "label": ar("أبجد"), "field": "أبجد", "align": "right"},
                                {"name": "درجة/دقيقة", "label": ar("درجة/دقيقة"), "field": "درجة/دقيقة", "align": "right"},
                            ],
                            rows=letters_rows,
                            row_key="الحرف",
                            pagination=20,
                        ).props("dense flat dark")

                    with ui.card().classes("mw-card mw-shadow w-full p-4 mt-4"):
                        ui.label(ar("صيغ الدرجات والدقائق (ص ٩–١٠)")).classes("text-base font-bold mw-gold text-right")
                        ui.markdown(
                            r"""
                            **تحويل أبجد إلى درجة/دقيقة**

                            - $\text{degrees} = \lfloor \text{value} / 60 \rfloor$
                            - $\text{minutes} = \text{value} \bmod 60$

                            **الدقة الستينية حتى الروابع**

                            - $1$ درجة = $60$ دقيقة
                            - $1$ دقيقة = $60$ ثانية
                            - $1$ ثانية = $60$ ثالثة
                            - $1$ ثالثة = $60$ رابعة

                            **ملاحظة**: محرك الحساب يدعم الثواني/الثوالث/الروابع، ويعرض مستوى ١ افتراضياً.
                            """
                        ).classes("text-right")

            # Map sidebar navigation to tabs
            def _sync_nav(e) -> None:
                selected = str(e.value)
                if selected == "dashboard":
                    tabs.set_value("dashboard")
                    title.set_text(ar("لوحة الميزان"))
                elif selected == "manuscript":
                    tabs.set_value("manuscript")
                    title.set_text(ar("عرض المخطوط"))
                else:
                    tabs.set_value("compat")
                    title.set_text(ar("التوافق"))

            nav.on_value_change(_sync_nav)

            # --- Reactive updates ---
            def _update() -> None:
                # Ref: Kitab al-Hasil, Page 9 (Kingdom Matrix)
                try:
                    engine.set_kingdom(str(kingdom_select.value or "plant"))
                except Exception:
                    engine.set_kingdom("plant")

                try:
                    k = str(kingdom_select.value or "plant")
                    k_ar = {"plant": "نبات", "animal": "حيوان", "stone": "حجر"}.get(k, k)
                    kingdom_badge.set_text(fix_ar(f"الوسط الوجودي: {k_ar}"))
                except Exception:
                    pass

                n1 = name1.value or ""
                n2 = name2.value or ""
                active, label = _combined_active_name(n1, n2)

                # Subtitle: affinity result
                if active.strip():
                    try:
                        _k, metal_ar, _sim = identify_nature_affinity(active, engine=engine, temporal=True)
                        subtitle.set_text(ar(f"طبيعة مشابهة لـ: {metal_ar}"))
                    except Exception:
                        subtitle.set_text(ar("طبيعة مشابهة لـ: —"))
                else:
                    subtitle.set_text(ar("طبيعة مشابهة لـ: —"))

                bal = _safe_total_balance(engine, active)
                if bal is None:
                    # reset
                    for k in ("heat", "cold", "dryness", "humidity"):
                        cards[k].value_label.set_text("—")
                        cards[k].physical_label.set_text(ar("الأصل: —"))
                        cards[k].bar.set_value(0.0)
                    radar.figure = _make_radar_plot({"heat": 0, "cold": 0, "dryness": 0, "humidity": 0})
                    saturation_warning.set_text("")
                    essence_badge.set_text("—")
                    essence_desc.set_text(ar("أدخل اسماً لاستخراج الجوهر الروحاني."))
                    stability_line.set_text(ar("الثبات (ثابت ١٧): —"))
                    trinity_line.set_text(ar("ميزان التثليث (الجسد/الروح/النفس): —"))
                    trinity_body.set_text(ar("الجسد: —"))
                    trinity_spirit.set_text(ar("الروح: —"))
                    trinity_soul.set_text(ar("النفس: —"))
                    zahir_batin_line.set_text(ar("اتزان الظاهر+الباطن: —"))
                    dash_spiritual_gauge.figure = _make_spiritual_bullet_gauge(0.0)
                    dash_batin_prefix.set_text(fix_ar(""))
                    dash_gate_line.set_text(fix_ar("✋ البوابة الأولى: —"))
                    dash_detail_line.set_text(fix_ar("نوراني: —% | ترابي: —%"))
                    try:
                        t = dash_state.get("essence_timer")
                        if t is not None and hasattr(t, "cancel"):
                            t.cancel()
                    except Exception:
                        pass
                    dash_state["verdict"] = ""
                    dash_verdict.set_text(fix_ar("—"))
                    try:
                        letters_breakdown.clear()
                    except Exception:
                        pass
                    return

                show_batin = bool(getattr(batin_toggle, "value", False))
                totals = bal.get("hidden_totals") if show_batin else bal["totals"]
                physical_totals = bal.get("hidden_physical_totals") if show_batin else (bal.get("physical_totals") or {})
                heat: Sexagesimal = totals["heat"]["value"]
                cold: Sexagesimal = totals["cold"]["value"]
                dry: Sexagesimal = totals["dryness"]["value"]
                hum: Sexagesimal = totals["humidity"]["value"]

                p_heat = physical_totals.get("heat", {}).get("value")
                p_cold = physical_totals.get("cold", {}).get("value")
                p_dry = physical_totals.get("dryness", {}).get("value")
                p_hum = physical_totals.get("humidity", {}).get("value")

                # Update card text
                cards["heat"].value_label.set_text(heat.format(include_subminutes=False))
                cards["cold"].value_label.set_text(cold.format(include_subminutes=False))
                cards["dryness"].value_label.set_text(dry.format(include_subminutes=False))
                cards["humidity"].value_label.set_text(hum.format(include_subminutes=False))

                if isinstance(p_heat, Sexagesimal):
                    cards["heat"].physical_label.set_text(ar(f"الأصل: {p_heat.format(include_subminutes=False)}"))
                if isinstance(p_cold, Sexagesimal):
                    cards["cold"].physical_label.set_text(ar(f"الأصل: {p_cold.format(include_subminutes=False)}"))
                if isinstance(p_dry, Sexagesimal):
                    cards["dryness"].physical_label.set_text(ar(f"الأصل: {p_dry.format(include_subminutes=False)}"))
                if isinstance(p_hum, Sexagesimal):
                    cards["humidity"].physical_label.set_text(ar(f"الأصل: {p_hum.format(include_subminutes=False)}"))

                # Temporal influence (slight shift by current planetary hour)
                totals_u = {
                    "heat": int(heat.total_fourth_units),
                    "cold": int(cold.total_fourth_units),
                    "dryness": int(dry.total_fourth_units),
                    "humidity": int(hum.total_fourth_units),
                }
                totals_u, _meta = apply_temporal_influence(totals_u)
                mx = max(totals_u.values()) if max(totals_u.values()) > 0 else 1.0
                for k in totals_u:
                    cards[k].bar.set_value(float(totals_u[k]) / float(mx))
                    cards[k].bar.props(f"color={(BATIN_ACCENT if show_batin else EMERALD)}")

                radar.figure = _make_radar_plot({k: float(v) for k, v in totals_u.items()}, batin=show_batin)

                # --- Dashboard: Essence divider + Sensory gate (Page 15) ---
                def _sense_icon(sense: str) -> str:
                    return {
                        "بصر": "👁",
                        "سمع": "👂",
                        "شم": "👃",
                        "ذوق": "👅",
                        "لمس": "✋",
                    }.get(str(sense), "✋")

                def _vector_from_totals_dict(totals_dict) -> Dict[str, float]:
                    try:
                        hu = int(totals_dict["heat"]["value"].total_fourth_units)
                        cu = int(totals_dict["cold"]["value"].total_fourth_units)
                        du = int(totals_dict["dryness"]["value"].total_fourth_units)
                        uu = int(totals_dict["humidity"]["value"].total_fourth_units)
                    except Exception:
                        return {"heat": 0.0, "cold": 0.0, "dryness": 0.0, "humidity": 0.0}

                    total = float(sum(max(0, int(v)) for v in (hu, cu, du, uu)))
                    if total <= 0.0:
                        return {"heat": 0.0, "cold": 0.0, "dryness": 0.0, "humidity": 0.0}
                    return {
                        "heat": float(max(0, hu)) / total,
                        "cold": float(max(0, cu)) / total,
                        "dryness": float(max(0, du)) / total,
                        "humidity": float(max(0, uu)) / total,
                    }

                totals_zahir = bal.get("totals") if isinstance(bal, dict) else None
                totals_batin = bal.get("hidden_totals") if isinstance(bal, dict) else None
                if not isinstance(totals_zahir, dict):
                    totals_zahir = totals
                if not isinstance(totals_batin, dict):
                    totals_batin = totals_zahir

                vz = _vector_from_totals_dict(totals_zahir)
                vb = _vector_from_totals_dict(totals_batin)
                vsel = vb if show_batin else vz

                divider_z = spiritual_essence_divider_from_vector(vz)
                divider_b = spiritual_essence_divider_from_vector(vb)
                divider = divider_b if show_batin else divider_z

                sensory = sensory_profile_from_vector(vsel)
                essence_ar2 = str(divider.get("essence_ar") or "—")
                luminous = float(divider.get("luminous_percent", 0.0) or 0.0)
                earthly = float(divider.get("earthly_percent", 0.0) or 0.0)
                gate_ar = str(sensory.get("sense_ar") or "—")

                dash_spiritual_gauge.figure = _make_spiritual_bullet_gauge(luminous)
                dash_gate_line.set_text(fix_ar(f"{_sense_icon(gate_ar)} البوابة الأولى: {gate_ar}"))
                dash_detail_line.set_text(fix_ar(f"نوراني: {luminous:.1f}% | ترابي: {earthly:.1f}%"))

                divergence = (
                    str(divider_z.get("essence_ar") or "")
                    and str(divider_b.get("essence_ar") or "")
                    and (str(divider_z.get("essence_ar")) != str(divider_b.get("essence_ar")))
                )

                if show_batin:
                    dash_batin_prefix.set_text(fix_ar("(بصيرة الباطن)"))
                    verdict_text = f"إن جوهرك المستور هو {essence_ar2}، ونفوذ قواك الخفية يمر عبر بوابة {gate_ar}."
                    if divergence:
                        verdict_text += "\nواعلم أن باطنك يخالف ظاهرك، وفيك من الأسرار ما لم يظهر للأعيان."
                else:
                    dash_batin_prefix.set_text(fix_ar(""))
                    verdict_text = f"إن جوهرك الغالب هو {essence_ar2}، ونفوذ قواك يمر عبر {gate_ar}."

                # Typewriter animation for dashboard verdict
                try:
                    old = dash_state.get("essence_timer")
                    if old is not None and hasattr(old, "cancel"):
                        old.cancel()
                except Exception:
                    pass

                dash_state["verdict"] = verdict_text
                dash_verdict.set_text(fix_ar(""))
                if not verdict_text.strip():
                    dash_verdict.set_text(fix_ar("—"))
                else:
                    idx = 0

                    def tick() -> None:
                        nonlocal idx
                        idx = min(len(verdict_text), idx + 2)
                        dash_verdict.set_text(fix_ar(verdict_text[:idx]))
                        if idx >= len(verdict_text):
                            try:
                                t = dash_state.get("essence_timer")
                                if t is not None and hasattr(t, "cancel"):
                                    t.cancel()
                            except Exception:
                                pass

                    dash_state["essence_timer"] = ui.timer(0.02, tick)

                # Letter breakdown (zawa'id catalysis)
                try:
                    letters_breakdown.clear()
                except Exception:
                    pass
                try:
                    letters = bal.get("letters") if isinstance(bal, dict) else None
                    if isinstance(letters, list) and letters:
                        for item in letters:
                            if not isinstance(item, dict):
                                continue
                            ch = str(item.get("letter", ""))
                            rank = int(item.get("rank", 0) or 0)
                            catalyzed = bool(item.get("catalyzed"))
                            catalyst = item.get("catalyst_letter")
                            with letters_breakdown:
                                with ui.row().classes("w-full items-center gap-3"):
                                    label_text = f"{ch} (رتبة {rank})"
                                    lbl = ui.label(fix_ar(label_text)).classes(
                                        "text-sm text-right " + ("mw-gold" if catalyzed else "mw-muted")
                                    ).style("direction: rtl; unicode-bidi: plaintext;")
                                    if catalyzed:
                                        spark = ui.label(fix_ar("⚡")) .classes("text-sm mw-gold")
                                        try:
                                            spark.tooltip(fix_ar(f"Catalyzed by {catalyst}: +6 minutes added to base weight"))
                                        except Exception:
                                            pass
                                    else:
                                        ui.label("").classes("text-sm")
                except Exception:
                    # Keep UI resilient; breakdown is optional.
                    pass

                # Ref: Kitab al-Hasil, Page 10 (Saturation & Corruption Guard)
                cr = bal.get("corruption_risk") if isinstance(bal, dict) else None
                if isinstance(cr, dict) and bool(cr.get("triggered")):
                    saturation_warning.set_text(fix_ar("تحذير: إفراط طبعي - خطر فساد الميزان"))
                    saturation_warning.style(f"color: {DANGER}; font-weight: 700")
                else:
                    saturation_warning.set_text("")

                # Spiritual essence badge
                try:
                    essence_ar, desc_ar, conf = detect_spiritual_essence(active, engine=engine, temporal=True)
                    if show_batin:
                        # Hidden essence is derived from the inverse nature profile.
                        # Use the already-swapped totals to build a pseudo-units dict.
                        hidden_units = {
                            "heat": int(heat.total_fourth_units),
                            "cold": int(cold.total_fourth_units),
                            "dryness": int(dry.total_fourth_units),
                            "humidity": int(hum.total_fourth_units),
                        }
                        hidden_units, _meta = apply_temporal_influence(hidden_units)
                        # Reuse detect_spiritual_essence by feeding a temporary combined name is not possible;
                        # show the same label but clearly marked as Batin-derived.
                        # (Full batin essence inference stays in-engine output; keep UI minimal.)
                        pass
                    essence_badge.set_text(ar(f"{essence_ar} — {conf:.0f}%"))
                    # Emerald highlight when confidence is strong.
                    essence_badge.props("color=positive" if conf >= 75 else "color=warning")
                    essence_desc.set_text(ar(desc_ar))
                except Exception as ex:
                    essence_badge.set_text("—")
                    essence_desc.set_text(ar(str(ex)))

                # Stability + Trinity
                st = bal.get("stability") or {}
                if isinstance(st, dict) and "percent" in st:
                    stability_line.set_text(
                        fix_ar(
                            f"الثبات (ثابت ١٧): {float(st.get('percent', 0.0)):.2f}% | مشتق ١٧: {float(st.get('derivative_percent', 0.0)):.2f}%"
                        )
                    )
                    try:
                        stp = float(st.get("percent", 0.0) or 0.0)
                        stability_bar.set_value(max(0.0, min(1.0, stp / 100.0)))
                        stability_bar.props(f"color={(BATIN_ACCENT if show_batin else EMERALD)}")
                    except Exception:
                        stability_bar.set_value(0.0)
                else:
                    stability_line.set_text(ar("الثبات (ثابت ١٧): —"))
                    stability_bar.set_value(0.0)

                tr = bal.get("trinity") or {}
                if isinstance(tr, dict) and "percent" in tr:
                    trinity_line.set_text(fix_ar(f"ميزان التثليث (الجسد/الروح/النفس): {float(tr.get('percent', 0.0)):.2f}%"))
                    shares = tr.get("shares") if isinstance(tr, dict) else None
                    if isinstance(shares, dict):
                        trinity_body.set_text(fix_ar(f"الجسد: {float(shares.get('body', 0.0)):.2f}%"))
                        trinity_spirit.set_text(fix_ar(f"الروح: {float(shares.get('spirit', 0.0)):.2f}%"))
                        trinity_soul.set_text(fix_ar(f"النفس: {float(shares.get('soul', 0.0)):.2f}%"))
                    else:
                        trinity_body.set_text(ar("الجسد: —"))
                        trinity_spirit.set_text(ar("الروح: —"))
                        trinity_soul.set_text(ar("النفس: —"))
                else:
                    trinity_line.set_text(ar("ميزان التثليث (الجسد/الروح/النفس): —"))
                    trinity_body.set_text(ar("الجسد: —"))
                    trinity_spirit.set_text(ar("الروح: —"))
                    trinity_soul.set_text(ar("النفس: —"))

                zb = bal.get("zahir_batin") or {}
                if isinstance(zb, dict) and "equilibrium_percent" in zb:
                    zahir_batin_line.set_text(fix_ar(f"اتزان الظاهر+الباطن: {float(zb.get('equilibrium_percent', 0.0)):.2f}%"))
                else:
                    zahir_batin_line.set_text(ar("اتزان الظاهر+الباطن: —"))

                # Lightweight compatibility auto-update (percent + radar) when both names present.
                _compute_compat(full=False)


            def _export_pdf() -> None:
                n1 = str(name1.value or "").strip()
                n2 = str(name2.value or "").strip()
                if not n1 or not n2:
                    ui.notify(ar("أدخل اسمين أولاً."), type="warning")
                    return
                try:
                    # Ref: Kitab al-Hasil, Page 9 (Kingdom Matrix)
                    try:
                        engine.set_kingdom(str(kingdom_select.value or "plant"))
                    except Exception:
                        engine.set_kingdom("plant")

                    pdf_bytes = _generate_pdf_report(engine=engine, name1=n1, name2=n2)
                    filename = f"mawazin_report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
                    ui.download(pdf_bytes, filename=filename, media_type="application/pdf")
                except Exception as ex:
                    ui.notify(fix_ar(f"تعذر تصدير التقرير: {ex}"), type="negative")


            def _compute_compat(*, full: bool) -> None:
                # Ref: Kitab al-Hasil, Page 9 (Kingdom Matrix)
                try:
                    engine.set_kingdom(str(kingdom_select.value or "plant"))
                except Exception:
                    engine.set_kingdom("plant")

                n1 = str(name1.value or "").strip()
                n2 = str(name2.value or "").strip()
                if not n1 or not n2:
                    compat_state.update({"result": None, "remedy": None, "metal": None, "distance": None, "error": None})
                    compat_gauge.figure = _make_compatibility_gauge(0.0)
                    compat_text.set_text(ar("أدخل اسمين ثم تحقق التوافق."))
                    distance_text.set_text(ar("المسافة إلى الاعتدال الجابري: —"))
                    metal_text.set_text(ar("أقرب معدن: —"))
                    elixir_box.set_text(ar("—"))
                    batin_manifest_line.set_text(fix_ar("—"))
                    batin_hidden_line.set_text(fix_ar("—"))
                    batin_stability_line.set_text(fix_ar("الثبات (ثابت ١٧): —"))
                    batin_corruption_line.set_text(fix_ar("تشخيص الفساد الباطن: —"))
                    batin_elixir_line.set_text(fix_ar("الإكسير الباطن: —"))
                    report_box.set_text(ar("—"))
                    temporal_box.set_text(ar("تأثير الساعة: —"))
                    sensory_box.set_text(ar("الملف الحسي: —"))
                    netforce_box.set_text(ar("القوة الصافية: —"))
                    spiritual_gauge.figure = _make_spiritual_gauge(0.0)
                    spiritual_line.set_text(fix_ar("الجوهر: — | البوابة: —"))
                    spiritual_detail.set_text(fix_ar("نوراني: —% | ترابي: —%"))
                    compat_radar.figure = _make_radar_plot({"heat": 0, "cold": 0, "dryness": 0, "humidity": 0})
                    try:
                        rank_controls.clear()
                    except Exception:
                        pass
                    power_shift_gauge.figure = _make_power_shift_gauge(0.0)
                    power_shift_text.set_text(fix_ar("القوة الكلية: — | الانزياح: —"))
                    # Jaberean insight reset
                    try:
                        t = compat_state.get("jaberean_timer")
                        if t is not None and hasattr(t, "cancel"):
                            t.cancel()
                    except Exception:
                        pass
                    compat_state["jaberean"] = ""
                    jaberean_box.set_text(fix_ar("أدخل اسمين ثم تحقق التوافق لاستخراج البصيرة."))
                    return

                try:
                    comp = check_compatibility(n1, n2, engine=engine, temporal=True)
                    percent = float(comp.percent)
                    compat_state["result"] = comp

                    # Distance to I'tidal (equilibrium == gold balance vector)
                    dist = max(0.0, 100.0 - percent)
                    compat_state["distance"] = dist

                    # Closest metal for the merged profile (n1+n2 equals merged letter-sum)
                    merged = f"{n1}{n2}"
                    metal_key, metal_ar, metal_sim = identify_nature_affinity(merged, engine=engine, temporal=True)
                    compat_state["metal"] = (metal_key, metal_ar, float(metal_sim))

                    # Update visuals
                    compat_gauge.figure = _make_compatibility_gauge(percent)
                    compat_text.set_text(fix_ar(f"نسبة التوافق (إعتدال): {percent:.2f}%"))
                    distance_text.set_text(fix_ar(f"المسافة إلى الاعتدال الجابري: {dist:.2f}%"))
                    metal_text.set_text(fix_ar(f"أقرب معدن: {metal_ar} ({metal_sim:.1f}%)"))

                    # Merged radar (ratios)
                    bal = _safe_total_balance(engine, merged)
                    if bal is not None:
                        totals_u = {
                            "heat": int(bal["totals"]["heat"]["value"].total_fourth_units),
                            "cold": int(bal["totals"]["cold"]["value"].total_fourth_units),
                            "dryness": int(bal["totals"]["dryness"]["value"].total_fourth_units),
                            "humidity": int(bal["totals"]["humidity"]["value"].total_fourth_units),
                        }
                        totals_u, _meta = apply_temporal_influence(totals_u)
                        compat_radar.figure = _make_radar_plot({k: float(v) for k, v in totals_u.items()})

                    # --- Power Shift / Rank Overrides (UI-only) ---
                    def _rank_domain_hint(rank: int) -> str:
                        return {
                            1: "Rank 1: The Body (الجسم)",
                            2: "Rank 2: The Soul (النفس)",
                            3: "Rank 3: The Spirit (الروح)",
                            4: "Rank 4: The Intellectual Power (العقل)",
                            5: "Rank 5: The Universal (المرتبة الكلية)",
                        }.get(int(rank), "Rank")

                    letters_in = list(engine.iter_letters(merged))
                    prev_letters = compat_state.get("rank_letters")
                    if not isinstance(prev_letters, list) or prev_letters != letters_in:
                        compat_state["rank_letters"] = list(letters_in)
                        compat_state["rank_overrides"] = [((i % 5) + 1) for i in range(len(letters_in))]

                    rank_overrides = compat_state.get("rank_overrides")
                    if not isinstance(rank_overrides, list) or len(rank_overrides) != len(letters_in):
                        rank_overrides = [((i % 5) + 1) for i in range(len(letters_in))]
                        compat_state["rank_overrides"] = list(rank_overrides)

                    try:
                        rank_controls.clear()
                    except Exception:
                        pass

                    # Recompute total force using overrides
                    try:
                        force_bal = engine.total_balance(merged, detailed=False, ranks=[int(r) for r in rank_overrides])
                        physical_u = int(force_bal.get("physical_totals", {}).get("grand_total", {}).get("value").total_fourth_units)  # type: ignore[union-attr]
                        weighted_u = int(force_bal.get("totals", {}).get("grand_total", {}).get("value").total_fourth_units)  # type: ignore[union-attr]
                        shift = (float(weighted_u) / float(physical_u)) if physical_u > 0 else 0.0
                        log_shift = math.log10(max(1.0, float(shift)))
                        power_shift_gauge.figure = _make_power_shift_gauge(log_shift)
                        power_shift_text.set_text(
                            fix_ar(
                                f"القوة الكلية: {force_bal.get('totals', {}).get('grand_total', {}).get('formatted', '—')} | الانزياح: ×{shift:,.0f}"
                            )
                        )
                    except Exception as ex:
                        power_shift_gauge.figure = _make_power_shift_gauge(0.0)
                        power_shift_text.set_text(fix_ar(f"تعذر حساب انزياح القوة: {ex}"))

                    # Build per-letter controls
                    opts = {
                        1: fix_ar("١ — الجسم"),
                        2: fix_ar("٢ — النفس"),
                        3: fix_ar("٣ — الروح"),
                        4: fix_ar("٤ — العقل"),
                        5: fix_ar("٥ — المرتبة الكلية"),
                    }

                    def _on_rank_change(index: int):
                        def handler(e) -> None:
                            try:
                                ro = compat_state.get("rank_overrides")
                                if not isinstance(ro, list):
                                    return
                                ro[index] = int(e.value)
                                compat_state["rank_overrides"] = ro
                            except Exception:
                                return
                            # Re-run only the power-shift section quickly
                            try:
                                force_bal2 = engine.total_balance(merged, detailed=False, ranks=[int(r) for r in compat_state["rank_overrides"]])
                                physical_u2 = int(force_bal2.get("physical_totals", {}).get("grand_total", {}).get("value").total_fourth_units)  # type: ignore[union-attr]
                                weighted_u2 = int(force_bal2.get("totals", {}).get("grand_total", {}).get("value").total_fourth_units)  # type: ignore[union-attr]
                                shift2 = (float(weighted_u2) / float(physical_u2)) if physical_u2 > 0 else 0.0
                                log_shift2 = math.log10(max(1.0, float(shift2)))
                                power_shift_gauge.figure = _make_power_shift_gauge(log_shift2)
                                power_shift_text.set_text(
                                    fix_ar(
                                        f"القوة الكلية: {force_bal2.get('totals', {}).get('grand_total', {}).get('formatted', '—')} | الانزياح: ×{shift2:,.0f}"
                                    )
                                )
                            except Exception as ex2:
                                power_shift_text.set_text(fix_ar(f"تعذر حساب انزياح القوة: {ex2}"))

                        return handler

                    for i, ch in enumerate(letters_in):
                        with rank_controls:
                            with ui.row().classes("w-full items-center gap-3"):
                                ui.label(fix_ar(f"{i+1}. {ch}")) .classes("text-sm mw-gold text-right")
                                sel = ui.select(opts, value=int(rank_overrides[i])).props("dense").classes("w-64")
                                try:
                                    sel.tooltip(_rank_domain_hint(int(rank_overrides[i])))
                                except Exception:
                                    pass
                                sel.on_value_change(_on_rank_change(i))

                    # Jaberean Assistant: narrative insight with typewriter effect
                    def _start_typewriter(text: str) -> None:
                        new_text = str(text or "").strip()

                        # Always re-render; the insight intentionally uses rhetorical diversity.

                        # cancel existing timer
                        try:
                            old = compat_state.get("jaberean_timer")
                            if old is not None and hasattr(old, "cancel"):
                                old.cancel()
                        except Exception:
                            pass

                        compat_state["jaberean"] = new_text
                        jaberean_box.set_text(fix_ar(""))

                        if not new_text:
                            jaberean_box.set_text(fix_ar("—"))
                            return

                        idx = 0

                        def tick() -> None:
                            nonlocal idx
                            # 2 chars per tick keeps Arabic legible without being too slow
                            idx = min(len(new_text), idx + 2)
                            jaberean_box.set_text(fix_ar(new_text[:idx]))
                            if idx >= len(new_text):
                                try:
                                    t = compat_state.get("jaberean_timer")
                                    if t is not None and hasattr(t, "cancel"):
                                        t.cancel()
                                except Exception:
                                    pass

                        compat_state["jaberean_timer"] = ui.timer(0.02, tick)

                    try:
                        jab = generate_jaberean_insight(n1, n2, engine=engine, temporal=True)
                        _start_typewriter(jab)
                    except Exception as ex:
                        _start_typewriter(f"تعذر استخراج البصيرة: {ex}")

                    # Report box
                    report_box.set_text(
                        fix_ar(
                            " | ".join(
                                [
                                    f"المجموع: حرارة {comp.combined['heat']}، برودة {comp.combined['cold']}، يبوسة {comp.combined['dryness']}، رطوبة {comp.combined['humidity']}",
                                    f"الانحراف: (حرارة/برودة) {comp.deviations['heat_vs_cold']}، (يبوسة/رطوبة) {comp.deviations['dryness_vs_humidity']}",
                                ]
                            )
                        )
                    )

                    if comp.temporal:
                        temporal_box.set_text(
                            fix_ar(
                                f"تأثير الساعة: {comp.temporal.get('planet_ar','—')} | المعدن: {comp.temporal.get('metal_ar','—')} | قوة: {comp.temporal.get('strength','—')}"
                            )
                        )
                    else:
                        meta = current_hour_influence()
                        temporal_box.set_text(fix_ar(f"تأثير الساعة: {meta.get('planet_ar','—')} | المعدن: {meta.get('metal_ar','—')}"))

                    if comp.sensory:
                        sensory_box.set_text(fix_ar(f"الملف الحسي: {comp.sensory.get('sense_ar','—')}"))
                    else:
                        sensory_box.set_text(ar("الملف الحسي: —"))

                    # --- Essence divider + sensory gate (نوراني/ترابي + الحاسة) ---
                    def _sense_icon(sense: str) -> str:
                        return {
                            "بصر": "👁",
                            "سمع": "👂",
                            "شم": "👃",
                            "ذوق": "👅",
                            "لمس": "✋",
                        }.get(str(sense), "✋")

                    try:
                        divider = getattr(comp, "essence_divider", None) or {}
                        essence_ar2 = str(divider.get("essence_ar") or "—")
                        luminous = float(divider.get("luminous_percent", 0.0) or 0.0)
                        earthly = float(divider.get("earthly_percent", 0.0) or 0.0)
                        reason = str(divider.get("reason_ar") or "")
                        gate = (comp.sensory or {}).get("sense_ar") if getattr(comp, "sensory", None) else None
                        gate_ar = str(gate or "—")

                        spiritual_gauge.figure = _make_spiritual_gauge(luminous)
                        spiritual_line.set_text(fix_ar(f"الجوهر: {essence_ar2} | البوابة: {_sense_icon(gate_ar)} {gate_ar}"))
                        spiritual_detail.set_text(fix_ar(f"نوراني: {luminous:.1f}% | ترابي: {earthly:.1f}%" + (f" | {reason}" if reason else "")))
                    except Exception:
                        spiritual_gauge.figure = _make_spiritual_gauge(0.0)
                        spiritual_line.set_text(fix_ar("الجوهر: — | البوابة: —"))
                        spiritual_detail.set_text(fix_ar("نوراني: —% | ترابي: —%"))

                    if comp.net_forces:
                        netforce_box.set_text(
                            fix_ar(
                                f"القوة الصافية: (حرارة/برودة) {comp.net_forces.get('heat_vs_cold_winner','—')} {comp.net_forces.get('heat_vs_cold_net','—')} | (يبوسة/رطوبة) {comp.net_forces.get('dryness_vs_humidity_winner','—')} {comp.net_forces.get('dryness_vs_humidity_net','—')}"
                            )
                        )
                    else:
                        netforce_box.set_text(ar("القوة الصافية: —"))

                    # Remedy / Elixir
                    if full:
                        rr = suggest_remedy(n1, n2, target_percent=90.0, engine=engine)
                        compat_state["remedy"] = rr
                        if rr.steps:
                            last = rr.steps[-1]
                            elixir_box.set_text(
                                fix_ar(
                                    f"الإضافة المقترحة: {last.word} | الحروف: {' '.join(last.letters)} | النتيجة بعد العلاج: {rr.final_percent:.2f}%"
                                )
                            )
                        else:
                            elixir_box.set_text(ar("لا يوجد إكسير ضمن الحدود الحالية."))

                        # Hidden Elixir Extraction System (Zahir/Batin + Constant 17)
                        diag = diagnose_hidden_corruption(n1, n2, engine=engine)
                        batin_corruption_line.set_text(
                            fix_ar(
                                " | ".join(
                                    [
                                        f"اتزان الظاهر+الباطن: {float(diag.get('absolute_balance_percent', 0.0)):.2f}%",
                                        f"إعتدال الظاهر: {float(diag.get('manifest_itidal_percent', 0.0)):.2f}%",
                                    ]
                                )
                            )
                        )

                        he = suggest_hidden_elixir(n1, n2, engine=engine)
                        compat_state["hidden_elixir"] = he
                        if getattr(he, "ok", False) and getattr(he, "word", ""):
                            batin_manifest_line.set_text(
                                fix_ar(
                                    f"قبل: {float(he.manifest_percent_before):.2f}% | بعد: {float(he.manifest_percent_after):.2f}%"
                                )
                            )
                            batin_hidden_line.set_text(
                                fix_ar(
                                    f"قبل: {float(he.hidden_percent_before):.2f}% | بعد: {float(he.hidden_percent_after):.2f}%"
                                )
                            )
                            batin_stability_line.set_text(
                                fix_ar(
                                    f"الثبات (ثابت ١٧): {float(he.stability_percent_after):.2f}% (شرط ≥ ٩٥٪) | رتبة عالية: {float(he.high_rank_ratio) * 100.0:.1f}%"
                                )
                            )
                            batin_elixir_line.set_text(
                                fix_ar(
                                    f"الإكسير الباطن: {he.word} | الحروف: {' '.join(he.letters)} | اتزان: {float(he.absolute_balance_after):.2f}%"
                                )
                            )
                        else:
                            batin_manifest_line.set_text(fix_ar("—"))
                            batin_hidden_line.set_text(fix_ar("—"))
                            batin_stability_line.set_text(fix_ar("الثبات (ثابت ١٧): لم يتحقق الشرط"))
                            reason = getattr(he, "reason", "") or "—"
                            batin_elixir_line.set_text(fix_ar(f"الإكسير الباطن: لا يوجد ضمن الشرط | السبب: {reason}"))
                    else:
                        elixir_box.set_text(ar("اضغط تحقق التوافق لإظهار الإكسير الموازن."))
                        batin_manifest_line.set_text(fix_ar("اضغط تحقق التوافق لإظهار التصحيح."))
                        batin_hidden_line.set_text(fix_ar("اضغط تحقق التوافق لإظهار الاصطفاف."))
                        batin_stability_line.set_text(fix_ar("الثبات (ثابت ١٧): —"))
                        batin_corruption_line.set_text(fix_ar("تشخيص الفساد الباطن: —"))
                        batin_elixir_line.set_text(fix_ar("الإكسير الباطن: —"))

                    compat_state["error"] = None
                except Exception as ex:
                    compat_state.update({"result": None, "remedy": None, "metal": None, "distance": None, "error": str(ex)})
                    compat_gauge.figure = _make_compatibility_gauge(0.0)
                    compat_text.set_text(ar("تعذر حساب التوافق."))
                    distance_text.set_text(ar("المسافة إلى الاعتدال الجابري: —"))
                    metal_text.set_text(ar("أقرب معدن: —"))
                    elixir_box.set_text(ar("تعذر توليد الإكسير."))
                    report_box.set_text(fix_ar(str(ex)))
                    temporal_box.set_text(ar("تأثير الساعة: —"))
                    sensory_box.set_text(ar("الملف الحسي: —"))
                    netforce_box.set_text(ar("القوة الصافية: —"))
                    try:
                        t = compat_state.get("jaberean_timer")
                        if t is not None and hasattr(t, "cancel"):
                            t.cancel()
                    except Exception:
                        pass
                    compat_state["jaberean"] = ""
                    jaberean_box.set_text(fix_ar(f"تعذر استخراج البصيرة: {ex}"))

            name1.on_value_change(lambda _: _update())
            name2.on_value_change(lambda _: _update())
            batin_toggle.on_value_change(lambda _: _update())
            kingdom_select.on_value_change(lambda _: _update())
            _update()

            ui.run(title="Mawazin Web", host=host, port=int(port), reload=False, workers=1, show=False, language="ar")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mawazin NiceGUI Dashboard")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    main(host=args.host, port=args.port)
