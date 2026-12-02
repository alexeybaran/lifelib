# ABS-2 — loan library and Cells split for the ABS prototype

**Status:** done, 2026-12-02, alone on the machine (4 cores; load per row in the raw files).
CPython 3.13.18, free-threaded 3.14.6, Cython 3.3.2; the owner's modelx (`cf0da32`) and
modelx-cython (`9599e52`) branches unmodified. PLAN §1 protocol: fresh process, min / median of
7 repeats (3 above ~5 s, 1 above 60 s), `taskset -c 0` for one thread. Raw: `results/`.
`rerun.sh`: tests, parity and headline rows from the builds in about 10 minutes.

## Answer

* **The agreed split works and costs almost nothing when the tables are bounded.** The generic
  engine fed by the library's formulas equals the fused entry point **bit for bit** and costs
  2-15% more time with tables per loan, nothing with tables per chunk. Rate tables per
  loan × month × view are the only real cost: 193 MB at one valuation date (10,000 loans,
  6 views); per chunk of 256 loans 5 MB; per behavioural bucket 26 MB; fused none.
* **Headline, 10,000 loans, 360 months, compiled, one thread:** one path 0.18 s; one valuation
  date (base + 5 key rates + spread, 4 tranches) **0.63 s**; 30 annual dates 10.5 s. Four
  threads (3.14t): 0.05 / **0.19** / 3.0 s. X-ABS's kernel (orchestrator's quiet rerun): 0.19 /
  0.73 / 9.0 s.
* **User rates from Cells** (iv) cost 3.1-3.7x the fused path (2.0 s per date) and 600 MB; the
  **scalar reference Cells** (v) 2.1 s per path, 8.5 s per date, 143 s for 30 dates (52 s on 4
  workers) but peak memory 127 MB over 30 dates (X-ABS: 441 MB) — the date level releases
  everything.
* Every variant equals the independent oracle to ≤ 3.1e-13 (live, export, compiled; 3.13 and
  3.14t; 1 and 4 workers), on scenarios hitting every waterfall branch and a revolving pool.

## The split as built

| Library `loanlib/` (Cython pure-Python mode, `.pxd`, `ccall`; runs as Python unbuilt) | lines |
|---|---:|
| `engine.amortise`: contracts, IO, ARM resets, scheduled / unscheduled principal, defaults, the recovery-lag bookkeeping, pool rows by month and cohort, loan states at requested closes; SMM, MDR, severity, lag are **inputs** (tables by loan, bucket or shared row; by month or by age; per view or shared) | 164 |
| `behaviour`: standard formulas (seasoning ramp + refinancing S-curve + burnout; hazard by FICO/LTV × age curve × IO payment shock; severity by LTV), coefficients as arrays, and the fillers | 166 |
| `fused.project_std`: the same functions inside the loan loop (loans → views → months; view-independent default rates once per loan) | 148 |
| `api`: chunks (results independent of the thread count), threads (GIL released), buckets | 215 |

| Cells (`cells/`, `model.py`) | lines |
|---|---:|
| Behaviour (coefficients, `prepay_model`, `default_model`, `method`, `reference`; user CPR/CDR by age), Data, Mkt, Terms | 113 |
| Path (projection by Behaviour, purchases recursion, hand-off, receipts, `book()`), Date (views, live loans, projection of 6 views, `vk()` with release), Deal, View, Buy | 342 |
| Waterfall (fees, interest by seniority, reserve, cumulative-loss and OC triggers, OC step-down, sequential / pro-rata by group, write-downs, clean-up call; any number of tranches) | 217 |
| LoanRef reference Cells + 4 derived loan Spaces (path / date × cut-off / purchases) | 331 |
| builder | 103 |

## Parity

`results/parity.jsonl` (7 variants × live / export / compiled 3.13 / compiled 3.14t × 1 and 4):
all exact variants ≤ 3.1e-13 relative (rows, tranche cash, rows of three views at two or three
dates, V; K relative to the value). Branch coverage: reserve draws 139 tranche-months, unpaid
interest 830, top-ups 79, releases 5, trigger failed 1,036 months, pro rata 164, write-downs 94,
clean-up calls 3. Purchases (path and a key-rate view at month 12) 2.2e-15. Further, bit for bit:
fused = tables = chunked (library, compiled and Python, 1 and 4 threads); Cells-rates (iv),
reference (v) and tables give the fused FlowBook exactly with one chunk; the date's base view
continues the path exactly when the market after v is the one implied at v (hand-off test); a
path changed after month 60 leaves V and K at months ≤ 60 bit-identical (no look-ahead).
15 pytest tests (`tests/`).

## Cost of each variant (10,000 loans, compiled)

| one thread (3.13), s | path | date | 30 dates | peak RSS: path / date / 30 dates | rate tables (one date) |
|---|---:|---:|---:|---:|---:|
| (i) fused | 0.177 | 0.630 | 10.5 | 82 / 89 / 99 MB | none |
| (ii) tables per loan | 0.189 | 0.643 | 12.0 | 137 / 282 / 286 MB | 193 MB (smm 173 + mdr 29) |
| (ii-c) tables per chunk | 0.170 | 0.618 | 10.1 | 82 / 95 / 104 MB | 4.9 MB per thread |
| (iii) buckets | 0.104 | 0.340 | 5.74 | 92 / 125 / 135 MB | 26 MB (1,205 + 2,355 rows) |
| (iv) rates from Cells | 0.652 | 1.97 | 32.4 | 202 / 602 / 606 MB | 193 MB + collect results |
| (v) reference Cells | 2.10 | 8.50 | 143 | 127 / 127 / 127 MB | — |

| 3.14t, 1 / 4 threads (library) or workers (Cells) | path | date | 30 dates |
|---|---:|---:|---:|
| (i) fused | 0.186 / 0.051 | 0.637 / 0.185 | 10.5 / 3.0 |
| (ii) tables per loan (fill single-threaded) | 0.176 / 0.135 | 0.640 / 0.464 | 9.4 / 7.5 |
| (ii-c) tables per chunk | 0.172 / 0.056 | 0.653 / 0.184 | 10.1 / 3.0 |
| (iii) buckets | 0.111 / 0.067 | 0.340 / 0.158 | 5.4 / 2.5 |
| (iv) rates from Cells | 0.91 / 0.75 | 2.37 / 2.05 | 34.5 / 9.7 |
| (v) reference Cells | 2.53 / 1.39 | 10.7 / 11.4 | 170 / 52 |

At 100 and 1,000 loans every variant scales linearly (table in `results/bench_tables.md`;
fused 0.065 s per date at 1,000). Library alone (`results/kbench.jsonl`, 3.14t): fused 0.172 /
0.628 s, 4 threads 0.052 / 0.192 s. **Revolving pool** (24 months buying 2-44 of 50 templates,
531 purchases): fused path 0.19 s, date at month 12 (purchases after it re-sized under each
shock) 0.87 s; reference 2.2 / 18.8 s.

**Buckets (iii)** — prepayment by kind, term, coupon band 25 bp or margin, reset frequency and
phase, age band 12 months; default by FICO band 20, LTV band 0.05, age band, IO length; rates
of a balance-weighted representative, every loan still amortised on its own terms
(`results/grouping_error.jsonl`): monthly pool rows within 0.01% (balance, interest) to 0.6%
(defaults, losses); cumulative loss 0.4%; tranche values within 1.8 bp of face (3.3 bp at
1,000 loans), key-rate risk within 0.002 of 7.6 bp/bp. Exact on one-loan buckets.

## What the split costs

* **Time:** (ii) +7% path, +2% date, +15% 30 dates over (i) (allocating and filling 200 MB per
  date); (ii-c) none; (iii) 0.54-0.59x (faster: the exp calls of the formulas run per bucket),
  with the approximation above; (iv) 3.1-3.7x (the rates are scalar Cells per loan-month, then
  copied into tables).
* **Memory:** per loan × month × view is 8 B × 361 × 6 × 10,000 = 173 MB per date for the
  prepayment table (default rates are view-independent: 29 MB); 30 dates held at once would
  be 6 GB — the date level computes and releases one date at a time. Chunking bounds it at
  chunk × views × months per thread; buckets at buckets × views × months; fused needs nothing.
* **Lines a user reads / changes for the prepayment model** (`results/codesize.json`): the
  formula is 14 lines in every library variant. (i) read 157 (formula + the fused loop),
  change 217: the formula, `fill_prepay` and `project_std` must stay in step and be recompiled
  (a new state variable touches all three); (ii)/(iii) 85 / 85, engine untouched; (iv) 57 / 42
  lines of Cells (`rate`, `cum`, `smm`) — no library compilation, edited live; a CPR-by-age
  curve 5 lines.

## What the new modelx features changed

* **A valuation date is a level** (`Path[s].Date[d]`, nested collect over the dates before the
  clean-up call) that owns its six views (`View[x]`) and releases each with `del View[x]` once
  valued: 30 dates of reference Cells peak at 127 MB (X-ABS 441 MB, all views kept) with no
  driver code.
* **Domains that depend on the outer item:** a date's reference loans are a nested collect over
  the loans live at that date (10,000 at month 60, 1,173 at month 348: 231,000 items over 30
  dates instead of 300,000, and no dead-item cost); a month's purchases over the templates
  bought that month (531 purchases instead of 1,200 padded).
* **Parent reference:** `P = Path`, `D = Date` inside `Path[s].Date[d].View[x]` mean the
  enclosing items; every level reads its parents this way.

## Platform gaps (reproducers here; modelx and modelx-cython unmodified)

1. **Compile error from a memoryview field of a cimported item class**
   (`repro_memview_vtab.py --abs2`, output `results/repro_memview_vtab.txt`): Path's zero-arg
   array Cells cached as a memoryview breaks the C of the grandchild module `_m_Path._m_Date`
   (`unknown type name '__Pyx_memviewslice'`). Workaround: `return_type: object`. A small model
   does not reproduce it.
2. **Nested collect in compiled models runs in the export's Python loop and accumulator**
   (`repro_nested_accumulate.py`, `results/repro_nested_accumulate.txt`): 2,000 items with 361
   monthly outputs cost 5 µs per item at top level, 123 µs nested (64 µs with one array output).
   Our reference Cells use array outputs (1.53 → 0.21 s per 1,000 loans) and are still 2.3x
   X-ABS's top-level scalar Cells. This is the compiler work p-child §7 lists (H1-H8).
3. **No workers inside a private item:** a date's nested loan collect runs serially (reference
   date 10.7 s on 1 worker, 11.4 s on 4); dates run in parallel (170 → 52 s).

## Simplified or not modelled

Residual tranche (owner); delinquency states, house prices (LTV static), curtailments,
seasonality, servicer advances; recoveries after month 360 dropped; burnout accrues while
before maturity whatever the balance (X-ABS: while the balance is positive; differs only for
loans already dead); standard default rates view-independent (the engine accepts per-view
tables); one market factor, one currency, no swap, no early amortisation, mechanical clean-up
call; coefficients are uncalibrated placeholders.

## Open questions for the owner

1. Default for speed: chunked per-loan tables (exact, 5 MB) or buckets (1.8x faster per date,
   ~2 bp of value)?
2. Is the rate interface enough — monthly SMM / MDR by calendar month or age, per view or
   shared, plus severity and lag — or are balance-dependent behaviours (curtailment amounts,
   delinquency transitions) needed, which would add a state machine to the engine?
3. The reference Cells cost 8.5 s per date on one thread: accept as inspection-only, or ask
   for native nested collect in modelx-cython (gap 2)?
4. Should the standard default model depend on the view (rate-driven payment shock for ARMs)?
