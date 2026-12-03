#!/usr/bin/env bash
# W1 with and without ABS, compiled, one core: fresh process per run, alternating, taskset -c 0.
# usage: bash bench/measure_w1.sh OUTDIR [N_R0] [N_R2]
set -uo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
B=~/alm_build/abs3
PY=~/.venv-alm/bin/python
OUT=$(realpath -m "$1"); N0=${2:-7}; N2=${3:-3}
mkdir -p "$OUT"
export ALM_BUILD=$B/core_w1
export ALMCORE_PATH=$(cd "$HERE" && $PY -c "import sys; sys.path.insert(0,'.'); import abs3_path as a; print(a.core_dir() / 'pkg')")
uptime > "$OUT/uptime_start.txt"
for i in $(seq "$N0"); do
  (cd "$HERE/../core" && taskset -c 0 $PY bench/w1.py "$B/w1core" core_model_cy 0 2>/dev/null | grep '^{') >> "$OUT/w1core_r0.jsonl"
  (cd "$HERE" && taskset -c 0 $PY bench/w1abs.py run "$B/w1small" abs_model_cy 0 --bind "$B/w1abs" 2>/dev/null | grep '^{') >> "$OUT/w1abs_r0.jsonl"
done
for i in $(seq "$N2"); do
  (cd "$HERE/../core" && taskset -c 0 $PY bench/w1.py "$B/w1core" core_model_cy 2 2>/dev/null | grep '^{') >> "$OUT/w1core_r2.jsonl"
  (cd "$HERE" && taskset -c 0 $PY bench/w1abs.py run "$B/w1small" abs_model_cy 2 --bind "$B/w1abs" 2>/dev/null | grep '^{') >> "$OUT/w1abs_r2.jsonl"
done
uptime > "$OUT/uptime_end.txt"
