#!/bin/bash
# Full X-MKT measurement (PLAN section 1 protocol): every number from fresh processes,
# pinned to core 0, REPEATS per configuration.  Results append to results/raw/*.jsonl.
# Prerequisites: build_ext.py (compiled marketlib in $EXT) and model/compile_model.py for each
# variant in $MODELS.  Usage: bench/run_all.sh [REPEATS] [RUNTIMES]
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
XMKT=$(dirname "$HERE")
PY=${PY:-$HOME/alm_build/x-mkt/venv313/bin/python}
EXT=${EXT:-$HOME/alm_build/x-mkt/ext}
export XMKT_MODELS=${XMKT_MODELS:-$HOME/alm_build/x-mkt/models}
REPEATS=${1:-7}
RUNTIMES=${2:-"compiled export live"}
RAW=$XMKT/results/raw
mkdir -p "$RAW"
cd /tmp
run() { XMKT_PATH=$EXT taskset -c 0 "$PY" "$@"; }
echo "load at start: $(cat /proc/loadavg)"
for r in $(seq "$REPEATS"); do
  run "$HERE/bench_kernel.py" "$RAW/kernel.jsonl" >/dev/null
  XMKT_PATH=$XMKT taskset -c 0 "$PY" "$HERE/bench_kernel.py" "$RAW/kernel_uncompiled.jsonl" 1000 >/dev/null
done
run "$HERE/bench_scenarios.py" "$RAW/scenarios.jsonl" "$HOME/alm_build/x-mkt/sets/bench" >/dev/null
for rt in $RUNTIMES; do
  variants="scalarA scalarB context"
  [ "$rt" = compiled ] && variants="scalarA scalarB context context_std"
  [ "$rt" != compiled ] && variants="scalarB context"   # A and B differ only in the compile spec
  for v in $variants; do
    for r in $(seq "$REPEATS"); do
      run "$HERE/bench_market.py" "$rt" "$v" "$RAW/market.jsonl" --liab >/dev/null || echo "FAILED $rt $v"
    done
  done
done
echo "load at end: $(cat /proc/loadavg)"
"$PY" "$HERE/summarize.py" "$RAW" | tee "$XMKT/results/summary.md"
