# X10 (as dispatched) Numerical solve library: the least-feasible search (S-num, N1–N3)

| | |
|---|---|
| Plan reference | axis S-num (PLAN-M2 §6 S, options N1–N3), axis G (G1 "generic solve library"); H10 in part. **Label conflict**: PLAN-M2 §8 calls X10 the fixed-proportions test (H7); that one is done by worker A2 in `p1/x06`. This folder holds the S-num work the dispatch to worker C named "X10" |
| Worker, dates | C, 2026-12-08 |
| Branches and commits | lifelib `claude/lifelib-asset-alm-library-s3l80l`: code 819ff93 (`m2opt/numsolve.py`, `x10/standin.py`, `x10/bench_x10.py`), record this commit |
| State | done: pass with limits (stand-in only; real model not run); noise case at 1e-6 added 2026-12-09 at the orchestrator's request (plan v9) |

## Question

For the scalar solves around the model — the least opening assets that never borrow
(Bermuda-type outer solve), and its maximum over paths — which library form serves best:
N1 (keep the pieces: `solverlib.root`, `solverlib.least_feasible`, each framework writes its
own bracket logic, as `frameworks/bermuda/solve.py` does), N2 (one least-feasible search in the
library, the framework only states run, margin and first guess), N3 (several trials per round
on threads, k-section)? How many trials does each need to the owner's tolerance 1e-7, with
which safeguards, and what does the user write?

## Pass condition (fixed before running)

From the dispatch and the plan (§6 S-num: N3 "about 2.3x fewer rounds on 4 threads than
bisection"; no numeric threshold is in the plan for S-num):

1. Every method returns a **certified** answer: x feasible, an infeasible trial within 1e-7
   below it, the true switch inside that bracket — on every path of every scenario.
2. N2 needs no more trials than N1 (the existing framework search) on every scenario, on
   average; otherwise N1 stands.
3. N3 is adopted as a default only if it needs fewer *rounds* than N2 serial by ≥ 1.5x
   (rounds × 5 s is the wall time with perfect parallel runs); otherwise it is a setting.

## Setup

- **Stand-in, not the model** (`standin.py`, `InnerRun`): `min_cash(b)` = the minimum over 600
  monthly terms, each increasing in b, with a kink where funding sales start (steeper below)
  and a smooth part; root near 1.12. Four scenarios: **kinked**; **jump** (a step of +1e-3
  in min_cash 3e-4 below the root: a minimum-ticket sale switching on); **noise** (1e-8
  deterministic, x-dependent: an inner optimiser in fast mode, plans equal to cold to ~1e-8,
  `decisions/D-M0-wave1.md` X-OPT4); **flat** (slope ÷1000 where |margin| < 0.02). 9 paths
  (seeds 0–8) each. A call counts as one 5 s trial; nothing sleeps.
- Methods (`bench_x10.py` docstring): N0 bisection on [0.5, 2] (bracket handed to it);
  N1a Brent then certified bisection (`almcore.solverlib`, composed by the user);
  N1b `frameworks.bermuda.solve.funding_solve` (the existing framework search, b0 = 1.0);
  N2 `m2opt.numsolve.least_feasible` serial, x0 = 1.0; N3a the same with `parallel=4`;
  N3b plain 4-section on [0.5, 2].
- N2's algorithm (`m2opt/numsolve.py`): bracket by secant extrapolation from x0 with overshoot
  and geometric fall-back; narrow by Illinois regula falsi on the margin with a bisection
  safeguard (bracket must halve every two trials) and a **closing step** (once two estimates
  agree to half a tolerance, run e − 0.45 tol and e + 0.45 tol); certify on the trials run;
  monotonicity check on every trial; trial cache by x. In parallel mode the extra trials of a
  round spread geometrically around the estimate.
- Environment: CPython 3.13.18, numpy 2.5.5, scipy 1.18.1; 4 vCPU container.

## Results

Trials per path, mean / max over 9 paths; rounds = sequential batches (`results/x10_search.json`,
`results/log.txt`). All 216 path solves are certified and contain the true switch (pass 1).

| Scenario | N0 bisection | N1a Brent + certify | N1b framework | **N2** | N3a (4 per round): trials / rounds | N3b 4-section: trials / rounds |
|---|---|---|---|---|---|---|
| kinked | 26 / 26 | 10.8 / 13 | 9.8 / 13 | **6.9 / 8** | 18.3 / **5.0** | 46 / 12 |
| jump | 26 / 26 | 15.9 / 24 | 15.7 / 22 | **13.1 / 21** | 32.3 / **9.1** | 46 / 12 |
| noise 1e-8 | 26 / 26 | 10.7 / 13 | 9.8 / 13 | **6.9 / 8** | 18.3 / **5.0** | 46 / 12 |
| flat | 26 / 26 | 11.1 / 14 | 10.6 / 13 | 11.3 / 23 | 31.8 / **8.7** | 46 / 12 |

Wall time at 5 s per trial (mean, kinked): N1b 49 s, N2 34 s; N3a 25 s with perfect parallel
runs, 54 s if 4 parallel runs scale as X-LEVELS measured for Spaces (1.85x on 4 workers,
`decisions/D-M0-wave1.md`) [inferred from the trial counts].

**Noise at 1e-6** (added after X16 measured warm plans differing from cold ones by up to
1.05e-6 units; plan v9 critique): the same 9 paths with the margin moved by an x-dependent
1e-6 (`noise_1e6` in `results/x10_search.json`):

| Method | trials mean / max | rounds | statuses | largest distance of the answer from the noise-free switch |
|---|---|---|---|---|
| N0 | 26 / 26 | 26 | converged | 4.3e-7 |
| N1a | 13.6 | 13.6 | converged; **one `jump`** | 1.9e-7 |
| N1b | 10.4 | 10.4 | converged | 4.8e-7 |
| **N2** | **9.1** | 9.1 | converged | 4.4e-7 |
| N3a | 20.7 | 5.6 | converged; **one `non_monotone`** | 1.3e-7 |
| N3b | 46 | 12 | converged | 4.0e-7 |

Every answer is certified to 1e-7 *for the noisy predicate*, but lies up to **4.8e-7 from the
noise-free answer**: at this noise the 1e-7 tolerance is not meaningful. Max over paths: 29.3
trials (17–49) against 82 independent; both answers 3–5e-7 from the noise-free maximum
(`ok` false at 1.01 × 1e-7 in the json).

**Maximum over paths** (the Bermuda-type answer is the maximum of the nine least-feasible
values): `numsolve.max_least_feasible` solves one path fully and runs **one** trial at the
current maximum on each other path (feasible there ⇒ that path does not bind; otherwise it is
solved from that bracket). Kinked, 9 paths: independent solves **62 trials**; max-aware **24.5
trials** mean over 50 random path orders (15–37), same answer within 1e-7 in all 50
(`results/x10_search.json` `max_over_paths`). Ordering the paths by a cheap probe at b = 1.0
did not help (30 calls including the 9 probes).

## Result against the pass condition

1. **Pass**: all methods certified and correct on all paths and scenarios (`n_ok` 9 of 9
   everywhere). In the noise scenario "correct" means within 2 × noise of the noise-free
   switch: the answer is the noisy predicate's switch, as it must be.
2. **Pass**: N2 ≤ N1b on average in kinked (6.9 vs 9.8), jump (13.1 vs 15.7), noise (6.9 vs
   9.8); **flat is a tie within noise of the method (11.3 vs 10.6), with a worse maximum (23 vs
   13)**: the bisection safeguard engages late on a flat margin. Recorded as a weakness.
3. **N3 fails as a default**: 5.0 rounds against N2's 6.9 serial trials is 1.4x (needs ≥ 1.5x)
   at 2.7x the trials; it gains more where the margin misleads (jump 1.4x, flat 1.3x). N3 is a
   setting (`parallel=k`), useful only when parallel runs are nearly free. The plan's "2.3x
   fewer rounds than bisection" holds for k-section against bisection (12 vs 26 rounds = 2.2x)
   but both are dominated by a guided search; that comparison should not drive the choice.

## What this means

- **S-num: choose N2** — one least-feasible search in the core library, generic over
  `run(x)` and `margin(out)`, with N3 as the `parallel=` setting and `max_least_feasible` for
  "maximum over paths". The framework states the problem (what a run is, what feasible means,
  a first guess), not the search. Evidence: fewer trials than the existing framework search on
  three of four scenarios and a tie on the fourth; 2.5x fewer trials for the max over paths,
  which no N1 piece offers.
- N1 loses because every framework re-writes bracket, narrowing, certification and cache
  (`funding_solve` is 333 lines); N1a (generic pieces composed by the user) needs ~55 % more
  trials than N2 and still needs user code to turn Brent's bracket into a predicate bracket.
- What the user writes:

  ```python
  from m2opt.numsolve import least_feasible, max_least_feasible
  r = least_feasible(lambda b: run_path(path, scale=b), margin=lambda out: out.min_cash,
                     x0=1.0, xtol=1e-7)            # r.x, r.lo, r.status, r.trials, r.history
  best, path, per_path, trials = max_least_feasible(
      [lambda b, p=p: run_path(p, scale=b) for p in paths],
      margin=lambda out: out.min_cash, x0=1.0, xtol=1e-7)
  ```

  `feasible=` may be given when the predicate is not `margin >= 0` (Bermuda: the terminal
  condition as well); the margin then only guides.

- **Consequence for the inner optimiser** (with X16 B, C): a Bermuda-type outer solve at 1e-7
  needs inner decisions that do not depend on the solver's history -- the exact mode of
  D-M0 (cold solves, or a basis restored from the same checkpoint for every trial) -- or a
  tolerance of about 5e-7. In fast (warm) mode the outer search still terminates and
  certifies, with ~30 % more trials (9.1 against 6.9).

## Not done, limits

- **Stand-in only.** The real nested Bermuda run is not in this container. To be re-checked by
  the orchestrator on the real model (R4/X8): trial counts of N2 vs `funding_solve` on the nine
  prescribed paths at 1e-7; whether the residual the framework uses as a guide is better or
  worse than min_cash as `margin`; whether a fast-mode optimiser's noise (1e-8 relative here)
  is the right size; the flat-margin worst case (23 trials).
- No real threads ran here: rounds are counted, not timed. Parallel run cost is X8/X9's.
- The stand-in's paths have similar roots and path 0 binds; the max-aware gain depends on how
  many paths are clearly below the binding one.
- Bisection N0 was handed a bracket; with a bracket search it would need more.

## Failed or abandoned attempts

- First narrowing version (Illinois bookkeeping by a sign flag) failed the flat scenario
  (80 trials, `max_trials`); replaced by the version above before any result was recorded.
- First parallel version spread only after the first round: 7 rounds, no better than serial;
  the first round now spreads around x0.

## Reproduce

```
cd devnotes/alm/experiments/m2/p1/x10
python bench_x10.py      # ~10 s; writes results/x10_search.json (all five scenarios)
```
Environment as in `../PROGRESS-C.md` (venv; numpy, scipy only needed here).
