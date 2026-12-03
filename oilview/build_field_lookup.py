"""Merge the data-derived field base table with the agent-researched name/operator results.

Inputs : data/fields/field_base.csv, data/fields/result_*.csv
Output : data/fields/field_lookup.csv  (one row per BSEE field code present in production)

Run:  .venv/bin/python oilview/build_field_lookup.py
"""
from __future__ import annotations

import glob
import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIELDS = ROOT / "data" / "fields"

RESULT_COLS = ["field_code", "common_name", "operator_verified", "operator_agrees", "discovery_year",
               "first_production_year", "confidence", "name_source", "operator_source", "notes"]


DEEPWATER = ROOT / "data" / "extracted" / "lookup" / "DeepQualRawData" / "mv_deep_water_field_leases.txt"


def load_deepwater() -> pd.DataFrame:
    """One row per field code from the BSEE Deepwater Qualified Fields file."""
    if not DEEPWATER.exists():
        return pd.DataFrame(columns=["field_code", "bsee_nickname", "dq_operators", "bsee_discovery_date",
                                     "bsee_first_prod_date", "bsee_avg_water_depth_ft"])
    dq = pd.read_csv(DEEPWATER, dtype=str, encoding="latin-1").fillna("")
    dq.columns = [c.strip() for c in dq.columns]
    for c in dq.columns:
        dq[c] = dq[c].str.strip()
    active = dq[dq["FLD_LSE_EXPIR_DT"] == ""]
    ops = active.groupby("FIELD_NAME_CODE")["BUS_ASC_NAME"].agg(lambda s: " / ".join(sorted({x for x in s if x})))
    # Fall back to all leases where none is active, so the field still gets its last known operator.
    ops_all = dq.groupby("FIELD_NAME_CODE")["BUS_ASC_NAME"].agg(lambda s: " / ".join(sorted({x for x in s if x})))
    g = dq.groupby("FIELD_NAME_CODE").agg(
        bsee_nickname=("FLD_NICK_NAME", lambda s: " / ".join(sorted({x for x in s if x}))),
        bsee_discovery_date=("FLD_DISCVR_DATE", "first"),
        bsee_first_prod_date=("FLD_FIRST_PROD", "first"),
        bsee_avg_water_depth_ft=("FLD_AVG_WTR_DPTH", "first"),
    ).reset_index().rename(columns={"FIELD_NAME_CODE": "field_code"})
    g["dq_operators"] = g["field_code"].map(ops).fillna(g["field_code"].map(ops_all)).fillna("")
    return g


def _tokens(s: str) -> set[str]:
    return {t for t in s.lower().replace("(", " ").replace(")", " ").replace("/", " ").replace("-", " ").split() if len(t) > 2}


def name_agrees(df: pd.DataFrame) -> pd.Series:
    return pd.Series([bool(_tokens(a) & _tokens(b)) for a, b in zip(df["common_name"], df["bsee_nickname"])], index=df.index)


def operator_agrees(ogora: pd.Series, dq: pd.Series) -> pd.Series:
    def one(a: str, b: str) -> bool:
        if not a or not b:
            return False
        first = a.lower().split()[0].strip(".,")
        return first in b.lower()
    return pd.Series([one(a, b) for a, b in zip(ogora, dq)], index=ogora.index)


def main() -> None:
    base = pd.read_csv(FIELDS / "field_base.csv", dtype={"field_code": str})
    parts = []
    for f in sorted(glob.glob(str(FIELDS / "result_*.csv"))):
        r = pd.read_csv(f, dtype=str).fillna("")
        missing = [c for c in RESULT_COLS if c not in r.columns]
        if missing:
            raise SystemExit(f"{f}: missing columns {missing}")
        r = r[RESULT_COLS].copy()
        r["result_file"] = pathlib.Path(f).name
        parts.append(r)
    res = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=RESULT_COLS + ["result_file"])
    res["field_code"] = res["field_code"].str.strip().str.upper()
    dup = res[res.field_code.duplicated(keep=False)]
    if not dup.empty:
        print(f"warning: {dup.field_code.nunique()} field codes appear in more than one result file; keeping first")
        res = res.drop_duplicates("field_code", keep="first")
    unknown = set(res.field_code) - set(base.field_code)
    if unknown:
        print(f"warning: {len(unknown)} result codes not in base, dropped: {sorted(unknown)[:10]}")
        res = res[res.field_code.isin(base.field_code)]

    out = base.merge(res, on="field_code", how="left")
    for c in RESULT_COLS[1:] + ["result_file"]:
        out[c] = out[c].fillna("")
    checked = out["result_file"] != ""
    out["web_checked"] = checked.map({True: "yes", False: "no"})

    # BSEE Deepwater Qualified Fields: authoritative nickname, lease operators, discovery and first production.
    dq = load_deepwater()
    out = out.merge(dq, on="field_code", how="left")
    for c in dq.columns:
        if c != "field_code":
            out[c] = out[c].fillna("")

    # Agent name is used only when it is a real name (not the block name, not none found / not checked).
    cn = out["common_name"].str.strip()
    agent_named = checked & (cn != "") & (cn.str.lower() != out["bsee_field_name"].str.lower()) & \
        (~out["name_source"].str.lower().isin(["none found", "not checked", ""]))
    bsee_named = out["bsee_nickname"] != ""

    # Display name priority: BSEE nickname, then agent-found name, then the BSEE block name.
    out["display_name"] = out["bsee_field_name"]
    out["name_basis"] = "BSEE block name"
    out.loc[agent_named, "display_name"] = cn[agent_named] + " (" + out.loc[agent_named, "bsee_field_name"] + ")"
    out.loc[agent_named, "name_basis"] = "public source (agent)"
    out.loc[bsee_named, "display_name"] = out.loc[bsee_named, "bsee_nickname"] + " (" + out.loc[bsee_named, "bsee_field_name"] + ")"
    out.loc[bsee_named, "name_basis"] = "BSEE Deepwater Qualified Fields"
    both = bsee_named & agent_named
    out.loc[both & name_agrees(out), "name_basis"] = "BSEE Deepwater Qualified Fields, agreed by public source"
    out["alt_names"] = ""
    disagree = both & ~name_agrees(out)
    out.loc[disagree, "alt_names"] = cn[disagree] + " (agent, " + out.loc[disagree, "confidence"] + " confidence)"
    out["has_common_name"] = (bsee_named | agent_named).map({True: "yes", False: "no"})

    # Operator inference. Primary: the operator reporting the field's production in the latest 24 months
    # (OGOR-A, lease by lease). Secondary: BSEE deepwater lease operators and the agent-verified operator.
    out["operator_inferred"] = out["current_operator"].fillna("")
    no_current = out["operator_inferred"] == ""
    out["operator_basis"] = "OGOR-A latest 24 months"
    out.loc[no_current & (out["dq_operators"] != ""), "operator_inferred"] = out.loc[no_current, "dq_operators"]
    out.loc[no_current & (out["dq_operators"] != ""), "operator_basis"] = "BSEE deepwater lease operator (no recent production)"
    still_none = out["operator_inferred"] == ""
    out.loc[still_none & (out["alltime_top_operator"].fillna("") != ""), "operator_inferred"] = out.loc[still_none, "alltime_top_operator"].fillna("")
    out.loc[still_none & (out["alltime_top_operator"].fillna("") != ""), "operator_basis"] = "OGOR-A all-time top operator (no recent production)"
    # A public source naming a different operator does not displace the OGOR-A reporting operator, which is
    # more recent than most web sources; it is recorded as an alternative for review.
    override = checked & (out["operator_agrees"].str.lower() == "no") & (out["operator_verified"] != "")
    out["operator_alternative"] = ""
    out.loc[override, "operator_alternative"] = out.loc[override, "operator_verified"] + " (public source; see notes)"
    out.loc[override, "operator_basis"] = "OGOR-A latest 24 months; public source differs (see operator_alternative)"
    confirmed = checked & (out["operator_agrees"].str.lower() == "yes")
    out.loc[confirmed, "operator_basis"] = "OGOR-A, confirmed by public source"
    dq_agree = operator_agrees(out["current_operator"].fillna(""), out["dq_operators"])
    out["operator_agrees_bsee_deepwater"] = ""
    has_dq = (out["dq_operators"] != "") & (out["current_operator"].fillna("") != "")
    out.loc[has_dq, "operator_agrees_bsee_deepwater"] = dq_agree[has_dq].map({True: "yes", False: "no"})

    cols = ["field_code", "area_code", "area_name", "block", "bsee_field_name", "bsee_nickname", "common_name",
            "alt_names", "display_name", "has_common_name", "name_basis", "operator_inferred", "operator_basis", "operator_alternative",
            "current_operator", "current_operator_share_pct", "n_recent_operators", "alltime_top_operator",
            "designated_operators_field_master", "dq_operators", "operator_agrees_bsee_deepwater", "operator_verified",
            "operator_agrees", "bsee_discovery_date", "bsee_first_prod_date", "bsee_avg_water_depth_ft",
            "discovery_year", "first_production_year", "first_year", "last_year", "last_prod_month",
            "cum_oil_bbl", "cum_gas_mcf", "cum_boe", "boreholes", "n_leases", "max_water_depth_ft",
            "median_water_depth_ft", "leases", "lease_operators", "web_checked", "confidence", "name_source",
            "operator_source", "notes", "result_file"]
    out = out[cols].sort_values("cum_boe", ascending=False)
    out.to_csv(FIELDS / "field_lookup.csv", index=False)

    print(f"fields: {len(out)}; web checked: {checked.sum()}; BSEE nickname: {bsee_named.sum()}; "
          f"agent name: {agent_named.sum()}; any common name: {(bsee_named | agent_named).sum()}; "
          f"name disagreements: {disagree.sum()}")
    print("name_basis:", out["name_basis"].value_counts().to_dict())
    print("operator_basis:", out["operator_basis"].value_counts().to_dict())
    print("OGOR-A operator vs BSEE deepwater lease operator:", out.loc[has_dq, "operator_agrees_bsee_deepwater"].value_counts().to_dict())
    if checked.any():
        print("operator_agrees:", out.loc[checked, "operator_agrees"].str.lower().value_counts().to_dict())
        print("confidence:", out.loc[checked, "confidence"].str.lower().value_counts().to_dict())
        print("operator alternatives from public sources:", int(override.sum()))


if __name__ == "__main__":
    main()
