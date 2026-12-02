# ABS-2 — loan library and Cells split for the ABS prototype

**Status:** revised 2026-12-02 after the owner's decisions on the first version (`11ddf2e`):
exact loan-level calculation only (no buckets); the kernel is the only implementation of the
loan mechanics (no scalar Cells mirroring it; correctness rests on the independent oracle
`tests/oracle.py`); rates supplied to the engine are the whole behavioural interface; the
standard default model does not react to rates. CPython 3.13.18, free-threaded 3.14.6, Cython
3.3.2; the owner's modelx (`cf0da32`) and modelx-cython (`9599e52`) branches unmodified. PLAN
§1 protocol: fresh process, min / median of 7 repeats (3 above ~5 s, 1 above 60 s), `taskset
-c 0` for one thread; alone on the machine (no quiet-run lock exists here; `rerun.sh` takes it
where it does). Raw: `results/` (`*_11ddf2e*`: the first version).

## Answer

* **The agreed split works and costs almost nothing when the tables are bounded.** The generic
  engine fed by the library's formulas equals the fused entry point **bit for bit** and costs
  2-15% more time with tables per loan, nothing with tables per chunk. Rate tables per
  loan × month × view are the only real cost: 193 MB at one valuation date (10,000 loans,
  6 views); per chunk of 256 loans 5 MB; fused none.
* **Headline, 10,000 loans, 360 months, compiled, one thread:** one path 0.18 s; one valuation
  date (base + 5 key rates + spread, 4 tranches) **0.63 s**; 30 annual dates 10.3-10.5 s. Four
  threads (3.14t): 0.05 / **0.19** / 3.0 s. X-ABS's kernel (orchestrator's quiet rerun): 0.19 /
  0.73 / 9.0 s.
* **User rates from Cells** (iv) cost 3.1-3.7x the fused path (2.0 s per date) and 600 MB.
* Every variant equals the independent oracle to ≤ 2.7e-13 (live, export, compiled; 3.13 and
  3.14t; 1 and 4 workers), on scenarios hitting every waterfall branch and a revolving pool.

## The split as built

| Library `loanlib/` (Cython pure-Python mode, `.pxd`, `ccall`; runs as Python unbuilt) | lines |
|---|---:|
| `engine.amortise`: contracts, IO, ARM resets, scheduled / unscheduled principal, defaults, the recovery-lag bookkeeping, pool rows by month and cohort, loan states at requested closes; SMM, MDR, severity, lag are **inputs** (tables by loan, group of loans or one shared row; by month or by age; per view or shared) | 164 |
| `behaviour`: standard formulas (seasoning ramp + refinancing S-curve + burnout; hazard by FICO/LTV × age curve × IO payment shock; severity by LTV), coefficients as arrays, and the fillers | 166 |
| `fused.project_std`: the same functions inside the loan loop (loans → views → months; default rates once per loan) | 148 |
| `api`: chunks (results independent of the thread count), threads (GIL released) | 159 |

| Cells (`cells/`, `model.py`) | lines |
|---|---:|
| Behaviour (coefficients, `prepay_model`, `default_model`, `method`; user CPR/CDR by age), Data, Mkt, Terms | 111 |
| Path (projection by Behaviour, purchases recursion, hand-off, receipts, `book()`), Date (views, live loans, projection of 6 views, `vk()` with release), Deal, View | 287 |
| Waterfall (fees, interest by seniority, reserve, cumulative-loss and OC triggers, OC step-down, sequential / pro-rata by group, write-downs, clean-up call; any number of tranches) | 217 |
| Rates: per-loan rate Cells feeding the engine (user rates; as shipped the standard model) + 4 derived Spaces (path / date × cut-off / purchases) | 237 |
| builder | 95 |

The revision removed 56 library and 159 Cells lines (693 → 637, 1,106 → 947): the bucket
option, the reference mechanics Cells (balance, defaults, flows, states per loan) and their
collect plumbing; the rate Cells stayed, trimmed to rates.

**Default model and rates (owner's Q4).** The standard default rate has never had a market
input: hazard by FICO and LTV × age curve × a payment shock in the 12 months after an IO period
(by age, not by rate); one default table serves every view. Prepayment is the only
rate-sensitive formula; it shares no code with the default formula but the annual-to-monthly
conversion, so nothing changed in the formulas. Two tests now pin it
(`test_default_rates_do_not_react_to_the_market`, `test_default_rate_cells_ignore_the_market`).

## Parity

`results/parity.jsonl` (5 variants × live / export / compiled 3.13 / compiled 3.14t × 1 and 4
workers, 25 runs): all ≤ 2.7e-13 relative to the oracle (rows, tranche cash, rows of three views
at two or three dates, V; K relative to the value). Branch coverage: reserve draws 139
tranche-months, unpaid interest 830, top-ups 79, releases 5, trigger failed 1,036 months, pro
rata 164, write-downs 94, clean-up calls 3; purchases 2.2e-15. Bit for bit: fused = tables =
chunked (compiled and Python, 1 and 4 threads); rates from Cells give the fused FlowBook; the
date's base view continues the path exactly when the market after v is the one implied at v; a
path changed after month 60 leaves V and K at months ≤ 60 identical. 16 pytest tests, all
against the oracle or the library (none against model Cells); the revolving pool is now also a
pytest test.

## Cost (10,000 loans, compiled; full matrix from the first version, unchanged code paths)

| one thread (3.13), s | path | date | 30 dates | peak RSS: path / date / 30 dates | rate tables (one date) |
|---|---:|---:|---:|---:|---:|
| (i) fused | 0.177 | 0.630 | 10.5 | 82 / 89 / 99 MB | none |
| (ii) tables per loan | 0.189 | 0.643 | 12.0 | 137 / 282 / 286 MB | 193 MB (smm 173 + mdr 29) |
| (ii-c) tables per chunk | 0.170 | 0.618 | 10.1 | 82 / 95 / 104 MB | 4.9 MB per thread |
| (iv) rates from Cells | 0.652 | 1.97 | 32.4 | 202 / 602 / 606 MB | 193 MB + collect results |

| 3.14t, 1 / 4 threads (library) or workers (Cells) | path | date | 30 dates |
|---|---:|---:|---:|
| (i) fused | 0.186 / 0.051 | 0.637 / 0.185 | 10.5 / 3.0 |
| (ii) tables per loan (fill single-threaded) | 0.176 / 0.135 | 0.640 / 0.464 | 9.4 / 7.5 |
| (ii-c) tables per chunk | 0.172 / 0.056 | 0.653 / 0.184 | 10.1 / 3.0 |
| (iv) rates from Cells | 0.91 / 0.75 | 2.37 / 2.05 | 34.5 / 9.7 |

| `rerun.sh`, one thread, s (min of 3) | before (`11ddf2e`) | after |
|---|---:|---:|
| fused path / date / 30 dates | 0.176 / 0.695 / 10.5 | 0.184 / 0.637 / 10.3 |
| tables per loan, path / date | 0.179 / 0.673 | 0.178 / 0.644 |
| tables per chunk, path / date | 0.170 / 0.614 | 0.171 / 0.621 |
| rates from Cells, path / date | 0.719 / 1.877 | 0.678-0.993 / 1.941 |
| fused date, 4 threads (3.14t) | 0.184 | 0.189 |

At 100 and 1,000 loans every variant scales linearly (`results/bench_tables.md`). Library
alone (3.14t): fused 0.172 / 0.628 s, 4 threads 0.052 / 0.192 s. **Revolving pool** (24 months
buying 2-44 of 50 templates, 531 purchases): fused path 0.19 s, date at month 12 0.87 s.

A later option, measured in the first version and removed: rate tables per behavioural bucket
(1,205 prepayment and 2,355 default buckets) ran a date in 0.34 s, 0.54x the fused time, with
monthly pool rows within 0.6% and tranche values within 1.8 bp of face
(`results/grouping_error.jsonl`).

## What the split costs

* **Time:** (ii) +7% path, +2% date, +15% 30 dates over (i) (allocating and filling 200 MB per
  date); (ii-c) none; (iv) 3.1-3.7x (scalar Cells per loan-month, then copied into tables).
* **Memory:** per loan × month × view is 8 B × 361 × 6 × 10,000 = 173 MB per date for the
  prepayment table (default rates are shared by the views: 29 MB); 30 dates at once would be
  6 GB — the date level computes and releases one date at a time. Chunking bounds it at
  chunk × views × months per thread; fused needs nothing.
* **Lines a user reads / changes for the prepayment model** (`results/codesize.json`): the
  formula is 14 lines. (i) read 157 (formula + fused loop), change 217: formula, `fill_prepay`
  and `project_std` must stay in step and be recompiled; (ii) 85 / 85, engine untouched; (iv)
  57 / 42 lines of Cells, edited live; a CPR-by-age curve 5 lines.

## What the new modelx features changed

* **A valuation date is a level** (`Path[s].Date[d]`, nested collect over the dates before the
  clean-up call) that owns its six views (`View[x]`) and releases each with `del View[x]` once
  valued, with no driver code (first version: 30 dates of per-loan Cells peaked at 127 MB,
  X-ABS 441 MB).
* **Domains that depend on the outer item:** a date's rate Cells are a nested collect over the
  loans live at that date (10,000 at month 60, 1,173 at month 348); a month's purchases over
  the templates bought that month (531 instead of 1,200 padded).
* **Parent reference:** `P = Path`, `D = Date` inside `Path[s].Date[d].View[x]` mean the
  enclosing items.

## Platform gaps (reproducers here; modelx and modelx-cython unmodified)

1. **Compile error from a memoryview field of a cimported item class**
   (`repro_memview_vtab.py --abs2`, `results/repro_memview_vtab.txt`): Path's zero-argument
   array Cells cached as a memoryview breaks the C of the grandchild module `_m_Path._m_Date`.
   Workaround: `return_type: object`. A small model does not reproduce it.
2. **Nested collect in compiled models runs in the export's Python loop and accumulator**
   (`repro_nested_accumulate.py`): 5 µs per item at top level, 123 µs nested (361 outputs).
   It now matters only for user rates from Cells (iv).
3. **No workers inside a private item:** a date's nested collect runs serially; dates run in
   parallel (iv: 34.5 → 9.7 s for 30 dates on 4 workers).

## Simplified or not modelled

Residual tranche (owner); balance-dependent behaviours (owner: curtailments, delinquency
states), house prices (LTV static), seasonality, servicer advances; recoveries after month 360
dropped; burnout accrues while before maturity whatever the balance (X-ABS: while the balance
is positive; differs only for loans already dead); one market factor, one currency, no swap, no
early amortisation, mechanical clean-up call; coefficients are uncalibrated placeholders.

## What the decisions may lose

* Without the reference Cells a user can no longer click into one loan's balance and flows by
  month inside the model; per-loan rows are a library call (one loan's slice of the tape) or the
  oracle. A per-loan output of the engine (rows by loan, opt-in) would restore that cheaply.
* The oracle shares the specification with the kernel, not code: a misreading of the spec
  common to both would pass. The first version's third implementation (scalar Cells) agreed
  with both to 2.2e-13 on the same scenarios, which is the evidence kept.
