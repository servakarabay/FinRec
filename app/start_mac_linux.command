#!/bin/sh
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  echo "Preparing FinRec for the first start. This takes a minute or two."
  python3 -m venv .venv || { echo "Python 3.10 or newer is needed: https://www.python.org/downloads/"; exit 1; }
fi
.venv/bin/python -c "import fastapi, uvicorn, pandas" 2>/dev/null || .venv/bin/python -m pip install -r requirements.txt || exit 1
exec .venv/bin/python run.py "$@"
