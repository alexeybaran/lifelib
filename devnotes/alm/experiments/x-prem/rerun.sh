#!/bin/bash
# X-PREM: reproduce every headline number of REPORT.md from built artifacts (~8 min alone).
#
#   ./rerun.sh            all groups, then the table
#   ./rerun.sh A          one group (each group < 3 min, for /home/user/alm_build/quiet-run)
#   ./rerun.sh table      print the table of what results/rerun_*.jsonl hold
#
# Artifacts: /home/user/alm_build/x-prem/b313i (export + compiled, CPython 3.13),
#            /home/user/alm_build/x-prem/b314t (compiled, free-threaded 3.14t).
# Single-thread groups are pinned to core 0; group D (collect workers) is unpinned.
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
FT=/home/user/.venv-alm-ft/bin/python
B=/home/user/alm_build/x-prem/b313i
BT=/home/user/alm_build/x-prem/b314t
one() { PYTHONPATH=. timeout 900 taskset -c 0 $PY bench.py "$@" 2>>results/rerun.err || echo "{\"failed\": true, \"args\": \"$*\"}"; }
ft() { PYTHONPATH=. timeout 900 $FT bench.py compiled $BT "$@" 2>>results/rerun.err || echo "{\"failed\": true, \"args\": \"$*\"}"; }

groupA() {  # compiled, per-point roots: where the unknown lives and call shapes (case 1)
  O=results/rerun_A.jsonl; : > $O
  for s in item ref calib calibk calib_item calib_lambda calib_object; do
    one compiled $B $s --n 500 --repeats 7 >> $O
  done
  one compiled $B calibc --n 30 --repeats 7 >> $O
  # call overhead of each residual shape on a cache hit (ns per call)
  PYTHONPATH=. timeout 300 taskset -c 0 $PY overhead.py compiled $B > results/rerun_overhead.json 2>>results/rerun.err
}
groupB() {  # compiled: affine shortcut, targets, lockstep, rating cells, book (cases 1-3)
  O=results/rerun_B.jsonl; : > $O
  one compiled $B calib --variant 0 --n 500 --repeats 7 >> $O
  one compiled $B affine --variant 0 --n 500 --repeats 7 >> $O
  one compiled $B calib --target 2 --n 300 --repeats 7 >> $O
  one compiled $B calib --target 1 --n 300 --repeats 7 >> $O
  one compiled $B lockstep --n 200 --repeats 7 >> $O
  one compiled $B cells --n 500 --repeats 7 >> $O
  one compiled $B cells_seq --n 500 --repeats 7 >> $O
  one compiled $B book --variant 0 --n 500 --repeats 7 >> $O
  one compiled $B book_affine --variant 0 --n 500 --repeats 7 >> $O
}
groupC() {  # export (and memory of retained trial items)
  O=results/rerun_C.jsonl; : > $O
  for s in item calib calibk; do
    one export $B $s --n 40 --repeats 7 >> $O
  done
  one compiled $B item --n 200 --retain >> $O
  one compiled $B calib --n 1000 >> $O
}
groupD() {  # free-threaded 3.14t, collect workers, unpinned
  O=results/rerun_D.jsonl; : > $O
  for w in 1 2 4; do
    ft calib --n 1000 --repeats 5 --workers $w >> $O
  done
  for w in 1 4; do
    ft book --variant 0 --n 1000 --repeats 5 --workers $w >> $O
    ft calibc --n 60 --repeats 3 --workers $w >> $O
  done
  ft calibk --n 300 --repeats 3 --workers 1 >> $O
  ft calibk --n 50 --workers 2 >> $O      # expected to fail: PricingK is not a locked Space
}

table() {
  $PY - <<'EOF'
import json, glob
rows = []
try:
    print('call overhead (compiled, ns/call):', json.load(open('results/rerun_overhead.json'))['ns_per_call_min_of_7'])
except Exception as e:
    print('no overhead result', e)
for f in sorted(glob.glob('results/rerun_[ABCD].jsonl')):
    for l in open(f):
        d = json.loads(l)
        if d.get('failed') or 'shape' not in d:
            print('FAILED', l.strip()[:200]); continue
        rows.append(d)
print(f"{'runtime':8} {'shape':12} {'var':3} {'tgt':3} {'n':>5} {'w':>2} {'min ms/pt':>10} {'med ms/pt':>10} {'evals':>6} {'max':>4} statuses / extra / load")
for d in rows:
    n = d['n']
    st = ','.join(f'{k}:{v}' for k, v in d['statuses'].items())
    ex = d['extra'].get('batched_evaluations') or d['extra'].get('projections') or ''
    mem = f"rss {d['rss_mb_start']:.0f}->{d['rss_mb_after_gc'][-1]:.0f}MB" if d.get('retain') or d['shape'] in ('calib',) and n == 1000 and d['repeats'] == 1 else ''
    print(f"{d['runtime'][:8]:8} {d['shape']:12} {d['variant']:3} {d['target']:3} {n:5} {d['workers']:2} "
          f"{d['per_point_ms_min']:10.3f} {1000*d['median_s']/n:10.3f} {d['evaluations_mean']:6.2f} {d['evaluations_max']:4} "
          f"{st} {ex} {mem} load={d['loadavg'][0]:.1f}")
EOF
}

case "${1:-all}" in
  A) groupA ;; B) groupB ;; C) groupC ;; D) groupD ;; table) table ;;
  all) groupA; groupB; groupC; groupD; table ;;
esac
