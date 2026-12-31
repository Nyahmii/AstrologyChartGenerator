"""Astrology Chart Generator - Desktop Application (PyQt5 + Kerykeion)."""

from __future__ import annotations

import base64
import json
import os
import re
import ssl
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import certifi
import traceback
from geopy.geocoders import Nominatim
from timezonefinder import TimezoneFinder

# Prevent Chromium sandbox and Mesa/Vulkan/GBM GPU crashes on modern Linux (Ubuntu 24.04+ / Pop!_OS / Wayland)
if sys.platform.startswith("linux"):
    os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
    _flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    for _flag in ("--no-sandbox", "--disable-gpu"):
        if _flag not in _flags:
            _flags = (_flags + " " + _flag).strip()
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = _flags

from PyQt6.QtCore import QDateTime, QMarginsF, Qt, QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QFont, QIcon, QPageLayout, QPageSize, QPixmap
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from chart_engine import (
    ChartBundle,
    build_chart_bundle,
    render_themed_standalone_svg,
)
from pdf_report import build_chart_report_html
from themes import CHART_THEMES, DEFAULT_THEME_ID, get_theme, list_themes


# --- Resource & SSL Setup (PyInstaller & macOS compatible) ---

def resource_path(relative_path: str) -> str:
    """Resolve resource path for both source runs and PyInstaller one-file bundles."""
    try:
        base_path = sys._MEIPASS  # type: ignore[attr-defined]
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)


def _ca_bundle() -> Optional[str]:
    try:
        pem = certifi.where()
        return pem if os.path.exists(pem) else None
    except Exception:
        return None


def _make_ssl_context() -> Optional[ssl.SSLContext]:
    pem = _ca_bundle()
    if pem:
        return ssl.create_default_context(cafile=pem)
    return None


_CA = _ca_bundle()
if _CA:
    os.environ.setdefault("SSL_CERT_FILE", _CA)
    os.environ.setdefault("REQUESTS_CA_BUNDLE", _CA)


MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

_GEOCODE_CACHE: Dict[str, Tuple[float, float, str]] = {}


def get_location_info(city: str, state: str, country: str) -> Tuple[float, float, str]:
    """Resolve (latitude, longitude, timezone) with in-memory caching."""
    location_query = f"{city}, {state}, {country}" if state else f"{city}, {country}"
    cache_key = location_query.strip().lower()
    if cache_key in _GEOCODE_CACHE:
        return _GEOCODE_CACHE[cache_key]

    geolocator = Nominatim(user_agent="astrology_chart_generator_app", ssl_context=_make_ssl_context())
    location = geolocator.geocode(location_query, timeout=15)
    if not location:
        raise ValueError(f"Location '{location_query}' was not found. Check spelling or include state/country.")

    latitude, longitude = float(location.latitude), float(location.longitude)
    tf = TimezoneFinder()
    tz_name = tf.timezone_at(lat=latitude, lng=longitude)
    if not tz_name:
        raise ValueError(f"Timezone could not be determined for '{location_query}'.")

    result = (latitude, longitude, tz_name)
    _GEOCODE_CACHE[cache_key] = result
    return result


def _safe_filename(text: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*]+', "_", text).strip()
    return cleaned or "AstrologyChart"


# --- Background Worker Thread ---

class ChartWorker(QThread):
    status = pyqtSignal(str)
    finished_bundle = pyqtSignal(object, str)
    failed = pyqtSignal(str)

    def __init__(
        self,
        chart_type: str,
        person1_raw: Dict[str, Any],
        person2_raw: Optional[Dict[str, Any]],
        theme_id: str,
        transit_dt: Optional[datetime] = None,
    ) -> None:
        super().__init__()
        self.chart_type = chart_type
        self.person1_raw = person1_raw
        self.person2_raw = person2_raw
        self.theme_id = theme_id
        self.transit_dt = transit_dt

    def _resolve_person(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        if raw.get("latitude") is not None and raw.get("longitude") is not None and raw.get("timezone"):
            return dict(raw)
        city, state, country = raw["city"], raw["state"], raw["country"]
        place_label = ", ".join(p for p in [city, state, country] if p)
        self.status.emit(f"Looking up coordinates for {place_label}...")
        lat, lng, tz_name = get_location_info(city, state, country)
        resolved = dict(raw)
        resolved["latitude"] = lat
        resolved["longitude"] = lng
        resolved["timezone"] = tz_name
        resolved["birthplace"] = place_label
        return resolved

    def run(self) -> None:
        try:
            p1 = self._resolve_person(self.person1_raw)
            p2 = self._resolve_person(self.person2_raw) if self.person2_raw else None
            self.status.emit(f"Calculating {self.chart_type.lower()} chart positions and aspects...")
            bundle = build_chart_bundle(
                chart_type=self.chart_type,
                person1=p1,
                person2=p2,
                transit_dt=self.transit_dt,
            )
            self.finished_bundle.emit(bundle, self.theme_id)
        except Exception as exc:
            self.failed.emit(str(exc))


# --- Custom Reusable UI Components ---

class ThemeCardButton(QPushButton):
    """Selectable visual swatch card for picking a chart color theme."""

    def __init__(self, theme: Dict[str, Any], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.theme_id = theme["id"]
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(56)
        self.setToolTip(f"{theme['name']}: {theme['tagline']}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(5)

        swatch_row = QHBoxLayout()
        swatch_row.setSpacing(4)
        for color in theme["swatches"]:
            dot = QFrame()
            dot.setFixedHeight(10)
            dot.setStyleSheet(
                f"background-color: {color}; border-radius: 4px; border: 1px solid rgba(49, 30, 66, 0.22);"
            )
            swatch_row.addWidget(dot, 1)
        layout.addLayout(swatch_row)

        short_names = {
            "midnight_gold": "Midnight & Gold",
            "pastel_magical": "Pastel Magical",
            "rose_parchment": "Rose Parchment",
            "botanical_sage": "Botanical Sage",
            "obsidian_silver": "Obsidian Silver",
            "classic_editorial": "Classic Editorial",
        }
        name_lbl = QLabel(short_names.get(theme["id"], theme["name"]))
        name_lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        name_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        name_lbl.setWordWrap(False)
        name_lbl.setStyleSheet("background: transparent; border: none; color: #311E42;")
        layout.addWidget(name_lbl)

        self.setStyleSheet("""
            ThemeCardButton {
                background-color: #FFFFFF;
                border: 1.5px solid #E8D9E4;
                border-radius: 10px;
                text-align: left;
            }
            ThemeCardButton:hover {
                background-color: #FDF5FA;
                border: 1.5px solid #D39BC0;
            }
            ThemeCardButton:checked {
                background-color: #FAF0F7;
                border: 2px solid #B84A84;
            }
        """)


class PersonFormWidget(QWidget):
    """Clean, labeled birth-details form for one person."""

    changed = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 2)
        layout.setSpacing(5)

        # Name
        layout.addWidget(self._field_label("NAME"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Luna")
        self.name_edit.textChanged.connect(self.changed.emit)
        layout.addWidget(self.name_edit)

        # Birth Date (Month, Day, Year)
        layout.addWidget(self._field_label("BIRTH DATE"))
        date_row = QHBoxLayout()
        date_row.setSpacing(6)

        self.month_combo = QComboBox()
        self.month_combo.addItems(MONTH_NAMES)
        self.month_combo.setCurrentIndex(4)  # May
        date_row.addWidget(self.month_combo, 5)

        self.day_spin = QSpinBox()
        self.day_spin.setRange(1, 31)
        self.day_spin.setValue(15)
        self.day_spin.setPrefix("Day ")
        date_row.addWidget(self.day_spin, 3)

        self.year_spin = QSpinBox()
        self.year_spin.setRange(1800, 2100)
        self.year_spin.setValue(1998)
        date_row.addWidget(self.year_spin, 3)

        layout.addLayout(date_row)

        # Birth Time (12-hour AM/PM)
        layout.addWidget(self._field_label("BIRTH TIME (12-HOUR)"))
        time_row = QHBoxLayout()
        time_row.setSpacing(6)

        self.hour_spin = QSpinBox()
        self.hour_spin.setRange(1, 12)
        self.hour_spin.setValue(12)
        self.hour_spin.setSuffix(" hr")
        time_row.addWidget(self.hour_spin, 3)

        self.minute_spin = QSpinBox()
        self.minute_spin.setRange(0, 59)
        self.minute_spin.setValue(0)
        self.minute_spin.setSuffix(" min")
        time_row.addWidget(self.minute_spin, 3)

        self.ampm_combo = QComboBox()
        self.ampm_combo.addItems(["AM", "PM"])
        self.ampm_combo.setCurrentText("PM")
        time_row.addWidget(self.ampm_combo, 2)

        layout.addLayout(time_row)

        hint = QLabel("Unsure of exact birth time? Use 12:00 PM for accurate planet signs.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #856B8A; font-size: 10px; background: transparent;")
        layout.addWidget(hint)

        # Location
        layout.addWidget(self._field_label("BIRTH LOCATION"))
        loc_grid = QGridLayout()
        loc_grid.setHorizontalSpacing(6)
        loc_grid.setVerticalSpacing(6)

        self.city_edit = QLineEdit()
        self.city_edit.setPlaceholderText("City (e.g. New York)")
        self.city_edit.textChanged.connect(self.changed.emit)
        loc_grid.addWidget(self.city_edit, 0, 0, 1, 2)

        self.state_edit = QLineEdit()
        self.state_edit.setPlaceholderText("State / Region (opt.)")
        loc_grid.addWidget(self.state_edit, 0, 2, 1, 1)

        self.country_edit = QLineEdit()
        self.country_edit.setPlaceholderText("Country (e.g. USA)")
        self.country_edit.textChanged.connect(self.changed.emit)
        loc_grid.addWidget(self.country_edit, 1, 0, 1, 3)

        layout.addLayout(loc_grid)

    @staticmethod
    def _field_label(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(
            "color: #7D5E84; font-size: 9.5px; font-weight: 700; "
            "letter-spacing: 0.6px; background: transparent; border: none;"
        )
        return lbl

    def is_populated(self) -> bool:
        return bool(self.name_edit.text().strip() and self.city_edit.text().strip() and self.country_edit.text().strip())

    def to_raw_dict(self, validate: bool = True) -> Dict[str, Any]:
        name = self.name_edit.text().strip()
        year = int(self.year_spin.value())
        month = int(self.month_combo.currentIndex()) + 1
        day = int(self.day_spin.value())
        hour_12 = int(self.hour_spin.value())
        minute = int(self.minute_spin.value())
        ampm = self.ampm_combo.currentText()
        city = self.city_edit.text().strip()
        state = self.state_edit.text().strip()
        country = self.country_edit.text().strip()

        if validate:
            if not name:
                raise ValueError("Please enter a name.")
            try:
                datetime(year, month, day)
            except ValueError:
                raise ValueError(f"{MONTH_NAMES[month - 1]} {day}, {year} is not a valid calendar date.")
            if not city or not country:
                raise ValueError("Please enter both City and Country.")

        if ampm == "AM":
            hour_24 = 0 if hour_12 == 12 else hour_12
        else:
            hour_24 = 12 if hour_12 == 12 else hour_12 + 12

        return {
            "name": name,
            "year": year,
            "month": month,
            "day": day,
            "hour": hour_24,
            "hour_12": hour_12,
            "minute": minute,
            "ampm": ampm,
            "city": city,
            "state": state,
            "country": country,
        }

    def load_dict(self, data: Dict[str, Any]) -> None:
        self.name_edit.setText(str(data.get("name", "")))
        self.year_spin.setValue(int(data.get("year", 1998)))
        month = max(1, min(12, int(data.get("month", 5))))
        self.month_combo.setCurrentIndex(month - 1)
        self.day_spin.setValue(max(1, min(31, int(data.get("day", 15)))))
        if "hour_12" in data and "ampm" in data:
            self.hour_spin.setValue(max(1, min(12, int(data["hour_12"]))))
            self.ampm_combo.setCurrentText(str(data["ampm"]))
        else:
            h24 = int(data.get("hour", 12))
            self.hour_spin.setValue(h24 % 12 or 12)
            self.ampm_combo.setCurrentText("AM" if h24 < 12 else "PM")
        self.minute_spin.setValue(max(0, min(59, int(data.get("minute", 0)))))
        self.city_edit.setText(str(data.get("city", "")))
        self.state_edit.setText(str(data.get("state", "")))
        self.country_edit.setText(str(data.get("country", "")))

    def clear(self) -> None:
        self.name_edit.clear()
        self.city_edit.clear()
        self.state_edit.clear()
        self.country_edit.clear()
        self.month_combo.setCurrentIndex(0)
        self.day_spin.setValue(1)
        self.year_spin.setValue(1998)
        self.hour_spin.setValue(12)
        self.minute_spin.setValue(0)
        self.ampm_combo.setCurrentText("PM")


# --- Main Application Window ---

class AstrologyChartGenerator(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Astrology Chart Generator")
        self.resize(1360, 860)
        self.setMinimumSize(980, 640)

        self.icon_path = resource_path("astrology_icon.png")
        if os.path.exists(self.icon_path):
            self.setWindowIcon(QIcon(self.icon_path))

        self.save_path = Path.cwd() / "generated_charts"
        self.profiles_path = Path.home() / ".astrology_chart_profiles.json"
        self.selected_theme_id = DEFAULT_THEME_ID
        self.tab_meta: Dict[QWidget, Dict[str, Any]] = {}
        self.theme_buttons: Dict[str, ThemeCardButton] = {}
        self.active_worker: Optional[ChartWorker] = None
        self._retired_workers: List[ChartWorker] = []
        self.profiles: Dict[str, Dict[str, Any]] = self._load_profiles()

        self._init_ui()
        self.setStyleSheet(self._get_app_stylesheet())
        self._select_theme(self.selected_theme_id, refresh_active_tab=False)
        self._refresh_profile_combo()
        self._refresh_recent_list()
        self._update_toolbar_state()

    # --- UI Construction ---

    def _init_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(14, 14, 14, 10)
        root.setSpacing(14)

        # Left Column: Brand Header (pinned top) + Scrollable Forms/Themes + Generate Actions (pinned bottom!)
        left_column = QWidget()
        left_column.setObjectName("TransparentPane")
        left_column.setMinimumWidth(365)
        left_column.setMaximumWidth(420)
        left_col_layout = QVBoxLayout(left_column)
        left_col_layout.setContentsMargins(0, 0, 0, 0)
        left_col_layout.setSpacing(10)

        left_col_layout.addWidget(self._build_brand_header())

        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        sidebar_widget = QWidget()
        sidebar_widget.setObjectName("TransparentPane")
        sidebar = QVBoxLayout(sidebar_widget)
        sidebar.setContentsMargins(0, 0, 6, 4)
        sidebar.setSpacing(10)

        sidebar.addWidget(self._build_person_card())
        sidebar.addWidget(self._build_theme_card())
        sidebar.addWidget(self._build_library_card())
        sidebar.addStretch(1)

        left_scroll.setWidget(sidebar_widget)
        left_col_layout.addWidget(left_scroll, 1)

        # Always-visible Generate Actions dock pinned at the bottom of the left sidebar
        left_col_layout.addWidget(self._build_actions_card())

        root.addWidget(left_column, 0)

        # Right Workspace Panel
        right_panel = QVBoxLayout()
        right_panel.setSpacing(10)

        right_panel.addWidget(self._build_workspace_toolbar())

        self.workspace_stack = QStackedWidget()
        self.workspace_stack.addWidget(self._build_welcome_view())

        self.tab_widget = QTabWidget()
        self.tab_widget.setTabsClosable(True)
        self.tab_widget.setMovable(True)
        self.tab_widget.setDocumentMode(True)
        self.tab_widget.setElideMode(Qt.TextElideMode.ElideNone)
        self.tab_widget.tabBar().setUsesScrollButtons(True)
        self.tab_widget.tabBar().setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        self.tab_widget.tabCloseRequested.connect(self._close_tab)
        self.tab_widget.currentChanged.connect(self._on_tab_changed)
        self.workspace_stack.addWidget(self.tab_widget)

        right_panel.addWidget(self.workspace_stack, 1)
        root.addLayout(right_panel, 1)

        # Status Bar
        status_bar = QStatusBar()
        self.setStatusBar(status_bar)
        status_bar.showMessage("Ready · Choose a color theme and enter birth details to generate a chart.")

    def _make_card(self) -> Tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        return card, layout

    def _build_brand_header(self) -> QWidget:
        wrap = QFrame()
        wrap.setObjectName("BrandHeader")
        row = QHBoxLayout(wrap)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(12)

        if os.path.exists(self.icon_path):
            icon_lbl = QLabel()
            pix = QPixmap(self.icon_path).scaled(
                44, 44, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            icon_lbl.setPixmap(pix)
            icon_lbl.setFixedSize(44, 44)
            icon_lbl.setStyleSheet("background: transparent; border: none;")
            row.addWidget(icon_lbl)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        title = QLabel("Astrology Chart Generator")
        title.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        title.setStyleSheet("color: #311E42; background: transparent;")
        subtitle = QLabel("Natal · Transit · Synastry · PDF Reports")
        subtitle.setStyleSheet("color: #7D5E84; font-size: 10.5px; background: transparent;")
        text_col.addWidget(title)
        text_col.addWidget(subtitle)
        row.addLayout(text_col, 1)
        return wrap

    def _build_person_card(self) -> QWidget:
        card, layout = self._make_card()

        header_row = QHBoxLayout()
        hdr = QLabel("Birth Details")
        hdr.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        hdr.setStyleSheet("color: #311E42; background: transparent;")
        header_row.addWidget(hdr)
        header_row.addStretch(1)

        self.p2_badge = QLabel("Person 2: Optional")
        self.p2_badge.setStyleSheet(
            "background: #F4ECF6; color: #7D5E84; border-radius: 9px; "
            "padding: 2px 8px; font-size: 9.5px; font-weight: 600;"
        )
        header_row.addWidget(self.p2_badge)
        layout.addLayout(header_row)

        # Saved Profiles Row
        prof_row = QHBoxLayout()
        prof_row.setSpacing(6)
        self.profile_combo = QComboBox()
        self.profile_combo.setToolTip("Load a saved birth profile into the currently selected person tab")
        self.profile_combo.activated.connect(self._on_profile_selected)
        prof_row.addWidget(self.profile_combo, 1)

        save_prof_btn = QPushButton("Save")
        save_prof_btn.setObjectName("MiniButton")
        save_prof_btn.setToolTip("Save current person details as a reusable profile")
        save_prof_btn.clicked.connect(self._save_current_profile)
        prof_row.addWidget(save_prof_btn)

        del_prof_btn = QPushButton("Remove")
        del_prof_btn.setObjectName("MiniButton")
        del_prof_btn.setToolTip("Delete selected saved profile")
        del_prof_btn.clicked.connect(self._delete_selected_profile)
        prof_row.addWidget(del_prof_btn)
        layout.addLayout(prof_row)

        # Person 1 / Person 2 Tabs
        self.person_tabs = QTabWidget()
        self.person_tabs.setObjectName("PersonTabs")
        self.main_person_form = PersonFormWidget()
        self.second_person_form = PersonFormWidget()
        self.second_person_form.changed.connect(self._update_person2_badge)

        self.person_tabs.addTab(self.main_person_form, "Main Person")
        self.person_tabs.addTab(self.second_person_form, "Second Person")
        layout.addWidget(self.person_tabs)

        # Utility row: Swap & Clear
        util_row = QHBoxLayout()
        util_row.setSpacing(6)
        swap_btn = QPushButton("Swap Person 1 && 2")
        swap_btn.setObjectName("MiniButton")
        swap_btn.clicked.connect(self._swap_persons)
        util_row.addWidget(swap_btn, 1)

        clear_btn = QPushButton("Clear Active Form")
        clear_btn.setObjectName("MiniButton")
        clear_btn.clicked.connect(self._clear_active_person)
        util_row.addWidget(clear_btn, 1)
        layout.addLayout(util_row)

        return card

    def _build_theme_card(self) -> QWidget:
        card, layout = self._make_card()

        hdr_row = QHBoxLayout()
        hdr = QLabel("Chart Color Theme")
        hdr.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        hdr.setStyleSheet("color: #311E42; background: transparent;")
        hdr_row.addWidget(hdr)
        hdr_row.addStretch(1)

        live_note = QLabel("Live preview")
        live_note.setStyleSheet("color: #8E6E96; font-size: 9.5px; background: transparent;")
        hdr_row.addWidget(live_note)
        layout.addLayout(hdr_row)

        grid = QGridLayout()
        grid.setHorizontalSpacing(7)
        grid.setVerticalSpacing(7)

        for idx, theme in enumerate(list_themes()):
            btn = ThemeCardButton(theme)
            btn.clicked.connect(lambda checked, tid=theme["id"]: self._select_theme(tid, refresh_active_tab=True))
            self.theme_buttons[theme["id"]] = btn
            grid.addWidget(btn, idx // 2, idx % 2)

        layout.addLayout(grid)
        return card

    def _build_actions_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("ActionsDock")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(7)

        hdr_row = QHBoxLayout()
        hdr = QLabel("Generate Charts")
        hdr.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        hdr.setStyleSheet("color: #311E42; background: transparent;")
        hdr_row.addWidget(hdr)
        hdr_row.addStretch(1)

        self.auto_pdf_check = QCheckBox("Auto-save PDF")
        self.auto_pdf_check.setChecked(True)
        self.auto_pdf_check.setStyleSheet("color: #5C4363; font-size: 10px; background: transparent;")
        hdr_row.addWidget(self.auto_pdf_check)
        layout.addLayout(hdr_row)

        grid = QGridLayout()
        grid.setSpacing(6)

        self.btn_natal_1 = self._action_button("Natal (Person 1)", "PrimaryButton", lambda: self._start_generation("Natal", 1))
        self.btn_transit_1 = self._action_button("Transit (Person 1)", "SecondaryButton", lambda: self._start_generation("Transit", 1))
        self.btn_natal_2 = self._action_button("Natal (Person 2)", "SoftButton", lambda: self._start_generation("Natal", 2))
        self.btn_transit_2 = self._action_button("Transit (Person 2)", "SoftButton", lambda: self._start_generation("Transit", 2))
        self.btn_synastry = self._action_button("Generate Synastry Chart (1 && 2)", "AccentButton", lambda: self._start_generation("Synastry", 0))

        grid.addWidget(self.btn_natal_1, 0, 0)
        grid.addWidget(self.btn_transit_1, 0, 1)
        grid.addWidget(self.btn_natal_2, 1, 0)
        grid.addWidget(self.btn_transit_2, 1, 1)
        grid.addWidget(self.btn_synastry, 2, 0, 1, 2)
        layout.addLayout(grid)

        # Optional custom transit date
        self.custom_transit_check = QCheckBox("Use custom date/time for Transit charts")
        self.custom_transit_check.setStyleSheet("color: #5C4363; font-size: 10px; background: transparent;")
        self.custom_transit_check.toggled.connect(self._toggle_transit_picker)
        layout.addWidget(self.custom_transit_check)

        self.transit_dt_edit = QDateTimeEdit(QDateTime.currentDateTimeUtc())
        self.transit_dt_edit.setDisplayFormat("yyyy-MM-dd  hh:mm AP 'UTC'")
        self.transit_dt_edit.setCalendarPopup(True)
        self.transit_dt_edit.setVisible(False)
        layout.addWidget(self.transit_dt_edit)

        return card

    def _build_library_card(self) -> QWidget:
        card, layout = self._make_card()

        hdr_row = QHBoxLayout()
        hdr = QLabel("Saved Charts")
        hdr.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        hdr.setStyleSheet("color: #311E42; background: transparent;")
        hdr_row.addWidget(hdr)
        hdr_row.addStretch(1)

        change_btn = QPushButton("Folder")
        change_btn.setObjectName("MiniButton")
        change_btn.clicked.connect(self._set_save_folder)
        hdr_row.addWidget(change_btn)

        open_btn = QPushButton("Open")
        open_btn.setObjectName("MiniButton")
        open_btn.clicked.connect(self._open_save_folder)
        hdr_row.addWidget(open_btn)
        layout.addLayout(hdr_row)

        self.save_folder_label = QLabel(f"Saving to: {self.save_path}")
        self.save_folder_label.setWordWrap(True)
        self.save_folder_label.setStyleSheet("color: #7D5E84; font-size: 10px; background: transparent;")
        layout.addWidget(self.save_folder_label)

        self.recent_list = QListWidget()
        self.recent_list.setMinimumHeight(115)
        self.recent_list.setMaximumHeight(175)
        self.recent_list.itemDoubleClicked.connect(self._open_recent_item)
        layout.addWidget(self.recent_list)

        return card

    def _build_workspace_toolbar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("ToolbarCard")
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(8)

        self.active_title_lbl = QLabel("Welcome")
        self.active_title_lbl.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.active_title_lbl.setStyleSheet("color: #311E42; background: transparent;")
        row.addWidget(self.active_title_lbl)

        self.active_theme_pill = QLabel("")
        self.active_theme_pill.setStyleSheet(
            "background: #F4EAF7; color: #5C3A6B; border-radius: 10px; "
            "padding: 3px 10px; font-size: 10px; font-weight: 700;"
        )
        row.addWidget(self.active_theme_pill)
        row.addStretch(1)

        self.btn_zoom_out = QPushButton("−")
        self.btn_zoom_out.setObjectName("ToolIconBtn")
        self.btn_zoom_out.setToolTip("Zoom out")
        self.btn_zoom_out.clicked.connect(lambda: self._adjust_zoom(-0.12))
        row.addWidget(self.btn_zoom_out)

        self.btn_zoom_reset = QPushButton("100%")
        self.btn_zoom_reset.setObjectName("MiniButton")
        self.btn_zoom_reset.setToolTip("Reset zoom to 100%")
        self.btn_zoom_reset.clicked.connect(self._reset_zoom)
        row.addWidget(self.btn_zoom_reset)

        self.btn_zoom_in = QPushButton("+")
        self.btn_zoom_in.setObjectName("ToolIconBtn")
        self.btn_zoom_in.setToolTip("Zoom in")
        self.btn_zoom_in.clicked.connect(lambda: self._adjust_zoom(0.12))
        row.addWidget(self.btn_zoom_in)

        self.btn_export_pdf = QPushButton("Export PDF")
        self.btn_export_pdf.setObjectName("PrimaryButton")
        self.btn_export_pdf.setToolTip("Save a high-resolution themed PDF with English cusps & aspect explanations")
        self.btn_export_pdf.clicked.connect(self._export_active_pdf)
        row.addWidget(self.btn_export_pdf)

        self.btn_open_folder_top = QPushButton("Open Folder")
        self.btn_open_folder_top.setObjectName("MiniButton")
        self.btn_open_folder_top.clicked.connect(self._open_save_folder)
        row.addWidget(self.btn_open_folder_top)

        return bar

    def _build_welcome_view(self) -> QWidget:
        view = QWebEngineView()
        icon_img = ""
        if os.path.exists(self.icon_path):
            try:
                b64 = base64.b64encode(Path(self.icon_path).read_bytes()).decode("ascii")
                icon_img = f"<img src='data:image/png;base64,{b64}' class='logo' alt='Astrology Chart Generator' />"
            except Exception:
                icon_img = ""

        theme_cards = []
        for t in list_themes():
            sw = "".join(f"<span class='sw' style='background:{c};'></span>" for c in t["swatches"])
            theme_cards.append(
                f"<div class='tcard'><div class='sw-row'>{sw}</div>"
                f"<div class='tname'>{t['name']}</div>"
                f"<div class='tdesc'>{t['tagline']}</div></div>"
            )

        html_doc = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  body {{
    margin: 0;
    padding: 36px 40px;
    background: linear-gradient(155deg, #FCF7FA 0%, #F4EFFA 100%);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    color: #311E42;
  }}
  .hero {{
    max-width: 780px;
    margin: 0 auto;
    text-align: center;
  }}
  .logo {{
    width: 84px;
    height: 84px;
    border-radius: 20px;
    box-shadow: 0 8px 24px rgba(78, 42, 92, 0.14);
    margin-bottom: 14px;
  }}
  h1 {{
    margin: 0 0 8px 0;
    font-size: 26px;
    font-weight: 700;
    color: #311E42;
  }}
  .sub {{
    margin: 0 auto 24px auto;
    max-width: 560px;
    color: #70557A;
    font-size: 13.5px;
    line-height: 1.55;
  }}
  .steps {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 14px;
    text-align: left;
    margin-bottom: 26px;
  }}
  .step {{
    background: #FFFFFF;
    border: 1px solid #E9DAE5;
    border-radius: 14px;
    padding: 15px 16px;
  }}
  .num {{
    display: inline-block;
    width: 22px;
    height: 22px;
    line-height: 22px;
    text-align: center;
    border-radius: 50%;
    background: #F6E2EE;
    color: #B84A84;
    font-weight: 700;
    font-size: 11px;
    margin-bottom: 8px;
  }}
  .step h3 {{
    margin: 0 0 4px 0;
    font-size: 13px;
    color: #311E42;
  }}
  .step p {{
    margin: 0;
    font-size: 11.5px;
    color: #6F5678;
    line-height: 1.45;
  }}
  .themes-title {{
    font-size: 12px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.7px;
    color: #82638C;
    margin-bottom: 12px;
  }}
  .tgrid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 10px;
    text-align: left;
  }}
  .tcard {{
    background: #FFFFFF;
    border: 1px solid #E9DAE5;
    border-radius: 12px;
    padding: 10px 12px;
  }}
  .sw-row {{
    display: flex;
    gap: 4px;
    margin-bottom: 7px;
  }}
  .sw {{
    flex: 1;
    height: 10px;
    border-radius: 4px;
    border: 1px solid rgba(0, 0, 0, 0.12);
  }}
  .tname {{
    font-weight: 700;
    font-size: 11.5px;
    margin-bottom: 2px;
  }}
  .tdesc {{
    font-size: 10.5px;
    color: #775D80;
    line-height: 1.35;
  }}
</style>
</head>
<body>
  <div class="hero">
    {icon_img}
    <h1>Create Beautiful, Plain-English Astrology Charts</h1>
    <p class="sub">
      Generate Natal, Transit, and Synastry charts with full English labels on every house cusp,
      the bottom-right aspect chart decoded into clear English, and one-click PDF export in six color themes.
    </p>
    <div class="steps">
      <div class="step">
        <div class="num">1</div>
        <h3>Enter Birth Details</h3>
        <p>Fill in Main Person on the left (and Second Person for Synastry). Save profiles to reuse them anytime.</p>
      </div>
      <div class="step">
        <div class="num">2</div>
        <h3>Pick a Color Theme</h3>
        <p>Choose Midnight Blue &amp; Gold, Pastel Magical Girl, or any of the six themes. You can even switch themes live after generating.</p>
      </div>
      <div class="step">
        <div class="num">3</div>
        <h3>Explore &amp; Export PDF</h3>
        <p>View both the printable PDF report and the enhanced SVG wheel. Every cusp names its zodiac sign, ruler, and planets inside.</p>
      </div>
    </div>
    <div class="themes-title">Included Chart Themes</div>
    <div class="tgrid">{''.join(theme_cards)}</div>
  </div>
</body>
</html>"""
        view.setHtml(html_doc)
        return view

    @staticmethod
    def _action_button(text: str, object_name: str, slot) -> QPushButton:
        btn = QPushButton(text)
        btn.setObjectName(object_name)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(slot)
        return btn

    # --- Theme Handling ---

    def _select_theme(self, theme_id: str, refresh_active_tab: bool = True) -> None:
        if theme_id not in CHART_THEMES:
            theme_id = DEFAULT_THEME_ID
        self.selected_theme_id = theme_id
        for tid, btn in self.theme_buttons.items():
            btn.setChecked(tid == theme_id)

        theme = get_theme(theme_id)
        self.active_theme_pill.setText(f"Theme: {theme['name']}")

        if refresh_active_tab and self.tab_widget.count() > 0:
            self._retheme_active_bundle(theme_id)

    def _retheme_active_bundle(self, theme_id: str) -> None:
        """Instantly re-render open tabs belonging to the currently active chart bundle."""
        current = self.tab_widget.currentWidget()
        meta = self.tab_meta.get(current)
        if not meta or not meta.get("bundle"):
            return

        bundle: ChartBundle = meta["bundle"]
        theme = get_theme(theme_id)
        self.statusBar().showMessage(f"Applying {theme['name']} theme...")

        for widget, m in list(self.tab_meta.items()):
            if m.get("bundle") is bundle and isinstance(widget, QWebEngineView):
                m["theme_id"] = theme_id
                if m["kind"] == "report":
                    report_html = build_chart_report_html(bundle, theme_id)
                    widget.setHtml(report_html)
                    m["html"] = report_html
                elif m["kind"] == "svg":
                    svg_text = render_themed_standalone_svg(bundle, theme_id)
                    widget.setHtml(self._wrap_svg_for_view(svg_text, theme["pdf"]["page_bg"]))
                    m["svg"] = svg_text

        self.statusBar().showMessage(f"Switched preview to {theme['name']}. Click Export PDF to save this themed PDF.")

    @staticmethod
    def _wrap_svg_for_view(svg_text: str, bg_color: str) -> str:
        return (
            f"<!DOCTYPE html><html><head><meta charset='UTF-8'><style>"
            f"html,body{{margin:0;padding:16px;background:{bg_color};display:flex;justify-content:center;align-items:flex-start;min-height:100vh;box-sizing:border-box;}}"
            f"svg{{max-width:100%;height:auto;display:block;}}"
            f"</style></head><body>{svg_text}</body></html>"
        )

    # --- Profiles & Form Utilities ---

    def _load_profiles(self) -> Dict[str, Dict[str, Any]]:
        try:
            if self.profiles_path.exists():
                data = json.loads(self.profiles_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {}

    def _persist_profiles(self) -> None:
        try:
            self.profiles_path.write_text(json.dumps(self.profiles, indent=2), encoding="utf-8")
        except Exception as exc:
            self.statusBar().showMessage(f"Could not save profiles: {exc}")

    def _refresh_profile_combo(self) -> None:
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        self.profile_combo.addItem("Load saved profile...")
        for name in sorted(self.profiles.keys(), key=str.lower):
            self.profile_combo.addItem(name)
        self.profile_combo.blockSignals(False)

    def _active_person_form(self) -> PersonFormWidget:
        return self.main_person_form if self.person_tabs.currentIndex() == 0 else self.second_person_form

    def _on_profile_selected(self, index: int) -> None:
        if index <= 0:
            return
        name = self.profile_combo.itemText(index)
        data = self.profiles.get(name)
        if data:
            self._active_person_form().load_dict(data)
            self._update_person2_badge()
            self.statusBar().showMessage(f"Loaded profile '{name}'.")

    def _save_current_profile(self) -> None:
        try:
            data = self._active_person_form().to_raw_dict(validate=True)
        except ValueError as exc:
            QMessageBox.warning(self, "Incomplete Profile", str(exc))
            return
        self.profiles[data["name"]] = data
        self._persist_profiles()
        self._refresh_profile_combo()
        idx = self.profile_combo.findText(data["name"])
        if idx >= 0:
            self.profile_combo.setCurrentIndex(idx)
        self.statusBar().showMessage(f"Saved profile '{data['name']}'.")

    def _delete_selected_profile(self) -> None:
        idx = self.profile_combo.currentIndex()
        if idx <= 0:
            QMessageBox.information(self, "Remove Profile", "Select a saved profile from the dropdown first.")
            return
        name = self.profile_combo.itemText(idx)
        if name in self.profiles:
            del self.profiles[name]
            self._persist_profiles()
            self._refresh_profile_combo()
            self.statusBar().showMessage(f"Removed profile '{name}'.")

    def _swap_persons(self) -> None:
        d1 = self.main_person_form.to_raw_dict(validate=False)
        d2 = self.second_person_form.to_raw_dict(validate=False)
        self.main_person_form.load_dict(d2)
        self.second_person_form.load_dict(d1)
        self._update_person2_badge()
        self.statusBar().showMessage("Swapped Main Person and Second Person.")

    def _clear_active_person(self) -> None:
        self._active_person_form().clear()
        self._update_person2_badge()

    def _update_person2_badge(self) -> None:
        if self.second_person_form.is_populated():
            self.p2_badge.setText("Person 2: Ready")
            self.p2_badge.setStyleSheet(
                "background: #E5F5EC; color: #2B6B46; border-radius: 9px; "
                "padding: 2px 8px; font-size: 9.5px; font-weight: 700;"
            )
        else:
            self.p2_badge.setText("Person 2: Optional")
            self.p2_badge.setStyleSheet(
                "background: #F4ECF6; color: #7D5E84; border-radius: 9px; "
                "padding: 2px 8px; font-size: 9.5px; font-weight: 600;"
            )

    def _toggle_transit_picker(self, checked: bool) -> None:
        self.transit_dt_edit.setVisible(checked)

    # --- Chart Generation & Saving ---

    def _set_generation_busy(self, busy: bool) -> None:
        for btn in (self.btn_natal_1, self.btn_transit_1, self.btn_natal_2, self.btn_transit_2, self.btn_synastry):
            btn.setEnabled(not busy)

    def _start_generation(self, chart_type: str, person_slot: int) -> None:
        if self.active_worker and self.active_worker.isRunning():
            return

        try:
            if chart_type == "Synastry":
                p1 = self.main_person_form.to_raw_dict(validate=True)
                p2 = self.second_person_form.to_raw_dict(validate=True)
            elif person_slot == 1:
                p1 = self.main_person_form.to_raw_dict(validate=True)
                p2 = None
            else:
                p1 = self.second_person_form.to_raw_dict(validate=True)
                p2 = None
        except ValueError as exc:
            QMessageBox.warning(self, "Check Birth Details", str(exc))
            return

        transit_dt: Optional[datetime] = None
        if chart_type == "Transit" and self.custom_transit_check.isChecked():
            qdt = self.transit_dt_edit.dateTime().toPyDateTime()
            transit_dt = qdt.replace(tzinfo=timezone.utc)

        self._set_generation_busy(True)
        self.statusBar().showMessage("Starting chart calculation...")

        worker = ChartWorker(
            chart_type=chart_type,
            person1_raw=p1,
            person2_raw=p2,
            theme_id=self.selected_theme_id,
            transit_dt=transit_dt,
        )
        worker.status.connect(self.statusBar().showMessage)
        worker.finished_bundle.connect(self._on_chart_ready)
        worker.failed.connect(self._on_chart_failed)
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        self.active_worker = worker
        worker.start()

    def _cleanup_worker(self, worker: ChartWorker) -> None:
        if self.active_worker is worker:
            self.active_worker = None
        if worker in self._retired_workers:
            self._retired_workers.remove(worker)
        worker.deleteLater()

    def closeEvent(self, event) -> None:
        if self.active_worker and self.active_worker.isRunning():
            self.active_worker.wait(3000)
        super().closeEvent(event)

    def _on_chart_failed(self, error_msg: str) -> None:
        self._set_generation_busy(False)
        self.statusBar().showMessage("Chart generation failed.")
        QMessageBox.warning(self, "Chart Generation Error", error_msg)

    def _on_chart_ready(self, bundle: ChartBundle, theme_id: str) -> None:
        self._set_generation_busy(False)
        theme = get_theme(theme_id)
        output_dir = Path(self.save_path)
        output_dir.mkdir(parents=True, exist_ok=True)

        theme_tag = _safe_filename(theme["name"])
        base_name = _safe_filename(f"{bundle.file_stem} ({theme_tag})")
        svg_path = output_dir / f"{base_name}.svg"
        html_path = output_dir / f"{base_name} - Report.html"
        pdf_path = output_dir / f"{base_name}.pdf"

        themed_svg = render_themed_standalone_svg(bundle, theme_id)
        report_html = build_chart_report_html(bundle, theme_id)

        try:
            svg_path.write_text(themed_svg, encoding="utf-8")
            html_path.write_text(report_html, encoding="utf-8")
        except Exception as exc:
            QMessageBox.critical(self, "File Save Error", f"Could not write output files: {exc}")
            return

        # Open interactive Report / PDF Preview tab + Enhanced SVG tab
        report_view = self._open_report_tab(bundle, report_html, theme_id, html_path, pdf_path)
        self._open_svg_tab(bundle, themed_svg, theme_id, svg_path)
        self.tab_widget.setCurrentWidget(report_view)
        self.workspace_stack.setCurrentWidget(self.tab_widget)

        if self.auto_pdf_check.isChecked():
            self._schedule_pdf_print(report_view, pdf_path, notify_dialog=False)
        else:
            self._refresh_recent_list()
            self.statusBar().showMessage(f"Saved SVG & HTML report to {output_dir}")

        self._update_toolbar_state()

    def _open_report_tab(
        self,
        bundle: ChartBundle,
        report_html: str,
        theme_id: str,
        html_path: Path,
        pdf_path: Path,
    ) -> QWebEngineView:
        view = QWebEngineView()
        view.setHtml(report_html)
        tab_title = f"Report · {bundle.person1_name} ({bundle.chart_type})"
        self.tab_meta[view] = {
            "bundle": bundle,
            "kind": "report",
            "theme_id": theme_id,
            "html": report_html,
            "html_path": html_path,
            "pdf_path": pdf_path,
            "title": bundle.title,
        }
        idx = self.tab_widget.addTab(view, tab_title)
        self.tab_widget.setTabToolTip(idx, f"{bundle.title} (Printable Report & PDF Preview)")
        return view

    def _open_svg_tab(
        self,
        bundle: ChartBundle,
        themed_svg: str,
        theme_id: str,
        svg_path: Path,
    ) -> QWebEngineView:
        theme = get_theme(theme_id)
        view = QWebEngineView()
        view.setHtml(self._wrap_svg_for_view(themed_svg, theme["pdf"]["page_bg"]))
        tab_title = f"Wheel SVG · {bundle.person1_name} ({bundle.chart_type})"
        self.tab_meta[view] = {
            "bundle": bundle,
            "kind": "svg",
            "theme_id": theme_id,
            "svg": themed_svg,
            "svg_path": svg_path,
            "title": f"{bundle.title} (Vector SVG)",
        }
        idx = self.tab_widget.addTab(view, tab_title)
        self.tab_widget.setTabToolTip(idx, str(svg_path))
        return view

    # --- PDF Export via QtWebEngine ---

    @staticmethod
    def _pdf_page_layout() -> QPageLayout:
        return QPageLayout(
            QPageSize(QPageSize.PageSizeId.Letter),
            QPageLayout.Orientation.Portrait,
            QMarginsF(0, 0, 0, 0),
            QPageLayout.Unit.Point,
        )

    def _schedule_pdf_print(self, view: QWebEngineView, pdf_path: Path, notify_dialog: bool = False) -> None:
        """Wait for QWebEngineView load completion, then print crisp vector PDF."""
        state = {"done": False}

        def _do_print(ok: bool) -> None:
            if state["done"]:
                return
            state["done"] = True
            try:
                view.loadFinished.disconnect(_do_print)
            except Exception:
                pass
            if not ok:
                self.statusBar().showMessage("Could not render page for PDF export.")
                return
            self._print_view_to_pdf(view, pdf_path, notify_dialog=notify_dialog)

        view.loadFinished.connect(_do_print)

    def _print_view_to_pdf(self, view: QWebEngineView, pdf_path: Path, notify_dialog: bool = False) -> None:
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        page = view.page()

        def _on_printed(out_path: str, success: bool) -> None:
            try:
                page.pdfPrintingFinished.disconnect(_on_printed)
            except Exception:
                pass
            if success:
                self._refresh_recent_list()
                self.statusBar().showMessage(f"Saved PDF: {out_path}")
                if notify_dialog:
                    QMessageBox.information(self, "PDF Exported", f"Your chart PDF was saved to:\n{out_path}")
            else:
                self.statusBar().showMessage("PDF export failed.")
                if notify_dialog:
                    QMessageBox.warning(self, "PDF Export Failed", "Unable to write the PDF file.")

        page.pdfPrintingFinished.connect(_on_printed)
        page.printToPdf(str(pdf_path), self._pdf_page_layout())

    def _export_active_pdf(self) -> None:
        current = self.tab_widget.currentWidget()
        if not isinstance(current, QWebEngineView):
            return
        meta = self.tab_meta.get(current, {})
        bundle: Optional[ChartBundle] = meta.get("bundle")
        theme_id = meta.get("theme_id", self.selected_theme_id)
        theme = get_theme(theme_id)

        # If user is currently on the SVG tab, find or create a temporary report view to print the full PDF report
        target_view = current
        if meta.get("kind") == "svg" and bundle is not None:
            for w, m in self.tab_meta.items():
                if m.get("bundle") is bundle and m.get("kind") == "report" and isinstance(w, QWebEngineView):
                    target_view = w
                    break

        default_name = (
            _safe_filename(f"{bundle.file_stem} ({theme['name']}).pdf")
            if bundle else "AstrologyChart.pdf"
        )
        default_full = str(Path(self.save_path) / default_name)
        chosen, _ = QFileDialog.getSaveFileName(self, "Export Chart Report as PDF", default_full, "PDF Files (*.pdf)")
        if not chosen:
            return
        if not chosen.lower().endswith(".pdf"):
            chosen += ".pdf"

        self.statusBar().showMessage("Exporting PDF...")
        self._print_view_to_pdf(target_view, Path(chosen), notify_dialog=True)

    # --- Tabs, Zoom & Recent Files ---

    def _close_tab(self, index: int) -> None:
        widget = self.tab_widget.widget(index)
        if widget in self.tab_meta:
            del self.tab_meta[widget]
        self.tab_widget.removeTab(index)
        widget.deleteLater()
        if self.tab_widget.count() == 0:
            self.workspace_stack.setCurrentIndex(0)
        self._update_toolbar_state()

    def _on_tab_changed(self, _index: int) -> None:
        self._update_toolbar_state()

    def _update_toolbar_state(self) -> None:
        has_tab = self.tab_widget.count() > 0
        self.btn_export_pdf.setEnabled(has_tab)
        self.btn_zoom_in.setEnabled(has_tab)
        self.btn_zoom_out.setEnabled(has_tab)
        self.btn_zoom_reset.setEnabled(has_tab)

        if not has_tab:
            self.active_title_lbl.setText("Welcome")
            theme = get_theme(self.selected_theme_id)
            self.active_theme_pill.setText(f"Theme: {theme['name']}")
            self.btn_zoom_reset.setText("100%")
            return

        current = self.tab_widget.currentWidget()
        meta = self.tab_meta.get(current, {})
        self.active_title_lbl.setText(meta.get("title", self.tab_widget.tabText(self.tab_widget.currentIndex())))
        theme = get_theme(meta.get("theme_id", self.selected_theme_id))
        self.active_theme_pill.setText(f"Theme: {theme['name']}")
        if isinstance(current, QWebEngineView):
            self.btn_zoom_reset.setText(f"{int(round(current.zoomFactor() * 100))}%")

    def _adjust_zoom(self, delta: float) -> None:
        current = self.tab_widget.currentWidget()
        if isinstance(current, QWebEngineView):
            zf = max(0.5, min(2.5, current.zoomFactor() + delta))
            current.setZoomFactor(zf)
            self.btn_zoom_reset.setText(f"{int(round(zf * 100))}%")

    def _reset_zoom(self) -> None:
        current = self.tab_widget.currentWidget()
        if isinstance(current, QWebEngineView):
            current.setZoomFactor(1.0)
            self.btn_zoom_reset.setText("100%")

    def _set_save_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Save Folder", str(self.save_path))
        if folder:
            self.save_path = Path(folder)
            self.save_folder_label.setText(f"Saving to: {self.save_path}")
            self._refresh_recent_list()
            self.statusBar().showMessage(f"Save folder changed to {self.save_path}")

    def _open_save_folder(self) -> None:
        try:
            self.save_path.mkdir(parents=True, exist_ok=True)
            target = str(self.save_path.resolve())
            self._open_path_in_os(target)
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Could not open folder: {exc}")

    @staticmethod
    def _open_path_in_os(path_str: str) -> None:
        if sys.platform == "win32":
            os.startfile(path_str)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.run(["open", path_str], check=True)
        else:
            subprocess.run(["xdg-open", path_str], check=True)

    def _refresh_recent_list(self) -> None:
        self.recent_list.clear()
        folder = Path(self.save_path)
        if not folder.exists():
            return
        candidates: List[Path] = []
        for pattern in ("*.pdf", "*.svg", "*.html"):
            candidates.extend(folder.glob(pattern))
        candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        for path in candidates[:25]:
            ext = path.suffix.upper().lstrip(".")
            item = QListWidgetItem(f"[{ext}]  {path.name}")
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            self.recent_list.addItem(item)

    def _open_recent_item(self, item: QListWidgetItem) -> None:
        path = Path(item.data(Qt.ItemDataRole.UserRole))
        if not path.exists():
            self._refresh_recent_list()
            return
        if path.suffix.lower() == ".pdf":
            try:
                self._open_path_in_os(str(path.resolve()))
                self.statusBar().showMessage(f"Opened PDF: {path.name}")
            except Exception as exc:
                QMessageBox.warning(self, "Open PDF", f"Could not launch system PDF viewer: {exc}")
            return

        # Open SVG or HTML inside a workspace tab
        for idx in range(self.tab_widget.count()):
            w = self.tab_widget.widget(idx)
            if self.tab_meta.get(w, {}).get("file_path") == path:
                self.tab_widget.setCurrentIndex(idx)
                return

        view = QWebEngineView()
        view.setUrl(QUrl.fromLocalFile(str(path.resolve())))
        self.tab_meta[view] = {"file_path": path, "title": path.stem, "kind": "file", "theme_id": self.selected_theme_id}
        idx = self.tab_widget.addTab(view, path.name)
        self.tab_widget.setCurrentIndex(idx)
        self.workspace_stack.setCurrentWidget(self.tab_widget)
        self._update_toolbar_state()

    # --- Application Stylesheet ---

    @staticmethod
    def _get_app_stylesheet() -> str:
        return """
        QMainWindow, QWidget {
            background-color: #FAF4F7;
            color: #311E42;
            font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
            font-size: 11.5px;
        }
        QWidget#TransparentPane {
            background: transparent;
            border: none;
        }
        QFrame#BrandHeader {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FFF5F8, stop:1 #EFEAF9);
            border: 1px solid #E8D7E4;
            border-radius: 14px;
        }
        QFrame#Card, QFrame#ToolbarCard {
            background-color: #FFFFFF;
            border: 1px solid #EAE0E8;
            border-radius: 14px;
        }
        QFrame#ActionsDock {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFFFF, stop:1 #FDF6FA);
            border: 1.5px solid #DEC8DA;
            border-radius: 14px;
        }
        QLineEdit, QSpinBox, QComboBox, QDateTimeEdit {
            background-color: #FCF9FB;
            border: 1px solid #DECEDB;
            border-radius: 8px;
            padding: 5px 8px;
            color: #2E1D3D;
            selection-background-color: #E7B7D3;
        }
        QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QDateTimeEdit:focus {
            background-color: #FFFFFF;
            border: 1.5px solid #B84A84;
        }
        QComboBox::drop-down {
            border: none;
            width: 20px;
        }
        QTabWidget#PersonTabs::pane {
            border: none;
            background: transparent;
        }
        QTabWidget#PersonTabs QTabBar::tab {
            background: #F4ECF4;
            color: #6B5074;
            border: 1px solid #E4D4E2;
            border-radius: 8px;
            padding: 5px 14px;
            margin-right: 6px;
            font-weight: 600;
        }
        QTabWidget#PersonTabs QTabBar::tab:selected {
            background: #3D2459;
            color: #FFFFFF;
            border-color: #3D2459;
        }
        QTabWidget::pane {
            border: 1px solid #EAE0E8;
            border-radius: 12px;
            background: #FFFFFF;
        }
        QTabBar::tab {
            background: #F2E8F1;
            color: #5E4368;
            padding: 7px 16px;
            border: 1px solid #E4D4E2;
            border-bottom: none;
            border-top-left-radius: 9px;
            border-top-right-radius: 9px;
            margin-right: 4px;
        }
        QTabBar::tab:selected {
            background: #FFFFFF;
            color: #311E42;
            border-color: #DECEDB;
        }
        QTabBar::tab:hover:!selected {
            background: #F9EFF7;
        }
        QPushButton#PrimaryButton {
            background: #B84A84;
            background-color: #B84A84;
            color: #FFFFFF;
            border: 1px solid #9E3A6F;
            border-radius: 9px;
            padding: 8px 12px;
            font-weight: 700;
        }
        QPushButton#PrimaryButton:hover {
            background: #A03B70;
            background-color: #A03B70;
            border: 1px solid #8A2F5F;
        }
        QPushButton#PrimaryButton:disabled {
            background: #DFB5CB;
            background-color: #DFB5CB;
            border: 1px solid #D4A4BE;
            color: #FFFFFF;
        }
        QPushButton#SecondaryButton {
            background: #4D3F7A;
            background-color: #4D3F7A;
            color: #FFFFFF;
            border: 1px solid #3D3163;
            border-radius: 9px;
            padding: 8px 12px;
            font-weight: 700;
        }
        QPushButton#SecondaryButton:hover {
            background: #3D3163;
            background-color: #3D3163;
            border: 1px solid #2E244D;
        }
        QPushButton#SecondaryButton:disabled {
            background: #B9B2CF;
            background-color: #B9B2CF;
            border: 1px solid #AAA2C4;
            color: #FFFFFF;
        }
        QPushButton#AccentButton {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #B84A84, stop:1 #5A458C);
            color: #FFFFFF;
            border: 1px solid #6E3E85;
            border-radius: 10px;
            padding: 9px 14px;
            font-weight: 700;
        }
        QPushButton#AccentButton:hover {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #A13B71, stop:1 #4A3876);
            border: 1px solid #572F6B;
        }
        QPushButton#AccentButton:disabled {
            background: #C9B0C7;
            border: 1px solid #BBA0B9;
            color: #FFFFFF;
        }
        QPushButton#SoftButton {
            background-color: #F4EAF6;
            color: #462A59;
            border: 1px solid #DFCEE4;
            border-radius: 9px;
            padding: 8px 10px;
            font-weight: 600;
        }
        QPushButton#SoftButton:hover {
            background-color: #EBDCF0;
        }
        QPushButton#MiniButton {
            background-color: #F7F1F6;
            color: #4D3359;
            border: 1px solid #E3D3E1;
            border-radius: 7px;
            padding: 4px 10px;
            font-size: 10.5px;
            font-weight: 600;
        }
        QPushButton#MiniButton:hover {
            background-color: #EFE3EE;
        }
        QPushButton#ToolIconBtn {
            background-color: #F7F1F6;
            color: #4D3359;
            border: 1px solid #E3D3E1;
            border-radius: 7px;
            padding: 4px 9px;
            font-size: 13px;
            font-weight: 700;
        }
        QPushButton#ToolIconBtn:hover {
            background-color: #EFE3EE;
        }
        QListWidget {
            background-color: #FCF9FB;
            border: 1px solid #E8DAE5;
            border-radius: 9px;
            padding: 4px;
            color: #362247;
            font-size: 10.5px;
        }
        QListWidget::item {
            padding: 5px 6px;
            border-radius: 6px;
        }
        QListWidget::item:selected {
            background-color: #F5E0EE;
            color: #311E42;
        }
        QStatusBar {
            background-color: #FFFFFF;
            border-top: 1px solid #EAE0E8;
            color: #6E5378;
            font-size: 10.5px;
        }
        QScrollBar:vertical {
            background: transparent;
            width: 8px;
            margin: 2px;
        }
        QScrollBar::handle:vertical {
            background: #D8C6D6;
            border-radius: 4px;
            min-height: 24px;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0px;
        }
        """


def _log_unhandled_exception(exc_type, exc_value, exc_tb) -> None:
    try:
        log_file = Path.home() / ".astrology_chart_crash.log"
        with log_file.open("a", encoding="utf-8") as fh:
            fh.write(f"\n--- {datetime.now().isoformat()} ---\n")
            traceback.print_exception(exc_type, exc_value, exc_tb, file=fh)
    except Exception:
        pass
    sys.__excepthook__(exc_type, exc_value, exc_tb)


def main() -> None:
    sys.excepthook = _log_unhandled_exception
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setPalette(app.style().standardPalette())
    window = AstrologyChartGenerator()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
