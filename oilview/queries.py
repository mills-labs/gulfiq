"""Query layer for oilview. Pure functions that build and run DuckDB SQL.

All aggregation happens in DuckDB; pandas receives only the aggregated result.
"""
from __future__ import annotations

import dataclasses
import pathlib
from typing import Sequence

import duckdb
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "oilview.duckdb"

GAS_TO_BOE_MCF = 6.0  # thousand cubic feet of gas per barrel of oil equivalent

# Fluids: key -> (label, unit, SQL sum expression over production rows). Order is display order.
FLUIDS = {
    "oil_bbl": ("Oil", "bbl", "sum(oil_bbl)"),
    "gas_mcf": ("Gas", "mcf", "sum(gas_mcf)"),
    "water_bbl": ("Produced water", "bbl", "sum(water_bbl)"),
    "inj_water_bbl": ("Injected water", "bbl", "sum(inj_water_bbl)"),
    "inj_gas_mcf": ("Injected gas", "mcf", "sum(inj_gas_mcf)"),
    "inj_other": ("Other injection", "unit as reported", "sum(inj_other)"),
    "boe": ("BOE", f"bbl, gas at {GAS_TO_BOE_MCF:g} mcf/bbl", f"sum(oil_bbl) + sum(gas_mcf) / {GAS_TO_BOE_MCF}"),
}
DEFAULT_FLUIDS = ["oil_bbl", "gas_mcf", "water_bbl", "inj_water_bbl", "inj_gas_mcf"]
FLUID_COLS = list(FLUIDS)


def fluid_label(key: str, daily: bool = False) -> str:
    name, unit, _ = FLUIDS[key]
    return f"{name} ({unit}{'/d' if daily else ''})"


# Grouping levels: key -> (label, SQL expression for the group key, SQL expression for display label)
GROUPS = {
    "none": ("Total", None, None),
    "operator": ("Operator", "p.operator_name", "p.operator_name"),
    "field": ("Field", "p.field_code", "coalesce(f.field_label, p.field_code, '(no field)')"),
    "unit": ("Unit agreement", "coalesce(p.unit_agreement_number, '(no unit)')", "coalesce(p.unit_agreement_number, '(no unit)')"),
    "lease": ("Lease", "p.lease_number", "p.lease_number"),
    "area": ("Area", "p.area_code", "coalesce(a.area_name, p.area_code)"),
    "well": ("Well (API 10)", "p.api10", "p.api10"),
    "borehole": ("Borehole (API 12)", "p.api12", "p.api12"),
    "completion": ("Completion", "p.api12 || ' ' || p.completion_name", "p.api12 || ' ' || p.completion_name"),
}


@dataclasses.dataclass
class Filters:
    year_from: int = 1996
    year_to: int = 2100
    areas: Sequence[str] = ()
    fields: Sequence[str] = ()
    units: Sequence[str] = ()
    operators: Sequence[str] = ()
    leases: Sequence[str] = ()
    api_prefix: str = ""          # matches api12 LIKE prefix%
    product_codes: Sequence[str] = ()
    well_status_codes: Sequence[str] = ()
    exclude_zero: bool = False    # drop completion-months with no oil, gas, water or injection
    exclude_x01: bool = False     # drop prod_interval_code X01 rows (omitted from BSEE's OGOR-A PDF reports)

    def where(self) -> tuple[str, list]:
        clauses = ["p.prod_year BETWEEN ? AND ?"]
        params: list = [self.year_from, self.year_to]
        for col, vals in (("p.area_code", self.areas), ("p.field_code", self.fields),
                          ("p.unit_agreement_number", self.units), ("p.operator_name", self.operators),
                          ("p.lease_number", self.leases), ("p.product_code", self.product_codes),
                          ("p.well_status_code", self.well_status_codes)):
            if vals:
                clauses.append(f"{col} IN ({', '.join('?' for _ in vals)})")
                params.extend(vals)
        if self.api_prefix:
            clauses.append("p.api12 LIKE ?")
            params.append(self.api_prefix.strip() + "%")
        if self.exclude_zero:
            clauses.append("(p.oil_bbl > 0 OR p.gas_mcf > 0 OR p.water_bbl > 0 OR p.injection_volume > 0)")
        if self.exclude_x01:
            clauses.append("coalesce(p.prod_interval_code, '') <> 'X01'")
        return " AND ".join(clauses), params


def connect(path: pathlib.Path = DB_PATH) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(path), read_only=True)


def _source(timeline: str, filters: Filters) -> str:
    # The annual pre-aggregate only exists at the (year, lease, api12, completion, field, area, unit,
    # operator, product) grain, so it cannot serve well-status or row-level filters, or monthly output.
    if timeline == "annual" and not filters.well_status_codes and not filters.exclude_zero and not filters.exclude_x01:
        return "production_annual"
    return "production"


def _period_expr(timeline: str) -> str:
    return "make_date(p.prod_year, 1, 1)" if timeline == "annual" else "p.prod_date"


def _joins(group_keys: Sequence[str]) -> str:
    joins = []
    if "field" in group_keys:
        joins.append("LEFT JOIN dim_field f ON f.field_code = p.field_code")
    if "area" in group_keys:
        joins.append("LEFT JOIN dim_area a ON a.area_code = p.area_code")
    return "\n".join(joins)


def _fluid_select() -> str:
    return ", ".join(f"{expr} AS {key}" for key, (_, _, expr) in FLUIDS.items())


def timeseries(con: duckdb.DuckDBPyConnection, filters: Filters, timeline: str,
               group_keys: Sequence[str]) -> pd.DataFrame:
    """Return one row per (period, series) with every fluid as a column.

    group_keys: zero or more of GROUPS keys other than 'none'. Several keys are combined into one
    series label joined by ' | ' (this is how the operator split is applied on top of another level).
    """
    group_keys = [g for g in group_keys if g != "none"]
    source = _source(timeline, filters)
    where, params = filters.where()
    if group_keys:
        label_exprs = [GROUPS[g][2] for g in group_keys]
        series_expr = " || ' | ' || ".join(f"coalesce({e}, '(blank)')" for e in label_exprs)
    else:
        series_expr = "'Total'"
    sql = f"""
        SELECT {_period_expr(timeline)} AS period, {series_expr} AS series, {_fluid_select()}
        FROM {source} p
        {_joins(group_keys)}
        WHERE {where}
        GROUP BY 1, 2
        ORDER BY 1, 2
    """
    df = con.execute(sql, params).df()
    df["period"] = pd.to_datetime(df["period"])
    return df


def totals(con: duckdb.DuckDBPyConnection, filters: Filters) -> dict:
    where, params = filters.where()
    row = con.execute(f"""
        SELECT {_fluid_select()},
               count(DISTINCT api12) AS boreholes, count(DISTINCT api10) AS wells,
               count(DISTINCT lease_number) AS leases, count(DISTINCT operator_num) AS operators,
               count(DISTINCT field_code) AS fields, count(*) AS rows,
               min(prod_yyyymm) AS first_month, max(prod_yyyymm) AS last_month
        FROM production p WHERE {where}
    """, params).df()
    return row.iloc[0].to_dict()


def period_days(first_yyyymm: int | None, last_yyyymm: int | None) -> int:
    """Calendar days from the first day of first_yyyymm to the last day of last_yyyymm inclusive."""
    if first_yyyymm is None or last_yyyymm is None or pd.isna(first_yyyymm) or pd.isna(last_yyyymm):
        return 0
    start = pd.Timestamp(year=int(first_yyyymm) // 100, month=int(first_yyyymm) % 100, day=1)
    end = pd.Timestamp(year=int(last_yyyymm) // 100, month=int(last_yyyymm) % 100, day=1) + pd.offsets.MonthEnd(0)
    return int((end - start).days) + 1


def ranking(con: duckdb.DuckDBPyConnection, filters: Filters, group_key: str, rank_by: str,
            limit: int = 25) -> pd.DataFrame:
    where, params = filters.where()
    label = GROUPS[group_key][2]
    sql = f"""
        SELECT coalesce({label}, '(blank)') AS name, {_fluid_select()},
               count(DISTINCT p.api12) AS boreholes, min(p.prod_yyyymm) AS first_month, max(p.prod_yyyymm) AS last_month
        FROM production p
        {_joins([group_key])}
        WHERE {where}
        GROUP BY 1
        ORDER BY {rank_by} DESC NULLS LAST
        LIMIT {int(limit)}
    """
    return con.execute(sql, params).df()


def wells(con: duckdb.DuckDBPyConnection, filters: Filters, limit: int = 5000) -> pd.DataFrame:
    where, params = filters.where()
    sql = f"""
        WITH sel AS (
            SELECT p.api12, {_fluid_select()},
                   min(p.prod_yyyymm) AS first_month, max(p.prod_yyyymm) AS last_month,
                   arg_max(p.operator_name, p.prod_yyyymm) AS latest_operator,
                   arg_max(p.field_code, p.prod_yyyymm) AS field_code,
                   arg_max(p.lease_number, p.prod_yyyymm) AS lease_number,
                   arg_max(p.unit_agreement_number, p.prod_yyyymm) AS unit_agreement_number
            FROM production p WHERE {where} GROUP BY 1
        )
        SELECT sel.*, w.well_name, w.water_depth_ft, w.total_md_ft, w.spud_date,
               w.surface_latitude AS lat, w.surface_longitude AS lon
        FROM sel LEFT JOIN dim_well w ON w.api12 = sel.api12
        ORDER BY sel.oil_bbl DESC NULLS LAST
        LIMIT {int(limit)}
    """
    return con.execute(sql, params).df()


LEASE_FLUIDS = {
    "oil_bbl": ("Oil", "bbl"), "condensate_bbl": ("Condensate", "bbl"),
    "gas_well_gas_mcf": ("Gas-well gas", "mcf"), "oil_well_gas_mcf": ("Oil-well gas", "mcf"),
    "water_bbl": ("Produced water", "bbl"),
}


def lease_history(con: duckdb.DuckDBPyConnection, year_from: int, year_to: int,
                  leases: Sequence[str] = (), timeline: str = "annual") -> pd.DataFrame:
    params: list = [year_from, year_to]
    where = "prod_year BETWEEN ? AND ?"
    if leases:
        where += f" AND lease_number IN ({', '.join('?' for _ in leases)})"
        params.extend(leases)
    period = "make_date(prod_year, 1, 1)" if timeline == "annual" else "prod_date"
    df = con.execute(f"""
        SELECT {period} AS period, sum(oil_bbl) AS oil_bbl, sum(condensate_bbl) AS condensate_bbl,
               sum(gas_well_gas_mcf) AS gas_well_gas_mcf, sum(oil_well_gas_mcf) AS oil_well_gas_mcf,
               sum(water_bbl) AS water_bbl, count(DISTINCT lease_number) AS leases
        FROM lease_production WHERE {where} GROUP BY 1 ORDER BY 1
    """, params).df()
    df["period"] = pd.to_datetime(df["period"])
    return df


def distinct_values(con: duckdb.DuckDBPyConnection, column: str) -> list[str]:
    """Distinct non-null values of a production_annual column, ordered by total oil descending."""
    assert column in {"area_code", "field_code", "unit_agreement_number", "operator_name", "lease_number",
                      "product_code"}
    rows = con.execute(f"""
        SELECT {column} FROM production_annual WHERE {column} IS NOT NULL
        GROUP BY 1 ORDER BY sum(oil_bbl) DESC, 1
    """).fetchall()
    return [r[0] for r in rows]


def year_bounds(con: duckdb.DuckDBPyConnection) -> tuple[int, int]:
    return con.execute("SELECT min(prod_year), max(prod_year) FROM production").fetchone()


def days_in_period(period: pd.Series, timeline: str) -> pd.Series:
    if timeline == "annual":
        return period.dt.is_leap_year.map({True: 366, False: 365})
    return period.dt.days_in_month


def to_daily_rate(df: pd.DataFrame, timeline: str, value_cols: Sequence[str]) -> pd.DataFrame:
    """Divide each value column by the calendar days in its period (volume per day)."""
    out = df.copy()
    days = days_in_period(out["period"], timeline)
    for c in value_cols:
        if c in out.columns:
            out[c] = out[c] / days
    return out


def fold_series(df: pd.DataFrame, rank_col: str, value_cols: Sequence[str], max_series: int = 8,
                other_label: str = "Other") -> tuple[pd.DataFrame, list[str]]:
    """Keep the top `max_series` series by total of rank_col, fold the rest into one 'Other' series.

    Returns the folded frame and the series order (largest first, Other last).
    """
    order = df.groupby("series")[rank_col].sum().sort_values(ascending=False)
    keep = list(order.index[:max_series])
    if len(order) > max_series:
        folded = df.copy()
        folded.loc[~folded["series"].isin(keep), "series"] = other_label
        folded = folded.groupby(["period", "series"], as_index=False)[list(value_cols)].sum()
        return folded, keep + [other_label]
    return df, keep
