# ABS-2 — loan library and Cells split for the ABS prototype

**Status:** revised 2026-12-02 after the owner's decisions on `11ddf2e` (exact loan-level
only; the kernel is the only loan mechanics, checked against the oracle `tests/oracle.py`;
defaults do not react to rates), then checked against bonds and made faster, exactly.
CPython 3.13.18, 3.14.6t, Cython 3.3.2, modelx `cf0da32`, modelx-cython `9599e52` unmodified. PLAN §1 protocol (fresh process, min
of repeats, `taskset -c 0`); comparisons in one process, alternating. No quiet-run lock exists
here (the scripts take it where it does). Raw: `results/`.

## Answer

* **The split works.** The generic engine fed by the library's formulas equals the fused entry
  point **bit for bit**, and every speed-up below keeps that.
* **Headline, 10,000 loans, 360 months, compiled, one thread:** one path 0.085 s; one valuation
  date (base + 5 key rates + spread, 4 tranches) **0.153 s**; 30 annual dates 2.39 s. Four threads
  (3.14t): 0.035 / **0.054** / 0.86 s (min of alternating rounds). At `ead2bdf` 0.17 / 0.65 /
  10.4 s (X-ABS's kernel 0.19 / 0.73 / 9.0 s).
* **Against bonds:** 12.3 ns per loan-month-view against 3.5-5 ns per bond flow-view. A loan is
  re-projected under each view because prepayment reacts to rates; loans sharing a rate path
  now share the transcendentals, and loans without a rate input are projected once.
* **User rates from Cells** (iv): 0.65 s per path, 1.8 s per date, 600 MB.
* Every variant equals the oracle to ≤ 2.7e-13 (live, export, compiled; 3.13, 3.14t; 1 and 4
  workers), every waterfall branch hit, revolving pool included.

## The split as built

| Library `loanlib/` (Cython pure-Python mode, `.pxd`, `ccall`; runs as Python unbuilt) | lines |
|---|---:|
| `engine`: contracts, IO, ARM resets, scheduled / unscheduled principal, defaults, the recovery lag, pool rows by month and cohort, loan states at closes; SMM, MDR, severity, lag are **inputs** (by loan, group or one row; by month or age; per view or shared); `rate_path`, `frac_table` | 273 |
| `behaviour`: standard formulas (seasoning ramp + refinancing S-curve + burnout; hazard by FICO/LTV × age curve × IO payment shock; severity by LTV), coefficients as arrays, fillers, `cum_path` | 205 |
| `fused.project_std`: the same functions inside the loan loop | 255 |
| `api`: chunks (results independent of the thread count), threads, exact keys, per-loan rows | 307 |

| Cells (`cells/`, `model.py`) | lines |
|---|---:|
| Behaviour, Data, Mkt, Terms | 111 |
| Path (projection, purchases, hand-off, receipts, `book()`, `loan_rows`), Date (views, live loans, 6 views, `vk()` with release and re-discounting, `loan_rows`), Deal, View | 340 |
| Waterfall (fees, interest by seniority, reserve, cumulative-loss and OC triggers, OC step-down, sequential / pro-rata, write-downs, clean-up call; any number of tranches) | 217 |
| Rates: per-loan rate Cells (user rates) + 4 derived Spaces | 237 |
| builder | 95 |

**Defaults (Q4):** the standard default rate has no market input (hazard by FICO, LTV × age
curve × post-IO payment shock by age); two tests pin it. **Per-loan rows (owner, opt-in):**
`Path.loan_rows(i)`, `Date.loan_rows(i, x)` give one loan's balance, note rate, principal,
interest, defaults, recoveries and losses by month through the same kernels for that loan only;
the pool path does not change (one process against `aeed603`: −0.7%, −6.6% / +2.1%, bit for
bit); oracle ≤ 9.6e-15.

## Parity

`results/parity.jsonl` (5 variants × live / export / compiled 3.13 / 3.14t × 1 and 4 workers,
25 runs): ≤ 2.7e-13 of the oracle (rows, tranche cash, three views at two or three dates, V, K,
per-loan rows). Branches: reserve draws 139 tranche-months, unpaid interest 830, top-ups 79,
releases 5, trigger failed 1,036 months, pro rata 164, write-downs 94, clean-up calls 3. Bit for
bit: fused = tables = chunked = shared keys = projected once (compiled and Python, 1 to 4
threads); rates from Cells give the fused FlowBook; the date's base view continues the path
when the market after v is the one implied at v; a path changed after month 60 leaves V and K
at months ≤ 60 identical. 25 pytest tests against the oracle or the library.

## Cost (10,000 loans, compiled)

| one thread (3.13), s | path | date | 30 dates | peak RSS: path / date / 30 dates | rate tables (one date) |
|---|---:|---:|---:|---:|---:|
| (i) fused (shared keys) | 0.104 | 0.160 | 2.57 | 82 / 89 / 99 MB * | 1.9 MB shared (114 keys) |
| (ii) tables per loan | 0.149 | 0.477 | 12.0 * | 137 / 282 / 286 MB | 193 MB (smm 173 + mdr 29) |
| (ii-c) tables per chunk | 0.147 | 0.456 | 10.1 * | 82 / 95 / 104 MB | 4.9 MB per thread |
| (iv) rates from Cells | 0.623 | 1.79 | 32.4 * | 202 / 602 / 606 MB | 193 MB + collect results |

\* first version (`results/bench.jsonl`); times `results/rerun_check.txt` (3 repeats; the
headline is the min of alternating rounds). Linear in loans.
The removed bucket option ran a date in 0.54x the then fused time, pool rows within 0.6%,
tranche values within 1.8 bp of face (`results/grouping_error.jsonl`).

## Efficiency against a bond portfolio (owner's checks)

`scripts/compare_bonds.py` (one process, alternating, min of 11, one thread, month 60): the
loans against 10,000 fixed bonds with their coupons and remaining months on X-INT's leg
kernel, same views. Bonds: "value" = 6 view passes + spread; "+ risk" = analytic key rates.

| month 60 | total | per instrument | ns per step-view |
|---|---:|---:|---:|
| loans, value only (base view) | 0.058 s | 5.8 µs | 28.3 |
| loans, value + key-rate risk (6 views, shared keys) | 0.152 s | 15.2 µs | 12.3 |
| the same before shared keys (`results/compare_bonds_aeed603.jsonl`) | 0.420 s | 42.1 µs | 34.0 |
| loans, rate tables per loan + generic engine | 0.477 s | 47.7 µs | 38.6 |
| bonds monthly, value / + risk | 0.064 / 0.051 s | 6.4 / 5.1 µs | 4.4 / 3.5 |
| bonds semi-annual, value / + risk | 0.011 / 0.009 s | 1.1 / 0.9 µs | 4.5 / 3.6 |

**Attribution of the per-loan loop** (`scripts/ablate.py`, `results/ablate_before.jsonl`; one
item removed at a time, items overlap), ns per loan-month-view of 49.7:

| S-curve exp | monthly() log1p+expm1 | sched_frac log1p+expm1 | 7 row writes | lag `%` | note_rate |
|---:|---:|---:|---:|---:|---:|
| 11.9 | 17.2 | 15.1 | 5.7 | 3.3 | 3.8 |

| change (exact unless noted) | effect |
|---|---|
| rows with the item axis last; ring index for the lag; burnout factor only when it changes; a fixed loan's scheduled share once per month, not per view | −11.5 ns together |
| one compilation unit, helpers inline (`build_lib.py`) | −10% |
| months with the base view's market inputs computed once (5y / 30y key rates share 23 / 120 months) | −8% |
| floating annuity factor by recurrence, annual anchors (order changes: 3e-16; engine and fused alike) | −3.6 ns |
| **rates shared by exact key** (below) | date −63%, 30 dates −61% |
| **project once** (below) | (a) date −46%, 30 dates −49%; (b) −23%, −21% |
| rejected: views innermost (libm does not vectorise exactly); `-march=native` (FMA breaks bit equality) | 35.4 vs 34.7 ns; −2% |
| approximate, not default: tabulated S-curve and conversion; monthly-rate model | 20.1 ns, rows 1.8e-7; 23.0 ns, a different model |

**Floor.** The specification's exp + log1p + expm1 (12.7 ns) is now paid per distinct rate
path-month-view, not per loan; per loan-month-view remain the balance recursion, rows and
lookups: 12.3 ns at a date (was 34).

**Rates shared by exact key** (`api.prepay_keys`, `project_grouped`; `scripts/share_bench.py`).
A loan's standard prepayment rate depends on its note-rate path (fixed: coupon; floating:
margin, reset frequency and phase, floor, cap, start rate), start month, burnout state, the
view, and its age only while unseasoned. Loans equal in all of these, bit for bit, share a row
of a read-only table (keys × views × months, filled once); the engine reads row g[i]. A fixed loan's scheduled share comes from a table by coupon and remaining term. Automatic
at ≤ 0.5 keys per loan (break-even measured: 0.43 keys → path −10%, 0.55 → +4%); else the
per-loan loop. Defaults are not shared (6,710 distinct FICO / LTV / IO at t0).

| keys (10,000 loans) | t0 | month 60 | purchases (531) | FICO in the key (t0 / 60) | balance in the key |
|---|---:|---:|---:|---:|---:|
| standard pool | 999 (114 without age) | 114 | 346 | 7,323 / 5,994 | 10,000 |
| coupons off the 1/8 grid | 7,271 | 7,051 | | | |
| table memory, 6 views | 16.5 MB | 1.9 MB | | | |

Off-grid coupons fall back to the per-loan loop (forced sharing: path +15%, date −4%). A user
factor per loan enters the key: continuous factors give no sharing (today's cost), bands
multiply the keys (FICO by 40 points: 2,432 at t0).

**Project once, discount many** (`run_once.sh`, `results/once.jsonl`). A fixed loan whose rate
tables have no view axis (rates by age; the standard default; the standard prepayment model
with refinancing off) has the same flows in every view: the engine and the fused loop project
it once and add it to every view's rows in the same loan order (bit for bit); floating loans of
the same pool run per view in the same call. A view whose pool rows equal the base view's and
whose tranche coupons read no different index re-discounts the base view's cash instead of
running its waterfall (`Date.same_wf`, `pv_x`; = the view's own value bit for bit).

| against `31a3466`, s (1 thread; 4 threads) | date | 30 dates |
|---|---:|---:|
| (a) every loan fixed, CPR by age, fixed tranche coupons | 0.138 → 0.074; 0.076 → 0.046 | 2.25 → 1.14; 1.19 → 0.64 |
| (a') the same with the floating A tranches (waterfalls per view) | 0.137 → 0.076; 0.069 → 0.043 | 2.11 → 1.15; 1.19 → 0.71 |
| (b) the standard pool (30% floating), CPR by age | 0.161 → 0.123; 0.076 → 0.055 | 2.53 → 2.01; 1.24 → 0.93 |
| (c) the standard rate-dependent model | 0.150 → 0.153; 0.049 → 0.050 | 2.52 → 2.56; 0.89 → 0.98 (noise: 5 more rounds 0.87-1.06 vs 0.93-1.13) |

The default table, serial before, now fills on the library's threads (54 ms of (a)'s date).
Skipping the waterfalls is worth little ((a) against (a')): they are a few ms per date.

Valuing the tranche cash (`scripts/discount_cost.py`, month 60, 4 tranches × 7 valuations, cash
cached): Cells discounting 3.95 µs per tranche-view (re-discounting 4.95), X-INT's leg kernel
2.52 µs (7 passes) or 1.02 µs (analytic key rates); values agree to 2.5e-6 (interpolation).
About 0.1 ms per date either way: not where a date's time goes.

## What the split costs

* **Time:** (ii) and (ii-c) rebuild per-loan tables; fused shares keys, market prefixes and
  per-loan work (tables +43% path, 3.0x date). (iv) is scalar Cells per loan-month (4.4x the old fused time).
* **Memory:** per-loan tables are 173 MB per date for prepayment (defaults 29 MB); shared keys
  1.9 MB; chunking bounds per-loan tables per thread.
* **Lines to read / change the prepayment model** (`results/codesize.json`): (i) 262 / 328,
  recompiled; (ii) 91 / 91, engine untouched; (iv) 57 / 42 Cells, live.

## What the new modelx features changed

* **A valuation date is a level** (`Path[s].Date[d]`) owning six views it releases once
  valued, no driver code (127 MB for 30 dates, X-ABS 441 MB).
* **Domains from the outer item:** a date's rate Cells collect over its live loans; purchases
  over the templates bought (531, not 1,200 padded). **Parent references** `P`, `D`.

## Platform gaps (reproducers here; modelx and modelx-cython unmodified)

1. **Memoryview field of a cimported item class breaks the C** of `_m_Path._m_Date`
   (`repro_memview_vtab.py --abs2`); workaround `return_type: object`.
2. **Nested collect in compiled models uses the export's Python accumulator**
   (`repro_nested_accumulate.py`): 5 µs per item top level, 123 µs nested; matters for (iv).
3. **No workers inside a private item:** a date's nested collect is serial (iv: 34.5 → 9.7 s for
   30 dates on 4 workers, parallel over dates).
4. **No inlining of cdef helpers across `.pxd` modules** (10% of the kernel); worked around by
   building `loanlib` as one unit.

## Simplified or not modelled

Residual tranche, balance-dependent behaviours (owner); house prices, seasonality, servicer
advances; recoveries after month 360; burnout accrues to maturity whatever the balance; one
factor, one currency, no swap, no early amortisation; coefficients are placeholders. The oracle
shares the specification, not code, with the kernel; the first version's scalar Cells agreed
with both to 2.2e-13.
