# ABS-2 — loan library and Cells split for the ABS prototype

**Status:** revised 2026-12-02 after the owner's decisions on `11ddf2e` (exact loan-level
only; the kernel is the only loan mechanics, checked against the independent oracle
`tests/oracle.py`; rates into the engine are the behavioural interface; defaults do not react
to rates), then checked against a bond portfolio and made faster, exactly. CPython 3.13.18,
3.14.6t, Cython 3.3.2, modelx `cf0da32` and modelx-cython `9599e52` unmodified. PLAN §1 protocol
(fresh process, min of repeats, `taskset -c 0`); comparisons in one process, alternating. No
quiet-run lock exists here (the scripts take it where it does). Raw: `results/`.

## Answer

* **The split works.** The generic engine fed by the library's formulas equals the fused entry
  point **bit for bit**; tables per chunk cost 4-14%, per loan 8-16% and 193 MB per date.
* **Headline, 10,000 loans, 360 months, compiled, one thread:** one path 0.15 s; one valuation
  date (base + 5 key rates + spread, 4 tranches) **0.42 s**; 30 annual dates 6.5 s. Four threads
  (3.14t): 0.04 / **0.12** / 2.0 s. Before the optimisation 0.17 / 0.65 / 10.4 s (X-ABS's kernel
  0.19 / 0.73 / 9.0 s).
* **Against bonds:** 34 ns per loan-month-view against 3.5-5 ns per bond flow-view; 42 µs per
  loan at a date with key-rate risk against 5 µs (monthly bond) or 0.9 µs (semi-annual). A loan
  is re-projected under each view (prepayment reacts to rates); the kernel is within 1.1x of its
  libm calls plus loop.
* **User rates from Cells** (iv): 0.65 s per path, 1.8 s per date, 600 MB.
* Every variant equals the oracle to ≤ 2.7e-13 (live, export, compiled; 3.13, 3.14t; 1 and 4
  workers), every waterfall branch hit, revolving pool included.

## The split as built

| Library `loanlib/` (Cython pure-Python mode, `.pxd`, `ccall`; runs as Python unbuilt) | lines |
|---|---:|
| `engine.amortise`: contracts, IO, ARM resets, scheduled / unscheduled principal, defaults, the recovery-lag bookkeeping, pool rows by month and cohort, loan states at requested closes; SMM, MDR, severity, lag are **inputs** (tables by loan, group of loans or one shared row; by month or by age; per view or shared) | 201 |
| `behaviour`: standard formulas (seasoning ramp + refinancing S-curve + burnout; hazard by FICO/LTV × age curve × IO payment shock; severity by LTV), coefficients as arrays, and the fillers | 172 |
| `fused.project_std`: the same functions inside the loan loop (loans → views → months; default rates once per loan) | 253 |
| `api`: chunks (results independent of the thread count), threads (GIL released) | 168 |

| Cells (`cells/`, `model.py`) | lines |
|---|---:|
| Behaviour (coefficients, `prepay_model`, `default_model`, `method`; user CPR/CDR by age), Data, Mkt, Terms | 111 |
| Path (projection by Behaviour, purchases recursion, hand-off, receipts, `book()`), Date (views, live loans, projection of 6 views, `vk()` with release), Deal, View | 287 |
| Waterfall (fees, interest by seniority, reserve, cumulative-loss and OC triggers, OC step-down, sequential / pro-rata by group, write-downs, clean-up call; any number of tranches) | 217 |
| Rates: per-loan rate Cells feeding the engine (user rates; as shipped the standard model) + 4 derived Spaces (path / date × cut-off / purchases) | 237 |
| builder | 95 |

The first revision removed the bucket option and the reference mechanics Cells (693 → 637
library, 1,106 → 947 Cells lines); the exact optimisation added 157 library lines (794),
most of them the fused loop's prefix reuse. **Defaults (Q4):** the standard default rate never had a
market input (hazard by FICO, LTV × age curve × post-IO payment shock by age); it shares only the
annual-to-monthly conversion with prepayment. Two tests pin it.

**Per-loan rows (owner, opt-in).** `Path.loan_rows(i)`, `Date.loan_rows(i, x)`: one loan's
balance, note rate, principal, interest, defaults, recoveries, losses by month, by the chosen
model, through the same kernels for the chosen loans only (`api.loan_rows_*`). Pool path:
one process, alternating against `aeed603`'s kernel, path −0.7%, date −6.6% / +2.1%
(fused / tables; noise), bit for bit (`results/loan_rows_zero_cost.jsonl`). Oracle: ≤ 9.6e-15 (tests; every parity run).

## Parity

`results/parity.jsonl` (5 variants × live / export / compiled 3.13 / 3.14t × 1 and 4 workers,
25 runs): ≤ 2.7e-13 of the oracle (rows, tranche cash, three views at two or three dates, V, K).
Branches: reserve draws 139 tranche-months, unpaid interest 830, top-ups 79, releases 5, trigger
failed 1,036 months, pro rata 164, write-downs 94, clean-up calls 3. Bit for bit: fused = tables
= chunked (compiled and Python, 1 and 4 threads); rates from Cells give the fused FlowBook; the
date's base view continues the path when the market after v is the one implied at v (the ARM
recurrence's annual anchors keep this exact); a path changed after month 60 leaves V and K at
months ≤ 60 identical. 16 pytest tests against the oracle or the library.

## Cost (10,000 loans, compiled)

| one thread (3.13), s | path | date | 30 dates | peak RSS: path / date / 30 dates | rate tables (one date) |
|---|---:|---:|---:|---:|---:|
| (i) fused | 0.149 | 0.419 | 6.5 | 82 / 89 / 99 MB | none |
| (ii) tables per loan | 0.161 | 0.486 | 12.0 * | 137 / 282 / 286 MB | 193 MB (smm 173 + mdr 29) |
| (ii-c) tables per chunk | 0.155 | 0.478 | 10.1 * | 82 / 95 / 104 MB | 4.9 MB per thread |
| (iv) rates from Cells | 0.650 | 1.83 | 32.4 * | 202 / 602 / 606 MB | 193 MB + collect results |

\* and memory: first version (`results/bench.jsonl`). Four threads (3.14t): fused 0.043 / 0.116
/ 1.95 s; chunked 0.056 / 0.184 / 3.0 s, Cells 0.75 / 2.05 / 9.7 s (first version). Linear in
loans. Revolving pool (24 months, 50 templates): path 0.19 s, date 0.87 s (first version). The
removed bucket option ran a date in 0.54x the fused time, pool rows within 0.6%, tranche values
within 1.8 bp of face (`results/grouping_error.jsonl`).

## Efficiency against a bond portfolio (owner's check)

`scripts/compare_bonds.py` (one process, alternating, min of 11, one thread): 10,000 loans
against 10,000 fixed bonds with the loans' coupons and remaining months on X-INT's leg kernel,
same date views, month 60. Bonds "value only" = 6 view passes + spread; "+ risk" = analytic
key-rate risk in one pass + spread.

| | total | per instrument | ns per step-view |
|---|---:|---:|---:|
| loans, value only (fused, 1 view) | 0.111 s | 11.1 µs | 53.6 |
| loans, value + key-rate risk (fused, 6 views) | 0.420 s | 42.1 µs | 34.0 |
| loans, the same, rate tables + generic engine | 0.485 s | 48.5 µs | 39.2 |
| bonds monthly, value only / + risk | 0.064 / 0.050 s | 6.4 / 5.0 µs | 4.4 / 3.5 |
| bonds semi-annual, value only / + risk | 0.011 / 0.009 s | 1.1 / 0.9 µs | 4.4 / 3.6 |

**Attribution** (`scripts/ablate.py`: the old loop rebuilt with one item removed at a time;
`results/ablate_before.jsonl`), ns per loan-month-view, of 49.7 (one item removed at a time,
so the items overlap; the est/save checks were not separable from the loop):

| S-curve exp | monthly() log1p+expm1 | sched_frac log1p+expm1 | 7 row writes (memory) | lag buffer `%` | note_rate |
|---:|---:|---:|---:|---:|---:|
| 11.9 | 17.2 | 15.1 | 5.7 | 3.3 | 3.8 |

**Kept, bit for bit:** rows with the item axis last (one cache line per month) −2.7 ns; a fixed
loan's scheduled share once per loan-month, not per view −8.2; ring index for the lag −2.4;
burnout factor only when it changes −3.4 (together −11.5); one unit so helpers inline −10%; months
whose market inputs equal the base view's computed once (5y / 30y key rates share 23 / 120
months) −8%. **Kept, order changes:** a floating loan's annuity factor by recurrence between
resets with annual anchors −3.6 ns, to 34.7 (3e-16 of before; fused and engine share it, still bit for
bit). **Rejected:** views innermost (35.4 vs 34.7 ns: libm does not vectorise exactly);
`-march=native` (−2%, FMA breaks bit equality; build option). **Approximate, not default:**
tabulated S-curve and conversion 20.1 ns, rows within 1.8e-7; monthly-rate model 23.0 ns, a
different model (rows up to 10% apart).

**Floor.** One exp is 5.1 ns; the exact specification (exp + log1p + expm1) 12.7 ns; the
kernel at 34 ns is 6.7x and 2.7x those. Without the calls the loop costs ~18 ns (tabulated
variant 20 ns), so the kernel is within 1.1-1.2x of calls + loop. The one structural item
(cimported helpers called through pointers, not inlined) is fixed by the one-unit build; a
platform option to inline across `.pxd` modules would make it unnecessary.

## What the split costs

* **Time:** (ii) +8% path, +16% date; (ii-c) +4% / +14% (fused shares market prefixes and
  per-loan work); (iv) 4.4x (scalar Cells per loan-month).
* **Memory:** 8 B × 361 × 6 × 10,000 = 173 MB per date for prepayment (defaults shared: 29 MB);
  dates are released one at a time; chunking bounds it per thread; fused needs nothing.
* **Lines to read / change the prepayment model** (`results/codesize.json`): (i) 260 / 326,
  recompiled; (ii) 85 / 85, engine untouched; (iv) 57 / 42 Cells, live.

## What the new modelx features changed

* **A valuation date is a level** (`Path[s].Date[d]`) owning six views it releases with
  `del View[x]` once valued, no driver code (127 MB for 30 dates, X-ABS 441 MB).
* **Domains from the outer item:** a date's rate Cells collect over its live loans (10,000 at
  month 60, 1,173 at 348); purchases over the templates bought (531, not 1,200 padded).
* **Parent references** `P`, `D` name the enclosing items.

## Platform gaps (reproducers here; modelx and modelx-cython unmodified)

1. **Memoryview field of a cimported item class breaks the C** of `_m_Path._m_Date`
   (`repro_memview_vtab.py --abs2`); workaround `return_type: object`.
2. **Nested collect in compiled models uses the export's Python accumulator**
   (`repro_nested_accumulate.py`): 5 µs per item top level, 123 µs nested; matters for (iv).
3. **No workers inside a private item:** a date's nested collect is serial (iv: 34.5 → 9.7 s for
   30 dates on 4 workers, parallel over dates).
4. **No inlining of cdef helpers across `.pxd` modules** (10% of the kernel); worked around by
   building `loanlib` as one unit (`build_lib.py`).

## Simplified or not modelled

Residual tranche, balance-dependent behaviours (owner); house prices, seasonality, servicer
advances; recoveries after month 360; burnout accrues to maturity whatever the balance (X-ABS:
while positive); one factor, one currency, no swap, no early amortisation; coefficients are
placeholders.

## What the decisions may lose

* The oracle shares the specification, not code, with the kernel; the first version's scalar
  Cells agreed with both to 2.2e-13.
