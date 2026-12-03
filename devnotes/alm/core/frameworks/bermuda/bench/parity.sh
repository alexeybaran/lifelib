#!/usr/bin/env bash
# live == exported == compiled on the small FW-1 fixture (T = 36, 9 paths x 3 inner
# strategies), the three runtimes at once on three pinned CPUs, then compared.
# usage: bash bench/parity.sh OUT [H]     (H: the build hash, default bench/src_hash.sh)
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$1
cd "$HERE/.."
H=${2:-$(bash bench/src_hash.sh)}
B=${ALM_BUILD:-~/alm_build/fw1}
PY=${PY:-~/.venv-alm/bin/python}
mkdir -p "$OUT"
taskset -c 0 $PY bench/small.py solve live "$B/small_$H" "$OUT/parity_live.json" > "$OUT/parity_live.log" 2>&1 &
taskset -c 1 $PY bench/small.py solve export "$B/small_$H" "$OUT/parity_export.json" > "$OUT/parity_export.log" 2>&1 &
taskset -c 2 $PY bench/small.py solve compiled "$B/small_$H" "$OUT/parity_compiled.json" > "$OUT/parity_compiled.log" 2>&1 &
wait
$PY bench/small.py compare "$OUT/parity_live.json" "$OUT/parity_export.json" "$OUT/parity_compiled.json" \
  > "$OUT/parity_compare.json"
grep -E '"(a|b|max_dx|x_bit_equal|same_trials_and_predicates)"' "$OUT/parity_compare.json"
