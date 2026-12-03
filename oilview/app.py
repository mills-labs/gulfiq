"""oilview Streamlit app: Gulf of America production explorer over BSEE OGOR-A data.

Run:  .venv/bin/streamlit run oilview/app.py
"""
from __future__ import annotations

import pathlib
import sys

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from oilview import queries as q  # noqa: E402

# Colour by fluid: oil green, gas red, water blue. Series within a panel are shades of the panel's hue.
FLUID_COLOURS = {
    "oil_bbl": "#008300", "boe": "#008300",
    "gas_mcf": "#e34948", "inj_gas_mcf": "#e34948",
    "water_bbl": "#2a78d6", "inj_water_bbl": "#2a78d6",
    "inj_other": "#6b6a66",
    # lease-level fluids
    "condensate_bbl": "#008300", "gas_well_gas_mcf": "#e34948", "oil_well_gas_mcf": "#e34948",
}
DEFAULT_COLOUR = "#2a78d6"
OTHER_COLOUR = "#9a9992"
INK_SECONDARY = "#52514e"
GRID = "#e6e5e1"
SURFACE = "#fcfcfb"
MAX_SERIES = 8
TIMELINES = {"monthly": "Monthly", "annual": "Annual"}
VALUE_MODES = {"total": "Period total", "daily": "Daily average"}

st.set_page_config(page_title="oilview", layout="wide")


@st.cache_resource
def get_con():
    return q.connect()


@st.cache_data(show_spinner=False)
def options(column: str) -> list[str]:
    return q.distinct_values(get_con(), column)


@st.cache_data(show_spinner=False)
def code_table(table: str, key: str, desc: str) -> dict[str, str]:
    rows = get_con().execute(f"SELECT {key}, {desc} FROM {table} ORDER BY 1").fetchall()
    return {k: v for k, v in rows}


def fmt(n) -> str:
    if n is None or pd.isna(n):
        return "–"
    n = float(n)
    for unit, div in (("bn", 1e9), ("M", 1e6), ("k", 1e3)):
        if abs(n) >= div:
            return f"{n / div:,.2f} {unit}"
    return f"{n:,.0f}"


def period_fmt(timeline: str) -> str:
    return "%Y" if timeline == "annual" else "%Y-%m"


def shades(base_hex: str, n: int) -> list[str]:
    """n shades of one hue, darkest first, for ranking series within a panel. One series keeps the base colour.

    Shades run from the base darkened by 30% to the base mixed 70% toward white, so they stay muted.
    """
    if n <= 1:
        return [base_hex]
    base = [int(base_hex[i:i + 2], 16) for i in (1, 3, 5)]
    dark = [c * 0.7 for c in base]
    light = [c + (255 - c) * 0.7 for c in base]
    out = []
    for i in range(n):
        t = i / (n - 1)
        rgb = [round(d + (l - d) * t) for d, l in zip(dark, light)]
        out.append("#{:02x}{:02x}{:02x}".format(*rgb))
    return out


def series_colours(fluid: str, order: list[str]) -> dict[str, str]:
    base = FLUID_COLOURS.get(fluid, DEFAULT_COLOUR)
    named = [n for n in order if n != "Other"]
    colours = dict(zip(named, shades(base, len(named))))
    if "Other" in order:
        colours["Other"] = OTHER_COLOUR
    return colours


def fluid_panels(df: pd.DataFrame, order: list[str], fluids: list[str], labels: dict[str, str],
                 stacked: bool, timeline: str) -> go.Figure:
    """One panel per fluid, shared x axis, one legend. Bars with zero spacing; series keep the same colour in every panel."""
    n = len(fluids)
    fig = make_subplots(rows=n, cols=1, shared_xaxes=True, vertical_spacing=0.22 / max(n, 1),
                        subplot_titles=[labels[f] for f in fluids])
    x_title = "Year" if timeline == "annual" else "Month"
    show_legend = order != ["Total"]
    for r, fluid in enumerate(fluids, start=1):
        colours = series_colours(fluid, order)
        legend_id = "legend" if r == 1 else f"legend{r}"
        for name in order:
            sub = df[df["series"] == name].sort_values("period")
            fig.add_trace(go.Bar(
                x=sub["period"], y=sub[fluid], name=name, legend=legend_id, showlegend=show_legend,
                marker=dict(color=colours[name], line=dict(width=0)),
                hovertemplate="%{y:,.0f}<extra>%{fullData.name}</extra>",
            ), row=r, col=1)
        # Every panel keeps its own axis titles and tick labels so it can be cropped and pasted on its own.
        fig.update_yaxes(title_text=labels[fluid], gridcolor=GRID, zeroline=False, color=INK_SECONDARY,
                         tickformat="~s", row=r, col=1)
        fig.update_xaxes(title_text=x_title, showticklabels=True, showgrid=False, color=INK_SECONDARY,
                         tickformat="%Y" if timeline == "annual" else "%b %Y", row=r, col=1)
    fig.update_layout(
        height=max(400, 300 * n), margin=dict(l=10, r=10, t=30, b=10),
        plot_bgcolor=SURFACE, paper_bgcolor="rgba(0,0,0,0)", hovermode="x unified",
        barmode="stack" if stacked else "group", bargap=0, bargroupgap=0,
        font=dict(color=INK_SECONDARY),
    )
    # One legend per panel, placed beside it, so a cropped panel keeps its own key.
    for r in range(1, n + 1):
        yaxis = fig.layout["yaxis" if r == 1 else f"yaxis{r}"]
        legend_id = "legend" if r == 1 else f"legend{r}"
        fig.layout[legend_id] = dict(x=1.01, xanchor="left", y=yaxis.domain[1], yanchor="top",
                                     font=dict(color=INK_SECONDARY, size=11), tracegroupgap=2)
    for ann in fig.layout.annotations:
        ann.update(x=0, xanchor="left", font=dict(size=13, color=INK_SECONDARY))
    return fig


def controls(prefix: str, default_timeline: str = "monthly") -> tuple[str, bool]:
    """Timeline and value-mode controls shown above charts and tables."""
    c1, c2, _ = st.columns([1, 1, 3])
    timeline = c1.radio("Timeline", list(TIMELINES), format_func=TIMELINES.get, horizontal=True,
                        index=list(TIMELINES).index(default_timeline), key=f"{prefix}_timeline")
    mode = c2.radio("Values", list(VALUE_MODES), format_func=VALUE_MODES.get, horizontal=True, key=f"{prefix}_values",
                    help="Daily average divides each period's volume by its calendar days (not days on production).")
    return timeline, mode == "daily"


# ---------------------------------------------------------------- sidebar
con = get_con()
ymin, ymax = q.year_bounds(con)

with st.sidebar:
    st.title("oilview")
    st.caption("BSEE OGOR-A well-completion production, Gulf of America federal OCS")

    years = st.slider("Years", ymin, ymax, (max(ymin, ymax - 10), ymax), key="years")

    st.subheader("Grouping")
    level = st.selectbox("Aggregate to", [k for k in q.GROUPS if k != "operator"],
                         format_func=lambda k: q.GROUPS[k][0], key="level")
    split_operator = st.toggle("Split by operator", value=False, key="split_operator",
                               help="Adds the reporting operator as a series dimension on top of the level above.")
    stacked = st.toggle("Stacked bars", value=True, key="stacked", help="Off: series side by side in each period.")
    max_series = st.slider("Series shown before folding into Other", 1, MAX_SERIES, MAX_SERIES, key="max_series")
    rank_fluid = st.selectbox("Rank series by", q.FLUID_COLS, index=q.FLUID_COLS.index("boe"),
                              format_func=lambda k: q.FLUIDS[k][0], key="rank_fluid",
                              help="Decides which series are kept before the rest fold into Other.")

    st.subheader("Filters")
    area_names = code_table("dim_area", "area_code", "area_name")
    areas = st.multiselect("Area", options("area_code"), format_func=lambda c: f"{c} {area_names.get(c, '')}", key="areas")
    field_labels = code_table("dim_field", "field_code", "field_label")
    fields = st.multiselect("Field", options("field_code"), format_func=lambda c: field_labels.get(c, c), key="fields")
    units = st.multiselect("Unit agreement", options("unit_agreement_number"), key="units")
    operators = st.multiselect("Operator", options("operator_name"), key="operators")
    leases = st.multiselect("Lease", options("lease_number"), key="leases")
    api_prefix = st.text_input("API well number starts with", "", key="api_prefix",
                               help="10 digits selects a well, 12 a borehole")
    product_desc = code_table("dim_product_code", "product_code", "product_desc")
    product_codes = st.multiselect("Product code", list(product_desc), format_func=lambda c: f"{c} {product_desc[c]}",
                                   key="product_codes")
    status_desc = code_table("dim_well_status", "well_status_code", "well_status_desc")
    statuses = st.multiselect("Well status", list(status_desc), format_func=lambda c: f"{c} {status_desc[c]}", key="statuses")
    exclude_zero = st.toggle("Exclude zero-volume completion-months", value=False, key="exclude_zero")
    exclude_x01 = st.toggle("Exclude interval code X01 rows", value=False, key="exclude_x01",
                            help="BSEE's published OGOR-A PDF reports omit rows with production interval code X01. "
                                 "The delimited files include them. See Data notes.")

filters = q.Filters(
    year_from=years[0], year_to=years[1], areas=areas, fields=fields, units=units, operators=operators,
    leases=leases, api_prefix=api_prefix, product_codes=product_codes, well_status_codes=statuses,
    exclude_zero=exclude_zero, exclude_x01=exclude_x01,
)
group_keys = ([] if level == "none" else [level]) + (["operator"] if split_operator else [])

# ---------------------------------------------------------------- headline
TILE_CSS = """
<style>
.ov-tile {padding: 0.2rem 0 0.4rem 0;}
.ov-tile .ov-label {font-size: 0.8rem; color: #52514e; line-height: 1.2; white-space: normal;}
.ov-tile .ov-value {font-size: 1.45rem; font-weight: 600; color: #0b0b0b; line-height: 1.3;
                    white-space: nowrap; overflow: visible;}
</style>
"""
st.markdown(TILE_CSS, unsafe_allow_html=True)


def tile(col, label: str, value: str) -> None:
    col.markdown(f'<div class="ov-tile"><div class="ov-label">{label}</div>'
                 f'<div class="ov-value">{value}</div></div>', unsafe_allow_html=True)


t = q.totals(con, filters)
cols = st.columns(7)
for col, key in zip(cols[:5], q.DEFAULT_FLUIDS):
    tile(col, q.fluid_label(key), fmt(t[key]))
tile(cols[5], "Boreholes", f"{int(t['boreholes']):,}")
tile(cols[6], "Operators", f"{int(t['operators']):,}")
if t["rows"]:
    st.caption(f"Period totals for {int(t['rows']):,} completion-months in selection, {int(t['first_month'])} to "
               f"{int(t['last_month'])}. Latest data month in database: {ymax}. 2026 is a partial year.")

tab_chart, tab_rank, tab_wells, tab_fields, tab_history, tab_notes = st.tabs(
    ["Production", "Ranking", "Wells", "Fields", "Lease history 1947+", "Data notes"])

# ---------------------------------------------------------------- production chart
with tab_chart:
    timeline, daily = controls("prod")
    fluids = st.multiselect("Fluids", q.FLUID_COLS, default=q.DEFAULT_FLUIDS,
                            format_func=lambda k: q.FLUIDS[k][0], key="fluids")
    df = q.timeseries(con, filters, timeline, group_keys)
    if df.empty or not fluids:
        st.info("No rows match the current filters." if df.empty else "Select at least one fluid.")
    else:
        if daily:
            df = q.to_daily_rate(df, timeline, q.FLUID_COLS)
        folded, order = q.fold_series(df, rank_fluid, q.FLUID_COLS, max_series=max_series)
        labels = {f: q.fluid_label(f, daily) for f in q.FLUID_COLS}
        n_series = df["series"].nunique()
        st.caption(f"{n_series:,} series in selection, showing top {min(n_series, max_series)} by {q.FLUIDS[rank_fluid][0]}"
                   + (" and Other" if n_series > max_series else "")
                   + f". {VALUE_MODES['daily' if daily else 'total']}, {TIMELINES[timeline].lower()}.")
        st.plotly_chart(fluid_panels(folded, order, fluids, labels, stacked, timeline), width="stretch")

        table = folded[["period", "series"] + fluids].copy()
        table["period"] = table["period"].dt.strftime(period_fmt(timeline))
        table = table.rename(columns=labels)
        if n_series == 1 and order == ["Total"]:
            table = table.drop(columns="series").set_index("period")
        else:
            table["series"] = pd.Categorical(table["series"], categories=order, ordered=True)
            table = table.sort_values(["period", "series"]).set_index(["period", "series"])
        st.dataframe(table.style.format("{:,.0f}"), width="stretch", height=420)

        full = df[["period", "series"] + q.FLUID_COLS].copy()
        full["period"] = full["period"].dt.strftime(period_fmt(timeline))
        st.download_button("Download all series and fluids as CSV", full.to_csv(index=False).encode(),
                           f"oilview_{timeline}_{'daily' if daily else 'total'}.csv", "text/csv")

# ---------------------------------------------------------------- ranking
with tab_rank:
    c1, c2, c3, c4 = st.columns([1, 1, 1, 2])
    rank_level = c1.selectbox("Rank", [k for k in q.GROUPS if k != "none"],
                              format_func=lambda k: q.GROUPS[k][0], index=0, key="rank_level")
    rank_by = c2.selectbox("By", q.FLUID_COLS, index=0, format_func=lambda k: q.FLUIDS[k][0], key="rank_by")
    top_n = c3.slider("Top N", 5, 100, 25, key="rank_n")
    rank_mode = c4.radio("Values", list(VALUE_MODES), format_func=VALUE_MODES.get, horizontal=True, key="rank_values",
                         help="Daily average divides each row's total by the calendar days from its first to its "
                              "last reported month in the selection.")
    rk = q.ranking(con, filters, rank_level, rank_by, top_n)
    if not rk.empty:
        rank_daily = rank_mode == "daily"
        if rank_daily:
            days = rk.apply(lambda r: q.period_days(r["first_month"], r["last_month"]), axis=1).replace(0, pd.NA)
            for c in q.FLUID_COLS:
                rk[c] = rk[c] / days
        labels = {f: q.fluid_label(f, rank_daily) for f in q.FLUID_COLS}
        fig = go.Figure(go.Bar(
            x=rk[rank_by], y=rk["name"], orientation="h",
            marker=dict(color=FLUID_COLOURS.get(rank_by, DEFAULT_COLOUR), line=dict(width=0)),
            hovertemplate="%{x:,.0f}<extra>%{y}</extra>",
        ))
        fig.update_layout(height=max(300, 22 * len(rk)), margin=dict(l=10, r=10, t=10, b=10), bargap=0,
                          plot_bgcolor=SURFACE, paper_bgcolor="rgba(0,0,0,0)",
                          yaxis=dict(title=q.GROUPS[rank_level][0], autorange="reversed", color=INK_SECONDARY),
                          xaxis=dict(title=labels[rank_by], gridcolor=GRID, color=INK_SECONDARY, tickformat="~s"),
                          font=dict(color=INK_SECONDARY))
        st.plotly_chart(fig, width="stretch")
        show = rk.rename(columns=labels)
        st.dataframe(show.style.format({labels[c]: "{:,.0f}" for c in q.FLUID_COLS}), width="stretch")
        st.download_button("Download ranking as CSV", show.to_csv(index=False).encode(), "oilview_ranking.csv", "text/csv")

# ---------------------------------------------------------------- wells
with tab_wells:
    w = q.wells(con, filters)
    st.caption(f"{len(w):,} boreholes in selection (capped at 5,000), ordered by oil, period totals. "
               "Location and depth come from the BSEE borehole master.")
    located = w.dropna(subset=["lat", "lon"])
    if not located.empty:
        st.map(located.rename(columns={"lat": "latitude", "lon": "longitude"}), size=20, color=DEFAULT_COLOUR)
    labels = {f: q.fluid_label(f) for f in q.FLUID_COLS}
    show = w.rename(columns=labels)
    st.dataframe(show.style.format({**{labels[c]: "{:,.0f}" for c in q.FLUID_COLS},
                                    "water_depth_ft": "{:,.0f}", "total_md_ft": "{:,.0f}"}),
                 width="stretch", height=420)
    st.download_button("Download wells as CSV", show.to_csv(index=False).encode(), "oilview_wells.csv", "text/csv")

# ---------------------------------------------------------------- fields lookup
with tab_fields:
    fl = con.execute("SELECT * FROM field_lookup").df()
    if fl.empty or "display_name" not in fl.columns or len(fl) == 0:
        st.info("Field lookup not built yet. Run oilview/build_field_lookup.py and then oilview/ingest.py.")
    else:
        st.caption("One row per BSEE field code in the production record. Operator is inferred from the operators "
                   "reporting against the field's leases in the latest 24 months of its record, and checked against "
                   "public sources for the larger and deepwater fields. Sources and confidence are in the table.")
        c1, c2, c3 = st.columns([2, 1, 1])
        search = c1.text_input("Search name, code, operator or lease", "", key="field_search")
        only_named = c2.toggle("Only fields with a common name", value=False, key="field_only_named")
        only_checked = c3.toggle("Only web-checked", value=False, key="field_only_checked")
        view = fl
        if search:
            needle = search.lower()
            mask = view[["field_code", "display_name", "operator_inferred", "leases", "common_name", "alt_names"]].fillna("") \
                .apply(lambda col: col.str.lower().str.contains(needle, regex=False)).any(axis=1)
            view = view[mask]
        if only_named:
            view = view[view["has_common_name"] == "yes"]
        if only_checked:
            view = view[view["web_checked"] == "yes"]
        if fields:
            view = view[view["field_code"].isin(fields)]
        show_cols = ["field_code", "display_name", "name_basis", "alt_names", "operator_inferred", "operator_basis",
                     "operator_alternative", "operator_agrees_bsee_deepwater", "confidence", "first_year", "last_year", "cum_oil_bbl",
                     "cum_gas_mcf", "max_water_depth_ft", "n_leases", "leases", "dq_operators",
                     "bsee_discovery_date", "bsee_first_prod_date", "discovery_year", "first_production_year",
                     "name_source", "operator_source", "notes"]
        show = view[[c for c in show_cols if c in view.columns]].copy()
        for c in ("cum_oil_bbl", "cum_gas_mcf", "max_water_depth_ft"):
            if c in show.columns:
                show[c] = pd.to_numeric(show[c], errors="coerce")
        st.caption(f"{len(show):,} of {len(fl):,} fields")
        st.dataframe(show.style.format({"cum_oil_bbl": "{:,.0f}", "cum_gas_mcf": "{:,.0f}", "max_water_depth_ft": "{:,.0f}"},
                                       na_rep=""), width="stretch", height=560)
        st.download_button("Download full field lookup as CSV", fl.to_csv(index=False).encode(),
                           "oilview_field_lookup.csv", "text/csv")

# ---------------------------------------------------------------- lease history
with tab_history:
    st.caption("BSEE lease-level monthly production, 1947 to present. Lease level only; the well-level "
               "OGOR-A record starts in 1996 and has no injection data at lease level. "
               "The lease filter in the sidebar applies here; other filters do not.")
    h_years = st.slider("Years", 1947, ymax, (1947, ymax), key="hist_years")
    h_timeline, h_daily = controls("hist", default_timeline="annual")
    h = q.lease_history(con, h_years[0], h_years[1], leases, h_timeline)
    if not h.empty:
        lease_cols = list(q.LEASE_FLUIDS)
        if h_daily:
            h = q.to_daily_rate(h, h_timeline, lease_cols)
        labels = {k: f"{n} ({u}{'/d' if h_daily else ''})" for k, (n, u) in q.LEASE_FLUIDS.items()}
        hs = h.assign(series="All selected leases")
        st.plotly_chart(fluid_panels(hs, ["All selected leases"], lease_cols, labels, True, h_timeline), width="stretch")
        show = h.copy()
        show["period"] = show["period"].dt.strftime(period_fmt(h_timeline))
        show = show.rename(columns=labels).set_index("period")
        st.dataframe(show.style.format({c: "{:,.0f}" for c in show.columns}), width="stretch", height=360)
        st.download_button("Download lease history as CSV", show.to_csv().encode(), "oilview_lease_history.csv", "text/csv")

# ---------------------------------------------------------------- notes
with tab_notes:
    st.markdown(pathlib.Path(__file__).with_name("DATA_NOTES.md").read_text())
