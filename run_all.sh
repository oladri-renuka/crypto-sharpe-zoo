#!/usr/bin/env bash
# Run the whole project end to end. Outputs go to results/ and logs/.
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-.venv/bin/python}"
[ -x "$PY" ] || PY=python
export PYTHONPATH=src
mkdir -p logs results
echo "== Tests"
"$PY" -m pytest -q
echo "== Download (cached in data/raw; about 45 minutes the first time)"
"$PY" scripts/download.py > logs/download.log 2>&1
echo "== Build panels and run the 264 strategies"
"$PY" scripts/run_zoo.py > logs/run_zoo.log 2>&1
echo "== Tests of docs/01 on every strategy"
"$PY" scripts/analyze.py > logs/analyze.log 2>&1
echo "== Diagnostics added after the results (not pre-registered)"
"$PY" scripts/null_zoo.py > logs/null_zoo.log 2>&1
"$PY" scripts/diag_skip.py > logs/diag_skip.log 2>&1
"$PY" scripts/diag_dsr.py > logs/diag_dsr.log 2>&1
"$PY" scripts/diag_breakeven.py > logs/diag_breakeven.log 2>&1
"$PY" scripts/diag_drift.py > logs/diag_drift.log 2>&1
echo "== Methods from the full 2026 papers (not pre-registered, docs/01 C5)"
"$PY" scripts/paper_tests.py > logs/paper_tests.log 2>&1
echo "== Validation (pre-registered in docs/05): spreads and Coinbase"
"$PY" scripts/download_validation.py > logs/download_validation.log 2>&1
"$PY" scripts/spread_costs.py > logs/spread_costs.log 2>&1
"$PY" scripts/coinbase_validation.py > logs/coinbase_validation.log 2>&1
echo "== Figures"
"$PY" scripts/plot.py > logs/plot.log 2>&1
echo "Done. See results/ and REPORT.md"
