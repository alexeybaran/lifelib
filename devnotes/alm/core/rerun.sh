#!/usr/bin/env bash
# CORE-1: tests and headline numbers from built artifacts (4-core machine; timed in REPORT).
#
# Builds (outside the repository, ~/alm_build/core1), made once (README "Build"):
#   python build_ext.py                                   # kernels, 3.13 (~1 min)
#   ~/.venv-alm-ft/bin/python build_ext.py ~/alm_build/core1/pkg314t   # kernels, 3.14t
#   python bench/parity.py build ~/alm_build/core1/small      # THE compiled model: the T = 36
#       # parity model on the designed trace sample, ranges declared to 600 months (~10 min);
#       # every other model is exported only and runs compiled with its inputs bound
#       # (model.export.load(DIR, 'core_model_cy') -> model.compile.load_bound)
#   python bench/w1_build.py ~/alm_build/core1/w1             # W1 export (T = 600, 5,000 units)
#   python bench/cohorts.py build ~/alm_build/core1/cohorts   # many small cohorts
#   python bench/parallel.py build ~/alm_build/core1/par 600 5000     # scenarios in parallel
#   python bench/parallel.py build ~/alm_build/core1/par240 240 2000  # memory: 4 vs 16 paths
# usage: bash rerun.sh [--full]   (--full: W1 compiled 7 repeats, runs 2-4, the full-horizon
#        W1 parity, the cohorts table)
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
B=~/alm_build/core1
PY=~/.venv-alm/bin/python
PYT=~/.venv-alm-ft/bin/python
cd "$HERE"
OUT="$B/rerun_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"
uptime | tee "$OUT/uptime_start.txt"
[ -d "$B/pkg/almcore" ] || $PY build_ext.py > "$OUT/build_ext.log" 2>&1

echo "== library tests: compiled kernels, then pure Python"
$PY -m pytest -q tests/test_almcore.py tests/test_mandate.py 2>&1 | tail -1
ALMCORE_PURE=1 $PY -m pytest -q tests/test_almcore.py 2>&1 | tail -1
echo "== model tests (exported test model, T = 36) and live-modelx tests"
$PY -m pytest -q tests/test_model.py 2>&1 | tail -1
$PY -m pytest -q tests/test_live.py 2>&1 | tail -1

echo "== live == exported == compiled (T = 36; 3 paths x 4 runs)"
if [ -d "$B/small/core_model_cy" ]; then
  $PY bench/parity.py check "$B/small" > "$OUT/parity.json" 2>/dev/null
  # (HiGHS prints a banner on stdout: the JSON starts at the first '{')
  $PY -c "import json; t=open('$OUT/parity.json').read(); d=json.loads(t[t.index('{'):]); print('worst rel', d['worst_rel'], 'bit-equal', d['bit_equal'])"
fi

echo "== W1: 600 months, 5,000-unit sustained book, ~1,000 candidates x 49 decisions (one core)"
N=1; [ "${1:-}" = "--full" ] && N=7
for i in $(seq "$N"); do
  taskset -c 0 $PY bench/w1.py "$B/w1" core_model_cy 0 2>/dev/null | grep '^{' >> "$OUT/w1_compiled.jsonl"
done
taskset -c 0 $PY bench/w1.py "$B/w1" core_model_cy 1 2>/dev/null | grep '^{' >> "$OUT/w1_compiled_selective.jsonl"
if [ "${1:-}" = "--full" ]; then
  for r in 2 3 4; do      # LP; rule merged at decisions; LP + monthly reinvestment (merged > 12)
    taskset -c 0 $PY bench/w1.py "$B/w1" core_model_cy $r 2>/dev/null | grep '^{' >> "$OUT/w1_compiled_r$r.jsonl"
  done
fi
$PY bench/summarize.py w1 "$OUT"/w1_compiled*.jsonl
if [ "${1:-}" = "--full" ]; then
  echo "== W1 trading (owner 2026-12-03): turnover, bid-offer, derivative notional; runs 0 2 4, LP at bid-offer x0 / x5 (5-8), rule key rates by swaps / bonds (9, 10), reinvestment source decision / hybrid (11, 12)"
  $PY bench/w1_trading.py "$B/w1" core_model_cy 0 2 4 5 6 7 8 9 10 11 12 13 14 2>/dev/null | grep '^{' > "$OUT/w1_trading.jsonl"
  $PY -c "
import json
for l in open('$OUT/w1_trading.jsonl'):
    d = json.loads(l)
    print('run %d %-40s turnover %.2f%% (max %.1f%%) sales %.2f%% purchases %.2f%% forced %.2f%% switches>5%% %d bid-offer %.2fbp (bonds %.0f derivs %.0f) all-months cost %.0f deriv notional traded %.0f held %.0f round trips %.0f reinvested %.0f unplaced %.0f cash %s drift %s kr %s' % (
        d['run'], d['label'], 100*d['turnover_share'], 100*d['turnover_share_max'], 100*d['sales_share'], 100*d['purchases_share'],
        100*d['forced_share'], d['decisions_switch_over_5pct'], 1e4*d['bidoffer_share'], d['bidoffer_bonds'], d['bidoffer_derivs'],
        d['trading_cost_all_months'], d['deriv_notional_traded'], d['deriv_notional_held_mean'], d['round_trip'], d['reinvested'],
        d['unplaced'], d['cash_share_mean'], d['saa_drift_mean'], {k: round(v) for k, v in d['kr_rebalance'].items()}))
"
fi
echo "== compile (designed trace sample, once): the T = 36 parity model, ranges to 600 months; W1 runs on it, inputs bound"
cat "$B/small/compile_stats.json" 2>/dev/null | tr -d '\n '; echo
if [ "${1:-}" = "--full" ]; then
  echo "== W1 exported vs compiled (the small model, W1 inputs bound), full horizon (600 months), runs 0-4, 11, 12; beyond a declared range"
  # two processes (seven runs of both packages in one did not fit in memory)
  $PY bench/w1_parity.py "$B/w1" 0 1 2 3 4 2>/dev/null > "$OUT/w1_parity.json"
  $PY bench/w1_parity.py "$B/w1" 11 12 2>/dev/null > "$OUT/w1_parity_11_12.json"
  for f in w1_parity.json w1_parity_11_12.json; do
    $PY -c "import json; t=open('$OUT/$f').read(); d=json.loads(t[t.index('{'):]); print('$f', 'worst rel', d['worst_rel'], 'not bit-equal', d['not_bit_equal'], 'beyond:', d['beyond_declared_range'])"
  done
fi
if [ "${1:-}" = "--full" ]; then
  echo "== LP tie-break (sixth check): every LP decision of W1 runs 2, 4, 11, 12 alone under HiGHS seeds 0 / 7 / 13 and inputs x (1 + 1e-12 N); whole runs at seeds 0 / 7 / 13"
  $PY bench/tiebreak.py dump "$B/w1" core_model_cy "$B/tiebreak_inputs" 2 4 11 12 2>/dev/null | grep '^{' > "$OUT/tiebreak_dump.jsonl"
  # the earlier mechanism (tolerances 1e-7, no pass), the same tolerances without the pass, the
  # pass; and the sixth check's face (absolute 1e-7, no accept test) for comparison
  $PY bench/tiebreak.py sweep "$B/tiebreak_inputs" nolex,ftol:1e-7 nolex lex 'tol:1e-7,rtol:0,acc:1e9' 2>/dev/null | grep '^{' > "$OUT/tiebreak_sweep.jsonl"
  $PY bench/tiebreak.py runs "$B/w1" core_model_cy 2 4 11 12 2>/dev/null | grep '^{' > "$OUT/tiebreak_runs.jsonl"
  # sensitivity (seventh check): the book scaled by 1 + 1e-7 N(0, 1) (and 1e-9 / 1e-12), every
  # LP decision of runs 2, 4, 11, 12 and of the bid-offer x0 runs 5 and 7
  $PY bench/tiebreak.py dump "$B/w1" core_model_cy "$B/tiebreak_inputs_57" 5 7 2>/dev/null | grep '^{' >> "$OUT/tiebreak_dump.jsonl"
  for rel in 1e-7 1e-9 1e-12; do
    $PY bench/tiebreak.py sens $rel "$B/tiebreak_inputs" "$B/tiebreak_inputs_57" 2>/dev/null | grep '^{' >> "$OUT/tiebreak_sens.jsonl"
  done
  $PY -c "
import json
for l in open('$OUT/tiebreak_sweep.jsonl'):
    d = json.loads(l)
    print('decisions alone, %-24s %d decisions, plans differing %d, changed by the pass %s, pass rejected %s, objective given up mean %.2e max %.2e bp, optimiser %.4f s (same run without the pass %.4f s)' % (d['variant'], d['decisions'], d['plans_differing'], d.get('plans_changed_by_pass'), d.get('pass_rejected'), d['loss_bp_mean'], d['loss_bp_max'], d['optimiser_s_mean'], d['optimiser_s_mean_without_pass']))
for l in open('$OUT/tiebreak_sens.jsonl'):
    d = json.loads(l)
    print('book x (1 + %g N): %-12s %d decisions, %d jump, turnover share change max %.3e mean %.3e, bid-offer change max %.3g, objective change max %.2e (rel)' % (d['rel'], d['run'], d['decisions'], d['decisions_jumping'], d['d_turnover_share_max'], d['d_turnover_share_mean'], d['d_bidoffer_max'], d['d_objective_rel_max']))
for l in open('$OUT/tiebreak_runs.jsonl'):
    d = json.loads(l)
    print('whole run %d: %d months; months differing at seed 7: %d, seed 13: %d' % (d['run'], d['months'], d['seed 7']['months_differing'], d['seed 13']['months_differing']))
"
fi
if [ "${1:-}" = "--full" ]; then
  echo "== fingerprint (seventh check): inputs and pre-decision state of W1 (exported and compiled) and the fixture, to compare machines (bench/fingerprint.py compare)"
  $PY bench/fingerprint.py run w1 "$B/w1" fixture 2>/dev/null | grep '^{' > "$OUT/fingerprint.jsonl"
  grep -c sha256 "$OUT/fingerprint.jsonl"
fi
if [ "${1:-}" = "--full" ]; then
  echo "== the model's checks on a plan (ninth check M2): their time inside W1 runs 0 (rule) and 2 (LP), exported"
  $PY bench/w1_check_time.py "$B/w1" core_model 0 2 2>/dev/null | grep '^{' > "$OUT/w1_check_time.jsonl"
  cat "$OUT/w1_check_time.jsonl"
fi
echo "== memory per path (review finding 3): peak RSS collecting 4 vs 16 paths (T = 240, 2,000 units)"
for n in 4 16; do
  taskset -c 0 $PY bench/parallel.py run "$B/par240" core_model 1 $n 2>/dev/null | grep '^{' >> "$OUT/mem_paths.jsonl"
done
$PY -c "import json; [print(d['paths'], 'paths:', round(d['peak_rss_mb']), 'MB,', round(d['seconds'], 1), 's') for d in map(json.loads, open('$OUT/mem_paths.jsonl'))]"

echo "== scenarios in parallel (exported, 3.14t, annuity liabilities): 1 / 4 workers, 4 paths"
for w in 1 4; do
  ALMCORE_PATH=$B/pkg314t $PYT bench/parallel.py run "$B/par" core_model $w 4 2>/dev/null | grep '^{' >> "$OUT/parallel.jsonl"
done
$PY bench/summarize.py parallel "$OUT/parallel.jsonl"

if [ "${1:-}" = "--full" ]; then
  echo "== many small cohorts: monthly decisions, 240 months (merge off / every decision / >12 / >48)"
  for r in 0 1 2 3; do
    taskset -c 0 $PY bench/cohorts.py run "$B/cohorts" $r 2>/dev/null | grep '^{' >> "$OUT/cohorts.jsonl"
  done
  $PY bench/summarize.py cohorts "$OUT/cohorts.jsonl"
fi
uptime | tee "$OUT/uptime_end.txt"
echo "raw output: $OUT"
