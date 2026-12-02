# Writing a mandate with `almopt`

`almopt` writes an investment mandate as linear algebra over **named blocks of decision
variables on labelled index sets**. A block of 10,000 purchases is one array, not 10,000
objects. Every constraint row has a name and a label, so the answer comes back in business
terms: `kr[EUR,10y]`, `issuer[74]`, `ladder[USD,b3]`.

Code: `almopt/` (the layer), `cookbook/` (eight mandates), `almopt/xmandate.py` (the X-OPT
mandate behind the TradePlan boundary). Changes from X-OPT2: `CHANGES.md`.

## 1. A first mandate in 15 lines

```python
from almopt import Model, Index, A
keys = Index('keys', attrs=dict(key=range(5), target=L), key='key',              # a keyed row set
             names=dict(key=('2y', '5y', '10y', '20y', '30y')))
bonds = Index('bond', attrs=dict(price=p, carry=c, issuer=iss, q=q, kr=KR),      # rows + attributes
              cols=dict(kr=keys))
m = Model('key rates')
buy  = m.var('buy', bonds)                                   # one variable per bond, >= 0
sell = m.var('sell', bonds, ub=A.q)                          # at most what is held
post = m.const(bonds, A.q) + buy - sell                      # position after trades
m.subject_to('budget', (A.price * (buy - sell)).sum() <= cash)
m.subject_to('kr', A.kr @ post == m.const(keys, A.target), soft=1.0, band=0.1 * L)
m.subject_to('issuer', (A.price * post).sum(by='issuer') <= 0.25 * total)
m.maximize(carry=(A.carry * post).sum())
sol = m.solve()
print(sol.report())          # status, objective by term, binding rows with shadow prices, ...
```

The full runnable version, with cash by currency and turnover, is `cookbook/keyrate.py`.

## 2. The concepts, each once

**Index: rows with attributes.** `Index(name, attrs={...})` is a small table: 1-d arrays (one
value per row) or matrices `[rows x k]` whose columns are the rows of another index
(`cols=dict(kr=keys)`). Its rows carry labels:

* without `key`, the rows are *instruments* (`bond 0`, `bond 1`, …; give `label=` for text);
* with `key='ccy'` or `key=('ccy', 'key')`, the rows are labelled by those attribute codes in
  a *keyed space* shared with every grouped sum over the same attributes;
* `names=dict(ccy=('USD', 'EUR'))` gives the codes text. Names are shown in every report and
  accepted wherever you write a label.

**A.<attribute>** is "this attribute of whatever rows it multiplies". `A.price * buy`
multiplies each bond's variable by its price. On a position stacked over held units and
candidates, `A.price` is looked up on each part's own index. Attributes combine:
`A.price - A.cost`, `abs(A.inv)`, `2 * A.q`, and form row conditions: `A.rating >= 3`,
`A.ccy == 'EUR'`, `A.sector.isin(['fin', 'ind'])`, `~A.deriv`, `(…) & (…)`.

**Variables.** `m.var(name, index, lb=0, ub=inf)` creates one variable per row. Bounds are
numbers, arrays or attributes (`ub=A.q * A.eligible`).

**Data.** `m.const(index, A.q)` gives the attribute as data over the index's rows. For data
keyed by labels, write `m.const('rating', {'AAA': 8.0, 'BBB': 3.0}, default=5.0)`; `default`
is the value of every label not listed. A missing label without a default is an error, never
a zero.

**Expressions.** `+ - * /` act row by row; numbers broadcast. `A.kr @ post` is an exposure:
for each column of the matrix attribute, the sum over rows of `kr[row, col] * post[row]`,
labelled by `cols=` (here `2y … 30y`). `e.sum()` totals all rows; `e.sum(by='issuer')` or
`by=('sector', 'rating')` groups them; rows whose code is negative are in no group.
`e.sel([...])` / `e.drop([...])` keep or remove labelled rows. `e.where(A.rating == 'BBB')`
keeps the rows where a condition holds. `e.expand(index, key='grp', weight=A.free)` spreads a
group's row onto its member rows, e.g. the share of a sell group onto the held units it
contains. `e.shift(1)` is a lag over rows in their index order (cash kept in year t−1 arrives
in year t).

**Constraints** are named groups of rows: `m.subject_to('name', lhs <= rhs)` (also `>=`, `==`)
or `m.subject_to('name', e.between(lo, hi))`. Bounds may be numbers, labelled data, or
attributes of the rows (`e.between(A.lo, A.hi)`). Options:

* `soft=penalty` lets a row be violated at that cost per unit, at most `band` (slack blocks
  `name.under` / `name.over`);
* `tier=k` makes it a goal of priority k: tier 1's violations are minimised first, then
  tier 2's, …, then the objective;
* `relax=w` is the row's weight when an infeasible mandate is explained.

A row that has no variables is checked at once: it is dropped if it holds, and is an error if
it cannot hold.

**Objective.** `m.minimize(cost=..., carry=...)` or `m.maximize(...)` takes named terms, each
a sum of one row; each term is reported separately. `m.tiebreak(buy, eps * hash)` adds a tiny
order-free perturbation that makes the optimum unique; it is left out of the reported
objective.

**The awkward forms.** Each helper below creates an epigraph variable. The compiler checks
that it is used convexly: minimised or bounded above. Maximising it, or writing
`|x| >= b`, raises `NonLinearError`.

| You want | Write |
|---|---|
| \|x − target\| ≤ band (a band) | `m.subject_to('band', abs(x - t) <= b)` |
| minimise absolute deviation | `m.minimize(dev=abs(x - t).sum())` |
| minimax (worst row, worst scenario) | `m.minimize(worst=gap.max())` or `m.subject_to('m', loss.max() <= buffer)` |
| maximin | `m.maximize(floor=e.min())` |
| convex piecewise-linear cost | `m.pwl(x, [0, 10, 30], [0, 1, 5])` (points) or `m.pwl(x, x=[1.0], slopes=[s, 3 * s])` (per-row slopes) |
| priorities among goals | `subject_to(..., tier=1)`, `tier=2`, … |
| a rule that applies to some rows | `e.where(A.rating == 'BBB') <= cap` |
| groups over several attributes | `e.sum(by=('sector', 'rating'))` |
| buys linked to sells or to a hedge | grouped sums in one space: `hedge == ratio * (A.price * buy).sum(by='pkg')` |

**Solving.** `m.solve()` returns a `Solution`:

* `sol.status`: `optimal`; `relaxed` (the mandate could not hold); `unbounded`;
  `failed:<HiGHS status>`;
* `sol.objective` and `sol.parts` (by term);
* `sol[buy]` (values per row) and `sol.eval(expr, labels=True)`;
* `sol.row('kr')`: labels, activity, bounds and duals;
* `sol.binding(12)`, `sol.soft_use()`, `sol.tiers`, `sol.relaxation`;
* `sol.report()`: all of the above as text.

`m.solve(method='round')` applies `m.discrete(buy, lot=, min_ticket=, max_names=)` by
round-and-repair. `pricing={'buy': dict(k0=300)}` is exact column pricing for large pools.

**Checking any plan.** `m.check({'buy': x, 'sell': s})` fixes the given blocks, completes the
others (cash, buffers, slacks) at their best values, and lists the rows that cannot hold, by
name and amount. This is how a rule-based plan is checked against the same mandate.

**Debugging.** `m.show('kr')` prints a group's rows: labels, the largest coefficients by named
column, and the bounds. `m.show()` prints the whole model. `m.to_lp()` writes the model in
CPLEX LP format, readable by any solver (`highspy.Highs().readModel`), like PuLP's `.lp`
file. `m.notes` lists the rows dropped because they had no variables.

**Repeated decisions** (inner loops). `Session(build, mode='warm')` calls `build(data) ->
Model` on every call's new data and keeps what does not depend on data: the matrix pattern,
the HiGHS instance, the basis, and the active columns of pricing. Nothing data-dependent is
cached, so no input can go stale. `changing={'held.q', ...}` optionally asserts which inputs
may change. `xmandate.Decider(mandate, mode='warm')` is the same behind the TradePlan
boundary. Modes, timings and what each reproduces: `REPORT.md` §B.

**Exact or fast** is an explicit setting: `Decider(mandate, reproducibility='exact')` solves
every decision cold, bit-equal to the one-shot `decide`. `reproducibility='fast'` uses the
parametric path when `declare=` is given, otherwise update in place. Fast plans equal the cold
plan to about 1e-8, and repeat bit for bit for the same sequence. They are not bit-equal to
cold because a different starting basis and pivot path reach the same optimum with different
rounding; where the optimum is not unique within the tie-break, they may reach another optimal
vertex.

**The parametric path** (`ParamSession(build, declare)`, or `Decider(mode='param',
declare=...)`) compiles the model once and then only updates numbers.

```python
d = xmandate.Decider(mandate, reproducibility='fast', declare=xmandate.DECLARE_TRIALS)
# DECLARE_TRIALS = {'held': ('q', 'free', 'absq'), 'ccys': ('cash0',), '': ('base',)}
```

* `declare` names the inputs that may change: attributes of the data's indexes
  (`'held': (...)`) and numeric fields of the data object (`'': ('base',)`).
* **Recording.** On the first call the model is built in recording mode, and each declared
  input carries its sparse Jacobian through the algebra. Later calls write
  `LP0 + J (θ − θ0)` into HiGHS and re-solve from the previous basis.
* **Guards against stale data:**
  * the recording is compared with a full build;
  * every call compares the structure and every *undeclared* input with the recording;
  * reading a declared attribute directly (`D.held['q']`) returns the tracked value, never a
    frozen copy;
  * `check_every=N` rebuilds in full and compares (a debug setting).
* **When it cannot apply.** A structure or undeclared change is solved cold, and the model is
  recorded again once the new structure repeats; `strict=True` raises instead. A product of
  two declared inputs is not linear: `NonLinearError` names it, and the session then rebuilds
  every call.
* **Cost.** Recording costs a few cold solves, so the path pays after about 15 updates.

**Which decisions use the optimiser** (`almopt.policy`):

```python
loop = InnerLoop(mandate, FIRST_OF_TRIAL, reproducibility='fast')   # or OPTIMISER, RULE
plan = loop.decide(state, cands, liab, mkt, trial=t, k=k)           # always a TradePlan
```

The policy is a predicate `(trial, k, as_of) -> bool`; any other works, e.g.
`lambda t, k, a: a % 60 == 0`.

## 3. Labels are matched, never positions

Two decisions shape the whole surface.

1. **Rows are matched by label.** Two expressions with variables combine as sparse vectors: a
   label missing on one side counts as zero. Issuers held but not offered still appear in
   `(A.inv * post).sum(by='issuer')`.
2. **Data must cover every row it meets.** Data that lacks a label of the expression raises
   `LabelError` and names the label. Two data vectors must carry the same labels. A *plain
   array* (no labels) is accepted only by an expression whose rows are an index in its own
   order. A grouped sum's rows depend on the data, so it needs labelled data: `m.const`, a
   dict, or an attribute of the rows.

**Why not strict labels everywhere?** Requiring identical label sets for every `+` would force
`.reindex` on every grouped sum, because which issuers appear depends on the decision.
Matching variables by label is the mathematics (a sum over issuers). The silent failure seen
in linopy and PuLP is a *data* value applied to the wrong row, or a missing limit read as
zero. Rule 2 closes exactly that.

**Why not explicit alignment operators?** The two legitimate cases already have one way each:
`.sel([...])` restricts to labels, and `default=` writes a value for every other label. Two
more rules:

* instrument row sets stack (held + candidates is one position), but keyed spaces never do:
  `by='issuer'` + `by='sector'` is an error;
* one code means one name: two indexes that name currency 0 differently raise.

Error messages name the expression, label or row:

| Mistake | Message (abridged) |
|---|---|
| wrong label | `'GBP' is not a label of 'ccy'; labels are ['USD', 'EUR']` |
| data lacks a label | `data in space 'ccy' has no value for ['EUR'], which the expression has; give a value for every label or select the rows first` |
| plain array on grouped rows | `a plain array cannot be matched to the rows of space 'ccy' (their set and order depend on the data); use labelled data` |
| mismatched length | `adding an array: array of shape (3,) for 12 rows of index 'bond'` |
| attribute missing on one part | `A.price: index 'held' has no attribute 'price' (it has [...]); every part of the expression needs it` |
| two keyed spaces | `cannot add expressions over different label spaces ['issuer', 'sector']` |
| non-linear | `product of two expressions with variables is not linear` |
| non-convex helper | `abs 'abs1' appears in c where it would have to be pushed up; \|x\| >= b, max(x) >= b or == need integers` |
| a target nothing can meet | `constraint 'kr': rows ['JPY,30y'] have no variables and cannot hold` |
| stacked constraint | `constraint 'x' needs an expression over one row set; this one stacks ['cand', 'held'] -- sum or group it first` |
| `a <= x <= b` | `a constraint is not a truth value: a <= x <= b is not supported, write x.between(a, b)` |
| unbounded | `status='unbounded'`, `sol.diagnostics['unbounded'] = ['buy[17]', ...]` and a line in `report()` |
| infeasible | `status='relaxed'`, `sol.relaxation = [('need', 'lower', 91.0), ...]`: the smallest weighted relaxation, by row |

## 4. Reference

| Name | What it is |
|---|---|
| `Index(name, n=None, attrs=, key=, cols=, names=, label=, id=)` | labelled rows with attributes; `id=` stable identity across decisions (only for carrying a basis) |
| `A.x`, `A.x + A.y`, `abs(A.x)`, `A.x >= 3`, `A.x == 'EUR'`, `A.x.isin([...])`, `& \| ~` | attribute of the rows / row condition |
| `m = Model(name)` | the mandate under construction |
| `m.var(name, index, lb=0, ub=inf)` | a block of variables |
| `m.const(index, values or A.x)`, `m.const(space, {label: v}, default=)` | data in the algebra |
| `+ - * /`, `A.X @ e`, `array @ e` | row-wise algebra; exposure |
| `e.sum()`, `e.sum(by='a' \| ('a','b') \| {'space': 'attr'})` | total; grouped sums |
| `e.sel(labels)`, `e.drop(labels)`, `e.where(cond)` | select rows |
| `e.expand(index, key=, weight=)`, `e.shift(k)` | lift a group onto member rows; lag |
| `abs(e)`, `e.max()`, `e.min()`, `m.maximum(*es)`, `m.pwl(e, ...)` | convex helpers (epigraphs) |
| `lhs <= rhs`, `>=`, `==`, `e.between(lo, hi)` | constraints |
| `m.subject_to(name, con, soft=, band=, tier=, relax=)` | a named row group |
| `m.minimize(**terms)`, `m.maximize(**terms)`, `m.tiebreak(var, w)` | objective |
| `m.discrete(var, lot=, min_ticket=, max_names=, weight=)` | integrality by round-and-repair |
| `m.solve(method=, pricing=, options=)` → `Solution` | `status ok objective parts [var] eval row binding soft_use tiers relaxation report()` |
| `m.check(plan)` → `Check` | `ok violations by_group() objective parts` |
| `m.show(name)`, `m.to_lp()`, `m.notes` | text of the model |
| `Session(build, mode=, carry=)`, `.solve(data, pricing=, changing=, expect=)` | repeated decisions |
| `ParamSession(build, declare, check_every=, strict=)`; `Decider(mandate, reproducibility='exact' \| 'fast', mode=, declare=)` | parametric path; exact or fast |
| `InnerLoop(mandate, use_optimiser, ...)`, `OPTIMISER`, `RULE`, `FIRST_OF_TRIAL` | which decisions use the optimiser |
| `MandateError`, `LabelError`, `ShapeError`, `NonLinearError`, `StructureChanged` | errors |

The eight cookbook mandates use 22 of these names. All 30 rows of the table cover them plus
the X-OPT mandate and inner loops. X-OPT2's surface had about 36 names and covered fewer
forms (no abs, max, piecewise, tiers, where, between, shift or text dump).

## 5. Mandate as data plus Cells (modelx)

`cookbook/modelx_mandate.py`. The mandate's numbers are Cells of a Space (`turnover_max()`,
`issuer_cap()`, …). Its constraint blocks are small functions `f(m, D, P, V)`, listed by the
Cell `blocks()`. A user overrides a number or a block by redefining one Cell; the mandate is
never copied:

```python
s = build(D)                                         # Space 'Mandate'; D the decision's data
s.turnover_max.formula = lambda: 0.2                 # a number
s.blocks.formula = lambda: base_blocks() + (('eur cap', eur_cap),)   # a block added
s.solution().report()                                # modelx recomputes what depends on it
s.mandate().check({'buy': rule_buy, 'sell': rule_sell})   # a rule's plan, same named rows
```

In the ALM model this Space is `Strategy`. `D` comes from the Portfolio Cells at each decision
date. The X-OPT mandate (`xmandate.Mandate`) follows the same pattern as plain data:
`Mandate(params, variables, rules=((name, fn), ...), objective)`, with
`.with_rule(name, fn)`, `.without(name)` and `.with_params(**kw)`.

## 6. Cookbook (`cookbook/`, tests in `tests/test_cookbook.py`)

| # | Mandate | Forms it shows | Checked against |
|---|---|---|---|
| i | `keyrate.py`: key-rate matching with limits, buys and sells, cash by currency | soft band, matrix attribute `@`, grouped caps | dense LP by hand (linprog); PuLP |
| ii | `cashflow.py`: cash-flow matching over a five-year ladder, carry objective | `shift` (cash carried with interest) | dense LP |
| iii | `funding.py`: minimum-cost funding of a shortfall with market impact | per-row convex `pwl` | greedy (fractional knapsack): closed form |
| iv | `saa.py`: tracking a strategic allocation with bands and turnover penalty | `abs(...) <= band`, `abs(...).sum()` | minimum turnover, closed form |
| v | `credit.py`: rating buckets, issuer caps (govts exempt), sector x rating cells, BBB name cap, minimum average rating | `where`, `sum(by=(...,...))`, ratio constraint written linearly | dense LP |
| vi | `multiccy.py`: EUR bonds bought only with their FX hedge, book hedge ratio 90-100%, FX conversion | package link through a grouped sum, two-sided ratio | dense LP |
| vii | `overlay.py`: swap notionals from a key-rate gap, margin under four combined stresses within a buffer | free variables, `abs(...).sum()`, `max(...) <= buffer` | dense LP with explicit abs and minimax |
| viii | `disposal.py`: sell to meet a cash need within duration limits, only eligible holdings | goal tiers, eligibility as a bound | dense LP; a need beyond the eligible book shows tier 1 binding by the right amount |

## 7. Side by side with PuLP (three constraints of mandate i)

PuLP version: `tests/test_pulp_side.py`. Both versions reach the same optimum.

**Key-rate match, soft inside a band.**
```python
# almopt
m.subject_to('kr', A.kr @ post == m.const(keys, A.target), soft=1.0, band=A.band)
# PuLP: one row per key; slacks written out; names by hand
for j in K:
    prob += lpSum(b.kr[i, j] * post[i] for i in range(n)) + under[j] - over[j] == L[j], f'kr[{j}]'
```

**Issuer caps.**
```python
# almopt
m.subject_to('issuer', (A.price * post).sum(by='issuer') <= 0.25 * total)
# PuLP: the grouping is a Python loop over issuers and rows
for k in np.unique(b.issuer):
    prob += lpSum(b.price[i] * post[i] for i in range(n) if b.issuer[i] == k) <= 0.25 * total, f'issuer[{k}]'
```

**Turnover.**
```python
# almopt
m.subject_to('turnover', (A.price * (buy + sell)).sum() <= 0.5 * total)
# PuLP
prob += lpSum(b.price[i] * (buy[i] + sell[i]) for i in range(n)) <= 0.5 * total, 'turnover'
```

PuLP needs about 11 names plus Python loops; almopt replaces the loops with `A.`, `@` and
`sum(by=)`. The cost of that brevity is learning labelled spaces (§3). In exchange, almopt is
roughly 60× faster to build at 10,000 candidates (X-OPT2), reports duals and soft use by label,
and explains infeasibility.
