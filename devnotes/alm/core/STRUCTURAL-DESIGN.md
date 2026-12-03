# Structural change: design note (Milestone II, NOT authorised -- kept for later)

Owner, 2026-12-03: "Deliver milestone 1 and stop." This note was written before that instruction and is committed so it can be used later. No structural code exists. Profile: W1 trial (run 16 of `bench/perf_trial.py`) at 92a64b5.

```text
CORE-1 structural change -- design note (owner: "Do structural changes to dramatically reduce run time")

WHERE THE TIME IS (W1 trial = run 16 of bench/perf_trial.py at 92a64b5, compiled-bound, one core,
min of 3, exclusive times):
  total 9.84 s = run phase 6.14 + read-back of 600 month rows 3.70 (each month_row values the book)
  run phase: expected_ladder 1.47 (3,245 calls), values 0.97 (18,359), rule decide 0.61 (49),
  unit_table 0.61 (1,049; self), receipts_ccy 0.35 (12,379), value_risk 0.29 (1,019),
  mtm_by_netting 0.15 (34,028), apply 0.09, take 0.07, trade_cash 0.03 -> library 4.67 s;
  Cells and the rest 1.48 s.
  Per call these are 0.03-1.5 ms of Python/numpy overhead on arrays of a few thousand rows: the
  arithmetic is milliseconds in total. Decisions (unit tables, ladders, decide) ~2.7 s; the
  monthly projection (values, receipts, margin, apply, Cells) ~3.4 s plus the read-back.

THE STATE
One compact per-run state per month instead of many per-cohort Cells:
* Book: the run's holdings as ONE stacked book (structure of arrays). Rows = every package of
  every live cohort; per row: cohort index, origin (cohort, row), units q, encumbered, and the
  static attributes the month needs (currency, netting set, CSA currency, last payment, has-
  derivative, haircut masks). Legs stacked the same way (row of each leg, ratio, currency,
  cash/derivative flag). A cohort is appended at a decision / reinvestment / merge; rows are
  never re-sorted (merging = re-indexing the cohort column, so merged cohorts lose nothing
  shared: S3's open point). Built incrementally: appending a cohort copies its static arrays
  once.
* Unit tables over a block: for each cohort and each inter-decision block (12 months in W1), per
  unit and month: receipts R[leg, m] (exists today per cohort), values pv / pvc / pvd [row, m],
  derivative stress changes at the block's decision. Computed once per (path, cohort, block) by
  a batched valuation kernel over the block's contexts. The opening cohort's tables are per
  PATH (every run / trial on the path reads them); a purchased cohort's per run.
* Month state (Run.state(t)): cash [C], collateral [NS, C], q [rows] (a view when nothing
  traded), the month's trade summary, metrics (receipts, haircut lost, VM, sweep, costs).

KERNELS (typed, nogil, one call per month for all cohorts; build_ext like legkern / context)
  k1 month_flows(q[n], R_t[nl], leg_row[nl], leg_ratio[nl], leg_ccy[nl], leg_cash[nl],
                 haircut_row[n], out_gross[C], out_lost[C])                -> receipts by ccy
  k2 mtm_netting(q[n], pvd_t[n], netting[n], out[NS])                      -> margin, VM
  k3 value_rows(q[n], pv_t[n], pvc_t[n], pvd_t[n], ccy[n], out[3 + C])     -> value, by ccy
  k4 values_block(book arrays, contexts[m]) -> pv/pvc/pvd [n, m]           -> once per block
  k5 trade_cash(dq[n], leg tables, lv_t[nl], haircut_row[n], ...)          -> only in months
                                                                              with trades
  Signatures for PLAT-1 (direct typed calls from compiled Cells): k1-k3 as above with double[:] /
  long long[:] memoryviews and plain C scalars, returning void into caller-owned out arrays;
  k4 takes the book's leg arrays and a context batch (curves [m, K, G], fx [m, C], fixings).
  Until PLAT-1 delivers, each is ONE Python call per month (k1-k3 fused into one month_step).

CELLS
* Stay (names and meaning unchanged; strategy interface and the five framework calls untouched):
  cash(t), coll(t), qty(t), enc(t), value(t), month_row(t), position(t), shortfall(t), id_*(t),
  decision(t), plan(t), trades(t), Decision[dm] and everything a strategy reads (DecisionInputs,
  TradePlan, plan checks, plan_from_units, fund / reinvest overrides).
* Coarsen: the monthly chain cash_pre -> vm -> sweep -> cash / coll / qty becomes Run.state(t)
  (one Cell per month); the existing Cells read from it. Per-cohort per-month Cells (val(d, t),
  rval, dval, receipts(d, t), haircut_rates(d, t, on), cohort economics) become slices of the
  block tables (Cells kept as read-backs, computed lazily from the tables).
* New: Path.unit_block(d, b) for the opening cohort (per path), Run.unit_block(d, b) for a
  purchased cohort, Run.state(t), Path.cand_table(dm, key) (candidate attributes per path:
  S3's remaining part).

DECISIONS
Unit tables = views on the stacked book's rows + the block tables at the decision month (no
per-cohort Python loop); candidate tables per path (static attributes once, values at dm);
expected ladders from the block receipts R (cumulative sums over the window) -- no
expected_ladder per cohort per decision. The rule's decide (~12 ms each) and the LP's solve stay
as they are: they are the floor.

EXPECTED TIME (trial, compiled, one core; from the profile above)
  monthly projection excl. decisions: today ~3.4 s (+3.7 s read-back) -> ~0.3-0.5 s, the read-back
  from the month states at ~0.1 s (600 month_step
  calls ~0.1 s; block valuation of ~30 cohorts x 50 blocks ~0.2 s; Cells ~0.1 s)
  unit tables + ladders: today ~2.1 s -> ~0.2 s
  rule decide: 0.6 s (floor; 49 x 12 ms)  => rule trial ~1.2-1.5 s   (target 1.5 s)
  LP solve: ~1.8 s (49 x ~37 ms, HiGHS)   => LP trial ~2.5-3 s       (target 3 s)
  nine-path Bermuda on 4 workers: (9 paths x ~8 trials x ~1.5 s) / ~3.4x scaling ~ 30-40 s
  per path set + the per-path part (market, liabilities, opening tables ~2-3 s each) -> well
  under 2 minutes IF the kernels release the GIL (3.14t).
Unreachable? Not on this profile; the risk is the compiled Cells' Python overhead per call
(today ~10% gain from compiling), which is why the hot path must be one call per month.

INTERFACES
No change to the strategy interface or the five calls. Changes: per-cohort Cells become
read-backs (same names and values); new Cells listed above; the cohort merge no longer
rebuilds unit tables (re-indexing). FW-1 reads: its list is pending; every Cell name it reads stays
(as a read-back where it is no longer on the hot path).

RISKS
* Summation order: receipts / values summed over the stacked book instead of per cohort then
  across cohorts -> differences ~1e-15 relative; each documented; fingerprint and W1 tables
  regenerated and compared old vs new (bit-identical where the order is unchanged).
* Memory: block tables (rows x 12 months x 3 values) ~ 5,000 x 12 x 3 x 8 B = 1.4 MB per run
  per block, released per block; peak must not grow (reported).
* Compile: Run.state returns a struct (dict of arrays) -- typed as object; the kernels are
  called from Python inside the Cell until PLAT-1's direct calls exist.
* Replay stays independent (it recomputes from plans and unit tables, not from the state).

STEPS (each a commit keeping suites green, with a before/after table)
 1. exclusive timing in bench/runlib (nested calls no longer double-counted); baseline table
 2. stacked book + month_step (k1-k3) behind Run.state(t); the monthly Cells read it
 3. block valuation (k4) + per-path opening tables + per-run purchased-cohort tables
 4. unit tables as views, ladders from blocks, candidate tables per path
 5. nogil compiled kernels; workers on 3.14t; nine-path measurement
```

PLAT-1 (modelx-cython aa2867b, unreviewed): a compiled Cell calls a kernel directly when the kernel is a Cython module with a `.pxd`, functions `cpdef ... noexcept nogil` at top level, held as a Reference, listed in the spec as `native_kernels`; ~10 ns per call with C numbers, ~110 ns with an ndarray argument -- so arrays once per month or block, not per cohort. FW-1 compatibility surface: `frameworks/bermuda/CORE_USES.md` on its branch (ec52174).
