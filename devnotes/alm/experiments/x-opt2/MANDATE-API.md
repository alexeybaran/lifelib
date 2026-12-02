# The mandate modelling layer (`almopt`)

A mandate is written as linear algebra over **named blocks of decision variables on labelled
index sets** — PuLP's readability, NumPy's cost. Nothing is one Python object per variable:
a block of 100,000 purchases is one array; an expression is a handful of coefficient arrays.
Every constraint row has a name and a label, so binding rows, duals, soft-constraint use,
infeasibility and any rule plan's breaches come back in business terms
(`kr[EUR,10y]`, `limit.issuer[74]`, `ladder[USD,b3]`).

Code: `almopt/expr.py` (algebra), `almopt/lp.py` (compile, HiGHS, pricing, reports, checker),
`almopt/repair.py` (lots, tickets, name limits), `almopt/xmandate.py` (the X-OPT mandate).

## 1. Concepts

| Concept | What it is | Example |
|---|---|---|
| `Index(name, n, attrs=, key=, cols=, names=, label=)` | rows with attribute arrays. Rows carry labels in a **space**: by default the index's own name and the row position; with `key='ccy'` (or a tuple) the rows are labelled by those attribute codes | `cand = Index('cand', M, attrs=dict(issuer=..., ccy=..., kr=KR[M, 10]), cols=dict(kr=krk))` |
| `m.var(name, index, lb, ub)` | a block of `index.n` variables; bounds are numbers, arrays or attributes (`ub=A.free`) | `buy = m.var('buy', cand)` |
| `m.const(index_or_space, values)` | data in the same algebra (holdings, targets); `m.const('rating', {2: .45, 3: .25})` | `hold = m.const(held, held['q'])` |
| `A.<attr>` | an attribute, resolved on each part of an expression from that part's own index | `A.inv * post`, `A.kr @ post`, `abs(A.inv)` |
| expression | a vector of linear forms, possibly over several spaces ("parts") | `post = hold - A.sgn * sold + buy` |
| `m.subject_to(name, lhs <= rhs, ...)` | a named group of rows | `m.subject_to('turnover', ...)` |
| `m.minimize(**terms)` | the objective as named scalar terms (each reported) | `m.minimize(cost=..., carry=...)` |

**Operations** (all vectorised; `R` rows, `k` attribute columns):

| Operation | Meaning |
|---|---|
| `x + y`, `x - y` | same space: rows aligned **by label** (union, missing = 0). Different spaces: **stacked** (a held book plus a candidate pool is one expression with two parts). A one-row (scalar) side is broadcast |
| `w * x` | `w` a number, an array of the rows, or an attribute `A.w` (per part) |
| `A.X @ x` | exposure: `sum over rows of X[row, :] * x[row]` → `k` rows labelled by `cols['X']` (e.g. currency x key) |
| `x.sum()` / `x.sum(by='issuer')` | total / grouped sum by an attribute (or `by=('ccy','rating')`, or `by={'ccy': 'from'}`: group on attribute `from`, label space `ccy`). Negative codes (a swap's issuer −1) are in no group |
| `x.sel(keys)`, `x.drop(keys)` | keep / remove rows by label |
| `x.expand(index, key, weight)` | lift into another index's rows: row `t` takes the row labelled `index[key][t]`, times `weight[t]` (a pro-rata sell group onto its held units; a currency's cash onto its ladder buckets) |
| `lhs <= rhs`, `>=`, `==`; or `subject_to(name, expr, lo=, hi=)` | rows; constants move to the bounds |

Operating on attributes of a stacked expression requires each part's index to have the
attribute; constraints and objective terms must end in **one** space (sum or group first —
the error message says so).

## 2. A worked mandate (the X-OPT mandate, abridged from `almopt/xmandate.py`)

```python
from almopt import Model, Index, A

def variables(m, D, p):
    V = SimpleNamespace()
    V.buy  = m.var('buy', D.cand)                                    # units of each candidate
    if p.sell_granularity == 'group':                                # default: pro rata by group
        V.sell = m.var('sell', D.sells, ub=1.0)                      # share of each group sold
        V.sold = V.sell.expand(D.held, key='grp', weight=A.free)     # -> units per held unit
    else:                                                            # option: per held unit
        V.sell = m.var('sell', D.sells, ub=A.free)
        V.sold = V.sell.expand(D.held, key='sidx')
    V.cash = m.var('cash', D.ccys)
    V.fx   = m.var('fx', D.fxp)                                      # conversions by pair
    V.buf  = m.var('buf', Index('buffer', 1))                        # stressed VM buffer, net
    V.post = m.const(D.held, D.held['q']) - A.sgn * V.sold + V.buy   # signed units after trades
    V.traded = V.buy + V.sold
    return V

def rules(m, D, p, V):
    m.subject_to('cash', V.cash == m.const(D.ccys, D.ccys['cash0'])
                 - (A.price * V.buy).sum(by='ccy') + (A.proceeds * V.sold).sum(by='ccy')
                 - V.fx.sum(by={'ccy': 'from'}) + (A.rate * V.fx).sum(by={'ccy': 'to'}))
    m.subject_to('kr', A.kr @ V.post == m.const(D.krk, D.L_kr),            # 5 keys x currency
                 soft=p.kr_penalty, band=p.kr_tol_rel * abs(D.L_kr) + p.kr_tol_abs)
    m.subject_to('ladder', A.lad @ V.post + V.cash.expand(D.lad, key='ccy')
                 >= m.const(D.lad, D.liab_lad.ravel()))
    m.subject_to('mincash', (A.fx * V.cash).sum() - V.buf.sum() >= p.min_cash_share * D.base)
    m.subject_to('vm.up',   V.buf.sum() + (A.dvd * V.post).sum() >= 0)
    m.subject_to('vm.down', V.buf.sum() - (A.dvd * V.post).sum() >= 0)
    m.subject_to('limit.issuer', (A.inv * V.post).sum(by='issuer').drop([0, 1]),  # govts exempt
                 lo=0.0, hi=0.03 * D.base)
    m.subject_to('fxexp', (A.vccy @ V.post + A.fx * V.cash).drop([0]),
                 lo=D.liab_v_eur - lim, hi=D.liab_v_eur + lim)
    m.subject_to('turnover', (A.absinv * V.traded).sum() <= p.turnover_max * D.base)

def objective(m, D, p, V):
    m.minimize(cost=(A.cost * V.traded).sum() + (A.cost * V.fx).sum(),
               carry=-p.carry_weight * (A.carry * V.post).sum())
    m.tiebreak(V.buy, p.tiebreak_eps * (1 + D.cand['hash']))         # order-free, excluded
```

`Mandate(params, variables, rules=(('cash', r_cash), ...), objective)` is plain data plus these
small functions. `decide(mandate, state, cands, liab, mkt, pricing=300)` builds the decision
data (`decision_data`: the index sets above, from arrays, no loop over units), the model, solves
and returns the X-OPT `TradePlan`.

## 3. Adding or changing a constraint

```python
def eur_bbb_cap(m, D, p, V):
    """BBB bonds in EUR: at most 3% of the post-trade invested value."""
    e = (A.inv * V.post).sum(by=('ccy', 'rating')).sel([(1, 3)])      # label (EUR, BBB)
    m.subject_to('eur bbb', e <= 0.03 * (A.inv * V.post).sum(), relax=100.0)

mandate = default_mandate().with_rule('eur bbb', eur_bbb_cap)      # add (or replace by name)
mandate = mandate.without('notional')                              # drop a rule
mandate = mandate.with_params(turnover_max=0.20, sell_granularity='unit')
plan = decide(mandate, state, cands, liab, mkt, pricing=300)
plan.diagnostics['binding'][0]   # ('eur bbb[EUR,3]', -0.00435, ...): the new row binds first
```

Tested on a 2,000 / 2,000 instance: the objective moves from −17.68 to −16.20 and the new row
is the most binding one by its dual. A right-hand side may itself contain variables (`0.30 * (...)` above is a scalar expression
broadcast over the rows). Attributes the rule needs are added to the index (`D.cand.attrs`,
`D.held.attrs`) or computed in the rule. In modelx, the Strategy space holds the parameters as
Cells (by decision date where useful) and the rule set as a Cell
(`portfolio/strategy.py`): `Strategy.rule_set.formula = lambda: base.rules + (('eur long',
eur_long_cap),)`; `Strategy.turnover_max.formula = lambda d: 0.10`.

Integrality: `m.declare(V.buy, lot=..., min_ticket=..., max_names=K, weight=...)` then
`solve(method='round')` (round-and-repair; deterministic).

## 4. Solving and what comes back

`sol = m.solve(pricing={'buy': dict(k0=300, score=..., always=...)}, options={...},
warm=earlier.diagnostics['pricing']['warm'])`

* `pricing`: column generation **over the expression terms** — only the starting columns are
  ever assembled; the others are priced as `c − Aᵀy` straight from the terms and added while
  any prices in. Exact (equal to the full LP). If the restricted start is not optimal (e.g.
  infeasible without columns it lacks), the full LP is solved instead.
* `warm`: start from an earlier decision's final column set and basis (same pool and book,
  another scenario).
* `options`: HiGHS options (default dual simplex, presolve off, one thread).

| `Solution` | Returns |
|---|---|
| `status`, `objective`, `parts` | `optimal` / `relaxed` / `failed:…`; objective in the user's sense without the tie-break; value of each named term and of the soft penalties |
| `sol[var]`, `sol.eval(expr)` | values of a block over its index; value of any expression (e.g. `V.sold` per held unit) |
| `sol.row('kr')` | labels, activity, bounds and duals (d objective / d bound) of a named group |
| `sol.binding(12)` | `[(name[label], dual, activity, lo, hi)]` by |dual| |
| `sol.soft_use()` | soft rows in use: `(kr[EUR,30y], 'over', amount, penalty)` |
| `sol.diagnostics['relaxation']` | when infeasible: the least weighted relaxation by named row (`relax=` weight per group) |
| `m.check({'buy': x, 'sell': s, 'fx': f})` | **any plan** (a rule's) against the same rows: the other blocks (cash, buffers, slacks) are completed at their most favourable values; violations by named row and amount, objective by term |

`xmandate.to_tradeplan` maps the solution to the X-OPT `TradePlan` contract (buys by pool
row, sells by `(cohort, row)` per held unit also for grouped sells, FX conversions, costs,
cash delta); diagnostics carry the binding rows, the soft rows in use and the timings.
