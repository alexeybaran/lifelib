# lifelib ALM — target architecture

**Status:** draft v0.1 (pre-critique), 2026-12-01. Companion: [`PLAN.md`](PLAN.md).
Everything here is a *proposal to be tested*; each choice names the experiment in `PLAN.md`
that confirms or overturns it. Code blocks are sketches unless a path to working code is given.

## 1. Baseline this builds on

| Repo | Branch (base of `claude/lifelib-asset-alm-library-s3l80l`) | What it gives us |
|---|---|---|
| modelx | `pr/collect-5` | `Space.set_collect(over=, outputs=)` / `Space.collect(*other_args)`: evaluate a parameterised Space at every coordinate of a domain in temporary ItemSpaces, keep only declared outputs (`individual`, `sum`), cache the result, export it, and expose a compiler hook. Export of dynamic Space References. `locked_spaces`. |
| modelx-cython | `pr/collect-10` | Compiled `collect()` with worker threads (free-threaded CPython), dense/hash numeric caches, native cache hits, real-valued `**`, native `math` calls, `native_sources` (a `.pyx/.pxd` pair copied into the compiled model package and cimported). |
| lifelib | `pr/sec-dv01-collect-6` | `*_US_SEC` scalar in-force compiled product models; `dv01_sec`: `Market[as_of_month, scen_id, shock]`, `Actual[idx, scen_id]`, `Valuation[valuation_month, idx, scen_id, shock]`, `Outer`; 1,050 policies x 39 valuations in 9.8 s (1 worker) / 3.1 s (4 workers). |

Known gaps in the baseline that this design depends on (all verified against the branches):

* `collect` collects over **one** parameter of a **static** Space; an ItemSpace has no `collect`
  (no nested / bound-child collect), the declaration is not inherited or copied, and an empty
  domain raises.
* No cache retention control other than `clear_*` and collect's release of whole items.
* No solver.
* A Reference to an object whose class lives outside the model package is typed `object` by
  modelx-cython: calls into an external Cython library from a compiled Cell are Python calls.
  There is no spec key for external types or cimports (`native_sources` is internal).
* Exported/compiled models are immutable snapshots of inputs.

The earlier handover package (`lifelib_ALM_handover`, M0..E4, V1..V8) is treated as **scratch
evidence that defines the use case**, not as code to port. Its measurements predate compiled
`collect` and must be re-established on this baseline before they are relied on.

## 2. Use cases and objectives

### 2.1 Use cases

| ID | Use case | Shape of the calculation |
|---|---|---|
| UC1 | **Outer ALM projection.** Assets, liabilities, cash, FX and collateral month by month on each economic scenario; management actions at a set frequency (annual by default). | `scenario s` x `month t`, recursion on portfolio state |
| UC2 | **Valuation and risk snapshot** at any `(s, t)`: market value by family and currency, key-rate DV01, CS01, FX delta, liquidity ladder, of assets *and* liabilities. | `(s, t)` x `shock` |
| UC3 | **Rebalancing against liabilities** (the DV01 example extended to a real asset side): match liability KRDs / cashflows subject to a mandate; reinvest; hedge with overlays. | optimiser or rules at rebalance dates |
| UC4 | **Bermuda EBS at t0**: BEL by the scenario-based approach (SBA), risk margin, BSCR. | `reg scenario k` x `funding trial b` x `month u` |
| UC5 | **Bermuda EBS at future points** `(s, t)` inside UC1. | UC4 nested in UC1 |
| UC6 | **ABS with loan-level modelling in modelx Cells**, held in the same portfolio as standard assets. | loans x months, waterfall, conditional valuation |
| UC7 | **Derivatives**: IRS, FX forwards, FX/XCCY swaps; hedges of single assets and of the portfolio; collateral. | signed cashflows, netting sets |
| UC8 | **Premium calibration to a profitability target** (no assets). | solver over a pricing projection |
| UC9 | **Inspection**: any intermediate value readable interactively in live modelx; the same model exported and compiled with identical numbers. | — |

### 2.2 Objectives, in priority order

1. **Correct, explicit financial semantics**: no look-ahead, signed cashflows, FX and collateral
   cash accounted once, independent replay of any selected funding/trade.
2. **One composable modelx model**: accounting, policy, waterfall and recursion are Cells; the
   same component Spaces serve outer, inner, actual and conditional calculations by wiring.
3. **Native speed on representative size** (targets in `PLAN.md` §2, to be confirmed).
4. **Bounded memory by construction**: every level of nesting has a declared lifetime.
5. **Extensible instrument universe** without a universal mutable instrument hierarchy.
6. **Small surface**: generic modelx / modelx-cython features only, no ALM runtime, no finance
   semantics in the compiler.
7. **Reproducible evidence** for every architectural decision.

## 3. Building blocks

```mermaid
flowchart TD
  subgraph Platform
    MX[modelx: collect, scopes, retention, export]
    MC[modelx-cython: typed external interface, native collect]
    SOL[solverlib: bracketed root / secant]
  end
  subgraph Packages["Kernel packages (Python-authored Cython, pure-Python fallback)"]
    MKL[marketlib: CurveSet, MarketContext, shocks, fixings]
    ASL[assetlib: contracts -> prepared books -> value / receipts / risk]
    PFL[portfoliolib: reductions, trade application, funding sizing]
    OPL[optlib: mandate -> LP -> TradePlan]
  end
  subgraph Model["One modelx model (lifelib template library `alm`)"]
    SC[Scenarios s: ESG adapter / prescribed paths]
    MK["Market[s, t, shock]"]
    AS["Assets[s]: catalog, unit receipts, unit values, unit risk"]
    LN["Loans / ABS[s]: loan Cells, waterfall Cells"]
    LB["Liabilities[s]: lifelib SEC model through collect"]
    PF["Portfolio[s](t): accounting recursion"]
    ST[Strategy / Mandate]
    RG["Regulatory: BEL[s,t] > RegScenario[k] > Trial[b]; RiskMargin; BSCR"]
    RS[Results]
  end
  SC --> MK --> AS
  MKL -.-> MK
  ASL -.-> AS
  LN --> AS
  MK --> LB
  AS --> PF
  LB --> PF
  ST --> PF
  PFL -.-> PF
  OPL -.-> ST
  PF --> RG
  LB --> RG
  SOL -.-> RG
  PF --> RS
  RG --> RS
```

Solid arrows are modelx dependencies (References / Cell calls). Dotted arrows are calls into
packages. The rule for the split:

> **Cells own relationships, state transitions, policy and anything with balance-sheet meaning.
> Packages own instrument mathematics and array algorithms, are stateless, and hold no cache.**

### 3.1 Lifetimes (the memory contract)

| Level | Key | Owns | Released when |
|---|---|---|---|
| Root | — | contracts, prepared books, calendars, tenor grid, ESG parameters | model closed |
| Scenario | `s` | curve tables, FX, fixings, liability actual history, issued-candidate terms | scenario collected |
| Month | `(s, t)` | market context, unit receipts, portfolio state `t` | window of the recursion moves past it |
| Valuation point | `(s, t)` | BEL point, shocked contexts, unit values/risk | point collected |
| Regulatory scenario | `k` | funding-independent unit economics along path `k` | scenario `k` solved |
| Funding trial | `b` | one inner portfolio run-off | residual read |
| Inner month | `u` | inner accounting state | window moves |
| Policy / loan | `idx` | one contract's projection | outputs copied (collect) |

Every row below "Scenario" must be a **disposable scope**: evaluate, copy declared outputs,
release. Today only the last row can be expressed (collect over one parameter of a static
Space). §6 proposes the generalisation.

## 4. Component designs

### 4.1 marketlib and the `Market` Space

A market observed at one `(scenario, month, shock)` is an immutable record of arrays on a shared
tenor grid. Curve identity is separate from currency: a curve id names a *role*.

| Curve role | Example id | Used for |
|---|---|---|
| `disc[ccy, csa]` | `USD.OIS`, `EUR.USDcsa` | discounting; the second form carries the cross-currency basis |
| `proj[index]` | `USD.SOFR3M`, `EUR.EURIBOR6M` | floating fixings/forwards |
| `spread[bucket, ccy]` | `A.CORP.USD` | additive zero spread over `disc` for credit assets |
| `fx[ccy]` | `EURUSD` | spot to the reporting currency |

```python
# marketlib/context.py -- Cython pure-Python mode: runs uncompiled in live modelx
import cython

@cython.final
@cython.cclass
class MarketContext:
    """Immutable market observed after month `as_of` on one path and one shock."""
    as_of: cython.int                    # month index; calendar maps to a date
    grid: cython.double[::1]             # tenor grid, years, shared by every curve
    logdf: cython.double[:, ::1]         # [curve_id, grid] = -ln P(as_of, as_of + tau)
    fx: cython.double[::1]               # [ccy] reporting units per unit of ccy
    cash_rate: cython.double[::1]        # [ccy] rate earned on cash over the next month
    fixings: "FixingHistory"             # append-only, cutoff = as_of (no look-ahead)

    @cython.cfunc
    @cython.nogil
    @cython.exceptval(check=False)
    def df(self, curve: cython.int, tau: cython.double) -> cython.double:
        """Discount factor by log-linear interpolation on the grid."""
        ...

def shocked(ctx: MarketContext, shock: "Shock") -> MarketContext:
    """A new context with one named shock applied (key rate, spread, FX, basis)."""
```

```python
# Space Market[s, t, shock=-1]           (generalises dv01_sec Market[as_of_month, scen_id, shock])
def context():
    base = Scenarios.curve_table(s, t)             # ndarray [curve, grid], scenario-owned
    return marketlib.make_context(
        t, Data.grid(), marketlib.apply_shock(base, Data.shock_def(shock)),
        Scenarios.fx(s, t), Scenarios.cash_rate(s, t), Scenarios.fixings(s, t))
```

`Scenarios` is the only place that knows where paths come from: an ESG adapter (the G2++ of
`economic/CashValue_ME_G2PP` first), prescribed regulatory paths, or a deterministic curve.
A **conditional** market (the view from `(s, t)` forward, used by inner valuations) is a
different `Scenarios` binding, never a slice of the outer path's future.

### 4.2 assetlib and the `Assets` Space

Contracts are immutable rows with stable ids. Each family is packed **once** into a prepared
book: a CSR-like event table per unit of notional. No per-instrument Python object exists in a
hot path.

```python
# assetlib/books.py
@cython.final
@cython.cclass
class FixedBook:                              # one per family; FloatBook, SwapBook, FxBook, FlowBook
    n: cython.Py_ssize_t
    ccy: cython.int[::1]                      # [n]
    disc_curve: cython.int[::1]               # [n]
    spread_curve: cython.int[::1]             # [n]  (-1: none)
    spread: cython.double[::1]                # [n]  instrument z-spread over the bucket curve
    issue_month: cython.int[::1]              # [n]  active iff issue_month <= t < maturity_month
    maturity_month: cython.int[::1]
    row_ptr: cython.Py_ssize_t[::1]           # [n+1] CSR
    flow_month: cython.int[::1]               # [nnz] month the flow is received in
    flow_tau: cython.double[::1]              # [nnz] exact year fraction from month 0
    flow_amt: cython.double[::1]              # [nnz] per unit notional, signed

# assetlib/kernels.py
@cython.ccall
def unit_values(book: FixedBook, ctx: MarketContext, out: cython.double[::1]) -> cython.void:
    """out[i] = PV at ctx.as_of of the remaining flows of row i, local currency, per unit."""

@cython.ccall
def unit_receipts(book: FixedBook, month: cython.int, out: cython.double[::1]) -> cython.void:
    """out[i] = cash received in `month` per unit (fixed flows: a CSR slice, prepared once)."""

@cython.ccall
def unit_risk(book: FixedBook, ctx: MarketContext, shocks: "ShockSet",
              out: cython.double[:, ::1]) -> cython.void:
    """out[i, k] = PV change of row i under shock k (key rate, spread, FX), in one pass."""
```

Family engines share **result contracts** (`unit_values`, `unit_receipts`, `unit_risk`,
`liquidity_buckets`), not a base class:

| Family | Book | Notes |
|---|---|---|
| Fixed-rate bond (any ccy) | `FixedBook` | flows prepared once |
| Floating-rate bond | `FloatBook` | reset: observed fixing if `reset_month <= as_of`, else forward from `proj` curve |
| Interest-rate swap | `SwapBook` | two legs, signed; discount on the CSA curve |
| FX forward / FX swap / XCCY swap | `FxBook` | two currency legs; each leg on its own `disc[ccy, csa]` |
| Supplied cashflows (ABS tranche, anything modelled in Cells) | `FlowBook` | flows come from a Cell, possibly per `(s, t)` |
| Cash | — | handled by the portfolio accounts |

```python
# Space Assets[s]                         (catalog of scenario s = initial + everything issuable)
def catalog():            # immutable; family books + global id <-> (family, row) map
    return assetlib.build_catalog(Data.contracts(), candidate_terms())

def candidate_terms():    # terms of instruments issuable at each rebalance date on path s,
    ...                   # priced at par on Market[s, t]; fixed once issued

def unit_receipts(t):     # ndarray[N]; local currency per unit, month t
def unit_value(t, shock=-1):   # ndarray[N]; uses Market[s, t, shock].context()
def unit_krd(t):          # ndarray[N, K]
```

The array-valued Cells above are **not retained** beyond their consumers (§6.2).

### 4.3 Loans and ABS

```python
# Space LoanPool[pool]  -- scalar SEC-style Cells per loan (or exact cohort), collected
def balance(u):      return balance(u - 1) - sched_principal(u) - prepay(u) - default(u) if u else balance0
def interest(u):     return balance(u - 1) * rate(u) / 12
def prepay(u):       return (balance(u - 1) - sched_principal(u)) * smm(u)
# ... collect over loan idx -> pool cashflow vectors (sum) per month

# Space ABS[deal].Waterfall -- scalar Cells per month and tranche
def tranche_interest(u, j): ...
def tranche_principal(u, j): ...

# hand-off to the standard portfolio: one FlowBook row per held tranche
def tranche_flows(j):  return [tranche_interest(u, j) + tranche_principal(u, j) for u in months()]
```

Whether loan Cells are scalar-per-loan through `collect` or vector Cells over loans is an open
choice (`PLAN.md` C6). Conditional valuation of a tranche at `(s, t)` re-runs the same Cells in a
disposable scope under the conditional market.

### 4.4 Liabilities

A liability component is any lifelib model wrapped to this contract:

```python
# Space Liabilities[s]                   (adapter over dv01_sec Actual / Valuation)
def payment(t):            return -Actual.collect(s).sum.net_cf[t]          # funding-independent
def pv(t, shock=-1):       return -Valuation.collect(t - 1, s, shock).sum.pv
def krd(t, k):             return pv(t) - pv(t, k)
def cashflows(t):          return Valuation.collect(t - 1, s, -1).sum.cf    # expected, from close t
```

One-way coupling first: liabilities read the market, not the portfolio. Two-way coupling
(crediting from portfolio yield) is kept possible by letting a trial own a liability binding
(`Liabilities[s, trial]`), and is deliberately out of the first milestones.

### 4.5 Portfolio

State = units held per catalog id, cash per currency, collateral per netting set. The recursion
and every accounting identity are Cells; array algorithms are in `portfoliolib`.

```python
# Space Portfolio[s]            -- the same formulas are reused by BEL Trial[b] through inheritance
def qty(t):                            # ndarray[N] units at end of month t
    return opening_qty() if t < 0 else portfoliolib.apply(qty(t - 1), trades(t))

def receipts(t, c):                    # scalar per currency
    return portfoliolib.dot_by_ccy(qty(t - 1), assets.unit_receipts(t), assets.catalog().ccy, c)

def collateral_call(t, c):             # variation margin paid (+) this month, CSA currency c
    return sum(vm_balance(t, g) - vm_balance(t - 1, g) for g in netting_sets(c))

def cash_before_funding(t, c):
    return (cash(t - 1, c) * (1.0 + market(t - 1).cash_rate[c] / 12.0)
            + receipts(t, c) - liabilities.payment(t, c) - collateral_call(t, c))

def trades(t):                         # immutable TradePlan: dq[N], cash_delta[C], fx legs, costs
    return strategy.rebalance(t) if strategy.is_rebalance(t) else strategy.fund(t)

def cash(t, c):
    return cash0(c) if t < 0 else cash_before_funding(t, c) + trades(t).cash_delta[c]

def unpaid(t, c):       return max(0.0, -cash(t, c))                 # never hidden
def market_value(t):    return portfoliolib.value(qty(t), assets.unit_value(t), market(t).fx, ...)
def krd_gap(t, k):      return portfoliolib.krd(qty(t), assets.unit_krd(t), k) - liabilities.krd(t, k)
```

Order inside a month is fixed and visible: accrue cash -> receipts -> collateral -> liability
payments -> funding/rebalance trades -> closing state -> valuation. Trades execute at the
month's market; a trade never reads a value that depends on itself.

### 4.6 Strategy, mandate and derivatives

```python
# Space Strategy                         -- default rules; a user overrides Cells
def is_rebalance(t):  return t % rebalance_months == 0
def fund(t):          return portfoliolib.size_funding(funding_actions(), shortfall(t), ...)
def rebalance(t):
    return optlib.solve(mandate(t),                      # objectives + named constraints
                        tradable_units(t),               # what can be bought/sold as a unit
                        portfolio.qty(t - 1), assets.unit_value(t), assets.unit_krd(t),
                        liabilities.krd_vector(t), costs())
```

* **Decision variable = units of a tradable unit**, not market-value weight (a swap at par has
  zero value). A *tradable unit* is one instrument, or a **package** with fixed ratios (bond +
  its asset swap, foreign bond + its FX hedge): this is how asset-level hedges stay attached
  through sale and maturity. Portfolio-level hedges are ordinary catalog candidates (par swaps
  issued at the rebalance date) sized by the mandate from the KRD gap.
* Positions carry `hedge_set` (package id or 0) and `netting_set` (CSA id or 0).
* **Collateral v1**: cash variation margin per netting set, settled at the model step, in the
  CSA currency, earning the CSA cash rate; the liquidity mandate reserves a stressed VM buffer.
  Initial margin, non-cash collateral and close-out are out of scope until a use case needs them.
* Outer management may use the optimiser; **inner regulatory projections use a predefined
  rule strategy** (no LP inside SBA).

### 4.7 Regulatory layer (Bermuda EBS)

```python
# Space BEL[s, t]                               -- disposable valuation point
def bel():
    return max(RegScenario.evaluate(k).required_assets for k in Data.sba_scenarios())

# Space BEL[s, t].RegScenario[k]                -- shared across funding trials
def unit_economics():      # unit receipts and sale prices along prescribed path k: funding-independent
def liability_flows():     # liabilities.cashflows on path k: funding-independent (one-way coupling)
def residual(b):           return Trial.evaluate(b).terminal_surplus     # disposable
def required_assets():     return solverlib.root(residual, lower(), upper(), xtol=tol(),
                                                 check=lambda b: Trial.evaluate(b).all_paid)

# Space BEL[s, t].RegScenario[k].Trial[b]       -- inherits Portfolio; opening = b x portfolio mix
def terminal_surplus():    return total_value(horizon())
def all_paid():            return max_unpaid() == 0.0

# Space RiskMargin[s, t]
def risk_margin():         return coc() * sum(bscr_nonhedgeable(u) * df(u) for u in years())
```

The SBA facts used above (nine paths, minimum funding, predetermined strategy) come from the
prior design notes and **must be verified against BMA text** (`PLAN.md` R1) before M6.

### 4.8 Solver

```python
# solverlib/root.py -- generic, no insurance semantics
def root(f, lo, hi, *, xtol, check=None, method="secant-bracket", max_iter=60) -> float:
    """Bracketed root of scalar f. Never assumes monotonicity: verifies the returned side with
    `check`, falls back to bisection when a secant step leaves the bracket."""
```

Premium calibration is the same pattern: `Pricing.collect(premium).sum.pv_profit -
margin * Pricing.collect(premium).sum.pv_premium`, which works on the baseline today because
`collect` takes the non-collected parameters as arguments.

## 5. How the three runtimes reach the kernels

| Runtime | Cell layer | Kernel call |
|---|---|---|
| Live modelx | interpreted formulas | Python call into the package (compiled wheel, or the same source uncompiled) |
| Exported (`nomx`) | plain Python classes | same |
| Compiled (modelx-cython) | `cdef class` Spaces | **target:** `cimport` of the package's `.pxd`, C-level call, typed record fields; today: Python call on an `object` Reference |

Proposed spec extension (experiment X1 decides the final shape):

```python
{"external_modules": {"assetlib.kernels": {"pxd": True}, "marketlib.context": {"pxd": True}},
 "spaces": {"Assets": {"refs": {"assetlib": {"module": "assetlib.kernels"}},
                       "cells": {"catalog": {"return_type": "assetlib.books.Catalog"}}}}}
```

Packaging alternatives: (a) a separate distribution with binary wheels and a pure-Python
fallback; (b) kernels shipped as sources and compiled into each model package through the
`native_sources` mechanism; (c) both. Decision C12.

## 6. Platform extensions (modelx, modelx-cython)

### 6.1 Disposable scopes: generalising `collect`

```python
space.set_scope(outputs=lambda: {"required_assets": required_assets()})   # no domain
space.evaluate(*args)          # build the item, copy outputs, release; cached by args
```

Needed properties: usable **inside** an ItemSpace and inside another scope/collect item (nested);
declaration inherited and copied with the Space; parent-scope values (shared unit economics)
readable from the child without being copied or released; failure cleanup; export and compiled
parity; worker threads at one chosen level.

### 6.2 Retention policies for recursions

```python
portfolio.qty.set_retention(window=1)       # keep only the last coordinate along the first axis
assets.unit_value.set_retention(consumers=True)   # release when every reader in the step has read
```

Alternative to both: an ordered **fold** (`space.fold(over=months, carry=state, outputs=...)`)
with early stop. X3 compares them.

### 6.3 Compiler

Typed external interface (§5); typed record fields on Cell returns; identity-safe tracing of
copied formulas; array Cells that stay typed when passed whole to a typed external function.

## 7. Architectural choices (summary; analysis in `PLAN.md` §4)

| # | Choice | Leading option | Main alternative |
|---|---|---|---|
| C1 | Cell granularity for standard assets | array per family | scalar per instrument through `collect` |
| C2 | Kernel form | typed immutable records + stateless typed functions | engine objects with methods; handwritten C++ |
| C3 | Reaching kernels from compiled Cells | cimport via spec | Python calls only |
| C4 | Nested lifetimes | disposable scopes (`evaluate`) | fold; explicit clears; external driver |
| C5 | Recursion state | Cells with window retention | fold carry; mutable state object |
| C6 | Loans | scalar per loan/cohort via collect | vector Cells |
| C7 | Evolving universe | per-scenario catalog incl. issuable candidates | append at run time |
| C8 | Rebalancing | LP on tradable units (outer), rules (inner) | QP; rules only |
| C9 | Derivative hedge linkage | packages + overlay candidates | free-standing rows only |
| C10 | Collateral | cash VM per netting set at step frequency | none; daily approximation |
| C11 | Scenario dimension | ItemSpace per scenario, parallel collect | arrays over scenarios |
| C12 | Packaging | separate kernel distribution + lifelib templates | native sources per model |
| C13 | Solver | generic function over an explicit residual | modelx construct; external loop |
| C14 | Liability coupling | one-way first | two-way from the start |
| C15 | Dates | exact dates in contracts, monthly steps | integer months only |
| C16 | Accounting basis | market value first, book-value columns reserved | amortised cost from the start |
