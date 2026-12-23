#!/usr/bin/env bash
# Whole pipeline, raw data to submission.csv, with one seed and small grids for the neural models. CPU only.
#   ./make_smoke.sh path/to/FinRec_Engine_v4.zip      (the path is needed the first time only)
# Results go to smoke_output/ and never replace the recorded results. Smoke numbers are not quoted in the report.
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
if [ ! -f 03_Code/data/raw/FinRec_HW4_FM_Model_Data_with_Split.csv ]; then
  [ $# -ge 1 ] || { echo "Data missing. Run: ./make_smoke.sh path/to/FinRec_Engine_v4.zip"; exit 1; }
  "$PY" 03_Code/setup_data.py "$1"
fi
rm -rf smoke_output && mkdir smoke_output
export FINREC_OUT="$PWD/smoke_output" FINREC_SMOKE=1
"$PY" 03_Code/run_homework.py --from-scratch
"$PY" 03_Code/explain.py --user C0002 --submission > smoke_output/explain_C0002.txt
"$PY" 03_Code/check_smoke.py smoke_output
