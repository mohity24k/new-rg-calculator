"""Shared display helpers. All text that comes from the user or from a paper is escaped before
it is placed in HTML."""

from __future__ import annotations

import html
import math
import re

import streamlit as st

from gms.metrics import registry

RATING = {  # word, symbol, colour: the word and symbol carry the meaning, not the colour alone
    "good": ("Good", "✓", "#1f7a4d"),
    "moderate": ("Moderate", "~", "#a86400"),
    "poor": ("Poor", "✕", "#b3261e"),
    "n/a": ("Not available", "–", "#6b7280"),
}
VERDICT_COLOUR = {"green": "#1f7a4d", "borderline": "#a86400", "not_green": "#b3261e", "unknown": "#6b7280"}
CONFIDENCE_COLOUR = {"high": "#1f7a4d", "moderate": "#a86400", "low": "#6b7280"}

CSS = """
<style>
.gms-card {border:1px solid #d9e0dc; border-left-width:6px; border-radius:8px; padding:10px 12px;
           margin-bottom:10px; background:#ffffff;}
.gms-card .l {font-size:0.80rem; color:#4b5563;}
.gms-card .v {font-size:1.35rem; font-weight:700; line-height:1.3;}
.gms-card .u {font-size:0.85rem; font-weight:400; color:#4b5563;}
.gms-card .r {font-size:0.80rem; font-weight:600;}
.gms-badge {display:inline-block; padding:1px 8px; border-radius:10px; font-size:0.78rem; font-weight:600;
            color:#ffffff; margin-right:6px; white-space:nowrap;}
.gms-est {background:#5b4bc4;}
.gms-verdict {border-radius:10px; padding:14px 18px; color:#ffffff; margin-bottom:8px;}
.gms-verdict .t {font-size:1.6rem; font-weight:700;}
.gms-verdict .s {font-size:0.95rem;}

/* page rhythm */
h1 {letter-spacing:-0.02em;}
.gms-sub {color:#4b5563; font-size:0.95rem; margin:-0.6rem 0 1rem 0;}
.gms-sub b {color:#1b2420; font-weight:600;}

/* metric cards: quieter border, rating as a small chip */
.gms-card {border-color:#e3e8e5; border-left-width:4px; box-shadow:0 1px 2px rgba(27,36,32,0.04);}

/* reaction scheme */
.gms-scheme {display:flex; align-items:center; justify-content:center; flex-wrap:wrap; gap:6px 10px;
             padding:14px 10px; border:1px solid #e3e8e5; border-radius:12px; background:#fbfcfb; margin-bottom:12px;}
.gms-sch-mol {margin:0; display:flex; flex-direction:column; align-items:center;}
.gms-sch-mol svg {max-width:210px; height:auto;}
.gms-sch-mol figcaption {font-size:0.80rem; color:#4b5563; max-width:200px; text-align:center; line-height:1.25;
                         margin-top:2px; overflow-wrap:anywhere;}
.gms-sch-plus {font-size:1.6rem; color:#4b5563; padding:0 2px;}
.gms-sch-arrow {display:flex; flex-direction:column; align-items:stretch; min-width:150px; max-width:220px;
                font-size:0.80rem; color:#1b2420; text-align:center; line-height:1.3;}
.gms-sch-arrow .a {min-height:1.2em; padding-bottom:4px;}
.gms-sch-arrow .b {min-height:1.2em; padding-top:4px; color:#4b5563;}
.gms-sch-arrow .line {height:2px; background:#1b2420; position:relative; margin-right:6px;}
.gms-sch-arrow .line:after {content:""; position:absolute; right:-7px; top:-5px; border-left:9px solid #1b2420;
                            border-top:6px solid transparent; border-bottom:6px solid transparent;}
.gms-mol-missing {width:150px; height:90px; display:flex; align-items:center; justify-content:center; text-align:center;
                  border:1px dashed #c9d2cd; border-radius:8px; color:#6b7280; font-size:0.78rem; padding:6px;}
.gms-scheme.compact .gms-sch-mol svg {max-width:118px;}
.gms-scheme.compact .gms-sch-mol figcaption {font-size:0.74rem; max-width:130px;}
.gms-scheme.compact {gap:4px 6px;}
.gms-scheme.compact {padding:8px;}
.gms-scheme.compact .gms-sch-arrow {min-width:96px; max-width:150px; font-size:0.74rem;}
.gms-change {font-size:0.92rem; margin:2px 0 0;}

/* score hero */
.gms-hero {border:1px solid #e3e8e5; border-radius:14px; padding:16px 18px 14px; background:#ffffff;
           box-shadow:0 1px 3px rgba(27,36,32,0.05);}
.gms-hero .top {display:flex; align-items:baseline; gap:10px; flex-wrap:wrap;}
.gms-hero .n {font-size:3.2rem; font-weight:700; line-height:1; letter-spacing:-0.03em; color:#1b2420;
              font-variant-numeric:tabular-nums;}
.gms-hero .of {color:#4b5563; font-size:0.95rem;}
.gms-hero .pill {margin-left:auto; color:#fff; font-weight:600; border-radius:999px; padding:4px 12px; font-size:0.95rem;
                 align-self:center;}
.gms-hero .scale {position:relative; display:flex; height:12px; border-radius:6px; overflow:visible; margin:18px 0 4px;}
.gms-hero .z:first-child {border-radius:6px 0 0 6px;} .gms-hero .z:nth-child(3) {border-radius:0 6px 6px 0;}
.gms-hero .z + .z {border-left:2px solid #fff;}
.gms-hero .rg {position:absolute; top:-3px; height:18px; border-radius:4px; background:rgba(27,36,32,0.18);}
.gms-hero .mk {position:absolute; top:-6px; width:4px; height:24px; margin-left:-2px; border-radius:2px; background:#1b2420;
               box-shadow:0 0 0 2px #fff;}
.gms-hero .ticks {position:relative; height:1.1em; font-size:0.75rem; color:#4b5563;}
.gms-hero .ticks span {position:absolute; transform:translateX(-50%);}
.gms-hero .ticks span:first-child {transform:none;} .gms-hero .ticks span:last-child {transform:translateX(-100%);}
.gms-hero .legend {display:flex; flex-wrap:wrap; gap:4px 12px; font-size:0.75rem; color:#4b5563; margin-top:8px;}
.gms-hero .k {display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:4px; vertical-align:-1px;}
.gms-hero .nz {background:#f6dcda;} .gms-hero .bz {background:#f5e6c8;} .gms-hero .gz {background:#d5eadf;}
.gms-hero .rz {background:rgba(27,36,32,0.18);}
.gms-hero .cap {margin-top:10px; font-size:0.82rem; font-weight:600; color:#b3261e;}

/* changed materials in a scheme */
.gms-chg {border-radius:4px; padding:0 3px; font-weight:600;}
.gms-chg.new {background:#d5eadf; color:#14532d;}
.gms-chg.old {background:#f6dcda; color:#7f1d1d; text-decoration:line-through; text-decoration-thickness:1.5px;}

/* mini score heading (side-by-side) */
.gms-mini {margin:0 0 8px;}
.gms-mini .h {font-weight:600; font-size:0.98rem; display:flex; align-items:center; gap:6px;}
.gms-mini .sw {display:inline-block; width:12px; height:12px; border-radius:3px; flex:none;}
.gms-mini .row {display:flex; align-items:baseline; gap:8px; flex-wrap:wrap; margin-top:2px;}
.gms-mini .n {font-size:1.9rem; font-weight:700; letter-spacing:-0.02em; font-variant-numeric:tabular-nums;}
.gms-mini .of {color:#4b5563; font-size:0.85rem;}
.gms-mini .pill {color:#fff; font-weight:600; border-radius:999px; padding:2px 10px; font-size:0.85rem; align-self:center;}
.gms-mini .note {font-size:0.82rem; color:#4b5563;}

/* validity card */
.gms-valid {border:1px solid #e3e8e5; border-left-width:5px; border-radius:10px; padding:12px 14px; margin:4px 0 12px;
            background:#fff;}
.gms-valid .hd {display:flex; align-items:center; gap:10px; flex-wrap:wrap; margin-bottom:6px;}
.gms-valid .pill {color:#fff; font-weight:600; border-radius:999px; padding:2px 10px; font-size:0.88rem;}
.gms-valid .q {color:#4b5563; font-size:0.88rem;}
.gms-valid ul {list-style:none; margin:0; padding:0;}
.gms-valid li {display:flex; gap:8px; align-items:flex-start; margin:5px 0; font-size:0.9rem;}
.gms-valid li b {font-weight:600;}
.gms-valid .ic {flex:none; width:18px; height:18px; border-radius:50%; color:#fff; font-size:0.72rem; font-weight:700;
                display:flex; align-items:center; justify-content:center; margin-top:1px;}
.gms-valid .d {color:#4b5563; font-size:0.85rem;}

/* diagnosis: summary tiles */
.gms-tiles {display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:12px; margin:4px 0 18px;}
.gms-tile {border:1px solid #e3e8e5; border-top-width:4px; border-radius:12px; padding:12px 14px; background:#fff;
           box-shadow:0 1px 2px rgba(27,36,32,0.04);}
.gms-tile .l {font-size:0.80rem; color:#4b5563; text-transform:uppercase; letter-spacing:0.04em;}
.gms-tile .v {font-size:1.45rem; font-weight:700; line-height:1.25; margin:4px 0 2px; overflow-wrap:anywhere;}
.gms-tile .n {font-size:0.88rem; color:#4b5563;}

/* diagnosis: finding cards */
.gms-find {display:flex; align-items:center; gap:8px; flex-wrap:wrap;}
.gms-find .rank {flex:none; width:24px; height:24px; border-radius:50%; background:#1b2420; color:#fff; font-size:0.8rem;
                 font-weight:700; display:flex; align-items:center; justify-content:center;}
.gms-find .type {color:#fff; font-size:0.75rem; font-weight:600; border-radius:999px; padding:1px 9px;}
.gms-find .t {font-weight:600; font-size:1.02rem; flex:1 1 300px;}
.gms-find .gain {font-weight:700; font-variant-numeric:tabular-nums; font-size:1rem; color:#1b2420;
                 background:#eef2ef; border-radius:8px; padding:2px 8px;}
.gms-deltas {display:flex; flex-wrap:wrap; gap:6px; margin:-4px 0 10px;}
.gms-delta {font-size:0.82rem; border-radius:8px; padding:3px 8px; border:1px solid #e3e8e5; background:#fbfcfb;}
.gms-delta.up b:last-child {color:#1f7a4d;}
.gms-delta.down b:last-child {color:#b3261e;}

/* reason lists */
.gms-reasons h4 {font-size:0.95rem; margin:0.2rem 0 0.3rem; font-weight:600;}
.gms-reasons ul {margin:0 0 0.8rem 0; padding-left:1.1rem;}
.gms-reasons li {margin:0.15rem 0; font-size:0.93rem;}
</style>
"""


def css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def esc(x) -> str:
    return html.escape(str(x), quote=True)


_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+!|<>~$])")


def md(x) -> str:
    """Text for st.markdown / st.caption / st.warning: Markdown characters are escaped, so a
    name from a paper or from the user cannot become a link, an image or formatting."""
    return _MD_SPECIAL.sub(r"\\\1", str(x))


def fmt(value, digits: int = 3) -> str:
    """Number for display: handles None, text, infinity and very small or large values."""
    if value is None:
        return "n/a"
    if isinstance(value, str):
        return value
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if math.isnan(v):
        return "n/a"
    if math.isinf(v):
        return "∞" if v > 0 else "-∞"
    if v == 0:
        return "0"
    if abs(v) >= 1e5 or abs(v) < 1e-3:
        return f"{v:.{digits}g}"
    if abs(v) >= 100:
        return f"{v:,.0f}"
    if abs(v) >= 10:
        return f"{v:.1f}"
    return f"{v:.2f}"


def signed(value) -> str:
    if value is None:
        return "n/a"
    if abs(value) < 5e-10:
        return "0"
    return ("+" if value > 0 else "−") + fmt(abs(value))


def badge(text: str, colour: str) -> str:
    return f'<span class="gms-badge" style="background:{colour}">{esc(text)}</span>'


def est_badge() -> str:
    return '<span class="gms-badge gms-est" title="This value depends on an estimated amount">estimate</span>'


def metric_card(key: str, value, estimated: bool = False) -> None:
    m = registry.get(key)
    word, sym, colour = RATING[registry.rating(key, value)]
    st.markdown(
        f'<div class="gms-card" style="border-left-color:{colour}">'
        f'<div class="l">{esc(m.label)} ({esc(m.short)}) {est_badge() if estimated else ""}</div>'
        f'<div class="v">{esc(fmt(value))} <span class="u">{esc(m.unit)}</span></div>'
        f'<div class="r" style="color:{colour}">{sym} {word}</div></div>', unsafe_allow_html=True)


def verdict_banner(g: dict) -> None:
    colour = VERDICT_COLOUR[g["verdict"]]
    score = f"Combined score {g['score']:.2f} of 1.00" if g["score"] is not None else "Not enough data for a combined score"
    st.markdown(f'<div class="gms-verdict" style="background:{colour}"><div class="t">{esc(g["label"])}</div>'
                f'<div class="s">{esc(score)}</div></div>', unsafe_allow_html=True)


VALIDITY_STYLE = {  # verdict -> (symbol, colour); the words carry the meaning, not the colour alone
    "consistent": ("✓", "#1f7a4d"), "questionable": ("!", "#a86400"),
    "inconsistent": ("✕", "#b3261e"), "unknown": ("–", "#6b7280")}
LEVEL_STYLE = {"ok": ("✓", "#1f7a4d", "passed"), "warning": ("!", "#a86400", "warning"),
               "error": ("✕", "#b3261e", "failed"), "skipped": ("–", "#6b7280", "not run")}


def validity_card(v) -> None:
    """The reaction validity check: verdict and one line per check."""
    from ui.scheme import text
    sym, colour = VALIDITY_STYLE[v.verdict]
    rows = "".join(
        f'<li><span class="ic" style="background:{LEVEL_STYLE[c.level][1]}" title="{LEVEL_STYLE[c.level][2]}">'
        f'{LEVEL_STYLE[c.level][0]}</span><div><b>{text(c.title)}</b>'
        + (f'<div class="d">{text(c.detail)}</div>' if c.detail else "") + '</div></li>' for c in v.checks)
    st.markdown(f'<div class="gms-valid" style="border-left-color:{colour}"><div class="hd">'
                f'<span class="pill" style="background:{colour}">{sym} {esc(v.label)}</span>'
                f'<span class="q">Can the product come from these materials?</span></div><ul>{rows}</ul></div>',
                unsafe_allow_html=True)


def disclaimer() -> None:
    st.caption("Decision support for trained chemists. It does not replace a risk assessment, the safety data "
               "sheet or a laboratory test. Suggested changes are untested for your substrates.")
