"""Charts and visual summaries of the score card. Plotly figures share one look (thin bars,
recessive grid, values in the text colour); colour carries identity only, never meaning alone."""

from __future__ import annotations

import html
from typing import Optional

import plotly.graph_objects as go

from gms import config, greenness
from ui.scheme import text as _text

FONT = "IBM Plex Sans, Source Sans Pro, sans-serif"
TEXT, MUTED, GRID = "#1b2420", "#4b5563", "#e3e8e5"
# Categorical order for compared reactions (validated palette, fixed order: original first).
SERIES = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac")
# The process stages are ordered (reaction -> work-up -> purification): one green ramp, dark to light,
# so the stage colours never clash with the colours of the compared reactions.
STAGES = (("reaction", "Reaction", "#1f6e46", "white"), ("workup", "Work-up", "#4f9e74", "white"),
          ("purification", "Purification", "#9fd0b3", TEXT))
VERDICT = {"green": ("Green", "✓", "#1f7a4d"), "borderline": ("Borderline", "~", "#a86400"),
           "not_green": ("Not green", "✕", "#b3261e"), "unknown": ("No verdict", "–", "#6b7280")}


def _layout(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(height=height, margin=dict(t=8, b=36, l=8, r=16), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(family=FONT, size=13, color=TEXT),
                      bargap=0.38, showlegend=False,
                      hoverlabel=dict(bgcolor="white", font=dict(family=FONT, color=TEXT), bordercolor=GRID))
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont=dict(color=MUTED))
    fig.update_yaxes(showgrid=False, linecolor="rgba(0,0,0,0)", ticks="", tickfont=dict(color=TEXT))
    return fig


def score_hero(g: dict, sens: Optional[dict]) -> str:
    """HTML: the combined score as a large number, the verdict with a symbol, and a bar with the
    three verdict zones, the score marker and the range seen in the sensitivity analysis."""
    v = config.load("scoring")["verdict"]
    word, sym, colour = VERDICT[g["verdict"]]
    s = g["score"]
    if s is None:
        number = '<div class="n">–</div><div class="of">not enough data</div>'
        marker = band = ""
    else:
        number = f'<div class="n">{s:.2f}</div><div class="of">of 1.00</div>'
        marker = f'<div class="mk" style="left:{100 * s:.1f}%"></div>'
        band = ""
        if sens:
            lo, hi = 100 * sens["score_low"], 100 * sens["score_high"]
            band = f'<div class="rg" style="left:{lo:.1f}%;width:{max(hi - lo, 0.6):.1f}%"></div>'
    b, gm = 100 * v["borderline_min"], 100 * v["green_min"]
    zones = (f'<div class="z" style="width:{b:.0f}%;background:#f6dcda"></div>'
             f'<div class="z" style="width:{gm - b:.0f}%;background:#f5e6c8"></div>'
             f'<div class="z" style="width:{100 - gm:.0f}%;background:#d5eadf"></div>')
    capped = ('<div class="cap">Capped: cannot be called green (see below)</div>' if g["caps"] else "")
    return (f'<div class="gms-hero">'
            f'<div class="top">{number}<span class="pill" style="background:{colour}">{sym} {html.escape(word)}</span></div>'
            f'<div class="scale">{zones}{band}{marker}</div>'
            f'<div class="ticks"><span>0</span><span style="left:{b:.0f}%">{v["borderline_min"]:.2f}</span>'
            f'<span style="left:{gm:.0f}%">{v["green_min"]:.2f}</span><span style="left:100%">1</span></div>'
            f'<div class="legend"><span><i class="k nz"></i>Not green</span><span><i class="k bz"></i>Borderline</span>'
            f'<span><i class="k gz"></i>Green</span>'
            + ('<span><i class="k rz"></i>Range when the weights vary</span>' if band else "")
            + f'</div>{capped}</div>')


def desirability_figure(g: dict) -> Optional[go.Figure]:
    """One bar per criterion: 0 = at or beyond the poor limit, 1 = at or beyond the target."""
    lim = config.load("scoring")["desirability"]
    keys = [k for k in lim if k in g["desirabilities"]]
    if not keys:
        return None
    labels = [f"{greenness._label(k)}  <span style='color:{MUTED}'>×{g['weights'][k]:g}</span>" for k in keys]
    vals = [g["desirabilities"][k] for k in keys]
    hover = [f"{greenness._label(k)}: {greenness._fmt(k, g['values'][k])}<br>poor at {lim[k]['worst']:g}, "
             f"target {lim[k]['best']:g}<br>desirability {g['desirabilities'][k]:.2f}, weight {g['weights'][k]:g}"
             for k in keys]
    fig = go.Figure(go.Bar(x=[1] * len(keys), y=labels, orientation="h", marker_color="#eef2ef",
                           hoverinfo="skip", width=0.55))
    fig.add_bar(x=[max(x, 0.008) for x in vals], y=labels, orientation="h", marker_color=SERIES[0], width=0.55,
                text=[f"{x:.2f}" for x in vals], textposition="outside", textfont=dict(color=TEXT, size=12),
                cliponaxis=False, hovertext=hover, hovertemplate="%{hovertext}<extra></extra>")
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(range=[0, 1.08], tickvals=[0, 0.25, 0.5, 0.75, 1], title_text="Desirability (0 = poor limit, 1 = target)",
                     title_font=dict(size=12, color=MUTED))
    fig.update_yaxes(autorange="reversed")
    return _layout(fig, 60 + 38 * len(keys))


def stage_figure(stages: dict, total_pmi: Optional[float] = None) -> Optional[go.Figure]:
    """One stacked bar: how much of the PMI comes from the reaction, the work-up and the purification."""
    return stages_figure([("PMI", stages)], row_labels=False)


def stages_figure(rows: list, row_labels: bool = True) -> Optional[go.Figure]:
    """One stacked bar per reaction (rows = [(label, by_stage)]): PMI by process stage."""
    totals = [sum(st.get(k, {}).get("pmi", 0.0) for k, *_ in STAGES) for _, st in rows]
    if not rows or max(totals) <= 0:
        return None
    labels = [_short(label) for label, _ in rows]
    fig = go.Figure()
    for key, name, colour, ink in STAGES:
        xs = [st.get(key, {}).get("pmi", 0.0) for _, st in rows]
        shares = [100 * x / t if t > 0 else 0 for x, t in zip(xs, totals)]
        fig.add_bar(x=xs, y=labels, orientation="h", name=name, width=0.6,
                    marker=dict(color=colour, line=dict(color="white", width=2)),
                    text=[f"{name} {p:.0f}%" if x / max(totals) >= 0.12 else "" for x, p in zip(xs, shares)],
                    textposition="inside", insidetextanchor="middle", textfont=dict(color=ink, size=12),
                    customdata=shares, hovertemplate=f"{name}: %{{x:,.0f}} kg/kg (%{{customdata:.0f}}%)<extra>%{{y}}</extra>")
    for label, t in zip(labels, totals):
        fig.add_annotation(x=t, y=label, text=f"<b>{t:,.0f}</b>", showarrow=False, xanchor="left", xshift=6,
                           font=dict(color=TEXT, size=12))
    _layout(fig, 110 + 46 * len(rows))
    fig.update_layout(barmode="stack", showlegend=True, margin=dict(t=34, b=36, l=8, r=48),
                      uniformtext=dict(minsize=11, mode="hide"),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, traceorder="normal",
                                  font=dict(size=12, color=TEXT)))
    fig.update_xaxes(title_text="Contribution to PMI (kg of input per kg of product)", title_font=dict(size=12, color=MUTED),
                     tickformat=",.0f", range=[0, 1.12 * max(totals)])
    fig.update_yaxes(showticklabels=row_labels, autorange="reversed")
    return fig


def _short(label: str, n: int = 34) -> str:
    """Label for Plotly (which reads a few HTML tags, links included): shortened and with < > & escaped."""
    label = label if len(label) <= n else label[:n - 1] + "…"
    return html.escape(label, quote=False)


def compare_desirability_figure(items: list) -> Optional[go.Figure]:
    """Grouped bars: the desirability of each criterion for each reaction (items = [(label, greenness)]).
    Colours follow the reaction, in a fixed order with the original first."""
    lim = config.load("scoring")["desirability"]
    keys = [k for k in lim if any(k in g["desirabilities"] for _, g in items)]
    if not keys or not items:
        return None
    ylab = [greenness._label(k) for k in keys]
    fig = go.Figure()
    for i, (label, g) in enumerate(items[:len(SERIES)]):
        d = g["desirabilities"]
        vals = [d.get(k) for k in keys]
        hover = [f"{greenness._fmt(k, g['values'][k])} (desirability {d[k]:.2f})" if k in d else "not available"
                 for k in keys]
        fig.add_bar(x=[max(v, 0.008) if v is not None else 0 for v in vals], y=ylab, orientation="h",
                    name=_short(label), marker_color=SERIES[i], hovertext=hover,
                    hovertemplate=f"{_short(label)}<br>%{{y}}: %{{hovertext}}<extra></extra>")
    _layout(fig, 90 + (16 + 14 * len(items)) * len(keys))
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08, showlegend=True, margin=dict(t=34, b=36, l=8, r=16),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, traceorder="normal",
                                  font=dict(size=12, color=TEXT)))
    fig.update_xaxes(range=[0, 1.02], tickvals=[0, 0.25, 0.5, 0.75, 1],
                     title_text="Desirability (0 = poor limit, 1 = target)", title_font=dict(size=12, color=MUTED))
    fig.update_yaxes(autorange="reversed")
    return fig


def mini_score(label: str, g: dict, colour: Optional[str] = None, note: str = "") -> str:
    """HTML: a heading with the reaction's series colour, its score and verdict."""
    word, sym, vcol = VERDICT[g["verdict"]]
    s = "–" if g["score"] is None else f"{g['score']:.2f}"
    key = f'<i class="sw" style="background:{colour}"></i>' if colour else ""
    return (f'<div class="gms-mini"><div class="h">{key}{_text(label)}</div>'
            f'<div class="row"><span class="n">{s}</span><span class="of">combined score</span>'
            f'<span class="pill" style="background:{vcol}">{sym} {html.escape(word)}</span></div>'
            + (f'<div class="note">{_text(note)}</div>' if note else "") + '</div>')


# --- diagnosis ------------------------------------------------------------------------------

# Finding type: label and colour (categorical slots in fixed order; the type is also written out).
FINDING_TYPES = {
    "mass": ("Mass", SERIES[0]), "hazard": ("Hazard", SERIES[1]),
    "efficiency": ("Efficiency", SERIES[2]), "process": ("Process", SERIES[3])}
FINDING_TYPE = {"mass_hotspot": "mass", "workup_share": "mass", "dilute_reaction": "mass", "excess_reagent": "mass",
                "hazard": "hazard", "wasteful_reagent": "efficiency", "low_yield": "efficiency",
                "chromatography": "process", "harsh_conditions": "process", "special_setup": "process"}


def finding_type(code: str) -> str:
    return FINDING_TYPE.get(code, "process")


def _signed2(g: float) -> str:
    """Gain with a sign, but a gain that rounds to zero reads 0.00, not +0.00 or -0.00."""
    return "0.00" if abs(g) < 0.005 else f"{g:+.2f}"


def impact_figure(findings: list, current: Optional[float]) -> Optional[go.Figure]:
    """One floating bar per finding: from the current combined score to the score after fixing only
    that problem. The verdict zones are shaded behind, so it is visible what no single fix achieves."""
    rows = [f for f in findings if f.greenness_gain is not None]
    if current is None or not rows:
        return None
    v = config.load("scoring")["verdict"]
    labels = [f"{i + 1}. {_short(f.title, 46)}" for i, f in enumerate(rows)]
    fig = go.Figure()
    for key, (name, colour) in FINDING_TYPES.items():
        idx = [i for i, f in enumerate(rows) if finding_type(f.code) == key]
        if not idx:
            continue
        gains = [rows[i].greenness_gain for i in idx]
        fig.add_bar(y=[labels[i] for i in idx], x=[g if abs(g) > 0.004 else 0.004 for g in gains],
                    base=[current] * len(idx), orientation="h", name=name, marker_color=colour, width=0.6,
                    text=[_signed2(g) for g in gains], textposition="outside", cliponaxis=False,
                    textfont=dict(color=TEXT, size=12),
                    customdata=[[current + g, html.escape(rows[i].what_if or "")] for i, g in zip(idx, gains)],
                    hovertemplate="%{y}<br>score %{base:.2f} → %{customdata[0]:.2f}<br>%{customdata[1]}<extra></extra>")
    top = max(current + max(0.0, f.greenness_gain) for f in rows)
    xmax = min(1.0, max(v["borderline_min"] + 0.08, top + 0.12))
    for x0, x1, colour in ((0, v["borderline_min"], "#f6dcda"), (v["borderline_min"], v["green_min"], "#f5e6c8"),
                           (v["green_min"], 1, "#d5eadf")):
        fig.add_vrect(x0=x0, x1=x1, fillcolor=colour, opacity=0.45, line_width=0, layer="below")
    fig.add_vline(x=current, line=dict(color=TEXT, width=2))
    fig.add_annotation(x=current, y=1, yref="paper", yanchor="bottom", text=f"now {current:.2f}", showarrow=False,
                       font=dict(size=12, color=TEXT))
    if v["borderline_min"] <= xmax:
        fig.add_annotation(x=v["borderline_min"], y=1, yref="paper", yanchor="bottom", text="borderline",
                           showarrow=False, xanchor="left", font=dict(size=11, color=MUTED))
    height = 150 + 34 * len(rows)
    _layout(fig, height)
    # legend under the axis title, so it never collides with the "now" and "borderline" labels on top
    fig.update_layout(barmode="overlay", showlegend=True, margin=dict(t=30, b=80, l=8, r=40),
                      legend=dict(orientation="h", y=-62 / (height - 110), yanchor="top", x=0,
                                  font=dict(size=12, color=TEXT), traceorder="normal"))
    fig.update_xaxes(range=[0, xmax], title_text="Combined score after fixing only this problem",
                     title_font=dict(size=12, color=MUTED))
    fig.update_yaxes(categoryorder="array", categoryarray=labels, autorange="reversed")
    return fig


def material_mass_figure(contributions: list, total_mass: float, hotspot_share: float) -> Optional[go.Figure]:
    """One bar per material (largest first), coloured by process stage; share of the input mass on
    each bar, hotspots (share >= hotspot_share) marked."""
    rows = sorted((c for c in contributions if c["mass_g"] > 0), key=lambda c: -c["mass_g"])
    if not rows or total_mass <= 0:
        return None
    stage = {k: (name, colour) for k, name, colour, _ in STAGES}
    names = [_short(c["name"] + (" (est.)" if c["estimated"] else ""), 36) for c in rows]
    fig = go.Figure()
    for key, (name, colour) in stage.items():
        idx = [i for i, c in enumerate(rows) if c["stage"] == key]
        if not idx:
            continue
        shares = [rows[i]["mass_g"] / total_mass for i in idx]
        fig.add_bar(y=[names[i] for i in idx], x=[rows[i]["pmi_contribution"] for i in idx], orientation="h",
                    name=name, marker_color=colour, width=0.62,
                    text=[f"<b>{100 * s:.0f}% · hotspot</b>" if s >= hotspot_share else f"{100 * s:.0f}%" for s in shares],
                    textposition="outside", cliponaxis=False, textfont=dict(color=TEXT, size=12),
                    customdata=[[rows[i]["mass_g"], 100 * s] for i, s in zip(idx, shares)],
                    hovertemplate="%{y}: %{x:,.0f} kg/kg, %{customdata[0]:.3g} g (%{customdata[1]:.0f}% of the input)<extra></extra>")
    _layout(fig, 90 + 28 * len(rows))
    fig.update_layout(barmode="overlay", showlegend=True, margin=dict(t=34, b=36, l=8, r=90),
                      legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, traceorder="normal",
                                  font=dict(size=12, color=TEXT)))
    fig.update_xaxes(title_text="Contribution to PMI (kg per kg of product)", title_font=dict(size=12, color=MUTED),
                     tickformat=",.0f")
    fig.update_yaxes(categoryorder="array", categoryarray=names, autorange="reversed")
    return fig


HAZARD_RAMP = ["#fbeae6", "#f4c4b8", "#e8907c", "#cf5a45", "#a8321f"]     # one hue, light to dark (1 -> 10)


def hazard_heatmap(hazards: list) -> Optional[go.Figure]:
    """Materials x (health, safety, environment), 1 (low) to 10 (severe); empty cells = no data."""
    rows = [h for h in hazards if any(h.get(k) is not None for k in ("health", "safety", "environment"))]
    if not rows:
        return None
    rows.sort(key=lambda h: -(h.get("worst") or 0))
    cols = [("health", "Health"), ("safety", "Safety"), ("environment", "Environ.")]
    z = [[h.get(k) for k, _ in cols] for h in rows]
    names = [_short(h["name"], 30) for h in rows]
    text = [[("" if v is None else f"{v:g}") for v in r] for r in z]
    scale = [[i / (len(HAZARD_RAMP) - 1), c] for i, c in enumerate(HAZARD_RAMP)]
    fig = go.Figure(go.Heatmap(z=z, x=[c for _, c in cols], y=names, zmin=1, zmax=10, colorscale=scale, xgap=2, ygap=2,
                               text=text, texttemplate="%{text}", hoverongaps=False, showscale=True,
                               colorbar=dict(title=dict(text="score", font=dict(size=11, color=MUTED)), thickness=10,
                                             len=0.8, tickvals=[1, 4, 7, 10], tickfont=dict(size=11, color=MUTED)),
                               hovertemplate="%{y} · %{x}: %{z}<extra></extra>"))
    # dark cells get white numbers; light cells keep the text colour
    fig.update_traces(textfont=dict(size=12))
    for i, r in enumerate(z):
        for j, v in enumerate(r):
            if v is not None and v >= 7:
                fig.add_annotation(x=cols[j][1], y=names[i], text=f"<b>{v:g}</b>", showarrow=False,
                                   font=dict(color="white", size=12))
                text[i][j] = ""
    fig.data[0].text = text
    _layout(fig, 70 + 30 * len(rows))
    fig.update_layout(margin=dict(t=8, b=10, l=8, r=8))
    fig.update_xaxes(side="top", showgrid=False, linecolor="rgba(0,0,0,0)", tickfont=dict(color=TEXT), tickangle=0)
    fig.update_yaxes(autorange="reversed")
    return fig
