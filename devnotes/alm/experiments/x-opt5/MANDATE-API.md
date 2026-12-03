# Writing a mandate with `almopt.pulp`

`almopt.pulp` is PuLP's modelling vocabulary, in **PuLP 4's spelling**, on almopt's engine.
Where a PuLP model says `import pulp` / `from pulp import *`, an almopt mandate says
`from almopt.pulp import *`; names, argument names and meanings are PuLP 4.3.1's (each
checked against the installed package, and preferring the form PuLP 4's own test suite uses).
Underneath, a dict of 10,000 variables is one block of columns, constraints are named families
of rows, and the solve, duals, warm sessions, column pricing, infeasibility explanation and
round-and-repair are the engine of X-OPT4, unchanged.

Code: `almopt/pulp.py` (the surface), `almopt/` (the engine), `cookbook/` (eight mandates),
`almopt/xmandate.py` (the standard mandate behind the TradePlan boundary). Measurements:
`REPORT.md`. The engine's own classes (`almopt.model.Model`, the `almopt.expr.A` placeholder)
are internal: not exported, not part of this surface.

## 1. One mandate, side by side

The key-rate mandate of the cookbook: buy candidates, sell holdings, keep the trade
self-financing in each currency, match the liabilities' key-rate DV01s within a band at a
penalty, cap issuers and turnover, maximise carry. **Left: real PuLP 4.3.1**, as a PuLP user
writes it (`tests/compat/models.py::keyrate4`; it runs unchanged on `almopt.pulp` too -- the
module is the only switch). **Right: the fast form in `almopt.pulp`** (`cookbook/keyrate.py`).
Both reach the same optimum with the same issuer duals (`tests/test_pulp_compat.py`).

| PuLP 4 (also runs on `almopt.pulp`) | `almopt.pulp`, fast form |
|---|---|
| `import pulp as pl` | `from almopt.pulp import *` |
| *(data: arrays `price`, `ccy`, `kr`, ... and `range(n)`)* | `bonds = Table('bond', columns=dict(price=..., ccy=..., kr=..., q=...), cols=dict(kr=keys), names=NAMES)` |
| `prob = pl.LpProblem('key_rates', pl.LpMaximize)` | `prob = LpProblem('key rates', LpMaximize)` |
| `buy = prob.add_variable_dicts('buy', range(n), lowBound=0)` | `buy = prob.add_variable_dicts('buy', bonds, lowBound=0)` |
| `sell = prob.add_variable_dicts('sell', range(n), lowBound=0)`<br>`for i in range(n): sell[i].upBound = q[i]` | `sell = prob.add_variable_dicts('sell', bonds, lowBound=0, upBound=bonds.q)` |
| `cash = prob.add_variable_dicts('cash', range(2), lowBound=0)` | `cash = prob.add_variable_dicts('cash', ccys, lowBound=0)` |
| `post = [q[i] + buy[i] - sell[i] for i in range(n)]` | `post = bonds.q + buy - sell` |
| `for c in range(2):`<br>`  rows = [i for i in range(n) if ccy[i] == c]`<br>`  prob += cash[c] == cash0[c] - pl.lpSum((price[i] + cost[i]) * buy[i] for i in rows) + pl.lpSum((price[i] - cost[i]) * sell[i] for i in rows), f'cash_{c}'` | `prob += cash == ccys.cash0 - lpDot(bonds.price + bonds.cost, buy, by=bonds.ccy) + lpDot(bonds.price - bonds.cost, sell, by=bonds.ccy), 'cash'` |
| `under = prob.add_variable_dicts('under', K, lowBound=0)`; `over`; bounds by loop<br>`for j in K:`<br>`  prob += pl.lpSum(kr[i, j] * post[i] for i in range(n)) + under[j] - over[j] == target[j], f'kr_{j}'` | `prob.addConstraint(lpDot(bonds.kr, post) == keys.target, 'kr', penalty=1.0, band=keys.band)` |
| `for k in issuers:`<br>`  prob += pl.lpSum(price[i] * post[i] for i in range(n) if issuer[i] == k) <= cap, f'issuer_{k}'` | `prob += lpDot(bonds.price, post, by=bonds.issuer) <= cap, 'issuer'` |
| `prob += pl.lpSum(price[i] * (buy[i] + sell[i]) for i in range(n)) <= 0.5 * total, 'turnover'` | `prob += lpDot(bonds.price, buy + sell) <= 0.5 * total, 'turnover'` |
| `prob += pl.lpDot(carry, post) - pl.lpSum(under.values()) - pl.lpSum(over.values()), 'carry'` | `prob += lpDot(bonds.carry, post), 'carry'` |
| `stats = prob.solve(pl.HiGHS(msg=False))` | `stats = prob.solve()` |
| `stats.status == pl.LpSolveStatus.Optimal`, `prob.objective.value()` | the same |
| `buy[3].value()`, `prob.get_constraint_by_name('turnover').pi`, `.slack`, `prob.constraints()` | the same; `value(buy)` (an array), `prob.get_constraint_by_name('issuer').pi` (one dual per issuer), `prob.get_constraint_by_name('issuer')['74'].pi` |

The two columns are the same text wherever performance allows: problem, variables, `+=`,
names, objective, solve, status, values, duals. Every difference is one of these, with its
reason and its measured cost (median ms, 10,000 candidates, the literal text on `almopt.pulp`
→ the fast form; §3 for each construct, `REPORT.md` §B for whole mandates):

| # | PuLP writes | `almopt.pulp` writes | Why | Measured |
|---|---|---|---|---|
| D1 | data as lists and dicts keyed like the variables | data as a `Table`: its columns are arrays (`bonds.price`, `bonds['price']`) that know their rows | one array per column instead of one Python number per key; a column is matched to an expression by label | a column object costs 0.5 µs; columns are NumPy arrays (all NumPy arithmetic works) |
| D2 | `prob.add_variable_dicts('buy', range(n))` | `prob.add_variable_dicts('buy', bonds)`: the Table in place of the list | the dict is one block of columns underneath, indexable by key as PuLP's (`buy[17]`) | both forms are one block here; PuLP 4.3.1 creates 10,000 objects |
| D3 | `for i: x[i].upBound = q[i]` | `upBound=bonds.q` (also an array or a dict) | one array, no loop | 9.8 → 0.5 ms |
| D4 | `pl.lpSum(price[i] * x[i] for i in I)` | `lpDot(bonds.price, x)` or `lpSum(bonds.price * x)` | `lpSum` and `lpDot` take a whole dict and a column | 23.2 → 1.1 ms |
| D5 | a loop over groups with one `prob +=` per group | `lpDot(..., by=bonds.issuer) <= cap, 'issuer'`: one statement, one named row per issuer (`issuer[74]`) | the grouping is one sort, not a Python pass over all rows per group | 29.7 → 1.2 ms (200 issuers) |
| D6 | one row per key rate, `pl.lpSum(kr[i, j] * x[i] ...)` | `lpDot(bonds.kr, x)`: a matrix column gives one row per key (`kr[EUR,10y]`) | one sparse product | 85.6 → 1.8 ms (5 keys) |
| D7 | a dict comparison is an error; rows are added one by one | `prob += e <= cap, 'name'` with `e` a dict of expressions adds the family `name[label]` | named families: duals and reports by business label; one `prob +=` per row is **slower here than in real PuLP** (§3) | 156.6 → 0.8 ms (10,000 rows) |
| D8 | elastic: `c.makeElasticSubProblem(...)` + `prob.extend(...)`, or slack variables written by hand | `prob.addConstraint(c, name, penalty=, band=)` | a soft row with a *limit* on the violation (the band) has no PuLP word | none (the same LP) |
| D9 | `post = [q[i] + buy[i] - sell[i] ...]`, filters inside comprehensions, `sell[grp[u]]` | `bonds.q + buy - sell`; `value[bonds.rating == 'BBB']`; `sell[held.grp]` (one sell variable per group, read by every held unit) | dict arithmetic, masks and gathers are array operations | part of every row above; whole standard mandate 290 → 4.5 ms |
| D10 | several objective parts summed into one expression | `prob.setObjective(cost=..., carry=...)` (one expression with `prob +=` also works) | each part is reported separately; `prob.objective.value()` is their sum | none |
| D11 | an infeasible problem: `LpSolveStatus.Infeasible`, values undefined | `LpSolveStatus.Infeasible`, and the variables hold the smallest weighted relaxation, which `prob.solution.relaxation` names row by row (the TradePlan's status stays `relaxed`) | an infeasible mandate is explained by business row, not just refused | none |

Everything else in the right column is literal PuLP 4.

## 2. What is PuLP 4, unchanged

| PuLP 4.3.1 | Notes on `almopt.pulp` |
|---|---|
| `LpProblem(name, LpMinimize \| LpMaximize)` | |
| `prob.add_variable(name, lowBound=None, upBound=None, cat=LpContinuous)` | free by default, as PuLP |
| `prob.add_variable_dicts(name, indices, lowBound, upBound, cat)`, `prob.add_variable_dict`, `prob.add_variable_matrix` | `indices`: a list of keys, a tuple of key lists (nested `x[i][j]`; flat tuple keys for `add_variable_dict`; nested lists for `add_variable_matrix`), or a `Table` (D2) |
| `prob += expression[, name]` (objective), `prob += constraint, name`, `prob.addConstraint(c, name)`, `prob.add(c, name)`, `prob.setObjective(e)` | PuLP 4's tests use `+=`; `addConstraint` takes the extensions' keywords (§4); a comparison of dicts adds a family (D7) |
| `lpSum(iterable or dict)`, `lpDot(v1, v2)` | also whole dicts and columns, `by=` (D4-D6) |
| `LpAffineExpression`, `LpConstraint`, `x <= y`, `x == y`, `LpConstraintLE/GE/EQ` | |
| `stats = prob.solve([solver])`, `stats.status`, `stats.objective`, `LpSolveStatus.Optimal/Infeasible/Unbounded/...` | the solver is always HiGHS (highspy); a solver object's `timeLimit` and HiGHS options are used, `msg` is ignored |
| `prob.objective.value()`, `x.value()`, `x.varValue`, `x.dj`, `c.pi`, `c.slack`, `c.value()`, `value(e)` | `value(dict)` gives an array; a family's `pi`/`slack` are arrays (§4) |
| `prob.variables()`, `prob.variablesDict()`, `prob.constraints()`, `prob.get_constraint_by_name(name)`, `prob.numVariables()`, `prob.numConstraints()`, `prob.isMIP()` | `variables()` in column order (PuLP 4: id order) |
| `prob.writeLP(file)`, `prob.writeMPS(file)` | both read back by HiGHS (tested) |
| `cat='Integer' \| 'Binary'` | integrality is passed to HiGHS (a MIP: no duals) |
| `HiGHS`, `listSolvers`, `getSolver` | accepted; all solve with HiGHS |

**Signs.** `pi` is the change of the objective per unit of right-hand side, in the problem's
own sense; `slack` is the distance to the bound, positive when the row holds. Both as PuLP 4
with HiGHS (tested against it).

**The classic spelling** (PuLP 2.x/3.x) keeps working, unchanged, and stays covered by the
compatibility tests against real PuLP 3.3 (§6): variables made without a problem and adopted
when an expression using them is added, `LpStatus[prob.status]`, `prob.constraints` as a dict,
elastic sub-problems. Each classic name and its PuLP 4 form:

| Classic (PuLP 2.x / 3.x) | PuLP 4 (used in this guide, the mandates and the cookbook) |
|---|---|
| `LpVariable(name, low, up, cat)` | `prob.add_variable(name, lowBound, upBound, cat)` |
| `LpVariable.dicts(name, indices, ...)`, `.dict`, `.matrix` | `prob.add_variable_dicts(...)`, `prob.add_variable_dict(...)`, `prob.add_variable_matrix(...)` |
| `status = prob.solve()`; `LpStatus[prob.status]` | `stats = prob.solve()`; `stats.status`, `LpSolveStatus.Optimal` |
| `value(prob.objective)` | `prob.objective.value()` (or `stats.objective`) |
| `prob.constraints['name']`, `prob.constraints.items()` | `prob.get_constraint_by_name('name')`, `prob.constraints()` |
| `c.makeElasticSubProblem(...)`, `prob.extend(sub)` | (not in PuLP 4) `prob.addConstraint(c, name, penalty=, band=)` |

## 3. The fast forms, construct by construct

The literal idiom works here (it is the same text as in PuLP) but costs what Python loops
cost. Each fast form below is one engine operation; the table gives the measurement that
justifies it (`bench/bench_constructs.py`, 10,000 candidates and 200 issuers, median ms, from
nothing to an assembled model; `REPORT.md` §B3):

| Construct (10,000 candidates) | literal text on real PuLP 4.3.1 | the same literal text on `almopt.pulp` | fast form on `almopt.pulp` | Fast form |
|---|---:|---:|---:|---|
| a weighted sum, `pl.lpSum(p[i] * x[i] for i in I)` | 25.7 | 23.2 | 1.10 | `lpDot(c.price, x)` |
| 200 issuer caps, one `prob +=` per issuer | 28.7 | 29.7 | 1.19 | `lpDot(c.price, x, by=c.issuer) <= cap, 'issuer'` |
| 5 key-rate rows, `pl.lpSum(kr[i, j] * x[i] ...)` per key | 100.2 | 85.6 | 1.79 | `lpDot(c.kr, x) == t` |
| one row per candidate, `prob +=` in a loop (10,000 rows) | 53.9 | **156.6** | 0.76 | `prob += x + y <= c.cap, 'cap'` |
| per-variable bounds, `x[i].upBound = q[i]` | 8.5 | 9.8 | 0.47 | `prob.add_variable_dicts(..., upBound=c.q)` |
| reading values, `[x[i].value() for i in I]` | -- | 1.9 | 0.01 | `value(x)` (an array) |

The literal text runs here at about PuLP 4's speed, **except one `prob +=` per row, which is
slower here than in real PuLP** (156.6 ms against 53.9 ms on PuLP 4.3.1 at 10,000 rows in this run, 224.8 ms against 60.0 ms in the orchestrator's re-run): each scalar row is a named group of its own.
Write a family instead: `prob += x + y <= c.cap, 'cap'` is one statement for all rows. Real
PuLP's column excludes its hand-off to HiGHS (done inside `solve`); `almopt`'s includes the
assembled matrix.

A whole mandate written element by element costs the same order: the standard X-OPT mandate
in literal PuLP text (`bench/pulp_standard.py`) builds in ~290 ms here, ~323 ms on real PuLP 4.3.1 and ~517 ms on PuLP 3.3 at 5,000 held / 1,000 candidates, against 4.5 ms in the fast form (`REPORT.md` §B1).

**Data columns** (D1). `Table(name, columns={...}, key=, cols=, names=, label=)` is a table of
rows. `bonds.price` and `bonds['price']` are its columns: NumPy arrays that also know their
rows (`almopt.Column`); `bonds.columns` is the dict of them. Arithmetic between columns of
one table keeps the label (`bonds.price - bonds.cost`); indexing, slicing and reductions give
plain arrays. `bonds.rating == 'BBB'` compares with the column's names;
`bonds.sector.isin([...])`. `cols=dict(kr=keys)`: the columns of the matrix column `kr` are
the rows of `keys`. A column whose name is a method of `Table` (`name`, `key`, `codes`, `n`,
`columns`, ...) is read with `bonds['key']`. `held | cand` is the union of two instrument
tables (a position over held units and candidates); `units.inv` is the column of every part.

**Dicts of expressions.** `buy - sell`, `bonds.q + buy`, `2 * x`, `x / 3` act row by row;
numbers and scalar expressions broadcast. `e[key]` is one row as a PuLP expression;
`e[mask]` keeps the rows where a boolean column holds; `e[['EUR', 'USD']]` (or `e.sel`) and
`e.drop([...])` select by label; `e[held.grp]` gives, for each row of `held`, the row of `e`
labelled by its `grp` (the share of a sell group spread onto the units it contains);
`e.shift(1)` is a lag over rows in their own order; `e.between(lo, hi)` a ranged row.

**Sums.** `lpSum(e)` totals; `lpSum(e, by=bonds.issuer)` and `by=(bonds.sector, bonds.rating)`
group (a negative code is in no group); `by={'ccy': fx['from']}` groups by one column into
the label space of another name. `lpDot(column, e[, by=])` = `lpSum(column * e[, by=])`;
with a matrix column `lpDot(bonds.kr, post)` is one row per key.

**Data in comparisons.** The right-hand side, `band=` and `penalty=` take numbers, columns,
arrays in the rows' own order, or dicts by label. A `dict` must give a value for every row;
a `collections.defaultdict` gives its default to every label it does not list
(`defaultdict(lambda: 0.03 * total, {'BBB': 0.25 * total})`).

## 4. What PuLP has no word for

As keyword arguments or methods in PuLP's style, as few as possible:

| Need | Write |
|---|---|
| a soft row: violation allowed at a cost per unit, at most `band` | `prob.addConstraint(c, name, penalty=p, band=b)` |
| goals by priority (tier 1 minimised first, then tier 2, then the objective) | `prob.addConstraint(c, name, tier=k)` |
| weight of a row when an infeasible mandate is explained | `prob.addConstraint(c, name, relax=w)` |
| objective parts reported separately | `prob.setObjective(cost=..., carry=...)` |
| an order-free perturbation making the optimum unique (not reported) | `prob.tieBreak(buy, weights)` |
| \|x\|, the largest row, the smallest row, row-by-row maximum, convex piecewise-linear | `abs(e)`, `e.max()`, `e.min()`, `lpMax(e1, e2)`, `lpPiecewise(e, x, y)` or `lpPiecewise(e, [bp], slopes=[...])` (convexity is checked; a maximised `abs` raises `NonLinearError`) |
| lots, minimum tickets, at most K names (round-and-repair) | `prob.discrete(buy, lot=, minTicket=, maxNames=, weight=)`, then `prob.solve(method='round')` |
| exact column pricing for large pools | `prob.solve(pricing={'buy': dict(k0=300)})` |
| HiGHS options | `prob.solve(options={...})` or a solver object's parameters |
| a plan checked against the same named rows | `prob.check({'buy': x, 'sell': s})` |
| the answer by business label | `prob.solution`: `.report()`, `.binding()`, `.soft_use()`, `.row(name)`, `.tiers`, `.relaxation`, `.parts`, `.eval(e, labels=True)` |
| a family's duals | `prob.get_constraint_by_name('issuer').pi` (array), `.labels`, `['74'].pi` |
| the model as text | `prob.show(name)`, `prob.writeLP(file)` |
| repeated decisions (inner loops) | `Session(build)`, `xmandate.Decider(mandate, reproducibility='exact' \| 'fast')`, `policy.InnerLoop` (§7) |

## 5. Labels are matched, never positions

1. **Rows are matched by label.** Two dicts of expressions combine as sparse vectors: a label
   missing on one side counts as zero (a sum by issuer over held units and candidates). A
   grouped sum of data has the same rule (a group with no rows sums to zero).
2. **Data must cover every row it meets.** A column, a dict or labelled data that lacks a
   label of the expression raises `LabelError` naming it; `defaultdict` states a default.
3. A **plain array** is accepted only where the rows are a Table in its own order (PuLP's
   positional lists); a grouped sum's rows depend on the data, so they need labelled data.
4. Held units and candidates stack (`held | cand`); grouped spaces never stack.

`lpDot(dict1, dict2)` in PuLP zips the dicts' keys; here dicts of data are matched by key.

## 6. Compatibility with real PuLP (tested)

`tests/compat/models.py` holds ten mandates written once in PuLP's classic text (PuLP's own
Whiskas blend and beer distribution, the key-rate, cash-flow and credit mandates element by
element, integer and binary variables, an elastic constraint, infeasible, unbounded, free
variables and equalities) and three in PuLP 4's spelling (the Whiskas blend, a transport
problem, the key-rate mandate of §1). `tests/test_pulp_compat.py` runs the classic ones with
real PuLP 3.3.0 (HiGHS and CBC, in its own interpreter) and the PuLP 4 ones with real PuLP
4.3.1, and all with `almopt.pulp` from the same source: same status and objective; same
variable values where the optimum is unique; same `pi` and `slack` where they are unique. The
cookbook's fast forms reach the optimum real PuLP finds for the literal text.

Not provided: column-wise modelling, `FractionElasticSubProblem`, `sequentialSolve` (use
`tier=`), `prob.copy/deepcopy`, `toDict/fromDict/toJson/fromJson/fromMPS`, `makeDict`,
`splitDict`, `allcombinations`, solver choice (always HiGHS), SOS constraints.

## 7. Repeated decisions

Unchanged from X-OPT4. `Session(build, mode='cold' | 'reuse' | 'warm')` calls
`build(data) -> LpProblem` on each call's data and keeps only structure (matrix pattern,
HiGHS instance, basis, pricing columns); after each call `value()`, `pi` and the status of
that call's problem are set as after `prob.solve()`.
`xmandate.Decider(mandate, reproducibility='exact' | 'fast', pricing=k0)` is the same behind
the TradePlan boundary; `policy.InnerLoop(mandate, OPTIMISER | RULE | FIRST_OF_TRIAL)` chooses
the optimiser or the selling rule per decision. Plans: exact is bit-equal to the one-shot
`decide`; fast equals it to about 1e-8.

## 8. The standard mandate (`almopt/xmandate.py`)

`Mandate(params, variables, rules, objective)`: `variables(prob, D, p)` makes the variables
and the post-trade position; each rule `f(prob, D, p, V)` adds named rows; `D` holds the
tables `cand`, `held`, `units = held | cand`, `sells`, `ccys`, `krk`, `lad`, `fxp`. Excerpt:

```python
V.buy  = prob.add_variable_dicts('buy', D.cand, lowBound=0)
V.sell = prob.add_variable_dicts('sell', D.sells, lowBound=0, upBound=1)   # share of each group
V.sold = held.free * V.sell[held.grp]                                      # units sold per held unit
V.post = held.q - held.sgn * V.sold + V.buy                                # over held | cand
prob.addConstraint(lpDot(D.units.kr, V.post) == D.krk.target, 'kr',
                   penalty=p.kr_penalty, band=D.krk.band)
e = lpDot(D.units.inv, V.post, by=D.units[lim.attr]).drop(lim.exempt)     # a limit by issuer, ...
prob.addConstraint(e.between(lo, hi), f'limit.{lim.name}')                # lo, hi: defaultdicts
prob.setObjective(cost=p.cost_weight * (lpDot(D.units.cost, V.traded) + lpDot(D.fxp.cost, V.fx)),
                  carry=-p.carry_weight * lpDot(D.units.carry, V.post))
```

It builds the same LP as X-OPT4's surface, array for array, and the plans are bit-equal
(`tests/test_bitequal_xopt4.py`).

## 9. Cookbook (`cookbook/`, tests in `tests/test_cookbook.py`)

| # | Mandate | Forms it shows | Checked against |
|---|---|---|---|
| i | `keyrate.py` | soft band (`penalty=`, `band=`), matrix column `lpDot`, `by=` caps | dense LP; real PuLP 3.3 and 4.3.1 (literal text) |
| ii | `cashflow.py` | `shift`, one variable of a dict in the objective | dense LP; real PuLP |
| iii | `funding.py` | `lpPiecewise` with per-bond slopes | greedy closed form |
| iv | `saa.py` | `abs(...) <= band`, `lpSum(abs(...))` | closed form |
| v | `credit.py` | masks (`value[bonds.rating == 'BBB']`), `by=(sector, rating)`, a ratio written linearly | dense LP; real PuLP |
| vi | `multiccy.py` | a package link through `by=bonds.pkg`, `prob.add_variable` | dense LP |
| vii | `overlay.py` | free variables, `abs`, `.max() <= buffer` | dense LP |
| viii | `disposal.py` | `tier=`, eligibility as an upper-bound column | dense LP and tier closed form |

`cookbook/modelx_mandate.py`: the same mandate as data plus Cells (modelx), each rule a
function `f(prob, D, P, V)` listed by the Cell `blocks()`; overriding a number or adding a
rule is one formula.
