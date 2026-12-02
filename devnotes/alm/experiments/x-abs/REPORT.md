# X-ABS — loans and ABS in Cells, and how a tranche joins the portfolio (H11, C6, W6)

**Status:** done, 2026-12-02, alone on the machine (4 cores; load per row in the raw files).
CPython 3.13.18, free-threaded 3.14.6, Cython 3.3.2, owner's branches unmodified. Protocol of
PLAN §1: fresh process, `taskset -c 0`, warm-up apart, min of 7 repeats (3 above 5 s; 1-2 for
live/export at size); workers unpinned. Raw: `results/bench_v1.jsonl` (b, c),
`results/bench_a.jsonl` (a, final builds), `results/kbench.jsonl`; `summarize.py FILE`.
`rerun.sh`: headline rows in ~3 minutes from the builds (`results/rerun_check.txt`).

## Answer

* **C6: loan mechanics in a batch kernel called from Cells; the waterfall, triggers, state
  hand-off and valuation in scalar Cells; scalar per-loan Cells through collect kept as the
  same-formula reference model (parity-tested), used directly for pools up to ~2,400 loans
  (one thread) or ~7,000 (4 workers) within the W6 budget, and for inspection.** The kernel
  meets W6 up to ~12,000 loans on one thread and ~28,000 on 4. Vector Cells are dominated:
  1.7x slower than the kernel, 5x its memory, less inspectable than scalar Cells.
* **H11 holds, narrowly:** scalar Cells are 2.7x vector Cells at 10,000 heterogeneous loans
  (0.96 s vs 0.36 s per 360-month path run, compiled, one thread); 1.5x at 1,000; 3.2x faster
  at 100. They are 4.5x the kernel.
* **W6 (≤ 1 s per valuation date, 10,000 loans, base + 5 key rates + spread, 4 tranches):**
  met only by the kernel with the shocks nested inside the loan loop — 0.83 s at month 0,
  0.65 s at month 60 (one thread), 0.22-0.35 s / 0.27 s on 4 threads (kernel alone; varies by run). Scalar Cells: 4.1 s / 3.3 s
  (one thread), 1.34 s / 1.15 s on 4 workers (3.14t).
* **Interface for any Cell-modelled asset** (below): receipts along the path, a state at each
  valuation close, expected flows from that state under a market view, and a FlowBook row.

## What was built

| Piece | Where |
|---|---|
| 10,000-loan tape: fixed/ARM (6/12-month resets, floors, caps), level-pay and IO, 180-360 months, seasoned 0-120 months, FICO/LTV, servicing fee | `pool.py` |
| Market: Hull-White path on a monthly grid; views (path; conditional from (v, shock), forward-implied, no look-ahead); five continuous key rates | `market.py` |
| Loan model (expected value): rate-incentive S-curve × seasoning × burnout prepayment, hazard by FICO/LTV/age/IO reset, severity by LTV, 6-month recovery lag | spec + oracle `oracle.py` |
| (a) scalar `Loan[i, view]` via collect, tuned; nested variant `LoanV[i, s, d]` | `cells/loan.py`, `cells/loanv.py` |
| (b) vector `Vec[view, dummy]` (one-element collect, so per-month arrays are released) | `cells/vec.py` |
| (c) Cython kernel `project`, nested `project_views` | `loankernel.py` |
| Waterfall in scalar Cells: senior fee, A1/A2 floaters, M/B fixed, reserve, OC target with step-down, sticky cumulative-loss/OC trigger, sequential/pro-rata, write-downs, clean-up call | `cells/wf.py` |
| Valuation, risk, FlowBook hand-off; portfolio demo with bonds | `cells/val.py`, `flowbook.py`, `portfolio_demo.py` |
| Revolving pool (24 purchase months × 50 templates) in all three | `cells/newloan.py`, `newvec.py`, `poolcommon.py` |

**Parity** (`results/parity.jsonl`): all three × live/export/compiled, and 3.14t with 1 and 4
workers, equal the independent oracle to ≤ 1.6e-13 (rows, tranche cash, residual, values), on
three default levels hitting every waterfall branch (`coverage.py`) and on the revolving pool.
13 pytest tests.

## Results (10,000 loans, compiled, one thread unless stated)

**Path run: loans only, 360 months (2.66 M loan-months)**

| | 100 | 1,000 | 10,000 | ns / loan-month | export 10k | live | peak RSS |
|---|---:|---:|---:|---:|---:|---:|---:|
| (a) scalar Cells | 0.010 s | 0.096 | **0.958** | 360 | 19.9 s | 87 µs/lm | 88 MB |
| (b) vector Cells | 0.032 | 0.063 | **0.361** | 136 | 0.359 | 0.41 s | 337 MB |
| (c) kernel | 0.002 | 0.022 | **0.211** | 79 | 0.212 | 0.21 s | 63 MB |

Scalar Cells on 3.14t: 0.99 s on 1 worker, 0.56 on 2, **0.29 on 4 (3.4x)**. Waterfall alone
(360 months, 4 tranches): 0.6 ms compiled, 8.6 ms exported.

**W6: one valuation date (wall s)**

| | month 0 | month 60 | 4 workers / threads, month 0 | month 60 |
|---|---:|---:|---:|---:|
| (a) views → loans | 4.11 | 3.31 | 1.34 (workers) | 1.15 |
| (a) loans → views (`LoanV`) | 4.42 | 3.78 | 1.61 | 1.47 |
| (b) vector | 2.05 | 1.74 | — | — |
| (c) views → loans | 1.22 | 0.95 | — | — |
| (c) loans → views | **0.83** | **0.65** | **0.35** (kernel alone) | **0.27** |

Waterfall and valuation: ~3 ms per view; the spread bump reuses the base flows. With the path
run (`w6full`, month 60): (a) 4.54, (b) 2.17, (c) 1.18 s.

**30 annual dates along the path** (path + 180 conditional views; views after the clean-up
call are never evaluated — Cells laziness): (a) 50.0 s one thread, 18.3 s on 4 workers
(59.9 / 24.8 s nested); (b) 26.6 s; (c) 13.9 s, 9.3 s nested. Peak / retained RSS: (a) 441 /
442 MB (501 MB on 4 workers), (b) 337 / 323 MB, (c) 173-182 MB. Budget for 30 dates at 1 s
each: only the kernel (9.3 s).

**Evolving pool** (24 months × 50 bought loans, +12% loan-months): path run (a) 1.08, (b)
0.451, (c) 0.243 s; W6 at month 60: (a) 3.83, (b) 2.09, (c) 1.09 s; at month 12 (inside the
revolving period: purchases after 12 re-sized under each shock) (a) 4.56, (b) 2.51, (c) 1.33 s.
All cope at about their static cost: (a) a derived `NewLoan[i, c, view]` collected over a fixed
template domain per month; (b) one vector of every possible purchase with start masks
(padding); (c) per-loan start month and cohort index. Amounts bought: a recursion in Cells
(`Pool.purchase`) over quantity-independent unit cohorts.

**Dead items** (month 300, 6,092 of 10,000 dead): (a) 6.8 µs each (~70 µs before output keys
started at the valuation date); (b) 5.3 µs per row; (c) 0.08 µs. **Exact grouping** (equal
attributes but balance merge exactly: the model is linear in balance): 9,999 groups of 10,000
loans; 9,646 for a banded tape (FICO 40 points, LTV 5%, age 6 months): **no saving on realistic
heterogeneity** (0.96 vs 0.92 s).

**Inspection and code size** (`results/inspection.txt`, `results/codesize.json`)

| | What a user can click into | Lines |
|---|---|---:|
| (a) | `Loan[i, view]` on demand: bal, smm, mdr, cum, rate, dflt by month, precedents down to `Mkt.mr` and the state at v; equal to what collect computed | 236 |
| (b) | `Vec[view, 0]`: per-month arrays over all loans; one loan is an index | 128 |
| (c) | pool rows only; one loan by re-running the kernel on rows i..i+1, no intermediates | 217 (+157 nested) |

The waterfall (219 lines) is the same scalar Cells for all three; `WF[view]` shows every
tranche quantity by month with its precedents.

## How it nests, what is shared, what stays cached

```
path s:   Loan.collect(path)  -> pool rows (receipts) + per-loan state at the 30 closes (individual outputs)
          WF[path]            -> tranche cash = FlowBook R; deal state at each close
date d:   Hist.date_state(s,d) one [n, 9] array, built once (shared by all shocks)
  shock:  Loan.collect(view(s,d,shock))  -- 6 views; the spread bump reuses the base view
            loan i: months v+1..360 from its state, market view = observed <= v, forward > v
          WF[view] from the path's deal state at v -> value; risk = shocked - base
```

Shared across shocks: the state at the date, `Data`, the market table, and for the spread
bump the whole projection. Rate-independent quantities (default rate, age curve, fixed-rate
amortisation) are shared only with shocks *inside* the loan item: 1.5x in the kernel, nothing
(0.9x) for scalar Cells, whose cost is per Cell evaluation and dominated by per-view Cells.
Left cached after 30 dates: every view's collect sums, 181 `WF` items (984,000 values even for
100 loans, `results/inventory.json`), the path's state arrays, `Mkt`'s 9 MB tables.

**Today's collect, limits hit:** (1) the domain cannot depend on the pool, the date or the
purchase month: every date iterates all 10,000 loans (dead items 6.8 µs each), and revolving
purchases use a fixed template count per month (padding); (2) no collect on a Space inside an
item, so a second deal needs its own Loan Space or padding to the largest deal; (3) no release:
views' collect results and `WF` items stay until the model closes. **P-SCOPE** would let a
date's evaluation own its six collects and `WF` items (released once (V, K) are copied) and
take the date's live loans as the domain.

## Generic interface for a Cell-modelled asset

| Cell | Meaning | Here |
|---|---|---|
| `receipts(s)` → R[row, month] per unit | path run, observed market | `WF[path].cash / face` |
| `state(s, v)` | whatever the asset needs to restart at close v (array, not per-item Cells) | `Hist.date_state`, `WF[path]` at v |
| `flows(s, v, shock)` | expected flows after v from `state(s, v)` under view (s, v, shock) | `WF[view].cash` |
| `value(s, v, shock, bump)` | flows discounted on the view (+ discount-only bumps) | `WF.pv` |
| `flowbook(s)` | R, V[row, date], K[row, date, shock] | `Val.flowbook` |

Generic: views and their encoding, the market rows by view, the state-at-date hand-off, `Val`,
`FlowBook`, discount-only shocks reusing base flows, and the purchase recursion that scales
quantity-independent unit cohorts inside a pool (§3's split applied to evolving membership).
Product-specific: loan formulas, waterfall rules.

## Platform findings (reproducers in this directory)

1. **On free-threaded Python a native hash-cache hit takes a lock** (`NumericCache.get` →
   `PyCriticalSection`): `Mkt.mr(view, w)` (1,024 × 361 > the 65,536 dense ceiling) serialised
   4 workers (1.13 → 0.97 s, CPU ×3; `results/gdb_workers_hashcache.txt`). Forcing it dense
   (`max_dense_entries`) restored 3.5x. The ceiling decision needs a free-threading warning.
2. **First-touch per-item Cells in locked Spaces serialise workers** (a miss runs under the
   model lock): per-loan state Cells gave no scaling; one array per (path, date) gives 3.0x.
3. **Native output keys may depend on the collect's other arguments** (`repro_native_keys.py`:
   native for `range(v, n)` and `range(Y.start(v), n)`): emitting months from the view's
   close cut dead-item cost from ~70 to 6.8 µs.
4. **Caches the spec does not size are sized from the sample** (40 loans) and raise
   `IndexError` at 10,000 (hit three times): every integer argument needs a spec size.
5. A compiled Cell returning a 2-D ndarray that another Cell indexes is returned to Python as a
   Cython memoryview (`repro_memoryview_return.py`).
6. Collect of the same Space from inside its own item works (`repro_nested_collect.py`).

## Not built, simplified

Credit: no delinquency states, no house-price path (LTV static), severity by LTV only,
recoveries after month 360 dropped, no advances. Prepayment: no curtailments, seasonality or
media effect; burnout by cumulative incentive; mortgage rate = 10-year zero + spread. Deal: one
currency, no swap, no early amortisation in the revolving period, mechanical call at 10%, A1/A2
interest sequential, residual not valued. Market: one factor, no spread paths; one path.

## Open questions for the owner

1. Is W6's 1 s per date for one thread or for the worker pool?
2. Should Cell-modelled assets standardise on "loans → views → months" (shocks inside the
   item), which needs collect outputs keyed by view?
3. Prepayment/credit model ownership and calibration data: in creditlib or per product?
4. Residual/equity tranche: value it, or hold it outside the FlowBook?
