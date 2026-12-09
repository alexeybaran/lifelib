#!/bin/sh
# usage: proof.sh NAME BUILD PYTHONPATH   (not timed)
# Proof of a configuration against the existing full build (NA/dv01-9599, 9599e52):
# run_cfg.py outputs (every collected value) on the twins and the shipped book with the one-tenor
# shock file (base + shock 0), and the shipped book with the twelve-tenor file (base + all 12
# shocks), compared exactly; and the sweep (sweep.py, Actual to t = 0) compared item-Cell by
# item-Cell. Appends to /root/alm_build/m2/s0a/proof/proof.log.
S=$(cd "$(dirname "$0")" && pwd)
NAME=$1; BUILD=$2; PP=$3
P=/root/alm_build/m2/s0a/proof; I=/root/alm_build/m2/s0a/inputs
REF=/root/alm_build/m2/native-analysis/dv01-9599; REFPP=/home/user/alm_build/m2-s0a
PY="nice -n 10 /root/.venv-alm/bin/python"
mkdir -p $P/ref $P/$NAME
{
echo "== $NAME $BUILD $(date -u +%FT%TZ)"
for case in "twins_p60 -1,0" "shipped_p60 -1,0" "shipped_k12 -1,0,1,2,3,4,5,6,7,8,9,10,11"; do
  set -- $case
  [ -f $P/ref/run_$1.json ] || PYTHONPATH=$REFPP $PY $S/run_cfg.py $REF --input $I/$1 --shocks=$2 --json $P/ref/run_$1.json > /dev/null
  PYTHONPATH=$PP $PY $S/run_cfg.py $BUILD --input $I/$1 --shocks=$2 --json $P/$NAME/run_$1.json > /dev/null
  $PY - $P/ref/run_$1.json $P/$NAME/run_$1.json $1 <<'EOF'
import json, sys
a, b = (json.load(open(f)) for f in sys.argv[1:3])
n = sum(len(v['cf']) + 1 for v in a['valuation'].values())
same_v = a['valuation'] == b['valuation']
same_a = ('actual_individual' not in b) or a['actual_individual'] == b['actual_individual']
print(f"run {sys.argv[3]}: valuation sums {'EQUAL' if same_v else 'DIFFER'} ({n} values), "
      f"actual openings {'EQUAL' if same_a else 'DIFFER'}{'' if 'actual_individual' in b else ' (no Actual)'}")
EOF
done
[ -f $P/ref/sweep_shipped_p60.json ] || PYTHONPATH=$REFPP $PY $S/sweep.py $REF --input $I/shipped_p60 --actual-to 0 --json $P/ref/sweep_shipped_p60.json > /dev/null
PYTHONPATH=$PP $PY $S/sweep.py $BUILD --input $I/shipped_p60 --actual-to 0 --json $P/$NAME/sweep_shipped_p60.json > /dev/null
echo "sweep shipped_p60 (Actual to t=0):"
$PY $S/compare_sweeps.py $P/ref/sweep_shipped_p60.json $P/$NAME/sweep_shipped_p60.json > $P/$NAME/sweep_compare.txt
head -1 $P/$NAME/sweep_compare.txt
grep DIFF $P/$NAME/sweep_compare.txt | awk '{print $2}' | sed 's/\[[^]]*\]\./ /' | sort | uniq -c
} >> $P/proof.log 2>&1
