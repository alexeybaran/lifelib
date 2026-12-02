#!/usr/bin/env bash
# X-INT headline numbers from built artifacts (about 6-9 minutes on the 4-core machine).
#
# Builds (outside the repository, ~/alm_build/x-int), made once:
#   uv venv -p 3.13 ~/alm_build/x-int/venv313; pip: numpy pandas scipy Cython>=3.3 setuptools
#     pytest QuantLib psutil; editable modelx, modelx-cython (owner's branches), this lifelib
#   python build_ext.py                          # almcore kernels, ~1 min
#   python -m model.prepare_books 0 10000        # books + candidate templates (BondPortfolio,
#                                                #  ~/src/lifelib-assets; cached), ~1 min
#   python -m model.compile ~/alm_build/x-int/cmp120 120     # ~15 min each
#   python -m model.compile ~/alm_build/x-int/cmp360 360
#   python bench/runcheck.py live 120 0,9001,1 ~/alm_build/x-int/parity/live120.pkl   # ~7 min
# usage: bash rerun.sh [--full]   (--full also repeats W1 7x and re-runs the exported model)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
B=~/alm_build/x-int
source "$B/venv313/bin/activate"
cd "$HERE"
OUT="$B/rerun_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"
uptime | tee "$OUT/uptime_start.txt"
[ -d "$B/pkg/almcore" ] || python build_ext.py > "$OUT/build_ext.log" 2>&1

echo "== oracle parity (QuantLib) and risk routes, compiled kernels"
python tests/oracle.py --json "$OUT/oracle.json" | tail -4
echo "== tests (compiled, then pure Python)"
python -m pytest -q tests 2>&1 | tail -1
ALMCORE_PURE=1 python -m pytest -q tests 2>&1 | tail -1

echo "== runtime parity, identities, replay, no look-ahead (T=120; live from the stored run)"
if [ "${1:-}" = "--full" ]; then
  python bench/runcheck.py export 120 0,9001,1 "$OUT/export120.pkl" "$B/cmp120" | cut -c1-160
  EXP="$OUT/export120.pkl"
else
  EXP="$B/parity/export120.pkl"
fi
python bench/runcheck.py compiled 120 0,9001,1 "$OUT/compiled120.pkl" "$B/cmp120" | cut -c1-160
python bench/parity.py "$B/parity/live120.pkl" "$EXP" "$OUT/compiled120.pkl" > "$OUT/parity120.json"
python bench/summarize.py parity "$OUT/parity120.json"

echo "== stress path: margin call with buffer 0 / 1.0 / 1.5 (net), 1.0 (gross)"
for b in "0 net" "1.0 net" "1.5 net" "1.0 gross"; do
  python bench/stress.py "$B/cmp120" $b > "$OUT/stress_${b// /_}.json"
done
python bench/summarize.py stress "$OUT"/stress_*.json

echo "== W2 risk snapshot (10,000 mixed units, compiled kernel, one core)"
taskset -c 0 python bench/w2.py "$B/cmp360" --repeats 9 > "$OUT/w2.json"
python bench/summarize.py w2 "$OUT/w2.json"

echo "== W1 scaled: 360 months, 10,000 opening units, compiled, one core"
N=${W1_REPEATS:-3}
[ "${1:-}" = "--full" ] && N=7
for i in $(seq "$N"); do
  taskset -c 0 python bench/w1.py "$B/cmp360" 10000 0 >> "$OUT/w1_10000.jsonl"
done
taskset -c 0 python bench/w1.py "$B/cmp360" 0 0 >> "$OUT/w1_0.jsonl"
python bench/summarize.py w1 "$OUT"/w1_*.jsonl
uptime | tee "$OUT/uptime_end.txt"
echo "raw output: $OUT"
