*Returned by the experiment agent; saved verbatim by the orchestrator.*

## X-PREM: solver interface checked on premium calibration

The experiment is finished. **REPORT.md was not written**: the file tool refuses report `.md` files for subagents, and I did not work around that. The full report is below so you can save it as `/home/user/lifelib/devnotes/alm/experiments/x-prem/REPORT.md`. Everything else is in place:
- Code, raw JSONL and `rerun.sh` are in `/home/user/lifelib/devnotes/alm/experiments/x-prem/`.
- Builds are in `/home/user/alm_build/x-prem/`: `b313i` is the final 3.13 export and compiled model, `b314t` is the 3.14t compiled model, `inputs/` holds the CSVs and points.
- `./rerun.sh` reproduces every headline number in about 9 minutes. It has groups A–D, each under 3 minutes for `quiet-run`; `./rerun.sh table` prints the table.
- Expect one FAILED row in `rerun.sh table`: CalibK with 2 workers. That failure is deliberate; it shows the lock rule.
- Nothing was edited in modelx, modelx-cython or the lifelib library. Nothing was committed, and nothing was installed into the shared venvs.

---

# X-PREM — solver interface checked on premium calibration

**Status:** 2026-12-01, wave 1, unmodified baseline (modelx `pr/collect-5`, modelx-cython `pr/collect-10`).

**Where things are:** code and raw JSON in this directory; builds in `/home/user/alm_build/x-prem/`. `./rerun.sh` reproduces every headline number in about 9 minutes (groups A–D, each under 3 minutes under `quiet-run`).

**How to read the numbers:**
- Numbers marked "locked" were taken under `quiet-run`, at load 2.0–3.2, while other agents were still building. Read the **ratios**; the absolute times are for the orchestrator's quiet rerun.
- Numbers marked *prov.* were not taken under the lock.
- `results/compiled_timing.jsonl` (unlocked, load 8–10, earlier build) is provisional only.

## Workload

**Model.** `model.py` reads `Term_US_SEC`'s 60 projection formulas from the library (not edited there) and replaces four of them. Two variants:
- **AFFINE:** every premium is `x` × a reference schedule. The jump ratio J does not move with `x`, so the cash flows are affine in `x`.
- **NONAFFINE:** `x` is the level rate per 1,000. It moves J, which moves:
  - the shock lapse (the product's own J buckets, a step function);
  - M(1), on points without an override.
  
  NONAFFINE also adds a minimum premium and a capped first-year commission.

**Targets.** Three, each calibrated separately:
- **MARGIN:** PV(profit) = 5% × PV(premium), discounted at 8%;
- **IRR:** IRR = 10%;
- **NPV at hurdle:** NPV at 10% = 0.

**Points.** 1,000 generated new-business points:
- ages 35–65, M/F, four classes, plans T10/T20/T30, four modes, face 100k–2M, at most 720 months;
- 18 rating cells (age band × sex × plan);
- a per-point bracket comes from the table; `xtol` is 1e-9.

## Recommended interface (`premsolve.py`, generic, pure Python)

```python
root(f, lo, hi, *, xtol, ftol=None, maxiter=100) -> RootResult  # Brent; never raises
root_affine(f, x0, x1, *, check=True)      # 2 evaluations + closed form + 1 check
roots(F, lo[], hi[], *, xtol, ftol=None)   # independent roots in lockstep; F batched
root_item(space, key, output, lo, hi, release=True)  # solver evaluates and deletes trial items
irr_bracketed(npv, lo, hi)                 # IRR, saturated outside [lo, hi]
RootResult: x, fx, status, evaluations, bracket, fbracket; .value() raises SolveError; .as_tuple()
status: converged | jump | no_sign_change | max_iter | affine_check_failed
```

- `f` can be any callable: a bound Cell, a lambda, or a callable object.
- With `ftol=None`, a result is flagged **jump** when the bracket has collapsed but |f| is still above 1e-7 × max(|f(lo)|, |f(hi)|). That means the residual is discontinuous there and no premium meets the target.

**Worked snippets for cases 1–3:**

```python
# case 1: Calib[idx], collected over idx; child Space Trial[prem] inherits the projection
def trial_residual(p): return Trial[p].residual()
def solve(): return solver.root(trial_residual, bracket_lo(), bracket_hi(),
                                xtol=root_xtol, ftol=root_ftol).as_tuple()
def premium(): return solve()[0]
Calib.set_collect(over={'idx': 'points'}, outputs=lambda: {'individual': {
    'premium': premium(), 'fx': solve()[1], 'status': solve()[2], 'evaluations': solve()[3]}})

# case 2 (a script today): one root per rating cell, residual summed over its members,
# each trial item released
r = root(lambda x: sum(resid(PricingS, i, x) for i in members[c]), 0.2, 60.0, xtol=1e-9)

# case 3: Book.scale() over the cached book-level collect
def book_residual(s):
    r = PricingS.collect(s).sum
    return r.pv_net_cf - target_margin * r.pv_premiums
def scale(): return solver.root(book_residual, scale_lo, scale_hi, xtol=root_xtol).as_tuple()
```

## What works on the baseline

| Where the unknown lives / call shape | live | export | compiled | inside a formula | iterates left |
|---|---|---|---|---|---|
| (i) Space parameter, script `root_item(PricingS, (i,), …)` | ok | ok | ok | no (live: `TypeError: 'Namespace' object does not support item deletion`) | none (deleted) |
| (i) child Space of a collect item, `Calib.collect()` | ok | ok | ok; ran with 2/4 workers, scaled 1.24× | **yes** | released with the item |
| (i) one-element collect `PricingK.collect(idx, p)` | ok | ok | ok, 1 worker only | yes | every iterate's result, kept durably |
| (ii) Reference, new item per trial (script) | ok | ok* | ok* | no | none |
| (iii) Cells parameter `p` on every Cell (`CalibC`) | ok | ok | ok, workers ok | yes | inside the item |
| (iv) affine shortcut | ok | ok | ok | yes | 3 evaluations |
| bound Cell / lambda / `Output` object | ok | ok | ok | yes | — |

\* Only with a new item or instance per trial. On an export instance that already exists, reassigning the Reference is silently ignored: the toy probe then returned `no_sign_change`, with an error of 0.556.

**Facts behind the table:**
- **A cached Cell that contains a lambda is not demoted on this branch.** Its `_f_` formula is a `cfunc` holding a Python closure, its public entry is `cpdef`, and it is typed `double` (see `_mx_admission.json`). Only an *uncached* Cell with a closure keeps a Python public method.
- **Call overhead per residual evaluation, on a cache hit:** bound Cell 79 ns; `lambda p: trial_residual(p)` 103 ns; `lambda p: Trial[p].residual()` 292 ns; `Output` 383 ns. A projection costs about 100 µs, so the shape of the call does not matter.
- **The Cells-parameter form needs rewriting beyond the signatures:** once every Cell takes `p`, a bound Cell no longer fits the solver (`npv_at` needs `p`), so the IRR formula needs a closure over `p`.
- **Export defect 1:** a keyword *name* that equals a Reference name is rewritten. `isclose(a, b, abs_tol=abs_tol)` becomes `self.abs_tol=self.abs_tol`, and the package fails to import with a SyntaxError. Reproducer: `probe_baseline.py`.
- **Export defect 2:** `space[(x,)]` binds the parameter to the tuple in an export but unpacks it in live modelx.
- **More than one worker with CalibK** raises `ValueError: collect of CalibK with 2 workers: the Reference PricingK is a Space without a lock`. Locking PricingK would serialise every projection.
- **No per-key release of collect results in live modelx.** After 40 distinct arguments all 40 results are held; only `clear_items()` releases them.

## Numbers

Compiled 3.13 rows are locked, pinned to core 0, 7 repeats; times are min / median ms per point.

| Case / shape | n | ms/pt min | median | evaluations mean / max | status |
|---|---|---|---|---|---|
| 1 NONAFFINE, script `item` (i) | 500 | 0.818 | 0.921 | 8.27 / 42 | 480 converged, 20 jump |
| 1 `ref` (ii) | 500 | 0.847 | 0.884 | same | same |
| 1 `calib` (child Space in a collect item) | 500 | 1.777 | 1.801 | same | same |
| 1 `calibk` (one-element collect) | 500 | 0.966 | 0.994 | same | same |
| 1 `calib_item` / `_lambda` / `_object` | 500 | 0.971 / 1.395 / 1.371 | 1.142 / 1.533 / 1.558 | same | same |
| 1 `calibc` (iii; hash caches instead of dense) | 30 | 18.9 | 22.0 | 6.97 / 10 | all converged |
| 1 AFFINE, Brent / `root_affine` | 500 | 0.606 / 0.544 | 0.747 / 0.567 | 3.99 / 3.00 | all converged |
| 1 target NPV(10%) = 0 | 300 | 1.341 | 1.423 | 7.32 / 36 | 296 converged, 4 jump |
| 1 target IRR = 10% | 300 | 3.542 | 4.155 | 17.6 / 59 | **25 converged**, 112 jump, 163 no sign change |
| 1 lockstep `roots` over `PricingV.collect` | 200 | 5.451 | 5.884 | 53 batched calls | 193 converged, 7 jump |
| 2 rating cells: lockstep / one root per cell | 500 | 1.214 / 0.746 | 1.297 / 0.773 | 12 batched calls / 3,746 projections | 18 converged |
| 3 book: Brent / affine | 500 | 0.358 / 0.298 | 0.385 / 0.305 | 4 / 3 | converged |
| export: `item` / `calib` / `calibk` | 40 | 29.7 / 28.7 / 27.8 | 31.9 / 31.6 / 29.7 | 6.95 | all converged |
| 3.14t `calib`, 1 / 2 / 4 workers | 1,000 | 1.115 / 0.899 / 0.898 | 1.182 / 0.963 / 0.948 | 8.25 | 959 converged, 41 jump |
| 3.14t `calibc`, 1 / 4 workers | 60 | 20.1 / 7.47 | 20.2 / 7.79 | 7.10 | all converged |
| 3.14t book, 1 / 4 workers | 1,000 | 0.383 / 0.148 | 0.408 / 0.156 | 4 | converged |

**Live (*prov.*, 3 points, load 13–16):** about 210 ms a projection inside collect, about 610 ms through public items.

**Memory:**
- Calibrating 1,000 points through `Calib.collect`: RSS 73 → 77 MB, and no trial item is alive afterwards.
- Trial items kept instead of released:
  - compiled: about 316 KB each (1,624 items added 513 MB);
  - live: about 21.5 MB each (24 items added 516 MB, *prov.*).
- `calibk` keeps 8,247 iterate results (+11 MB).
- When a solved item is deleted rather than released by collect (the lambda, object and bound-Cell shapes), its trial items wait for Python's cycle collector: peak RSS reached 160–190 MB.

**Parity:**
- The residual's parts are bit-equal across live, export and compiled (450 values).
- Calibrated premiums are bit-equal:
  - across every scalar shape (1,000 points);
  - export against compiled (100 points, all configurations);
  - live against compiled (3 points).
- Lockstep premiums agree within 1.8e-9.

**Independent verification.** Each premium was re-projected on a fresh instance through `PricingR`, with PVs recomputed in numpy (not with the model's PV Cells or the solver):
- margin within 1.2e-10 of target (NONAFFINE) and 2.5e-15 (AFFINE);
- NPV / Σ|cf| at most 1.2e-10;
- IRR within 2.9e-10 on the converged points.

## Findings that shape the interface

1. **Discontinuity is normal for a priced product, so a `jump` status is mandatory.** For 41 of 1,000 NONAFFINE points (4.1%), no premium meets the 5% margin. Where J crosses a bucket edge the margin jumps by 0.3–6.9 points (median 4.2; `results/jumps.json`). With `xtol` alone, Brent reports these points as converged. They cost a median of 34 evaluations.
2. **An IRR target is ill-posed on this product.** The profit signature runs − + − +: 88 of 100 points have at least two sign changes, so NPV is not monotone in the rate (`results/irr_signature.json`). Only 25 of 300 roots converge. NPV at the hurdle is well posed and is the formulation to recommend.
3. **The affine shortcut takes 3 evaluations**, against 4 for Brent on the same affine residual and 8.3 for the non-affine one. A failed affine check costs 3 more evaluations before falling back.
4. **Lockstep over a fixed collect domain loses.** Its cost is the *maximum* number of iterations times *every* point (53 × 200), not the mean. For rating cells, lockstep needed 6,000 projections against 3,746 solving one cell at a time.
5. **Only the in-item solve (a child Space of the collect item) is a cached Cell, inside the model, parallel and released.** Single-threaded it costs 2.2× the script loop, and it scales only 1.24× from 1 to 4 workers. For comparison, the Cells-parameter form scales 2.7× and the book collect 2.6×. The cause was not isolated.

## Platform features that would be needed

- **P1 `Space.evaluate(*args, outputs=)`:** from inside a formula, evaluate a private, uncached item at one argument and release it on return. Semantically, a collect over one coordinate without the durable cache and without the lock rule for workers.
- **P2 collect cache control:** `collect(..., cache=False)` or `Space.collect.clear(*args)`.
- **P3 domain as an argument:** collect over a subset, such as the members of a rating cell or the roots not yet converged.
- **P4 export fixes:** the keyword-name rewrite and the 1-tuple key.

## Where premium calibration differs from "one expensive root per path"

- There are thousands of cheap roots, about 0.1 ms a projection compiled. Per-root overhead, release of trial items and parallelism *across roots* dominate.
- Residuals are sums over groups that depend on the argument, which needs P3.
- Residuals are discontinuous because of product rules, and a target can be ill-posed. Results must therefore carry status and residual and never raise inside `collect`.
- The affine fast path matters.
- A root can sit inside the residual (an IRR inside a premium solve).
- Brackets come per model point from data.

Suggested reconciliation: one core (`root`, `least_feasible`) plus a batched entry point whose evaluation domain can shrink, which needs P3.

## Not run / uncertain

- **Live** numbers cover 3 points at load ≥ 13.
- **Case 4 (two unknowns)** was not built. `roots` covers independent unknowns only; a coupled 2×2 system needs a Newton/Broyden entry point.
- **The 3.14t build** predates the `irr_bracketed` formula, so IRR was not timed there.
- **The child-Space slowdown and its poor scaling** are measured, not explained.
- **Non-affine features** (commission cap, minimum premium, M(1)) were not isolated one by one.
- **Case 3 non-affine:** a single level rate across the whole book returned `no_sign_change` because the book bracket stops at 5 per 1,000.
- **Locked numbers** were taken at load 2–3.2, not on a quiet machine.

---

**Files in `/home/user/lifelib/devnotes/alm/experiments/x-prem/`:**
- core: `premsolve.py` (solver core), `test_premsolve.py` (8 tests pass), `model.py` (pricing model; `write_points()` writes the inputs), `model_refs.py`, `build.py` (export and compile);
- measurement: `bench.py`, `verify.py`, `parity.py`, `overhead.py`;
- probes: `probe_shapes.py`, `compile_toy.py`, `probe_baseline.py`, `jumps.py`, `irr_signature.py`;
- run scripts: `rerun.sh`, plus `run_*.sh` and `diag_workers.sh`;
- `results/*.jsonl` and `results/*.json`. The headline numbers are in `results/rerun_A`–`rerun_D.jsonl` and `results/rerun_overhead.json`.
