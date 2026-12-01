*Returned by the experiment agent; saved verbatim by the orchestrator.*

## X-COST report

I could not save the REPORT.md file: the subagent harness refuses to let me write report `.md` files. The full report is below; please save it as `/home/user/lifelib/devnotes/alm/experiments/x-cost/REPORT.md`. Everything else is in place:
- **Experiment directory:** `/home/user/lifelib/devnotes/alm/experiments/x-cost/`, holding `src/`, `results/`, `cost_model.py`, `make_unit_costs.py`, `summarize.py`, `measure.sh` and `rerun.sh`.
- **Builds:** `/home/user/alm_build/x-cost/`.
- **Repositories:** no edits to modelx or modelx-cython, no commits.

---

# X-COST — unit costs on this machine and a parametric cost model (H3, H8, H9)

## Method and environment
- **Machine:** 4-core Xeon @ 2.10 GHz VM, 15 GB. Runtimes: CPython 3.13.18 (GIL on) and 3.14.6t (GIL off, checked in every run). Cython 3.3, baseline branches.
- **Lock:** every reported number was taken under `/home/user/alm_build/quiet-run`, with each locked run under 3 minutes.
  - Other agents' builds still ran, so the load at lock start was 1.4–6.0. It is stated for each number.
  - An earlier unlocked series ran at load 5–16 and was up to 3x slower. It is in `results/provisional/` and not used.
- **Repeats:**
  - Single-thread runs: `taskset -c 0`.
  - dv01 on 3.14t: 1/2/4 workers, unpinned, 7 fresh-process rounds per configuration.
  - Micro-benchmarks: 9 repeats; inner trial: 7.
  - All numbers are medians.
- **Builds** (`/home/user/alm_build/x-cost/`): `dv01`, `dv01-313`, `ext-{ft,313}` and `xcost-{ft,313}`.
- **Sources** (`src/`):
  - kernels in Cython pure-Python mode, each with a `.pxd`: `xc_boundary.py`, `xc_bond.py`, `xc_caller.py`;
  - the probe model `xcost_model.py`;
  - the benchmarks `bench_*.py`;
  - `bond_oracle.py`, a numpy oracle written separately from the kernel.
- **Rerun:** `rerun.sh` reproduces the headline numbers in about 5 minutes (estimated, not timed). Run it alone: it does not take the lock itself.

## 1. dv01 baseline
Workload: 1,050 policies, path 1, years 0–2, 39 valuations per policy.

The remaining months at the three closes are 480, 468 and 456. That makes **18,252 valuation policy-months per policy**, the denominator for µs/policy-month below; Actual's ~25 months are left out.

| Runtime | Route | Workers | Wall s, median [min] | ms/policy | µs/policy-valuation | µs/policy-month | Peak RSS | Load |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 3.14t | Direct | 1 | 9.05 [8.62] | 8.62 | 221 | 0.472 | 253 MB | 1.5–3.1 |
| 3.14t | Collect | 1 | 7.97 [7.44] | 7.59 | 195 | 0.416 | 165 MB | 1.4–2.9 |
| 3.14t | Collect | 2 | 4.61 [4.28] | 4.39 | 113 | 0.241 | 171 MB | 1.4–2.8 |
| 3.14t | Collect | 4 | 2.79 [2.69] | 2.66 | 68 | 0.146 | 173 MB | 1.4–2.8 |
| 3.14t | Direct | 2 | 5.51 [5.21] | 5.25 | 135 | 0.288 | 323 MB | 1.6–2.7 |
| 3.14t | Direct | 4 | 3.30 [3.06] | 3.14 | 81 | 0.172 | **1,014 MB** | 1.6–2.8 |
| 3.13 (pinned) | Direct | 1 | 8.81 [8.52] | 8.39 | 215 | 0.460 | 201 MB | 1.8–4.0 |
| 3.13 (pinned) | Collect | 1 | 8.08 [7.43] | 7.70 | 197 | 0.422 | 141 MB | 1.7–4.0 |

**H8 holds for dv01 Collect: 2.86x from 1 to 4 workers** (ratio of medians).
- The per-round paired ratios were 2.30, 2.35, 1.93, 2.88, 3.13, 3.07 and 2.67 (median 2.67).
- The three below 2.5 came from the rounds with the highest load (2.4–2.8).
- Direct reaches 2.74x, but its peak RSS grows to 1 GB at 4 workers.
- The asset pass-1 half of H8 was not run (it is X-UNIT's).

**Parity:**
- Single-worker runs are bit-equal across 3.13/3.14t and both routes (DV01 total 129,960.616141).
- Collect at 2 and 4 workers differs by up to **1.3e-7 relative** on one of the 72 DV01/CS01 entries. That entry is a difference of two PVs, and it exceeds the protocol's 1e-7.

## 2. Boundary cost (H3)
1e6 calls per sample, ns per call (median), each cell shown as 3.14t / 3.13.

| Shape | cimport C call | compiled Cell | exported Python | Saved by cimport |
|---|---:|---:|---:|---:|
| `f_dd(double, double) -> double` | 7.0 / 3.2 | 62 / 38 (with `float()`: 74 / 28) | 48 / 45 | 55 / 35 |
| `f_mv(double[::1] x, out)`, length 16 | 23 / 9.9 | **385 / 280** | 348 / 243 | **362 / 270** |
| `rec.value(t)` (ccall method) | 3.3 / 3.0 | 38 / 29 | 51 / 47 | 35 / 26 |
| `rec.a` (typed attribute) | 0.7 / 0.6 | 39 / 19 (with `float()`: 23 / 11) | 30 / 28 | 38 / 18 |
| `make_rec(...)` returning a record | 21 / 14 | 115 / 60 | 88 / 79 | 94 / 46 |

- The empty loop costs 0.6 ns per iteration in C. In exported Python it costs 48 / 38 ns, so the exported column includes the loop itself.
- Load at lock start: 6.0 for 3.14t, 2.3 for 3.13.

**Generated C** (full excerpts in `results/generated_c_excerpts_314t.txt`). The Reference `bx` is typed `object`, so the compiled Cell boxes the argument and dispatches the call by attribute name:
```c
__pyx_t_5 = __pyx_v_self->bx;  __pyx_t_6 = PyFloat_FromDouble((1e-9 * __pyx_v_i));
PyObject *__pyx_callargs[3] = {__pyx_t_5, __pyx_t_6, __pyx_mstate_global->__pyx_float_1_0};
__pyx_t_4 = __Pyx_PyObject_FastCallMethod((PyObject*)__pyx_mstate_global->__pyx_n_u_f_dd, ...);
__pyx_t_6 = __Pyx_PyNumber_InPlaceAdd_object_object(__pyx_v_s, __pyx_t_4);  /* accumulator inferred as object */
```
- The record attribute is read with `__Pyx_PyObject_GetAttrStr(__pyx_v_r, __pyx_n_u_a)`.
- Arrays arrive as Python objects, so the callee acquires a buffer on every call (≈200–520 ns).
- The cimport caller instead gets:
  - a direct pointer call, `__pyx_f_11xc_boundary_f_dd(...)`;
  - a vtable call for the method;
  - a plain field load for the attribute, `__pyx_v_r->a`.

**H3 on a W3-shaped inner trial.** The trial runs off N bonds over 600 months, with pro-rata sales against liability outgo.
- Monthly unit receipt and value matrices are shared by all trials on a path.
- Each month makes 3 kernel calls with array hand-off.
- The compiled Cells' results are bit-equal to a native C loop doing the same arithmetic.

| N (runtime) | native C, µs/month | C + new retained array per month | compiled Cells | exported Cells | boundary ≈ 3 × `f_mv` | boundary share |
|---:|---:|---:|---:|---:|---:|---:|
| 5,000 (3.14t) | 7.5 | 23.0 | **32.5** | 25.7 | 1.16 µs | **3.6%** |
| 5,000 (3.13) | 7.4 | — | 30.9 | 20.7 | 0.84 µs | 2.7% |
| 1,000 (3.14t) | 1.4 | 2.0 | 7.8 | 8.9 | 1.16 µs | 14.9% |

**H3 holds at W3 size (3–4%, below the 5% threshold) but fails at small books.** At 1,000 instruments the share is 15% (3.14t); the crossover is not measured but lies between 1,000 and 5,000.

The boundary is not where most of the overhead goes:
- Allocating and retaining a new 40 KB array each month costs 15.5 µs/month, 48% of the trial.
- The rest of the Cell layer costs about 8 µs/month.
- A typed cimport would save about 0.36 µs per array call, ≈1.1 µs/month.

## 3. Bond kernel on a sustained book
All instruments active, remaining terms 1–30 years, semi-annual coupons, 30-point tenor grid, 14 shocks. Load was 4.9 at the start of the 3.14t run, so these numbers are noisy.

| N (flows) | Per-flow interpolation: value / 14-shock risk | Month DF table: value / risk | From a compiled Cell (interp; table) |
|---|---|---|---|
| 5,000 (157,296) | 1.35 ms (8.6 ns/flow) / 13.6 ms (87) | 0.20 ms (1.3) / 1.03 ms (6.5) | 1.36 / 13.4; 0.19 / 1.26 ms |
| 10,000 (314,673) | **2.79 ms (8.9) / 26.4 ms (84)** | **0.41 ms (1.3) / 2.08 ms (6.6)** | 2.67 / 26.0; 0.42 / 2.56 ms |

- Largest relative error against the numpy oracle is ≤8e-16. 3.13 gives the same results.
- The table variant is valid only when flows fall on whole months.

## 4. Collect overhead (compiled, 1 worker)

| | Fixed per call | Per item |
|---|---:|---:|
| Compiled, 3.14t | **5.3 µs** | **0.42 µs** |
| Compiled, 3.14t, individual outputs | 4.6 µs | 0.39 µs |
| Compiled, 3.13 | 6.7 µs | 0.30 µs |
| Exported, 3.14t | 6.2 µs | 4.2 µs |

- The disposable trial (one-element domain, a new `b` each call) costs **4.96 µs per call** on 3.14t and 5.56 on 3.13. Exported: 6.6 / 8.0 µs.
- Retained memory per cached result could not be measured from RSS.

## 5. Cost model and H9
Run it with `python cost_model.py [--set k=v]`. Inputs:
- **Regulatory parameters, from R1:** 9 paths; a BEL+BSCR multiplier of 2.6 or 7 (`bscr_multiplier_low`, `bscr_multiplier_high`); the RM's projected capital either by proxy (no extra runs) or recomputed yearly (a nested capital calculation per future year).
- **Placeholders:** LP time 0, proxy fit 0.1 h, an "acceptable" budget of 24 h on 4 workers.
- **Liabilities:** run-off shrinks by 12 months per W5 point (`w5_runoff_shrinks`, default 1); `--set w5_runoff_shrinks=0` keeps the PLAN's flat 480 months.

Default results (10,000 policies). "Best" and "worst" use the lowest and highest measured unit costs; "1T" is one thread, "4W" is 4 workers.

| Workload | Best | Worst |
|---|---:|---:|
| W1 assets+portfolio / liabilities, 1T | 0.07 s / 38 s | 0.75 s / 46 s |
| W2 | 2.1 ms | 26.5 ms |
| **W3 BEL, liabilities reused (assets alone)** | **17.5 s (1.2 s)** | 28.4 s (8.5 s) |
| W3 x2.6 / x7, RM by proxy | 45 s / 2.0 min | 74 s / 3.3 min |
| W3 x2.6, RM recomputed yearly | 24 min | 37 min |
| W4, 4W (scaling 2.86) | 22 min | 28 min |
| W5 (a) full nesting, BEL only, 4W | 6.5 h | 153 h |
| W5 (a) x2.6 / x7, RM by proxy, 4W | 17 h / 46 h | 398 h / 1,071 h |
| W5 (a) x2.6, RM recomputed yearly, 4W | 254 h | 5,868 h |
| W5 (b) liabilities reused, x2.6 / x7, RM by proxy, 4W | 8.9 h / 24 h | 13.7 h / 37 h |
| W5 (c) proxy fitted on 5% (150 points), x2.6 / x7 | 33 / 78 min | 47 / 116 min |

- **W3 at one nested point:** with 1,050 policies instead of 10,000, the best case (b) is 2.9 s.
- **Liabilities dominate every nested workload:** 0.39–0.47 µs per policy-month makes up 85% or more of W3.
- **Memory:** W1 ≈0.3 GB and W3 ≈0.23 GB estimated, both within 1 GB.

**H9 does not hold as stated.** At the best measured costs, full nesting of W5 with BEL+BSCR (x2.6) and the RM by proxy takes **17 h** on 4 workers. With liabilities reused it takes 8.9 h. Both are within the 24 h placeholder budget.

H9 holds only in these cases:
- the RM's projected capital is recomputed yearly (≥135 h);
- the capital multiplier is 7 without liability reuse (46 h);
- 40 trials per path without liability reuse (≥150 h).

On this evidence C17 turns on the RM method and the size of the liability book, not on the asset kernels.

## What failed, what was not run, what I am unsure of
**Failed:**
- The first dv01 series, run unlocked at load 5–16 (kept in `provisional/`). In it, Direct got slower as workers were added.
- The inner-trial probe once divided by zero after the book was sold out. This is fixed.
- Collect parity at 1.3e-7 exceeds the 1e-7 tolerance.

**Not run:**
- Asset pass-1 scaling across workers.
- Live modelx.
- Peak RSS and retained objects of the probe processes.
- LP and proxy-fit costs.

**Unsure:**
- The inner trial has no reinvestment, defaults or rule-based rebalancing, so a real SBA strategy may cost more per month. All W3–W5 figures are model extrapolations, not measurements.
- Exported Cells are faster than compiled ones for the trial at N=5,000; I have not found why.
- On 3.14t, reading `rec.a` from a compiled Cell (39 ns) is slower than from exported Python (30 ns).
- Micro-benchmark loads were 2–6, so the `rerun.sh` numbers on a quiet machine should be taken as the record. Ratios measured back to back under the lock are more reliable than the absolute times.
