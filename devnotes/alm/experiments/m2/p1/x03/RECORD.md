# X3 Outputs: aggregated by default, detail on request

| | |
|---|---|
| Plan reference | hypothesis H3, experiment X3, axis B (B2 output specification + reducers; B3 detail by re-run from a checkpoint, see `../x15/RECORD.md`) |
| Worker, dates | A2, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a2`; Milestone I build `/root/alm_build/core1` |
| State | done: partial pass (≤ 10 % and memory flat pass; ≤ 0.10 s fails: 0.128 s) |

## Question
H3: aggregated output costs clearly less than full detail, and each level costs in
proportion. Can the step keep a default aggregated output for ≤ 10 % of its monthly loop
and ≤ 0.10 s per 600-month run, with memory flat in months, and do detail sums equal the
aggregates?

## Pass condition (fixed before running)
- Default aggregated output (class x currency totals per month) adds ≤ 10 % to the step's
  monthly loop and ≤ 0.10 s per 600-month run (run 0, timing protocol X1-SPEC §6).
- Memory flat in months for the aggregated output (in memory) and for every level streamed.
- Detail sums equal aggregates to T-1 (1e-12 relative to the month's balance).

## Setup
- Reducers `m2/outputs.py: Reducer` (the emit function of the step): levels portfolio
  (by instrument currency), class (by class = contract `sector`, and currency: the default),
  cohort (per cohort, by currency), instrument (every held row with its cohort, row and
  origin). Measures per held row: units, value (`u pv`), cash-instrument value, derivative
  value, book value (`u` x price paid). Every level also keeps the month's cash,
  collateral, receipts, trade cash and value. Reducers are sums (`np.bincount`); ratios are
  ratios of sums. Sinks: in memory (a list) or streamed (`FileSink`: each month pickled to a
  file in `/root/alm_build/m2/a2/x03/`).
- Script `outputs_run.py`: `--time` (quiet-run, `taskset -c 3`, replay mode, contexts and
  pools built before the clock; the reducer's own time accumulated around each call),
  `--memory N` (streamed month inputs as `x01/memory_a2s.py`; tracemalloc), `--check`.

## Results

### Detail sums equal aggregates (`results/check_0.json`, `check_2.json`)
One run keeping all four levels; worst over 600 months, relative to the month's balance:

| | Run 0 | Run 2 |
|---|---|---|
| instrument rows regrouped by (class, currency) vs class level | 1.6e-14 | 1.0e-14 |
| class level summed vs portfolio level | 2.9e-15 | 2.7e-15 |
| cohort level summed vs portfolio level | 0 | 0 |
| portfolio value + cash - collateral vs the step's value | 2.3e-15 | 2.2e-15 |

(Units are compared but not meaningful summed across instruments.)

### Time (`results/timing.jsonl`), run 0, min (median) of 3, seconds
Reducer time accumulated around each call; loop with no output 2.260 (2.284).

| Level, sink | Reducer | % of the loop | Loop | Output size |
|---|---|---|---|---|
| portfolio, memory | 0.149 (0.151) | 6.6 % | 2.359 | 0.11 MB |
| **class (default), memory** | **0.128 (0.136)** | **5.7 %** | 2.178 | 0.38 MB |
| class, stream | 0.156 (0.156) | 6.9 % | 2.217 | 0.55 MB |
| cohort, memory | 0.162 (0.175) | 7.2 % | 2.241 | 1.41 MB |
| instrument, memory | 0.319 (0.326) | 14.1 % | 2.480 | 174 MB |
| instrument, stream | 0.449 (0.467) | 19.8 % | 2.493 | 174 MB |

Load 1.2-1.5 at start. A first version (`results/timing_v1.jsonl`, load 2.1-2.5) without the
per-cohort cache of unit-only sums: class 0.131 s; the cache changed little.

### Memory (`results/memory.jsonl`; v1 in `memory_v1.jsonl`), run 0, streamed month inputs, MB

| Level, sink | Loop peak 120 / 300 / 600 | Retained at end 120 / 300 / 600 |
|---|---|---|
| none | 13.3 / 33.0 / 53.9 | 3.1 / 14.9 / 24.2 |
| class, memory | 13.5 / 33.7 / 55.1 | 3.5 / 15.6 / 29.2 |
| instrument, memory | 45.3 / 121.5 / 227.8 | 40.7 / 103.0 / 202.5 |
| instrument, stream | 13.4 / 34.2 / 55.1 | 3.3 / 15.1 / 24.3 |

The growth of "none" itself is the held book (X1 §3). The class output adds 0.4-1.2 MB
of peak (0.38 MB of records at 600 months, plus the reducer's per-cohort key arrays, bounded
by the cohorts held); instrument detail in memory grows 0.29 MB a month; streamed it does
not grow.

## Result against the pass condition
- ≤ 10 % of the loop: **pass** (class 5.7 %; every aggregated level ≤ 7.2 %).
- ≤ 0.10 s per 600-month run: **fail**, 0.128 s (min) for the default class level, 0.149 s
  portfolio. The cost is calls, not arithmetic: three `bincount`s per held cohort and month
  (about 30 cohorts held late in run 0: some 50,000 small numpy calls).
- Memory flat: **pass** for aggregated output (in memory) and for every level streamed;
  instrument detail in memory grows by design.
- Detail sums equal aggregates: **pass** (≤ 1.6e-14).

## What this means
- B2 (output specification + reducers) works on the step: aggregated output is a small
  share of the loop, memory flat, detail reconciles to the aggregates.
- To meet 0.10 s: reduce per cohort-month calls: sum by class inside the valuation kernel
  (the kernel visits every held row already; keys are fixed per row) or concatenate the
  cohorts' rows once per month. Not built; estimate from the call count: under 0.03 s.
- Detail on request: streamed instrument detail costs 0.45 s per run (20 %) and 174 MB of
  disk; the re-run from a checkpoint (X15) gives it for a period only.

## Not done, limits
- Run 0 only timed (run 2 checked for equality only).
- Months subset and ratio measures (weighted means, durations as ratios of sums) not
  exercised: the reducer supports months; ratios would be computed from the sums kept.
- Streams are pickled numpy records in one file, not a columnar format.

## Reproduce
    cd devnotes/alm/experiments/m2/p1/x03
    /root/.venv-alm/bin/python outputs_run.py 0 --check
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python outputs_run.py 0 class memory --time
    /root/.venv-alm/bin/python outputs_run.py 0 instrument stream --memory 600
