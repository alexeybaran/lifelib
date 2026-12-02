# ABS-2 — loans and ABS: a loan library under modelx Cells

An illustrative prototype (owner's agreed split, `../../decisions/D-M0-wave1.md`, X-ABS and
"ABS split"): a **Cython loan library** that amortises loans and knows no behaviour, the
**standard behavioural formulas** kept in the library with their coefficients passed in, and
**modelx Cells** for everything a modeller reads or changes: the behavioural inputs and the
choice of model, the tape, the market views, the whole waterfall, the hand-off of state at a
valuation date, value and risk, revolving purchases and the FlowBook rows. The loan
calculation is exact and loan by loan, in the kernel only; its correctness rests on an
independent plain-Python oracle (`tests/oracle.py`). The residual tranche is not modelled.
(Owner's decisions after the first review: no bucketed approximation, no scalar Cells mirroring
the kernel, no balance-dependent behaviour, a standard default model that does not react to
rates.)

## How the pieces hang together

```mermaid
flowchart TB
  subgraph Cells["modelx Cells (model.py, cells/)"]
    D[Data: tape, templates, schedule] --> PS
    B["Behaviour: coefficients, prepay_model, default_model, method"] --> PS
    T[Terms: tranches, fee, reserve, OC, triggers, call] --> WF
    MK[Mkt: market paths] --> PS
    PS["Path[s]: loans on the path, states at the 30 dates, purchases, pool rows"]
    PS --> WF["Path[s].Deal (Waterfall): tranche cash = receipts R"]
    PS -->|"state at v, ln P(v,.) only"| DT["Path[s].Date[d] (collect over live dates)"]
    WF -->|deal state at v| DT
    DT --> VW["Date[d].View[x], x = base + 5 key rates (Waterfall), released once valued"]
    VW --> VK[value V, risk K: 5 key rates + spread bump]
    VK --> FB["Book.book(s): FlowBook R, V, K"]
    R1["Path.Rates[i], Date[d].Rates[i] (Rates): user rates as Cells"]
  end
  subgraph Lib["loanlib (Cython, pure-Python mode)"]
    E["engine.amortise: contracts only; SMM / MDR / severity are inputs"]
    BH["behaviour.fill_prepay / fill_default / fill_severity: standard formulas -> tables"]
    F["fused.project_std: the same formulas inside the loan loop, no tables"]
    A["api: chunks, threads"]
  end
  PS -- "method 0" --> F
  PS -- "method 1-2 / user rates" --> BH --> E
  R1 -- "prepay_model / default_model = 2" --> E
  DT -- "6 views in one call (loans -> views -> months)" --> F
  DT --> E
```

**Library** (`loanlib/`, `.pxd` declarations, `ccall` entry points, runs as Python when not built):

* `engine.amortise(terms, starts, state, smm, gp, offp, mdr, gd, offd, sev, lag, idx, rows,
  save_v, est)` — loans → views → months; the rates are read as `smm[gp[i], view, w + offp[i]]`:
  a table row per loan, per group of loans or one shared row, by calendar month (offset 0) or by age
  (offset `age0`); a table without a view axis is shared by the views. It keeps the pending
  defaults for the recovery lag, writes pool rows (net interest, scheduled and unscheduled
  principal, recoveries, balance, losses, defaults) by month and cohort, and loan states at the
  requested closes. No behavioural formula.
* `behaviour.fill_prepay / fill_default / fill_severity` — the standard model (seasoning ramp +
  refinancing S-curve with burnout; hazard by FICO and LTV × age curve × IO payment shock —
  no market input, one table for every view; severity by LTV), coefficients as arrays.
* `fused.project_std` — the same scalar functions called inside the loan loop: **bit for bit the
  result of the fillers followed by the engine** (tested, both compiled and as Python). Months
  whose market inputs equal the base view's (`api.same_prefix`) are computed once and copied.
* Inner-loop work that is not per view is done once per loan (a fixed loan's scheduled share,
  default rates); a floating loan's annuity factor runs by recurrence between resets with
  annual anchors (engine and fused alike). Pool rows are `[view, cohort, month, item]` inside the
  kernels and `[view, cohort, item, month]` from `api`.
* **Shared by exact key** (`api.prepay_keys`, `project_grouped`): loans whose standard
  prepayment rate path has the same operands (fixed: coupon; floating: margin, reset frequency
  and phase, floor, cap, start rate; start month, burnout state; the age while unseasoned) share
  one row of a read-only table filled once; a fixed loan's scheduled share comes from a table by
  coupon and remaining term (`engine.frac_table`). `project_fused` uses it automatically at
  ≤ 0.5 keys per loan; bit for bit the per-loan loop.
* **Projected once:** a fixed loan whose rate tables have no view axis (rates by age, the standard
  model with the refinancing term off, the standard default model) has the same flows in every
  view: the engine and the fused loop project it once and add it to every view (bit for bit).
  A date whose view has the base view's pool rows and no tranche coupon on a different index
  re-discounts the base view's tranche cash (`Date.same_wf`, `pv_x`) instead of running its
  waterfall.
* `api.loan_rows_fused / loan_rows_tables` (inspection, opt-in): `[m, 8, nw]` rows of chosen
  loans in one view, with the note rate; separate entry points, the pool runs are untouched.
* `build_lib.py` compiles the three modules as **one unit** (`_kernel`, re-exported under the
  module names) so the shared helpers inline; `--modules` builds them separately.
* `api` — chunking (results do not depend on the number of threads), threads (the kernels
  release the GIL).

**Cells** (`cells/`, built by `model.py`): see the Space tree at the top of `model.py`. Each
calculation sits at the level whose lifetime matches it: a valuation date is a child item
`Path[s].Date[d]`, collected (nested collect) over the dates before the clean-up call; it owns its
six views and releases each view's waterfall (`del View[x]`) once valued; user rates from Cells
are a nested collect over **the loans live at that date**, and for a month's purchases over
**the templates bought in that month** (the number varies by month). No padding.

**Variants** (Behaviour inputs; with the same model every one gives the same FlowBook, bit for
bit with one chunk):

| input | value | loans projected by |
|---|---|---|
| `method` | 0 | (i) fused library entry point |
| | 1 | (ii) standard rate tables per loan, then the engine |
| | 2 | (ii-c) the same, tables filled per chunk of 256 loans |
| `prepay_model`, `default_model` | 1 | user CPR / CDR by age from Cells (`Behaviour.user_cpr`, `user_cdr`) |
| | 2 | (iv) user rates per loan and month from Cells (`Rates.smm`, `mdr`, collected) |

## Worked examples

```python
import pool as PL, model as MD
m = MD.build_model(PL.make_pool(1000))
fb = m.Book.book(1)                 # FlowBook of the four tranches on path 1: R, V, K
m.Path[1].Date[5].View[0].pv(2, 0.0)  # inspect: value of M at month 60, base view
m.Path[1].Rates[7].smm(30, 0)        # inspect: loan 7's prepayment rate in month 30 (Cells)
m.Path[1].loan_rows(7)               # inspect: loan 7 on the path, [8, 361] (api.LOAN_ROWS)
m.Path[1].Date[5].loan_rows(7, 2)    #   and from its state at month 60 in view 2 (zero if dead)
```

`loan_rows` gives net interest, scheduled and unscheduled principal, recoveries, balance,
losses, defaults and the note rate by month, by the chosen model. It is computed on demand
through the same kernels for that loan only (`api.loan_rows_fused` / `loan_rows_tables`: the
chosen loans, by position or mask, each its own cohort, one view; the note rate by
`engine.rate_path`); the pool projection is unchanged.

**1. Change a prepayment parameter.** The coefficients are inputs:

```python
m.Behaviour.refi_max = 0.40         # live: everything that depends on it is recalculated
fb2 = m.Book.book(1)
# exported / compiled: set it on a fresh instance before calculating
m = runtime.Runtime('compiled').fresh(pool, refi_max=0.40)
```

**2. Swap in your own rates.** Three ways, none of which touches the engine:

```python
m.Behaviour.prepay_model = 1        # CPR by age from the Cells Behaviour.user_cpr(a):
m.Behaviour.user_cpr.formula = lambda a: 0.07 if a > 24 else 0.07 * a / 24
m.Behaviour.prepay_model = 2        # rates per loan and month from the Cells Rates.smm(w, x)
m.Rates.smm.formula = my_smm        #   (a formula of the loan's terms, age, market, burnout)
# or directly with the library, from any table you computed:
from loanlib import api
rows, states = api.project_tables(tape, 0, api.fresh_state(tape, 6), idx, smm, mdr, sev, 6,
                                  gp=None, offp=None)        # smm [loans, views|1, months]
```

`tests/test_model.py::test_every_way_gives_the_library_answer` shows that the Cells encoding
the standard model give the library's FlowBook bit for bit; `test_user_rates_from_cells` checks
the by-age curves against the oracle.

**3. Add a tranche.** The deal terms are inputs (`Terms`); the waterfall takes any number of
tranches, most senior first, with pro-rata groups:

```python
m.Terms.tr_names = ('A1', 'A2', 'M', 'B', 'C')
m.Terms.tr_share = (0.40, 0.35, 0.10, 0.07, 0.03)
m.Terms.tr_float = (1, 1, 0, 0, 0);  m.Terms.tr_group = (0, 0, 1, 2, 3)
m.Terms.tr_coupon = (0.004, 0.006, 0.055, 0.07, 0.09)
m.Terms.tr_dspread = (0.006, 0.008, 0.015, 0.025, 0.04)
m.Book.book(1).R.shape              # (5, 361): five FlowBook rows
```

(`test_add_a_tranche` compares it with the oracle.) A new *rule* (a different trigger, a
turbo feature) is a change of a Cells formula in `cells/waterfall.py`.

## Build, test, measure

```
python build.py lib        # loanlib for this interpreter -> ~/alm_build/abs2/lib<tag>
python build.py model      # export + mx2cy compile        -> ~/alm_build/abs2/model<tag>
python -m pytest tests     # library and live-model tests (compiled library if built)
python parity.py VARIANT {live,export,compiled} [WORKERS]   # one parity line
./run_parity.sh; ./run_bench.sh; python summarize.py results/bench.jsonl
./rerun.sh                 # tests + headline numbers from the builds (~10 minutes)
```

| file | content |
|---|---|
| `loanlib/` | engine, behaviour, fused (+ `.pxd`), api |
| `cells/`, `model.py` | Cells modules and the builder |
| `tests/oracle.py` | independent plain-Python oracle (the specification); `tests/test_*.py` |
| `params.py`, `pool.py`, `market.py` | defaults, tapes, market paths and views (market from X-ABS) |
| `flowbook.py` | X-ABS's FlowBook contract (R, V, K), unchanged |
| `runtime.py`, `env.py`, `build.py`, `build_lib.py` | loading and building |
| `parity.py`, `bench.py`, `kbench.py`, `codesize.py`, `summarize.py`, `scripts/check_lib.py` | measurement (parity with the oracle; model and library-alone timings; line counts) |
| `scripts/compare_bonds.py` | loans against a bond portfolio on X-INT's leg kernel, same views |
| `scripts/ablate.py` | inner-loop attribution: Cython variants of the loop, one change each |
| `scripts/share_bench.py` | exact-key sharing: key counts, table memory, time shared / per loan |
| `scripts/discount_cost.py` | tranche valuation: Cells discounting against X-INT's leg kernel |
| `scripts/zero_cost.py` | an addition's cost on the default path: two kernels, one process |
| `run_once.sh` | project once, discount many: cases (a) (b) (c) before / after |
| `run_before_after.sh` | fused / tables before (lib of `ead2bdf`) and after the kernel optimisation |
| `repro_*.py` | platform findings |
| `results/` | raw JSON lines (`parity`, `bench`, `kbench`, `rerun`, `compare_bonds`, `ablate_before`, `before_after`; `*_11ddf2e*` and `grouping_error.jsonl` are from the first version, with buckets and reference Cells), `bench_tables.md`, `codesize.json`, reproducer outputs |
| `REPORT.md` | findings, costs, platform gaps, open questions |
