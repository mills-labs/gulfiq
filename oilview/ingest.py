"""Load BSEE Gulf of America production data into a local DuckDB database.

Sources (all public, https://www.data.bsee.gov):
  data/extracted/ogora/*.txt           OGOR-A well (completion) monthly production, 1996-current
  data/extracted/lookup/ProductionRawData/mv_productiondata.txt   lease monthly production, 1947-current
  data/extracted/lookup/BoreholeRawData/mv_boreholes_all.txt      borehole master (location, depth, status)
  data/extracted/lookup/APIRawData/mv_api_list_all.txt            API well list
  data/extracted/lookup/CompanyRawData/mv_companies_all.txt       company master
  data/extracted/lookup/LABRawData/mv_lease_area_block.txt        lease -> area/block, water depth
  data/extracted/fields/mastdatadelimit.txt                       field names master list part one
  data/extracted/fields/appendbdelimit.txt                        lease -> field index

Run:  .venv/bin/python oilview/ingest.py
"""
from __future__ import annotations

import pathlib
import sys
import time

import duckdb

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
EXTRACTED = DATA / "extracted"
DB_PATH = DATA / "oilview.duckdb"

# OGOR-A delimited layout (BSEE record layout page HtmlPage.aspx?page=ogorA). No header row.
OGORA_COLUMNS = [
    "lease_number", "completion_name", "production_date", "days_on_prod", "product_code",
    "oil_bbl", "gas_mcf", "water_bbl", "api_well_number", "well_status_code", "area_block",
    "operator_num", "operator_name", "field_code", "injection_volume", "prod_interval_code",
    "first_prod_date", "unit_agreement_number", "unit_alloc_suffix",
]

# Field Names Master List part one layout (HtmlPage.aspx?page=fieldNames1). No header row.
FIELD_MASTER_COLUMNS = [
    "field_code", "lease_number", "area_code", "block_number", "eia_field_code",
    "designated_operator", "fld_lse_eff_date", "fld_lse_expir_date", "lease_status_code", "fld_lse_desc",
]

# Appendix B: lease -> field index. No header row.
LEASE_FIELD_COLUMNS = ["lease_number", "field_code", "area_code", "block_number", "area_block"]

# Code lists from HtmlPage.aspx?page=ogorAFields (fetched 2026-10-30).
PRODUCT_CODES = {"G": "Gas", "O": "Oil", "S": "Service", "T": "Test", "U": "Unknown"}
WELL_STATUS_CODES = {
    "01": "Actively drilling", "02": "Inactive drilling",
    "03": "Gas injection", "04": "Water injection", "05": "Water disposal",
    "06": "Water source well", "07": "Monitor / volume chamber well",
    "08": "Producing oil completion", "09": "Producing oil completion, gas lift",
    "10": "Producing oil completion, load oil", "11": "Producing gas completion",
    "12": "Nonproducing oil completion", "13": "Nonproducing gas completion",
    "14": "Wellbore temporarily abandoned", "15": "Completion abandoned",
    "16": "Plugged and abandoned", "17": "Well work in progress",
    "18": "Steam injection well", "19": "Producing oil completion, compensatory royalty",
    "20": "Producing gas completion, compensatory royalty", "21": "CO2 completion",
    "22": "Load oil injected into gas well",
}
AREA_CODES = {
    "AC": "Alaminos Canyon", "AM": "Amery Terrace", "AP": "Apalachicola", "AT": "Atwater Valley",
    "BA": "Brazos", "BM": "Bay Marchand", "BS": "Breton Sound", "CA": "Chandeleur", "CC": "Corpus Christi",
    "CE": "Campeche Escarpment", "CH": "Charlotte Harbor", "CP": "Coon Point", "CS": "Chandeleur Sound",
    "DC": "DeSoto Canyon", "DD": "Destin Dome", "DT": "Dry Tortugas", "EB": "East Breaks",
    "EC": "East Cameron", "EI": "Eugene Island", "EL": "The Elbow", "EW": "Ewing Bank",
    "FM": "Florida Middle Ground", "FP": "Florida Plain", "GA": "Galveston", "GB": "Garden Banks",
    "GC": "Green Canyon", "GI": "Grand Isle", "GV": "Gainesville", "HC": "Hudson Canyon", "HE": "Henderson",
    "HH": "Howell Hook", "HI": "High Island", "KC": "Keathley Canyon", "KW": "Key West", "LL": "Lloyd",
    "LP": "Lighthouse Point", "LS": "Lund South", "LU": "Lund", "MA": "Miami", "MC": "Mississippi Canyon",
    "MI": "Matagorda Island", "MO": "Mobile", "MP": "Main Pass", "MQ": "Marquesas", "MU": "Mustang Island",
    "PB": "St Petersburg", "PE": "Pensacola", "PI": "Port Isabel", "PL": "South Pelto",
    "PN": "North Padre Island", "PR": "Pulley Ridge", "PS": "South Padre Island", "RK": "Rankin",
    "SA": "Sabine Pass (Louisiana)", "SE": "Sigsbee Escarpment", "SM": "South Marsh Island",
    "SP": "South Pass", "SS": "Ship Shoal", "ST": "South Timbalier", "SX": "Sabine Pass (Texas)",
    "TP": "Tarpon Springs", "TS": "Tiger Shoal", "TV": "Tortugas Valley", "VK": "Viosca Knoll",
    "VN": "Vernon", "VR": "Vermilion", "WC": "West Cameron", "WD": "West Delta", "WR": "Walker Ridge",
}


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_code_tables(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE OR REPLACE TABLE dim_product_code (product_code VARCHAR PRIMARY KEY, product_desc VARCHAR)")
    con.executemany("INSERT INTO dim_product_code VALUES (?, ?)", list(PRODUCT_CODES.items()))
    con.execute("CREATE OR REPLACE TABLE dim_well_status (well_status_code VARCHAR PRIMARY KEY, well_status_desc VARCHAR)")
    con.executemany("INSERT INTO dim_well_status VALUES (?, ?)", list(WELL_STATUS_CODES.items()))
    con.execute("CREATE OR REPLACE TABLE dim_area (area_code VARCHAR PRIMARY KEY, area_name VARCHAR)")
    con.executemany("INSERT INTO dim_area VALUES (?, ?)", list(AREA_CODES.items()))


def load_ogora(con: duckdb.DuckDBPyConnection) -> None:
    pattern = str(EXTRACTED / "ogora" / "*.txt")
    cols = ", ".join(f"'{c}': 'VARCHAR'" for c in OGORA_COLUMNS)
    log("reading OGOR-A delimited files")
    con.execute(f"""
        CREATE OR REPLACE TABLE ogora_raw AS
        SELECT *, regexp_extract(filename, '([^/]+)$', 1) AS source_file
        FROM read_csv('{pattern}', header=false, delim=',', quote='"', escape='"',
                      columns={{{cols}}}, filename=true, all_varchar=true)
    """)
    n = con.execute("SELECT count(*) FROM ogora_raw").fetchone()[0]
    log(f"ogora_raw rows: {n:,}")

    log("building production table")
    con.execute("""
        CREATE OR REPLACE TABLE production AS
        SELECT
            trim(lease_number)                                   AS lease_number,
            trim(completion_name)                                AS completion_name,
            CAST(production_date AS INTEGER)                     AS prod_yyyymm,
            CAST(substr(production_date, 1, 4) AS SMALLINT)      AS prod_year,
            CAST(substr(production_date, 5, 2) AS TINYINT)       AS prod_month,
            make_date(CAST(substr(production_date, 1, 4) AS INTEGER),
                      CAST(substr(production_date, 5, 2) AS INTEGER), 1) AS prod_date,
            CAST(days_on_prod AS TINYINT)                        AS days_on_prod,
            product_code,
            CAST(oil_bbl AS BIGINT)                              AS oil_bbl,
            CAST(gas_mcf AS BIGINT)                              AS gas_mcf,
            CAST(water_bbl AS BIGINT)                            AS water_bbl,
            CAST(injection_volume AS BIGINT)                     AS injection_volume,
            -- Injection split by the completion's well status for the month:
            -- 04 water injection, 05 water disposal -> injected water (bbl); 03 gas injection -> injected gas (mcf).
            CASE WHEN well_status_code IN ('04', '05') THEN CAST(injection_volume AS BIGINT) ELSE 0 END AS inj_water_bbl,
            CASE WHEN well_status_code = '03' THEN CAST(injection_volume AS BIGINT) ELSE 0 END          AS inj_gas_mcf,
            CASE WHEN well_status_code NOT IN ('03', '04', '05') THEN CAST(injection_volume AS BIGINT) ELSE 0 END AS inj_other,
            api_well_number                                      AS api12,
            substr(api_well_number, 1, 10)                       AS api10,
            well_status_code,
            trim(area_block)                                     AS area_block,
            substr(trim(area_block), 1, 2)                       AS area_code,
            operator_num,
            trim(operator_name)                                  AS operator_name,
            nullif(trim(field_code), '')                         AS field_code,
            nullif(trim(prod_interval_code), '')                 AS prod_interval_code,
            try_strptime(nullif(trim(first_prod_date), ''), '%Y%m%d')::DATE AS first_prod_date,
            nullif(trim(unit_agreement_number), '')              AS unit_agreement_number,
            nullif(trim(unit_alloc_suffix), '')                  AS unit_alloc_suffix,
            source_file
        FROM ogora_raw
    """)
    con.execute("DROP TABLE ogora_raw")
    n = con.execute("SELECT count(*) FROM production").fetchone()[0]
    log(f"production rows: {n:,}")


def load_csv_table(con: duckdb.DuckDBPyConnection, table: str, path: pathlib.Path,
                   header: bool, columns: list[str] | None = None) -> None:
    if not path.exists():
        log(f"WARNING missing {path}")
        return
    if header:
        src = f"read_csv('{path}', header=true, delim=',', quote='\"', escape='\"', all_varchar=true, encoding='latin-1')"
    else:
        cols = ", ".join(f"'{c}': 'VARCHAR'" for c in columns)
        src = f"read_csv('{path}', header=false, delim=',', quote='\"', escape='\"', columns={{{cols}}}, all_varchar=true, encoding='latin-1')"
    con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM {src}")
    n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    log(f"{table} rows: {n:,}")


def load_lookups(con: duckdb.DuckDBPyConnection) -> None:
    lk = EXTRACTED / "lookup"
    load_csv_table(con, "lease_production_raw", lk / "ProductionRawData" / "mv_productiondata.txt", header=True)
    con.execute("""
        CREATE OR REPLACE TABLE lease_production AS
        SELECT trim(LEASE_NUMBER) AS lease_number,
               CAST(PROD_YEAR AS SMALLINT) AS prod_year,
               CAST(PROD_MONTH AS TINYINT) AS prod_month,
               make_date(CAST(PROD_YEAR AS INTEGER), CAST(PROD_MONTH AS INTEGER), 1) AS prod_date,
               CAST(LEASE_OIL_PROD AS BIGINT) AS oil_bbl,
               CAST(LEASE_CONDN_PROD AS BIGINT) AS condensate_bbl,
               CAST(LEASE_GWG_PROD AS BIGINT) AS gas_well_gas_mcf,
               CAST(LEASE_OWG_PROD AS BIGINT) AS oil_well_gas_mcf,
               CAST(LEASE_WTR_PROD AS BIGINT) AS water_bbl,
               CAST(LEASE_PROD_COMP AS INTEGER) AS producing_completions
        FROM lease_production_raw
    """)
    con.execute("DROP TABLE lease_production_raw")

    load_csv_table(con, "boreholes", lk / "BoreholeRawData" / "mv_boreholes_all.txt", header=True)
    load_csv_table(con, "api_list", lk / "APIRawData" / "mv_api_list_all.txt", header=True)
    load_csv_table(con, "api_completions", lk / "APIRawData" / "mv_api_wellcomps_all.txt", header=True)
    load_csv_table(con, "companies", lk / "CompanyRawData" / "mv_companies_all.txt", header=True)
    load_csv_table(con, "lease_area_block", lk / "LABRawData" / "mv_lease_area_block.txt", header=True)
    # BSEE Deepwater Qualified Fields: field nickname, lease, operator, discovery and first production dates.
    load_csv_table(con, "deepwater_field_leases", lk / "DeepQualRawData" / "mv_deep_water_field_leases.txt", header=True)

    fd = EXTRACTED / "fields"
    load_csv_table(con, "field_master", fd / "mastdatadelimit.txt", header=False, columns=FIELD_MASTER_COLUMNS)
    load_csv_table(con, "lease_field", fd / "appendbdelimit.txt", header=False, columns=LEASE_FIELD_COLUMNS)
    # Field lookup built by oilview/build_field_lookup.py (common names, inferred operators). Optional.
    lookup = DATA / "fields" / "field_lookup.csv"
    if lookup.exists():
        con.execute(f"""CREATE OR REPLACE TABLE field_lookup AS
                        SELECT * FROM read_csv('{lookup}', header=true, all_varchar=true)""")
        log(f"field_lookup rows: {con.execute('SELECT count(*) FROM field_lookup').fetchone()[0]:,}")
    else:
        con.execute("CREATE OR REPLACE TABLE field_lookup (field_code VARCHAR, display_name VARCHAR, operator_inferred VARCHAR)")
        log("field_lookup: not built yet (run oilview/build_field_lookup.py), empty table created")


def build_views(con: duckdb.DuckDBPyConnection) -> None:
    # One row per borehole (API12) with location and depth, taken from the borehole master.
    con.execute("""
        CREATE OR REPLACE TABLE dim_well AS
        SELECT API_WELL_NUMBER AS api12,
               substr(API_WELL_NUMBER, 1, 10) AS api10,
               trim(WELL_NAME) AS well_name,
               trim(BOTM_LEASE_NUMBER) AS bottom_lease_number,
               trim(SURF_LEASE_NUMBER) AS surface_lease_number,
               trim(BOTM_AREA_CODE) AS bottom_area_code,
               trim(BOTM_BLOCK_NUMBER) AS bottom_block_number,
               COMPANY_NAME AS borehole_company,
               try_strptime(WELL_SPUD_DATE, '%m/%d/%Y')::DATE AS spud_date,
               try_strptime(TOTAL_DEPTH_DATE, '%m/%d/%Y')::DATE AS total_depth_date,
               TRY_CAST(BH_TOTAL_MD AS INTEGER) AS total_md_ft,
               TRY_CAST(WELL_BORE_TVD AS INTEGER) AS tvd_ft,
               TRY_CAST(WATER_DEPTH AS INTEGER) AS water_depth_ft,
               WELL_TYPE_CODE AS well_type_code,
               BOREHOLE_STAT_CD AS borehole_status_code,
               TRY_CAST(SURF_LATITUDE AS DOUBLE) AS surface_latitude,
               TRY_CAST(SURF_LONGITUDE AS DOUBLE) AS surface_longitude,
               TRY_CAST(BOTM_LATITUDE AS DOUBLE) AS bottom_latitude,
               TRY_CAST(BOTM_LONGITUDE AS DOUBLE) AS bottom_longitude,
               REGION_CODE AS region_code
        FROM boreholes
    """)
    # Distinct field codes present in production, labelled with the area name.
    # Label: "MC807 Mars (Mississippi Canyon Block 807)" when a common name is known, else "MC807 (Mississippi Canyon)".
    con.execute("""
        CREATE OR REPLACE TABLE dim_field AS
        SELECT f.field_code,
               substr(f.field_code, 1, 2) AS area_code,
               a.area_name,
               l.display_name,
               l.operator_inferred,
               f.field_code || ' ' || coalesce(l.display_name,
                   '(' || coalesce(a.area_name, substr(f.field_code, 1, 2)) || ')') AS field_label
        FROM (SELECT DISTINCT field_code FROM production WHERE field_code IS NOT NULL) f
        LEFT JOIN dim_area a ON a.area_code = substr(f.field_code, 1, 2)
        LEFT JOIN field_lookup l ON l.field_code = f.field_code
    """)
    # Annual pre-aggregate at the finest grain the app groups by. Monthly queries hit `production` directly.
    con.execute("""
        CREATE OR REPLACE TABLE production_annual AS
        SELECT prod_year, lease_number, api12, api10, completion_name, field_code, area_code,
               unit_agreement_number, operator_num, operator_name, product_code,
               sum(oil_bbl) AS oil_bbl, sum(gas_mcf) AS gas_mcf, sum(water_bbl) AS water_bbl,
               sum(injection_volume) AS injection_volume, sum(inj_water_bbl) AS inj_water_bbl,
               sum(inj_gas_mcf) AS inj_gas_mcf, sum(inj_other) AS inj_other, sum(days_on_prod) AS days_on_prod,
               count(*) AS completion_months
        FROM production
        GROUP BY ALL
    """)


def summarise(con: duckdb.DuckDBPyConnection) -> None:
    log("summary by year (production table)")
    rows = con.execute("""
        SELECT prod_year, count(*) AS rows, count(DISTINCT api12) AS boreholes,
               count(DISTINCT lease_number) AS leases, count(DISTINCT operator_num) AS operators,
               sum(oil_bbl) AS oil_bbl, sum(gas_mcf) AS gas_mcf
        FROM production GROUP BY prod_year ORDER BY prod_year
    """).fetchall()
    print(f"{'year':>5} {'rows':>9} {'boreholes':>9} {'leases':>7} {'operators':>9} {'oil_bbl':>15} {'gas_mcf':>16}")
    for r in rows:
        print(f"{r[0]:>5} {r[1]:>9,} {r[2]:>9,} {r[3]:>7,} {r[4]:>9,} {r[5]:>15,} {r[6]:>16,}")
    for t in ["production", "production_annual", "lease_production", "dim_well", "dim_field", "field_lookup", "companies",
              "lease_area_block", "field_master", "lease_field", "api_list", "api_completions", "deepwater_field_leases"]:
        n = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        print(f"  {t:<20} {n:>12,}")


def main() -> int:
    t0 = time.time()
    if DB_PATH.exists():
        DB_PATH.unlink()
    con = duckdb.connect(str(DB_PATH))
    load_code_tables(con)
    load_ogora(con)
    load_lookups(con)
    build_views(con)
    summarise(con)
    con.close()
    log(f"done in {time.time() - t0:.1f}s -> {DB_PATH} ({DB_PATH.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
