# X16 Solver back-end protocol (axis S-opt)

| | |
|---|---|
| Plan reference | hypothesis H17, experiment X16, axis S (S-opt: S1–S4); feeds axis D (X4); PLAN-M2 v9 §3 row 7 |
| Worker, dates | C, 2026-12-08 |
| Branches and commits | lifelib `claude/lifelib-asset-alm-library-s3l80l`: protocol and adapters 8013c49; objective scaling and solution check 819ff93; fixes found here 576720a and 77e7fc1 (below); record this commit |
| State | done: pass with one condition (overhead: pass under the 5-process protocol, marginal in one process) |

## Question

What is the interface between the problem layer (PuLP syntax over almopt's engine) and a
solver, and which of S1 (HiGHS hard-wired), S2 (neutral standard form, result record,
adapters), S3 (CVXPY's solver interface), S4 (solvers in subprocesses) should the libraries
use? Per adapter: build and solve time per decision at W1 size, protocol overhead, warm start
between decisions, the state a checkpoint must hold, determinism, behaviour on threads, status
and infeasibility reporting, and what happens to a mixed-integer quadratic problem.

## Pass condition (fixed before running)

From PLAN-M2 §8 H17 and §6 S:
1. Every problem class of the gap test (LP, QP, MILP, MIQP) is solved by at least one back end
   through the protocol (X4 does all seven problems).
2. Protocol overhead (adapter wall − solver's own time) under 5 % of solve time on the LP, for
   the adapter chosen.
3. Repeated solves of the same decision are bit-identical (chosen adapter).
4. A run can be checkpointed: the warm state is plain arrays, and a run resumed from a
   checkpoint in a fresh process gives the plans of the uninterrupted run (bit-equal).
5. An infeasible decision is reported with the names of conflicting rows, by every adapter
   used as a default (directly, or by the protocol's fall-back).

## Setup

- **The protocol** (`m2opt/protocol.py`): `StandardForm` (c, c0, Q full symmetric CSC, A CSC,
  row and column bounds, integrality, lazy row/column names from the layer, row groups, column
  blocks, sense) → `Backend.solve(sf, warm)` → `SolverResult` (status from a fixed list, never
  an exception for a solver outcome; x, objective, row activity, duals in one sign convention,
  `WarmStart`, gap and bound, iterations, solver seconds and adapter wall, solver name and
  version, options used, `diagnosis`). Capabilities declared per adapter; a problem class an
  adapter cannot take is refused **before** any solver call (`CapabilityError`, naming the
  adapters that can); `route(sf, 'auto')` picks by class. Around every adapter call the
  protocol: (a) checks the input (NaN, infinite coefficients, crossed bounds; names them);
  (b) scales a quadratic objective to max |c| = 1 and scales back; (c) verifies the returned
  solution from the standard form alone (`kkt`: primal violation, duality gap from the
  returned duals, dual residual × |x|), downgrading `optimal` to `inaccurate` if it fails.
  Warm state: `WarmStart` holds the solver's own basis object (no conversion between
  decisions) and makes int8 arrays from it on demand (`materialize`, `to_npz`, pickling).
- **Adapters** (`m2opt/backends/`): HiGHS 1.16.1 (LP dual simplex, presolve off, 1 thread,
  seed 0, tolerances 1e-9/1e-10; QP; MILP); Clarabel 0.11.1 (LP, QP; tolerances 1e-9); OSQP
  1.1.3 (LP, QP; eps 1e-7, polish; warm x, y); SCIP 10.0 via PySCIPOpt 6.3.0 (LP, QP, MILP,
  MIQP; model passed as an MPS/QPS file written by HiGHS; continuous part polished by fixing
  integers and re-solving); S3 = `cvxpy` adapter (CVXPY 1.9.4 rebuilt from the standard form
  each call, solving with HiGHS, Clarabel or SCIP); S4 = `subprocess` adapter (persistent
  worker over a pipe, or a fresh interpreter per solve).
- **Problems** (`m2opt/problems.py`, synthetic W1-size data from `m2opt/data.py`: 5,000 held
  lots, 1,000 candidates, 3 currencies, 400 issuers, 10 key rates, 40 cash-flow years): P2
  key-rate matching with limits (LP, 438 rows × 6,029 columns, 98,433 non-zeros); P5 tracking
  with a quadratic penalty (QP, 419 × 6,034, 74,429 nnz, 34 quadratic terms); P6 lots and
  cardinality (MILP, 2,425 × 7,000, 2,000 integer columns); P5i = P5 with P6's lots (MIQP,
  1,007 × 7,008). **Synthetic data: plausible, not calibrated.**
- Environment: CPython 3.13.18, 4 vCPU container shared with nothing else of this worker
  during timed parts; exact package versions in `devnotes/alm/m2opt/requirements.txt`.
- Timing: parts A–F take the minimum (and median) of repeats inside one process; the
  orchestrator's protocol of plan v9 (≥ 5 processes per configuration, taken in turn, minimum,
  median, CPU time; differences inside the reference's spread are ties) was applied to the
  overhead and the warm sequence afterwards (`timing_mp.py`, `results/x16_timing_5proc.json`).
  The machine was slower during that run (HiGHS on P2: 37–62 ms against 25–30 ms earlier).
- The container restarted during part E; parts E, F, D were re-run after the fixes below.
  Part A ran **before** the fixes (its overhead figures include the basis conversion since
  removed); part A2 re-measures overhead and P5i after them.

## Results

### A. Adapters by problem class (one process, min of 5; `results/x16_a.json`, `log_a.txt`)

| Problem | Back end | Status (after verification) | Adapter wall | Solver | Objective vs first row |
|---|---|---|---|---|---|
| P2 LP | **HiGHS** | optimal, repeats bit-equal | 28.1 ms | 24.6 ms | — |
| | Clarabel | **inaccurate** (reported "solved"; residual effect 7.5e-4) | 777 ms | 721 ms | 3.3e-4 |
| | OSQP | iteration limit (20,000) | 6.6 s | | — |
| | SCIP | optimal | 338 ms | 233 ms | 1.2e-15 |
| P5 QP | HiGHS | **inaccurate** (primal optimal; duality gap from its duals 3.5e-6) | 968 ms | 965 ms | — |
| | **Clarabel** | optimal | 366 ms | 338 ms | 1.1e-11 |
| | OSQP | optimal | 2.14 s | 2.13 s | 1.4e-11 |
| | SCIP | time limit 60 s | 60.1 s | | 2.4e-7 |
| P6 MILP (gap 1e-4) | HiGHS | optimal | **20.8 s** | 20.8 s | — |
| | **SCIP** | optimal | **2.2 s** | 2.1 s | 4e-15 |
| P5i MIQP | HiGHS | **refused before solving** (`CapabilityError`: "back ends that can: scip, cvxpy, subprocess") | — | | |
| | SCIP (gap 1e-4) | **time limit 120 s**, gap 3.5e-4 at the limit; SCIP printed "unresolved numerical troubles in LP" from a heuristic | 120.3 s (A2) | | |

Without the protocol's objective scaling and verification (`scaling_check.py`,
`results/x16_scaling_check.json`), HiGHS's QP solver on P5 as stated ends with "Solve error";
with the objective × 100 it reports **"optimal" 2.1 % away from the optimum** (0.19735 against
0.19325), × 1e4 "optimal" 8.2e-4 away, × 1e6 4.5e-9 away. With the scaling (max |c| = 1),
HiGHS and Clarabel agree to 1e-10 on the objective; HiGHS's duals stay 3.5e-6 off, and the
verification says so.

### A2. Protocol overhead on P2 after the fixes (`results/x16_a2.json`, `x16_timing_5proc.json`)

One process, min of 10, back to back (A2):

| Variant | Wall | vs solver time (29.4 ms) | vs S1 with basis kept |
|---|---|---|---|
| S1: `almopt.lp.lp_run`, cold | 30.0 ms | | |
| S1: `lp_run(keep=True)` (basis kept, as almopt's warm session) | 30.0 ms | | |
| S2 full (input check, warm state, verification) | 31.8 ms | **8.1 %** | 6.1 % |
| S2 without verification | 31.3 ms | | **4.5 %** |
| S2 without warm state or verification | 30.7 ms | | 2.2 % (vs S1 cold) |

Five processes in turn (plan v9 protocol; min / median of process medians; CPU):

| Variant | min | median | spread of process minima | CPU min |
|---|---|---|---|---|
| S1 cold (reference) | 38.8 ms | 53.1 ms | 38.8–62.4 | 38.8 |
| S1 basis kept | 36.7 | 59.4 | 36.7–61.7 | 36.7 |
| S2 full | 38.8 | 44.8 | 38.8–48.4 | 37.9 |
| S2 no verification | 37.7 | 42.7 | 37.7–44.4 | 37.7 |
| S2 bare | 37.3 | 43.9 | 37.3–71.0 | 37.4 |

Under the plan's rule every S2 variant is a **tie** with S1: their differences (≤ 2 ms) lie
inside the reference's spread (24 ms).

What the verification costs and buys: 0.34 ms per P2 decision (`kkt`, measured alone), ~1.1 %
of a decision; it caught **two wrong "optimal" answers** in this experiment (Clarabel's LP
3.3e-4 off; HiGHS's unscaled QP 2 % off) and HiGHS's QP duals 3.5e-6 off.

### B. Warm start between consecutive decisions (`results/x16_b.json`)

20 decisions of P2 (prices and liabilities moved by a random walk; same structure); HiGHS with
the previous decision's basis against cold, min over decisions 1–19:

| | Cold | Warm (basis) |
|---|---|---|
| Wall per decision | 24.1 ms | **11.5 ms** |
| Simplex iterations | 41 (min) | 7 (min) |
| Plans, warm vs cold | | max abs difference **1.05e-6 units** |

Five processes, 8-decision sequence: cold 312 ms, warm **155 ms** (min; medians 372 / 203).
OSQP (P5, 3 decisions): warm (x, y) 1.29 s against 2.0 s cold, but later decisions end
`inaccurate` and plans differ by up to 33 units: not a usable QP warm path at 1e-7.
MIP start (previous plan) on P6: SCIP 4.03 s both ways; HiGHS 8.2 against 9.1 s on one
decision: no measurable gain.

### C. Checkpoint (`results/x16_c.json`)

Decisions 0–9 of P2 warm; the basis after decision 4 saved as arrays (`WarmStart.to_npz`:
**6,993 bytes**: int8 per column and row, 6,029 + 438); a fresh process loads it and runs
decisions 5–9: plans **bit-equal** to the uninterrupted run. A restart without the basis (cold
at decision 5) gives plans that differ by up to **6.8e-8**. So for optimiser policies the
basis as arrays is **mandatory** in a checkpoint if a restarted run must reproduce the
original bit for bit. The native object does not pickle; `WarmStart.__getstate__` converts.

### D. Threads (`results/x16_d.json`; 24 solves serial against 4 threads × 6)

| | HiGHS LP | Clarabel LP | HiGHS QP | Clarabel QP | SCIP LP |
|---|---|---|---|---|---|
| Speed-up on 4 threads | 2.38x | 3.08x | 3.08x | 3.33x | **1.00x** |

SCIP holds the interpreter lock (as X-OPT3 found for pyscipopt): parallel runs that use SCIP
need processes. HiGHS's 2.38x on 28 ms solves includes Python work outside the solver.

### E. Errors and infeasibility (`results/x16_e.json`, `log_e.txt`, `log_e5_raw_nan.txt`)

| Case | What comes back |
|---|---|
| E1 P2 + "DV01 ≥ 1.3 × liabilities'" (stated in PuLP syntax) | all five back ends `infeasible`; names (protocol `explain`): **`duration hi`, `duration stress`** from HiGHS, Clarabel, OSQP, CVXPY; SCIP's IIS the same two rows |
| E2 P5 + "buy half the portfolio" inside 15 % turnover (QP) | HiGHS and Clarabel `infeasible`; names: **`big purchase`, `self-financing`, `turnover`** |
| E3 P3 without its limits (unbounded) | HiGHS, Clarabel, OSQP `unbounded` |
| E4 P6 with a 2 s time limit | HiGHS `time_limit` with an incumbent at gap 7.4 %; SCIP `time_limit` at gap 4.2e-4 |
| E5 NaN in one cost | protocol: `error`, "cost of buy[5] is nan", before any solver call. **Raw HiGHS (check bypassed) did not return in 90 s with a 30 s time limit**; Clarabel NumericalError; OSQP iteration limit |
| E6 MIQP on HiGHS | refused before solving, naming SCIP, CVXPY, subprocess |

How the names are found (`m2opt.pulp.explain`): an IIS if the back end gives one (SCIP);
otherwise HiGHS's dual ray on the same rows and bounds (quadratic part and integrality
dropped). Found during E and fixed: HiGHS's default IIS strategy returned a valid but
**empty** set, and strategy 2 a large non-minimal one, where the dual ray named exactly the 2
and 3 conflicting rows; Clarabel's own certificate put irrelevant tracking rows first.

### F. S3 (CVXPY) and S4 (subprocess) (`results/x16_f.json`)

| P2 (LP) | Wall | of which |
|---|---|---|
| S2 HiGHS in process | 43 ms | |
| S3 CVXPY (→ HiGHS) | **176 ms** | canonicalisation 61 ms, solver 116 ms (CVXPY's own HiGHS settings) |
| S4 persistent worker | 59 ms | 1.36 MB pickled per call |
| S4 fresh interpreter per solve | **770 ms** | |

P5 (QP): CVXPY → Clarabel 524 ms against 366 ms for the Clarabel adapter.

### Fixes made because of these results

1. HiGHS refuses `threads=1` once another user in the process (CVXPY's interface) started its
   scheduler differently: the adapter got "Solve error" silently. Retry with `threads=0` (as
   almopt does), recorded in `diagnosis`.
2. Basis kept as the native object between decisions; arrays only for checkpoints.
3. Infeasibility names from HiGHS's dual ray for every back end (above).
4. SCIP's polish re-solve by Clarabel (HiGHS's QP took the whole 120 s on P5i).
5. Input check before any solver call (E5).
6. `auto` routing by evidence: LP → HiGHS, QP → Clarabel, MILP → SCIP, MIQP → SCIP.

## Result against the pass condition

1. **Pass with a limit**: LP, QP, MILP solved to optimality through the protocol; MIQP is
   routed (SCIP) and returns a plan, but **not to optimality within 120 s** at W1 size (gap
   3.5e-4). The class is supported; the size is not, with free solvers.
2. **Pass under the plan's 5-process rule** (all differences are ties); **in one process 4.5 %
   without verification (pass) and 8.1 % with it (fail)**. The verification is ~1.1 % of a
   decision; the rest is the input check, warm state and record.
3. **Pass** for HiGHS, Clarabel, OSQP and SCIP on their accepted classes (OSQP's iteration-limit
   case excepted).
4. **Pass**: 6,993-byte checkpoint, resume bit-equal; cold restart 6.8e-8 off.
5. **Pass after the fixes**: every back end names the conflicting rows, the same rows.

## What this means

- **Choose S2**: a thin neutral protocol — standard form in, result record out, warm state as
  the solver's object with arrays on demand — with HiGHS (LP), Clarabel (QP) and SCIP (MILP,
  MIQP) behind it. Against S1 it costs a tie (5 processes) to ~6 % (one process) and buys:
  a second solver where HiGHS is weak (QP: HiGHS 2.6x slower with inexact duals; MILP: HiGHS
  9.5x slower on P6), routing of MIQP, uniform names for infeasibility, an input check (a NaN
  hangs HiGHS), and a solver-independent verification that caught two wrong "optimal"
  answers. S3 loses: 4x the time per LP decision (176 against 43 ms) and CVXPY's settings
  instead of the project's; it stays useful as the independent formulation in X4. S4 loses:
  +15 ms per decision with a persistent worker and +0.7 s with a fresh one; it is the right
  tool only to isolate a solver that holds the interpreter lock (SCIP) under parallel runs.
- **Verification on by default** (recommendation): it is the only thing that notices a solver
  returning a wrong "optimal"; 0.34 ms per decision. It can be turned off per strategy
  (`verify=False`) where the 5 % budget binds and the problem class is LP on HiGHS.
- **Checkpoints of optimiser policies hold the basis as arrays** (C).
- **Integer problems**: 21 s per solve on HiGHS is not an inner-loop proposition (49 decisions
  ≈ 17 minutes per run). The protocol offers a time limit with the incumbent returned and its
  gap (E4: 2 s gives 7.4 % on HiGHS, 4.2e-4 on SCIP), a gap tolerance, and another back end
  (SCIP 2.2 s, same objective). SCIP holds the interpreter lock, so in parallel runs it needs
  processes.
- **Accuracy of warm plans**: a warm decision differs from a cold one by up to 1.05e-6 units.
  This feeds X10 (the outer solve at 1e-7 sees it) and the reproducibility modes of D-M0.

## Not done, limits

- Synthetic decision data only; the 49 real decisions of the captured optimiser run are to be
  put through the protocol by a later worker (entry point: `m2opt.decision`, see X4 record).
- One MILP and one MIQP instance: the HiGHS/SCIP ranking rests on P6 alone.
- Free-threaded Python not tried here (X-OPT3/4 did for HiGHS).
- QP warm start: only OSQP takes one, and it is not accurate enough; HiGHS's QP solver was not
  given a basis; Clarabel has none.
- OSQP and SCIP on QP are not usable at 1e-7 in the time measured; not tuned further.
- Part A was measured before the fixes; its overhead figures (3.4 ms on P2) include the basis
  conversion since removed (A2 replaces them).

## Failed or abandoned attempts

- The first E5 run hung for over 10 minutes inside HiGHS on the NaN cost; killed; led to the
  input check.
- The first E2 construction (edited row bounds in place) was not infeasible; replaced by a
  conflicting constraint stated in the PuLP syntax.
- HiGHS IIS strategies 0 and 2 tried for names (empty / non-minimal); replaced by the dual ray.

## Reproduce

```
cd devnotes/alm/experiments/m2/p1/x16
python bench_x16.py a a2 b c e f d     # ~25 min; results/x16_<part>.json and logs
python e5_raw_nan.py highs              # under `timeout 90`: does not return
python scaling_check.py                 # HiGHS QP without scaling
python timing_mp.py run results/x16_timing_5proc.json 5 x16:s1_cold x16:s1_keep_basis \
    x16:s2_full x16:s2_no_verify x16:s2_bare x16:seq_cold x16:seq_warm
```
Environment: `pip install -r devnotes/alm/m2opt/requirements.txt` (CPython 3.13).
