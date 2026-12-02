# ABS-2 — loans and ABS: a loan library under modelx Cells

An illustrative prototype (owner's agreed split, `../../decisions/D-M0-wave1.md`, X-ABS and
"ABS split"): a **Cython loan library** that amortises loans and knows no behaviour, the
**standard behavioural formulas** kept in the library with their coefficients passed in, and
**modelx Cells** for everything a modeller reads or changes: the behavioural inputs and the
choice of model, the tape, the market views, the whole waterfall, the hand-off of state at a
valuation date, value and risk, revolving purchases and the FlowBook rows. Scalar per-loan Cells
remain as the inspectable reference model. The residual tranche is not modelled.

## How the pieces hang together

```mermaid
flowchart TB
  subgraph Cells["modelx Cells (model.py, cells/)"]
    D[Data: tape, templates, schedule] --> PS
    B["Behaviour: coefficients, prepay_model, default_model, method, reference"] --> PS
    T[Terms: tranches, fee, reserve, OC, triggers, call] --> WF
    MK[Mkt: market paths] --> PS
    PS["Path[s]: loans on the path, states at the 30 dates, purchases, pool rows"]
    PS --> WF["Path[s].Deal (Waterfall): tranche cash = receipts R"]
    PS -->|"state at v, ln P(v,.) only"| DT["Path[s].Date[d] (collect over live dates)"]
    WF -->|deal state at v| DT
    DT --> VW["Date[d].View[x], x = base + 5 key rates (Waterfall), released once valued"]
    VW --> VK[value V, risk K: 5 key rates + spread bump]
    VK --> FB["Book.book(s): FlowBook R, V, K"]
    R1["Path.Loan[i], Date[d].Loan[i] (LoanRef): reference Cells, also rates from Cells"]
  end
  subgraph Lib["loanlib (Cython, pure-Python mode)"]
    E["engine.amortise: contracts only; SMM / MDR / severity are inputs"]
    BH["behaviour.fill_prepay / fill_default / fill_severity: standard formulas -> tables"]
    F["fused.project_std: the same formulas inside the loan loop, no tables"]
    A["api: chunks, threads, buckets"]
  end
  PS -- "method 0" --> F
  PS -- "method 1-3 / user rates" --> BH --> E
  R1 -- "prepay_model / default_model = 2" --> E
  DT -- "6 views in one call (loans -> views -> months)" --> F
  DT --> E
```

**Library** (`loanlib/`, `.pxd` declarations, `ccall` entry points, runs as Python when not built):

* `engine.amortise(terms, starts, state, smm, gp, offp, mdr, gd, offd, sev, lag, idx, rows,
  save_v, est)` — loans → views → months; the rates are read as `smm[gp[i], view, w + offp[i]]`:
  a table row per loan, per bucket or one shared row, by calendar month (offset 0) or by age
  (offset `age0`); a table without a view axis is shared by the views. It keeps the pending
  defaults for the recovery lag, writes pool rows (net interest, scheduled and unscheduled
  principal, recoveries, balance, losses, defaults) by month and cohort, and loan states at the
  requested closes. No behavioural formula.
* `behaviour.fill_prepay / fill_default / fill_severity` — the standard model (seasoning ramp +
  refinancing S-curve with burnout; hazard by FICO and LTV × age curve × IO payment shock;
  severity by LTV), coefficients as arrays.
* `fused.project_std` — the same scalar functions called inside the loan loop: **bit for bit the
  result of the fillers followed by the engine** (tested, both compiled and as Python).
* `api` — chunking (results do not depend on the number of threads), threads (the kernels
  release the GIL), behavioural buckets.

**Cells** (`cells/`, built by `model.py`): see the Space tree at the top of `model.py`. Each
calculation sits at the level whose lifetime matches it: a valuation date is a child item
`Path[s].Date[d]`, collected (nested collect) over the dates before the clean-up call; it owns its
six views and releases each view's waterfall (`del View[x]`) once valued; its reference loans are
a nested collect over **the loans live at that date**; a month's purchases are a nested collect
over **the templates bought in that month** (the number varies by month). No padding.

**Variants** (Behaviour inputs; every one gives the same FlowBook to 1e-13, the exact ones bit for
bit with one chunk):

| input | value | loans projected by |
|---|---|---|
| `method` | 0 | (i) fused library entry point |
| | 1 | (ii) standard rate tables per loan, then the engine |
| | 2 | (ii-c) the same, tables filled per chunk of 256 loans |
| | 3 | (iii) rate tables per behavioural bucket (approximate) |
| `prepay_model`, `default_model` | 1 | user CPR / CDR by age from Cells (`Behaviour.user_cpr`, `user_cdr`) |
| | 2 | (iv) user rates per loan and month from Cells (`LoanRef.smm`, `mdr`, collected) |
| `reference` | 1 | (v) scalar per-loan reference Cells for the whole mechanics |

## Worked examples

```python
import pool as PL, model as MD
m = MD.build_model(PL.make_pool(1000))
fb = m.Book.book(1)                 # FlowBook of the four tranches on path 1: R, V, K
m.Path[1].Date[5].View[0].pv(2, 0.0)  # inspect: value of M at month 60, base view
m.Path[1].Loan[7, 0].smm(30, 0)       # inspect: loan 7's prepayment rate in month 30
```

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
m.Behaviour.prepay_model = 2        # rates per loan and month from the Cells LoanRef.smm(w, x)
m.LoanRef.smm.formula = my_smm      #   (a formula of the loan's terms, age, market, burnout)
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
| `oracle.py` | independent plain-Python oracle (the specification) |
| `params.py`, `pool.py`, `market.py` | defaults, tapes, market paths and views (market from X-ABS) |
| `flowbook.py` | X-ABS's FlowBook contract (R, V, K), unchanged |
| `runtime.py`, `env.py`, `build.py`, `build_lib.py` | loading and building |
| `parity.py`, `bench.py`, `kbench.py`, `grouping_error.py`, `codesize.py`, `summarize.py`, `scripts/check_lib.py` | measurement (parity with the oracle; model and library-alone timings; bucket error; line counts) |
| `repro_*.py` | platform findings |
| `results/` | raw JSON lines (`parity`, `bench`, `kbench`, `grouping_error`, `rerun`), `bench_tables.md`, `codesize.json`, reproducer outputs |
| `REPORT.md` | findings, costs, platform gaps, open questions |
