# 🌟 Astrology Chart Generator 🌙✨

A modern desktop application for generating customizable astrology charts (**Natal**, **Transit**, and **Synastry**) with plain-English house cusp labels, decoded aspect charts, six curated color themes (including **Midnight Blue & Gold** and **Pastel Magical Girl**), and one-click vector PDF export. Built with Python, PyQt6, and Kerykeion.

![Python](https://img.shields.io/badge/Python-3.10-blue)
![Platform](https://img.shields.io/badge/Platform-Linux%20%7C%20macOS%20%7C%20Windows-lightgrey)
![Build](https://github.com/Nyahmii/AstrologyChartGenerator/actions/workflows/build.yml/badge.svg)

---

## 🖼️ Screenshots

### Redesigned Desktop Experience (Midnight Blue & Gold Theme)
![Astrology Chart Generator - Midnight Blue & Gold Chart View](docs/images/app-midnight-gold.png)

### Welcome Screen & 6 Built-In Chart Color Themes
![Astrology Chart Generator - Welcome Screen](docs/images/app-welcome.png)

### Printable Vector PDF Reports (English House Cusps & Decoded Bottom-Right Aspect Chart)
<table>
  <tr>
    <th>Midnight Blue &amp; Gold PDF Report</th>
    <th>Pastel Magical Girl PDF Report</th>
  </tr>
  <tr>
    <td><img src="docs/images/pdf-midnight-gold.png" alt="Midnight Blue & Gold PDF Report" width="460" /></td>
    <td><img src="docs/images/pdf-pastel-magical.png" alt="Pastel Magical Girl PDF Report" width="460" /></td>
  </tr>
</table>

### Enhanced Standalone Vector SVG (Synastry with English Cusps & Aspect Key)
![Enhanced Synastry SVG in Midnight Blue & Gold](docs/images/svg-synastry-midnight-gold.png)

---

## ✨ Features

- 🪐 **Natal Charts:** the exact sky at the moment of birth
- 🌍 **Transit Charts:** today's sky (or any custom date/time) overlaid on a natal chart
- 💞 **Synastry Charts:** a compatibility wheel between two people
- 🎨 **6 Curated Chart Themes (with Instant Live Switching):**
  - **Midnight Blue & Gold:** deep starry navy background with luminous antique gold linework
  - **Pastel Magical Girl:** the signature dreamy blush pink, lavender, and sky blue palette
  - **Rose Quartz & Parchment:** warm vintage cream with dusty rose, wine plum, and antique gold
  - **Botanical Sage & Clay:** warm linen with forest sage, terracotta clay, and golden ochre
  - **Obsidian & Silver Starlight:** velvet night charcoal with crisp moonlit silver and violet
  - **Classic Editorial:** crisp white archival paper with traditional ink and element tones
- 📄 **Printable Vector PDF Reports & Enhanced SVGs:**
  - Every **House Cusp** lists its zodiac sign in English (not just the symbol), its ruling planet, its life-area meaning, and every planet or point placed inside that house
  - The **Bottom-Right Aspect Chart** is decoded into plain English with a color-coded aspect key, exact orbs, and clear explanations of every planetary angle
- 👤 **Saved Birth Profiles:** save and reload people with one click, swap Person 1 & 2, and choose dates with Month/Day/Year controls and 12-hour AM/PM time entry
- ⚡ **Responsive UI:** background geocoding and chart calculation with live status updates and zoom controls
- 📁 **Saved Charts Library:** double-click any recent PDF, SVG, or HTML report to open it
- 🌐 **Swiss Ephemeris Precision:** astronomical accuracy via Kerykeion (with automatic offline fallback if ephemeris downloads are unavailable)

---

## 📦 Download Pre-Built Executables (Windows, macOS, Linux)

Head to the **[Releases page](https://github.com/Nyahmii/AstrologyChartGenerator/releases)** to download ready-to-run executables built automatically via GitHub Actions:

| OS | File | Notes |
|---|---|---|
| Windows | `AstrologyChartGenerator-Windows.exe` | Double-click to run |
| macOS | `AstrologyChartGenerator-macOS` | Right-click → Open the first time (Gatekeeper) |
| Linux | `AstrologyChartGenerator-Linux` | `chmod +x AstrologyChartGenerator-Linux && ./AstrologyChartGenerator-Linux` |

---

## 🚀 Quick Start (run from source)

### Requirements
- Python 3.10 to 3.12 (3.10 recommended)
- Internet connection for city geocoding (OpenStreetMap Nominatim)

### Install & Run
```bash
git clone https://github.com/Nyahmii/AstrologyChartGenerator.git
cd AstrologyChartGenerator
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
python AstroCharter.py
```

## 🛠️ Build Your Own Executable

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name "AstrologyChartGenerator" \
  --add-data "astrology_icon.png:." \
  --hidden-import PyQt6.QtWebEngineWidgets \
  --hidden-import themes --hidden-import chart_engine --hidden-import pdf_report \
  --collect-data kerykeion --collect-data certifi --collect-all timezonefinder \
  AstroCharter.py
```
*(On Windows use `--add-data "astrology_icon.png;."` with a semicolon.)*

**Or let GitHub Actions build all 3 platforms automatically:** push a version tag (`git tag v1.1.0 && git push origin v1.1.0`) and GitHub Actions compiles Windows, macOS, and Linux executables and publishes them to a Release.

---

## 🧭 Using the App

1. Fill in **Main Person** in the Birth Details card (and optionally click **Save** to store a reusable profile).
2. Switch to the **Second Person** tab when creating a Synastry chart (or a Natal/Transit chart for a second person).
3. Pick any of the **6 Chart Color Themes** (you can also switch themes live after generating).
4. Click **Natal**, **Transit**, or **Generate Synastry Chart**.
5. Two tabs open automatically: the full **Printable Report / PDF Preview** and the **Enhanced Vector Wheel (SVG)**.
6. Charts save automatically to your folder as `.pdf`, `.svg`, and `- Report.html` (or click **Export PDF** in the top toolbar anytime).

## 🧱 Project Structure

```
AstroCharter.py               # PyQt6 desktop application & UX
themes.py                     # 6 curated SVG + PDF color themes
chart_engine.py               # Astrological extraction & English SVG annotation
pdf_report.py                 # Printable themed HTML & PDF report generator
docs/images/                  # README preview screenshots
requirements.txt              # Pinned dependencies
astrology_icon.png            # Window & brand icon
.github/workflows/build.yml   # Cross-platform CI/CD pipeline (Win/Mac/Linux)
```

## 🙏 Credits & Technologies

- [Kerykeion](https://github.com/g-battaglia/kerykeion): astrological calculations & SVG chart engine
- [PyQt6 / QtWebEngine](https://www.riverbankcomputing.com/software/pyqt/): desktop GUI, live SVG/HTML rendering, and native vector PDF export
- [geopy](https://github.com/geopy/geopy) + [timezonefinder](https://github.com/jannikmi/timezonefinder): geocoding & timezone resolution

## 🐞 Troubleshooting

- **macOS blocks the app:** Right-click → Open → Open (it is unsigned, so Gatekeeper prompts once).
- **Linux won't open on double-click:** Modern Linux file managers (like Pop!_OS COSMIC Files and GNOME Files) block double-clicking raw executables for safety. Run it from your terminal with `chmod +x AstrologyChartGenerator-Linux && ./AstrologyChartGenerator-Linux` (or right-click → Run as a Program if your file manager offers it).
- **Chart looks dark/blank in an older SVG viewer:** Regenerate it, since the app inlines all theme colors directly into the SVG.
- **Geocoding error:** Check your internet connection; city lookup requires network access.

---

Made with 💕 and starlight by **Nyahmii**
