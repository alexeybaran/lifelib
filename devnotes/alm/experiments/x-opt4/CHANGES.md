# API changes from X-OPT2's `almopt`

The integration boundary is unchanged:

* `xmandate.decide(mandate, state, cands, liab, mkt, *, method, pricing, options, timings,
  time_limit, keep, warm)` still returns a `TradePlan`, with the same fields, units and signs;
* `plan.diagnostics` still carries `binding` (name, dual, activity, lo, hi), `soft`,
  `n_binding`, `rows`, `cols`, `nnz` and `timings`;
* `Mandate`, `Params`, `default_mandate`, `with_rule`, `without`, `with_params`,
  `decision_data`, `to_tradeplan`, `plan_digest`, `rules.decide` and `rules.check` keep their
  signatures.

What a caller of the boundary sees differ:

* **sell-group column order** (§C);
* **the new default `Params.tiebreak_sells=True`**: plans equal X-OPT2's to 1e-9, not bit for
  bit (§C).

Code that imports layer internals must follow the moves in §A.

## A. Module layout (imports)

| Before (X-OPT2) | After (X-OPT4) | Why |
|---|---|---|
| `almopt.expr`: Index, Attr, Term, Part, Expr, Model (841 lines) | `index.py` (Index, labels), `expr.py` (Attr, Term, Part, Expr, Constraint), `model.py` (Model, ConGroup, helpers), `errors.py` | one concern per file; the largest functions split (§E) |
| `almopt.lp`: compile, HiGHS, pricing, Solution, relaxation, checker (630 lines) | `lp.py` (compile, HiGHS), `solve.py` (Solution, solve, tiers, relaxation, Check), `pricing.py`, `text.py` (show, to_lp, report), `session.py` | same |
| `from almopt.expr import Model, Index, A, INF` | `from almopt import Model, Index, A, INF` (the package root, as documented before) | Model moved |
| `from almopt.lp import Solution, Check, relax, check_plan` | `from almopt.solve import ...` (`Solution`, `Check` also from `almopt`) | moved |
| `lp.A` (scipy CSC) | `lp.A_indptr, lp.A_indices, lp.A_data`; `almopt.lp.csc(lp)` builds the scipy matrix; `lp.nnz` | the assembly is now a cached pattern plus one `bincount`; no scipy object per compile |
| `highs_run(cost, lb, ub, rlo, rhi, A, ...)` with A scipy | A scipy **or** `(indptr, indices, data)`; `h=` reuses an instance; result has `pass_time`, `fill_time` | hand-off and extraction are timed separately |
| `res.iters['mip_nodes']` | removed | MIP not used |
| `m.var(name, ix, lb, ub, integer=False)` | `integer` removed | mixed-integer solving was rejected (X-OPT2/3); round-and-repair stays |

## B. Behaviour of the algebra (labels)

| Before | After | Why |
|---|---|---|
| data + data with different labels: union, missing = 0 | `LabelError` naming the labels on each side | a missing value is not a zero (X-OPT3 hazard) |
| data + expression with variables: union, a label missing in the data = 0 | the data must give a value for every label of the expression (extra data labels are kept) | a limit or target missing for one issuer silently became 0 |
| plain array + any single-part expression: positional | only when the rows are an Index in its own order; grouped sums need labelled data | the order and set of a grouped sum's rows depend on the data (linopy hazard) |
| `subject_to(..., lo=Expr, hi=Expr)` matched labels with `searchsorted` and no check: a missing label took a **neighbour's** value | labels checked; a missing one raises | silent mis-alignment bug |
| `subject_to(..., lo=array)` on grouped rows: positional | `LabelError`; use `e.between(lo, hi)` with labelled data or attributes | same |
| keyed spaces stacked (`issuer` + `sector` became two parts; error only at the constraint) | error at the `+` | early, specific errors |
| `sel` / `drop` ignored labels not in the expression, codes only | labels as codes **or names**; a label not of the space raises; a valid label with no row is skipped | wrong labels are caught; names read like the business |
| `drop((0, 1))`: ambiguous | a tuple is a list of labels unless the space has that many fields | the X-OPT limit rule's `exempt=(0, 1)` works |
| rows with no variables kept as constant rows (an impossible one made the LP infeasible, then was explained by the relaxation) | checked when added: dropped if they hold (`m.notes`), error if they cannot | early, specific errors |
| rows bounded on neither side kept | dropped (`m.notes`) | no free rows in the LP |
| a number broadcast only over a single-part expression | broadcast over every part | `x + y <= 1` reaches the "stacks" error, not a label error |
| `Expr` unhashable | hashable by identity | `m.check({x: values})` |
| expressions of two models could be added | `MandateError` | |
| names of an attribute could differ between indexes | `LabelError` when two indexes name the same code differently | one code means one thing |
| errors were `ValueError` / `KeyError` / `TypeError` | `MandateError` (a `ValueError`) with `LabelError` (also `KeyError`), `ShapeError`, `NonLinearError` (also `TypeError`), `StructureChanged` | the old `except ValueError` still works |

## C. The X-OPT mandate (`xmandate.py`)

| Before | After | Why |
|---|---|---|
| derivative sell groups coded `-1 - i` (sorted first) | `DERIV0 + i` (sorted last) | negative codes mean "in no group"; group codes double as stable ids (`id='gkey'`). The sell columns' order changes, so plans equal X-OPT2's to ~1e-9, not bit-equal |
| tie-break on purchases only | also on sells and FX (`Params.tiebreak_sells=True`, set False to reproduce X-OPT2) | without it, warm and cold solves returned different but equally optimal sells (up to 1 unit apart) on funding trials |
| `kr` band and target as arrays; ladder need as array | attributes of their row index: `keys.target`, `keys.band`, `lad.need`; written `m.const(D.krk, A.target)`, `band=A.band` | per-row data lives with its rows |
| `limit_rule` read private codes (`e._one().codes`) and passed arrays | `e.between(m.const(attr, per_key, default=min) * base, ...)` | public surface only; same rows |
| `fxexp` with arrays `lo=lv - lim` | `e.between(A.liab_v - lim, A.liab_v + lim)` | labels checked |
| `m.declare(...)` | `m.discrete(...)` (`declare` kept as an alias) | says what it does |
| — | `held` `Index(id=('cohort', 'row'))` (packed and checked lazily, on first use), `cand` `id=('asof', 'row')`, sells `id=` | a basis or an active column set is carried between decisions by identity |
| — | `Decider(mandate, mode='warm', pricing=k0).decide(state, cands, liab, mkt)` | the update-in-place mode behind the same boundary |

## D. New surface

* **Algebra.** `e.between(lo, hi)`; `e.where(cond)`; `e.shift(k)`; `e.labels`.
* **Attributes.** Arithmetic (`A.price - A.cost`, `2 * A.q`, `1 / A.q`), predicates
  (`A.rating >= 3`, `A.ccy == 'EUR'`, `~A.deriv`, `&`, `|`) and `A.x.isin([...])`.
* **Helpers.** `abs(e)`, `e.max()`, `e.min()`, `m.maximum(*es)`, `m.pwl(e, x, y)` and
  `m.pwl(e, x=breaks, slopes=[...])`. Each is an epigraph variable; the compiler checks that
  it is used convexly.
* **Data and constraint options.**
  * `m.const(index, 'q' | A.q)`; `m.const(space, {label: v}, default=)`;
  * `soft=`, `band=` and bounds accept attributes and labelled data;
  * `subject_to(..., tier=k)`: lexicographic goals, reported in `sol.tiers`.
* **Solution.**
  * `sol.ok`, `sol.eval(e, labels=True)` (alias `value`), `sol.relaxation`, `sol.tiers`,
    `sol.report()`;
  * `sol.binding(helpers=False)` leaves out the rows that define helpers;
  * status `unbounded` with the columns that run away, in `sol.diagnostics['unbounded']`.
    Before, this was `failed:Unbounded`.
* **Plan check.** `Check.ok`.
* **Text.** `m.show(name)`, `m.to_lp()`, `m.notes`.
* **Indexes.** `Index(id=...)`, plus earlier shape, key and uniqueness checks.
* **Repeated decisions.** `Session(build, mode='cold' | 'reuse' | 'warm', carry='same' |
  'label')` with `.solve(data, pricing=, changing=, expect=)`. Compile with a cached pattern:
  `compile_model(m, cache=lp.structure)`. Column pricing takes a `carry=` hook.
* **Parametric path** (new modules `lin.py`, `param.py`): `ParamSession(build, declare,
  check_every=, strict=)`. To support it:
  * `Model` builds in recording mode while the session records (variables then carry the
    term kind `'lin'`);
  * `Index` returns tracked values for declared attributes during recording;
  * constants and coefficients may be `Lin` values; the ordinary path is unchanged (the speed
    guard checks this).
* **`xmandate.Decider(mandate, reproducibility='exact' | 'fast', mode=, declare=,
  check_every=)`**:
  * new `mode='param'`; `DECLARE_TRIALS` and `DECLARE_SHOCKS` added;
  * the Decider attaches the variables to the model (`m.V`), and the plan reads them from the
    solved model.
* **Inner-loop policy** (new module `policy.py`): `InnerLoop(mandate, use_optimiser, ...)`;
  presets `OPTIMISER`, `RULE`, `FIRST_OF_TRIAL`.
* **Lazy identity.** `Index(id=...)` packs its identities and checks them for uniqueness on
  first use (`ix.ids`), not at construction.
* **Speed guard.** `tests/test_speed_guard.py` fails when a cold decision with the new layer is
  more than 10% slower than with X-OPT2's, measured back to back, or when the parametric path
  is not faster than update in place.
* **Kernel build.** `build_kernel.py` compiles with `freethreading_compatible=True`. Before,
  importing the compiled kernel switched the GIL back on under free-threaded 3.14.

## E. Complexity and coverage (radon; `pytest --cov`)

| | X-OPT2 | X-OPT4 |
|---|---|---|
| largest functions (cyclomatic complexity) | `compile_model` 29, `round_and_repair` 24, `column_generation` 21, `Expr.sum` 18 | `Expr.__add__` 16, `Model.encode` 16, `Model._rowvals` 14, `to_lp` 13 (layer max 16) |
| coverage of the algebra (`expr.py`) | 79% | 95% |
| coverage of round-and-repair (`repair.py`) | 68% | 97% |
| coverage of the layer overall | 88% (X-OPT3) | 96% (index 97, model 98, lp 97, solve 97, pricing 97, session 94, text 96) |
| tests | 23 | 179 (property tests of the algebra against dense NumPy on 60 random models; dense-LP equality on 20; every error message; eight cookbook references; sessions; PuLP side-by-side; a speed guard against X-OPT2; parametric path and policies) |
