"""Page 3: which material or step causes the problem, and what fixing it would gain."""

import pandas as pd
import streamlit as st

from gms import config, diagnosis
from gms.metrics import registry
from ui import charts
from ui import components as ui
from ui import state
from ui.scheme import text

state.init()
ss = st.session_state
st.title("Diagnosis")
a = state.need_reaction()
if a is None:
    st.stop()
r, score, findings, cands = a["reaction"], a["score"], a["findings"], a["candidates"]
g = score.greenness
st.markdown('<div class="gms-sub">Where the mass, the hazard and the penalty points come from, and what fixing each '
            'problem would be worth. Each gain is computed: an idealised fix is applied to a copy of the reaction and '
            'the calculator runs again. Real alternatives are on the next page.</div>', unsafe_allow_html=True)

total = score.totals["total_input_mass_g"]
hot_share = config.load("diagnosis")["mass_hotspot"]["min_share_of_input"]

# --- 1. summary tiles -------------------------------------------------------------------------
contrib = [c for c in score.contributions if c["mass_g"] > 0]
top_mass = max(contrib, key=lambda c: c["mass_g"]) if contrib and total > 0 else None
haz = [h for h in score.hazards if h.get("worst") is not None]
top_haz = max(haz, key=lambda h: h["worst"]) if haz else None
top_fix = max((f for f in findings if f.greenness_gain is not None), key=lambda f: f.greenness_gain, default=None)
dim = {"health": "health", "safety": "safety", "environment": "environment"}


def tile(label: str, value: str, note: str, colour: str) -> str:
    return (f'<div class="gms-tile" style="border-top-color:{colour}"><div class="l">{text(label)}</div>'
            f'<div class="v">{text(value)}</div><div class="n">{text(note)}</div></div>')


tiles = []
if top_mass:
    tiles.append(tile("Biggest mass hotspot", top_mass["name"],
                      f"{100 * top_mass['mass_g'] / total:.0f}% of the input mass ({top_mass['stage']})", charts.SERIES[0]))
if top_haz:
    worst_dim = max(dim, key=lambda k: top_haz.get(k) or 0)
    tiles.append(tile("Worst hazard", top_haz["name"], f"{worst_dim} {top_haz['worst']:g} of 10", charts.SERIES[1]))
if top_fix:
    tiles.append(tile("Most valuable single fix", top_fix.targets[0] if top_fix.targets else top_fix.title,
                      f"combined score {g['score']:.2f} → {g['score'] + top_fix.greenness_gain:.2f}"
                      if g["score"] is not None else top_fix.title, charts.SERIES[2]))
if tiles:
    st.markdown(f'<div class="gms-tiles">{"".join(tiles)}</div>', unsafe_allow_html=True)

# --- 2. what each fix is worth ----------------------------------------------------------------
st.subheader("What each fix is worth")
if not findings:
    st.success("No finding was raised with the thresholds in config/diagnosis.yaml.")
else:
    fig = charts.impact_figure(findings, g["score"])
    if fig is not None:
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.caption("Each bar starts at the current combined score and ends at the score after fixing only that "
                   "problem (idealised). The gains overlap, so they cannot be added up.")

# --- 3. where the mass goes, 4. hazard map ----------------------------------------------------
left, right = st.columns([1.45, 1], gap="large")
with left:
    st.subheader("Where the input mass goes")
    fig = charts.material_mass_figure(score.contributions, total, hot_share)
    if fig is None:
        st.info("The mass breakdown needs the masses of the inputs and of the product.")
    else:
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        bd = diagnosis.stage_breakdown(score)["by_stage"]
        st.caption("By stage: " + ", ".join(f"{k} {100 * v['mass_g'] / total:.0f}%" for k, v in bd.items())
                   + f". A material is a hotspot at {100 * hot_share:.0f}% of the input mass or more.")
with right:
    st.subheader("Hazard map")
    fig = charts.hazard_heatmap(score.hazards)
    if fig is None:
        st.info("No hazard data for these materials.")
    else:
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.caption("Hazard scores from the GHS statements, 1 (low) to 10 (severe); empty = no data. "
                   "Details on the Score card.")

# --- 5. findings ------------------------------------------------------------------------------
st.subheader("Findings")
st.caption(f"Now: PMI {ui.fmt(score.metrics.get('pmi'))}, EcoScale {ui.fmt(score.metrics.get('ecoscale'))}, "
           f"combined score {ui.fmt(g['score'])} ({g['label']}). Sorted by the gain in the combined score.")
types = [k for k in charts.FINDING_TYPES if any(charts.finding_type(f.code) == k for f in findings)]
shown_types = st.pills("Show", types, selection_mode="multi", default=types,
                       format_func=lambda k: charts.FINDING_TYPES[k][0], key="finding_filter") if types else []

KEY_METRICS = ("pmi", "e_factor", "rme", "ae", "ecoscale", "hazmat")


def chip(label: str, before, after, better: bool) -> str:
    cls = "up" if better else "down"
    return (f'<span class="gms-delta {cls}">{text(label)} <b>{text(ui.fmt(before))}</b> → '
            f'<b>{text(ui.fmt(after))}</b></span>')


for i, f in enumerate(findings):
    kind = charts.finding_type(f.code)
    if kind not in (shown_types or []):
        continue
    tname, tcol = charts.FINDING_TYPES[kind]
    with st.container(border=True):
        gain = (f'<span class="gain">{f.greenness_gain:+.2f}</span>' if f.greenness_gain is not None else "")
        st.markdown(f'<div class="gms-find"><span class="rank">{i + 1}</span>'
                    f'<span class="type" style="background:{tcol}">{tname}</span>'
                    f'<span class="t">{text(f.title)}</span>{gain}</div>', unsafe_allow_html=True)
        st.write(ui.md(f.detail))
        chips = []
        if f.greenness_gain is not None and g["score"] is not None:
            chips.append(chip("Score", g["score"], g["score"] + f.greenness_gain, f.greenness_gain > 0))
        for k in KEY_METRICS:
            ch = f.gains.get(k)
            if ch is None or abs(ch) < 1e-9 or len(chips) >= 5:
                continue
            chips.append(chip(registry.get(k).short, score.metrics.get(k), f.after.get(k), ch > 0))
        if chips:
            st.markdown('<div class="gms-deltas">' + "".join(chips) + "</div>", unsafe_allow_html=True)
        st.markdown(f"**What if:** {ui.md(f.what_if)}")
        st.caption(f"Verdict after this fix alone: {f.verdict_after}. The fix is an idealised target, not a suggestion.")
        related = [c for c in cands if c.target in f.targets]
        ok = [c for c in related if c.status == "passed"]
        c1, c2 = st.columns([1, 2])
        if related:
            label = (f"See {len(ok)} alternative{'s' if len(ok) != 1 else ''} for this" if ok
                     else f"See why the {len(related)} alternative{'s' if len(related) != 1 else ''} failed")
            if c1.button(label, key=f"alt_{i}", icon=":material/swap_horiz:"):
                ss["alt_focus"] = list(f.targets)
                st.switch_page("ui/pages/alternatives.py")
        rows = []
        for k, change in f.gains.items():
            if change is None or abs(change) < 1e-9:
                continue
            m = registry.get(k)
            rows.append({"Metric": m.label, "Now": score.metrics.get(k), "After the fix": f.after.get(k),
                         "Gain": ui.signed(change), "Unit": m.unit})
        if rows:
            with c2.popover("All metric changes", width="stretch"):
                st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                             column_config={"Now": st.column_config.NumberColumn(format="%.4g"),
                                            "After the fix": st.column_config.NumberColumn(format="%.4g")})
st.page_link("ui/pages/alternatives.py", label="Next: greener alternatives", icon=":material/swap_horiz:")
ui.disclaimer()
