# oilview

Local analytics tool for US Gulf of America (Gulf of Mexico) federal offshore oil and gas production,
built on public BSEE Data Center files. DuckDB holds the data; a Streamlit app filters and aggregates it
on the fly to well, borehole, completion, lease, unit agreement, field, area and operator, on a monthly
or annual timeline, with an operator split toggle.

## Layout

```
oilview/ingest.py      load raw BSEE files into data/oilview.duckdb (about 20 s)
oilview/queries.py     SQL query layer used by the app and tests
oilview/build_field_lookup.py  merge data-derived field table with BSEE nicknames and agent research -> data/fields/field_lookup.csv
oilview/app.py         Streamlit app
oilview/DATA_NOTES.md  sources, definitions, caveats (shown in the app's Data notes tab)
tests/test_app.py      headless exercise of every tab and toggle
data/raw/              downloaded zips as received from data.bsee.gov (not edited)
data/extracted/        unzipped text files
data/oilview.duckdb    the database (rebuilt by ingest.py)
data/verification/     independent verification report
data/fields/           field lookup: field_base.csv (from DB), batch_*.csv / result_*.csv (agent research), field_lookup.csv (merged)
```

## Setup

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run.sh ingest        # builds data/oilview.duckdb from data/extracted
# optional: .venv/bin/python oilview/build_field_lookup.py && ./run.sh ingest   (rebuild field names lookup)
./run.sh               # starts the app on http://localhost:8501
```

## Refreshing the data

BSEE updates the current-year OGOR-A file twice a month and the prior years as revisions arrive.
Re-download into `data/raw/`, unzip into `data/extracted/`, then run `./run.sh ingest`.

```sh
cd data/raw/ogora
for y in $(seq 1996 2025); do curl -sS -f -o ogora${y}delimit.zip "https://www.data.bsee.gov/Production/Files/ogora${y}delimit.zip"; done
curl -sS -f -o ogora2026delimit.zip https://www.data.bsee.gov/Production/Files/ogoradelimit.zip   # current year
cd ../lookup
curl -sS -f -O https://www.data.bsee.gov/Production/Files/ProductionRawData.zip
curl -sS -f -O https://www.data.bsee.gov/Well/Files/BoreholeRawData.zip
curl -sS -f -O https://www.data.bsee.gov/Well/Files/APIRawData.zip
curl -sS -f -O https://www.data.bsee.gov/Company/Files/CompanyRawData.zip
curl -sS -f -O https://www.data.bsee.gov/Leasing/Files/LABRawData.zip
curl -sS -f -O https://www.data.bsee.gov/Leasing/Files/DeepQualRawData.zip
cd ../fields
curl -sS -f -O https://www.data.bsee.gov/FieldReserves/Files/mastdatadelimit.zip
curl -sS -f -O https://www.data.bsee.gov/FieldReserves/Files/appendbdelimit.zip
cd ../.. && for d in ogora lookup fields; do for f in raw/$d/*.zip; do unzip -q -o "$f" -d extracted/$d/; done; done
```

## Database tables

| Table | Rows | Grain |
|---|---|---|
| production | 4.58 M | completion-month, 1996-01 to 2026-06 |
| production_annual | 0.48 M | completion-year pre-aggregate |
| lease_production | 0.87 M | lease-month, 1947 to 2026 |
| dim_well | 57.5 k | borehole master with coordinates and depths |
| field_lookup, deepwater_field_leases | 1.4 k, 0.7 k | field names, inferred operators, BSEE deepwater qualified leases |
| dim_field, dim_area, dim_product_code, dim_well_status | small | code lookups |
| companies, lease_area_block, field_master, lease_field, api_list, api_completions | small | reference |

See `oilview/DATA_NOTES.md` for definitions and caveats.
