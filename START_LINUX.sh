#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-ml.txt
echo "Open http://127.0.0.1:8000 in a browser."
exec .venv/bin/python run.py
