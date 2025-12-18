"""mawazin_gui.py

High-end interactive desktop GUI for the Jaberian Mawāzīn system.

Key UX goals (per spec):
- CustomTkinter (modern macOS / Windows 11 aesthetic)
- Sidebar navigation (with icons)
- Responsive nature cards (Heat/Cold/Dryness/Humidity)
- Live radar updates as the user types Arabic letters
- Semi-circular compatibility gauge (0–100)
- Remedy card with copy-to-clipboard
- Precision display up to Rawābī (Fourths) as a clean table

Also keeps the existing Export-to-PDF capability from the previous version.

Run:
  python3 mawazin_gui.py
"""

from __future__ import annotations

import io
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Dict, Optional, Tuple

import customtkinter as ctk

from compatibility_analyzer import (
    check_compatibility,
    detect_spiritual_essence,
    identify_nature_affinity,
    format_compatibility_report,
    format_remedy_report,
    suggest_remedy,
)
from mawazin_engine import MawazinEngine, Sexagesimal


# Palette (requested)
BG = "#121212"  # Deep Charcoal
PANEL = "#1a1a1a"
PANEL2 = "#202020"
TEXT = "#f0f0f0"
MUTED = "#b8b8b8"
GOLD = "#C5A021"  # Aged Gold
EMERALD = "#2e8b57"
DANGER = "#e05a5a"

SOURCE_REFERENCE_TEXT = "Data based on Kitab al-Hasil, Pages 4-10"


try:
    import arabic_reshaper as _arabic_reshaper
    from bidi.algorithm import get_display as _bidi_get_display
except Exception:
    _arabic_reshaper = None
    _bidi_get_display = None


def _has_arabic(text: str) -> bool:
    # Core Arabic + extended blocks + Arabic Presentation Forms
    for ch in text:
        o = ord(ch)
        if (
            0x0600 <= o <= 0x06FF
            or 0x0750 <= o <= 0x077F
            or 0x08A0 <= o <= 0x08FF
            or 0xFB50 <= o <= 0xFDFF
            or 0xFE70 <= o <= 0xFEFF
        ):
            return True
    return False


def tr(text: str) -> str:
    """Arabic rendering pipeline: shaping + BiDi ordering.

    Required sequence:
        get_display(arabic_reshaper.reshape(text))
    """

    if text is None:
        return ""
    text = str(text)
    if not text:
        return ""
    if not _has_arabic(text):
        return text
    if _arabic_reshaper is None or _bidi_get_display is None:
        # Dependencies missing; fail gracefully.
        return text
    return _bidi_get_display(_arabic_reshaper.reshape(text))


# Backwards-compatible aliases used throughout this file.
reshape_text = tr
fix_ar = tr
f = tr


def _units_to_minutes_value(x: Sexagesimal) -> float:
    d, m, s, t, f = x.to_components()
    return d * 60.0 + m + (s / 60.0) + (t / 3600.0) + (f / 216000.0)


def _format_sexagesimal_full(x: Sexagesimal) -> str:
    d, m, s, t, f = x.to_components()
    return f"{d}° {m:02d}' {s:02d}\" {t:02d}‴ {f:02d}⁗"


def _components_tuple(x: Sexagesimal) -> Tuple[int, int, int, int, int]:
    return x.to_components()


def _pick_font_family(root: tk.Tk, candidates: Tuple[str, ...]) -> str:
    try:
        import tkinter.font as tkfont

        available = set(tkfont.families(root))
        for c in candidates:
            if c in available:
                return c
    except Exception:
        pass
    return "TkDefaultFont"


# --- PDF export helpers (kept from previous version) ---


def _try_import_pdf_stack() -> Tuple[object, object, object, object]:
    from reportlab.lib import pagesizes
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase import ttfonts

    return canvas, pagesizes, pdfmetrics, ttfonts


def _shape_arabic(text: str) -> str:
    return tr(text)


def _find_arabic_font_path() -> Optional[str]:
    env = os.environ.get("MAWAZIN_ARABIC_FONT")
    if env and os.path.exists(env):
        return env

    candidates = [
        "/usr/share/fonts/truetype/amiri/Amiri-Regular.ttf",
        "/usr/share/fonts/truetype/amiri/Amiri-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def _make_radar_png(values_minutes: Dict[str, float], *, title: str = "") -> bytes:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    # Prefer an Arabic-capable font for all chart text.
    try:
        import matplotlib as mpl

        mpl.rcParams["font.family"] = [
            "Amiri",
            "Traditional Arabic",
            "Arial",
            "Times New Roman",
            "DejaVu Sans",
            "Courier New",
            "Courier",
        ]
    except Exception:
        pass

    keys = ["heat", "cold", "dryness", "humidity"]
    labels = [reshape_text("الحرارة"), reshape_text("البرودة"), reshape_text("اليبوسة"), reshape_text("الرطوبة")]
    raw = [max(0.0, float(values_minutes.get(k, 0.0))) for k in keys]
    max_v = max(raw) if max(raw) > 0 else 1.0
    vals = [v / max_v for v in raw]

    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    vals += vals[:1]
    angles += angles[:1]

    fig = plt.figure(figsize=(4, 4), dpi=200)
    ax = plt.subplot(111, polar=True)
    fig.patch.set_facecolor("#f7f1e3")
    ax.set_facecolor("#f7f1e3")
    ax.grid(color="#c9b79c", alpha=0.8)
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.set_thetagrids(np.degrees(angles[:-1]), labels, fontsize=10)
    ax.set_ylim(0, 1)
    ax.plot(angles, vals, color="#3b2f2f", linewidth=2)
    ax.fill(angles, vals, color="#7a5c3a", alpha=0.25)
    if title:
        ax.set_title(reshape_text(title), fontsize=11, pad=10)

    buf = io.BytesIO()
    fig.tight_layout(pad=1.0)
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()


# --- UI widgets ---


class NatureCard(ctk.CTkFrame):
    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        *,
        title_ar: str,
        accent: str,
        header_font: ctk.CTkFont,
        body_font: ctk.CTkFont,
        reference_text: str = SOURCE_REFERENCE_TEXT,
    ) -> None:
        super().__init__(parent, fg_color=PANEL2, corner_radius=14)
        self._accent = accent

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 6))
        header.grid_columnconfigure(0, weight=1)

        self._title = ctk.CTkLabel(header, text=tr(title_ar), text_color=GOLD, font=header_font, anchor="e", justify="right")
        self._title.grid(row=0, column=0, sticky="e")

        def _show_source() -> None:
            messagebox.showinfo(tr("مرجع المصدر"), reference_text)

        self._info = ctk.CTkButton(
            header,
            text="ℹ",
            width=28,
            height=26,
            fg_color="transparent",
            hover_color="#2b2b2b",
            text_color=MUTED,
            corner_radius=8,
            command=_show_source,
        )
        self._info.grid(row=0, column=1, sticky="e", padx=(10, 0))

        self._affinity = ctk.CTkLabel(header, text="", text_color=MUTED, font=ctk.CTkFont(size=11), anchor="e", justify="right")
        self._affinity.grid(row=1, column=0, columnspan=2, sticky="e", pady=(4, 0))

        self._value = ctk.CTkLabel(self, text="—", text_color=TEXT, font=ctk.CTkFont(size=18, weight="bold"), anchor="e", justify="right")
        self._value.grid(row=1, column=0, sticky="e", padx=14)

        # Precision table: headers + values
        self._table = ctk.CTkFrame(self, fg_color="transparent")
        self._table.grid(row=2, column=0, sticky="ew", padx=14, pady=(10, 12))
        self._table.columnconfigure((0, 1, 2, 3, 4), weight=1)

        # Manuscript terminology for levels (to Rawābī / Fourths)
        headers = [reshape_text("درجة"), reshape_text("دقيقة"), reshape_text("ثانية"), reshape_text("ثالثة"), reshape_text("رابعة")]
        self._cells: list[ctk.CTkLabel] = []
        for i, h in enumerate(headers):
            ctk.CTkLabel(self._table, text=h, text_color=MUTED, font=ctk.CTkFont(size=11), anchor="center").grid(
                row=0, column=i, sticky="ew", padx=2
            )
            lbl = ctk.CTkLabel(self._table, text="0", text_color=TEXT, font=body_font, anchor="center")
            lbl.grid(row=1, column=i, sticky="ew", padx=2)
            self._cells.append(lbl)

        self.grid_columnconfigure(0, weight=1)

    def set_value(self, sex: Sexagesimal) -> None:
        self._value.configure(text=_format_sexagesimal_full(sex))
        d, m, s, t, f = _components_tuple(sex)
        vals = [d, m, s, t, f]
        for lbl, v in zip(self._cells, vals):
            lbl.configure(text=str(v))

    def set_affinity(self, text: str) -> None:
        self._affinity.configure(text=reshape_text(text) if text else "")


class RadarWidget(ctk.CTkFrame):
    def __init__(self, parent: ctk.CTkBaseClass) -> None:
        super().__init__(parent, fg_color=PANEL2, corner_radius=14)
        self._using_mpl = False
        self._canvas = None
        self._fig = None
        self._ax = None
        self._values = {"heat": 0.0, "cold": 0.0, "dryness": 0.0, "humidity": 0.0}

        try:
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
            from matplotlib.figure import Figure
            import numpy as np

            self._np = np
            fig = Figure(figsize=(3.6, 3.6), dpi=100)
            fig.patch.set_facecolor(PANEL2)
            ax = fig.add_subplot(111, polar=True)
            ax.set_facecolor(PANEL2)
            self._fig = fig
            self._ax = ax
            self._canvas = FigureCanvasTkAgg(fig, master=self)
            self._canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)
            self._using_mpl = True
        except Exception:
            self._using_mpl = False
            self._tk_canvas = tk.Canvas(self, bg=PANEL2, highlightthickness=0)
            self._tk_canvas.pack(fill="both", expand=True, padx=10, pady=10)

        self.set_values(self._values)

    def set_values(self, values: Dict[str, float]) -> None:
        self._values = dict(values)
        if self._using_mpl:
            self._draw_mpl()
        else:
            self._draw_canvas()

    def _draw_mpl(self) -> None:
        np = self._np
        ax = self._ax
        ax.clear()
        ax.set_facecolor(PANEL2)
        ax.grid(color="#3a3a3a")

        # Force an Arabic-capable font for Matplotlib text.
        font_family = getattr(self, "_arabic_font_family", "Arial")
        try:
            import matplotlib as mpl

            mpl.rcParams["font.family"] = [
                font_family,
                "Amiri",
                "Traditional Arabic",
                "Arial",
                "Times New Roman",
                "DejaVu Sans",
                "Courier New",
                "Courier",
            ]
        except Exception:
            pass

        keys = ["heat", "cold", "dryness", "humidity"]
        labels = [reshape_text("الحرارة"), reshape_text("البرودة"), reshape_text("اليبوسة"), reshape_text("الرطوبة")]

        raw = [max(0.0, float(self._values.get(k, 0.0))) for k in keys]
        max_v = max(raw) if max(raw) > 0 else 1.0
        vals = [v / max_v for v in raw]

        angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
        vals += vals[:1]
        angles += angles[:1]

        ax.set_theta_offset(np.pi / 2)
        ax.set_theta_direction(-1)
        # Use a font that supports Arabic ligatures when available.
        try:
            from matplotlib.font_manager import FontProperties

            fp = FontProperties(family=font_family, size=11)
        except Exception:
            fp = None

        ax.set_thetagrids(np.degrees(angles[:-1]), labels, color=TEXT, fontsize=11, fontproperties=fp)
        ax.set_title(reshape_text("مخطط الطبائع"), color=TEXT, fontsize=12, fontproperties=fp, pad=14)
        ax.set_ylim(0, 1)

        ax.plot(angles, vals, color=EMERALD, linewidth=2)
        ax.fill(angles, vals, color=EMERALD, alpha=0.25)

        self._canvas.draw()

    def _draw_canvas(self) -> None:
        c = self._tk_canvas
        c.delete("all")
        w = max(10, c.winfo_width())
        h = max(10, c.winfo_height())
        cx, cy = w / 2.0, h / 2.0
        radius = min(w, h) * 0.34

        keys = ["heat", "cold", "dryness", "humidity"]
        labels = [reshape_text("الحرارة"), reshape_text("البرودة"), reshape_text("اليبوسة"), reshape_text("الرطوبة")]
        raw = [max(0.0, float(self._values.get(k, 0.0))) for k in keys]
        max_v = max(raw) if max(raw) > 0 else 1.0
        vals = [v / max_v for v in raw]

        ring = "#3a3a3a"
        axis = "#505050"
        for r in (0.25, 0.5, 0.75, 1.0):
            rr = radius * r
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, outline=ring, width=1)

        import math

        font_family = getattr(self, "_arabic_font_family", "TkDefaultFont")
        for i, lab in enumerate(labels):
            ang = (-math.pi / 2.0) + (i * (2.0 * math.pi / 4.0))
            x = cx + radius * math.cos(ang)
            y = cy + radius * math.sin(ang)
            c.create_line(cx, cy, x, y, fill=axis, width=1)
            lx = cx + (radius * 1.20) * math.cos(ang)
            ly = cy + (radius * 1.20) * math.sin(ang)
            c.create_text(lx, ly, text=lab, fill=TEXT, font=(font_family, 11, "bold"))

        pts = []
        for i, v in enumerate(vals):
            ang = (-math.pi / 2.0) + (i * (2.0 * math.pi / 4.0))
            x = cx + (radius * v) * math.cos(ang)
            y = cy + (radius * v) * math.sin(ang)
            pts.extend([x, y])
        c.create_polygon(*pts, outline=EMERALD, fill=EMERALD, stipple="gray25", width=2)


class GaugeWidget(ctk.CTkFrame):
    def __init__(self, parent: ctk.CTkBaseClass) -> None:
        super().__init__(parent, fg_color=PANEL2, corner_radius=14)
        self._using_mpl = False
        self._percent = 0.0
        self._anim_job: Optional[str] = None

        try:
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
            from matplotlib.figure import Figure
            from matplotlib.patches import Wedge

            self._Wedge = Wedge
            fig = Figure(figsize=(3.6, 2.1), dpi=100)
            fig.patch.set_facecolor(PANEL2)
            ax = fig.add_subplot(111)
            ax.set_facecolor(PANEL2)
            ax.axis("off")
            self._fig = fig
            self._ax = ax
            self._canvas = FigureCanvasTkAgg(fig, master=self)
            self._canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)
            self._using_mpl = True
        except Exception:
            self._using_mpl = False
            self._tk_canvas = tk.Canvas(self, bg=PANEL2, highlightthickness=0)
            self._tk_canvas.pack(fill="both", expand=True, padx=10, pady=10)

        self.set_percent(0.0)

    def set_percent(self, percent: float) -> None:
        self._percent = max(0.0, min(100.0, float(percent)))
        if self._using_mpl:
            self._draw_mpl()
        else:
            self._draw_canvas()

    def animate_to(self, percent: float, *, duration_ms: int = 180, steps: int = 12) -> None:
        target = max(0.0, min(100.0, float(percent)))
        if steps <= 1 or duration_ms <= 0:
            self.set_percent(target)
            return

        if self._anim_job is not None:
            try:
                self.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None

        start = float(self._percent)
        interval = max(10, int(duration_ms / steps))

        def tick(i: int = 0) -> None:
            t = i / float(steps)
            # Smoothstep easing
            t = t * t * (3.0 - 2.0 * t)
            self._percent = start + (target - start) * t
            if self._using_mpl:
                self._draw_mpl()
            else:
                self._draw_canvas()

            if i < steps:
                self._anim_job = self.after(interval, lambda: tick(i + 1))
            else:
                self._anim_job = None

        tick(0)

    def _draw_mpl(self) -> None:
        ax = self._ax
        ax.clear()
        ax.axis("off")
        ax.set_xlim(-1.1, 1.1)
        ax.set_ylim(-0.1, 1.1)

        # background arc
        bg = self._Wedge((0, 0), 1.0, 0, 180, width=0.25, facecolor="#3a3a3a", edgecolor="none")
        ax.add_patch(bg)

        # value arc (gold -> emerald when high)
        color = EMERALD if self._percent >= 75 else GOLD
        val = self._Wedge((0, 0), 1.0, 0, 180 * (self._percent / 100.0), width=0.25, facecolor=color, edgecolor="none")
        ax.add_patch(val)

        font_family = getattr(self, "_arabic_font_family", "Arial")
        try:
            import matplotlib as mpl

            mpl.rcParams["font.family"] = [
                font_family,
                "Amiri",
                "Traditional Arabic",
                "Arial",
                "Times New Roman",
                "DejaVu Sans",
                "Courier New",
                "Courier",
            ]
        except Exception:
            pass

        try:
            from matplotlib.font_manager import FontProperties

            fp = FontProperties(family=font_family, size=11)
        except Exception:
            fp = None

        ax.text(0, 0.35, f"{self._percent:.1f}%", ha="center", va="center", fontsize=22, color=TEXT, weight="bold")
        ax.text(0, 0.12, tr("التوافق"), ha="center", va="center", fontsize=11, color=MUTED, fontproperties=fp)

        self._canvas.draw()

    def _draw_canvas(self) -> None:
        c = self._tk_canvas
        c.delete("all")
        w = max(10, c.winfo_width())
        h = max(10, c.winfo_height())
        cx, cy = w / 2.0, h * 0.9
        r = min(w, h) * 0.45
        width = r * 0.25

        # background arc
        c.create_arc(cx - r, cy - r, cx + r, cy + r, start=180, extent=180, style="arc", outline="#3a3a3a", width=width)
        # value arc
        extent = 180 * (self._percent / 100.0)
        color = EMERALD if self._percent >= 75 else GOLD
        c.create_arc(cx - r, cy - r, cx + r, cy + r, start=180, extent=extent, style="arc", outline=color, width=width)
        font_family = getattr(self, "_arabic_font_family", "TkDefaultFont")
        c.create_text(cx, cy - r * 0.45, text=f"{self._percent:.1f}%", fill=TEXT, font=(font_family, 18, "bold"))
        c.create_text(cx, cy - r * 0.25, text=tr("التوافق"), fill=MUTED, font=(font_family, 10))


class MawazinApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_widget_scaling(1.0)

        self.title("Jaberian Mawazin")
        self.geometry("1180x720")
        self.minsize(1040, 660)
        self.configure(fg_color=BG)

        self.engine = MawazinEngine(strict=True)
        self._last_export: Optional[Dict[str, object]] = None

        # Arabic header font
        arabic_family = _pick_font_family(
            self,
            (
                "Amiri",
                "Traditional Arabic",
                "Noto Naskh Arabic",
                "Noto Kufi Arabic",
                "Scheherazade New",
                "Arial",
                "Times New Roman",
                "Courier New",
                "Courier",
            ),
        )
        self.font_header = ctk.CTkFont(family=arabic_family, size=16, weight="bold")
        self.font_body = ctk.CTkFont(family=arabic_family, size=12)

        # State
        self.view = tk.StringVar(value="balance")
        self.name1_var = tk.StringVar(value="")
        self.name2_var = tk.StringVar(value="")
        self._update_job: Optional[str] = None

        self._build_layout()
        self._wire_live_updates()
        self._show_view("balance")
        self._refresh_all()

    def _install_arabic_entry_overlay(self, entry: ctk.CTkEntry, var: tk.StringVar) -> None:
        """Display shaped Arabic while typing.

        Tk/CustomTkinter Entry widgets do not support Arabic shaping/ligatures. This overlay
        keeps the underlying raw input intact while rendering a shaped RTL view on top.
        """

        # Create the overlay label inside the entry widget.
        overlay = ctk.CTkLabel(
            entry,
            text="",
            fg_color="transparent",
            text_color=TEXT,
            anchor="e",
            justify="right",
            font=entry.cget("font"),
        )
        overlay.place(relx=1.0, rely=0.5, x=-12, anchor="e")

        def _focus_entry(_: object = None) -> None:
            try:
                entry.focus_set()
            except Exception:
                pass

        # Ensure clicks on the overlay still focus the entry.
        try:
            overlay.bind("<Button-1>", lambda e: _focus_entry(e))
        except Exception:
            pass

        # Hide raw entry text (disconnected Arabic) but keep caret visible.
        try:
            entry.configure(text_color=entry.cget("fg_color"))
        except Exception:
            pass
        try:
            entry._entry.configure(insertbackground=TEXT)  # type: ignore[attr-defined]
        except Exception:
            pass

        def _sync_overlay(_: object = None, __: object = None, ___: object = None) -> None:
            raw = var.get()
            if raw.strip():
                overlay.configure(text=tr(raw))
                overlay.place_configure(relx=1.0, rely=0.5, x=-12, anchor="e")
            else:
                # Allow placeholder text to show when empty.
                overlay.configure(text="")

        # Sync now and on every edit.
        try:
            var.trace_add("write", lambda *_: _sync_overlay())
        except Exception:
            pass
        _sync_overlay()

    def _build_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar
        self.sidebar = ctk.CTkFrame(self, width=240, fg_color=PANEL, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(99, weight=1)

        ctk.CTkLabel(self.sidebar, text=reshape_text("ميزان جابر"), font=ctk.CTkFont(size=22, weight="bold"), text_color=GOLD, anchor="e", justify="right").grid(
            row=0, column=0, padx=18, pady=(18, 6), sticky="w"
        )
        ctk.CTkLabel(
            self.sidebar,
            text=reshape_text("ميزان تفاعلي"),
            font=ctk.CTkFont(size=12),
            text_color=MUTED,
            anchor="e",
            justify="right",
        ).grid(row=1, column=0, padx=18, pady=(0, 16), sticky="w")

        self.btn_balance = ctk.CTkButton(
            self.sidebar,
            text=reshape_text("⚖  الميزان"),
            fg_color=PANEL2,
            hover_color="#2b2b2b",
            text_color=TEXT,
            anchor="w",
            command=lambda: self._show_view("balance"),
        )
        self.btn_balance.grid(row=2, column=0, padx=14, pady=(4, 6), sticky="ew")

        self.btn_compat = ctk.CTkButton(
            self.sidebar,
            text=reshape_text("☍  التوافق"),
            fg_color=PANEL2,
            hover_color="#2b2b2b",
            text_color=TEXT,
            anchor="w",
            command=lambda: self._show_view("compatibility"),
        )
        self.btn_compat.grid(row=3, column=0, padx=14, pady=(0, 12), sticky="ew")

        self.btn_essence = ctk.CTkButton(
            self.sidebar,
            text=reshape_text("✦  الجواهر الروحانية"),
            fg_color=PANEL2,
            hover_color="#2b2b2b",
            text_color=TEXT,
            anchor="w",
            command=lambda: self._show_view("essence"),
        )
        self.btn_essence.grid(row=4, column=0, padx=14, pady=(0, 12), sticky="ew")

        self.btn_export = ctk.CTkButton(
            self.sidebar,
            text=reshape_text("📄  تصدير PDF"),
            fg_color="#2b2b2b",
            hover_color="#333333",
            text_color=TEXT,
            anchor="w",
            command=self._export_pdf_dialog,
        )
        self.btn_export.grid(row=5, column=0, padx=14, pady=(0, 10), sticky="ew")

        self.status = ctk.CTkLabel(self.sidebar, text="", text_color=MUTED, font=ctk.CTkFont(size=11), anchor="e", justify="right")
        self.status.grid(row=99, column=0, padx=14, pady=14, sticky="sw")

        # Main area
        self.main = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(2, weight=1)

        # Header + inputs (shared)
        self.header = ctk.CTkFrame(self.main, fg_color=BG)
        self.header.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 10))
        self.header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self.header,
            text=reshape_text("ميزان جابر — حساب الطبائع الأربعة"),
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=GOLD,
            anchor="e",
            justify="right",
        ).grid(row=0, column=0, sticky="e")

        self.inputs = ctk.CTkFrame(self.main, fg_color=BG)
        self.inputs.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 12))
        self.inputs.grid_columnconfigure((0, 1), weight=1)

        self.name1_entry = ctk.CTkEntry(
            self.inputs,
            textvariable=self.name1_var,
            placeholder_text=reshape_text("الاسم/المادة ١"),
            fg_color=PANEL2,
            text_color=TEXT,
            placeholder_text_color="#707070",
            border_color="#3a3a3a",
            justify="right",
            font=ctk.CTkFont(size=16),
        )
        self.name1_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10), pady=4)

        self._install_arabic_entry_overlay(self.name1_entry, self.name1_var)

        self.name2_entry = ctk.CTkEntry(
            self.inputs,
            textvariable=self.name2_var,
            placeholder_text=reshape_text("الاسم/المادة ٢"),
            fg_color=PANEL2,
            text_color=TEXT,
            placeholder_text_color="#707070",
            border_color="#3a3a3a",
            justify="right",
            font=ctk.CTkFont(size=16),
        )
        self.name2_entry.grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=4)

        self._install_arabic_entry_overlay(self.name2_entry, self.name2_var)

        self.error = ctk.CTkLabel(self.inputs, text="", text_color=DANGER, font=ctk.CTkFont(size=12))
        self.error.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))

        # Content container (switchable views)
        self.content = ctk.CTkFrame(self.main, fg_color=BG)
        self.content.grid(row=2, column=0, sticky="nsew", padx=18, pady=(0, 18))
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        self.balance_view = self._build_balance_view(self.content)
        self.compat_view = self._build_compat_view(self.content)
        self.essence_view = self._build_essence_view(self.content)

    def _build_balance_view(self, parent: ctk.CTkBaseClass) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color=BG)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.grid_rowconfigure(1, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_columnconfigure(1, weight=1)

        top = ctk.CTkFrame(frame, fg_color=BG)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        top.grid_columnconfigure(0, weight=1)

        self.balance_label = ctk.CTkLabel(top, text=reshape_text("الميزان — تحديث مباشر"), text_color=MUTED, font=ctk.CTkFont(size=12), anchor="e", justify="right")
        self.balance_label.grid(row=0, column=0, sticky="w")

        # Cards grid
        self.cards_balance = ctk.CTkFrame(frame, fg_color=BG)
        self.cards_balance.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        self.cards_balance.grid_columnconfigure((0, 1), weight=1)
        self.cards_balance.grid_rowconfigure((0, 1), weight=1)

        self.card_heat_b = NatureCard(self.cards_balance, title_ar="الحرارة", accent=EMERALD, header_font=self.font_header, body_font=self.font_body)
        self.card_cold_b = NatureCard(self.cards_balance, title_ar="البرودة", accent=EMERALD, header_font=self.font_header, body_font=self.font_body)
        self.card_dry_b = NatureCard(self.cards_balance, title_ar="اليبوسة", accent=EMERALD, header_font=self.font_header, body_font=self.font_body)
        self.card_hum_b = NatureCard(self.cards_balance, title_ar="الرطوبة", accent=EMERALD, header_font=self.font_header, body_font=self.font_body)
        self.card_heat_b.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        self.card_cold_b.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
        self.card_dry_b.grid(row=1, column=0, sticky="nsew", padx=6, pady=6)
        self.card_hum_b.grid(row=1, column=1, sticky="nsew", padx=6, pady=6)

        # Right column: Radar + Balance results panel
        right = ctk.CTkFrame(frame, fg_color=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        self.radar_balance = RadarWidget(right)
        # Provide the Arabic font family to radar widget for Matplotlib
        setattr(self.radar_balance, "_arabic_font_family", self.font_body.cget("family"))
        self.radar_balance.grid(row=0, column=0, sticky="nsew", pady=(0, 12))

        self.balance_box = ctk.CTkTextbox(right, fg_color=PANEL2, text_color=TEXT, corner_radius=14)
        self.balance_box.grid(row=1, column=0, sticky="nsew")
        self.balance_box.configure(state="disabled")

        return frame

    def _build_compat_view(self, parent: ctk.CTkBaseClass) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color=BG)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.grid_rowconfigure(1, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_columnconfigure(1, weight=1)

        top = ctk.CTkFrame(frame, fg_color=BG)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        top.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(top, text=reshape_text("التوافق — تحديث مباشر"), text_color=MUTED, font=ctk.CTkFont(size=12), anchor="e", justify="right").grid(row=0, column=0, sticky="w")

        left = ctk.CTkFrame(frame, fg_color=BG)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        left.grid_rowconfigure(2, weight=1)
        left.grid_columnconfigure(0, weight=1)

        # Gauge
        self.gauge = GaugeWidget(left)
        setattr(self.gauge, "_arabic_font_family", self.font_body.cget("family"))
        self.gauge.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        # Cards for combined profile
        self.cards_compat = ctk.CTkFrame(left, fg_color=BG)
        self.cards_compat.grid(row=1, column=0, sticky="ew")
        self.cards_compat.grid_columnconfigure((0, 1), weight=1)

        self.card_heat_c = NatureCard(self.cards_compat, title_ar="الحرارة (مجموع)", accent=GOLD, header_font=self.font_header, body_font=self.font_body)
        self.card_cold_c = NatureCard(self.cards_compat, title_ar="البرودة (مجموع)", accent=GOLD, header_font=self.font_header, body_font=self.font_body)
        self.card_dry_c = NatureCard(self.cards_compat, title_ar="اليبوسة (مجموع)", accent=GOLD, header_font=self.font_header, body_font=self.font_body)
        self.card_hum_c = NatureCard(self.cards_compat, title_ar="الرطوبة (مجموع)", accent=GOLD, header_font=self.font_header, body_font=self.font_body)
        self.card_heat_c.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        self.card_cold_c.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
        self.card_dry_c.grid(row=1, column=0, sticky="nsew", padx=6, pady=6)
        self.card_hum_c.grid(row=1, column=1, sticky="nsew", padx=6, pady=6)

        # Remedy card
        self.remedy_card = ctk.CTkFrame(left, fg_color=PANEL2, corner_radius=14)
        self.remedy_card.grid(row=2, column=0, sticky="nsew", pady=(12, 0))
        self.remedy_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self.remedy_card, text=reshape_text("الإكسير الموازن"), font=self.font_header, text_color=GOLD, anchor="e", justify="right").grid(
            row=0, column=0, sticky="w", padx=14, pady=(12, 6)
        )
        self.remedy_text = ctk.CTkTextbox(self.remedy_card, height=120, fg_color="#1f1f1f", text_color=TEXT, corner_radius=10)
        self.remedy_text.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 10))
        self.remedy_text.configure(state="disabled")

        actions = ctk.CTkFrame(self.remedy_card, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 12))
        actions.grid_columnconfigure(0, weight=1)

        self.btn_copy = ctk.CTkButton(actions, text=reshape_text("نسخ إلى الحافظة"), fg_color=EMERALD, hover_color="#256d45", command=self._copy_remedy)
        self.btn_copy.grid(row=0, column=0, sticky="w")

        # Right column: radar + report
        right = ctk.CTkFrame(frame, fg_color=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        self.radar_compat = RadarWidget(right)
        setattr(self.radar_compat, "_arabic_font_family", self.font_body.cget("family"))
        self.radar_compat.grid(row=0, column=0, sticky="nsew", pady=(0, 12))

        self.report_box = ctk.CTkTextbox(right, fg_color=PANEL2, text_color=TEXT, corner_radius=14)
        self.report_box.grid(row=1, column=0, sticky="nsew")
        self.report_box.configure(state="disabled")

        return frame

    def _build_essence_view(self, parent: ctk.CTkBaseClass) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color=BG)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.grid_rowconfigure(1, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(frame, fg_color=BG)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        top.grid_columnconfigure(0, weight=1)
        self.essence_label = ctk.CTkLabel(
            top,
            text=reshape_text("الجواهر الروحانية — تحديث مباشر"),
            text_color=MUTED,
            font=ctk.CTkFont(size=12),
            anchor="e",
            justify="right",
        )
        self.essence_label.grid(row=0, column=0, sticky="w")

        card = ctk.CTkFrame(frame, fg_color=PANEL2, corner_radius=14)
        card.grid(row=1, column=0, sticky="nsew")
        card.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(card, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))
        header.grid_columnconfigure(0, weight=1)

        self.essence_name = ctk.CTkLabel(
            header,
            text="—",
            text_color=GOLD,
            font=ctk.CTkFont(size=22, weight="bold"),
            anchor="e",
            justify="right",
        )
        self.essence_name.grid(row=0, column=0, sticky="e")

        self.essence_conf = ctk.CTkLabel(
            header,
            text="",
            text_color=TEXT,
            fg_color=EMERALD,
            corner_radius=10,
            padx=10,
            pady=4,
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        self.essence_conf.grid(row=0, column=1, sticky="e", padx=(10, 0))

        self.essence_desc = ctk.CTkTextbox(card, fg_color="#1f1f1f", text_color=TEXT, corner_radius=12)
        self.essence_desc.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))
        self.essence_desc.configure(state="disabled")
        card.grid_rowconfigure(1, weight=1)

        return frame

    def _wire_live_updates(self) -> None:
        self.name1_var.trace_add("write", lambda *_: self._schedule_refresh())
        self.name2_var.trace_add("write", lambda *_: self._schedule_refresh())

    def _schedule_refresh(self) -> None:
        if self._update_job is not None:
            try:
                self.after_cancel(self._update_job)
            except Exception:
                pass
        self._update_job = self.after(60, self._refresh_all)

    def _show_view(self, view: str) -> None:
        self.view.set(view)
        if view == "balance":
            self.balance_view.tkraise()
            self.btn_balance.configure(fg_color="#2b2b2b")
            self.btn_compat.configure(fg_color=PANEL2)
            self.btn_essence.configure(fg_color=PANEL2)
        elif view == "compatibility":
            self.compat_view.tkraise()
            self.btn_balance.configure(fg_color=PANEL2)
            self.btn_compat.configure(fg_color="#2b2b2b")
            self.btn_essence.configure(fg_color=PANEL2)
        else:
            self.essence_view.tkraise()
            self.btn_balance.configure(fg_color=PANEL2)
            self.btn_compat.configure(fg_color=PANEL2)
            self.btn_essence.configure(fg_color="#2b2b2b")
        self._refresh_all()

    def _set_error(self, msg: str) -> None:
        self.error.configure(text=reshape_text(msg))
        self.status.configure(text=reshape_text(msg))

    def _clear_error(self) -> None:
        self.error.configure(text="")
        self.status.configure(text="")

    def _safe_balance(self, name: str) -> Optional[dict]:
        name = name.strip()
        if not name:
            return None
        return self.engine.total_balance(name, detailed=True)

    def _refresh_all(self) -> None:
        self._update_job = None
        n1 = self.name1_var.get().strip()
        n2 = self.name2_var.get().strip()

        try:
            self._clear_error()
            if self.view.get() == "balance":
                self._refresh_balance_view(n1, n2)
            elif self.view.get() == "compatibility":
                self._refresh_compat_view(n1, n2)
            else:
                self._refresh_essence_view(n1, n2)
        except Exception as e:
            # In live mode, show non-blocking errors.
            self._set_error(str(e))

    def _refresh_essence_view(self, n1: str, n2: str) -> None:
        # Prefer name1; if empty, show name2; if both are present, analyze the combined signature.
        if n1 and n2:
            active = f"{n1}{n2}"
            label_name = f"{n1} + {n2}"
        else:
            active = n1 if n1 else n2
            label_name = active

        if not active:
            self.essence_label.configure(text=reshape_text("الجواهر الروحانية — تحديث مباشر"))
            self.essence_name.configure(text=reshape_text("—"))
            self.essence_conf.configure(text="")
            self._set_essence_text(reshape_text("أدخل اسماً لاستخراج الجوهر الروحاني."))
            self._last_export = None
            return

        essence_ar, desc_ar, conf = detect_spiritual_essence(active, engine=self.engine)
        self.essence_label.configure(text=reshape_text("الجواهر الروحانية — تحديث مباشر") + " — " + reshape_text(label_name))
        self.essence_name.configure(text=reshape_text(essence_ar))
        self.essence_conf.configure(text=reshape_text(f"ثقة {conf:.0f}%"))

        # Gold/Emerald highlight: confidence badge is emerald when strong, gold otherwise.
        try:
            self.essence_conf.configure(fg_color=EMERALD if conf >= 75.0 else GOLD)
        except Exception:
            pass

        self._set_essence_text(
            "\n".join(
                [
                    reshape_text("الجوهر الروحاني") + ": " + reshape_text(essence_ar),
                    reshape_text(desc_ar),
                    "",
                    reshape_text("مرجع") + ": " + reshape_text("كتاب الحاصل — ص ٢٨١"),
                ]
            )
        )

    def _set_essence_text(self, text: str) -> None:
        self.essence_desc.configure(state="normal")
        self.essence_desc.delete("1.0", "end")
        out_lines = []
        for line in str(text).splitlines():
            out_lines.append(reshape_text(line))
        self.essence_desc.insert("1.0", "\n".join(out_lines).strip())
        self.essence_desc.configure(state="disabled")

    def _refresh_balance_view(self, n1: str, n2: str) -> None:
        # Prefer name1; if empty, show name2
        active = n1 if n1 else n2
        if not active:
            zero = Sexagesimal(0, 0, 0, 0, 0)
            for card in (self.card_heat_b, self.card_cold_b, self.card_dry_b, self.card_hum_b):
                card.set_value(zero)
                card.set_affinity("")
            self.radar_balance.set_values({"heat": 0.0, "cold": 0.0, "dryness": 0.0, "humidity": 0.0})
            self.balance_label.configure(text=reshape_text("الميزان — تحديث مباشر"))
            self._set_balance_text("")
            self._last_export = None
            return

        r = self._safe_balance(active)
        assert r is not None
        totals = r["totals"]
        heat: Sexagesimal = totals["heat"]["value"]
        cold: Sexagesimal = totals["cold"]["value"]
        dryness: Sexagesimal = totals["dryness"]["value"]
        humidity: Sexagesimal = totals["humidity"]["value"]

        self.card_heat_b.set_value(heat)
        self.card_cold_b.set_value(cold)
        self.card_dry_b.set_value(dryness)
        self.card_hum_b.set_value(humidity)

        try:
            _metal_key, metal_ar, _metal_sim = identify_nature_affinity(active, engine=self.engine)
            affinity_line = f"طبيعة مشابهة لـ: {metal_ar}"
        except Exception:
            affinity_line = ""
        for card in (self.card_heat_b, self.card_cold_b, self.card_dry_b, self.card_hum_b):
            card.set_affinity(affinity_line)

        self.radar_balance.set_values(
            {
                "heat": _units_to_minutes_value(heat),
                "cold": _units_to_minutes_value(cold),
                "dryness": _units_to_minutes_value(dryness),
                "humidity": _units_to_minutes_value(humidity),
            }
        )

        self.balance_label.configure(text=reshape_text("الميزان — تحديث مباشر") + " — " + reshape_text(active))

        # Balance results panel (Arabic scientific terminology)
        self._set_balance_text(
            "\n".join(
                [
                    reshape_text("الاسم") + ": " + reshape_text(active),
                    reshape_text("الحرارة") + ": " + _format_sexagesimal_full(heat),
                    reshape_text("البرودة") + ": " + _format_sexagesimal_full(cold),
                    reshape_text("اليبوسة") + ": " + _format_sexagesimal_full(dryness),
                    reshape_text("الرطوبة") + ": " + _format_sexagesimal_full(humidity),
                    "",
                    reshape_text("الاعتدال التام") + ": " + (reshape_text("نعم") if self.engine.analyze_substance(active)["balanced"] else reshape_text("لا")),
                ]
            )
        )

        # Store export payload
        self._last_export = {
            "mode": "balance",
            "name1": n1,
            "name2": n2,
            "balance1": self.engine.total_balance(n1, detailed=True) if n1 else None,
            "balance2": self.engine.total_balance(n2, detailed=True) if n2 else None,
            "chart_minutes": {
                "heat": _units_to_minutes_value(heat),
                "cold": _units_to_minutes_value(cold),
                "dryness": _units_to_minutes_value(dryness),
                "humidity": _units_to_minutes_value(humidity),
            },
            "report_text": self.engine.format_report(active),
        }

    def _refresh_compat_view(self, n1: str, n2: str) -> None:
        if not n1 or not n2:
            self.gauge.set_percent(0.0)
            zero = Sexagesimal(0, 0, 0, 0, 0)
            for card in (self.card_heat_c, self.card_cold_c, self.card_dry_c, self.card_hum_c):
                card.set_value(zero)
                card.set_affinity("")
            self.radar_compat.set_values({"heat": 0.0, "cold": 0.0, "dryness": 0.0, "humidity": 0.0})
            self._set_report_text(reshape_text("أدخل اسمين لحساب التوافق."))
            self._set_remedy_text("")
            self._last_export = None
            return

        comp = check_compatibility(n1, n2, engine=self.engine)
        remedy = suggest_remedy(n1, n2, engine=self.engine)

        b1 = self.engine.total_balance(n1, detailed=False)
        b2 = self.engine.total_balance(n2, detailed=False)
        heat = b1["totals"]["heat"]["value"] + b2["totals"]["heat"]["value"]  # type: ignore[operator]
        cold = b1["totals"]["cold"]["value"] + b2["totals"]["cold"]["value"]  # type: ignore[operator]
        dryness = b1["totals"]["dryness"]["value"] + b2["totals"]["dryness"]["value"]  # type: ignore[operator]
        humidity = b1["totals"]["humidity"]["value"] + b2["totals"]["humidity"]["value"]  # type: ignore[operator]

        self.card_heat_c.set_value(heat)
        self.card_cold_c.set_value(cold)
        self.card_dry_c.set_value(dryness)
        self.card_hum_c.set_value(humidity)

        try:
            _metal_key, metal_ar, _metal_sim = identify_nature_affinity(n1 + n2, engine=self.engine)
            affinity_line = f"طبيعة مشابهة لـ: {metal_ar}"
        except Exception:
            affinity_line = ""
        for card in (self.card_heat_c, self.card_cold_c, self.card_dry_c, self.card_hum_c):
            card.set_affinity(affinity_line)

        self.radar_compat.set_values(
            {
                "heat": _units_to_minutes_value(heat),
                "cold": _units_to_minutes_value(cold),
                "dryness": _units_to_minutes_value(dryness),
                "humidity": _units_to_minutes_value(humidity),
            }
        )

        self.gauge.animate_to(comp.percent)

        self._set_report_text(
            reshape_text("تقرير التوافق")
            + "\n"
            + format_compatibility_report(comp)
            + "\n\n"
            + reshape_text("الإكسير الموازن")
            + "\n"
            + format_remedy_report(remedy)
        )

        # Remedy card: Equilibrium recommendation (alias/letters)
        words: list[str] = []
        try:
            for st in list(getattr(remedy, "steps")):
                w = str(getattr(st, "word", "")).strip()
                if w:
                    words.append(w)
        except Exception:
            words = []
        eq = " + ".join(words) if words else "(لا يوجد اقتراح)"
        self._set_remedy_text(reshape_text(eq))

        self._last_export = {
            "mode": "compatibility",
            "name1": n1,
            "name2": n2,
            "compatibility": comp,
            "remedy": remedy,
            "chart_minutes": {
                "heat": _units_to_minutes_value(heat),
                "cold": _units_to_minutes_value(cold),
                "dryness": _units_to_minutes_value(dryness),
                "humidity": _units_to_minutes_value(humidity),
            },
            "report_text": "\n".join(
                [
                    reshape_text("تقرير التوافق"),
                    format_compatibility_report(comp),
                    "",
                    reshape_text("الإكسير الموازن"),
                    format_remedy_report(remedy),
                ]
            ),
        }

    def _set_report_text(self, text: str) -> None:
        self.report_box.configure(state="normal")
        self.report_box.delete("1.0", "end")
        # Shape Arabic lines for proper RTL rendering in Tk.
        out_lines = []
        for line in text.splitlines():
            out_lines.append(reshape_text(line))
        self.report_box.insert("1.0", "\n".join(out_lines))
        self.report_box.configure(state="disabled")

    def _set_balance_text(self, text: str) -> None:
        self.balance_box.configure(state="normal")
        self.balance_box.delete("1.0", "end")
        out_lines = []
        for line in text.splitlines():
            out_lines.append(reshape_text(line))
        self.balance_box.insert("1.0", "\n".join(out_lines).strip())
        self.balance_box.configure(state="disabled")

    def _set_remedy_text(self, text: str) -> None:
        self.remedy_text.configure(state="normal")
        self.remedy_text.delete("1.0", "end")
        self.remedy_text.insert("1.0", reshape_text(text))
        self.remedy_text.configure(state="disabled")

    def _copy_remedy(self) -> None:
        try:
            text = self.remedy_text.get("1.0", "end").strip()
            if not text:
                return
            self.clipboard_clear()
            self.clipboard_append(text)
            self.status.configure(text=reshape_text("تم نسخ الإكسير الموازن."))
        except Exception as e:
            messagebox.showerror("Clipboard Error", str(e))

    def _export_pdf_dialog(self) -> None:
        try:
            if not self._last_export:
                raise ValueError("Run an analysis first (Balance or Compatibility).")
            path = filedialog.asksaveasfilename(
                title="Export PDF",
                defaultextension=".pdf",
                filetypes=[("PDF", "*.pdf")],
            )
            if not path:
                return
            self._export_pdf(path, self._last_export)
            messagebox.showinfo("Export PDF", f"Saved: {path}")
        except Exception as e:
            messagebox.showerror("PDF Export Error", str(e))

    def _export_pdf(self, path: str, payload: Dict[str, object]) -> None:
        canvas_mod, pagesizes, pdfmetrics, ttfonts = _try_import_pdf_stack()
        from reportlab.lib.colors import Color
        from reportlab.lib.utils import ImageReader

        page_w, page_h = pagesizes.A4
        margin = 42
        parchment = Color(0.97, 0.94, 0.89)
        ink = Color(0.22, 0.17, 0.14)
        gold = Color(0.72, 0.60, 0.33)

        c = canvas_mod.Canvas(path, pagesize=pagesizes.A4)
        c.setFillColor(parchment)
        c.rect(0, 0, page_w, page_h, stroke=0, fill=1)

        c.setStrokeColor(gold)
        c.setLineWidth(2)
        c.rect(margin - 10, margin - 10, page_w - 2 * (margin - 10), page_h - 2 * (margin - 10), stroke=1, fill=0)
        c.setStrokeColor(ink)
        c.setLineWidth(1)
        c.rect(margin - 4, margin - 4, page_w - 2 * (margin - 4), page_h - 2 * (margin - 4), stroke=1, fill=0)

        font_path = _find_arabic_font_path()
        base_font = "Helvetica"
        title_font = "Helvetica-Bold"
        if font_path:
            try:
                pdfmetrics.registerFont(ttfonts.TTFont("MawazinArabic", font_path))
                base_font = "MawazinArabic"
                title_font = "MawazinArabic"
            except Exception:
                pass

        def draw_rtl(text: str, *, x_right: float, y: float, size: int = 12) -> None:
            c.setFont(base_font, size)
            c.setFillColor(ink)
            c.drawRightString(x_right, y, _shape_arabic(text))

        def draw_title(text: str, *, x_center: float, y: float, size: int = 20) -> None:
            c.setFont(title_font, size)
            c.setFillColor(ink)
            c.drawCentredString(x_center, y, _shape_arabic(text))

        x_right = page_w - margin
        x_left = margin
        y = page_h - margin

        draw_title("ميزان جابر — تقرير", x_center=page_w / 2.0, y=y, size=22)
        y -= 28

        draw_rtl("مرجع المخطوط: القيم مستخرجة من جداول الصفحات ٤–٦ من كتاب الحاصل", x_right=x_right, y=y, size=11)
        y -= 20
        c.setStrokeColor(gold)
        c.line(x_left, y, x_right, y)
        y -= 18

        mode = str(payload.get("mode", ""))
        name1 = str(payload.get("name1", "")).strip()
        name2 = str(payload.get("name2", "")).strip()

        draw_rtl("الملف (Profile)", x_right=x_right, y=y, size=14)
        y -= 18

        def draw_profile(name: str, balance: Optional[dict]) -> None:
            nonlocal y
            if not name or not balance:
                return
            draw_rtl(f"الاسم: {name}", x_right=x_right, y=y, size=12)
            y -= 16

            totals = balance.get("totals", {})
            for k, ar_label in (
                ("heat", "الحرارة"),
                ("cold", "البرودة"),
                ("dryness", "اليبوسة"),
                ("humidity", "الرطوبة"),
            ):
                v = totals[k]["value"]
                draw_rtl(f"{ar_label}: {_format_sexagesimal_full(v)}", x_right=x_right, y=y, size=11)
                y -= 14
            y -= 6

        if mode == "balance":
            draw_profile(name1, payload.get("balance1") if isinstance(payload.get("balance1"), dict) else None)
            draw_profile(name2, payload.get("balance2") if isinstance(payload.get("balance2"), dict) else None)
        else:
            b1 = self.engine.total_balance(name1, detailed=True)
            b2 = self.engine.total_balance(name2, detailed=True)
            draw_profile(name1, b1)
            draw_profile(name2, b2)

        if y < 320:
            c.showPage()
            c.setFillColor(parchment)
            c.rect(0, 0, page_w, page_h, stroke=0, fill=1)
            c.setStrokeColor(gold)
            c.setLineWidth(2)
            c.rect(margin - 10, margin - 10, page_w - 2 * (margin - 10), page_h - 2 * (margin - 10), stroke=1, fill=0)
            c.setStrokeColor(ink)
            c.setLineWidth(1)
            c.rect(margin - 4, margin - 4, page_w - 2 * (margin - 4), page_h - 2 * (margin - 4), stroke=1, fill=0)
            x_right = page_w - margin
            x_left = margin
            y = page_h - margin

        draw_rtl("مخطط الطبائع (Radar)", x_right=x_right, y=y, size=14)
        y -= 10

        chart_minutes = payload.get("chart_minutes")
        if not isinstance(chart_minutes, dict):
            chart_minutes = {"heat": 0.0, "cold": 0.0, "dryness": 0.0, "humidity": 0.0}

        png = _make_radar_png(chart_minutes, title="مخطط الطبائع")
        img = ImageReader(io.BytesIO(png))
        img_w = 320
        img_h = 320
        c.drawImage(img, x_left, y - img_h - 8, width=img_w, height=img_h, mask="auto")
        y -= img_h + 22

        if mode == "compatibility":
            comp = payload.get("compatibility")
            remedy = payload.get("remedy")
            draw_rtl("التوافق والعلاج", x_right=x_right, y=y, size=14)
            y -= 18

            try:
                percent = float(getattr(comp, "percent"))
                desc = str(getattr(comp, "description"))
            except Exception:
                percent = 0.0
                desc = ""

            draw_rtl(f"نسبة التوافق: {percent:.2f}%", x_right=x_right, y=y, size=12)
            y -= 16
            if desc:
                draw_rtl(f"الوصف: {desc}", x_right=x_right, y=y, size=11)
                y -= 16

            words: list[str] = []
            try:
                steps = list(getattr(remedy, "steps"))
                for st in steps:
                    w = str(getattr(st, "word", "")).strip()
                    if w:
                        words.append(w)
            except Exception:
                words = []

            if words:
                draw_rtl("توصية الاتزان (Equilibrium Recommendation):", x_right=x_right, y=y, size=12)
                y -= 16
                draw_rtl(" + ".join(words), x_right=x_right, y=y, size=13)
                y -= 18

        c.save()


def main() -> int:
    app = MawazinApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
