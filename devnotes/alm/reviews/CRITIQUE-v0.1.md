# Critique of ALM ARCHITECTURE.md / PLAN.md v0.1

Independent review, 2026-12-01. Evidence: baseline code, probes with `/home/user/.venv-alm`, prior
reports read as data. bma.bm was blocked from this session, so regulatory points are *unverified* unless stated.

## 1. Verdict

1. The building blocks are sensible. The split between Cells and packages, the result contracts and the lifetimes table are good starting points.
2. The performance case behind the plan rests on a misread prior number. That number moves the bottleneck and the order of the research.
3. Several pseudo-code blocks would not run on the baseline: the liability adapter, the SBA residual and the window retention.
4. The plan builds platform features (typed cimport, nested scopes) before a walking skeleton on today's baseline shows they are needed.
5. Future EBS (W5) cannot be done by brute force at any plausible kernel speed. A proxy or approximation track has to start in wave 1, not at M6.

## 2. Blocking problems

**B1. The W5 arithmetic uses a run-off book's speed and leaves out the stress multipliers.**
PLAN §2.1 takes "0.1 ms per inner month for 5,000 bonds" from the prior prototypes. That number is V6's
prepared trial: 66.2 ms / 600 months. But V6 states *"the original bonds mature within seven
years … only eight contracts are unmatured at month 600"* (V6_BENCHMARK_REPORT.md lines 22–23,
165–171), so most of those months had almost no positions. From V6's own scaling (1,000→5,000 initial bonds
adds 33 ms over about 4,000×48 bond-months) a sustained 5,000-active book costs about 0.17 µs per
bond-month, or **about 0.9 ms per inner month**. That makes the asset side of W5 about **25 h**, not 3 h. V6 also needed
37–43 residual evaluations per solve, not about 8. The conclusion that "the nested liability valuation, not
the asset kernel, is the likely bottleneck" therefore does not follow: both are one to two orders of magnitude
over budget. It also omits the BSCR at each future point (shocked SBA BELs) and the projected BSCR in
the risk margin, which multiply both sides again. *Instead:* rebuild the cost model from per-unit costs
measured here, add the R1 multipliers, and treat a BEL/RM proxy at (s, t) as a primary option.

**B2. The SBA residual is the wrong function.** ARCHITECTURE §4.7 solves `terminal_surplus(b) = 0`
and checks `all_paid` afterwards. The prior BEL design cites Schedule XXV paras 28(7)–(11) and 28(33)–(37):
borrowing and a negative-cash rollover are prohibited, and deficits are funded by permitted sales
(bermuda_bel_design/DESIGN.md:23; *unverified by me*). The binding constraint is then cash ≥ 0 in every month, not
the terminal value. A root of terminal surplus can be infeasible. The draft also drops the prior design's
proof (DESIGN.md:322): with a "certified" strategy (fixed-priority sales, proportional costs,
funding-independent buffer) feasibility is monotone in b, so bisection on a boolean is safe.
*Instead:* define the residual as the first shortfall, or the minimum cash over the horizon. Choose the inner strategy class
first. If it is also positively homogeneous in b (pro-rata sales, no fixed buffer), the requirement follows from about
2 trials. Make that a hypothesis (H-new-2 below).

**B3. The memory contract cannot be met by any proposed or existing mechanism.**
(a) Clearing a value in modelx clears its dependents. The probe `q(t)=q(t-1)*1.01`, `q(600)` then
`q.clear_at(300)`, leaves 300 values and drops q(600). So `set_retention(window=1)` cannot be built on clear.
It needs "evict without invalidate", which breaks a modelx invariant that X3 does not mention.
(b) `collect` releases only its private items. Calls into static Spaces (`Market[...]`,
`Actual.collect(s)`, `Valuation.collect(...)`) are durable caches (collect.py: external nodes
are recorded as dependencies, not owned). The "Scenario: released when scenario collected" row of
§3.1 is therefore false for every shared static Space. dv01-sec.md also says the report *retains* the
openings and sums.
(c) Array Cells use Python-dict caches in compiled models (spec.md: dense storage is only for numeric
scalars with integer keys). `Assets.unit_krd(t)` is N×K per month: 10,000×14×600×8 B = **672 MB per scenario**.
That is missing from §2.1.
(d) Window retention plus random-access consumers (a BEL point reading `qty(t)` later) gives O(T²) recomputation.
*Instead:* specify retention as checkpoints at declared dates. Alternative A1 removes most per-month arrays.

**B4. Platform work comes before evidence.** X1 prototypes a spec-driven cimport path in wave 1,
but the same experiment's H3 may defer it. Prior evidence already points that way: V6 found
compiling the Cell layer "does not consistently beat the export" once kernels are native, and V8
puts 68% of a trial *inside* the package. The skeleton (X5) can run on today's baseline: array Cells as `object`,
Python calls into kernels, a one-element-domain collect as a disposable trial. *Instead:* run X5 and a
t0 SBA slice on the baseline first, and build X1 or X3 patches only for a gap that is measured there.

**B5. The toolchain cannot reproduce the baseline or test the parallel hypotheses.** The venv is
CPython 3.13.18 with `Py_GIL_DISABLED=0`, and the machine has 4 cores. DV01's 9.8 s / 3.1 s were measured on an 8-core
Ryzen under WSL2 with free-threaded 3.14.8 (dv01-sec.md). Under a GIL build "the workers take turns".
X2(b) "at 1 and 4 workers", W4 "8 workers", C11 and protocol §1's "pinned to one core" cannot all
hold. *Instead:* add a `python3.14t` venv (`uv` offers 3.14.6+freethreaded), re-measure DV01 here
as calibration, and state the core counts.

## 3. Factual errors or unverified claims

| Claim | Finding |
|---|---|
| ARCH §1 "no nested … collect" | Wrong. Nested collect across static Spaces is supported and tested (`test_collect_can_call_another_collect_with_durable_arguments`), and dv01 uses `Actual.collect` inside Valuation. What is missing: collect on ItemSpace or DynamicSpace children (probe: `AttributeError … not in space <DynamicSpace P1.Outer[1].Q>`), non-durable arguments, and a private item read from a cached external formula (raises `FormulaError`). |
| Unlisted limit | The collect domain is evaluated in the static Space and cannot depend on the other parameters. Probe: domain `range(k)` gives `NameError: k`. A "loans of pool p" or "instruments active at t" domain is impossible, which matters for C1(b) and C6. |
| ARCH §1 "compiled models are immutable snapshots" | Inaccurate. References can be assigned on a fresh instance (`type(model)()`, modelx-cython tutorial.md:137–140). What is missing is invalidation, not mutability. |
| ARCH §4.4 adapter | `Actual.collect(s).sum.net_cf` does not exist. `_actual_collect_outputs` has only `individual` openings at `opening_months=(0,12,24)`. `Valuation…sum.cf` is keyed by offset k, and is empty unless `shock == -1`. `liabilities.payment(t, c)` is called with 2 arguments and defined with 1. |
| Sign conventions | `unit_risk` = shocked − base. `Liabilities.krd` = base − shocked of a *negated* liability. They cancel by accident. Objective 1 needs a single written convention. |
| §1 DV01 numbers | Arithmetic is correct (9.849 s / 40,950 = 0.24 ms). But the book is 7 points repeated, on 1 path and 3 closes, with about 480 remaining months. The per-valuation cost depends on remaining months and is not a constant. |
| H2 | Already answered: V7 measured 8.9% / 1.3% slower than C++ at 5,000 bonds. |
| §4.1 kernel sketch | `@cython.cfunc` methods are not callable from Python once compiled. Live modelx with the compiled wheel cannot call `ctx.df`, while the uncompiled source can. The behaviour differs by runtime. Use `ccall` at boundaries. |
| C12(c) "both" | `native_sources` copies a provider under `_mx_helper_<sha>` (native_sources.py). Its cdef classes are *different types* from the wheel's, so objects built by live code fail typed signatures in the compiled package. |
| Parity 1e-10 / "0 ulp" | DV01 at 4 workers differs by 8.2e-8 relative (sum order). 0 ulp holds only when the same binary runs in all runtimes. |
| Compiled collect | Item reuse needs Spaces without child Spaces or dynamic References. `_model`/`_parent`/`_space` reads raise with more than 1 worker (collect.py docstring). The nested BEL/RegScenario/Trial tree loses reuse and possibly parallelism. |
| SBA "nine paths" | Consistent with the prior design notes (base plus 8). A secondary source speaks of "eight scenarios" plus a Lapse Cost component from 2024. *Unverified.* Also unverified: the cost-of-capital rate, which BSCR feeds the risk margin, the "non-hedgeable" wording (Solvency II language), default/downgrade cost tables, transaction costs, the fungibility scope of the max. |

## 4. Missing pieces

**Pseudo-code under modelx semantics (probed):** Formulas inherited into `BEL[s,t].Reg[k].Trial[b]` do
resolve `s, t, k, b` from the enclosing items (probe returned `(1, 12, 2, 0.5)`). That is the hazard:
the Cell argument `t` in inherited Portfolio formulas silently shadows BEL's Space parameter `t`.
A formula that meant the valuation month gets the inner month. The derived Space does not inherit
the Space formula (`Derived.formula is None`) or the collect declaration. In export, "relative
references in ItemSpaces are not supported" (export_model docstring), so `assets`, `strategy` and `liabilities`
in a Trial must come from Space-formula `refs`. That is not shown. `Portfolio` calls `market(t)` as a Cell,
while §4.1 defines `Market` as a Space. Each solver iterate is cached durably (probe: 40 collect results after
40 iterations). `receipts(t, c)` repeats an O(N) dot product per currency.

**Under modelx-cython:** the portfolio Cells (`qty`, `trades`, `MarketContext`) are `object` with dict caches, so H9's outcome is known in advance.

**Building blocks not listed:** a credit model (ratings, migration, default; needed for SBA costs and
BSCR); a **market scenario data model**, the owner's "separate library": a [scenario, time, curve role, tenor]
schema, basis and spread generation (G2++ gives one curve), and SBA paths built from the curve at (s, t).
Also missing: reporting, SBA fungible blocks, the BSCR modules, and cross-scenario strategic allocation.

**Use cases missing:** BMA stress returns, liquidity stress, analysis of change, nested-stochastic ABS valuation.

## 5. Alternatives dismissed too quickly or not considered

* **A1. Two passes: instrument-major unit economics, then time-major portfolio.** Receipts and values per unit do not depend on
  the quantity held. One pass computes them per instrument over all months, as scalar SEC-style Cells collected
  over instruments (compiled dense caches, native sums, workers, inspectable live). The second pass runs the portfolio recursion
  over [N, T] matrices: 48 MB per measure per scenario, with KRD only at rebalance dates (50×14, not 600×14).
  This is the dv01 pattern applied to assets. It removes most of the per-month array Cells that B3 has to retain.
* **A2. Per-instrument scalar Cells, re-tested on the new baseline.** H1 compares kernels at equal
  granularity. The real question is per-item overhead × N × (calls per scenario). Under A1 that is N per scenario, not N×T.
* **A3. Vectorise the 9 SBA paths** as a kernel axis.
* **A4. A homogeneous SBA strategy**, solved in about 2 trials, versus a certified monotone strategy solved by bisection.
* **A5. Proxies for W5:** LSMC or regression of BEL and BSCR on state variables at (s, t), calibrated on a
  pilot of full nested points; a run-off driver for the projected BSCR in the risk margin; liability model-point compression.
* **A6. Derivatives as legs:** IRS = FixedBook(−) + FloatBook, FX forward = two FlowBook zero-coupon flows,
  XCCY = two float legs plus notional exchange, linked as a package. Fewer kernels, one oracle.
* **A7.** QuantLib only as an oracle or for t0 bootstrapping. A fold with checkpoints for the outer recursion.

## 6. Hypotheses and experiments

* **Untestable or wrongly framed:** H15 (no threshold, no alternative); H10 (a profiling-accuracy check,
  not a hypothesis; it needs a time budget); H5 ("<5% on a toy nest" says nothing about W3; measure absolute µs
  per scope × scope count); H7 ("never infeasible" cannot hold for non-monotone residuals; ask for a feasible b within
  tol of the grid-minimal feasible b).
* **Already answered or not decision-changing:** H2 (V7), H9 (V6), H8 (trivial).
* **Wrong thresholds:** H1 has an undefined zone between 3× and 10×. Tie it to the W1 time share instead.
  H12: 50 LPs with about 10,000 variables can by themselves use up the 5 s W1 budget, so measure first. H4's 0 ulp: see §3.
* **Mis-ordered:** X1 before X5; X10 (W5 feasibility) last although it drives X3.
* **Missing:** H-new-1, A1 vs per-month arrays (time, RSS); H-new-2, a homogeneous strategy reaches tol in
  ≤3 trials, or a certified one makes bisection safe; H-new-3, proxy BEL(s, t) error ≤ x% on held-out nested
  points; H-new-4, evict-without-invalidate with export parity; H-new-5, free-threaded scaling on 4 cores.

**First three experiments:**
1. **E1, W5/W3 cost model** (paper plus micro-benchmarks on 3.14t): µs per policy-month, per
   bond-month (active book), per scope, trials per solve; with R1 multipliers. It decides whether nested
   scopes or proxies are the W5 path, and it is cheap.
2. **E2, A1 skeleton on the unmodified baseline:** fixed bonds, MYGA, annual KRD rule, W1-scaled
   time split and RSS. It decides C1, C5 and C11, and whether X1/X3 are needed.
3. **E3, t0 SBA slice on the baseline:** one-element-domain collect as the disposable trial, the correct
   residual, certified versus homogeneous strategy. It decides C4 and C13 and fixes the residual definition.

## 7. Milestones

* M0's gate needs X1 and X3 patches. Make M0 evidence-only on the baseline (E1–E3 plus R1).
* M1 has no time or correctness gate. Add cash-conservation identities, trade replay and a W1-scaled time.
* M2 puts owner review on the critical path. Four extensions is over-scoped. The solver is plain Python, not platform work.
* M6 bundles t0 BEL, the risk margin and future points. Split it into M6a (t0 SBA, R1-verified), M6b (RM/BSCR method)
  and M6c (future points, using the proxy decided in wave 1).
* **Critical path:** R1 → SBA residual and strategy → E3 → scope API → W5 method. Second chain: market data model → derivatives → collateral.
* Under-scoped: credit, the scenario library (M3 has only an "ESG adapter"), BSCR. Over-scoped early: the typed interface.

## 8. Budgets and scale arithmetic (PLAN §2)

| Item | Check |
|---|---|
| W1 ≤5 s | Plausible with annual KRD: about 0.9 ms/month × 600 ≈ 0.5 s accounting, about 0.5 s KRD at 50 dates. LP time is unknown and may dominate. Liabilities (10,000 × 0.24 ms ≈ 2.4 s) are excluded and should be reported anyway. Report frequency (monthly MV?) is unspecified. |
| W1 ≤1 GB | Fails without retention if `unit_krd(t)` is monthly (672 MB) plus 3 × 48 MB arrays. |
| W2 ≤20 ms | Tight but plausible: V7 base about 0.76 ms per 5,000 bonds gives about 23 ms naive for 10,000 × 15. Needs one-pass shocks. |
| W3 ≤10 s | V6 measured 46.8 s for this shape on a run-off book with 387 trials. It needs ≤4 trials per path *and* a sustained book benchmark. |
| W4 | 100 × (W1 + liabilities) ≈ 740 s of CPU. "8 workers" is impossible on 4 cores. |
| W5 | 1.04e8 inner months ✓; × 0.9 ms ≈ 25 h (not 3 h). Liabilities 1.9 h / 18 h ✓ as arithmetic, but about 0.6× after the runoff of remaining months, and × (1 + stresses) for BSCR. Conclusion: brute force is infeasible on both sides. |
| Memory 48 MB, 1.1 MB | ✓ arithmetic; omits unit_krd and the static-Space caches. |

## 9. Ten most important changes

1. Redo §2.1 from active-book unit costs plus BSCR/RM multipliers. Drop "liability is the bottleneck".
2. Start a W5 proxy track in wave 1 (E1). Make nested scopes conditional on it.
3. Use a per-month no-shortfall SBA residual. Keep the prior monotonicity conditions. Add the homogeneity hypothesis.
4. Run the skeleton and t0 SBA on the baseline before X1/X3. Make X1 conditional on H3.
5. Add A1 as the lead candidate for C1/C5.
6. Rewrite retention: clear cascades, and collect does not release static Spaces.
7. Correct §1's gaps (nested collect, static domain, References) and the liability adapter.
8. Add a free-threaded venv. Fix workers vs taskset. Re-measure DV01 here.
9. Add the scenario data model, credit, BSCR modules and SBA fungible blocks.
10. Prune H2/H8/H9/H10/H15. Fix the H1/H4/H5/H7/H12 thresholds. Split M6. Gate M1/M2 measurably.

Sources: [BMA 2024 YE Long-Term Instructions Handbook](https://bma.bm/viewPDF/documents/2024-12-02-12-56-21-2024-Year-end-Long-Term-Instructions-Handbook.pdf) (could not fetch),
[BMA 2023 consultation paper](https://www.bma.bm/viewPDF/documents/2023-07-28-16-11-59-Consultation-Paper---Proposed-Enhancements-to-the-Regulatory-Regime-and-Fees-for-Commercial-Insurers.pdf),
[The Actuary: Insights: Bermuda](https://www.theactuarymagazine.org/insights-bermuda/) (search snippets only).
