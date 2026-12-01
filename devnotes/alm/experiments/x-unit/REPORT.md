*Returned by the experiment agent; saved verbatim by the orchestrator.*

## X-UNIT result

**H1 is rejected for standard assets:** scalar per-instrument Cells through compiled collect cannot do W1 pass 1 in 1 s on one thread. **Recommendation for C1:** use the batch kernel for standard families. Scalar Cells through collect stay viable where per-instrument logic matters (loans, ABS), written in the tuned style below.

All 4 representations agree with the independent oracle (rel 1e-12) at N=100 in every runtime. All headline timings were taken under `quiet-run`, and `rerun.sh` reproduces them.

The full REPORT.md text is at the end of this message for you to save as `/home/user/lifelib/devnotes/alm/experiments/x-unit/REPORT.md`. The harness blocks subagents from writing `.md` report files, so I did not write it.

### W1 pass 1 (N=10,000, 5,000 active every month, compiled, 3.13, one thread, CPU-time min)

| | total R+V+K | peak RSS | retained |
|---|---:|---:|---:|
| (a) batch kernel | **0.34 s** | 166 MB | 129 MB |
| (b) tuned scalar Cells | **1.30 s** | 258 MB | 216 MB |
| (b) plain scalar Cells | **2.68 s** | 1,218 MB | 1,176 MB |
| (c) per-month arrays | **2.80 s** | 565 MB | 528 MB |

- Tuned (b) misses the 1.0 s budget by 30%; plain (b) is 2.7x over. (b) is 3.8–7.9x slower than (a).
- Plain (b) retains 1.18 GB, which alone exceeds the W1 1 GB budget.
- On free-threaded 3.14t with 4 workers, tuned (b) total is 0.49 s wall (collect scales 3.4x).
- My `rerun.sh` check (158 s, load ~1.5) reproduced these within about 10%: 0.30 / 1.24 / 2.77 / 2.93 s, and 0.40 s collect / 0.57 s total for tuned (b) on 4 workers.

**H2 holds for (a) and tuned (b), not for plain (b):**
- (a) vs (c): 8.2x faster, 3.4x lower peak RSS.
- tuned (b) vs (c): 2.2x faster, 2.2x lower peak RSS.
- plain (b) vs (c): same time, 2.2x higher peak RSS.

**Native evidence:** the C audit shows all 51 compiled scalar formulas (e.g. `Bond.pv`, `risk`, `value`, `tau`, `flow_time`, `receipt`) contain no Python C-API calls. The kernel's loops call only libc `exp`/`expm1`.

**Evolving universe (your added requirement), one valuation at date 25 with 5,100 live rows:**
- **(a)** 45,900 matured rows add about 4 ns each, and 26 cohort blocks cost the same as one table.
- **(b)** Each dead or padding item costs 5.0 µs (56 → 286 ms), unless the driver restricts the collect domain to live rows. Because a domain cannot depend on the cohort argument, a growing universe forces either driver-reassigned domains, padding, or all ids known up front. Compiled models also cannot add Spaces after export.
- **(c)** Vector lengths grow with the month, so every matrix assembly must pad; dead-row cost was not measurable.

**Platform issues found, each with a reproducer in the experiment folder:**
1. A Space the compiler's sample script never exercises compiles without its parameter attributes and raises `AttributeError` when used (`repro_untraced_space.py`).
2. Native collect accumulation falls back to Python for common output forms: `or` / `in` conditions, Cells called with an argument, two-argument Cells, array outputs (`repro_native_layout.py`).
3. Reading native collect outputs from Python builds and keeps a `CollectedSeries` view per field per record: +1,071 MB and 0.97 s at W1. This is the largest single cost of plain (b).
4. `expm1` is not among the native math functions; using `exp(a) - 1` instead fails parity (1.7e-10).
5. Reassigning a collect domain clears cached results in live modelx, but export and compiled models keep stale dependent Cells (`repro_domain_reassign.py`).
6. A collect output function with no retrievable source (made with `exec`) crashes export with an unclear `AttributeError`.

### Files
In `/home/user/lifelib/devnotes/alm/experiments/x-unit/`:
- Run and inspect: `rerun.sh` (headline numbers, compact table, about 3–5 min), `summarize.py results/locked.jsonl` (all tables), `audit_c.py` (C audit).
- Results: `results/locked.jsonl` (all reported timings), `results/provisional/` (earlier unlocked, provisional only).
- Code: `book.py`, `oracle.py`, `bondkernel.py`, `model_a.py`, `model_b.py`, `model_c.py`, `cells_b/`.

Build outputs are in `/home/user/alm_build/x-unit/`.

---

# REPORT.md

# X-UNIT — pass-1 representation (H1, H2; C1)

**Status:** done, 2026-12-01. All reported timings were taken under `/home/user/alm_build/quiet-run` (lock-start load 1.4–4.9 on 4 cores). Earlier, unlocked runs are kept only as provisional (`results/provisional/`). `rerun.sh` reproduces the headline rows from the built artifacts (validated: 158 s, same numbers within about 10%).

## Method

**Workload** (`book.py`). Fixed-rate bullet bonds with semi-annual coupons on exact dates (ACT/365.25 from 2027-01-01; each flow is also mapped to a month index). Each bond has its own z-spread over one curve. **Sustained book:** N/2 slots, each holding an opening bond (cohort 0) that matures at an annual date 12r, and a reinvestment bond created at that date (cohort r) that runs past month 600. Exactly **N/2 instruments are active in every month 0–599**; 50–51% are alive at each decision date (`results/counts.json`). Curve: ln P on 31 knots (whole-month tenors up to 60 y), log-linear interpolation, base curve rolled along its forwards with a sinusoidal drift. 14 shocks: 12 triangular 1 bp key rates, 1 bp z-spread, and a placeholder (0). Outputs R[i,600], V[i,50] and K[i,50,14].

**W1 size, N = 10,000:** 499,784 receipt flows; 255,000 alive instrument-dates; 11.16 M flow-date visits.

**Representations**
- **(a)** `bondkernel.py`: a Cython pure-Python-mode kernel over a CSR table, called from the Cells of `Assets`.
- **(b) plain**: `Bond[i, part]`, scalar Cells reading `Data` and `Market` scalar Cells; native collect over `i`, with outputs as dict comprehensions; `Book` assembles the matrices.
- **(b) tuned** (`BondRows`, derived from `Bond`): the key-rate loop visits only the flows inside each triangle, and each output is a whole numpy row.
- **(c)** `Arr`: `receipts(m)`, `value(d)`, `risk(d, j)` vectors, with flat per-date intermediates.
- **Oracle** (`oracle.py`): datetime, bisect and `fsum`, built from the contract terms. Its K matches a naive full revaluation to 1.3e-9; the gap is cancellation in the full revaluation.

**Parity** (`results/parity_*.json`). All 4 representations × live/export/compiled pass against the oracle at N=100 with max rel error 1.03e-15. Runtimes are bit-equal per representation, and 4 workers are bit-equal to 1.

**Timing.** Fresh process per configuration; warm-up reported separately; 7 repeats on fresh model instances; `taskset -c 0`, except multi-worker runs. I report CPU-time min, which is robust to time-sharing; wall min and medians are in `results/locked.jsonl` and `python summarize.py results/locked.jsonl`. Absolute times may move on a quiet machine; ratios are firmer.

## Results

**W1 pass 1, compiled, CPython 3.13, one thread (seconds, CPU min)**

| rep | R | V | K (incl. V) | total R+V+K | collect only | ns / flow-date | µs / alive inst-date | peak RSS MB | retained MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| (a) kernel | 0.041 | 0.126 | 0.285 | **0.341** | – | 31 | 1.3 | 166 | 129 |
| (b) tuned | 0.293 | 0.384 | 1.000 | **1.302** | 1.113 | 117 | 5.1 | 258 | 216 |
| (b) plain | 0.530 | 0.424 | 2.022 | **2.683** | 1.714 | 240 | 10.5 | 1,218 | 1,176 |
| (c) arrays | 0.086 | 0.915 | 2.679 | **2.800** | – | 251 | 11.0 | 565 | 528 |

The output matrices themselves are 108 MB. R for (a) is 6.8 ns per matrix cell, dominated by zero-filling 48 MB.

**Scaling (total, compiled, CPU s)**

| N | 100 | 5,000 | 10,000 | 20,000 |
|---|---:|---:|---:|---:|
| (a) | 0.003 | 0.162 | 0.341 | 0.617 |
| (b) tuned | 0.014 | 0.571 | 1.302 | 2.633 |
| (b) plain | 0.023 | 1.349 | 2.683 | collect 3.628 |
| (c) | 0.032 | 1.254 | 2.800 | 5.812 |

**Runtimes (total, CPU s)**
- (a) live / export / compiled at N=10,000: 0.336 / 0.336 / 0.341 (the kernel dominates).
- (c): 2.762 / 2.785 / 2.800.
- (b) plain at N=100: live 7.50, export 0.565, compiled 0.023, i.e. 75 / 5.7 / 0.23 ms per instrument. Export at N=1,000 took 6.37 s. Extrapolated to W1 (not run): live ~750 s, export ~64 s.
- (b) tuned at N=100: live 3.33, export 0.300, compiled 0.014.

**Free-threaded 3.14t, compiled (wall s)**

| N=10,000 | 1 worker | 4 workers | speed-up |
|---|---:|---:|---:|
| (b) plain, collect | 1.652 | 0.502 | 3.3x |
| (b) tuned, collect | 1.488 | 0.431 | 3.45x |
| (b) tuned, total | 1.449 | 0.488 | 3.0x |
| (b) plain, total | – | 1.448 | (the ~0.95 s assembly is serial) |

At N=20,000 with 4 workers, collect takes 1.049 s (plain) and 0.881 s (tuned).

**Evolving universe** (date 25, 5,100 live rows; one valuation is V and K at one date; ms, CPU min)

| | (a) | (b) | (c) |
|---|---:|---:|---:|
| live rows only | 5.5 | 56.2 | 73.6 |
| + 45,900 matured rows in the table / domain | 5.7 | 285.7 (**5.0 µs per dead item**) | 56.4 |
| same, domain restricted to live rows by the driver | – | 51.1 | – |
| 7,566 created rows as one table | 5.7 | 66.3 (rerun 62.6) | 61.2 |
| the same rows as 26 cohort blocks | 5.6 | 56.3 (rerun 63.0) | 47.1* |
| R: one table vs 50 cohort blocks | 8.5 vs 6.7 | – | – |

\* For (c), the per-cohort path is a fused function with no cached intermediates, so it is not a like-for-like comparison. The (c) dead-row trend (decreasing) is within noise and the order of runs in one process.

**Build** (not locked, load 9–13, provisional)
- Kernel: 7 s.
- (a): 80 s.
- (c): 120 s.
- (b): 230 s (3.13) and 250 s (3.14t). An earlier (b) without `Val`/`BondRows` took 89 s.
- Generated (b) code: 134k lines of C, a 24 MB package.

**Code size** (non-blank, non-docstring lines):
- (a): 180 — kernel 103, wrappers 26, Cells 33, build 18 — plus about 25 lines of vectorised CSR preparation.
- (b): 212 — Cells 116, assembly 31, build 65 — plus 37 for the tuned variant.
- (c): 119.
- Oracle: 94.

## Verdicts

**H1: rejected for standard assets.** On one thread, W1 pass 1 takes 1.30 s with tuned (b) and 2.68 s with plain (b), against a 1.0 s budget, while (a) takes 0.34 s. (b) is 3.8–7.9x slower than (a). Plain (b) also retains 1.18 GB, which on its own breaks the W1 1 GB budget. With 4 workers, tuned (b) does fit (0.49 s). **C1 recommendation:** batch kernel for standard families; scalar Cells through collect remain viable where per-instrument logic matters (loans, ABS), written in the tuned style.

**H2: holds for (a) and tuned (b), not for plain (b).**
- (a) vs (c): 8.2x faster, 3.4x lower peak RSS.
- tuned (b) vs (c): 2.2x faster, 2.2x lower peak RSS.
- plain (b) vs (c): equal time, 2.2x higher RSS.
- (c) retains its per-date intermediates (about 360 MB at W1), and in live modelx they cannot be cleared without clearing their dependents.

**Native claims** (`audit_c.py`, `results/audit_c_b313.txt`). All 51 compiled dense formulas, including `Bond.pv`, `risk`, `value`, `tau`, `flow_time` and `receipt`, contain **zero Python C-API calls**: only vtable calls into `Market`/`Data` and `_mx_math_exp`. The kernel's loops call only libc `exp`/`expm1`.

Stayed `object`:
- `collect_outputs`;
- the row Cells (`r_row`/`v_row`/`k_row`, numpy);
- `Book.outputs`;
- inherited `Val.receipt`/`risk_q`, which the sample did not reach and so got dictionary caches;
- every (c) Cell (INFO: "falls back to object");
- the (a) Cells, whose kernel calls are Python calls.

**What you can inspect**
- **(b)** `Bond[7].pv(10, 31)` and `.precedents` show `tau`, `Market.seg/knot/lnp`, `flow_amount` and `zspread` with their values. Items released by collect are not kept; direct access re-creates one.
- **(c)** `Arr.flow_pv(10)` is a flat 2,206-vector; reaching one bond needs the `live` / `flow_pos` index arithmetic.
- **(a)** Only matrices and the CSR table are visible; you cannot see inside a flow without calling the kernel on a subset of rows.

**Evolving universe**
- **(a)** Cohort blocks cost nothing measurable (26 blocks run as fast as one table), and dead rows cost about 4 ns each (skipped in O(1)). Appending a cohort means preparing one more block.
- **(b)** A domain cannot depend on `c`, so growth means (i) a Reference reassigned by a driver (`repro_domain_reassign.py`), (ii) one domain padded to the largest cohort, or (iii) all ids known up front. (ii) and (iii) pay 5.0 µs per dead or padding item. The compiled Space set is fixed at export, so new cohorts cannot become new Spaces.
- **(c)** Vector lengths grow with `n_created(m)`. Every matrix assembly has to pad, and dead-row masks cost O(rows), which was not measurable here.

## Platform findings (reproducers in this directory)

1. **A Space the sample never evaluates compiles without its parameter slots.** Using it raises `AttributeError: '..._c_Unseen' object has no attribute 'i' and no __dict__ for setting new attributes`; the exported model works (`repro_untraced_space.py`). This hit `BondRows` until it was added to the sample.
2. **Native collect accumulation is narrow** (`repro_native_layout.py`). It falls back for: `if part == 0 or part == 2`, `if part in (0, 2)`, a Cell with an argument (`f(e)`), a two-argument Cell, and array outputs. This forced the `part % 3 == 0` and `risk_q(q)` flattening workarounds.
3. **No array view of native individual outputs.** Python reads materialise and cache a `CollectedSeries` per field per record: +1,071 MB and 0.97 s of assembly at W1 for 108 MB of data. This is the largest single cost of plain (b).
4. **`math.expm1` is not native** (only `erf`, `exp`, `isinf`, `log`, `sqrt` are). Writing `exp(a) - 1` costs 1.7e-10 relative error on K, which fails the 1e-12 parity check, so (b) uses an exact series instead.
5. **Domain reassignment behaves differently by runtime** (`repro_domain_reassign.py`). Live modelx clears the collect results; export and compiled keep one result per domain value and leave dependent Cells stale (`Book.outputs` keeps 100 rows after the domain shrinks to 50).
6. **Export crash on a `set_collect` output function without retrievable source** (created by `exec`): `AttributeError: 'NoneType' object has no attribute 'strip'` in `exporter._get_class_def`. Live modelx accepts the function.
7. Each derived Space is compiled as a full copy of the class (C size and build time above). Collect is not inherited.
8. Kernel authoring pitfall (not platform): module-level constants in pure-Python mode stay Python objects; VK became 5.9x slower until they were made typed locals.

## Not run / uncertainties

- Not run:
  - (b) live or export at N ≥ 5,000 (extrapolated above);
  - (b) plain total at N=20,000 (collect only);
  - 2 workers, and (a)/(c) under 3.14t;
  - (a) with the uncompiled kernel.
- Uncertainties:
  - CPU time does not remove cache and memory-bandwidth interference from other agents.
  - Build times are unlocked.
  - The (c) design choices (flat cached intermediates) drive its memory; a fused (c) uses less.
  - The (b) assembly cost depends on finding 3.
