# lifelib ALM — research and delivery plan

**Status:** draft v0.1 (pre-critique), 2026-12-01. Companion: [`ARCHITECTURE.md`](ARCHITECTURE.md).

## 1. How this plan works

* Every architectural choice (C1..C16) is settled by a **decision record** in
  `devnotes/alm/decisions/Dnn-*.md`: options, evidence, decision, what would reopen it.
* Evidence comes from **experiments** (`devnotes/alm/experiments/Xnn-*/`, each with code, raw
  results JSON and a `REPORT.md`) and **research notes** (`devnotes/alm/research/Rnn-*.md`).
* Each experiment states hypotheses with a numeric pass/fail threshold *before* it runs.
* The orchestrator reviews every report independently (re-runs the headline benchmark alone on a
  quiet machine, reads the generated code for any "native" claim, checks parity against an
  independent oracle) and sends it back if a claim is not supported.

### Experiment protocol

1. Baseline branches as in `ARCHITECTURE.md` §1; shared venv `/home/user/.venv-alm`
   (CPython 3.13, Cython 3.3). An experiment that changes modelx or modelx-cython works in its
   own git worktree and its own venv so that others keep a stable toolchain.
2. Timings: fresh process, warm-up excluded and reported separately, minimum and median of at
   least 7 repeats, pinned to one core (`taskset -c`), machine load noted. Never report only a
   ratio: always absolute times and the workload size (instruments, active instruments, flows,
   months, calls).
3. Memory: peak RSS of a fresh process and retained objects after the run.
4. Parity: live vs exported vs compiled to 1e-10 relative unless stated; kernels against an
   independent oracle (closed form, QuantLib, or a naive Python loop written separately).
5. A "native" claim needs a generated-C audit (no `PyObject_Call*`, `PyNumber_*`,
   `__Pyx_PyObject_GetAttr*` in the hot function) attached to the report.
6. Report what failed and what was not run.

## 2. Target workloads and budgets (proposed; to be confirmed with the owner)

| ID | Workload | Size | Budget (compiled, 1 worker unless stated) |
|---|---|---|---|
| W1 | Outer projection, one scenario | 10,000 catalog instruments (5,000 initially active, sustained by reinvestment), 600 months, annual rebalance, 10,000 liability policies | <= 5 s excluding liability collects; <= 1 GB |
| W2 | Risk snapshot at one `(s, t)` | 10,000 instruments x (base + 12 key rates + spread + FX) | <= 20 ms |
| W3 | BEL at t0 (SBA) | 9 paths x funding solve, 5,000 instruments, 600 months | <= 10 s; <= 1 GB |
| W4 | Stochastic outer run | 100 scenarios x 600 months, W1 size | <= 10 min on 8 workers; <= 4 GB |
| W5 | Future EBS | BEL + RM at 30 annual points on 100 scenarios | feasibility to be established (see §2.1) |
| W6 | ABS | 10,000 loans, 360 months, 2-5 tranches, valued at 30 annual points | <= 1 s per valuation point |

### 2.1 Scale arithmetic that shapes the architecture

* **Asset side of W5.** 100 scenarios x 30 points x 9 paths x ~8 trials x ~480 months
  ~= 1.0e8 inner portfolio-months. At 0.1 ms per inner month (the order the prior prototypes
  reported for 5,000 bonds) that is ~3 h on one worker. Sharing unit economics across trials
  and a solver that needs 3-4 trials instead of 20 are therefore first-order, not refinements.
* **Liability side of W5.** With one-way coupling, liabilities are funding-independent: one book
  projection per `(s, t, k)` = 27,000 book projections. The DV01 baseline measures 0.24 ms per
  policy valuation (40,950 valuations in 9.85 s), so 1,050 policies cost ~1.9 h and 10,000
  policies ~18 h on one worker. **The nested liability valuation, not the asset kernel, is the
  likely bottleneck of future EBS**; W5 needs grouping, path reuse or a proxy, and this must be
  decided before M6.
* **Memory.** Units held `qty[N]` for N = 10,000 over 600 months is 48 MB per retained run;
  unit values with 14 shocks is 1.1 MB per month. Retaining either per trial per path per point
  is impossible; retaining one window is trivial. Lifetimes (§3.1 of the architecture) are a
  correctness requirement of the design.

## 3. Hypotheses

| ID | Hypothesis | Tested by | Threshold |
|---|---|---|---|
| H1 | For standard instruments, one array-valued Cell per family calling a batch kernel beats scalar per-instrument Cells through compiled `collect` | X2 | >= 10x at 5,000 instruments per valuation; if < 3x, prefer scalar Cells for transparency |
| H2 | Python-authored Cython kernels match handwritten C++ | X2 (re-check of prior probe) | within 15% |
| H3 | Calling kernels through Python from compiled Cells costs a material share of an inner month | X1 | if boundary cost < 5% of a W3 trial, the typed external interface is deferred |
| H4 | A typed external interface can be added to modelx-cython generically (no finance semantics) and keeps live/export/compiled parity | X1 | generated-C audit clean; parity 0 ulp |
| H5 | Nested disposable scopes bound peak memory to one trial plus shared scenario data, at < 5% time overhead per scope | X3 | measured on a 4-level toy nest |
| H6 | Window retention or a fold removes the need for explicit clears in time recursions | X3 | retained objects independent of horizon |
| H7 | A generic secant-bracket solver needs <= 5 trials per funding solve on realistic residuals and never returns the infeasible side | X4 | measured on linear, kinked and non-monotone residuals |
| H8 | Premium calibration works on the baseline today through `collect(args)` | X4 | live/export/compiled parity |
| H9 | Compiling the Cell layer of the portfolio recursion gives a material gain over export once kernels are native | X5 | report the ratio; if < 1.3x, compiled Cells are optional for the asset side |
| H10 | The end-to-end skeleton (market, bonds, portfolio, MYGA liabilities, KRD rebalance) meets W1 scaled down, with the time split measured | X5 | profile sums to wall time within 10% |
| H11 | Scalar loan Cells through collect are within 3x of vector Cells for 10,000 heterogeneous loans and faster for <= 100 cohorts | X7 | absolute times |
| H12 | LP assembly from preallocated arrays plus stateless HiGHS keeps the optimiser under 20% of W1 | X8 | measured |
| H13 | Derivative and multi-currency kernels match QuantLib to 1e-10 per unit, including CSA discounting and basis | X6 | parity table |
| H14 | SBA BEL on a mixed portfolio can share >= 80% of work across funding trials | X9 | trial time vs cold time |
| H15 | Future EBS (W5) is feasible only with liability reuse/grouping | X10 | measured extrapolation |

## 4. Choices, alternatives and how each is decided

| # | Choice | Alternatives | Decided by | Decision due |
|---|---|---|---|---|
| C1 | Asset Cell granularity | (a) array per family; (b) scalar per instrument via collect; (c) hybrid by family | X2 | M0 |
| C2 | Kernel form | (a) typed records + functions; (b) engine `cdef class` with methods; (c) C++ | X1, X2 | M0 |
| C3 | Kernel reach from compiled Cells | (a) cimport via spec; (b) Python calls; (c) native sources copied into the model | X1 | M0 |
| C4 | Nested lifetimes | (a) `evaluate` scopes; (b) fold; (c) explicit clears; (d) external driver | X3 | M0 |
| C5 | Recursion state retention | (a) window; (b) fold carry; (c) whole-run retained then released with the trial | X3 | M0 |
| C6 | Loan representation | (a) scalar via collect; (b) vector Cells; (c) rule by pool size | X7 | M5 |
| C7 | Evolving universe | (a) per-scenario catalog with candidates; (b) run-time append; (c) generic reinvestment buckets | X5, X8 | M1/M4 |
| C8 | Rebalancing | (a) LP on tradable units; (b) QP; (c) rules | X8 | M4 |
| C9 | Hedge linkage | (a) packages + overlays; (b) free rows | X6, X8 | M4 |
| C10 | Collateral | (a) cash VM per netting set; (b) none | X6 | M4 |
| C11 | Scenario dimension | (a) ItemSpace + parallel collect; (b) arrays over scenarios | X5 | M1 |
| C12 | Packaging | (a) separate wheels; (b) native sources; (c) both | X1 | M2 |
| C13 | Solver | (a) generic function; (b) modelx construct; (c) external loop | X4 | M2 |
| C14 | Liability coupling | (a) one-way; (b) two-way | X9, R1 | M6 |
| C15 | Dates | (a) exact dates, monthly steps; (b) integer months | X6 | M3 |
| C16 | Accounting basis | (a) market value; (b) + amortised cost | R1 | M6 |

## 5. Experiments and research

### Wave 1 — foundations (gate M0)

* **X1 Typed external interface.** On modelx-cython `pr/collect-10`: measure the cost of a
  compiled Cell calling an external Cython module today (Python call, `object` record, attribute
  reads, memoryview hand-off); design and prototype a generic spec-driven `cimport` path for
  module functions, extension-type References and extension-type Cell returns; compare with the
  `native_sources` route; live/export/compiled parity. Output: D2, D3 inputs, a patch and tests.
* **X2 Asset granularity and kernel form.** Fixed-rate bonds at 100 / 5,000 / 20,000 with
  realistic schedules: (a) batch kernel from an array Cell, (b) scalar `Bond[idx]` Space through
  compiled `collect` at 1 and 4 workers, (c) NumPy-in-Cell; values, monthly receipts, 14-shock
  risk; live/export/compiled; C++ comparator for the kernel. Output: D1.
* **X3 Scopes and retention.** In modelx `pr/collect-5`: characterise what `collect` cannot do
  for the nest outer `(s,t)` > path `k` > trial `b` > month `u`; prototype the smallest
  generalisation (nested/bound-child evaluate, inheritance of the declaration, shared parent
  values) and a retention mechanism for recursions (window vs fold); measure retained objects,
  RSS and overhead; export parity. Output: D4, D5 and a patch with tests.
* **R1 Bermuda EBS requirements.** From primary BMA sources where reachable: SBA mechanics
  (scenarios, eligible assets, reinvestment/disinvestment, default and downgrade costs,
  transaction costs, lapse/expense treatment), standard approach alternative, risk margin (cost
  of capital, which risks, projection of the BSCR), BSCR structure relevant to assets
  (fixed-income, currency, concentration, interest-rate/liquidity), and what each requires of
  the calculation graph. Every statement tagged *verified with source* or *unverified*.

### Wave 2 — vertical slice and solver (gate M1/M2)

* **X4 Solver.** Generic root finder; residual through `collect(args)` today and through scopes
  after X3; toy funding problems (linear, kinked, lot-size non-monotone) and premium calibration
  on an existing lifelib SEC model.
* **X5 Walking skeleton.** One model: `Scenarios` (deterministic + one G2++ path), `Market`,
  `Assets` (fixed bonds), `Portfolio` recursion, `Liabilities` from `dv01_sec`, annual KRD
  rebalance by rule with reinvestment candidates. Live/export/compiled; time split; W1 scaled.
* **X6 Derivative and multi-currency kernels.** FRN, IRS, FX forward, FX/XCCY swap with CSA
  discounting, fixings, basis; QuantLib oracle; signed receipts by currency; collateral account.

### Wave 3 — management actions, ABS, Bermuda

* **X7 Loans/ABS**: scalar vs vector, waterfall Cells, conditional valuation, `FlowBook` hand-off.
* **X8 Mandate optimiser**: LP assembly, tradable units and packages, sustained active book.
* **X9 SBA BEL on mixed assets** at t0 with the solver; sharing across trials.
* **X10 Future EBS feasibility**: nested BEL/RM at `(s, t)`; liability reuse strategies.

## 6. Milestones

| Milestone | Outcome | Exit gate |
|---|---|---|
| **M0 Foundations decided** | D1-D5 recorded; R1 written; architecture v1.0 | every H1-H6 has a measured answer; orchestrator has reproduced each headline number |
| **M1 Walking skeleton** | single-currency bonds + MYGA liabilities + annual KRD rebalance on one model, three runtimes | parity; W1 (scaled) time split published; H9, H10 answered |
| **M2 Platform ready** | scopes, retention, solver, typed external interface as reviewable branches with tests and docs | modelx and modelx-cython test suites green; no finance semantics in either; upstream PR drafts ready for the owner |
| **M3 Instruments and market v1** | FRN, IRS, FX forward, FX/XCCY swap; multi-currency accounts; shocks; ESG adapter | H13; no look-ahead test; W2 |
| **M4 Management actions** | mandate optimiser, packages, overlays, cash VM collateral, sustained book | H12; replay test of every trade plan; W1 full size |
| **M5 ABS** | loan Cells, waterfall, conditional valuation, in-portfolio | H11; W6 |
| **M6 Bermuda EBS** | SBA BEL on mixed assets at t0, risk margin, BSCR; then future points | R1 statements used are *verified*; W3; W5 feasibility answered |
| **M7 Library release** | lifelib `alm` library, docs, tests, premium-calibration example | lifelib conventions; CI green |

## 7. Risks

| Risk | Mitigation |
|---|---|
| Platform patches diverge from what upstream accepts | keep each extension generic, small, separately tested; owner reviews API before M2 |
| Benchmarks on run-off books flatter the kernels | W1 requires a sustained active book; report active counts |
| Regulatory method wrong in detail | R1 before M6; "verified/unverified" tags; no regulatory claim in docs without a source |
| Liability nesting dominates W5 | measure in X10 before designing RM/BSCR at future points |
| Shared 4-core machine distorts timings | protocol §1; orchestrator re-runs headline numbers alone |
