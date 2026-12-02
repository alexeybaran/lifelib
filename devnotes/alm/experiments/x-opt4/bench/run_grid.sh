#!/bin/bash
# The Part B grid (~30 min on the idle 4-core VM).  Raw JSONL to $XOPT4_RAW (default
# ../results/raw).  Single-thread numbers under taskset -c 0; fresh process per configuration.
set -u
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt4/venv313/bin/python}
PYT=${PYT:-$HOME/alm_build/x-opt4/venv314t/bin/python}
export XOPT4_RAW=${XOPT4_RAW:-$(cd .. && pwd)/results/raw}
mkdir -p "$XOPT4_RAW"
uptime > "$XOPT4_RAW/grid.uptime"
one() { taskset -c 0 "$PY" -W ignore "$@" > /dev/null 2>> "$XOPT4_RAW/grid.err" || echo "FAILED $*" >> "$XOPT4_RAW/grid.err"; }
SIZES="5000:1000 10000:10000"
[ -f $HOME/alm_build/x-opt4/seq_5000_1000.pkl ] || "$PY" record_seq.py 5000 1000
[ -f $HOME/alm_build/x-opt4/seq_10000_10000.pkl ] || "$PY" record_seq.py 10000 10000
echo "== decisions"
for s in $SIZES; do N=${s%:*}; M=${s#*:}
  for L in new xopt2; do for K in 0 300; do one bench_decision.py $N $M $K $L 7; done; done
  one bench_decision.py $N $M 0 new 7 round
  one bench_decision.py $N $M 0 xopt2 7 round
  one bench_decision.py $N $M 0 new 7 rule
done
echo "== sequences"
for s in $SIZES; do N=${s%:*}; M=${s#*:}
  for q in shock trials proj; do
    for mk in cold:0 reuse:0 warm:0 cold:300 warm:300; do one bench_seq.py $q $N $M ${mk%:*} ${mk#*:} 7; done
  done
done
echo "== HiGHS options"
for s in $SIZES; do N=${s%:*}; M=${s#*:}
  "$PY" -c "import sys; sys.path.insert(0,'.'); import bench_highs" 2>/dev/null
  for o in 'default (dual, no presolve, 1 thread)' 'presolve on' 'primal simplex' \
           'dual: Dantzig pricing' 'dual: Devex pricing' 'dual: steepest edge' 'no scaling' \
           'max-value scaling' 'crash (LTSF)' 'crash (Bixby)' 'interior point' \
           'interior point, no crossover'; do one bench_highs.py $N $M "$o" 7; done
  for o in 'parallel dual (SIP), 4 threads' 'parallel dual (PAMI), 4 threads'; do
    taskset -c 0-3 "$PY" -W ignore bench_highs.py $N $M "$o" 7 > /dev/null 2>> "$XOPT4_RAW/grid.err"; done
  timeout 900 taskset -c 0 "$PY" -W ignore bench_highs.py $N $M 'PDLP' 1 > /dev/null 2>> "$XOPT4_RAW/grid.err"
done
echo "== workers"
for s in $SIZES; do N=${s%:*}; M=${s#*:}
  for w in decide session solve build; do
    ALMOPT_KERNEL=$HOME/alm_build/x-opt4/kernel314t taskset -c 0-3 "$PYT" -W ignore bench_threads.py $N $M $w 8 3 > /dev/null 2>> "$XOPT4_RAW/grid.err"
  done
  taskset -c 0-3 "$PY" -W ignore bench_threads.py $N $M decide 8 3 > /dev/null 2>> "$XOPT4_RAW/grid.err"
done
uptime >> "$XOPT4_RAW/grid.uptime"
echo done
