#!/usr/bin/env bash
# Scenarios in parallel (3.14t, exported, annuity liabilities): Path.collect over 4 G2++ paths
# with 1 and 4 workers, W1-ABS (run 0's book and rule) and the core's W1 (bench/parallel.py).
# usage: bash bench/measure_workers.sh OUTDIR
set -uo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
B=~/alm_build/abs3
PYT=~/.venv-alm-ft/bin/python
OUT=$(realpath -m "$1")
mkdir -p "$OUT"
export ALM_BUILD=$B/core_w1
export ALMCORE_PATH=$(cd "$HERE" && $PYT -c "import sys; sys.path.insert(0,'.'); import abs3_path as a; print(a.core_dir() / 'pkg')")
[ -d "$B/w1abs_par/abs_model" ] || (cd "$HERE" && $PYT bench/w1abs.py par-build "$B/w1abs_par" > "$OUT/build_abs.txt" 2>&1)
(cd "$HERE/../core" && $PYT bench/parallel.py build "$B/w1core_par" 600 5000 > "$OUT/build_core.txt" 2>&1)
for w in 1 4; do
  (cd "$HERE" && $PYT bench/w1abs.py par-run "$B/w1abs_par" abs_model $w 4 2>/dev/null | grep '^{') >> "$OUT/workers_abs.jsonl"
  (cd "$HERE/../core" && $PYT bench/parallel.py run "$B/w1core_par" core_model $w 4 2>/dev/null | grep '^{') >> "$OUT/workers_core.jsonl"
done
cat "$OUT"/workers_*.jsonl
