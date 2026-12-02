# X-OPT4: an intuitive and fast `almopt` (REPORT)

**Setup.** 4-vCPU Xeon VM; CPython 3.13.18 and free-threaded 3.14.6t; numpy 2.5.5, scipy 1.18.1,
highspy 1.16.0. Fresh process per configuration, `taskset -c 0`, median (min) of 7; plans
compared with the cold full LP. Tables `results/summary.md`, raw `results/raw/`, `rerun.sh`
(77 s); API `MANDATE-API.md`; changes `CHANGES.md`. Repeated processes differ by 20–40%: ratios
below ~1.3× are noise.

## Part A — defining objectives and constraints

### A1. Friction log (writing the eight cookbook mandates from the X-OPT2 documentation)

| # | Friction met | Mandate | Changed to |
|---|---|---|---|
| 1 | constant data repeats the index: `m.const(D.held, D.held['q'])` | all | `m.const(held, A.q)` |
| 2 | ranges written two ways (`lo=`/`hi=` and comparisons); **arrays on grouped rows matched by position** (X-OPT2's `fxexp` did this) | i, vi | `e.between(lo, hi)`; arrays only on rows in an index's own order |
| 3 | limits for some labels needed private codes (`e._one().codes`) | v | `m.const('rating', {...}, default=)` |
| 4 | no way to write \|x − t\| ≤ b or minimise Σ\|dev\| | iv, vii | `abs(e)` |
| 5 | no minimax (worst stress) | vii | `e.max()`, `e.min()` |
| 6 | no piecewise cost; my first version allowed only scalar points | iii | `m.pwl(e, x, y)` and per-row `slopes=` |
| 7 | a multi-period ladder needs a lag; only a label-losing matrix worked | ii | `e.shift(k)` |
| 8 | priorities among goals only by penalty weights | viii | `subject_to(..., tier=k)` |
| 9 | conditional rules needed hand-made masks | v, vi, viii | `e.where(A.rating == 'BBB')`, attribute arithmetic and predicates |
| 10 | labels as codes only (`sel([(1, 3)])`) | v | names: `sel([('EUR', 'BBB')])` |
| 11 | `drop((0, 1))` was ambiguous (one label or two?) | v | a tuple is a list of labels unless the space has that many fields |
| 12 | no dump of a constraint or the model | all | `m.show(name)`, `m.to_lp()` (round-trips through HiGHS) |
| 13 | results as raw tuples; helper rows cluttered "binding" | all | `sol.report()`; helper rows hidden |
| 14 | unbounded models returned `failed:Unbounded` with no hint | — | status `unbounded` plus the columns that run away |
| 15 | a target nothing can reach became an infeasible LP | — | error when the row is added |
| 16 | the same `A.inv * post` in four limit rules was computed four times | X-OPT | subexpressions cached |
| 17 | modelx: a Cell named `model` collides with `Space.model`; Cells cannot take arrays | modelx | documented; plans checked with `s.mandate().check(...)` |
| 18 | *left open:* variable bounds in `between` | vi | write two rows |
| 19 | *left open:* soft equality rows report "activity" after the constant moved (`at -0 (= -0)`) | i | — |

### A2. Labels: matched, never by position

**Strict data, label-matched variables** rather than alignment operators: variables combine by
label (missing = zero, as a sum by issuer means); **data must cover every row it meets**, else
`LabelError` names the label; plain arrays only on rows in an index's own order; keyed spaces
never stack. This closes both X-OPT3 hazards and a silent X-OPT2 bug (`subject_to(lo=Expr)`
took a neighbour's value for a missing label). The legitimate mismatches have one spelling
each: `.sel(...)`, `default=`. Error messages: `MANDATE-API.md` §3.

### A3. Size of the surface, coverage, complexity

| | X-OPT2 | X-OPT4 |
|---|---|---|
| names to learn | ≈36 (X-OPT3's count) | 22 used by the eight cookbook mandates; 30 for the whole surface (inner loops included) |
| forms covered | grouped sums, soft bands, exposures | plus abs, bands, max/min, piecewise, tiers, where, between, shift, names, text dump, report |
| layer code (lines, radon SLOC) | 1,237 | 2,192 (including report, text, session and errors) |
| largest cyclomatic complexity | 29 (`compile_model`), 24 (`round_and_repair`), 21 | 16 (`Expr.__add__`, `Model.encode`) |
| coverage: algebra (`expr.py`) / round-and-repair / layer | 79% / 68% / 88% | 95% / 97% / 96% |
| tests | 23 | 179: property tests vs dense NumPy (60 random models), dense-LP equality (20), every error, 8 cookbook references, sessions, PuLP (same optimum), modelx, speed guard, parametric path and policies |

### A4. Mandate as data plus Cells

`cookbook/modelx_mandate.py`: numbers are Cells of a `Mandate` Space, constraint blocks small
functions listed by the Cell `blocks()`; an override or an added block is one formula
assignment, never a copy; the same Space checks a rule's plan by named row.

## Part B — speed for inner loops

### B1. One decision: the new layer against X-OPT2's

Both layers build the **identical LP** (5k/1k: 244 rows, 1,253 columns, 24,258 non-zeros, 81
iterations; 10k/10k: 250 × 10,253, 175,239 non-zeros, 112 vs 108 iterations; objective equal).
**Fresh processes cannot rank them on this VM:** the same configuration measures 11–22 ms per
process, the slow/fast state lasting a whole process and drifting over minutes (X-OPT2's
layer at 5k/1k, five processes: 18.7, 22.1, 17.4, 11.2, 17.6 ms). That explains a reviewer's
20.4 vs 14.0 ms and my earlier 13.8 vs 17.1 alike. The fair comparison is **back to back in one
process, alternating, min of repeats** — now a test (`tests/test_speed_guard.py`, fails above
1.10):

| ms, min (back to back, one process) | X-OPT2 | X-OPT4 | ratio |
|---|---:|---:|---:|
| 5,000 / 1,000, full LP | 11.1 | 11.5 | 1.03 |
| 10,000 / 10,000, full LP | 61.4 | 62.6 | 1.02 |
| 10,000 / 10,000, pricing 300 | 28.4 | 29.3 | 1.03 |
| selling rule, 5k / 10k | | 2.5 / 5.9 | |

Alternating fresh processes (`bench/bench_ab.py`, min of mins): 1.03, 1.01, 0.97. Per phase
(5k/1k, X-OPT4 / X-OPT2): data 1.2 / 1.2, build 3.9 / 3.9, compile 1.84 / 1.81, extract 0.20 /
0.20 ms; HiGHS 3.7 ms on the same 81 iterations. Identity checks (`Index(id=)`) are now lazy.
Round-and-repair (30 names, lots, tickets): 20 vs 20 ms.

### B2. Update in place and the parametric path (`Decider(mode=...)`)

**Update in place** (`warm`) re-runs the algebra on the new arrays and keeps structure (CSC
pattern, HiGHS instance, basis, pricing columns): nothing data-dependent is cached. **The
parametric path** (`param`, owner's request) builds the model once in recording mode: every
declared input (`DECLARE_TRIALS`: held `q, free, absq`, cash, base; `DECLARE_SHOCKS`: unit
values and exposures, targets, bands, ladder needs) carries a sparse Jacobian through the algebra
(`almopt/lin.py`), so the compiled LP records how each coefficient, cost, bound and rhs depends
on them. A call computes `LP0 + J (θ − θ0)` and re-solves warm — no building, no compiling.
Guards: the recording is checked against a full build; every call compares structure and all
undeclared inputs (a difference solves cold; `strict=True` raises); raw access to a declared
attribute yields the tracked value; `check_every=N` rebuilds and compares. Bilinear
declarations raise a named error, then rebuild. Recording costs 115–125 ms (5k/1k) and
370–500 ms (10k/10k), so it pays after about 15 updates.

**Sequences.** ms per decision, decisions 2–50, median of 7 runs. Plans are compared with the
cold full LP.

| sequence | size | cold | reuse | warm | **param** | pricing cold | pricing warm |
|---|---|---:|---:|---:|---:|---:|---:|
| shock: same book and pool, all numbers ±2% | 5k / 1k | 16.7 | 14.5 | 13.7 | **8.9** | 13.6 | 12.3 |
| | 10k / 10k | 77.4 | 75.9 | 49.7 | 50.4 | **35.6** | 35.5 |
| trials: one date, 10 funding amounts | 5k / 1k | 13.2 | 14.3 | 11.7 | **6.9** | 12.8 | 10.4 |
| | 10k / 10k | 80.7 | 79.5 | 46.4 | 30.1 | 37.1 | **26.9** |
| projection: 49 annual decisions, new pool each year | 5k / 1k | 10.3 | 10.0 | 10.9 (cold) | – | 13.3 | 13.2 |
| | 10k / 10k | 78.0 | 71.2 | 73.8 | – | **30.3** | 35.8 |

Parametric plans equal cold to ≤ 7e-9 units (objective ≤ 2e-13), repeat bit for bit, and every
`check_every` rebuild comparison passed. At 10k/10k shocks it gains nothing (1.3 M-entry
Jacobian; the solve dominates).

Projection: X-OPT2's 600-month run (held units 5,000 → ~150).

| mode | vs the cold plan | repeated sequence |
|---|---|---|
| cold | bit-equal to one-shot `decide` (49/49, 50/50) | bit-equal |
| reuse | bit-equal to cold | bit-equal |
| warm, param | ≤ 7e-9 units, objective ≤ 2e-13 rel. | bit-equal |
| pricing | perturbed optimum to 1.5e-8; in 1–2 of 50 decisions another optimum within the tie-break's size (≤ 550 units, objective ≤ 1e-5 rel.) | bit-equal |

**Exact or fast is an explicit setting** (`Decider(reproducibility='exact'|'fast')`; owner's
request). Fast is not bit-equal because a different starting basis and pivot path reach the same
optimum with different rounding; where the optimum is not unique within the tie-break, another
optimal vertex (a new tie-break on sells and FX, `tiebreak_sells`, removed such differences of
up to 1 unit). **Cost of exactness per decision: 1.9× (5k/1k, trials and shocks), 2.7× (10k/10k
trials), 1.6× (10k/10k shocks); per nine-path solve 54 vs 43 s and 333 vs 193 s (B5).** **Pool changes:** held units keep identity (`id=('cohort','row')`), new
pool columns do not, and the pattern changes; carrying the basis by label then cost more
iterations than it saved (96 vs 88), so warm solves cold (`carry='label'` overrides). Across
years only the machinery is reused; across trials or scenarios at one date, everything is.

### B3. HiGHS options (compiled LP, cold / warm from a neighbour's basis)

Default kept (dual simplex, no presolve, one thread): 4.1 / 1.5 ms cold / warm (5k/1k), 47–70 /
12–17 ms (10k/10k). Crash and steepest edge take the identical path (noise). Slower: presolve,
primal, Dantzig, Devex (1.3–3×), IPM (10×), PDLP (1,000×, 1e-7 off). Max-value and no scaling:
faster but **off by 3e-7 / 2e-5**. PAMI on 4 threads: 1.2× at 10k only — cores are better used
across decisions. One instance per worker is safe (plans bit-equal to serial); HiGHS fixes its
thread count per process at the first instance.

### B4. Concurrency: why 4 threads gave only 1.4–1.9× at 10,000 / 10,000

8 decisions; speed-up over serial in the same process; process workers spawned.

| | 5k/1k threads 3.14t | 5k/1k processes | 10k/10k threads 3.14t | 10k/10k processes |
|---|---:|---:|---:|---:|
| whole decision | 1.9 | 2.2 | 1.9 | 1.2 |
| Session (warm), one per worker | 2.6 | – | 1.5 | – |
| HiGHS only | 2.4 | 1.7 | 3.1 | 3.1 |
| layer build only | 2.5 | 1.8 | 1.05 | 0.6 |
| whole decision, 3.13 with GIL | 0.3 | 2.1 | 1.4 | 1.4 |

1. **Our own Cython kernel re-enabled the GIL** on 3.14t (built without
   `freethreading_compatible`; fixed). X-OPT3 did not load it, so it is not their cause.
2. **Not a highspy lock, the GC or the GIL:** HiGHS alone scales 3–4×; pure-Python, numpy or
   other HiGHS threads beside it do not slow it; disabling the GC changes nothing.
3. **The layer's array work in the same process slows HiGHS:** 49 → 81 ms per solve beside three
   build threads, 45 → 40 ms beside three build *processes* (`results/raw/diag_concurrency.txt`).
   Likely per-address-space memory management (mmap/munmap of 0.1–2 MB temporaries); allocator
   and huge-page settings did not fix it end to end.
4. **Processes are no better at 10k/10k here** (spawned: 1.2×; forked: copy-on-write artifact).

**Best way:** at 5k/1k, 4 threads on 3.14t, each with its own warm `Decider` (≈2.6×); at
10k/10k, column pricing before more workers; one worker per path.

### B5. Inner-loop policies

`InnerLoop(mandate, use_optimiser, reproducibility=...)` (`almopt/policy.py`): a predicate
`(trial, k, as_of) -> bool` chooses the optimiser or the selling rule per decision; presets
`OPTIMISER`, `RULE`, `FIRST_OF_TRIAL`; every decision returns the same TradePlan. Measured on the
49 recorded projection decisions as one trial, 10 trials (opening amount 0.9–1.1), nine-path =
9 × 10 trials = 4,410 decisions, one core (fast: one parametric Decider per decision index, so
the k-th decision of trial t updates from trial t−1; recording included):

| nine-path solve, s | 5k / 1k exact | 5k / 1k fast | 10k / 10k exact | 10k / 10k fast |
|---|---:|---:|---:|---:|
| optimiser at every decision | 54 | 43 | 333 | 193 |
| selling rule at every decision | 12 | 12 | 28 | 27 |
| optimiser at the first decision of each trial | 11 | 13 | 37 | 34 |

The replays keep held units identical across trials (favourable to reuse); live trials that
diverge are solved cold. On 4 cores divide by ≈2.6 at 5k/1k. The 600-month portfolio run (5k/1k): 2.2 s one-shot,
2.05 s warm, 0.81 s rule; identities and replay hold.

### B6. Recommended modes

* **Outer decisions:** `decide(...)`, exact; full LP up to ~2,000 candidates, pricing above.
* **Funding trials or scenario shocks at one date:** `Decider(reproducibility='fast',
  declare=DECLARE_TRIALS | DECLARE_SHOCKS)` at ≤ 1,000 candidates (1.9× over exact); at
  10,000 candidates trials with `param` and shocks with pricing (`mode='warm', pricing=300`).
* **Along a path:** exact (fast falls back to cold as the structure changes yearly).
* **Policy:** `FIRST_OF_TRIAL` costs about the rule (11–13 s / 34–37 s per nine-path solve);
  the optimiser everywhere costs 43 s / 193 s in fast mode.

## Not done

* The parametric path with column pricing, and a cheaper recording (aggregating while
  recording); held units that differ across live trials (structure changes) are solved cold.
* A conclusive kernel-level trace of the thread interference (no `perf` on this VM).
* Pricing that is bit-equal to the full LP.
* Variable bounds in `between`.
* The compiled (modelx-cython) portfolio run with the new modes.
* 100,000-candidate pools (the owner ruled them out).

## Open questions for the owner

1. The new sells/FX tie-break makes warm and cold agree. It changes X-OPT2's plans by up to the
   tie-break's size. Should it be the default?
2. Recording pays after ~15 updates; with 10 funding trials per date it is marginal at 10k/10k.
   Fewer trials per date (bisection) would favour update in place; more scenarios favour `param`.
   Which pattern will the funding search use?
3. Pricing's occasional alternative optimum (≤ 1e-5 relative in objective) — acceptable in the
   fast mode?
