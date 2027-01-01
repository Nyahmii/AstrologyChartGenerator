"""Publication-grade themed HTML & PDF chart report builder."""

from __future__ import annotations

import html
from typing import Any, Dict, List

from chart_engine import (
    ASPECT_META,
    ChartBundle,
    SIGN_INFO,
    render_themed_wheel_svg,
)
from themes import get_theme


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val))


def _find_planet(planets: List[Dict[str, Any]], key: str) -> Dict[str, Any] | None:
    for p in planets:
        if p.get("key") == key:
            return p
    return None


def _big_three_cards(planets: List[Dict[str, Any]], owner_label: str = "") -> str:
    sun = _find_planet(planets, "Sun")
    moon = _find_planet(planets, "Moon")
    asc = _find_planet(planets, "Ascendant")

    triplets = [
        ("Sun Sign", "Core identity", sun),
        ("Moon Sign", "Inner emotions", moon),
        ("Rising (Ascendant)", "First impression", asc),
    ]
    cards = []
    for label, sub, pt in triplets:
        if not pt:
            continue
        sinfo = SIGN_INFO.get(pt["sign"], {})
        kw = sinfo.get("keywords", "")
        cards.append(
            f"<div class='big3-card'>"
            f"<div class='big3-kicker'>{_esc(label)} · {_esc(sub)}</div>"
            f"<div class='big3-val'>{_esc(pt['sign_glyph'])} {_esc(pt['sign'])} "
            f"<span class='big3-deg'>{_esc(pt['degree_str'])}</span></div>"
            f"<div class='big3-kw'>{_esc(kw)}</div>"
            f"</div>"
        )
    if not cards:
        return ""
    heading = f"<div class='mini-title'>{_esc(owner_label)} Big Three Highlights</div>" if owner_label else "<div class='mini-title'>Big Three Highlights</div>"
    return f"{heading}<div class='big3-grid'>{''.join(cards)}</div>"


def _planets_table_html(planets: List[Dict[str, Any]], heading: str, show_house: bool = True) -> str:
    rows = []
    for p in planets:
        rx = "<span class='rx-badge'>Rx</span>" if p.get("retrograde") else ""
        house_td = f"<td class='muted-col'>{_esc(p.get('house_label', ''))}</td>" if show_house else ""
        rows.append(
            "<tr>"
            f"<td class='body-col'><span class='glyph'>{_esc(p['glyph'])}</span> {_esc(p['name'])} {rx}</td>"
            f"<td class='sign-col'><span class='glyph'>{_esc(p['sign_glyph'])}</span> <strong>{_esc(p['sign'])}</strong></td>"
            f"<td class='deg-col'>{_esc(p['degree_str'])}</td>"
            f"{house_td}"
            "</tr>"
        )
    house_th = "<th>House</th>" if show_house else ""
    return (
        f"<div class='card'>"
        f"<div class='section-title'>{_esc(heading)}</div>"
        f"<table class='data-table'>"
        f"<thead><tr><th>Body / Point</th><th>Zodiac Sign</th><th>Position</th>{house_th}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        f"</table>"
        f"</div>"
    )


def _cusps_table_html(cusps: List[Dict[str, Any]], owner_name: str) -> str:
    """Two-column house cusps table explicitly naming zodiac sign, ruler, and planets in each house."""
    left_rows = []
    right_rows = []
    for idx, c in enumerate(cusps):
        angle_badge = f" <span class='angle-badge'>{_esc(c['angle_tag'])}</span>" if c.get("angle_tag") else ""
        if c["planets_in_house"]:
            pills = "".join(f"<span class='planet-pill'>{_esc(pl)}</span>" for pl in c["planets_in_house"])
            planets_html = f"<div class='cusp-planets'>{pills}</div>"
        else:
            planets_html = "<div class='cusp-empty'>No planets inside this house</div>"

        row_html = (
            "<div class='cusp-item'>"
            "<div class='cusp-top'>"
            f"<div class='cusp-name'>House {c['num']}{angle_badge}</div>"
            f"<div class='cusp-sign'><span class='glyph'>{_esc(c['sign_glyph'])}</span> "
            f"<strong>{_esc(c['sign'])}</strong> <span class='cusp-deg'>{_esc(c['degree_str'])}</span></div>"
            "</div>"
            f"<div class='cusp-meta'>Ruled by <strong>{_esc(c['ruler'])}</strong> · {_esc(c['meaning'])}</div>"
            f"{planets_html}"
            "</div>"
        )
        if idx < 6:
            left_rows.append(row_html)
        else:
            right_rows.append(row_html)

    return (
        "<div class='card'>"
        f"<div class='section-title'>House Cusps &amp; Corresponding Planets ({_esc(owner_name)})</div>"
        "<div class='section-sub'>Each cusp shows its zodiac sign in English, its ruling planet, the life area it governs, and every planet or point placed inside that house.</div>"
        "<div class='cusp-grid'>"
        f"<div class='cusp-col'>{''.join(left_rows)}</div>"
        f"<div class='cusp-col'>{''.join(right_rows)}</div>"
        "</div>"
        "</div>"
    )


def _aspect_legend_html(theme: Dict[str, Any]) -> str:
    svg_vars = theme["svg_vars"]
    order = ["conjunction", "sextile", "square", "trine", "opposition", "quintile"]
    cards = []
    for key in order:
        meta = ASPECT_META[key]
        color = svg_vars.get(meta["css_var"], theme["pdf"]["accent"])
        cards.append(
            "<div class='legend-item'>"
            f"<div class='legend-head'>"
            f"<span class='legend-dot' style='background:{color};'></span>"
            f"<span class='legend-sym' style='color:{color};'>{_esc(meta['symbol'])}</span>"
            f"<strong>{_esc(meta['label'])}</strong> "
            f"<span class='legend-ang'>({_esc(meta['angle'])} · {_esc(meta['nature'])})</span>"
            f"</div>"
            f"<div class='legend-desc'>{_esc(meta['summary'])}</div>"
            "</div>"
        )
    return f"<div class='legend-grid'>{''.join(cards)}</div>"


def _aspects_table_html(bundle: ChartBundle, theme: Dict[str, Any]) -> str:
    svg_vars = theme["svg_vars"]
    is_double = bundle.chart_type in ("Synastry", "Transit")

    if not bundle.aspects:
        return "<div class='card'><div class='section-sub'>No major aspects were detected within the active orbs.</div></div>"

    rows = []
    for asp in bundle.aspects:
        acolor = svg_vars.get(asp["aspect_css_var"], theme["pdf"]["accent"])
        p1_owner_prefix = f"<span class='owner-tag'>{_esc(asp['p1_owner'])}:</span> " if is_double else ""
        p2_owner_prefix = f"<span class='owner-tag'>{_esc(asp['p2_owner'])}:</span> " if is_double else ""
        p1_sign = f" <span class='sign-subtle'>in {_esc(asp['p1_sign'])}</span>" if asp["p1_sign"] else ""
        p2_sign = f" <span class='sign-subtle'>in {_esc(asp['p2_sign'])}</span>" if asp["p2_sign"] else ""

        rows.append(
            "<tr>"
            f"<td class='asp-body'>{p1_owner_prefix}<span class='glyph'>{_esc(asp['p1_glyph'])}</span> "
            f"<strong>{_esc(asp['p1_name'])}</strong>{p1_sign}</td>"
            f"<td class='asp-type'>"
            f"<span class='asp-pill' style='border-color:{acolor}; color:{acolor};'>"
            f"{_esc(asp['aspect_symbol'])} {_esc(asp['aspect_label'])} ({_esc(asp['aspect_angle'])})"
            f"</span>"
            f"<div class='asp-nature'>{_esc(asp['aspect_nature'])}</div>"
            f"</td>"
            f"<td class='asp-body'>{p2_owner_prefix}<span class='glyph'>{_esc(asp['p2_glyph'])}</span> "
            f"<strong>{_esc(asp['p2_name'])}</strong>{p2_sign}</td>"
            f"<td class='asp-orb'>{_esc(asp['orb_str'])}<div class='asp-nature'>{_esc(asp['orb_note'])}</div></td>"
            f"<td class='asp-meaning'>{_esc(asp['sentence'])}</td>"
            "</tr>"
        )

    return (
        "<div class='card'>"
        "<div class='section-title'>Bottom-Right Aspect Chart Explained in Plain English</div>"
        "<div class='section-sub'>On a traditional astrology wheel, the triangular grid or symbol list at the bottom right shows angles (aspects) between planets. Here is every aspect from that chart translated into clear English, ordered from strongest (tightest orb) to widest.</div>"
        f"{_aspect_legend_html(theme)}"
        "<table class='data-table aspects-table'>"
        "<thead><tr>"
        "<th>First Body</th><th>Aspect (Angle &amp; Tone)</th><th>Second Body</th><th>Orb</th><th>What It Means in Plain English</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
        "</div>"
    )


def build_chart_report_html(bundle: ChartBundle, theme_id: str) -> str:
    """Build a complete, self-contained HTML report styled for both screen viewing and crisp PDF printing."""
    theme = get_theme(theme_id)
    p = theme["pdf"]
    svg_vars = theme["svg_vars"]
    wheel_svg = render_themed_wheel_svg(bundle, theme_id)

    el_badges = "".join([
        f"<span class='el-badge' style='border-color:{p['badge_fire']}; color:{p['badge_fire']};'>Fire {bundle.elements.get('Fire', 0)}%</span>",
        f"<span class='el-badge' style='border-color:{p['badge_earth']}; color:{p['badge_earth']};'>Earth {bundle.elements.get('Earth', 0)}%</span>",
        f"<span class='el-badge' style='border-color:{p['badge_air']}; color:{p['badge_air']};'>Air {bundle.elements.get('Air', 0)}%</span>",
        f"<span class='el-badge' style='border-color:{p['badge_water']}; color:{p['badge_water']};'>Water {bundle.elements.get('Water', 0)}%</span>",
    ])

    meta_lines = [
        f"<strong>{_esc(bundle.person1_name)}:</strong> {_esc(bundle.person1_datetime_str)} · {_esc(bundle.person1_birthplace)} ({_esc(bundle.person1_coords_str)})"
    ]
    if bundle.person2_name:
        meta_lines.append(
            f"<strong>{_esc(bundle.person2_name)}:</strong> {_esc(bundle.person2_datetime_str)} · {_esc(bundle.person2_birthplace)}"
        )

    lunar_txt = ""
    if bundle.lunar_phase_name:
        day_txt = f" (Day {bundle.lunar_phase_day})" if bundle.lunar_phase_day is not None else ""
        lunar_txt = f" · Lunar Phase: {_esc(bundle.lunar_phase_emoji)} {_esc(bundle.lunar_phase_name)}{day_txt}"

    p1_table = _planets_table_html(
        bundle.planets_1,
        f"Planets & Points ({bundle.person1_name})",
        show_house=True,
    )
    p2_table = ""
    if bundle.planets_2 and bundle.person2_name:
        p2_table = _planets_table_html(
            bundle.planets_2,
            f"Planets & Points ({bundle.person2_name})",
            show_house=(bundle.chart_type == "Synastry"),
        )

    cusps_html = _cusps_table_html(bundle.cusps, bundle.person1_name)
    cusps_2_html = _cusps_table_html(bundle.cusps_2, bundle.person2_name) if (bundle.cusps_2 and bundle.person2_name) else ""
    aspects_html = _aspects_table_html(bundle, theme)

    trine_col = svg_vars["--kerykeion-chart-color-trine"]
    square_col = svg_vars["--kerykeion-chart-color-square"]
    sextile_col = svg_vars["--kerykeion-chart-color-sextile"]
    conj_col = svg_vars["--kerykeion-chart-color-conjunction"]

    offline_banner = ""
    if bundle.offline_notice:
        offline_banner = f"<div class='notice-bar'>{_esc(bundle.offline_notice)}</div>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{_esc(bundle.title)}</title>
<style>
  @page {{
    size: letter portrait;
    margin: 0;
  }}
  * {{
    box-sizing: border-box;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }}
  html, body {{
    margin: 0;
    padding: 0;
    background-color: {p['page_bg']};
    color: {p['text']};
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "DejaVu Sans", Arial, sans-serif;
    font-size: 11.5px;
    line-height: 1.45;
  }}
  .report-wrap {{
    max-width: 1040px;
    margin: 0 auto;
    padding: 20px 24px 30px 24px;
    background-color: {p['page_bg']};
  }}
  .hero-header {{
    background: linear-gradient(135deg, {p['header_grad_a']} 0%, {p['header_grad_b']} 100%);
    border: 1px solid {p['border']};
    border-radius: 14px;
    padding: 16px 20px;
    margin-bottom: 16px;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
  }}
  .hero-title-row {{
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    margin-bottom: 6px;
  }}
  h1 {{
    margin: 0;
    font-size: 21px;
    font-weight: 700;
    letter-spacing: 0.2px;
    color: {p['heading']};
  }}
  .type-pill {{
    display: inline-block;
    padding: 2px 10px;
    border-radius: 999px;
    background: {p['accent_soft']};
    color: {p['accent']};
    border: 1px solid {p['accent']};
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.6px;
  }}
  .meta-line {{
    font-size: 11px;
    color: {p['text']};
    margin: 2px 0;
  }}
  .meta-sub {{
    font-size: 10px;
    color: {p['muted']};
    margin-top: 5px;
  }}
  .elements-box {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    justify-content: flex-end;
    max-width: 220px;
  }}
  .el-badge {{
    padding: 3px 9px;
    border-radius: 999px;
    border: 1px solid;
    background: {p['card_bg']};
    font-size: 10px;
    font-weight: 700;
    white-space: nowrap;
  }}
  .notice-bar {{
    background: {p['accent_soft']};
    border: 1px solid {p['border']};
    color: {p['muted']};
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 10.5px;
    margin-bottom: 12px;
  }}
  .top-grid {{
    display: grid;
    grid-template-columns: 370px minmax(0, 1fr);
    gap: 14px;
    align-items: start;
    margin-bottom: 16px;
  }}
  .wheel-card {{
    background: {p['card_bg']};
    border: 1px solid {p['border']};
    border-radius: 14px;
    padding: 10px;
    text-align: center;
  }}
  .wheel-frame {{
    width: 100%;
    max-width: 350px;
    margin: 0 auto;
  }}
  .wheel-frame svg {{
    width: 100%;
    height: auto;
    display: block;
  }}
  .wheel-caption {{
    margin-top: 8px;
    font-size: 9.8px;
    color: {p['muted']};
  }}
  .mini-title {{
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    color: {p['accent']};
    margin: 0 0 8px 0;
  }}
  .big3-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    margin-bottom: 12px;
  }}
  .big3-card {{
    background: {p['card_bg']};
    border: 1px solid {p['border']};
    border-radius: 10px;
    padding: 8px 10px;
  }}
  .big3-kicker {{
    font-size: 9px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    color: {p['muted']};
    margin-bottom: 3px;
  }}
  .big3-val {{
    font-size: 13px;
    font-weight: 700;
    color: {p['heading']};
  }}
  .big3-deg {{
    font-size: 10px;
    font-weight: 500;
    color: {p['muted']};
  }}
  .big3-kw {{
    font-size: 9.5px;
    color: {p['muted']};
    margin-top: 2px;
  }}
  .card {{
    background: {p['card_bg']};
    border: 1px solid {p['border']};
    border-radius: 14px;
    padding: 13px 16px;
    margin-bottom: 14px;
  }}
  .section-title {{
    font-size: 14px;
    font-weight: 700;
    color: {p['heading']};
    margin-bottom: 3px;
  }}
  .section-sub {{
    font-size: 10.3px;
    color: {p['muted']};
    margin-bottom: 10px;
  }}
  .data-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 10.5px;
  }}
  .data-table th {{
    text-align: left;
    font-size: 9.5px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    color: {p['muted']};
    border-bottom: 1px solid {p['border']};
    padding: 5px 7px;
  }}
  .data-table td {{
    padding: 4.5px 7px;
    border-bottom: 1px solid {p['border']};
    vertical-align: middle;
  }}
  .data-table tbody tr:nth-child(even) {{
    background: {p['card_alt']};
  }}
  .data-table tbody tr:last-child td {{
    border-bottom: none;
  }}
  .data-table tr {{
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .glyph {{
    font-family: "DejaVu Sans", "Segoe UI Symbol", "Apple Symbols", sans-serif;
    font-size: 12px;
    color: {p['accent']};
    margin-right: 3px;
  }}
  .body-col {{ font-weight: 600; white-space: nowrap; }}
  .sign-col {{ white-space: nowrap; }}
  .deg-col {{ font-variant-numeric: tabular-nums; white-space: nowrap; color: {p['muted']}; }}
  .muted-col {{ color: {p['muted']}; white-space: nowrap; }}
  .rx-badge {{
    display: inline-block;
    font-size: 8.5px;
    font-weight: 700;
    padding: 1px 5px;
    border-radius: 999px;
    background: {p['accent_soft']};
    color: {p['accent']};
    margin-left: 4px;
  }}
  .cusp-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }}
  .cusp-col {{
    display: flex;
    flex-direction: column;
    gap: 7px;
  }}
  .cusp-item {{
    background: {p['card_alt']};
    border: 1px solid {p['border']};
    border-radius: 9px;
    padding: 7px 10px;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .cusp-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
  }}
  .cusp-name {{
    font-weight: 700;
    font-size: 11px;
    color: {p['heading']};
  }}
  .angle-badge {{
    display: inline-block;
    font-size: 8.5px;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 999px;
    background: {p['pill_bg']};
    color: {p['pill_text']};
    margin-left: 4px;
  }}
  .cusp-sign {{
    font-size: 11px;
    white-space: nowrap;
  }}
  .cusp-deg {{
    color: {p['muted']};
    font-size: 10px;
    margin-left: 2px;
  }}
  .cusp-meta {{
    font-size: 9.8px;
    color: {p['muted']};
    margin-top: 2px;
  }}
  .cusp-planets {{
    margin-top: 5px;
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }}
  .planet-pill {{
    display: inline-block;
    padding: 1.5px 7px;
    border-radius: 999px;
    background: {p['pill_bg']};
    color: {p['pill_text']};
    border: 1px solid {p['border']};
    font-size: 9.5px;
    font-weight: 600;
  }}
  .cusp-empty {{
    margin-top: 4px;
    font-size: 9.2px;
    color: {p['muted']};
    font-style: italic;
  }}
  .page-break {{
    page-break-before: always;
    break-before: page;
  }}
  .legend-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    margin-bottom: 12px;
  }}
  .legend-item {{
    background: {p['card_alt']};
    border: 1px solid {p['border']};
    border-radius: 9px;
    padding: 7px 9px;
    break-inside: avoid;
  }}
  .legend-head {{
    font-size: 10.5px;
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
    margin-bottom: 3px;
  }}
  .legend-dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
    flex-shrink: 0;
  }}
  .legend-sym {{
    font-family: "DejaVu Sans", "Segoe UI Symbol", sans-serif;
    font-size: 12px;
    font-weight: 700;
  }}
  .legend-ang {{
    font-size: 9.2px;
    color: {p['muted']};
  }}
  .legend-desc {{
    font-size: 9.5px;
    color: {p['muted']};
  }}
  .aspects-table td {{
    padding: 6px 7px;
  }}
  .asp-body {{
    white-space: nowrap;
  }}
  .owner-tag {{
    font-size: 9.2px;
    color: {p['muted']};
    font-weight: 600;
  }}
  .sign-subtle {{
    font-size: 9.5px;
    color: {p['muted']};
  }}
  .asp-type {{
    white-space: nowrap;
  }}
  .asp-pill {{
    display: inline-block;
    border: 1px solid;
    border-radius: 999px;
    padding: 1.5px 8px;
    font-size: 9.8px;
    font-weight: 700;
    background: {p['card_bg']};
  }}
  .asp-nature {{
    font-size: 9px;
    color: {p['muted']};
    margin-top: 2px;
  }}
  .asp-orb {{
    white-space: nowrap;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }}
  .asp-meaning {{
    font-size: 10.3px;
    color: {p['text']};
  }}
  .guide-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }}
  .guide-box {{
    background: {p['card_alt']};
    border: 1px solid {p['border']};
    border-radius: 10px;
    padding: 9px 12px;
    font-size: 10px;
    break-inside: avoid;
  }}
  .guide-box strong {{
    color: {p['heading']};
    display: block;
    margin-bottom: 3px;
  }}
  .swatch-inline {{
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    vertical-align: middle;
    margin: 0 2px;
  }}
  .footer-note {{
    text-align: center;
    font-size: 9.5px;
    color: {p['muted']};
    margin-top: 10px;
  }}
  @media print {{
    .report-wrap {{
      max-width: none;
      padding: 18px 22px;
    }}
  }}
</style>
</head>
<body>
<div class="report-wrap">

  <div class="hero-header">
    <div>
      <div class="hero-title-row">
        <h1>{_esc(bundle.title)}</h1>
        <span class="type-pill">{_esc(bundle.chart_type)}</span>
      </div>
      {''.join(f"<div class='meta-line'>{line}</div>" for line in meta_lines)}
      <div class="meta-sub">{_esc(bundle.house_system)} Houses · {_esc(bundle.zodiac_type)} Zodiac{lunar_txt} · Theme: {_esc(theme['name'])}</div>
    </div>
    <div class="elements-box">{el_badges}</div>
  </div>

  {offline_banner}

  <div class="top-grid">
    <div class="wheel-card">
      <div class="wheel-frame">{wheel_svg}</div>
      <div class="wheel-caption">Outer ring: 12 zodiac signs · Inner wedges (1 to 12): houses · Center lines: planetary aspects</div>
    </div>
    <div>
      {_big_three_cards(bundle.planets_1, bundle.person1_name if bundle.person2_name else "")}
      {p1_table}
    </div>
  </div>

  {p2_table}

  {cusps_html}

  {cusps_2_html}

  <div class="page-break"></div>

  {aspects_html}

  <div class="card">
    <div class="section-title">How to Read Your Chart Wheel</div>
    <div class="guide-grid">
      <div class="guide-box">
        <strong>1. Planets &amp; Zodiac Signs</strong>
        Each planet represents a core part of life (like the Sun for identity or the Moon for emotions). The zodiac sign shows the style and tone of that planet's energy.
      </div>
      <div class="guide-box">
        <strong>2. The 12 Houses &amp; Cusps</strong>
        The numbered wedges (1 to 12) show the real-world arena where each planet plays out. A house cusp is the doorway where that house begins, marked by its zodiac sign and ruling planet.
      </div>
      <div class="guide-box">
        <strong>3. Aspect Lines Across the Center</strong>
        Colored lines connect planets forming key angles:
        <span class="swatch-inline" style="background:{trine_col};"></span> Trine (easy flow),
        <span class="swatch-inline" style="background:{sextile_col};"></span> Sextile (opportunity),
        <span class="swatch-inline" style="background:{conj_col};"></span> Conjunction (merged focus),
        <span class="swatch-inline" style="background:{square_col};"></span> Square (dynamic growth).
      </div>
      <div class="guide-box">
        <strong>4. Retrograde (Rx) &amp; Tight Orbs</strong>
        An "Rx" badge means a planet appeared to move backward from Earth at that moment, turning its energy more inward. Aspects with a smaller orb (under 2°) are felt the most strongly.
      </div>
    </div>
  </div>

  <div class="footer-note">Generated with Astrology Chart Generator · Theme: {_esc(theme['name'])}</div>

</div>
</body>
</html>
"""
