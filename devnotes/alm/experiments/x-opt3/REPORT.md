# X-OPT3 — modelling-layer alternatives and the cost of owning one (REPORT)

Run alone on a 4-core Xeon @ 2.1 GHz, CPython 3.13.18 (3.14.6t for threads); numpy 2.5.5,
scipy 1.18.1, highspy 1.16.0, PuLP 4.3.1, linopy 0.10.1, PyOptInterface 0.6.1 (+ highsbox
1.15.1), CVXPY 1.9.4, OR-tools 9.15, Pyomo 6.11.0, python-mip 2.0.2, pyscipopt 6.3.0.
Protocol: fresh process per configuration, `taskset -c 0`, one warm-up, median (min) of 7;
X-OPT2's generator and mandate (244 rows; 1,253 / 10,253 columns; 24k / 176k non-zeros),
grouped sells, full LP unless stated. Raw JSONL in `results/raw/`, all tables in
`results/summary.md`; `rerun.sh` gives the headline numbers in ~2 minutes (`results/rerun_*`:
within −10%…+40% of the grid; separate fresh processes of one configuration differ by up to 40%
at 10–30 ms, so ratios below ~1.5× are noise). 29 tests pass
(`tests/`: every candidate reaches the reference optimum; the minimal layer; the glue).

**Answer.** Every library reaches the same optimum (≤ 2e-14 relative). Two are real
alternatives: **CVXPY** (readable vectorised algebra, Apache-2.0) and **PyOptInterface**
(fastest library). Both need glue for R2/R4/R6; CVXPY is 2–3× slower per decision than a
small own layer, PyOptInterface ~1.4× (near the noise) but only in a numpy-row idiom that is not
algebra; **neither installs on free-threaded CPython 3.14** today. `almopt` (1,237 lines of
layer, CC up to 29) is not justified at its size; **a minimal own layer of 248 lines** over
numpy/scipy/highspy meets R1–R7, is 1.5–1.8× slower than `almopt` up to 1,000 candidates, and
runs GIL-free on 3.14t. Recommendation in §7.

## 1. One decision, same mandate (ms, median; 7 repeats)

| candidate | 1k / 1k | 5k / 1k | 10k / 10k | 10k/10k: build / hand-off / solver | MB |
|---|---:|---:|---:|---|---:|
| `almopt` + column pricing | 13.5 | 13.7 | **32.6** | 9.2 / 8.2 / 15.0 | 2 |
| `almopt`, full LP | 9.8 | 13.1 | **82.4** | 10.9 / 12.9 / 57.6 | 4 |
| no layer: matrices → `Highs.passModel` | 17.6 | 22.7 | **94.0** | 38.2 / 2.3 / 52.4 | 4 |
| **minimal own layer** (`minlayer/mini.py`) | 17.2 | 21.9 | **114** | 36.5 / 11.4 / 64.2 | 3 |
| no layer: `scipy.optimize.linprog` | 24.2 | 29.5 | **148** | 46.1 / (102 call) | 24 |
| **PyOptInterface** (fast idiom) | 20.0 | 30.5 | **162** | 102 / 0 / 59.2 | 31 |
| **CVXPY** | 43.8 | 62.9 | **259** | 32.4 / 160 / 63.4 | 41 |
| OR-tools model_builder (HiGHS) | 44.7 | 61.8 | **348** | 257 / 23 / 57 | 47 |
| python-mip (Clp) | 56.1 | 47.8 | **349** | 147 / 0 / 183 | 43 |
| PyOptInterface, operator idiom (`quicksum`) | 71.6 | 202 | **700** | 641 / 0 / 58 | 34 |
| linopy, tuned (v1 semantics, direct API) | 632 | 641 | **776** | 561 / 141 / 55 | 63 |
| OR-tools MathOpt (GLOP) | 131 | 132 | **877** | 775 / 76 / 23 | 56 |
| Pyomo (`pyomo.kernel`, MPS hand-off) | 110 | 137 | **862** | 73 / 724 / 65 | 58 |
| Pyomo (ConcreteModel, persistent HiGHS) | 103 | 141 | **1,087** | 389 / 637 / 70 | 66 |
| linopy, defaults | 811 | 774 | **1,145** | 720 / 392 / 87 | 131 |
| highspy modelling interface | 134 | 431 | **1,627** | 1,547 / 10 / 57 | 6 |
| PuLP 4.3 | 162 | 503 | **1,748** | 1,509 / 168 / 54 | 41 |
| CVXPY with DPP parameters (first decision) | 110 | 1,309 | **9,650** | 34 / 9,532 / 84 | 861 |

HiGHS's time on the identical LP ranges 52–87 ms with the order of rows and columns (another
simplex path); "solver" differences below ~1.5× are that. The same three constraints in each
candidate: `SIDE-BY-SIDE.md`.

## 2. Fifty decisions whose data change (ms per decision, decisions 2–50)

Same instruments and book, every exposure, price, cost, carry and target shocked by ~2% per
decision (same sparsity: the favourable case for reuse; across projection dates book and pool
change and only a rebuild applies). Objectives match the reference (≤ 4e-15).

| candidate (what is reused) | 5k/1k first → later | 10k/10k first → later |
|---|---:|---:|
| `almopt` + pricing, warm (column set + basis) | 16.7 → **10.4** | 45.5 → **28.2** |
| `almopt`, full LP (nothing) | 17.5 → 14.2 | 78.6 → 85.1 |
| no layer + previous basis | 21.5 → 20.0 | 103 → 78.7 |
| minimal layer (nothing) | 25.5 → 23.1 | 120 → 115 |
| CVXPY with DPP (canonicalisation) | 1,267 → **25.5** | 8,937 → **144** |
| PyOptInterface, rebuild | 47.8 → 32.7 | 158 → 171 |
| PyOptInterface, in place (model + basis) | 44.8 → 64.4 | 247 → 404 |
| CVXPY, rebuild | 99.5 → 87.5 | 231 → 243 |
| MathOpt GLOP, incremental (model + basis) | 127 → 83.5 | 819 → 622 |
| linopy tuned / Pyomo / PuLP, rebuild | 688 / 150 / 619 | 777 / 943 / 1,776 |

CVXPY-DPP repays its one-off 1.3–8.9 s after ~20 (5k/1k) to ~90 (10k/10k) decisions;
per-coefficient in-place updates (PyOptInterface, 176k calls) are slower than rebuilding.

## 3. Concurrent decisions on worker threads (8 decisions, 4 threads)

Speed-up over the same 8 decisions run serially; every threaded plan bit-equal to its serial twin.

| candidate | 5k/1k: 3.13 (GIL) / 3.14t | 10k/10k: 3.13 / 3.14t |
|---|---:|---:|
| `almopt` | 0.82 / **2.76** | 1.42 / 1.69 |
| minimal layer | 0.72 / **2.84** | 1.39 / 1.58 |
| no layer (highspy) | 0.68 / 2.49 | 1.12 / 1.68 |
| python-mip (Clp; HiGHS) | – / 3.13; 2.81 | – / 1.66; 2.03 |
| PuLP (3.14t: only without OR-tools installed) | 1.04 / 1.94 | 1.01 / 1.40 |
| PyOptInterface | 0.28 / not installable | 1.18 / not installable |
| CVXPY | 0.86 / not installable | 1.24 / not installable |
| OR-tools model_builder | – / 0.55 (GIL re-enabled) | – / 0.93 |
| Pyomo | – / fails: `OSError: Bad file descriptor` in its output capture | |

On 3.14t (binary wheels) numpy, scipy, highspy, PuLP, Pyomo, python-mip, pyscipopt and
OR-tools install; OR-tools and pyscipopt re-enable the GIL, and so does `import pulp` when
OR-tools is present. PyOptInterface (abi3 only), CVXPY (solver dependencies) and linopy
(polars: a Rust source build, abandoned after 15 minutes) do not.

## 4. Requirements matrix

✔ met · ◐ met with glue (code lines) · ✘ not met. Glue: lines in `cands/`.

| | R1 algebra | R2 named rows, duals, infeasibility | R3 soft | R4 lots/tickets/names | R5 bit-reproducible | R6 check a plan | R7 stateless, threads | R8 install, licence |
|---|---|---|---|---|---|---|---|---|
| `almopt` | ✔ labelled spaces, auto-alignment | ✔ | ✔ | ✔ repair | ✔ | ✔ | ✔ (3.14t) | ✔ own, MIT |
| **minimal layer** | ✔ sparse algebra, labels checked | ✔ | ✔ | ✔ (≈45 lines inside) | ✔ (tested across processes) | ✔ | ✔ (3.14t) | ✔ own; numpy, scipy, highspy |
| no layer (matrices) | ✘ index arithmetic (101 lines of matrix code) | ◐ names list | ◐ | ◐ | ✔ | ◐ | ✔ | ✔ |
| CVXPY | ✔ vectorised; group sums by user 0/1 matrices (6) | ◐ labels per group (10) + elastic re-solve (25) | ◐ explicit slacks | ◐ (15) | ✔ | ◐ `violation()` native; completion of cash/buffers needs the elastic (8) | ◐ processes; no 3.14t wheels for its solver deps | Apache-2.0; 230 MB of dependencies |
| PyOptInterface | ◐ fast only via numpy coefficient rows (58); operator idiom 4–5× slower | ◐ names ✔, duals ✔, explanation (15) | ◐ explicit slacks | ◐ (15) | ✔ | ◐ (5 + explanation) | ◐ processes; no cp314t wheel | MPL-2.0; needs `highsbox` (second HiGHS copy, 1.15) |
| PuLP 4.3 | ✔ per-object | ◐ names mangled (`kr_EUR,10y_`), no explanation | ◐ | ◐ | ✔ | ✔ `constraint.value()` | ◐ GIL re-enabled when OR-tools is installed | MIT; Python ≥ 3.12 only |
| linopy | ✔ vectorised (xarray) | ✔ named coords; IIS via HiGHS | ◐ | ◐ | ◐ defaults: plans differ ~1e-12 run to run | ◐ | ✘ on 3.14t (polars, no wheel) | MIT; 240 MB |
| Pyomo | ✔ per-object | ✔ `compute_infeasibility_explanation` | ◐ | ◐ | ✔ | ✔ `value(con.body)` | ✔ 3.14t installs, GIL off | BSD |
| OR-tools (model_builder / MathOpt) | ◐ row-wise / per-object | ◐ no explanation for HiGHS/GLOP | ◐ | ◐ | ✔ | ◐ `evaluate_expression` (MathOpt) | ✘ GIL re-enabled on 3.14t | Apache-2.0; 130 MB |
| python-mip | ◐ row-wise | ◐ no explanation | ◐ | ◐ | ✔ | ◐ | ◐ | EPL-2.0; 640 MB (`cbcbox`) |
| highspy modelling | ✔ per-object | ◐ `getIis` on rows | ◐ | ◐ | ✔ | ◐ | ✔ 3.14t | MIT |

The glue for the two strongest (`cands/glue_cvxpy.py` 47 lines, `cands/glue_poi.py` 39) gives
the same infeasibility explanation (`cash[EUR]`, `fxexp[EUR]`, `ladder[EUR,b10]`), the same plan
check and the same round-and-repair (15 names, whole lots, identical units) as the minimal
layer (`tests/test_glue.py`).

## 5. Hazards

* **Silent mis-alignment (linopy).** Reproduced in miniature (`hazards.py`): adding two
  grouped sums over issuer sets {7, 9} and {9, 11} puts holdings of issuer 9 into issuer 7's
  row and issuer 11 into issuer 9's. New case: grouping cash flows by currency *name* sorts
  the labels (EUR, USD) against the variable's order (USD, EUR): the optimum moves from
  −17.253 to −17.207 silently. **Avoidable by configuration**: `linopy.options['semantics']
  = 'v1'` raises in both cases (0.10.1 defaults to `'legacy'`). The minimal layer raises too.
* **Wrong or inconsistent duals.** OR-tools model_builder over HiGHS returns 2,871 for the
  binding `kr[EUR,10y]` (all others: 6.41e-5) and 118 non-zero duals, not 29; GLOP through it
  is right. CVXPY's sign is opposite; PuLP rewrites names (`kr_EUR,10y_`).
* **Updated models go stale silently.** My first CVXPY-DPP model left one constant
  (pre-trade issuer exposure) as data: after updates the optimum was off by 5e-3, no warning.
  PyOptInterface 0.6.1 on HiGHS: `set_normalized_rhs` turns a one-sided row into an equality
  (and `get_normalized_rhs` reads −inf for ≤ rows) — the same data became infeasible; worked
  around with fixed columns.
* **Infeasible decisions** (ladder × 100): highspy (with or without its modelling layer) and
  PuLP hand back a plan (80+ purchases) with the status only in a return value; linopy,
  PyOptInterface, OR-tools raise on extraction, Pyomo at solve; MathOpt-GLOP says `IMPRECISE`;
  `almopt` and the minimal layer return the explanation. The rows named depend on the
  relaxation weights (`almopt`'s: `ladder[USD,b10]`…; unit: `cash[EUR]`, `fxexp[EUR]`, …).
* **Tolerances.** HiGHS 1e-7, drops |a| < 1e-9; GLOP 1e-8; Clp once 2e-7 off; PDLP 3e-7–2e-5
  off, other purchases. MathOpt-HiGHS refuses `threads=1`; its error path raises `AttributeError`.
* **Process hygiene.** PyOptInterface segfaults in `optimize()` once `pulp` is imported (two
  HiGHS copies, highspy 1.16 and highsbox 1.15); `import pulp` imports every installed solver.
* **Reproducibility (R5).** All candidates are bit-equal across repeats except linopy's
  defaults (LP-file hand-off: purchases differ by ~1e-12). Across layers plans agree to ~1e-11:
  row and column order changes the simplex path (HiGHS time 52–87 ms on the same LP). Warm
  starts reproduce the objective to 1e-15, not bit-equal plans. Recipe for any layer: dual
  simplex, presolve off, one thread, fixed seed, deterministic order, the tie-break perturbation.
* **API stability.** PuLP 4 changed `solve()`'s return, removed `LpStatus` and the bundled
  CBC; linopy is mid-way from legacy to v1 semantics.

| library | releases, 24 months | open issues / PRs | licence | extra install (MB, over numpy+scipy+highspy 172) |
|---|---:|---|---|---:|
| PyOptInterface | 6 | 9 / 3 (personal account) | MPL-2.0 | 32 (with highsbox) |
| CVXPY | 21 | 110 / 63 | Apache-2.0 | 232 |
| OR-tools | 4 | 110 / 64 | Apache-2.0 | 129 |
| Pyomo | 9 | 332 / 43 | BSD-3 | 25 |
| python-mip | 10 | 109 / 8 | EPL-2.0 | 641 (cbcbox) |
| linopy | 25 | 28 / 12 | MIT | 241 |
| PuLP | 16 | 27 / 12 | MIT | 10 |
| HiGHS / highspy | 10 | 146 / 15 | MIT | – |

Linux wheels exist for CPython 3.10–3.14 except PuLP 4 and current numpy/scipy (3.12+).
Commercial matrix APIs were not used: free licences are size-limited (gurobipy: 2,000 variables).

## 6. Cost of owning the layer

`harness/cost.py`; coverage by X-OPT2's 21 tests (pure Python).

| `almopt` part | code lines | complexity, coverage |
|---|---:|---|
| (a) algebra and matrix assembly (`expr.py`, compile) | 793 | `compile_model` CC 29, `Expr.sum` 18, `_align` 14; `expr.py` 79% covered |
| (a') column pricing over the terms | 133 | `column_generation` CC 21 |
| (b) HiGHS interface, reporting, elastic relaxation | 202 | `lp.py` 91% |
| (c) round-and-repair | 82 | one function, CC 24; 68% (retry and lot-relaxation paths untested) |
| (d) plan checker | 27 | (`rules.py`, 324 lines, is the inner strategy: needed in any option) |
| **layer total** | **1,237** | 
| (e) mandate-specific (`xmandate`, `decision`, `state`, `tradeplan`) | 509 | needed in any option |

Untested in `expr.py`: `Term.take`, branches of `Expr.__mul__`, `Index.positions`,
`part_attr`, `Term.regroup`. A maintainer fixing a bug must hold label tuples packed into
int64 codes per space, three term kinds each with six operations that must agree, stacking and
per-part attribute resolution, active-column masks and pricing from the terms — ~1,000 lines of
dense numpy indexing (estimate: one to two days to become productive). The minimal layer has
one representation, a sparse matrix per block: 91 lines of algebra, 41 compile, 60 solve and
report, 28 explanation and check, 22 repair (estimate: an afternoon).
**User surface** (names to learn): `MANDATE-API.md` ≈36; the minimal layer ≈22; PuLP ≈11
and CVXPY ≈13, each plus numpy for coefficients or group matrices.

| option | own code to maintain | mandate code | what is lost against `almopt` |
|---|---:|---:|---|
| `almopt` | 1,237 | ≈100 | – |
| **minimal layer** | **248** | 64 | column pricing (10k/10k: 33 → 114 ms; none at 1,000 candidates); implicit label alignment (labels are now checked: the user states key order); per-part attribute resolution (held and candidate parts written out: one `post()` line); warm start (≈5 lines to add) |
| CVXPY + glue | ≈65 (elastic 22, repair 16, check 5, labels 10, 0/1 matrices 6) | 65 | the above, plus 3× time at 1,000 candidates, 10× model memory, reuse only via DPP (break-even 20–90 decisions; stale data silent), no free-threaded workers today, opposite dual sign |
| PyOptInterface + glue | ≈40 (explain 13, check 5, repair 19) + 58 row generator | 44 | readable algebra (the fast idiom is numpy coefficient rows; the operator idiom is 4–7× slower), working in-place updates, free-threaded workers; MPL-2.0, one maintainer, a second HiGHS copy |



## 7. Recommendation and decision rule

**Decision rule.** While both the best achievable decision time (owner, 2026-12-02) and
free-threaded workers (R7) are requirements, keep an own layer but a small one: **replace
`almopt`'s 1,237-line layer by the 248-line minimal layer** over numpy, scipy and highspy.
If either requirement is dropped, use CVXPY (below). It meets R1–R7 (tests), costs 21.9 ms per decision at the design point
(5,000 held, 1,000 candidates; `almopt` 13.1, PyOptInterface 30.5, CVXPY 62.9) and gives 2.8×
on four 3.14t threads.

* **CVXPY with ≈65 lines of glue is good enough at ≤ 10,000 candidates**: +41 ms per decision at 1,000 candidates
  (≈2 s per 50-decision scenario), 259 ms at 10k/10k, workers as processes, DPP not used
  (or only with every changing number declared and an objective check). This is the
  fallback; PyOptInterface is faster than CVXPY but readable only at 4–7× its own fast
  speed, and fails R7 and the maintenance test (one maintainer, MPL, the rhs bug).
* Add `almopt`'s column pricing (133 lines) back only if pools above ~5,000 candidates become
  routine (10k/10k: 114 → ~35 ms).
* **Solver**: HiGHS dual simplex, no presolve, one thread stays the default (5k/1k: 6.9 ms;
  GLOP 15.6, primal simplex 19, presolve 22, IPM 63, Clp ≈13, SoPlex 81, PDLP 300–4,200 and
  inexact; at 10k/10k primal simplex 48 vs 56 ms is within ordering noise). **Integer step**:
  keep round-and-repair — 0.004 / 0.003 bp of assets above the LP (5k/1k / 10k/10k) in 17 /
  100 ms; in 30–60 s CBC reaches 0.0013 / 0.0019 bp, SCIP 0.0013 / 0.0044, HiGHS's MIP
  0.0014 bp at 5k/1k and **no feasible point at 10k/10k**.

## Not run; uncertainties

Not run: unbounded models; Pyomo's mutable-parameter and linopy's persistent updates (every
coefficient changes; the expression rebuild dominates); source builds on 3.14t; Python
3.10–3.12 (PyPI metadata only); per-unit sells, 100k pools, the modelx portfolio; pyscipopt
as a modelling layer; HiGHS's "hipo" IPM. Uncertainties: the LP is small (244 rows), so layer
overhead dominates and solver times depend on row/column order; many more rows could favour
libraries with presolve. Thread scaling at 10k/10k (≈1.6×; X-OPT2: 3× with processes) is
unexplained. Issue counts are from GitHub's repository pages on 2026-12-02.
