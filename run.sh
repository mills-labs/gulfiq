#!/bin/sh
# Start the oilview app. First run: ./run.sh ingest  (downloads are already in data/raw; see README).
cd "$(dirname "$0")"
if [ "$1" = "ingest" ]; then exec .venv/bin/python oilview/ingest.py; fi
exec .venv/bin/streamlit run oilview/app.py --server.headless true
