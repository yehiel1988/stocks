#!/bin/zsh
# Refresh everything: ./run.sh [tickers.txt]
cd "$(dirname "$0")"
T=${1:-tickers.txt}
[ -d .venv ] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }
python3 fetch_sites.py "$T" && .venv/bin/python build.py "$T" && open index.html
