#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  binutils \
  python3.10 python3-pip python3-venv libpython3.10 \
  libegl1 libgl1 libgles2 \
  libnss3 libnspr4 \
  libatk1.0-0 libatk-bridge2.0-0 \
  libcups2 libdrm2 \
  libxkbcommon0 libxkbcommon-x11-0 \
  libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 \
  libasound2 libpango-1.0-0 libcairo2 \
  libx11-xcb1 libxcb1 libxcursor1 libxi6 libxtst6 libxss1 \
  libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 \
  libxcb-render-util0 libxcb-xinerama0 libxcb-xfixes0 libxcb-cursor0 \
  libwayland-client0 libwayland-cursor0 libwayland-egl1 \
  fonts-liberation fonts-dejavu-core libfontconfig1 x11-utils

python3.10 -m venv /opt/venv
. /opt/venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

python -c "import PyQt6.QtWebEngineWidgets, themes, chart_engine, pdf_report; print('OK: All app modules and Qt6 WebEngine import cleanly')"

EXTRA_FLAGS=()
if python -c "import libephemeris" 2>/dev/null; then
  EXTRA_FLAGS+=(--collect-all libephemeris)
fi
if python -c "import timezonefinder_data" 2>/dev/null; then
  EXTRA_FLAGS+=(--collect-data timezonefinder_data)
fi

if [ -f astrology_icon.png ]; then
  pyinstaller --noconfirm --onefile --windowed --name "AstrologyChartGenerator" \
    --add-data "astrology_icon.png:." \
    --hidden-import PyQt6.QtWebEngineWidgets \
    --hidden-import themes \
    --hidden-import chart_engine \
    --hidden-import pdf_report \
    --collect-data kerykeion \
    --collect-data certifi \
    --collect-all timezonefinder \
    "${EXTRA_FLAGS[@]}" \
    AstroCharter.py
else
  pyinstaller --noconfirm --onefile --windowed --name "AstrologyChartGenerator" \
    --hidden-import PyQt6.QtWebEngineWidgets \
    --hidden-import themes \
    --hidden-import chart_engine \
    --hidden-import pdf_report \
    --collect-data kerykeion \
    --collect-data certifi \
    --collect-all timezonefinder \
    "${EXTRA_FLAGS[@]}" \
    AstroCharter.py
fi

chmod -R a+rwX /work/dist /work/build 2>/dev/null || true
[ -f /work/AstrologyChartGenerator.spec ] && chmod a+rw /work/AstrologyChartGenerator.spec || true
