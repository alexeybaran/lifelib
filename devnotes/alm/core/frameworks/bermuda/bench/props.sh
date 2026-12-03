#!/usr/bin/env bash
# FW-1 properties at W1 size on the compiled package (fresh process per measurement):
# monotonicity scans, memory for 1 / 9 / 27 trials (released; and the kept control), order
# independence and bit-identical trials across processes.
# usage: W1EXP=.. SMALLCMP=.. bash bench/props.sh OUT   (OUT holds w1_exact_4.json, an exact
#        solve of the nine paths; W1EXP / SMALLCMP: the hash-named builds of rerun.sh)
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$1
B=${ALM_BUILD:-~/alm_build/fw1}
PY=${PY:-~/.venv-alm/bin/python}
# (the exported W1 package: equal to the compiled one bound to its inputs, bench/bind_check.py)
D="$W1EXP"; PKG=fw1_w1
cd "$HERE/.."
X() {  # the answer of path $1, key $2 from a solve file $3
  $PY -c "import json,sys; d=[json.loads(l) for l in open('$3') if l.startswith('{')][-1]; print(d['per_path']['$1']['x'])"
}
echo "== monotonicity: predicate on a grid around the answer (21 coarse +-5%, 21 fine +-1e-4)"
for p in 2000 2004; do
  x=$(X $p 0 "$OUT/w1_exact_4.json")
  taskset -c 0 $PY bench/props.py scan "$D" $PKG 0 $p "$x" > "$OUT/scan_exact_$p.json" &
done
wait
for f in "$OUT"/scan_exact_*.json; do
  $PY -c "import json; d=json.load(open('$f')); print('$f', 'n', d['n'], 'monotone', d['monotone'], 'switches', d['switches'], 'least feasible on grid - x*', d['least_feasible_on_grid'] - d['xstar'], 's', round(d['seconds']))"
done
echo "== memory: peak RSS after 1, 9, 27 trials (released) and 9 kept (control)"
for n in 1 9 27; do
  taskset -c 0 $PY bench/props.py memory "$D" $PKG 0 2000 $n > "$OUT/memory_$n.json"
done
taskset -c 0 $PY bench/props.py memory "$D" $PKG 0 2000 9 --keep > "$OUT/memory_9_keep.json"
for f in "$OUT"/memory_*.json; do
  $PY -c "import json; d=json.load(open('$f')); print('$f', 'n', d['n'], 'keep', d['keep'], 'peak RSS MB', round(d['peak_rss_mb']), 'after each', [round(x) for x in d['rss_after_each']])"
done
echo "== order independence: the nine paths in reverse order and from another bracket start"
$PY bench/w1_fw1.py solve "$SMALLCMP" core_model_cy 0 --procs 4 --cpus 0,1,2,3 --bind "$D:$PKG" \
    --order 2008,2007,2006,2005,2004,2003,2002,2001,2000 > "$OUT/w1_exact_4_reversed.json"
$PY bench/order.py "$OUT/w1_exact_4.json" "$OUT/w1_exact_4_reversed.json"
echo "== bit-identical trials: one trial of path 2003's history, cold, in a fresh process"
$PY bench/order.py cold "$OUT/w1_exact_4.json" "$D" $PKG 2003 3
