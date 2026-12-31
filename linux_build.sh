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

# Build with a spec file that excludes host-coupled C++/GL/Wayland/DRI system libraries
# (bundling Ubuntu 22.04's libstdc++.so.6 causes GLIBCXX crashes with Mesa/LLVM/Wayland on Ubuntu/Pop!_OS 24.04+)
cat << 'SPEC_EOF' > /work/AstrologyChartGenerator_linux.spec
# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_all, collect_data_files

datas = []
binaries = []
hiddenimports = [
    "PyQt6.QtWebEngineWidgets",
    "themes",
    "chart_engine",
    "pdf_report",
]

if os.path.exists("astrology_icon.png"):
    datas.append(("astrology_icon.png", "."))

datas += collect_data_files("kerykeion")
datas += collect_data_files("certifi")

d, b, h = collect_all("timezonefinder")
datas += d
binaries += b
hiddenimports += h

for opt_pkg in ("libephemeris", "timezonefinder_data"):
    try:
        __import__(opt_pkg)
        d, b, h = collect_all(opt_pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

a = Analysis(
    ["AstroCharter.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

# Strip host-coupled core C++/GPU/Wayland/X11 system libraries so the executable
# cleanly uses the target Linux distribution's own compatible runtime & graphics stack.
EXCLUDE_PREFIXES = (
    "libstdc++.so",
    "libgcc_s.so",
    "libGL.so",
    "libGLX.so",
    "libGLdispatch.so",
    "libEGL.so",
    "libOpenGL.so",
    "libdrm.so",
    "libgbm.so",
    "libvulkan.so",
    "libwayland-",
    "libX11.so",
    "libX11-xcb.so",
    "libxcb.so",
    "libfontconfig.so",
    "libfreetype.so",
    "libasound.so",
    "libdbus-1.so",
    "libglib-2.0.so",
    "libgobject-2.0.so",
    "libgio-2.0.so",
)

def _keep_binary(entry):
    name = os.path.basename(entry[0])
    # Always keep Qt6's own libraries and plugins (and libxcb-cursor for distros without it)
    if name.startswith("libQt6") or "PyQt6" in entry[0] or name.startswith("libxcb-cursor"):
        return True
    return not any(name.startswith(pref) for pref in EXCLUDE_PREFIXES)

before_cnt = len(a.binaries)
a.binaries = [b for b in a.binaries if _keep_binary(b)]
print(f"Filtered host system libraries: {before_cnt} -> {len(a.binaries)} bundled binaries")

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AstrologyChartGenerator",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
)
SPEC_EOF

pyinstaller --noconfirm /work/AstrologyChartGenerator_linux.spec

chmod -R a+rwX /work/dist /work/build 2>/dev/null || true
[ -f /work/AstrologyChartGenerator_linux.spec ] && rm -f /work/AstrologyChartGenerator_linux.spec || true
