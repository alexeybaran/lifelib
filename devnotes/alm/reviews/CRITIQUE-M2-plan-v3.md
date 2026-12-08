# Critique of PLAN-M2.md v3 (second critique)

Reviewed: `devnotes/alm/PLAN-M2.md` v3 (2026-12-08), including the revised §1 item 1. That item
asks for a choice made for every component, with complete justification, and no shortlists.
Method: read the plan in full and checked its claims against the code (`core/model/cells_run.py`,
`core/almcore/portfoliolib/*`, `core/almcore/mandate/*`, `core/model/compile.py`,
`core/INTERFACES.md` §2, `ARCHITECTURE.md` §3/§4.2a), against the modelx fork's threading
documentation (`/home/user/modelx`, `modelx/core/api.py`), against the two venvs, and against prior
reports (`perf/REPORT.md`, `experiments/x-opt3..5`, `decisions/D-M0-wave1.md`). No builds or runs
were made beyond imports and greps.

Marks: **[V]** verified in code, data or a report; **[R]** reasoned, not run.

## Verdict

1. v3 does follow the owner's direction in its framing (libraries, a trivial default, an
   expressive optimiser, aggregate-first, toolchain free). But its central technical bet, A3, is
   neither aggregate in cost nor new: it is per-instrument arithmetic on precomputed tables, and
   it is the structure Milestone I already has.
2. The genuinely aggregate option is exact under the plan's own default. Fixed proportions with
   pro-rata trades keep composition within a class, so class × vintage aggregation is exact. The
   plan dismisses it (A4) as an approximation and never tests it.
3. Measured against the new deliverable (a firm, justified choice per component), the plan
   experiments on about half the components. Seven components (scenario, market, instruments,
   portfolio policies, report, kernels, assembly) have no experiment able to make the losing
   alternatives lose on evidence. Mixing and threads also rest on modelx properties the plan has
   not checked and that the fork's documentation already constrains.

## MAJOR findings

### M1. A3 is not aggregate-first in cost; the aggregate option is A4, and A4 is exact under C1

**Evidence**
- [V] §6 A3 is defined as "monthly aggregates are products of `q` with table columns". With
  `q` per instrument, that is O(n_instruments) work per month per aggregate column, the same order
  as A2. The saving is valuation done once per path instead of once per run.
- [R] That saving only exists when several runs share a path:
  - R1 is one run per path.
  - R5's "many scenarios" are separate paths, with no sharing.
  - So on R1 and R5, A3's table build is A2's monthly valuation moved earlier, not removed.
- [V] Unit costs from `perf/REPORT.md` are 289 ns per instrument per valuation call, and receipts
  are 4.16 µs fixed + 8 ns per item. [R] For the W1 opening book (5,000 instruments × 600 months):
  - the build is ≈ 5,000 × 600 × 289 ns ≈ **0.87 s per path**, the same as A2's valuation;
  - value tables (pv, pvc, pvd) take ≈ 72 MB, and receipts by leg ≥ 24 MB per currency;
  - monthly risk with 17 columns takes **≈ 408 MB**. `ARCHITECTURE.md` §3 says "Monthly K
    (672 MB) is never built", and v3 reintroduces it as "risk … by month".
- [R] Candidates (≈ 1,006 per decision × 49 decisions ≈ 49k instruments):
  - tabulated eagerly: ≈ 4.3 s and ≈ 350 MB per path;
  - built lazily for those bought (≈ 8k): ≈ 0.7 s and ≈ 60 MB.
  H3 has no number to compare these with, because its bound is "(budget)".
- [V] §6 C1 makes the default "trade to target pro rata within a class". [R] Pro-rata trades keep
  the relative weights inside a class fixed. So `q_i = s_c(t) · w_i` holds exactly:
  - matured instruments contribute zero through their table columns;
  - purchases of new instruments start a new (class, vintage) group with its own fixed weights.
  The class tables `Σ w_i · T_i` are then exact, the monthly run is O(classes × vintages) (≈ 10 ×
  50 = 500 rows against 5,000–50,000 instruments), and detail reconciles exactly by
  `q_i = s_c w_i`.
- [R] Vintage groups are exactly what holding-period haircuts need (M2 below). §6 instead
  describes A4 as "a modelling approximation unless groups are exactly homogeneous". Under C1 they
  are exactly homogeneous in the sense that matters: fixed weights.

**Why it matters.** The owner asked for performance to be "best when reporting aggregated
figures". A3 does not change the order of the monthly work, and the exact aggregate option is
ruled out by a misstatement. H1's 2x threshold could pass or fail on table-building details
without ever testing the option that matches the owner's words.

**Change**
- Add A3' (class × vintage aggregation, exact under C1 and pro-rata policies), and make it the
  lead to attack.
- Keep A3 (per-instrument `q`) as the fallback for strategies that trade individual lines
  (optimisation, C2).
- State that the per-path valuation floor (≈ 0.87 s at W1) is common to A2, A3 and A3', so the
  axis-A comparison is about monthly work only.
- Drop monthly K, unless a named policy reads it.

### M2. The non-linearity list in §6 is incomplete and partly wrong; several items break A3, not just "need lots"

**Evidence.** [V] Per item, from the code:

| Item (code) | Linear in `q`? | Survives A3 / A3'? |
|---|---|---|
| Netting-set MTM, VM (`mtm_by_netting` bincount; `csa.vm_by_netting`, `coll_matrix` on set aggregates) | yes, then a max per set | yes for both, as §6 says |
| Stressed buffer `csa.buffer(..., mode='net'/'gross')`: `max(0, max_s(-Σ d))` or `Σ max(0, -d)` per row | gross mode is per-instrument non-linear | net: yes. Gross: needs per-row `d`, so it falls back to per instrument; not in §6 |
| Holding-period haircut (`haircuts.HaircutRule`, rate schedule by `(held-1)//period`, max over matching rules; `helpers.months_held` from `pk_origin`) | rate depends on (package, birth month) | A3: needs lots. A3': natural (vintage = birth month) |
| Haircut on receipts per leg (`portfoliolib.receipts_ccy`: "the last package's rate" per leg) | order-dependent quirk | must be specified, not just reproduced; neither survives bit-equal without per-package order |
| Encumbrance (`cells_run.enc`: `np.minimum(prev, max(q, 0))` per package) | per-package min | A3: yes with per-instrument `q`. A3': only if encumbrance is pro rata in a class |
| Funding sale, priority mode (`funding_sale`: rows sorted by `liq_rank`, origin id; greedy with relief segments, filter `lq - rl > 0`) | piecewise, order-based per package | no: lot identity and ordering; A3 degrades to A2 |
| Funding sale, pro-rata mode (closed form with kink `k0 = free_left / Rt`) | piecewise-linear in aggregates | yes for both |
| Reinvestment (`reinvest_pool`: issuer room from per-package `holdings_by_label`; par-struck new instruments each month on that month's market; `plancheck`) | run- and path-dependent new rows | new table rows **per run**, not per path: this breaks "tables computed once per path and shared", which §6 does not list |
| Cash-flow bracket buffer (`buffers.bracket/buffer` over expected cash flows) and the decision ladder | needs expected-as-of-node tables | A3 needs E-tables per decision node, not realised R; see M5 |
| Irregular supplier (`INTERFACES.md` §2 `FlowBook`: R realised, E expected as of node, V/K at nodes, L last receipt) | linear per row | yes, but E is a 3-D table `[row, node, month]`; not counted in H3 |
| Snap-to-zero tolerance in `apply` | per instrument | minor; a reconciliation hazard (M5) |

**Why it matters.** §6 says "A3 degrades to A2 for the parts that need lot identity". Two items
are worse than that:
- priority sale needs ordering over individual packages;
- reinvestment makes tables run-dependent, not just lot-dependent.

So the "computed once per path and shared" property fails for any strategy that buys new
instruments, which includes C1's "reinvest to target".

**Change**
- Make P0's inventory the table above (it is a desk task of hours, not an experiment).
- Fix the C1 policy set so that every default policy is pro rata. Then A3' covers the default
  path exactly.
- Mark priority sale, gross buffer and issuer-room reinvestment as "detail strategies" that run
  on A3.

### M3. The relation to ARCHITECTURE §3 is misstated: Milestone I already is §3; its cost has other causes

**Evidence**
- [V] `ARCHITECTURE.md` §3/§4.2a already specify unit economics per path, cohorts, and
  decision-determined cohorts owned by the run.
- [V] `decisions/D-M0-wave1.md` D7 records "decision-determined cohorts belong to Portfolio[s],
  not Assets[s]".
- [V] M1 implements that structure: `cohort(d)`, `cohort_R(d)`, `val(d, t)` in `cells_run.py`.
- [V] `perf/REPORT.md` locates M1's cost in about 12,000 per-cohort per-month calls (each with a
  fixed overhead: receipts 4.16 µs, ladders 14.4 µs, held risk 11 µs) and in monthly valuation
  required by the operating base and margin.

**Why it matters.** The plan calls A3 "the original structure … made the organising principle",
which implies M1 drifted from it. It did not. The lesson from M1 is call granularity (many small
calls) and monthly valuation, not a missing table layer. An experiment designed around the wrong
diagnosis can confirm A3 for the wrong reason: A1+ with "shared unit values" is already A3 at
cohort granularity.

**Change**
- Restate the diagnosis: cost = calls × fixed overhead + monthly valuation.
- Define the axis-A options by **granularity of the monthly state**: per cohort (A1+), per
  instrument stacked (A2/A3), per class × vintage (A3').

### M4. Optimisation (axis D) ignores three finished experiments and the owner's standing PuLP decision; X4 repeats X-OPT3

**Evidence**
- [V] `experiments/x-opt3/REPORT.md` already benchmarked scipy, highspy, PuLP, linopy,
  PyOptInterface, CVXPY, OR-Tools, Pyomo, python-mip and pyscipopt on the same problems. It
  recorded:
  - the same optimum everywhere; CVXPY 2–3x slower per decision;
  - linopy silent misalignment and stale CVXPY-DPP as hazards;
  - on 3.14t, OR-Tools and pyscipopt (and `import pulp` when OR-Tools is installed) re-enable the
    GIL, and Pyomo fails (`OSError: Bad file descriptor`).
- [V] `x-opt4` produced the friction log behind `abs`, `max`, `pwl`, `shift`, `tier`, `where` and
  named labels, from eight cookbook mandates.
- [V] The owner's direction in D-M0 (lines 906–915) is "Use pulp syntax unless it has performance
  implications". `almopt.pulp` was merged at 2d50a1b: real PuLP models run unchanged, 13 ms vs
  364 ms at 5k/1k. **It is not in `core/almcore/mandate/`** [V].
- [V] The mandate layer (`expr.py`, `model.py`, `solve.py`, `text.py`, `xmandate.py`):
  - **is already a measures-style layer**: labelled vectorised expressions, `Attr`, group sums
    `sum(by=)`, named soft and banded constraints, duals by name through `binding()`, `to_lp`;
  - is LP only: no QP, and MIP is not wired. `NonLinearError` says "minimising it needs
    integers".
  - D1's "about 3,000 lines" is 2,901 for five files; the package is 5,681.
- [V] Venvs: `/root/.venv-alm` (3.13, GIL) has only highspy 1.16.0 and scipy. It has none of
  cvxpy, linopy, pyomo, pulp, ortools, mip, clarabel, osqp, scs, and no pip. `/root/.venv-alm-ft`
  (3.14t) imports highspy, scipy, numpy, modelx, modelx_cython and pandas with the GIL still off.
- [V] PyPI currently lists cp31x-t wheels for cvxpy 1.9.4, osqp, scs, pulp, pyomo, highspy and
  scipy, and cp313t for ortools; clarabel has none (CVXPY's default conic solver). linopy is pure
  Python (needs polars). Installed behaviour on 3.14t is unverified, and X-OPT3's GIL findings
  predate these wheels.

**What X4 will show** [R]: line counts and build times similar to X-OPT3, plus a blind reader's
taste. **What it will not show**:
- whether QP and MIP work in our layer;
- whether a user can write a new problem without help (the owner's "intuitive");
- behaviour under threads with several solves at once.

The six problems are LP-heavy. Only one is QP; none is MIP (§6 D4 lists lot sizes and
cardinality) and none is multi-period, so D4 cannot be decided from them.

**Change**
- Replace X4 with a short gap test on the existing layer: add QP through highspy and a MIP through
  HiGHS, and move `almopt.pulp` into core as the user-facing syntax, per the owner's decision.
- Write the six problems plus one MIP (cardinality) and one two-period problem in that layer, and
  in one external library (CVXPY, the only one with native QP and a free-threaded wheel).
- Judge with X-OPT4's friction-log method by an independent worker, not by blind ranking.
- Recast D3 as "measures generated from the unit tables, fed to the existing layer", not a new
  layer.

### M5. Detail on demand (B2/H6) cannot reconcile to 1e-12 relative as specified, and B3's replay is not "exact by construction"

**Evidence**
- [R] T-1 and H6 ask for 1e-12 **relative**. Several aggregates are differences of large
  numbers near zero: net cash after the sweep, netting-set MTM, VM, net buffer. A recomputation
  that sums in another order (per instrument, or per cohort) differs by about 1e-16 × the gross
  terms, which is unbounded relative to a near-zero net.
- [V] `apply`'s snap tolerance and the `max` in netting and buffers make the recomputed path
  discontinuous at ties.
- [R] B2 retains "aggregates and the trade record", not `q`. Recomputing month t's detail
  therefore means replaying trades from month 0, or keeping `q` checkpoints. Neither is costed.
- [V] `core/model/replay.py` is independent code: it takes leg values per unit from the model
  (`R.val(d, t0).lv`) and recomputes receipts. X-SKEL found the identities to ≤ 5e-16 and the
  replay exact on its fixture. That is evidence, not construction, and it covered the M1 chain,
  not the new libraries.
- [V] The P-FIX and bermuda reports show that retention, not arithmetic, dominated memory:
  +450 MB per kept trial, 1,427 → 2,408 MB flat after trial 14. They also found the stale
  exported-Reference bug (bermuda REPORT, line 390).

**Change**
- Use a mixed tolerance: absolute, scaled by the gross sum of terms, plus relative. Fix it
  once, as T-3 already intends.
- Specify that B2 keeps `q` at decision dates (it changes only there under C1) and recomputes
  between decision dates; under A3' it is `s_c(t)` per group.
- Make the B3 replay share the identity kernels with the fast path, so that equality *is* by
  construction.

### M6. Mixing (H7/J2) and threads (H9, §5 point 4) rest on modelx properties that the fork already documents as missing

**Evidence**
- [V] `compile.py` lines 459–513:
  - `bind(target, source)` sets the static Spaces' `__slots__` data References by name;
  - `load_bound` loads a compiled and a source package **of the same model** and checks the
    horizon against the declared ranges.
  - There is no mechanism for a compiled package as a *component* of a different live or
    exported model.
- [V] `compile.py:291`: every numeric argument of a cached Cell needs a declared range. A
  compiled liabilities block called with a run's own horizon or trial values must fall inside
  them.
- [V] The modelx fork (`api.py`, about lines 1480–1580):
  - "Only the exported package supports threads. The modelx model it was exported from does not."
  - Shared Spaces need `locked_spaces`: a single model-wide RLock, so "every calculation in a
    locked Space waits for the one lock". They must be prewarmed single-threaded and cannot be
    pickled or deep-copied.
  - `del space[args]` is unsafe while other threads call the Space.
  - Packages not declared free-threading-compatible re-enable the GIL (pandas 2).
- [V] Exported models do not clear dependent caches when a Reference is reassigned (D-M0 D4,
  and the bermuda line-390 bug); with `__slots__`, assigning a new Reference in a formula raises
  `AttributeError`.

**Why it matters** [R]
- §5 row 1 makes live modelx a full-size runtime, but live modelx cannot run threads. H9 and
  G1 ("on threads") therefore hold only for exported or compiled packages.
- Per-path tables shared across threads in a Space are either locked (serialised) or must be
  prewarmed before the threads start. Either way, "shareable between threads without copying"
  (§5 point 4) is only true for plain objects outside Cells.
- Live → compiled coupling through References risks silently stale caches, the same bug class as
  line 390.
- Realistic J2 is therefore J3 (arrays across the boundary) or a new compiler feature. H7's pass
  threshold ("the needed change is small and identified") lets "a new feature" pass as small.

**Change**
- Do X7 as a half-day spike at P0, not P2:
  - load a compiled liabilities package next to a live R1 and pass arrays across;
  - try Reference binding and record the staleness;
  - run four threads on an exported R1 with `locked_spaces`.
- State in §5 that threads mean exported or compiled.
- Add J3 as an equal option with its own measurement (cost of the liability cash-flow arrays and
  what "single model" loses).
- Set H9's threshold from measurement: the project's earlier thread runs reached about 2.7–3.3x
  on 4 threads (as cited in the first critique), so 3.4x is a fail by design.

### M7. Against the revised deliverable (a firm, justified choice per component), about half the components cannot be closed by the planned experiments

§1 item 1 requires, for each component, the choice, the alternatives, pros and cons,
experiments, and why each alternative loses on the evidence, and forbids "to be decided". The
plan's components (§1, §4) set against its axes (§6) and experiments (§8) [V for what the plan
contains; R for the judgement]:

| Component | Alternatives in the plan | Experiment that can make losers lose | Can a firm choice be justified by the end? |
|---|---|---|---|
| scenario | none | none | **No**: no axis. Arrays vs generators-on-demand vs Cells; storage per path for many scenarios (R5) is a memory question H3 does not cover |
| market | none ("kernel exists") | none | **No** on paper. Probably fine by prior evidence, but the outline needs the prior experiments cited, and that table does not exist yet (P0) |
| instruments | A3's table layer only | X1/X3 time tables | **Partly**. The representation (contracts → legs → packages, ratios, the FlowBook shape) has no alternatives; which tables (monthly K or not) is not decided by any experiment |
| irregular assets | F1, F2 | X5 tests F1 only | **Partly**. F2 loses by argument ("more coupling"), not evidence; acceptable if stated as such, but the brief forbids it |
| portfolio identities | A1+, A2, A3, A4 | X1, X2, X3 | **Yes** for A1+/A2/A3; **no** for A4/A3', which is untested (M1) |
| portfolio policies | none | X2 only touches the non-linear ones; G-4 change scenarios | **No**. "Short Python or Cells, operating on aggregates" has no alternatives: Cells vs Python callables vs policy objects; per aggregate vs per lot; the order of policies within a month |
| rebalancing | C1, C2, C3 | X10 (C1 only) | **Partly**. C1 is the owner's choice; C2's form (ordered user functions) is untested |
| optimisation | D1–D4 | X4 | **Partly**. D4 (LP/QP/MIP/multi-period scope) cannot be decided from six mostly-LP problems (M4) |
| solve | G1, G2 (G2 already rejected by the owner) | X8, X9 | **No** for its real alternatives: threads vs processes vs subinterpreters; root-finder choice; how per-path data is released. G2 is a straw man |
| report | none for the aggregated report | X6 is about detail only | **No**. Cells over run state vs an accumulator vs a returned record (H3 streaming), and the report format (frames vs arrays), are never compared |
| liabilities | J1–J3 | X7 | **Partly**. J3 has no measurement; X7's threshold is loose (M6) |
| assembly | E1, E2, E3 | X11 builds R5 with the chosen option only | **No**. E1 and E3 can only lose by argument. One independent worker on one option gives no comparison |
| fast-path computation | axis A | X1–X3 | **Yes**, if A3' is added |
| detail and retention | B1–B4, H1–H3 | X6 (B2, B3) | **Partly**. B1, B4, H3 are untested; H2 wins by default |
| kernels | I1–I4 | **none** | **No**. The criterion "behaviour under free-threaded Python" is stated but never measured; I1's prior evidence covers speed and equality only |
| what is compiled | J1–J3 | X7 | **Partly** (as liabilities) |

**Why it matters.** The deliverable forbids caveats and shortlists, and says a choice the evidence
cannot support "gets another experiment". With seven "No" rows and the at-most-two-workers rule,
the plan will either overrun by an unbounded amount or ship choices justified by argument. That
contradicts §1 item 1 and is exactly what the owner ruled out.

**Change.** In §1, give each component one of three evidence classes, fixed now:
- **E**: decided by a planned experiment.
- **P**: decided by prior evidence; cite the report in the outline.
- **A**: decided by argument, because the alternatives cannot be cheaply built. The outline
  states it as such, and the owner accepts the class at Gate 1, not at the end.

Then add the cheap experiments that convert the important "No" rows:
- **assembly**: R1 written in E1 and E2 (and E3 as a ten-line config) by the same independent
  worker, with the friction log;
- **kernels**: I1 under 3.14t with four threads calling the same kernel, plus one Numba
  comparison on the valuation loop (a short script each);
- **report**: accumulator vs Cells for the aggregated report inside X1's harness;
- **policies**: two policies written as Cells and as plain callables, with the change scenarios
  of G-4 applied to each;
- **solve**: threads vs processes on R4 inside X9 (same harness).

Scenario and market can be P-class if P0's prior-evidence table covers them.

## MINOR findings

- **m1. §2 and §5 keep "14–54 ns compiled".** [V] The 54 ns is the earlier prediction; the
  measured scalar Cell is about 91 ns, and exported asset Cells measured 7.8 µs, not 0.5 µs
  (`perf/REPORT.md`). §12's "carried over" is inaccurate here. Change: use measured figures, with
  the Cell type stated.
- **m2. §12 claims M3 (no look-ahead) is carried over, but D3's "cash flow by bucket" measure
  "derived automatically from the unit tables" would use realised receipts.** [V: `INTERFACES.md`
  §2 says the ladder reads E, never R.] Change: measures at a decision node read expected-as-of-node
  tables only; say so in D3, and count E tables in H3.
- **m3. H1 is unfair as worded.** [R]
  - R1 "with no decisions" removes the decision work that §2 says is over half of a run, and
    A1+ includes "shared unit values" (≈ A3's table).
  - The 2x threshold then measures monthly call granularity alone.
  - Change: run H1 both without decisions and with C1 decisions, and with A3' included.
- **m4. H1, H2, H3 thresholds are "(budget)", filled by P0 from the same author's estimates.**
  [V] Change: fix the rule now (e.g. "≥ 2x on the measured component sum of A1+"), and let P0
  fill only the number.
- **m5. H2's "within 1.5x of X1"** has no basis and mixes items of very different cost.
  Change: record the per-item cost, and decide per item which go to detail strategies (M2).
- **m6. G-1 "under 100 lines" and the "independent reader" (H4) are agent judgements.** §11.6
  admits it. Change: add the owner's reading of R1 and of two stated problems at Gate 1 as a
  recorded pass/fail, not a note.
- **m7. G-4 change scenarios on Milestone I's code by a worker that built neither** is the right
  comparator, but its cost is high: five scenarios × two code bases. Change: three scenarios,
  chosen now (haircut schedule, quarterly decisions, new instrument family).
- **m8. H5 (second irregular asset) is the right test of F1**, but "callable or prepayable
  mortgage pool" overlaps the toy supplier (`cells_supplier.py`, a loan pool). Change: choose
  something structurally different, e.g. a holding with its own decision (a fund with
  redemption gates) or a derivative with path-dependent collateral.
- **m9. Token economy.**
  - X4 (redundant, M4) and the full X11 R5 build are the most expensive items.
  - Cut X4 to the gap test.
  - Do X7 and the thread spike first (cheap, and they can invalidate J2 and H9 early).
  - Keep one review at Gate 2, as planned.
- **m10. §4 "liabilities: static mechanics, modelx Cells, compiled"** assumes J2 before H7.
  State it as conditional, as §4's last bullet does for policies.

## Order of work I would use [R]

1. **P0 (desk):**
   - prior-evidence table;
   - the non-linearity table of M2;
   - the evidence class per component (M7);
   - fixed thresholds;
   - a half-day mixing-and-threads spike (M6).
2. **P1:**
   - X1 with A1+, A2, A3 and A3' on the same harness, including reports via accumulator vs Cells;
   - X2 (per item);
   - X3;
   - the optimiser gap test (M4).
3. **Gate 1.**
4. **P2:** skeleton; X6 with mixed tolerance; X8; X9 (threads vs processes).
5. **P3:** X5 (a structurally different asset); assembly E1/E2/E3 friction test; R5 by an
   independent worker.

## Biggest unnamed risk and the single change

**Risk.** The plan optimises the granularity of the monthly state at the instrument level (A3),
while the owner's aggregate-first goal is met exactly, and more cheaply, at the class × vintage
level under the default strategy. Meanwhile the owner's other lever, ease of assembly across
runtimes, rests on modelx properties (component binding, thread safety of live models) that the
fork documents as absent. The milestone could end with a fast per-instrument core that still
needs a rebuild or a single-threaded live model to assemble anything.

**Single change.** Add A3' (exact class × vintage aggregation under C1 and pro-rata policies)
and the mixing/threads spike to P0. Assign every component an evidence class (E/P/A) before any
experiment starts, so that §1's "firm choice per component" is achievable within two workers.

## Found sound

- The framing in §0/§1: libraries, examples as regression and stress material, a trivial
  default, the toolchain free. [V]
- Separating static identities from iterative policies; dropping the block kernel and scalar-Cell
  assets on prior evidence. [V: perf/REPORT, X-UNIT]
- Retention as an explicit axis; the "reports read what the run computed" lesson (3.4 s for 600
  rows). [V]
- The FlowBook supplier contract as F1. It exists, is supplier-agnostic, and already carries
  E/V/K/L with the no-look-ahead rule. [V `INTERFACES.md` §2]
- Comparing against an optimised status quo (A1+) and measuring flexibility on both code bases.
  [R]
- At most two workers, one review at Gate 2, and Milestone I left unmodified. [R]

## Not checked

- Installed behaviour of cvxpy, osqp, scs, pulp or linopy on 3.14t (no pip in either venv; only
  PyPI metadata was read).
- Actual table build time and memory on W1 (estimated from unit costs, not run).
- Whether Cython kernels built for 3.13 are rebuilt and declared free-threading-safe for 3.14t
  (the ft venv imports modelx_cython, but the core1 kernels were not imported there).
- Whether the bracket buffer and ladders can be served from per-node E-tables at acceptable
  memory (E is `[row, node, month]`).
- Exactness of A3' with mid-month maturities, partial calls and FX legs (reasoned only).
