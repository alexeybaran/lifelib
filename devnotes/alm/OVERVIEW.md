# lifelib ALM — overview of the proposed architecture

**Status:** 2026-12-02. A reading guide to what has been designed, built and measured so far.
Details and evidence: [`decisions/D-M0-wave1.md`](decisions/D-M0-wave1.md) (every decision with
its numbers), [`ARCHITECTURE.md`](ARCHITECTURE.md) (working design notes),
`experiments/<id>/REPORT.md`. Code shown here is taken from the experiments and abridged; two blocks marked "schematic" are simplified.

## 1. The idea in five sentences

1. An asset's **cash receipts, price and risk per unit held do not depend on how much is
   held**, so they are computed first, per instrument, and the portfolio is run afterwards
   over those tables.
2. **Instrument mathematics lives in a small Cython library** of batch kernels over prepared
   cash-flow tables; **everything with balance-sheet meaning lives in modelx Cells**: cash,
   collateral, holdings, trades, strategy, waterfalls, the month-to-month recursion.
3. **One market object** (a "context": curves by role, FX, fixings, at one scenario, date and
   shock) is read by asset kernels and liability models alike.
4. **The instrument universe evolves**: instruments are created during a run in cohorts, picked
   from candidate pools, and drop out when they mature.
5. **Regulatory frameworks sit on top** as separate model builds; nothing regulatory is in the core.

## 2. Building blocks and how they link

```mermaid
flowchart LR
  subgraph lib["almcore — Cython library, stateless (experiments/x-int/almcore)"]
    SL[scenariolib<br/>scenario sets, derived sets]
    ML[marketlib<br/>MarketContext, shocks, fixings]
    AL[assetlib<br/>contracts -> leg books -> receipts / values / risk]
    PL[portfoliolib<br/>cash, trades, sales, collateral arithmetic]
    OL[almopt<br/>mandate algebra -> LP -> trade plan]
    SV[solverlib<br/>root, least_feasible]
  end
  subgraph mx["one modelx model"]
    SC[Scenarios] --> MK["Market[s, v, shock]"]
    MK --> AS["Assets[s]<br/>opening books and candidate pools:<br/>bonds, floaters, swaps, FX forwards, currency swaps<br/>plus rows supplied by Cell-modelled assets"]
    MK --> LB["Liabilities[s]<br/>lifelib product model via collect"]
    CM["Cell-modelled assets<br/>loans + waterfall (ABS)"] --> AS
    AS --> PF["Portfolio[s]<br/>units held, cash by currency,<br/>collateral by agreement, trades by month"]
    LB --> PF
    ST[Strategy / Mandate] --> PF
    PF --> RS[Results]
  end
  FW["Framework build<br/>(Bermuda EBS, later VM-22, Solvency II)"]
  SL -.-> SC
  ML -.-> MK
  AL -.-> AS
  PL -.-> PF
  OL -.-> ST
  PF --> FW
  LB --> FW
  SV -.-> FW
```

| Block | What it owns | Built in |
|---|---|---|
| `scenariolib` | scenario sets as arrays: zero rates per curve role, FX, cash rates, fixings; derived sets (view forward from a date, shocked, shifted paths) without copying | x-mkt, x-int |
| `marketlib` | `MarketContext`: the market at one (scenario, date, shock); discount factors, forwards, FX; shock definitions | x-mkt, x-int |
| `assetlib` | contracts -> prepared **leg books**; one kernel giving receipts, values and risk for bonds, floaters, swaps, FX forwards, cross-currency swaps as **packages of legs** | x-deriv, x-int |
| `portfoliolib` | array arithmetic the portfolio Cells call: receipts by currency, applying trades, priority sales, collateral by agreement | x-skel, x-int |
| `almopt` | mandate written as algebra over named variable blocks; LP; round-and-repair; rule checker | x-opt, x-opt2 |
| `solverlib` | generic root finders returning a status | x-sba, x-prem |
| modelx model | relationships and state: market Space, assets, liabilities, portfolio recursion, strategy, results | x-skel, x-int |
| Cell-modelled assets | loans and waterfall in Cells, handed to the portfolio as ordinary rows | x-abs |
| Framework layer | prescribed scenarios, funding solve, capital — outside the core | x-sba, `frameworks/` in x-int |

## 3. Key code, block by block

### 3.1 Market: one context for everyone

```python
# almcore/marketlib — a kernel-readable market at one scenario, date and shock
ctx = make_context(info, path, as_of_node, shock, n_table, fix)
ctx.df(curve, tau)        # discount factor on a curve role, e.g. 'USD.OIS', 'EUR.USDcsa'
ctx.fxq[k]                # quoted FX spot (held fixed under rate shocks)
ctx.fixing_at(ix, day)    # observed fixings only up to ctx.date: no look-ahead

Shock(kind='keyrate', key=10, ccy='USD', size=1e-4, compounding='continuous')
```

```python
# modelx: Market[s, v, shock] — one Space, read by assets and liabilities
def context():
    return marketlib.make_context(Scenarios.info(), Scenarios.path(s), v,
                                  Scenarios.shock(shock), n_table, Scenarios.fixings(s))
```

*Why:* the walking skeleton showed that building curves from scalar Cells was the largest
asset-side cost; the context is 2.7x faster compiled and 2-5x smaller per item, and the
liability formulas run on it unchanged (values agree to 2e-16).

### 3.2 Instruments: contracts -> leg books -> one kernel

```python
book = assetlib.prepare(contracts, labels)       # schedules from lifelib-assets' BondPortfolio
# a swap is a package of two legs; a foreign bond + FX forward is a package of three
{'type': 'PKG', 'parts': [(eur_bond, 1.0), (fx_forward, 1.0)]}

uv = assetlib.values(book, ctx)                  # value per unit of every package at ctx
uk = assetlib.value_risk(book, ctx, plan)        # + risk columns: 5 key rates per currency, spread, FX
R  = assetlib.receipts(book, fixings, 0, T)      # cash per unit, by leg and month, along the path
```

The kernel is a typed loop over flat cash-flow arrays (the layout of fumitoh's `Legs`). Schematic; the real one is `almcore/assetlib/legkern.py`:

```python
@cython.ccall
def values(book: LegBook, ctx: MarketContext, out: cython.double[::1]) -> cython.void:
    for leg in range(book.n_legs):                       # no Python objects in this loop
        pv = 0.0
        for p in range(book.cf_lo[leg], book.cf_lo[leg + 1]):
            if book.cf_date[p] > ctx.date:
                pv += amount(book, ctx, p) * ctx.df_day(book.lg_disc[leg], book.cf_date[p])
        out[leg] = pv
```

*Alternatives measured* (10,000 bonds, 600 months, 50 dates, 14 shocks, one thread):

| Representation | Time | Peak memory | Inspectable |
|---|---:|---:|---|
| **batch kernel** (chosen for standard instruments) | 0.34 s | 177 MB | tables only |
| scalar Cells per instrument through `collect` | 1.15-2.88 s | 265-1,226 MB | every formula of one bond |
| NumPy vector Cells per month | 2.86 s | 565 MB | flat arrays |
| fumitoh's BondPortfolio (all formulas as Cells), per valuation | 10.6-19.3 µs vs 0.6 µs kernel | | every formula |

The kernel reproduces BondPortfolio's NPV **bit for bit** (130,000 of 130,000 valuations) and
QuantLib to 1e-16, so the choice costs no accuracy; BondPortfolio stays the source of
schedules and conventions and the test oracle. Dedicated kernels per derivative type were
only 8-24% faster than legs, for much more code.

### 3.3 Evolving universe: cohorts from candidate pools

```python
# Portfolio[s] — instruments created at decision d are an immutable book owned by the run
def cohort(d):
    if d == 0:
        return ue.opening()                       # opening book
    return rebalance(12 * d - 1)['book']          # only the candidates the strategy selected

# Assets[s] — candidates are evaluated at the decision date only, and are not cached
def candidate_eval(t):
    book = assetlib.reprice(Assets.pool_terms(t), par_rates(ctx(t)))
    return book, assetlib.value_risk(book, ctx(t), plan())
```

*Why not a fixed table:* instruments chosen by the strategy cannot be known before the run
gets there. Measured: 5,402 rows created and matured in one run, time per month tracks live
rows; pools of 10,000-100,000 candidates leave nothing behind after a decision.

### 3.4 Portfolio: the accounting is Cells

```python
# Portfolio[s] (experiments/x-int/model/cells_portfolio.py)
def qty(t):                                   # units held, per cohort
    if t < 0:
        return opening_qty()
    return pf.apply(qty(t - 1), trades(t)['dq'], books(t), ctx(t).date)

def receipts(t):                              # cash received, by currency
    q = qty(t - 1); tot = np.zeros(C)
    for d in q:
        tot = tot + pf.receipts_ccy(cohort(d), cohort_R(d), q[d], t, C)
    return tot

def cash_pre(t):  return cash(t - 1) * acc(t) + receipts(t) - liab_payment(t)
def call_pre(t):  return mtm_pre(t) - coll_pre(t)          # margin call per collateral agreement
def cash(t):      return cash_pre(t) + trades(t)['cash'] + vm_ccy(t)
def shortfall(t): return float(np.maximum(0.0, -cash(t)).sum())     # never hidden

def trades(t):                                # one immutable trade plan per month
    if is_decision(t):
        r = rebalance(t)                      # strategy: sales + purchases (new cohort) + hedges
        ...
    else:
        f = fund(t, Strategy.min_cash)        # rule: sell only if cash is short
```

Identity Cells (`id_cash`, `id_units`, `id_value`, `id_collateral`) are checked every month
and an independent plain-Python replay reproduces cash and units.

*Why Cells here and not a library object:* this is where a user needs to see and override
logic; and compiling this layer gains only 1.02-1.17x because 80-93% of the time is already
in kernels. A mutable portfolio object with a `step()` method was rejected for that reason.

### 3.5 Strategy and the mandate

```python
# almopt — PuLP-style algebra over named blocks (experiments/x-opt2/MANDATE-API.md)
buy  = m.var('buy', D.cand)
sell = m.var('sell', D.sells, ub=1.0)                    # pro rata by group (default)
post = m.const(D.held, D.held['q']) - A.sgn * sell.expand(D.held, key='grp', weight=A.free) + buy
m.subject_to('kr',     A.kr @ post == D.liab_kr, by=('ccy', 'tenor'), soft=p.kr_penalty)
m.subject_to('issuer', (A.value * post).sum(by='issuer') <= 0.03 * total)
m.minimize(cost=(A.cost * (buy + sold)).sum(), carry=-(A.carry @ post))
plan = m.solve()         # TradePlan; binding rows come back named: kr[EUR,10y], limit.issuer[74]
```

*Alternatives measured* (same mandate, 5,000 held, 10,000 candidates): own layer 68 ms per
decision; PuLP 1,106 ms; linopy 850 ms (and it silently mis-aligned two groupings); highspy's
modelling interface 915 ms. Mixed-integer and quadratic solves were tried and rejected
(no feasible point in 30 s; many tiny purchases). Rules are 6 times faster than the LP but
leave more of the key-rate gap open; they are the form required inside regulatory projections.

### 3.6 Liabilities

```python
# Liabilities[s] — an adapter over a lifelib product model evaluated through collect
def payment(t):          return -Actual.collect(s).sum.net_cf[t]
def value(v, shock=-1):  return -Valuation.collect(v, s, shock).sum.pv
def sensitivity(v, j):   return value(v, j) - value(v)
```

One-way coupling: liabilities read the market, not the portfolio. They are the largest cost
in every workload (about 120 µs per policy valuation; every key rate needs a full
re-projection because behaviour reacts to the curve).

### 3.7 Cell-modelled assets: ABS

```mermaid
flowchart LR
  T[loan tape + prepayment / credit inputs] --> L["Loan mechanics<br/>(kernel, or scalar Cells per loan)"]
  MK[Market view] --> L
  L --> P["Pool rows by month<br/>interest, principal, recoveries, balance, losses"]
  P --> W["Waterfall[view] — scalar Cells<br/>fees, tranche interest, reserve, triggers, principal"]
  W --> V["Val: value and risk per tranche"]
  W --> R[receipts per tranche]
  V --> FB[FlowBook rows R / V / K]
  R --> FB
  FB --> PF[Portfolio, like any other instrument]
```

```python
# WF[view] — the waterfall is scalar Cells, one formula per rule (cells/wf.py)
def due(w, j):    return bal(w - 1, j) * cpn(w, j) / 12.0 + unpaid(w - 1, j)
def avail(w, j):  return p(w, 0) - fees(w) if j == 0 else avail(w, j - 1) - pay(w, j - 1)
def pay(w, j):    d = due(w, j); a = avail(w, j); return d if d < a else a
def failed(w):    # trigger: cumulative loss or over-collateralisation test
    ...
    return cumloss(w) > loss_limit(w) * P0() or p(w - 1, 3) < oc_trigger * notes(w - 1)
def cash(w, j):   return int_paid(w, j) + prin(w, j)

# Val — value and risk of a tranche at a date: re-run loans and waterfall under each view
def value(s, d, j):    return WF[Views.of(s, d, -1)].pv(j, 0.0)
def risk(s, d, j, k):  return WF[Views.of(s, d, k)].pv(j, 0.0) - value(s, d, j)

# hand-off: the tranches are rows of the same three tables as every other asset
def flowbook(s):  return FlowBook(labels=tr_names, R=..., V=..., K=...)
```

The three ways the **loan mechanics** were written, same formulas, same results (1.6e-13):

```python
# (a) scalar Cells, one loan per collect item: Loan[i, view]
def bal(w):
    if w == v0(): return st(0)
    if not alive(w): return 0.0
    perf = bal(w - 1) - dflt(w)
    sched = perf * frac(w)
    return perf - sched - (perf - sched) * smm(w)

# (b) vector Cells, all loans at once per month: Vec[view]
def bal(w):
    p = perf(w)                          # arrays of length n_loans
    sched = p * frac(w)
    return np.where(alive(w), p - sched - (p - sched) * smm(w), 0.0)

# (c) batch kernel: loans -> months in one typed loop (loankernel.py)
for i in range(r0, r1):
    b = bal0[i]; rate = rate0[i]; cum = cum0[i]
    w = v0 + 1
    while w <= last:
        ...
        smm = -expm1(log1p(-cpr) / 12.0)
        b = perf - sched - (perf - sched) * smm
        rows[c, 1, w] += principal
        w += 1
```

| 10,000 loans, 360 months, compiled | (a) scalar Cells | (b) vector Cells | (c) kernel |
|---|---:|---:|---:|
| one path | 0.91 s, 88 MB | 0.33 s, 347 MB | 0.19 s, 75 MB |
| per loan-month | 340 ns | 126 ns | 70 ns |

### 3.8 Framework layer (example: Bermuda funding solve)

```python
# Schematic of experiments/x-levels and p-child.
# Path[k] is collected over the nine prescribed paths; Trial[b] is its child Space
def requirement():                                   # in Path
    return solverlib.root(residual, lower(), upper(), xtol=tol()).x
def residual(b):
    r = Trial[b].min_liquidity()                     # one 600-month run-off
    del Trial[b]                                     # release the finished trial
    return r
bel = max(Path.collect(strategy).individual[k].requirement for k in paths)
```

*Alternatives:* Trial beside Path reading it by key keeps all nine paths in memory (824 MB
against 392 MB); a redesign of caching ("scoped calls") was prototyped, reviewed and
withdrawn once it was shown that putting each calculation at the right level needs only the
ability to release a child item (337 MB at any number of trials).

## 4. Choices made, alternatives, and why

| Question | Chosen | Alternatives tested | Deciding evidence |
|---|---|---|---|
| Cell granularity for standard assets | batch kernel per family; no per-asset Cells | scalar Cells via collect; vector Cells | 0.34 s vs 1.15-2.88 s; dead rows 4 ns vs 5 µs |
| Kernel style | immutable prepared tables + stateless typed functions | instrument objects; handwritten C++ | bit-exact with BondPortfolio and QuantLib; Cython within noise of C++ in the prior probe |
| Relation to fumitoh's `lifelib-assets` | adopt its contracts, conventions, flow layout and tests; own valuation kernel | build on it entirely; ignore it | identical answers, 17-28x faster per valuation |
| Calling kernels from compiled Cells | ordinary Python calls | typed `cimport` | boundary is 3% of a month at 5,000 instruments |
| Compile the portfolio Cells | optional | — | 1.02-1.17x over exported |
| Derivatives | packages of legs | dedicated books per type | one kernel, 8-24% slower than dedicated |
| Hedge linkage | asset-level hedges are packages with fixed ratios; portfolio hedges are candidate par swaps | free-standing rows | partial sales keep the hedge attached (stress test) |
| Collateral | cash margin per agreement at the model step; net buffer from combined stresses; structure reserved for separate agreements and non-cash | none; linear estimate only | linear estimate under-sized a stress call by a third |
| Universe | cohorts created in the run from candidate pools | fixed catalogue | decision-determined instruments cannot be pre-listed |
| Optimiser | LP on units of tradable units; round-and-repair; rules inside regulatory runs | MILP, QP, rules only | MILP infeasible in 30 s; rules leave 1.6-8% of the gap |
| Mandate API | own algebra layer | PuLP, linopy, highspy | 12-16x faster per decision at equal answers |
| Market | vector context on curve roles; monthly grid generated on demand | scalar Cells; 30-point grid | 2.7x faster; 30 points is off by 12 bp |
| Loans / ABS | kernel for loan mechanics, Cells for the waterfall; scalar loan Cells as reference | vector Cells | kernel 1.8x vector, 4.8x scalar; vector uses 4-5x memory |
| Nested calculations | each calculation at its own level, child Spaces, release of finished children | scoped calls; driver deletes | 337 MB vs 879 MB, no clean-up code |
| Solver | library functions returning a status | a modelx construct | 4% of premium points have no solution; must not raise |
| Regulatory frameworks | separate builds on the core | regulatory logic in the core | the nine Bermuda paths were moved out without changing results |

## 5. What is not done

* The integrated core cannot yet start a projection from an arbitrary date with the opening
  portfolio and strategy passed in (needed by any regulatory layer), has no haircuts on
  receipts and sale proceeds, no eligibility limits, and aggregates nothing across paths.
* Labels on books, stress-based margin buffer, spread grading as default: decided, not yet in code.
* modelx changes (release of child items, parent reference fix, nested collect) are reviewed
  but not merged; compiler support for nested collect is specified only.
* Liabilities dominate run time; compression and worker scaling are the levers.
* ABS behavioural models are placeholders; future-date regulatory calculations, risk margin
  and capital are not built on the integrated core.
