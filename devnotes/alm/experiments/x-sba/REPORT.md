*Returned by the experiment agent; saved verbatim by the orchestrator.*

# X-SBA report: t0 SBA funding slice and solver, on the unmodified baseline

**REPORT.md was not written.** The file tool refuses report `.md` files from a subagent. This message is the full report; please save it as `/home/user/lifelib/devnotes/alm/experiments/x-sba/REPORT.md`. The generated tables are in `results/analysis_tables.md`, and all raw JSON is in `results/`.

**Labels.** Timings marked **[L]** were taken under `/home/user/alm_build/quiet-run`. Load at lock entry was still 1.8–4.8 on 4 cores, because other agents kept running non-timing jobs. Every other number is provisional. `rerun.sh` reproduces the headline numbers in about 2.5 minutes from the built artifacts and prints a table. I checked it end to end.

**Premium calibration** was dropped, as you instructed.

## What I built
All files are in `/home/user/lifelib/devnotes/alm/experiments/x-sba/`. Builds are in `/home/user/alm_build/x-sba/`.

- **`solverlib.py`**: two solvers, with 27 unit tests passing (`test_solverlib.py`).
  - `least_feasible`: bisection with bracket checks.
  - `root`: Brent (secant or inverse-quadratic steps, bisection fallback). Short steps are lengthened to the tolerance, so the final bracket is sign-certified.
- **`sbadata.py`**: the nine paths, built per R1 §2. Each is the forward-implied future spot curve plus an additive shift:
  - ramp to year 10, or to year 5 and back;
  - anchors at 1y/10y/30y, linear between them, flat outside, no floor;
  - the (g)–(i) anchor triples are placeholder parameters.
- **`sbakernels.py`**: per-path unit economics.
  - Receipts `R[u,i]`, sale values `V[u,i]` (one matrix product with a 601×841 discount table) and duration rows.
  - D&D survival is applied to receipts and to sale values. It is not applied to the t0 value or to purchase prices.
  - Reinvestment buckets of 36, 120 and 240 months are issued every month. With the 5,000-bond book that makes 6,800 instruments over 600 months.
- **Strategies:**
  - **certified**: fixed-priority allocation and sales by maturity, proportional cost, fixed buffer;
  - **homogeneous**: opening = b × book mix, pro-rata sales;
  - **lots**: certified, but in whole lots, with a 1% cost;
  - **rebalancing overlay**: annual check of portfolio duration against 9y ± 1y; a pro-rata sale is reinvested in the 36- or 240-month bucket. This is the R1-mandated sale.
  - `step` parameter: trades and the test happen monthly (1) or annually (12).
- **modelx model** (`sbamodel.py`, `cells/`): `Data`, `Path[k]`, `Trial[k,b,strat,dummy]`, plus the variants `Trial2`, `PathH` and `TrialH`.
  - The trial is a monthly recursion in Cells: cash accrual, receipts, liability payment, sales or reinvestment.
  - Predicate: no borrowing, i.e. `min liq_pre ≥ 0` over test months. `liq_pre` is cash plus (1 − c) × the value of all holdings, before trades.
  - Residuals: `min_liq`, and the deflated `min_dliq`, which has the same sign.
- **`oracle.py`**: an independent plain-Python replay with its own curve code and per-flow pricing.
- **Active instruments** on path a at b*, months 1/120/240/480: certified 3,742 / 2,788 / 1,347 / 55; homogeneous 5,000 / 3,809 / 2,526 / 105. The book runs off. The kernels still process all 6,800 columns every month, so cost per month does not fall as it runs off.

## How the nest was expressed
Probes are `probe_nest.py`; results are in `results/probe_nest.json`.

| Expression | Works? | What it leaves cached |
|---|---|---|
| **E1**: `Trial` collected over a one-element domain `(0,)`; `Trial.collect(k, b, strat)`; `path = Path[k]` from the Space formula | Yes, in live, export and compiled | One small result per trial: 5.2 KB live (graph edges included), about 1 KB in export (two dict entries). `Path[k]` caches are durable. |
| **E1b**: the solver inside the Cell `Path[k].solve(strat, method)` | Yes, in all three runtimes | `del Path[k]` clears that path's trial results and also every dependent Cell, including the answer. |
| **E2**: `Trial2` collected over k, with b passed as a tuple (all paths solved in lockstep) | Yes, and on 3.14t with 4 workers | All 9 paths stay alive for the whole solve. Converged paths are still evaluated, because the domain cannot depend on the arguments. |
| **H**: path data private to `PathH.collect(k)`, passed to `TrialH` as an identity-hashed handle object | Yes | The handles escape through `TrialH`'s cache keys, so every path is retained until the cache is cleared. |
| `Path[k].Trial.collect` | No | `AttributeError: Attribute 'collect' is not in space <DynamicSpace …Path[1].Trial>` |
| Passing the private item to `Trial.collect(_self, …)` | No | `RuntimeError: A cached external formula cannot take a temporary Collect ItemSpace argument` |
| Durable `Trial[...]` ItemSpaces (no collect) | Yes | The whole trial, about 33 MB each, unless deleted |

## H5: certified strategy and bisection
Grids per path, around the answer b*:

- coarse: 31 points on [0, 1.5 PV];
- ±5%: 41 points;
- fine: ±1e-4 at 1e-6 spacing (201 points);
- wide: ±1% at 1e-4 spacing.

Bisection at rtol 1e-6 from the bracket [0, 1.5 PV(liabilities)] takes **23 trials** on every path (2 bracket checks + 21 bisections).

| Case | Book | Fine-grid switches (max) | (bisection − least grid point) / b | Brent on `min_dliq`, trials mean / max |
|---|---|---|---|---|
| cert_lin, cert_kink, cert_rebal, cert_kink_annual | 500 | 1 | 0 | 7.7–8.0 / 9 |
| cert_kink | 5000 | 1 | 0 | 8.4 / 9 |
| lots | 500 | **15** | **1.0e-4** | 14.3 / 20 |

**Verdict: H5 holds for the certified cases.**
- On 9/9 paths, for every certified variant, the predicate switches once, and bisection returns exactly the least feasible grid point.
- The oracle confirms b* feasible and b*(1 − 1e-6) infeasible on 9/9 paths in all 10 solves (8 cases at 500 bonds, 2 at 5,000). The maximum model–oracle difference in `min_liq` is 1.4e-14 relative to b*.

**Lots break it.**
- Bisection misses the least feasible point by up to 1e-4.
- On 3 paths, 33–65 fine-grid points *above* b* are infeasible.

**Rebalancing did not break monotonicity** on any grid (hom_rebal at 500 and 5,000 bonds, cert_rebal at 500). This is empirical only; I have no proof for this class. It raises the worst-path requirement by +0.5% (certified) and +1.1% (homogeneous).

## H6: homogeneous strategy and secant
Shape of the residual near b*:
- `min_cash` is flat at 0 on the feasible side, so a secant cannot use it.
- `min_liq` has one-sided slopes that differ by up to 4×.
- `min_dliq` is near-linear: the left/right slope ratio is 0.90–1.01.

| Approach (500 bonds, 9 paths) | Trials to a certified 1e-6 bracket |
|---|---|
| Bisection | 23 |
| Brent on `min_dliq`, cold bracket | 7.7 (max 9) |
| Brent, warm bracket (±2% around an estimate that is 1% off) | 5–6 (hom), 5–7 (hom_rebal, certified) |
| Secant from two feasible points | Error 2.5e-5 to 1.3e-4; idealised hom0, base path: 4.8e-7 |

**Verdict: H6 fails as stated.** Three trials are enough only in the idealised case: base path, zero spreads, no cost, where the residual is exactly affine (slope ratio 1.0000). Realistic cases need 5–6 trials warm and about 8 cold.

## R1 items
1. **Path construction:** done; the (g)–(i) anchors are placeholders.
2. **Rebalancing:** done; monotone on these grids.
3. **D&D haircut on receipts and sale values:** done.
4. **Per-path requirements:** kept as outputs (`results/solves/*.json`). With 5,000 bonds, certified, base = 3.2635e9 and worst = 3.3788e9 (g_twist; c_up 3.3787e9).
5. **Annual instead of monthly test:** b* is 0.12–0.52% lower per path; the worst path is −0.22% (certified) and −0.12% (homogeneous).

## H7: memory
5,000 bonds (6,800 instruments); fresh process per row. Peak RSS in MB.

| Runtime / mode | 5 trials per path | 40 trials per path | Arrays still alive |
|---|---|---|---|
| Baseline: 1 path, 1 trial | 299–317 | — | — |
| Plain collect | 880 / 858 | 897 / 879 | 9 paths, 613 MB |
| Collect + `del Path[k]` | 351 / 341 | 357 / 347 | 0 |
| Handle | 884 / 855 | 896 / 869 | 613 MB |
| Handle + clear | 351 / 334 | 359 / 343 | 0 |
| Lockstep | 876 / 858 | 875 / 845 | 613 MB |
| Durable ItemSpaces, 2 paths only | 576 / 537 | **3215 / 2827** | grows with trials |
| Durable ItemSpaces + del | 359 / 349 | 371 / 554* | 0 |

Pairs are live / export. \*Allocator retention; no tracked arrays were alive.

**Verdict: H7 fails with plain collect and holds with explicit driver deletes.**
- Memory does not depend on the number of trials: residue is about 1–5 KB per trial.
- But every path's unit-economics matrices stay cached.
- With `del Path[k]` after copying each answer, peak memory is one path plus one trial.

**Smallest platform feature that would fix it (a sketch; I did not implement it): frame-scoped nested results.** A formula inside a private collect item may call `X.collect(...)` with arguments that the frame owns, which is today's `RuntimeError`. Such a result is:
- evaluated serially;
- cached only in that frame;
- kept out of X's durable cache, with its dependency edges inside the frame;
- released together with the item.

Usage would look like:
- `Trial.formula = lambda path, b, strat, dummy: {'refs': {'path': path}}`
- `Path.requirement = least_feasible(lambda x: Trial.collect(_self, x, strat).sum.min_liq >= 0, …)`
- `BEL = Path.collect(strat)`: 9 durable floats, peak = 1 path + 1 trial, with no driver code.

A larger alternative is `collect` on child Spaces of ItemSpaces.

## Time [L]
taskset -c 0, 7 fresh-process repeats, loads 1.8–4.8.

| | Live | Export | Compiled |
|---|---|---|---|
| Trial, certified, ms (min / median) | 32.7 / 45.1 | 13.4 / 19.0 | 11.5 / 17.4 |
| Trial, homogeneous, ms | 28.9 / 35.3 | 7.8 / 9.3 | 7.1 / 8.5 |
| 9-path solve, certified bisection, s (min / median) | 15.7 / 16.6 | 9.3 / 11.0 | 9.4 / 10.1 |
| 9-path solve, homogeneous Brent, s | 4.7 / 5.6 | 3.4 / 3.6 | 3.3 / 3.6 |
| Share of time in shared preparation (bisection / Brent) | 19% / 52% | 27% / 76% | 28% / 77% |

- **Workload:** 207 trials for the certified bisection solve and 67 for the homogeneous Brent solve.
- **Per path:** shared preparation is about 0.3 s per path. A path takes about 1.1 s with bisection and 0.4 s with Brent (compiled).
- **Runtime ratios:** compiled is roughly equal to export, because the kernels dominate; live is 2–4× slower.
- **W3 budget** (≤ 10 s, ≤ 1 GB) is met by export and compiled with `del Path[k]`.
- **Lockstep on 3.14t** (GIL off): 7.5 s on 1 worker vs 2.7 s on 4 workers, **2.8×**.

**What the compiler typed** (`_mx_admission.json`):
- native `double` with dense caches: `cash`, `cash_before_trades`, `liq_pre`, `receipts`, `mv_pre`, and the `min_*` cells;
- `object` with dict caches: `qty`, `trades`;
- `Path.solve`: a cfunc returning `object`. Its lambdas were compiled as a Cython closure, **not demoted** to a Python method in this build. Each predicate call is still a Python-level `Trial.collect`.

## solverlib interface
- **Signatures:** `least_feasible(pred, lo, hi, *, xtol=0, rtol=0, maxiter=200, check_bracket=True)` and `root(f, lo, hi, *, xtol=0, rtol=0, maxiter=200, f_lo=None, f_hi=None)`.
- **Result:** `Result(x, lo, hi, nfev, iterations, converged, history)`.
  - `hi` is the feasible end (f ≥ 0); `lo` is the other end.
  - Width is at most `xtol + rtol·|hi|`. An exact zero gives a zero-width bracket.
- **The callable:** any deterministic callable of one float, for example `lambda b: Trial.collect(k, b, strat).sum.min_liq >= 0`.
- **Caching:** the solver caches nothing. modelx caches each distinct iterate durably, and there is no per-key release.
- **Passing it to a model:** pass `solverlib` as a *module* Reference. A function assigned to a Space becomes a Cells.

## Platform gaps
Each has a reproducer in `probe_nest.py` or `probe_export.py`.
1. `collect` is not available on a child Space of an ItemSpace.
2. A private collect item cannot be passed as an argument to a cached call.
3. A single collect result cannot be released; `clear_items()` drops them all. Exports have no public clear (only a private dict) and no invalidation.
4. The domain cannot depend on the other arguments ("declaration … is stale"), and an empty domain raises `ValueError`.
5. `del Path[k]` also clears the answers that depend on it.
6. Export bug: a keyword argument named like a Reference is rewritten. `scale(2.0, rtol=rtol)` becomes `self.rtol=self.rtol`, a SyntaxError on import.
7. The export's collect cache keeps two entries per key.
8. Compiler: a 2-D array Cell that is read from another Space is typed `const double[:, :]`.
   - A row passed to a NumPy kernel is then a memoryview, so the compiled model fails with `TypeError: only integer scalar arrays can be converted to a scalar index`. The export works.
   - Workaround: set `return_type: object` in the spec.
   - `unit_pvtau` is still typed this way; it only works in the compiled build because `@` accepts the buffer.
9. The mx2cy trace sample (34 trials) was OOM-killed at 2.4 GB; I cut the sample to 12 trials.

## Failures, what was not run, uncertainties
- **Earlier results discarded.** I discarded the results from my first model, which had perfect-foresight paths, after the R1 change; they are in `results/superseded_v1/`.
- **Durable-ItemSpace runs limited.** They ran on 2 paths only, because of shared-memory OOM kills.
- **Machine still loaded:** the lock held off other timing runs, but loads were 1.8–4.8 throughout.
- **Not run:**
  - a monotonicity proof for the rebalancing strategy;
  - graded spreads, unsellable and limited-basis assets, and spread calibration to market value (R1 G3/G4/G11/G12);
  - compiled lockstep, and W5 nesting.
- **Synthetic data:** requirement levels are synthetic; only the mechanics and the ratios carry over.
