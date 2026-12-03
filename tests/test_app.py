"""Headless exercise of the Streamlit app through every tab and toggle combination that matters.

Run:  .venv/bin/python tests/test_app.py
"""
import pathlib
import sys
import time

from streamlit.testing.v1 import AppTest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = str(ROOT / "oilview" / "app.py")


def run(label, configure):
    t0 = time.time()
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    configure(at)
    at.run()
    errs = [e.value for e in at.exception]
    status = "FAIL" if errs else "ok"
    print(f"{status:4} {label:60} {time.time() - t0:5.1f}s  tiles={sum(1 for m in at.markdown if "ov-tile" in str(m.value))} "
          f"charts={len(at.get('plotly_chart'))} tables={len(at.dataframe)}")
    for e in errs:
        print("     ", e[:400])
    return not errs


def w(at, key):
    """Find any widget by key."""
    for kind in ("radio", "selectbox", "toggle", "slider", "multiselect", "text_input"):
        for el in getattr(at, kind):
            if el.key == key:
                return el
    raise KeyError(key)


cases = {
    "default: monthly totals, all fluids": lambda at: None,
    "annual, split by operator": lambda at: (
        w(at, "prod_timeline").set_value("annual"), w(at, "split_operator").set_value(True)),
    "monthly daily average, field level, split by operator": lambda at: (
        w(at, "prod_values").set_value("daily"), w(at, "level").set_value("field"),
        w(at, "split_operator").set_value(True)),
    "unit level, grouped bars, oil+gas only, rank by water": lambda at: (
        w(at, "level").set_value("unit"), w(at, "stacked").set_value(False),
        w(at, "fluids").set_value(["oil_bbl", "gas_mcf"]), w(at, "rank_fluid").set_value("water_bbl")),
    "borehole level, API prefix, status filter": lambda at: (
        w(at, "level").set_value("borehole"), w(at, "api_prefix").set_value("6081741"),
        w(at, "statuses").set_value(["09", "11"])),
    "area+lease level, exclude zero, 1996-2000, annual": lambda at: (
        w(at, "years").set_value((1996, 2000)), w(at, "areas").set_value(["MC", "GC"]),
        w(at, "exclude_zero").set_value(True), w(at, "level").set_value("lease"),
        w(at, "prod_timeline").set_value("annual")),
    "exclude X01, 2009-2011, split by operator": lambda at: (
        w(at, "exclude_x01").set_value(True), w(at, "split_operator").set_value(True),
        w(at, "years").set_value((2009, 2011))),
    "injection fluids only, operator filter": lambda at: (
        w(at, "fluids").set_value(["inj_water_bbl", "inj_gas_mcf", "inj_other"]),
        w(at, "operators").set_value(["SHELL OFFSHORE INC."])),
    "no fluids selected": lambda at: w(at, "fluids").set_value([]),
    "empty selection": lambda at: w(at, "api_prefix").set_value("999999999999"),
    "ranking operator top 10 by water, daily average": lambda at: (
        w(at, "rank_level").set_value("operator"), w(at, "rank_by").set_value("water_bbl"),
        w(at, "rank_n").set_value(10), w(at, "rank_values").set_value("daily")),
    "lease history monthly daily 1947-1970 with lease filter": lambda at: (
        w(at, "hist_timeline").set_value("monthly"), w(at, "hist_values").set_value("daily"),
        w(at, "hist_years").set_value((1947, 1970)), w(at, "leases").set_value(["00016"])),
}

ok = True
for label, cfg in cases.items():
    ok &= run(label, cfg)
print("ALL OK" if ok else "FAILURES")
sys.exit(0 if ok else 1)
