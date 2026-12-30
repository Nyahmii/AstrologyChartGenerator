"""Astrological calculation, structured chart data extraction, and SVG enhancement."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from kerykeion import AstrologicalSubject, KerykeionChartSVG

from themes import apply_theme_to_svg_text, get_theme


ZODIAC_SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
]

SIGN_ID_MAP = {
    "Ari": "Aries", "Tau": "Taurus", "Gem": "Gemini", "Can": "Cancer",
    "Leo": "Leo", "Vir": "Virgo", "Lib": "Libra", "Sco": "Scorpio",
    "Sag": "Sagittarius", "Cap": "Capricorn", "Aqu": "Aquarius", "Pis": "Pisces",
}

SIGN_GLYPHS = {
    "Aries": "♈", "Taurus": "♉", "Gemini": "♊", "Cancer": "♋",
    "Leo": "♌", "Virgo": "♍", "Libra": "♎", "Scorpio": "♏",
    "Sagittarius": "♐", "Capricorn": "♑", "Aquarius": "♒", "Pisces": "♓",
}

SIGN_RULERS = {
    "Aries": "Mars",
    "Taurus": "Venus",
    "Gemini": "Mercury",
    "Cancer": "Moon",
    "Leo": "Sun",
    "Virgo": "Mercury",
    "Libra": "Venus",
    "Scorpio": "Pluto / Mars",
    "Sagittarius": "Jupiter",
    "Capricorn": "Saturn",
    "Aquarius": "Uranus / Saturn",
    "Pisces": "Neptune / Jupiter",
}

SIGN_INFO = {
    "Aries": {
        "element": "Fire", "keywords": "bold, direct, pioneering",
        "blurb": "Courageous, spontaneous, and full of spark. Acts first and learns by doing.",
    },
    "Taurus": {
        "element": "Earth", "keywords": "steady, sensual, grounded",
        "blurb": "Patient, reliable, and drawn to beauty, comfort, and things that last.",
    },
    "Gemini": {
        "element": "Air", "keywords": "curious, witty, adaptable",
        "blurb": "Quick-minded, expressive, and endlessly curious about ideas and connections.",
    },
    "Cancer": {
        "element": "Water", "keywords": "nurturing, intuitive, protective",
        "blurb": "Deeply feeling, loyal, and tuned into home, memory, and emotional safety.",
    },
    "Leo": {
        "element": "Fire", "keywords": "warm, creative, radiant",
        "blurb": "Big-hearted, expressive, and most alive when creating and celebrating others.",
    },
    "Virgo": {
        "element": "Earth", "keywords": "precise, thoughtful, devoted",
        "blurb": "Detail-oriented, analytical, and happiest when making life smoother and kinder.",
    },
    "Libra": {
        "element": "Air", "keywords": "harmonious, fair, relational",
        "blurb": "Diplomatic, aesthetic, and drawn to balance, beauty, and meaningful partnership.",
    },
    "Scorpio": {
        "element": "Water", "keywords": "intense, magnetic, transformative",
        "blurb": "Deep, honest, and unafraid of emotional truth, loyalty, and personal rebirth.",
    },
    "Sagittarius": {
        "element": "Fire", "keywords": "adventurous, candid, philosophical",
        "blurb": "Freedom-loving, optimistic, and always reaching for broader horizons and meaning.",
    },
    "Capricorn": {
        "element": "Earth", "keywords": "ambitious, steady, wise",
        "blurb": "Strategic, resilient, and committed to building lasting mastery over time.",
    },
    "Aquarius": {
        "element": "Air", "keywords": "inventive, independent, visionary",
        "blurb": "Original, forward-thinking, and motivated by community, ideals, and freedom.",
    },
    "Pisces": {
        "element": "Water", "keywords": "dreamy, compassionate, artistic",
        "blurb": "Gentle, imaginative, and deeply empathetic, bridging intuition and creativity.",
    },
}

HOUSE_NAMES_ORDER = [
    "first_house", "second_house", "third_house", "fourth_house",
    "fifth_house", "sixth_house", "seventh_house", "eighth_house",
    "ninth_house", "tenth_house", "eleventh_house", "twelfth_house",
]

HOUSE_TITLE_TO_NUM = {
    "First_House": 1, "Second_House": 2, "Third_House": 3, "Fourth_House": 4,
    "Fifth_House": 5, "Sixth_House": 6, "Seventh_House": 7, "Eighth_House": 8,
    "Ninth_House": 9, "Tenth_House": 10, "Eleventh_House": 11, "Twelfth_House": 12,
}

HOUSE_ANGLE_TAGS = {
    1: "Ascendant (Rising)",
    4: "Imum Coeli (IC)",
    7: "Descendant (DSC)",
    10: "Midheaven (MC)",
}

HOUSE_MEANINGS = {
    1: "Self, appearance, first impressions",
    2: "Money, values, personal resources",
    3: "Communication, learning, siblings",
    4: "Home, family, emotional roots",
    5: "Creativity, romance, joy & play",
    6: "Daily routines, work, wellbeing",
    7: "Partnerships, marriage, close bonds",
    8: "Shared resources, depth, transformation",
    9: "Travel, higher learning, beliefs",
    10: "Career, reputation, public calling",
    11: "Friendships, community, future hopes",
    12: "Rest, dreams, the subconscious",
}

PLANET_DISPLAY_NAMES = {
    "Sun": "Sun",
    "Moon": "Moon",
    "Mercury": "Mercury",
    "Venus": "Venus",
    "Mars": "Mars",
    "Jupiter": "Jupiter",
    "Saturn": "Saturn",
    "Uranus": "Uranus",
    "Neptune": "Neptune",
    "Pluto": "Pluto",
    "Chiron": "Chiron",
    "Mean_Lilith": "Black Moon Lilith",
    "Mean_Node": "North Node",
    "True_Node": "True North Node",
    "Mean_South_Node": "South Node",
    "True_South_Node": "True South Node",
    "Ascendant": "Ascendant (Rising)",
    "Medium_Coeli": "Midheaven (MC)",
    "Descendant": "Descendant (DSC)",
    "Imum_Coeli": "Imum Coeli (IC)",
}

PLANET_GLYPHS = {
    "Sun": "☉",
    "Moon": "☽",
    "Mercury": "☿",
    "Venus": "♀",
    "Mars": "♂",
    "Jupiter": "♃",
    "Saturn": "♄",
    "Uranus": "♅",
    "Neptune": "♆",
    "Pluto": "♇",
    "Chiron": "⚷",
    "Mean_Lilith": "⚸",
    "Mean_Node": "☊",
    "True_Node": "☊",
    "Mean_South_Node": "☋",
    "True_South_Node": "☋",
    "Ascendant": "ASC",
    "Medium_Coeli": "MC",
    "Descendant": "DSC",
    "Imum_Coeli": "IC",
}

PLANET_SHORT_MEANINGS = {
    "Sun": "core identity & vitality",
    "Moon": "emotions & inner needs",
    "Mercury": "mind & communication",
    "Venus": "love, beauty & values",
    "Mars": "drive, passion & action",
    "Jupiter": "growth, luck & vision",
    "Saturn": "discipline & life lessons",
    "Uranus": "originality & breakthroughs",
    "Neptune": "dreams, art & intuition",
    "Pluto": "depth, power & rebirth",
    "Chiron": "healing & tender wisdom",
    "Mean_Lilith": "untamed instinct & independence",
    "Mean_Node": "growth direction & destiny",
    "True_Node": "growth direction & destiny",
    "Mean_South_Node": "familiar habits & past comfort",
    "True_South_Node": "familiar habits & past comfort",
    "Ascendant": "outer style & first impression",
    "Medium_Coeli": "career path & public role",
    "Descendant": "what you seek in partners",
    "Imum_Coeli": "private roots & inner foundation",
}

ASPECT_META: Dict[str, Dict[str, str]] = {
    "conjunction": {
        "symbol": "☌",
        "label": "Conjunction",
        "angle": "0°",
        "nature": "Fusion",
        "verb": "merges with",
        "css_var": "--kerykeion-chart-color-conjunction",
        "summary": "Blends and amplifies both energies together as one unified focus.",
    },
    "sextile": {
        "symbol": "⚹",
        "label": "Sextile",
        "angle": "60°",
        "nature": "Opportunity",
        "verb": "supports",
        "css_var": "--kerykeion-chart-color-sextile",
        "summary": "Gentle, encouraging harmony that rewards small intentional steps.",
    },
    "square": {
        "symbol": "□",
        "label": "Square",
        "angle": "90°",
        "nature": "Dynamic Tension",
        "verb": "challenges",
        "css_var": "--kerykeion-chart-color-square",
        "summary": "Creative friction that pushes for action, growth, and turning points.",
    },
    "trine": {
        "symbol": "△",
        "label": "Trine",
        "angle": "120°",
        "nature": "Natural Flow",
        "verb": "flows effortlessly with",
        "css_var": "--kerykeion-chart-color-trine",
        "summary": "Easy, natural harmony where talents and understanding come smoothly.",
    },
    "opposition": {
        "symbol": "☍",
        "label": "Opposition",
        "angle": "180°",
        "nature": "Polarity & Balance",
        "verb": "stands opposite",
        "css_var": "--kerykeion-chart-color-opposition",
        "summary": "A tug-of-war across the wheel that invites awareness and balance.",
    },
    "quintile": {
        "symbol": "Q",
        "label": "Quintile",
        "angle": "72°",
        "nature": "Creative Spark",
        "verb": "sparks creativity with",
        "css_var": "--kerykeion-chart-color-quintile",
        "summary": "A subtle artistic or inventive talent linking these two points.",
    },
    "semi-sextile": {
        "symbol": "⚺",
        "label": "Semi-sextile",
        "angle": "30°",
        "nature": "Subtle Nudge",
        "verb": "gently nudges",
        "css_var": "--kerykeion-chart-color-semi-sextile",
        "summary": "A quiet adjustment between neighboring signs with different styles.",
    },
    "semi-square": {
        "symbol": "∠",
        "label": "Semi-square",
        "angle": "45°",
        "nature": "Minor Friction",
        "verb": "creates mild friction with",
        "css_var": "--kerykeion-chart-color-semi-square",
        "summary": "A small internal itch that prompts useful refinements.",
    },
    "sesquiquadrate": {
        "symbol": "⚼",
        "label": "Sesquiquadrate",
        "angle": "135°",
        "nature": "Restless Push",
        "verb": "agitates",
        "css_var": "--kerykeion-chart-color-sesquiquadrate",
        "summary": "Subtle pressure to adjust expectations and keep moving forward.",
    },
    "biquintile": {
        "symbol": "bQ",
        "label": "Biquintile",
        "angle": "144°",
        "nature": "Artistic Gift",
        "verb": "weaves creative flair with",
        "css_var": "--kerykeion-chart-color-biquintile",
        "summary": "An inventive connection that shows up in original problem-solving.",
    },
    "quincunx": {
        "symbol": "⚻",
        "label": "Quincunx",
        "angle": "150°",
        "nature": "Recalibration",
        "verb": "asks for adjustment with",
        "css_var": "--kerykeion-chart-color-quincunx",
        "summary": "Two very different energies that require flexibility to work in tandem.",
    },
}

FULL_ACTIVE_POINTS = [
    "Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn",
    "Uranus", "Neptune", "Pluto", "Mean_Node", "Chiron",
    "Ascendant", "Medium_Coeli", "Mean_Lilith", "Mean_South_Node",
]

OFFLINE_FALLBACK_POINTS = [
    "Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn",
    "Uranus", "Neptune", "Pluto", "Mean_Node",
    "Ascendant", "Medium_Coeli", "Mean_South_Node",
]

ORDERED_SUBJECT_POINTS = [
    ("sun", "Sun"),
    ("moon", "Moon"),
    ("mercury", "Mercury"),
    ("venus", "Venus"),
    ("mars", "Mars"),
    ("jupiter", "Jupiter"),
    ("saturn", "Saturn"),
    ("uranus", "Uranus"),
    ("neptune", "Neptune"),
    ("pluto", "Pluto"),
    ("chiron", "Chiron"),
    ("mean_lilith", "Mean_Lilith"),
    ("mean_node", "Mean_Node"),
    ("mean_south_node", "Mean_South_Node"),
    ("ascendant", "Ascendant"),
    ("medium_coeli", "Medium_Coeli"),
]


@dataclass
class ChartBundle:
    chart_type: str
    title: str
    file_stem: str
    person1_name: str
    person1_birthplace: str
    person1_datetime_str: str
    person1_coords_str: str
    person2_name: Optional[str] = None
    person2_birthplace: Optional[str] = None
    person2_datetime_str: Optional[str] = None
    house_system: str = "Placidus"
    zodiac_type: str = "Tropical"
    lunar_phase_name: str = ""
    lunar_phase_day: Optional[int] = None
    lunar_phase_emoji: str = ""
    elements: Dict[str, int] = field(default_factory=dict)
    planets_1: List[Dict[str, Any]] = field(default_factory=list)
    planets_2: List[Dict[str, Any]] = field(default_factory=list)
    cusps: List[Dict[str, Any]] = field(default_factory=list)
    cusps_2: List[Dict[str, Any]] = field(default_factory=list)
    aspects: List[Dict[str, Any]] = field(default_factory=list)
    raw_full_svg: str = ""
    raw_wheel_svg: str = ""
    offline_notice: str = ""


def _fmt_deg(position: float) -> str:
    d = float(position) % 30.0
    deg = int(d)
    total_sec = int(round((d - deg) * 3600))
    minutes = total_sec // 60
    if minutes >= 60:
        deg += 1
        minutes = 0
    return f"{deg}°{minutes:02d}'"


def _full_sign(sign_code: Optional[str]) -> str:
    if not sign_code:
        return "Unknown"
    s = str(sign_code).strip()
    if s in SIGN_ID_MAP:
        return SIGN_ID_MAP[s]
    if s.title() in ZODIAC_SIGNS:
        return s.title()
    return s


def _fmt_coords(lat: float, lng: float) -> str:
    ns = "N" if lat >= 0 else "S"
    ew = "E" if lng >= 0 else "W"
    return f"{abs(lat):.2f}° {ns}, {abs(lng):.2f}° {ew}"


def _fmt_12h_datetime(year: int, month: int, day: int, hour: int, minute: int, tz_str: str) -> str:
    dt = datetime(year, month, day, hour, minute)
    month_name = dt.strftime("%b")
    h12 = hour % 12 or 12
    ampm = "AM" if hour < 12 else "PM"
    return f"{month_name} {day}, {year} at {h12}:{minute:02d} {ampm} ({tz_str})"


def _create_subject(
    name: str,
    year: int,
    month: int,
    day: int,
    hour: int,
    minute: int,
    lng: float,
    lat: float,
    tz_str: str,
    city: str,
    allow_fallback: bool = True,
) -> Tuple[AstrologicalSubject, bool]:
    """Create a Kerykeion AstrologicalSubject, falling back cleanly if offline Chiron fetch fails."""
    try:
        subj = AstrologicalSubject(
            name=name,
            year=year,
            month=month,
            day=day,
            hour=hour,
            minute=minute,
            lng=lng,
            lat=lat,
            tz_str=tz_str,
            city=city,
            online=False,
        )
        return subj, False
    except Exception:
        if not allow_fallback:
            raise
        subj = AstrologicalSubject(
            name=name,
            year=year,
            month=month,
            day=day,
            hour=hour,
            minute=minute,
            lng=lng,
            lat=lat,
            tz_str=tz_str,
            city=city,
            online=False,
            disable_chiron_and_lilith=True,
        )
        return subj, True


def _extract_planets(subject: AstrologicalSubject) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for attr_name, key in ORDERED_SUBJECT_POINTS:
        pt = getattr(subject, attr_name, None)
        if pt is None:
            continue
        sign_full = _full_sign(getattr(pt, "sign", None))
        pos = getattr(pt, "position", 0.0) or 0.0
        house_raw = getattr(pt, "house", None)
        house_num = HOUSE_TITLE_TO_NUM.get(str(house_raw), None) if house_raw else None
        if key == "Ascendant" and house_num is None:
            house_num = 1
        elif key == "Medium_Coeli" and house_num is None:
            house_num = 10
        retro = bool(getattr(pt, "retrograde", False))
        rows.append({
            "key": key,
            "name": PLANET_DISPLAY_NAMES.get(key, key.replace("_", " ")),
            "glyph": PLANET_GLYPHS.get(key, "•"),
            "sign": sign_full,
            "sign_glyph": SIGN_GLYPHS.get(sign_full, ""),
            "degree_str": _fmt_deg(pos),
            "house_num": house_num,
            "house_label": f"House {house_num}" if house_num else "",
            "retrograde": retro,
            "meaning": PLANET_SHORT_MEANINGS.get(key, ""),
        })
    return rows


def _extract_cusps(subject: AstrologicalSubject, planets: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    planets_by_house: Dict[int, List[str]] = {i: [] for i in range(1, 13)}
    for p in planets:
        # Exclude axis angles themselves from "planets inside house" so they don't duplicate the cusp title
        if p["key"] in ("Ascendant", "Medium_Coeli", "Descendant", "Imum_Coeli"):
            continue
        h = p.get("house_num")
        if h in planets_by_house:
            label = f"{p['glyph']} {p['name']}"
            if p.get("retrograde"):
                label += " (Rx)"
            planets_by_house[h].append(label)

    cusps: List[Dict[str, Any]] = []
    for idx, attr_name in enumerate(HOUSE_NAMES_ORDER, start=1):
        hobj = getattr(subject, attr_name, None)
        sign_full = _full_sign(getattr(hobj, "sign", None)) if hobj else "Unknown"
        pos = getattr(hobj, "position", 0.0) if hobj else 0.0
        cusps.append({
            "num": idx,
            "angle_tag": HOUSE_ANGLE_TAGS.get(idx, ""),
            "sign": sign_full,
            "sign_glyph": SIGN_GLYPHS.get(sign_full, ""),
            "degree_str": _fmt_deg(pos),
            "ruler": SIGN_RULERS.get(sign_full, ""),
            "meaning": HOUSE_MEANINGS.get(idx, ""),
            "planets_in_house": planets_by_house[idx],
        })
    return cusps


def _build_aspect_sentence(
    chart_type: str,
    p1_owner: str,
    p1_key: str,
    p2_owner: str,
    p2_key: str,
    aspect_key: str,
) -> str:
    meta = ASPECT_META.get(aspect_key, {})
    verb = meta.get("verb", f"connects by {aspect_key} with")
    n1 = PLANET_DISPLAY_NAMES.get(p1_key, p1_key.replace("_", " "))
    n2 = PLANET_DISPLAY_NAMES.get(p2_key, p2_key.replace("_", " "))
    m1 = PLANET_SHORT_MEANINGS.get(p1_key, "")
    m2 = PLANET_SHORT_MEANINGS.get(p2_key, "")
    d1 = f"{n1} ({m1})" if m1 else n1
    d2 = f"{n2} ({m2})" if m2 else n2
    if chart_type == "Natal":
        return f"Your {d1} {verb} your {d2}."
    if chart_type == "Transit":
        return f"Transiting {d1} {verb} {p2_owner}'s natal {d2}."
    return f"{p1_owner}'s {d1} {verb} {p2_owner}'s {d2}."


def _extract_aspects(
    chart: KerykeionChartSVG,
    chart_type: str,
    planets_1: List[Dict[str, Any]],
    planets_2: List[Dict[str, Any]],
    person1_name: str,
) -> List[Dict[str, Any]]:
    sign_lookup_1 = {p["key"]: p["sign"] for p in planets_1}
    sign_lookup_2 = {p["key"]: p["sign"] for p in planets_2}

    raw_aspects = getattr(chart, "aspects_list", None) or []
    items: List[Dict[str, Any]] = []
    for a in raw_aspects:
        p1_key = str(getattr(a, "p1_name", ""))
        p2_key = str(getattr(a, "p2_name", ""))
        p1_owner = str(getattr(a, "p1_owner", person1_name))
        p2_owner = str(getattr(a, "p2_owner", person1_name))
        aspect_key = str(getattr(a, "aspect", "")).lower().strip()
        orb = abs(float(getattr(a, "orbit", 0.0) or 0.0))

        meta = ASPECT_META.get(
            aspect_key,
            {
                "symbol": "•",
                "label": aspect_key.title(),
                "angle": f"{getattr(a, 'aspect_degrees', '')}°",
                "nature": "Aspect",
                "verb": f"connects by {aspect_key} with",
                "css_var": "--kerykeion-chart-color-paper-0",
                "summary": "A notable angular link between these two placements.",
            },
        )

        p1_sign = sign_lookup_1.get(p1_key) if p1_owner == person1_name else sign_lookup_2.get(p1_key, "")
        p2_sign = sign_lookup_1.get(p2_key) if p2_owner == person1_name else sign_lookup_2.get(p2_key, "")

        if orb < 1.0:
            orb_note = "Exact"
        elif orb < 3.0:
            orb_note = "Strong"
        else:
            orb_note = "Wide"

        items.append({
            "p1_owner": p1_owner,
            "p1_key": p1_key,
            "p1_name": PLANET_DISPLAY_NAMES.get(p1_key, p1_key.replace("_", " ")),
            "p1_glyph": PLANET_GLYPHS.get(p1_key, "•"),
            "p1_sign": p1_sign or "",
            "p2_owner": p2_owner,
            "p2_key": p2_key,
            "p2_name": PLANET_DISPLAY_NAMES.get(p2_key, p2_key.replace("_", " ")),
            "p2_glyph": PLANET_GLYPHS.get(p2_key, "•"),
            "p2_sign": p2_sign or "",
            "aspect_key": aspect_key,
            "aspect_label": meta["label"],
            "aspect_symbol": meta["symbol"],
            "aspect_angle": meta["angle"],
            "aspect_nature": meta["nature"],
            "aspect_css_var": meta["css_var"],
            "aspect_summary": meta["summary"],
            "orb": orb,
            "orb_str": f"{orb:.1f}°",
            "orb_note": orb_note,
            "sentence": _build_aspect_sentence(chart_type, p1_owner, p1_key, p2_owner, p2_key, aspect_key),
        })

    items.sort(key=lambda x: x["orb"])
    return items


def build_chart_bundle(
    chart_type: str,
    person1: Dict[str, Any],
    person2: Optional[Dict[str, Any]] = None,
    transit_dt: Optional[datetime] = None,
) -> ChartBundle:
    """Compute a Natal, Transit, or Synastry chart and return all structured data + raw SVGs."""
    s1, fb1 = _create_subject(
        name=person1["name"],
        year=person1["year"],
        month=person1["month"],
        day=person1["day"],
        hour=person1["hour"],
        minute=person1["minute"],
        lng=person1["longitude"],
        lat=person1["latitude"],
        tz_str=person1["timezone"],
        city=person1["birthplace"],
    )

    s2: Optional[AstrologicalSubject] = None
    fb2 = False
    p2_name: Optional[str] = None
    p2_place: Optional[str] = None
    p2_dt_str: Optional[str] = None

    if chart_type == "Synastry":
        if not person2:
            raise ValueError("Second person details are required for a Synastry chart.")
        s2, fb2 = _create_subject(
            name=person2["name"],
            year=person2["year"],
            month=person2["month"],
            day=person2["day"],
            hour=person2["hour"],
            minute=person2["minute"],
            lng=person2["longitude"],
            lat=person2["latitude"],
            tz_str=person2["timezone"],
            city=person2["birthplace"],
        )
        p2_name = person2["name"]
        p2_place = person2["birthplace"]
        p2_dt_str = _fmt_12h_datetime(
            person2["year"], person2["month"], person2["day"],
            person2["hour"], person2["minute"], person2["timezone"],
        )
        title = f"{person1['name']} & {person2['name']} · Synastry Chart"
        file_stem = f"{person1['name']} and {person2['name']} - Synastry Chart"

    elif chart_type == "Transit":
        now = transit_dt or datetime.now(timezone.utc)
        s2, fb2 = _create_subject(
            name="Transit Sky",
            year=now.year,
            month=now.month,
            day=now.day,
            hour=now.hour,
            minute=now.minute,
            lng=0.0,
            lat=0.0,
            tz_str="UTC",
            city="Current Sky (UTC)",
        )
        p2_name = "Transit Sky"
        p2_place = "Current Sky (UTC)"
        p2_dt_str = _fmt_12h_datetime(now.year, now.month, now.day, now.hour, now.minute, "UTC")
        title = f"{person1['name']} · Transit Chart"
        file_stem = f"{person1['name']} - Transit Chart"
    else:
        title = f"{person1['name']} · Natal Chart"
        file_stem = f"{person1['name']} - Natal Chart"

    used_fallback = fb1 or fb2
    active_pts = OFFLINE_FALLBACK_POINTS if used_fallback else FULL_ACTIVE_POINTS

    chart = KerykeionChartSVG(
        s1,
        chart_type=chart_type,
        second_obj=s2,
        active_points=active_pts,
    )

    raw_full_svg = chart.makeTemplate(minify=False, remove_css_variables=False)
    raw_wheel_svg = chart.makeWheelOnlyTemplate(minify=False, remove_css_variables=False)

    planets_1 = _extract_planets(s1)
    planets_2 = _extract_planets(s2) if s2 is not None else []
    cusps = _extract_cusps(s1, planets_1)
    cusps_2 = _extract_cusps(s2, planets_2) if (s2 is not None and chart_type == "Synastry") else []
    aspects = _extract_aspects(chart, chart_type, planets_1, planets_2, person1["name"])

    raw_el = {
        "Fire": float(getattr(chart, "fire", 0.0) or 0.0),
        "Earth": float(getattr(chart, "earth", 0.0) or 0.0),
        "Air": float(getattr(chart, "air", 0.0) or 0.0),
        "Water": float(getattr(chart, "water", 0.0) or 0.0),
    }
    total_el = sum(raw_el.values()) or 1.0
    elements = {k: int(round((v / total_el) * 100)) for k, v in raw_el.items()}

    lp = getattr(s1, "lunar_phase", None)
    lp_name = getattr(lp, "moon_phase_name", "") if lp else ""
    lp_day = getattr(lp, "moon_phase", None) if lp else None
    lp_emoji = getattr(lp, "moon_emoji", "") if lp else ""

    return ChartBundle(
        chart_type=chart_type,
        title=title,
        file_stem=file_stem,
        person1_name=person1["name"],
        person1_birthplace=person1["birthplace"],
        person1_datetime_str=_fmt_12h_datetime(
            person1["year"], person1["month"], person1["day"],
            person1["hour"], person1["minute"], person1["timezone"],
        ),
        person1_coords_str=_fmt_coords(person1["latitude"], person1["longitude"]),
        person2_name=p2_name,
        person2_birthplace=p2_place,
        person2_datetime_str=p2_dt_str,
        house_system="Placidus",
        zodiac_type="Tropical",
        lunar_phase_name=lp_name,
        lunar_phase_day=lp_day,
        lunar_phase_emoji=lp_emoji,
        elements=elements,
        planets_1=planets_1,
        planets_2=planets_2,
        cusps=cusps,
        cusps_2=cusps_2,
        aspects=aspects,
        raw_full_svg=raw_full_svg,
        raw_wheel_svg=raw_wheel_svg,
        offline_notice="Generated without Chiron/Lilith (ephemeris download unavailable offline)." if used_fallback else "",
    )


def render_themed_wheel_svg(bundle: ChartBundle, theme_id: str) -> str:
    """Return a clean, self-contained themed SVG of just the astrology wheel."""
    themed = apply_theme_to_svg_text(bundle.raw_wheel_svg, theme_id)
    # Remove any outer background rectangle if present so it blends seamlessly in cards
    themed = re.sub(
        r"<rect[^>]*class=['\"]background-rectangle['\"][^>]*/?>",
        "",
        themed,
        count=1,
    )
    themed = re.sub(r"style=['\"]background-color:[^'\"]*['\"]", "style='background-color: transparent'", themed, count=1)
    return themed


def render_themed_standalone_svg(bundle: ChartBundle, theme_id: str) -> str:
    """Apply theme to the full Kerykeion SVG and enrich it with English sign names, cusp planets, and an aspect key."""
    theme = get_theme(theme_id)
    svg_vars = theme["svg_vars"]
    ink = svg_vars["--kerykeion-chart-color-paper-0"]
    muted = theme["pdf"]["muted"]
    accent = theme["pdf"]["accent"]
    card_bg = theme["pdf"]["card_bg"]
    border = theme["pdf"]["border"]

    svg = apply_theme_to_svg_text(bundle.raw_full_svg, theme_id)

    is_double = bundle.chart_type in ("Synastry", "Transit")
    has_second_houses = bool(bundle.cusps_2)
    new_w = 1660 if has_second_houses else (1420 if is_double else 1120)
    new_h = 620

    # Expand viewBox and background rectangle cleanly so English labels never clip
    svg = re.sub(r"viewBox=['\"]0 0 [\d.]+ [\d.]+['\"]", f"viewBox='0 0 {new_w} {new_h}'", svg, count=1)
    svg = re.sub(
        r"(<rect class=['\"]background-rectangle['\"][^>]*width=['\"])[\d.]+(['\"][^>]*height=['\"])[\d.]+(['\"])",
        rf"\g<1>{new_w}\g<2>{new_h}\g<3>",
        svg,
        count=1,
    )

    # 1. In Planet_Grid, add English zodiac sign name right beside each sign glyph
    p2_shift_dx = 305  # shifts Person 2 column from x=250 to x=555 (clears Person 1 cusps cleanly)

    def _annotate_planet_grid(match: re.Match) -> str:
        block = match.group(0)
        if is_double:
            block = block.replace("transform='translate(250,", f"transform='translate({250 + p2_shift_dx},")
            block = block.replace('transform="translate(250,', f'transform="translate({250 + p2_shift_dx},')
            block = re.sub(
                r"translate\((\d+),\s*-15\)'><text([^>]*)>(Points for [^<]+)</text>",
                lambda hm: (
                    f"translate({int(hm.group(1)) + p2_shift_dx}, -15)'><text{hm.group(2)}>{hm.group(3)}</text>"
                    if int(hm.group(1)) > 250 else hm.group(0)
                ),
                block,
            )

        # Nudge sign glyph slightly right so degrees never touch it, then add English sign name
        def _add_sign_label(sm: re.Match) -> str:
            code = sm.group(1)
            full = SIGN_ID_MAP.get(code, code)
            return (
                f"<g transform='translate(66,-8)'><use transform='scale(0.3)' xlink:href='#{code}' /></g>"
                f"<text x='80' y='0' style='fill:{muted}; font-size: 9px; font-family: Arial, sans-serif;'>"
                f"{html.escape(full)}</text>"
            )

        block = re.sub(
            r"<g transform=['\"]translate\(60,-8\)['\"]><use transform=['\"]scale\(0\.3\)['\"] xlink:href=['\"]#(\w+)['\"]\s*/></g>",
            _add_sign_label,
            block,
        )
        block = block.replace("transform='translate(74,-6)'", "transform='translate(132,-6)'")
        block = block.replace('transform="translate(74,-6)"', 'transform="translate(132,-6)"')
        return block

    svg = re.sub(
        r"<g kr:node=['\"]Planet_Grid['\"][^>]*>.*?(?=<g kr:node=['\"]Houses_Grid['\"])",
        _annotate_planet_grid,
        svg,
        count=1,
        flags=re.S,
    )

    # 2. In Houses_Grid, shift columns cleanly and append English Sign + Planets on the exact row baseline
    def _format_cusp_extra(cinfo: Dict[str, Any]) -> str:
        sign_name = cinfo["sign"]
        ruler = cinfo["ruler"].split(" / ")[0]
        planets_here = [p.split(" ", 1)[1] if " " in p else p for p in cinfo["planets_in_house"]]
        if planets_here:
            extra = f"{sign_name} · {', '.join(planets_here[:2])}"
            if len(planets_here) > 2:
                extra += f" +{len(planets_here) - 2}"
            return extra
        return f"{sign_name} ({ruler})"

    def _annotate_cusp_column(col_xml: str, cusp_list: List[Dict[str, Any]]) -> str:
        lookup = {c["num"]: c for c in cusp_list}

        def _repl_row(cm: re.Match) -> str:
            num = int(cm.group(1))
            cinfo = lookup.get(num)
            if not cinfo:
                return cm.group(0)
            extra = _format_cusp_extra(cinfo)
            # Insert right before the outer row's closing </g> so y=0 aligns perfectly with Cusp text
            return (
                f"{cm.group(0)[:-4]}"
                f"<text x='108' style='fill:{accent}; font-size: 9px; font-family: Arial, sans-serif;'>"
                f"{html.escape(extra)}</text></g>"
            )

        return re.sub(
            r"<g transform=['\"]translate\(0,\d+\)['\"]><text[^>]*>Cusp\s*(?:&#160;|\s)*(\d+):.*?"
            r"<text x=['\"]53['\"][^>]*>[^<]*</text></g>",
            _repl_row,
            col_xml,
            flags=re.S,
        )

    def _annotate_houses_grid(match: re.Match) -> str:
        block = match.group(0)
        p2_marker = re.search(r"<g transform=['\"]translate\(910,\s*-20\)['\"]>", block)
        if p2_marker:
            part1 = block[:p2_marker.start()].replace("translate(650,-20)", "translate(725,-20)")
            part2 = block[p2_marker.start():]
            part2 = re.sub(r"translate\(910,\s*-20\)", "translate(1285,-20)", part2, count=1)
            part1 = _annotate_cusp_column(part1, bundle.cusps)
            if bundle.cusps_2:
                part2 = _annotate_cusp_column(part2, bundle.cusps_2)
            return part1 + part2
        block = block.replace("translate(650,-20)", "translate(725,-20)")
        return _annotate_cusp_column(block, bundle.cusps)

    svg = re.sub(
        r"<g kr:node=['\"]Houses_Grid['\"][^>]*>.*?</g>\s*</g>\s*</g>",
        _annotate_houses_grid,
        svg,
        count=1,
        flags=re.S,
    )

    # 3. Add a crisp Plain-English Aspect Key right beside the bottom-right Aspect Grid
    if has_second_houses:
        legend_x, legend_w = 1150, 480
    elif is_double:
        legend_x, legend_w = 975, 420
    else:
        legend_x, legend_w = 640, 455
    legend_y = 268
    legend_h = 330

    top_aspects = bundle.aspects[:8]
    short_nature = {
        "conjunction": "Fusion",
        "sextile": "Opportunity",
        "square": "Tension",
        "trine": "Natural Flow",
        "opposition": "Polarity",
        "quintile": "Creative Spark",
    }
    legend_lines = [
        f"<g kr:node='English_Aspect_Guide' transform='translate({legend_x},{legend_y})'>",
        f"<rect x='0' y='0' width='{legend_w}' height='{legend_h}' rx='10' "
        f"style='fill:{card_bg}; stroke:{border}; stroke-width:1.2px;' />",
        f"<text x='14' y='22' style='fill:{accent}; font-size:12px; font-weight:bold; font-family:Arial,sans-serif;'>"
        f"Aspect Chart Key (Plain English)</text>",
    ]

    key_aspects = ["conjunction", "sextile", "square", "trine", "opposition", "quintile"]
    ky = 42
    for i, akey in enumerate(key_aspects):
        meta = ASPECT_META[akey]
        acolor = svg_vars.get(meta["css_var"], accent)
        col_x = 14 if i % 2 == 0 else (legend_w // 2 + 6)
        if i > 0 and i % 2 == 0:
            ky += 18
        nat = short_nature.get(akey, meta["nature"])
        legend_lines.append(
            f"<circle cx='{col_x + 5}' cy='{ky - 3}' r='4' style='fill:{acolor};' />"
            f"<text x='{col_x + 14}' y='{ky}' style='fill:{ink}; font-size:9.5px; font-family:Arial,sans-serif;'>"
            f"{html.escape(meta['symbol'])} {html.escape(meta['label'])} ({meta['angle']}): {html.escape(nat)}</text>"
        )

    ky += 22
    legend_lines.append(
        f"<line x1='14' y1='{ky - 8}' x2='{legend_w - 14}' y2='{ky - 8}' style='stroke:{border}; stroke-width:0.8px;' />"
        f"<text x='14' y='{ky + 7}' style='fill:{accent}; font-size:10.5px; font-weight:bold; font-family:Arial,sans-serif;'>"
        f"Strongest Aspects in Plain English:</text>"
    )
    ky += 24
    for asp in top_aspects:
        acolor = svg_vars.get(asp["aspect_css_var"], accent)
        label = f"{asp['p1_name']} {asp['aspect_label']} {asp['p2_name']} ({asp['orb_str']}) - {asp['aspect_nature']}"
        if len(label) > 62:
            label = label[:59] + "..."
        legend_lines.append(
            f"<circle cx='19' cy='{ky - 3}' r='3.5' style='fill:{acolor};' />"
            f"<text x='28' y='{ky}' style='fill:{ink}; font-size:9.5px; font-family:Arial,sans-serif;'>"
            f"{html.escape(label)}</text>"
        )
        ky += 18

    legend_lines.append(
        f"<text x='14' y='{legend_h - 14}' style='fill:{muted}; font-size:8.5px; font-family:Arial,sans-serif;'>"
        f"See the full PDF / English Guide for complete explanations of all {len(bundle.aspects)} aspects.</text>"
    )
    legend_lines.append("</g>")

    svg = svg.replace("</svg>", "\n".join(legend_lines) + "\n</svg>", 1)
    return svg
