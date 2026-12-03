#!/usr/bin/env bash
# FW-1, milestone 1: the Bermuda SBA BEL at W1 size, from one command.
#
#   1. almcore's compiled kernels, named by a hash of almcore's sources;
#   2. FW-1's compiled model: the framework-built model (the core's model + the Trial Space and
#      the sba_* Path Cells) compiled ONCE from a small sample (T = 48, ranges declared for 600
#      months), named by a hash of its build inputs (bench/src_hash.sh) -- a separate compiled
#      model per framework is a known limitation (REPORT; remedy: a generic trial Space in the
#      core's build and sample);
#   3. W1's inputs exported (12 s) and bound to the compiled model at load;
#   4. the nine SBA paths solved with the optimiser ('exact', the default) and then with the
#      rule, each on 4 pinned worker processes (fresh processes);
#   5. the table: required assets per path (trials), BEL and binding path, trials, wall time on
#      4 workers, seconds per trial, peak worker memory.
#
# Builds go to $ALM_BUILD (default ~/alm_build/fw1), never into the repository; an existing
# build of the same hash is reused.  4-core machine assumed.  The earlier full protocol (tests,
# parity, known answers, PREM-1, F2, timing, scans): bench/rerun_full.sh.
# usage: bash rerun.sh [OUT]
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
CORE=$(cd "$HERE/../.." && pwd)
export ALM_BUILD=${ALM_BUILD:-~/alm_build/fw1}
B=$ALM_BUILD
PY=${PY:-~/.venv-alm/bin/python}
OUT=${1:-$B/m1_$(date +%Y%m%d_%H%M%S)}
mkdir -p "$OUT"
T0=$(date +%s)
uptime | tee "$OUT/uptime.txt"

cd "$CORE"
KH=$(find almcore -type f \( -name '*.py' -o -name '*.pyx' -o -name '*.pxd' \) | LC_ALL=C sort \
     | xargs sha256sum | sha256sum | cut -c1-12)
export ALMCORE_PATH="$B/pkg_$KH"
[ -d "$ALMCORE_PATH/almcore" ] || $PY build_ext.py "$ALMCORE_PATH" > "$OUT/build_ext.log" 2>&1
cd "$HERE"
H=$(bash bench/src_hash.sh)
W1EXP="$B/w1exp_$H"; CMP="$B/smallcmp_$H"
echo "kernels $KH; sources $H; head $(git -C "$CORE" rev-parse --short HEAD)" | tee -a "$OUT/uptime.txt"

echo "== compiled model (once per source hash) and W1's inputs"
[ -d "$CMP/core_model_cy" ] || $PY bench/w1_fw1.py compile-small "$CMP" > "$OUT/compile.log" 2>&1
cp "$CMP/compile_stats.json" "$OUT/compile_stats.json"
$PY -c "import json; d=json.load(open('$OUT/compile_stats.json')); print({k: d[k] for k in ('T', 'ranges_T', 'trace_s', 'total_s', 'peak_rss_mb', 'exit', 'undeclared')})"
[ -d "$W1EXP/fw1_w1" ] || $PY bench/w1_fw1.py build "$W1EXP" > "$OUT/w1_export.log" 2>&1

echo "== nine paths at W1, 4 workers: exact (the default), then rule"
BIND="--bind $W1EXP:fw1_w1"
$PY bench/w1_fw1.py solve "$CMP" core_model_cy 0 --procs 4 --cpus 0,1,2,3 $BIND > "$OUT/w1_exact_4.json"
$PY bench/w1_fw1.py solve "$CMP" core_model_cy 1 --procs 4 --cpus 0,1,2,3 $BIND > "$OUT/w1_rule_4.json"
$PY bench/m1_table.py "$OUT/w1_exact_4.json" "$OUT/w1_rule_4.json" | tee "$OUT/table.md"
echo "elapsed $(( $(date +%s) - T0 )) s; outputs in $OUT"
