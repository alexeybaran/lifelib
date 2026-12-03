# X-OPT5: the mandate optimiser in PuLP's syntax (REPORT)

**Setup.** 4-vCPU Intel Xeon VM at 2.1 GHz, idle (load 0.3–1.0); CPython 3.13.18 and
free-threaded 3.14.6t; numpy 2.5.5, scipy 1.18.1, highspy 1.16.1; real PuLP 4.3.1 (the
release `pip` installs today) and PuLP 3.3.0 (the last release of the classic API, in its own
venv). Every timing is back to back in one process, the variants alternating, pinned to one
core (`taskset -c 0`); medians, minimum in brackets. Raw data and logs:
`results/rerun_20261203_001834/` (`rerun.sh` reproduces everything in ~2 minutes). API:
`MANDATE-API.md`.

**The owner's instruction:** "Use pulp syntax unless it has performance implications".

## Summary

* `almopt.pulp` gives the optimiser PuLP's vocabulary: `LpProblem`, `LpVariable(.dicts)`,
  `prob += expression`, `prob += constraint, 'name'`, `lpSum`, `lpDot`, `prob.solve()`,
  `LpStatus[prob.status]`, `value(...)`, `varValue`, `pi`, `slack`, `writeLP`, `variables()`,
  `constraints`, elastic sub-problems, and PuLP 4's renamed spellings. A PuLP model runs on it
  unchanged: ten mandates written once give the same status, objective, values and duals on
  real PuLP 3.3 (HiGHS and CBC), PuLP 4.3.1 and `almopt.pulp`.
* The `A` placeholder is gone from the documented surface; data are explicit columns of index
  tables (`bonds.price`, `units.inv` for held units and candidates together).
* Ten extensions remain where the literal PuLP idiom is a Python loop (`MANDATE-API.md` §1).
  Each is measured: 20–200 times faster than the literal idiom at 10,000 candidates.
* The standard mandate and the eight cookbook mandates are rewritten in the new surface. The
  standard mandate builds **the same LP, array for array, and bit-equal plans** as X-OPT4's
  surface (cold, pricing, unit sells, round-and-repair, Decider exact and fast).
* **Speed against X-OPT4's surface (5% target):** one decision is 0.5–5.0% slower (medians);
  warm sequences 1.3% faster to 5.6% slower; free-threaded 3.14t at 5k/1k 6.6% slower. The
  target is met for one decision on 3.13 and for warm sequences with pricing; **it is missed
  by 0.1–1.6 points for warm sequences at 5,000 / 1,000 and 10,000 / 10,000 without pricing
  and for one decision on 3.14t.** The cause is a fixed ~0.4–0.5 ms of Python per model
  build (column objects, PuLP-style dispatch, adoption of model-free variables), not any one
  construct (§B4).
* Against real PuLP, the same standard mandate: 13 ms against 364 ms (PuLP 4.3.1) and 581 ms
  (PuLP 3.3) at 5,000 / 1,000; 73 ms against 1,251 ms at 10,000 / 10,000.

## Part A — the surface

### A1. What is literal PuLP

Names and argument names checked against the installed PuLP 3.3.0 and 4.3.1 (not from
memory): `LpProblem(name, sense)`; `LpVariable(name, lowBound=None, upBound=None, cat)`
(free by default, as PuLP); `LpVariable.dicts / .dict / .matrix(name, indices, lowBound,
upBound, cat)` (lists of keys, tuples of key lists giving nested `x[i][j]`);
`prob.add_variable / add_variable_dicts / add_variable_dict` (PuLP 4); `prob += expr[, name]`,
`prob += constraint, name`, `addConstraint`, `add` (PuLP 4), `setObjective`, `extend`;
`lpSum`, `lpDot`, `LpAffineExpression`, `LpConstraint(e, sense, name, rhs)`, the
`LpConstraint*`, `LpStatus*`, `LpSolution*`, `LpMinimize/Maximize`, `LpContinuous/Integer/
Binary` constants and `LpSolveStatus` (PuLP 4); `prob.solve(solver)` returning the status
(PuLP 3; the returned value also has PuLP 4's `.status` and `.objective`); `value`,
`varValue`, `value()`, `dj`, `pi`, `slack`, `constraint.value()`, `lowBound`/`upBound`
setters; `variables()`, `variablesDict()`, `constraints` (a dict for PuLP 3, callable for
PuLP 4), `get_constraint_by_name`, `numVariables`, `numConstraints`, `isMIP`; `writeLP`,
`writeMPS`; integer and binary variables (integrality passed to HiGHS);
`makeElasticSubProblem(penalty, proportionFreeBound, proportionFreeBoundList)` with
`prob.extend`, `isViolated`, `findLHSValue`, `findDifferenceFromRHS`; solver objects `HiGHS`,
`PULP_CBC_CMD`, `LpSolverDefault`, `listSolvers`, `getSolver` (all solve with HiGHS; their
`timeLimit` and HiGHS options are used).

**Where PuLP disagrees with itself, the choice made.** `pi`: change of the objective per unit
of right-hand side in the problem's sense (PuLP 4 + HiGHS and PuLP 3 + CBC; PuLP 3 + HiGHS
flips the sign for maximisation). `slack`: distance to the bound, positive when the row holds
(PuLP 4 and PuLP 3 + HiGHS; PuLP 3 + CBC reports rhs − activity). Measured in
`tests/test_pulp_compat.py`.

**Deliberate differences of meaning** (`MANDATE-API.md` §2): an infeasible mandate reports
`Infeasible` and leaves the smallest weighted relaxation in the variables, named by row in
`prob.solution.relaxation` (PuLP leaves values undefined); `lpDot` of two dicts matches by
key (PuLP zips the keys, which is a bug in user code); `variables()` is in column order
(PuLP sorts by name); elastic objective terms stay when the objective is set afterwards (PuLP
overwrites them).

### A2. What is an extension, and why

| Extension | Replaces (literal PuLP) | Why (measured, 10,000 candidates, literal text on `almopt.pulp` → fast form) |
|---|---|---|
| `Index` tables of data columns; `bonds.price`; `held \| cand` | lists, dicts, `range(n)` | the data of a block is one array matched by label; a column costs 0.5 µs |
| `LpVariable.dicts(name, index, ...)` with bounds as columns, arrays or dicts | `range(n)` and `x[i].upBound = q[i]` loops | 12.2 → 0.6 ms |
| `lpSum(e)`, `lpDot(column, e)` on a whole dict | `lpSum(p[i] * x[i] for i in I)` | 18.8 → 0.9 ms |
| `by=` (one column, a tuple, `{space: column}`) | a loop of `prob +=` over groups | 27.6 → 1.1 ms (200 issuers) |
| `lpDot(matrix column, e)` | one `lpSum` per key | 77 → 1.8 ms (5 keys) |
| `prob += dict-comparison, 'name'` (a named family) | one `prob +=` per row | 177 → 0.9 ms (10,000 rows) |
| dict arithmetic `q + buy - sell`, masks `e[col == 'BBB']`, gathers `e[held.grp]`, `e.sel/drop`, `e.shift`, `e.between` | list comprehensions and filters | part of the above; whole standard mandate 290 → 5 ms |
| `addConstraint(..., penalty=, band=, tier=, relax=)` | elastic sub-problems / hand-made slacks; nothing for bands, tiers, relaxation weights | PuLP has no word for a bounded violation, goal tiers or the explanation weight; same LP |
| `setObjective(cost=..., carry=...)`, `tieBreak`, `discrete` + `solve(method='round')`, `solve(pricing=)`, `check`, `solution` (report, binding, soft use, relaxation, tiers, rows by label) | nothing | no PuLP word |
| `abs(e)`, `e.max()`, `e.min()`, `lpMax`, `lpPiecewise` (convexity checked) | auxiliary variables written by hand | no PuLP word |

### A3. What was removed

* `A` (the deferred attribute placeholder) from the documented surface, and with it `m.var`,
  `m.const`, `m.subject_to`, `m.minimize/maximize`, `.expand`, `m.pwl`, `m.maximum`,
  `m.discrete`, `m.tiebreak` as the user's vocabulary. They remain the engine's API (the
  surface is a layer over it) and are still tested there: `tests/test_algebra.py`,
  `test_expr.py`, `test_layer.py`, `test_surface.py` are X-OPT4's tests, unchanged, now
  testing the engine. **Why keep `A` at all:** it is how the engine resolves an attribute per
  part of a stacked position, and the engine tests are the strongest check that the surface
  did not change the algebra (the surface's own ported copies run the same models).
* Not removed but no longer needed by the surface: `Model.const` (columns and dicts replace
  it).
* From the experiment directory: X-OPT4's benchmark scripts (in `x-opt4/bench`), the X-OPT2
  reference copy used by its speed guard (the guard now compares with X-OPT4).

### A4. What changed in the engine (and why)

* Variables can exist without a problem (`LpVariable.dicts` is a class method in PuLP): a
  problem adopts the blocks an expression uses when it is added, and orders columns by
  creation, so the LP is the one X-OPT4 builds.
* `abs`, `max`, piecewise helpers without a problem keep their defining rows on the helper
  block until a problem adopts it.
* Data operands: `Column`, `StackedColumn`, `dict`/`defaultdict`, PuLP scalar expressions are
  accepted wherever `A.x` or `m.const` were.
* Integrality is passed to HiGHS for `cat=LpInteger/LpBinary`.
* No reference cycles between a problem and its solution or an index and its columns:
  otherwise each decision's arrays live until the cyclic GC (measured: they slowed warm
  10,000 / 10,000 sequences).
* **Two X-OPT4 bugs found and fixed:** `allow_sales=False` crashed the standard mandate
  (`expand` on an empty sell space; IndexError in X-OPT4 too); a grouped sum of pure data (the
  held position when nothing can be sold) was treated as missing data by the "data must
  cover" rule — a group with no rows now sums to zero.

## Part B — measurements

### B1. One decision, the standard mandate (3.13; ms, median [min])

| 5,000 held / 1,000 candidates | data | build | solve | extract | total |
|---|---:|---:|---:|---:|---:|
| (a) X-OPT4 surface (60 runs) | 1.0 | 4.6 [4.0] | 6.3 | 0.4 | **12.6** [11.0] |
| (b) PuLP surface (60) | 1.1 | 5.1 [4.3] | 6.3 | 0.4 | **13.1** [11.4] |
| (c) real PuLP 4.3.1, literal text (12) | 1.4 | 345 [286] | 16.5 | 0.2 | **364** [303] |
| (c') real PuLP 3.3.0, literal text (4) | 1.5 | 560 [541] | 19.0 | 0.1 | **581** [562] |
| (d) the same literal text on (b) (12) | 1.4 | 293 [238] | 7.8 | 0.3 | **303** [246] |

| 10,000 held / 10,000 candidates | data | build | solve | extract | total |
|---|---:|---:|---:|---:|---:|
| (a) X-OPT4 surface (20) | 3.0 | 10.0 [8.9] | 58.8 | 0.9 | **73.1** [64.9] |
| (b) PuLP surface (20) | 3.0 | 10.4 [8.9] | 58.5 | 0.9 | **73.4** [67.5] |
| (c) real PuLP 4.3.1 (4) | 3.3 | 1,056 [1,031] | 190 | 1.6 | **1,251** [1,206] |
| (d) literal text on (b) (4) | 3.1 | 919 [815] | 58.9 | 2.6 | **984** [871] |
| (a) with column pricing 300 (30) | 2.6 | 9.4 | 19.4 | 0.7 | **32.7** [30.6] |
| (b) with column pricing 300 (30) | 2.7 | 10.2 | 19.9 | 0.7 | **34.2** [30.8] |

(b)/(a), total: **1.044** (min 1.037) at 5k/1k; **1.005** (min 1.040) at 10k/10k; **1.046**
(1.008) with pricing; 1.050 (1.033) in the PuLP 3.3 run. Plans of (a) and (b) bit-equal in
every run; (c), (c') and (d) reach (b)'s objective to 1.4e-15 (5e-15 at 10k) once (b)'s
tie-break terms are added. "solve" is from the solve call to the solution (assembly or PuLP's
hand-off to HiGHS, then HiGHS); PuLP's HiGHS gets almopt's options (simplex, no presolve, one
thread). Speed guard (`tests/test_speed_guard.py`, min of alternating runs, fails above
1.05): 1.034 at 5k/1k (first attempt 1.056), 1.012 at 10k/10k, 1.016 with pricing.

Earlier runs on the same machine gave (b)/(a) medians of 1.026–1.042 (5k/1k), 1.016–1.019
(10k/10k), 0.998–1.028 (pricing): the ±2-point spread is the VM.

### B2. Warm sequences (20 decisions at one date, funding 0.90–1.10; ms per decision 2–20)

| | (a) | (b) | (b)/(a) median | best run |
|---|---:|---:|---:|---:|
| 5k/1k, fast (warm, 30 runs) | 8.38 | 8.81 | **1.052** | 1.048 |
| 5k/1k, exact (cold, 30 runs) | 12.58 | 13.07 | 1.039 | 1.025 |
| 10k/10k, fast (5 runs) | 26.3 | 27.6 | **1.051** | 1.087 |
| 10k/10k, exact (5 runs) | 70.5 | 74.4 | **1.056** | 1.075 |
| 10k/10k, fast with pricing 300 (5 runs) | 24.8 | 24.5 | 0.987 | 0.991 |

Plans bit-equal between (a) and (b), decision by decision, in every sequence (also a test:
`tests/test_bitequal_xopt4.py`, which also checks equal session statistics). Real PuLP has no
update in place; each of its decisions costs B1's (c).

### B3. Construct by construct (median ms; `bench/bench_constructs.py`)

| Construct | n | real PuLP 4.3.1, literal | `almopt.pulp`, same literal text | `almopt.pulp`, fast form |
|---|---:|---:|---:|---:|
| weighted sum | 1,000 / 10,000 | 2.3 / 21.8 | 2.5 / 18.8 | 0.24 / 0.89 |
| 200 issuer caps | 1,000 / 10,000 | 4.0 / 26.6 | 5.0 / 27.6 | 0.26 / 1.12 |
| 5 key-rate rows | 1,000 / 10,000 | 11.0 / 110.1 | 10.5 / 77.3 | 0.49 / 1.75 |
| one row per candidate | 1,000 / 10,000 | 4.9 / 67.5 | 12.8 / 177.5 | 0.23 / 0.86 |
| per-variable bounds | 1,000 / 10,000 | 0.7 / 10.1 | 1.0 / 12.2 | 0.15 / 0.58 |
| reading values | 1,000 / 10,000 | -- | 0.15 / 2.0 | 0.00 / 0.01 |

The literal path was first measured 1.4–7x slower than PuLP 4 (per-variable bounds copied the
whole bound array: O(n²); every first key lookup took a slow path; one row went through the
vector machinery); after fixing those it runs at PuLP 4's speed except one row per `prob +=`
(18 µs a row, 2.6x PuLP 4).

### B4. Where the 0.4–0.5 ms per build comes from

The fast form and X-OPT4's surface run the same engine operations in the same order (that
is why the LP is identical). Per rule the new build is 25–110 µs slower; with the X-OPT4
mandate text run on the X-OPT5 engine the engine changes account for ≤0.1 ms
(model-free adoption, extra type dispatch); the rest is the surface: per build ~50 column
objects (0.5 µs each), ~17 `lpDot` and 13 `addConstraint` dispatches, data dicts for limits,
union lookups, memo keys for columns. No single construct dominates, so there is no further
extension to make; reaching < 5% everywhere would need the build itself to be cheaper (e.g.
reusing the built problem across decisions — the parametric path the owner left out). What
was tried and kept: lean NumPy hooks on columns (`np.ndim` through `__array_function__` was
a hot spot), no index↔column and problem↔solution cycles (they had added 1–2 ms per warm
10k/10k decision), internal numerics on plain arrays.

### B5. Free-threaded 3.14t

The layer imports and runs on 3.14.6t (GIL off); plans bit-equal to 3.13. One decision at
5k/1k: (a) 13.7, (b) 14.6 ms, (b)/(a) **1.066** (min 1.034); at 10k/10k 63.4 against 64.1 ms,
**1.011**. Tests on 3.14t: 285 passed, 8 skipped (PuLP and modelx are not installed there).

## Part C — tests

`ALMOPT_SKIP_SPEED=1 pytest tests`: **290 passed, 3 skipped** (3.13; the skips are the speed
guard under coverage). New or ported:

| File | What |
|---|---|
| `test_pulp_compat.py` (15) | ten mandates of `tests/compat/models.py` (PuLP's Whiskas and beer-distribution case studies, key-rate, cash-flow and credit mandates element by element, integer/binary, elastic, infeasible, unbounded, free variables) run from the same source by real PuLP 3.3 (HiGHS and CBC, own interpreter) and `almopt.pulp`; two in PuLP 4's spelling against real PuLP 4.3.1; status, objective, values and duals; the cookbook's fast forms reach real PuLP's optimum of the literal text; literal and fast forms give the same duals |
| `test_bitequal_xopt4.py` (11) | the standard mandate: identical LP arrays and bit-equal plans against X-OPT4 (`ref/almopt_xopt4`, a copy of x-opt4/almopt) for 7 variants; Decider sequences exact, fast, fast + pricing bit-equal; no-sales case |
| `test_algebra_pulp.py` (80) | X-OPT4's property tests ported: 60 random models, 13 expressions each against dense NumPy (evaluation and compiled rows), 20 random mandates against linprog |
| `test_layer_pulp.py` (13) | X-OPT4's surface tests ported: errors, unbounded/infeasible explanation, abs/max/piecewise against a hand LP, convexity, tiers, masks/defaults/names, LP and MPS files read by HiGHS, plan check, elastic family, round-and-repair, integer variables, sessions (modes, pricing, PuLP status after a session solve) |
| `test_cookbook.py` (8), `test_modelx_mandate.py`, `test_pulp_side.py` | ported to the new mandates (`prob.solve(); prob.solution`) against the same dense LPs and closed forms |
| `test_speed_guard.py` | now against X-OPT4's surface, threshold 1.05 |
| unchanged | `test_algebra.py`, `test_expr.py`, `test_layer.py`, `test_surface.py` (the engine), `test_xopt2.py` (x-opt's assembler; its portfolio test now skips without modelx, as on 3.14t), `test_policy.py`, `test_kernel.py` |

No test was weakened or deleted.

## Not done

* **The 5% target for warm sequences without pricing (5.1–5.6%) and for one decision on
  3.14t (6.6%).** See B4.
* `sequentialSolve` (PuLP's lexicographic objectives; `tier=` covers the use),
  `FractionElasticSubProblem`, column-wise modelling (`LpVariable(e=...)`,
  `LpConstraintVar`), `prob.copy/deepcopy`, `toDict/fromDict/toJson/fromJson/fromMPS`,
  `makeDict`/`splitDict`/`allcombinations`, SOS constraints, other solvers.
* One `prob +=` per row remains 2.6x PuLP 4 (18 µs a row): batching single rows into groups
  would need synthetic row labels; the fast form is 200x faster anyway.
* The modelx-cython compiled portfolio run was not re-run (not touched by this package).
* `CHANGES.md` for the core: the boundary (`decide`, `Decider`, `InnerLoop`, `TradePlan`,
  `rules`) is unchanged in behaviour; rule functions now take `prob` (an `LpProblem`) instead
  of `m`, and use columns instead of `A`.

## Open questions for the owner

1. **Accept 4–7% per decision** (0.4–0.5 ms per build) as the price of the PuLP surface, or
   ask for the build to be made cheaper some other way (e.g. reusing the built problem across
   decisions, the parametric path left out at X-OPT4)?
2. **Which PuLP?** PuLP 4 (current release) renamed variable creation
   (`prob.add_variable_dicts`), `prob.constraints()` and `LpStatus`. The layer accepts both;
   the documentation and mandates use the classic spelling, which the owner's list named.
   Keep classic as the documented one?
3. `pi`/`slack` follow PuLP 4 (and CBC for `pi`); PuLP 3 + HiGHS differs. Agree?
4. Keep the name `Index` for the data tables (it is not a PuLP word; `Table` would be
   clearer), and keep the engine's `Model`/`A` importable from `almopt` for its tests, or make
   them private?
5. An infeasible mandate returns `Infeasible` with the relaxed plan in the variables (PuLP
   leaves them undefined). The TradePlan boundary keeps X-OPT4's status `relaxed`. Agree?
