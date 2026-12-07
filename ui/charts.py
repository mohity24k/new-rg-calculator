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
