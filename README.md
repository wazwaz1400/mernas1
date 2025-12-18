# mernas1
ميزان جابر بن حيان

## MawazinEngine (Level 1)

Run a quick example:

```bash
python3 mawazin_engine.py
```

Or use it from Python:

```python
from mawazin_engine import MawazinEngine

engine = MawazinEngine()
result = engine.total_balance("ميزان")
print(engine.format_report("ميزان"))

analysis = engine.analyze_substance("ميزان")
print(analysis["balanced"], analysis["mode"])
```

## Compatibility Analyzer

Run the demo ("أحمد" vs "نبيل"):

```bash
python3 compatibility_analyzer.py
```

## GUI (CustomTkinter)

Launch the desktop app:

```bash
python3 mawazin_gui.py
```

Notes:
- The GUI is built with `customtkinter` and updates charts live as you type.

### Linux install (recommended)

Some Linux distros prevent system-wide `pip install` (PEP 668). Use a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 mawazin_gui.py
```

## Export to PDF (GUI)

The GUI includes a **"تصدير PDF"** button that exports a manuscript-style report (Arabic RTL + embedded radar chart).

Install dependencies:

```bash
python3 -m pip install -r requirements.txt
```

Arabic font (recommended):

- The exporter will try to find an Arabic-capable TTF on Linux (Amiri / Noto Naskh Arabic / DejaVu Sans).
- You can force a specific font path with:

```bash
export MAWAZIN_ARABIC_FONT=/path/to/your/arabic-font.ttf
```
