# lifelib ALM — target architecture

**Status:** v0.3, 2026-12-01 — wave-1 findings applied (decisions in [`decisions/D-M0-wave1.md`](decisions/D-M0-wave1.md), upstream alignment in [`decisions/D-UPSTREAM-lifelib-assets.md`](decisions/D-UPSTREAM-lifelib-assets.md)); revised after the independent review
([`reviews/CRITIQUE-v0.1.md`](reviews/CRITIQUE-v0.1.md), response in
[`reviews/RESPONSE-v0.1.md`](reviews/RESPONSE-v0.1.md)). Companion: [`PLAN.md`](PLAN.md).

Everything here is a **proposal to be tested**. Each choice names the experiment in `PLAN.md`
that confirms or overturns it. Code blocks are sketches; where a sketch does not run on today's
branches the text says what is missing.

## 1. Baseline

| Repo | Base of `claude/lifelib-asset-alm-library-s3l80l` | What it gives us |
|---|---|---|
| modelx | `pr/collect-5` | `Space.set_collect(over=, outputs=)` / `Space.collect(*other_args)`; export of dynamic Space References; `locked_spaces` |
| modelx-cython | `pr/collect-10` | compiled `collect()` with worker threads on free-threaded CPython; dense/hash numeric caches; native cache hits; native `math`; `native_sources` |
| lifelib | `pr/sec-dv01-collect-6` | `*_US_SEC` scalar in-force compiled product models; `dv01_sec` (`Market`, `Actual`, `Valuation`, `Outer`) |

What `collect` does and does not do today (each point checked by probe or test):

* It evaluates a parameterised **static** Space at every coordinate of one parameter, in private
  temporary ItemSpaces, keeps declared `individual`/`sum` outputs and caches the result by
  `(domain, other args)`. A formula may call another static Space's `collect` (dv01 does).
* It releases **only the private items**. Anything a private item reads from a shared static
  Space (`Market[...]`, another `collect` result) stays cached there.
* Not available: `collect` on a Space inside an ItemSpace; a domain that depends on the other
  arguments ("loans of pool p"); inheritance or copying of the declaration; an empty domain.
* Every distinct argument tuple is cached durably (40 solver iterates leave 40 results).
* Compiled: item reuse is lost for Spaces with child Spaces or dynamic References, and
  `_model`/`_parent`/`_space` reads fail with more than one worker.

Other facts the design must respect:

* **Clearing a modelx value clears its dependents.** A "keep only the last month" retention
  cannot be built on `clear`; it would need eviction without invalidation, a new invariant.
* Array-valued Cells are cached in Python dicts in compiled models (dense native storage is for
  numeric scalars with integer keys).
* A Reference to an object whose class is outside the model package is `object` to
  modelx-cython: calls into an external Cython library from a compiled Cell are Python calls.
* Exported and compiled models accept input assignment on a fresh instance; there is no
  invalidation afterwards.
* A derived Space inherits Cells but not the Space formula and not the collect declaration. In
  exports, relative References inside ItemSpaces are not supported: an item gets its
  collaborators through the `refs` returned by its Space formula.

The earlier handover package is **scratch evidence that defines the use case**. Its numbers
predate compiled `collect`, were measured on run-off books, and are re-established before use.

## 1a. What wave 1 changed (read with the decision records)

* **Pass 1 is a batch kernel** for standard families (0.34 s against 1.15-2.88 s for scalar
  Cells at W1 size); scalar Cells through collect remain the candidate for loans.
* **Fixed-income contracts, conventions and prepared-flow layout follow fumitoh's
  `lifelib-assets`**; our kernels value its flow arrays (bit-exact, 17-28x faster).
* **Decision-determined cohorts belong to the run** (`Portfolio[s]`), not to `Assets[s]`;
  candidates are evaluated by one uncached Cell returning `(book, values, risk)`.
* **Valuation at any month is a first-class need** (funding sales happen outside decision
  dates), so §3's "V at decision dates" is a default, not a restriction.
* **The market must be a vector context**: curves built from scalar Cells were the largest
  asset-side cost in the skeleton.
* **Solver**: `root` / `least_feasible` / `root_affine` returning a status (never raising);
  funding solves use Brent on deflated minimum liquidity with bisection on the no-borrowing
  predicate as fallback.
* **Bermuda rules (R1)**: nine paths are forward-implied curves plus prescribed shifts; sales
  must also keep the allocation within duration limits; default and downgrade costs apply to
  sale proceeds as well as receipts; requirements are kept per path; assets backing
  liabilities are in the same currency or hedged; the capital calculation needs stressed BELs.
* **Liabilities, not assets, dominate** every workload measured.
* **Typed `cimport` of kernels is deferred**; nested scopes (P-SCOPE) are justified.

## 2. Use cases and objectives

| ID | Use case | Shape |
|---|---|---|
| UC1 | Outer ALM projection: assets, liabilities, cash, FX, collateral by month; management actions at a set frequency | scenario `s` x month `t` |
| UC2 | Valuation and risk snapshot at a date: value by family and currency, key-rate DV01, CS01, FX delta, liquidity ladder, for assets and liabilities | `(s, date)` x shock |
| UC3 | Rebalancing against liabilities subject to a mandate; reinvestment; hedge overlays | decision dates |
| UC4 | Bermuda EBS at t0: BEL (scenario-based approach), risk margin, BSCR | path `k` x funding trial `b` x month `u` |
| UC5 | Bermuda EBS at future points inside UC1 | UC4 nested in UC1, or a proxy of it |
| UC6 | ABS with loan-level modelling in modelx Cells, in the same portfolio | loans x months, waterfall |
| UC7 | Derivatives: IRS, FX forwards, FX/XCCY swaps; asset-level and portfolio-level hedges; collateral | signed legs, netting sets |
| UC8 | Premium calibration to a profitability target | solver over a pricing projection |
| UC9 | Inspection in live modelx; identical numbers exported and compiled | — |
| UC10 | Reporting: analysis of change, liquidity stress, regulatory stress returns | later; must not be precluded |

Objectives in priority order: (1) correct and explicit financial semantics; (2) one composable
modelx model; (3) native speed on representative, **sustained** books; (4) memory bounded by
declared lifetimes; (5) extensible universe without a universal mutable instrument hierarchy;
(6) small generic platform surface; (7) reproducible evidence for every decision.

### 2.1 Conventions (fixed now, because they are cheap to fix and expensive to get wrong)

* **Signs.** Cash received by the company is positive. An asset value is positive when it is an
  asset; a liability value is positive when it is an obligation. A sensitivity is always
  `value(shocked) - value(base)`, for assets and liabilities alike. A gap is `assets - liabilities`.
* **Names.** `s` outer scenario; `t` outer month (a Cell argument); `v` a valuation month (a
  Space parameter); `k` a prescribed regulatory path; `b` a funding amount; `u` an inner month
  (a Cell argument); `i` an instrument id; `c` a currency. **A Space parameter is never named
  `t` or `u`**: formulas inherited into a nested Space would silently bind the Cell argument
  over the enclosing parameter.
* **No look-ahead.** A value at month `t` may read fixings up to `t` and the curve observed at
  `t`; a conditional valuation from `(s, v)` never reads the outer path after `v`.

## 3. The central structure: unit economics, then the portfolio

Receipts, prices and risk **per unit held** do not depend on how much is held. That splits the
asset side into two passes with a narrow contract between them:

```mermaid
flowchart LR
  subgraph P1["Pass 1 - unit economics (instrument-major, quantity-independent)"]
    K[assetlib batch kernels: bonds, floaters, swap and FX legs]
    L[loan Cells -> waterfall Cells: ABS tranches]
    X[any other Cell-modelled asset]
  end
  UE[["UnitEconomics on a path:
  R[i, month]  receipts per unit, by currency of i
  V[i, date]   value per unit at decision dates
  K[i, date, shock]  risk per unit at decision dates"]]
  subgraph P2["Pass 2 - portfolio (time-major, Cells)"]
    PF["Portfolio recursion: qty, cash, collateral, trades"]
  end
  K --> UE
  L --> UE
  X --> UE
  UE --> PF
```

* **This is the answer to "how do Cell-modelled assets join library-modelled assets":** every
  asset source delivers rows of the same three matrices. The portfolio never knows the source.
* The matrices are the unit of sharing: funding trials on one regulatory path reuse one
  `UnitEconomics`; scenarios and shocks get their own.
* Sizes for N = 10,000 instruments, 600 months: `R` 48 MB; `V` at 50 annual dates 4 MB; `K` with
  14 shocks 56 MB. Monthly `K` (672 MB) is never built.
* How pass 1 is computed is an open choice (C1): (a) batch kernel per family; (b) scalar
  per-instrument Cells through compiled `collect`, as dv01 does for policies; (c) per-month
  array Cells. All three fill the same matrices, so the choice can differ by family.

## 4. Building blocks

```mermaid
flowchart TD
  subgraph Platform
    MX[modelx: collect; proposed: scopes on items, argument-dependent domains, scope-owned caches]
    MC[modelx-cython: native collect; proposed if measured: typed external interface]
    SOL[solverlib: generic bracketed solve]
  end
  subgraph Packages["Packages: stateless, no caches, Python-authored Cython with Python fallback"]
    SCL[scenariolib: ScenarioSet schema, generators and adapters, prescribed paths]
    MKL[marketlib: CurveSet, MarketContext, shocks, fixings]
    CRL[creditlib: ratings, default and downgrade cost, migration]
    ASL[assetlib: contracts -> prepared books -> unit receipts / values / risk]
    PFL[portfoliolib: reductions, trade application, funding sizing]
    OPL[optlib: mandate -> LP -> TradePlan]
  end
  subgraph Model["One modelx model (lifelib template library alm)"]
    SC["Scenarios: paths s, conditional views, prescribed paths k"]
    MK["Market[s, v, shock]"]
    AS["Assets: catalog, candidates, UnitEconomics"]
    LN["LoanPool / ABS: loan Cells, waterfall Cells"]
    LB["Liabilities: lifelib SEC model through collect"]
    PF["Portfolio(t): accounting recursion"]
    ST[Strategy / Mandate]
    RG["Regulatory: BEL, RiskMargin, BSCR modules, fungible blocks"]
    RS[Results / reports]
  end
  SCL -.-> SC --> MK
  MKL -.-> MK
  MK --> AS
  ASL -.-> AS
  CRL -.-> AS
  LN --> AS
  MK --> LB
  AS --> PF
  LB --> PF
  ST --> PF
  PFL -.-> PF
  OPL -.-> ST
  PF --> RG
  LB --> RG
  CRL -.-> RG
  SOL -.-> RG
  PF --> RS
  RG --> RS
```

> **Cells own relationships, state transitions, policy and anything with balance-sheet meaning.
> Packages own instrument mathematics and array algorithms, are stateless, and hold no cache.**

### 4.1 scenariolib and marketlib (the "separate market library")

`scenariolib` defines the standard **scenario data model**; `marketlib` turns one node of it
into a market that kernels can price on.

```python
# scenariolib/schema.py -- a ScenarioSet is plain arrays plus labels; no behaviour
class ScenarioSet:
    months: int[:]                       # month index of each time node
    grid: double[:]                      # tenor grid in years, shared by all curves
    curve_roles: tuple[str, ...]         # 'USD.OIS', 'EUR.OIS', 'EUR.USDcsa', 'USD.SOFR3M', 'A.CORP.USD', ...
    zero: double[:, :, :, :]             # [scenario, time, curve, tenor] continuously compounded zero rates
    fx: double[:, :, :]                  # [scenario, time, ccy] reporting units per unit of ccy
    cash_rate: double[:, :, :]           # [scenario, time, ccy]
    # optional: rating migration / default intensity factors per [scenario, time, bucket]
```

| Curve role | Example | Used for |
|---|---|---|
| `disc[ccy, csa]` | `USD.OIS`, `EUR.USDcsa` | discounting; the second form carries the cross-currency basis |
| `proj[index]` | `USD.SOFR3M` | floating fixings and forwards |
| `spread[bucket, ccy]` | `A.CORP.USD` | zero spread over `disc` for credit assets |

Sources of a `ScenarioSet`: an ESG adapter (lifelib's G2++ first; one curve per currency plus
deterministic or modelled basis and spreads), a file, a deterministic curve, and **derived
sets**: the conditional view from `(s, v)` (forwards implied by the curve observed there) and
the prescribed regulatory paths `k` built from that curve.

```python
# marketlib/context.py -- Cython pure-Python mode; public entry points are ccall (callable from Python)
@cython.final
@cython.cclass
class MarketContext:
    """Immutable market observed after month `as_of` on one path with one shock applied."""
    as_of: cython.int
    grid: cython.double[::1]
    logdf: cython.double[:, ::1]         # [curve, grid] = -ln P(as_of, as_of + tau)
    fx: cython.double[::1]
    cash_rate: cython.double[::1]
    fixings: "FixingHistory"             # append-only, cutoff = as_of

    @cython.ccall
    def df(self, curve: cython.int, tau: cython.double) -> cython.double: ...
```

```python
# Space Market[s, v, shock=-1]          (generalises dv01_sec Market[as_of_month, scen_id, shock])
def context():
    return marketlib.make_context(v, Scenarios.set_(), s, shock_def(shock))
```

### 4.2 assetlib and the `Assets` Space

Contracts are immutable rows with stable ids. Each family is packed once into a prepared book:
a CSR-like event table per unit of notional. No per-instrument Python object is in a hot path.

```python
@cython.final
@cython.cclass
class FixedBook:
    n: cython.Py_ssize_t
    ccy: cython.int[::1]; disc_curve: cython.int[::1]; spread_curve: cython.int[::1]
    spread: cython.double[::1]; rating: cython.int[::1]
    issue_month: cython.int[::1]; maturity_month: cython.int[::1]
    row_ptr: cython.Py_ssize_t[::1]                  # [n+1]
    flow_month: cython.int[::1]; flow_tau: cython.double[::1]; flow_amt: cython.double[::1]   # [nnz]

@cython.ccall
def receipts(book: FixedBook, out: cython.double[:, ::1]) -> cython.void:
    """out[i, m] = cash per unit of row i received in month m (pass 1, once per path)."""

@cython.ccall
def values(book: FixedBook, ctx: MarketContext, out: cython.double[::1]) -> cython.void:
    """out[i] = value per unit at ctx.as_of, local currency."""

@cython.ccall
def risk(book: FixedBook, ctx: MarketContext, shocks: "ShockSet", out: cython.double[:, ::1]) -> cython.void:
    """out[i, j] = value(shock j) - value(base), one pass over the flows."""
```

Families share result contracts, not a base class. **Derivatives are legs** (C9): an IRS is a
fixed leg and a floating leg with opposite signs; an FX forward is two zero-coupon flows in two
currencies; an XCCY swap is two floating legs plus notional exchanges. Legs reuse the bond
kernels; a `package` id ties legs (and the hedged asset) into one tradable unit.

| Book | Covers | Path dependence of receipts |
|---|---|---|
| `FixedBook` | fixed bonds, fixed swap legs, FX forward flows | none: prepared once |
| `FloatBook` | floaters, floating swap legs | fixings on the path: observed if reset <= as_of, else forward |
| `FlowBook` | ABS tranches, anything modelled in Cells | supplied by the model |

```python
# Space Assets[s]
def cohort(d):           # instruments created at date d (see 4.2a); d = 0 is the opening book
def unit_receipts(d):    # R block of cohort d -> ndarray, built once when the cohort is created
def unit_value(d, e):    # V of cohort d at date e
def unit_risk(d, e):     # K of cohort d at date e
```

### 4.2a Evolving instrument universe (a requirement, not an option)

New instruments are created over time and old ones mature. The universe is therefore an
**append-only sequence of cohorts**, one per creation date, and never a fixed table:

```python
# Space Assets[s]
def cohort(d):
    """Instruments created at decision date d: an immutable prepared book.
    d = 0 is the opening book. Terms are fixed at creation and never change afterwards."""
    if d == 0:
        return assetlib.prepare(Data.opening_contracts())
    return assetlib.prepare(new_contracts(d))        # terms from the market at d (par coupon,
                                                     # spread, tenor, currency) and, if the
                                                     # strategy chooses them, from its decision at d

def cohort_receipts(d):      # R block of cohort d: [rows of d, months from issue to last maturity]
def cohort_value(d, e):      # V block: value per unit of cohort d at date e >= d
def cohort_risk(d, e):       # K block
def live_cohorts(t):         # cohorts with any instrument unmatured at t; matured cohorts drop out
```

* **Ids are stable**: `(cohort, row)`. Matured rows stop contributing; a cohort whose rows have
  all matured is dropped from `live_cohorts` and its blocks can be released.
* **Portfolio state is per cohort**: `qty(t)` is a mapping cohort -> units vector over that
  cohort's rows (or one vector with a cohort offset index); `trades(t)` may address rows of the
  cohort created at `t`. There is no circularity: cohort `d` depends on the market at `d` and on
  the strategy's decision at `d`, which depends on the state at `d - 1`.
* **Two kinds of creation**, with different sharing:
  * *Path-determined* cohorts (terms depend only on the market on the path: "a par bond of each
    listed tenor at every decision date") are quantity-independent, so they are shared by every
    funding trial on that path and can be prepared ahead.
  * *Decision-determined* cohorts (the strategy chooses which instruments to create, e.g. a
    bespoke hedge or a tenor picked by the optimiser) belong to the run that made the decision.
* **Candidates are not the cohort.** At a decision date the optimiser may be offered many more
  candidates than it buys. Candidates are evaluated for what the decision needs at that date
  only (price, risk, cashflow ladder, constraint attributes); **only the selected subset is
  appended as the cohort**, and the rest is discarded with its working data:

  ```python
  def candidates(d):       # CandidateSet: a prepared book of everything on offer at d (may be large)
  def candidate_value(d):  # value per unit at d            } decision inputs only:
  def candidate_risk(d):   # risk per unit at d             } no receipts matrix, no later dates
  def selection(d):        # strategy/optimiser output: indices into candidates(d) and units bought
  def cohort(d):           return assetlib.take(candidates(d), selection(d).rows)   # persisted
  ```

  A cohort built this way is decision-determined, so it belongs to the run that chose it. A plain
  LP already returns a sparse purchase (at most as many non-zero candidates as binding
  constraints); explicit cardinality, lot sizes or minimum tickets need a mixed-integer step or a
  round-and-repair rule (C8).
* Derivative overlays, new loans entering an ABS pool and reinvestment purchases are all cohort
  creations; none needs a pre-enumerated catalog.
* Cost to watch: work must scale with **live** rows, not with everything ever created; the
  experiments report active counts by month and the cost of dead rows (X-UNIT, X-SKEL).

### 4.3 Loans and ABS

```python
# Space LoanPool[pool, loan]  -- scalar Cells per loan or exact cohort, collected over `loan`
def balance(u):     return balance0() if u == 0 else balance(u-1) - sched_principal(u) - prepay(u) - default(u)
def interest(u):    return balance(u-1) * rate(u) / 12
def prepay(u):      return (balance(u-1) - sched_principal(u)) * smm(u)

# Space ABS[deal].Waterfall  -- scalar Cells per month and tranche
def tranche_cash(u, j): return tranche_interest(u, j) + tranche_principal(u, j)

# hand-off: Assets.catalog() holds one FlowBook row per held tranche; its receipts row is tranche_cash
```

Needs from the platform: a collect domain that depends on `pool` (not available today). The
alternative is vector Cells over loans (C6). Conditional valuation of a tranche at `(s, v)`
re-runs the same Cells under the conditional market in a disposable scope.

### 4.4 Liabilities

A liability component is a lifelib model that declares these outputs (dv01_sec's `Actual` and
`Valuation` declare only part of them today; the adapter work is in X-SKEL):

```python
# Space Liabilities[s]
def payment(t):            # net cash paid to policyholders and for expenses in month t (positive = paid)
def value(v, shock=-1):    # liability value at close v on Market[s, v, shock] (positive = obligation)
def sensitivity(v, j):     return value(v, j) - value(v)
def expected_flows(v):     # month-by-month expected payments from close v, conditional market
```

One-way coupling first (liabilities read the market, not the portfolio). Two-way coupling
(crediting from portfolio yield) is not precluded: a trial may own a liability binding.

### 4.5 Portfolio

```python
# Space Portfolio[s]    -- refs come from the Space formula:
#   lambda s: {'refs': {'ue': Assets[s], 'liab': Liabilities[s], 'strategy': Strategy, ...}}
def qty(t):                        # ndarray[N] units at the end of month t
    return opening_qty() if t < 0 else portfoliolib.apply(qty(t-1), trades(t))

def receipts(t):                   # ndarray[C], one O(N) pass for all currencies
    return portfoliolib.receipts_by_ccy(qty(t-1), ue.unit_receipts(), t, ue.catalog().ccy)

def collateral_call(t):            # ndarray[C]; variation margin paid in month t per CSA currency
def cash_before_trades(t):         # ndarray[C]
    return cash(t-1) * (1.0 + mkt_cash_rate(t-1) / 12.0) + receipts(t) - liab_payment(t) - collateral_call(t)

def trades(t):                     # immutable TradePlan: dq[N], cash_delta[C], fx legs, costs
    return strategy_rebalance(t) if is_decision_month(t) else strategy_fund(t)

def cash(t):                       return cash0() if t < 0 else cash_before_trades(t) + trades(t).cash_delta
def shortfall(t):                  return float(np.maximum(0.0, -cash(t)).sum())      # never hidden
def market_value(d):               # at decision/report dates
def risk_gap(d, j):                return asset_risk(d, j) - liab.sensitivity(month_of(d), j)
```

Month order is fixed and visible: accrue cash, receipts, collateral, liability payments, trades,
closing state. Accounting identities (cash conservation by currency, units conservation,
value = sum of parts) are test Cells, and any `TradePlan` can be replayed independently.

State retention: `qty(t)` for one run is N x T doubles (48 MB at W1 size). The lead option is
to **retain within the run and release with its scope** (scenario or trial), which needs no new
cache invariant; window eviction is considered only if measured peak memory requires it (C5).

### 4.6 Strategy, mandate, hedges, collateral

* Decision variable = **units of a tradable unit**: an instrument, or a package with fixed
  ratios (bond + asset swap legs, foreign bond + FX hedge). Asset-level hedges are packages;
  portfolio-level hedges are candidate par-swap packages sized by the mandate from the risk gap.
* Outer management: `optlib.solve(mandate, units, state, V, K, liability sensitivities, costs)`
  (LP). Inner regulatory projections: a predefined rule strategy.
* Collateral v1: cash variation margin per netting set at the model step, in the CSA currency,
  earning the CSA cash rate; the liquidity mandate reserves a stressed VM buffer.
* Positions carry `package` and `netting_set` columns.
* **Collateral must grow into separate CSAs and non-cash margining (owner's requirement,
  2026-12-02).** Version 1 is cash variation margin, netted across agreements for the
  liquidity buffer, but the design keeps the following from the start so that nothing has to
  be restructured later:
  * a **CSA table** keyed by `netting_set`: currency, cash rate, threshold, minimum transfer
    amount, eligible collateral classes and haircuts, settlement lag, whether received
    collateral may be reused. Version 1 reads only currency and rate;
  * the **collateral balance of a netting set is a small position vector**, not one number:
    cash by currency plus units of posted or received instruments. Version 1 fills only cash;
  * **holdings carry an encumbered quantity** per instrument: posted units stay in the
    portfolio's value but cannot be sold or posted twice, and funding rules read free units;
  * margin calls are computed **per netting set** and only then aggregated, so the buffer
    rule (net today) is a policy Cell that can be changed to gross or per-agreement;
  * choosing *what* to post (cheapest-to-deliver, haircut cost) is a strategy decision of the
    same kind as a funding sale and uses the same trade-plan mechanism.

### 4.6a Regulatory frameworks are separate builds on a modular core (owner's requirement, 2026-12-02)

Bermuda EBS is the primary worked example, but it is one framework among several: VM-22 and
Solvency II are the next examples (lifelib already has an older `solvency2` library). **No
single model has to support every framework.** What is required is that the market, asset,
derivative and portfolio components are modular enough that a model for another framework is
*assembled from the same components* with a different regulatory layer on top.

Rules that follow:

* **Nothing regulatory lives in the core.** Prescribed scenarios, eligibility and limit
  rules, default and downgrade cost tables, discount-curve adjustments, capital factors and
  aggregation are data and Cells of a framework layer. The core offers the mechanisms they
  plug into: derived scenario sets, haircuts on receipts and sale proceeds, strategy rules,
  constraints, shocks.
* **A framework layer consumes the core through a small, framework-neutral interface**:
  1. build a scenario set (prescribed paths, stochastic set, or instantaneous shocks) from the
     market observed at a valuation node;
  2. run a joint asset-liability projection on a path from a given opening portfolio under a
     given strategy, and read back cash, shortfalls, values and state by month;
  3. revalue assets and liabilities at a node under a shock;
  4. solve for a scalar (funding amount, premium, spread) over (2) or (3);
  5. aggregate results across paths, shocks and blocks.
* **A framework is a separate model build**: its own Spaces for reserve or technical
  provisions, capital and risk margin, its own scenario and rule data, sharing the component
  libraries and the core Spaces by reference or inheritance.

| What differs by framework | Bermuda EBS (primary example) | Others — to be researched before any is built |
|---|---|---|
| Scenarios | nine prescribed rate paths | stochastic and prescribed sets; instantaneous module shocks |
| Quantity solved or measured | least assets that fund liabilities without borrowing | accumulated deficiencies and tail measures; market-consistent values |
| Asset-side rules | eligible assets, default and downgrade costs, sale and reinvestment rules | reinvestment guardrails, spread assumptions, curve adjustments |
| Capital | factor and shock modules, risk margin by cost of capital | framework-specific |

The right-hand column is deliberately generic: VM-22 and Solvency II rules have not been
researched in this programme, and no statement about them should be relied on until they are.

### 4.7 Regulatory layer (Bermuda EBS) — all rule statements are *unverified* until R1

```python
# Space BEL[s, v]                         -- valuation point; v, not t
def bel():              return max(path_requirement(k) for k in sba_paths())   # within one fungible block

# Space BEL[s, v].Path[k]                 -- shared by every funding trial on path k
def unit_economics():   # R, monthly V along prescribed path k, default/downgrade cost applied once
def liability_flows():  # expected payments on path k (funding-independent under one-way coupling)
def min_cash(b):        return Trial[b].min_cash()            # disposable trial
def requirement():
    # feasible(b) <=> no borrowing in any month. Monotone in b for a "certified" strategy
    # (fixed-priority sales, proportional costs, funding-independent buffers) -> bisection is safe.
    # If the strategy is also positively homogeneous in b, two trials determine the root.
    return solverlib.least_feasible(lambda b: min_cash(b) >= 0.0, lower(), upper(), xtol=tol())

# Space BEL[s, v].Path[k].Trial[b]        -- inherits Portfolio; opening = b x opening mix
def min_cash():         return min(float(cash(u).min()) for u in months())
```

Also in this layer: `RiskMargin` (cost of capital on projected capital requirements), `BSCR`
modules that read the portfolio and BEL, and **fungible blocks** (the max over paths is taken
within a block). Whether BEL/RM/BSCR at future points are computed by nesting or by a proxy
fitted to a pilot of nested points is choice C17, decided from the cost model (X-COST).

### 4.8 Solver

```python
# solverlib -- generic, no insurance semantics, plain Python callables
def least_feasible(pred, lo, hi, *, xtol) -> float     # bisection on a monotone predicate
def root(f, lo, hi, *, xtol, method="secant-bracket")  # scalar root; falls back to bisection
```

Premium calibration: `root(lambda p: Pricing.collect(p).sum.pv_profit - margin * Pricing.collect(p).sum.pv_premium, ...)`.

## 5. Lifetimes (what must be true, and what the platform can deliver today)

| Level | Owns | Needed lifetime | Today |
|---|---|---|---|
| Root | contracts, books, calendars, scenario set | model | ok |
| Scenario `s` | `UnitEconomics`, liability actual history, outer portfolio state | until `s` is reported | static-Space caches persist; released only by explicit clear |
| Valuation point `(s, v)` | shocked contexts, BEL point | until read | same |
| Path `k` | path unit economics, liability flows | until its requirement is solved | same; ItemSpace children cannot `collect` |
| Trial `b` | one inner run | until `min_cash` is read | disposable only as a collect item of a static Space; iterates cached durably |
| Policy / loan | one contract's projection | until outputs are copied | **ok** (collect) |

The gap is the same in every "Today" cell: a way to say **"everything computed under this key,
in any Space, is released when the key's scope ends"**. Candidate mechanisms (C4): (a) scopes
on ItemSpaces plus scope-owned shared caches; (b) an ordered fold with carried state and
checkpoints; (c) explicit clears by key from a driver; (d) one process per scenario. X-SBA and
X-SKEL measure what (c) and plain `collect` already achieve before anything is built.

## 6. Runtimes and kernels

| Runtime | Cell layer | Kernel call |
|---|---|---|
| Live modelx | interpreted | Python call into the package wheel (or its uncompiled source) |
| Exported | plain Python classes | same |
| Compiled | `cdef class` Spaces; array and record Cells are `object` | Python call today; typed `cimport` only if X-COST shows the boundary matters |

Kernel types that cross the boundary must come from **one** installed distribution: a copy
compiled into a model package (`native_sources`) is a different type and cannot be mixed with
objects built by live code. Packaging (C12) is therefore a wheel with a pure-Python fallback.

## 7. Architectural choices (analysis and experiments in `PLAN.md` §4)

| # | Choice | Lead candidate | Alternatives |
|---|---|---|---|
| C1 | Pass 1 representation | batch kernel per family | scalar per-instrument Cells via collect; per-month array Cells; by family |
| C2 | Kernel form | typed immutable records + stateless functions | engine objects with methods |
| C3 | Kernel reach from compiled Cells | Python calls | typed cimport via spec |
| C4 | Scope lifetimes | measure plain collect + explicit clears first | scopes on items; fold; process per scenario |
| C5 | Recursion state | retain in run, release with scope | checkpoints; window eviction |
| C6 | Loans | scalar per loan via collect | vector Cells; by pool size |
| C7 | Evolving universe (required: instruments are created over time and mature) | append-only cohorts created at run time, per creation date | pre-enumerated per-path candidates (only for path-determined terms); generic reinvestment buckets |
| C8 | Rebalancing | LP on tradable units (outer), rules (inner) | QP; rules only |
| C9 | Derivatives | legs + packages | dedicated swap/FX books |
| C10 | Collateral | cash VM per netting set at step | none |
| C11 | Scenario dimension | ItemSpace per scenario, parallel collect | array axis in kernels (also for SBA paths) |
| C12 | Packaging | kernel wheel + lifelib templates | sources compiled per model |
| C13 | Solver | generic function on an explicit predicate/residual | modelx construct |
| C14 | Liability coupling | one-way | two-way |
| C15 | Dates | exact dates in contracts, monthly steps | integer months |
| C16 | Accounting basis | market value; book-value columns reserved | amortised cost now |
| C17 | Future EBS | proxy fitted on nested pilot points | full nesting |
| C18 | SBA inner strategy | certified monotone; test homogeneous | general strategy with safeguarded solver |
