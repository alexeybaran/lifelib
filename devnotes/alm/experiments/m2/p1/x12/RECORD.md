# X12 (as dispatched) Numerical solve library: fixed points and the interface a user sees (S-num, G)

| | |
|---|---|
| Plan reference | axis S-num (PLAN-M2 §6 S: "Missing: maps over paths and trial values, parallel execution, fixed-point iteration"), axis G (G1 "generic solve library"), H12 in part (J3's fixed-point loop). **Label conflict**: PLAN-M2 §8 calls X12 the assembly-style test (H8, three workers E1–E3 on stub libraries). That test is **not done** by this worker and has no owner on STATUS; this folder holds the S-num work the dispatch named "X12" |
| Worker, dates | C, 2026-12-08 |
| Branches and commits | lifelib `claude/lifelib-asset-alm-library-s3l80l`: code 819ff93 (`m2opt/numsolve.py` `fixed_point`, `x10/standin.py` `CreditedRate`, `x12/bench_x12.py`), stand-in made harder before the recorded run (this commit) |
| State | done: pass after the stop-rule fix (run 2026-12-09, plan v9); stand-in only |

## Question

For small-vector fixed points around an expensive run (liabilities that react to assets: the
credited rate depends on the yield the assets earn, which depends on what is credited), how
many runs does each method need to the owner's tolerance 1e-7, what safeguards are needed, and
what does the library offer the user together with the least-feasible search of X10?

## Pass condition (fixed before running)

No numeric threshold is in the plan. Set here:
1. The method chosen as default converges on every contracting case (factor 0.5, 0.9, 0.98;
   n = 1, 5, 10 buckets; 5 seeds) with **x within 1e-7 of the true fixed point**.
2. On a non-contracting case (an oscillating map with factor 1.3) it either converges or
   returns a status other than `converged`; it never reports `converged` with a wrong x.
3. It needs no more runs than plain iteration (Picard) on average in every case.

## Setup

- **Stand-in, not the model** (`../x10/standin.py`, `CreditedRate`): x = credited rates of n
  buckets; T(x) = y0 − max(z, 0) − 0.6 min(z, 0) − 0.05 max(0, x − y0 − k), z = A(x − 0.03),
  with A scaled so its spectral radius is the stated factor (Lipschitz constant of T up to the
  factor + 0.05). Kinks where z changes sign and where a bucket's sales start. For the factor
  −1.3, A is negated after scaling to 1.3: T oscillates and expands. One call = one 5 s trial.
- Reference fixed point: scipy `root(method='hybr')` to 1e-14 on the closed form (not a trial).
- Methods (`m2opt.numsolve.fixed_point`): `picard` (x ← T(x)), `picard_damped` (½ step),
  `anderson` (type II, memory 3; safeguard: if the residual more than doubles, the memory is
  dropped and a half Picard step is taken), `secant` (scalar). Stop: ‖T(x) − x‖∞ ≤ 1e-7 (1 +
  ‖x‖∞); at most 300 runs.

## Results

Runs per solve, mean over 5 seeds (converged of 5; largest |x − x*| over the 5)
(`results/x12_fixed_point.json`, `results/log.txt`):

| n | factor | picard | picard ½ | **anderson (m=3)** | secant |
|---|---|---|---|---|---|
| 1 | 0.5 | 11.6 (5/5; 8.0e-08) | 22.2 (5/5; 1.4e-07) | **3.0** (5/5; 7e-18) | 3.0 (5/5; 7e-18) |
| 1 | 0.9 | 35.4 (5/5; 2.1e-07) | 34.0 (5/5; 2.1e-07) | **3.0** (5/5; 1e-17) | 3.0 |
| 1 | 0.98 | 76.8 (4/5; 6.2e-06) | 38.0 (5/5; 2.5e-07) | **3.0** (5/5; 2e-17) | 3.0 |
| 1 | −1.3 | 249 (1/5; 4.1e-03) | 24.4 (5/5; 4.6e-07) | **3.0** (5/5; 3e-17) | 3.0 |
| 5 | 0.5 | 12.2 (5/5; 7.3e-08) | 25.0 | **9.2** (5/5; 9.0e-08) | — |
| 5 | 0.9 | 27.0 (5/5; 1.8e-07) | 36.2 | **12.6** (5/5; 5.1e-08) | — |
| 5 | 0.98 | 37.6 (5/5; 2.2e-07) | 39.2 | **13.8** (5/5; 1.9e-07) | — |
| 5 | −1.3 | 300 (0/5) | 204 (2/5) | **80.2** (4/5; 1.9e-07) | — |
| 10 | 0.5 | 13.6 (5/5; 1.4e-07) | 30.0 | **11.6** (5/5; 1.5e-07) | — |
| 10 | 0.9 | 41.4 (5/5; 2.5e-07) | 55.6 | **21.8** (5/5; 4.6e-07) | — |
| 10 | 0.98 | 65.8 (5/5; 4.5e-07) | 66.2 | **24.8** (5/5; 3.6e-07) | — |
| 10 | −1.3 | 300 (0/5) | 167 (3/5) | **49.4** (5/5; 3.0e-07) | — |

At 5 s per run: n = 10, factor 0.98: Picard 5.5 min, Anderson 2.1 min per fixed point.
The one non-converged Anderson solve (n = 5, −1.3) ended `max_iter` with its best x, not
`converged` (pass 2).

**Stop rule fixed and run** (2026-12-09; `stop='error'`, now the default of
`numsolve.fixed_point`): converged when the residual and the estimated error in x are both
within 1e-7 (1 + |x|); error estimate ||r|| / (1 − L), L the largest ratio |T(x_i) − T(x_j)| /
|x_i − x_j| seen on consecutive trials (capped at 0.99), and for Anderson at least its
model's next step. Same cases (`results/x12_fixed_point_stop_error.json`,
`log_stop_error.txt`; the residual rule re-run alongside in `log_stop_residual_rerun.txt`):

Counted over the 58 solves per method whose case has a reference fixed point (2 expanding
cases have none: SciPy found no point with residual below 1e-12) — computed from the two
json files:

| Method | Residual rule: converged / of which within 1e-7 | Error rule: converged / of which within 1e-7 |
|---|---|---|
| Picard | 45 / 27 | 45 / **45** |
| Picard ½ | 55 / 14 | 55 / **55** |
| Anderson | 58 / 49 | 58 / **58** |
| secant (scalar, 20 solves) | 20 / 20 | 20 / 20 |

Runs per Anderson solve, error rule against residual rule: n = 1 unchanged (3); n = 5: 9.6 /
13.8 / 16.6 against 9.2 / 12.6 / 13.8 (factor 0.5 / 0.9 / 0.98); n = 10: 12.4 / 29.0 / 32.2
against 11.6 / 21.8 / 24.8; expanding n = 10: 68.0 against 49.4. The guarantee costs 0–8 runs on
contracting cases and up to 19 on the expanding one. A first version using Anderson's step
length alone still left 3 Anderson solves outside 1e-7 (n = 10; its output was overwritten by
the run above, the counts are from its console log); the Lipschitz floor fixed it.

## Result against the pass condition

1. **Fail with the first stop rule, pass with the fixed one** (above): the first rule bounded the *residual*, and |x − x*| ≤
   residual / (1 − L) with L the local contraction. Converged Anderson solves reach |x − x*|
   up to 4.6e-7 (n = 10, 0.9). The method converges; the stop rule promises the wrong
   quantity. With the error rule every converged solve that has a reference is within 1e-7.
2. **Pass**: no method reports `converged` with a wrong x on the oscillating case; Anderson
   converges on 9 of 10 vector cases and all scalar ones, Picard on 1 of 15.
3. **Pass** for Anderson: fewer runs than Picard in every case (3 vs 12–77 scalar; 9–25 vs
   12–66 vector).

## What this means

- **S-num: `fixed_point(T, x0, tol, method='anderson', m=3)` belongs in the same library as
  `least_feasible`** (N2), with the stop rule on the estimated error in x (pass condition 1's
  fix). Picard stays available (`method='picard'`) for maps known to contract fast; secant is
  Anderson with m = 1 in one dimension and need not be separate.
- With X10, the library a framework uses is three functions over `run(x)` callables, no model
  knowledge, results with a status and a trial history, never raising on a numerical outcome:

  ```python
  from m2opt.numsolve import least_feasible, max_least_feasible, fixed_point
  rates = fixed_point(lambda r: run_assets(credited=r).asset_yield - spread, r0, tol=1e-7)
  b = least_feasible(lambda b: run(path, scale=b), margin=lambda o: o.min_cash, x0=1.0,
                     xtol=1e-7, parallel=1)
  ```

  A map over paths is a list comprehension or an executor's `map`; the library adds
  `max_least_feasible` because "maximum over paths" changes the trial count (X10: 62 → 24.5).
- For H12 (liabilities that react to assets): J3's fixed-point loop costs ~10–25 full runs per
  fixed point at 1e-7 on this stand-in, against J4's single run with a per-month exchange
  (X14 measures J4). That ratio is the number X14 needs; it is a stand-in's ratio.

## Not done, limits

- **Stand-in only.** To be re-checked on the real model by the orchestrator (X14): the
  contraction factor of the real credited-rate map (it sets everything above); whether the
  map is kinked where the stand-in is; whether an inner optimiser's 1e-8 noise stalls
  Anderson near 1e-7 (not tested here: no noise in `CreditedRate`).
- Nested solves (a fixed point inside each trial of a least-feasible search) were not run;
  their cost is the product of the two trial counts unless warm-started across trials (warm
  starts between iterations of one solve are allowed; across valuations they are not).
- Broyden and other quasi-Newton methods were not tried.

## Failed or abandoned attempts

- First run of the stand-in had an effective contraction of about half the stated factor
  (multipliers 0.5 and 0.3 on the kinks): every method looked fast and the −1.3 case
  contracted. Replaced (multipliers 1 and 0.6) before the recorded run; the first run's output
  was overwritten, its numbers are not used.

## Reproduce

```
cd devnotes/alm/experiments/m2/p1/x12
python bench_x12.py error      # ~15 s; results/x12_fixed_point_stop_error.json
python bench_x12.py residual   # the first rule; results/x12_fixed_point.json
```
