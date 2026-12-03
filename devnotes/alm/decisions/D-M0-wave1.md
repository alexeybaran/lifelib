# M0 decisions — what wave 1 settled

**Status:** proposed by the orchestrator, 2026-12-01, for the owner's confirmation.
Every number below is from the orchestrator's own re-run of each experiment's `rerun.sh`,
one experiment at a time on the idle machine (4 cores, load 0.5-2.0; raw output in
[`../reviews/quiet-rerun/`](../reviews/quiet-rerun/)), unless marked *(agent)*. Reports:
`../experiments/<id>/REPORT.md`. Regulatory facts: [`../research/R1-bermuda-ebs-requirements.md`](../research/R1-bermuda-ebs-requirements.md).

## Hypotheses

| H | Result | Number that decides it |
|---|---|---|
| H1 scalar per-instrument Cells are cheap enough for pass 1 | **Rejected** on one thread | W1 pass 1: kernel 0.34 s; tuned scalar Cells 1.15 s; plain scalar Cells 2.88 s (budget 1 s). Tuned scalar on 4 workers: 0.50 s |
| H2 instrument-major pass 1 beats per-month array Cells | **Holds** for the kernel and tuned scalar Cells | per-month arrays 2.86 s, 565 MB; kernel 177 MB; plain scalar 1,226 MB |
| H3 Python boundary < 5% of an inner trial | **Holds at target size, fails for small books** | a typed call would save ~335 ns per array call; inner month 29.8 µs at 5,000 instruments (3.4%) and 7.4 µs at 1,000 (14%) |
| H4 compiling the portfolio Cell layer gains < 1.3x | **Holds** | Cell layer 1.06-1.14x; whole recursion ~1.0x; kernels are 80-93% of it |
| H5 fixed-priority strategy: monotone, bisection exact | **Holds** | one switch on 9/9 paths; independent replay confirms feasible at b*, infeasible at b*(1-1e-6); 23 trials per path |
| H6 homogeneous strategy solved in <= 3 trials | **Rejected** | 67 trials for 9 paths with Brent = 7.4 per path; 5-6 from a warm bracket *(agent)* |
| H7 plain collect bounds memory to one path + one trial | **Rejected without driver deletes** | 879 MB with plain collect; 347 MB when each path is deleted after its answer is copied |
| H8 collect scales >= 2.5x on 4 workers | **Holds** | dv01 2.96x; asset pass 1 3.3x; lockstep funding solve 2.71x |
| H9 full nesting of future EBS is infeasible at best-case costs | **Rejected as stated** | cost model *(agent, extrapolation)*: 17 h on 4 workers with capital at 2.6x and risk margin by proxy; 8.9 h with liabilities reused; 254 h if capital is recomputed each future year; proxy on 5% of points 0.5-1.3 h |
| H10 skeleton meets W1 scaled down, identities exact | **Holds for assets + portfolio** | identities <= 5e-16 of balance, replay exact; assets + portfolio extrapolate to ~3.3 s of 5 s *(agent's fit)* |
| H15 one solver interface serves funding and premium calibration | **Holds for the core**, with three additions from the premium case | status-returning results, an affine fast path, group residuals |

## Decisions

**D1 (C1) Pass-1 representation: batch kernels for standard instrument families.** Scalar
per-instrument Cells through collect are 3.4-8.4x slower on one thread and need a workaround
for every way the universe grows (a collect domain cannot depend on the cohort; each dead or
padding item costs 4-5 µs against ~4 ns per dead row in the kernel). They stay the candidate
for loans and ABS, where per-item logic and inspection matter (X-ABS decides), written in the
"tuned" style and run on workers.

**D2 (C2) Kernel form: immutable prepared books (arrays) plus stateless typed functions**, in
Python-authored Cython. Confirmed twice: the X-UNIT kernel, and a 474-line kernel that
reproduces fumitoh's BondPortfolio NPV bit for bit on 130,000 of 130,000 valuations.

**D3 (C3) Kernel reach: Python calls from compiled Cells now; typed `cimport` deferred.** It
would save 3% of an inner trial at target size. Reopen for books under ~2,000 instruments or
if kernels are called per instrument. Two cheaper targets were found instead: (i) allocating
and retaining a new array per month costs more than the boundary (inner month 8.7 µs native,
21.7 µs with a retained array per month); (ii) the compiled Cell layer of the inner trial is
*slower* than the exported one at 5,000 instruments (29.8 vs 20.7 µs per month) — unexplained,
to be investigated in P-FIX.

**D4 (C4) Scope lifetimes: build a small platform feature (P-SCOPE).** Plain collect plus
explicit deletes meets the W3 memory budget, but only with driver code outside the model, and
deleting a path also deletes the answers that depend on it. Four experiments hit the same
limits independently:

| Limit | Hit by |
|---|---|
| no `collect` on a Space inside an ItemSpace; a private item cannot be passed to a cached call | X-SBA, X-PREM, X-SKEL |
| a collect domain cannot depend on the other arguments; an empty domain raises | X-SBA, X-PREM, X-SKEL, X-UNIT |
| no release of one cached collect result; exports have no clear and no invalidation | X-SBA, X-PREM, X-UNIT |
| the declaration is not copied or inherited | X-SKEL, X-UNIT |
| clearing one value clears every dependent (a matured cohort cannot be released) | X-SKEL |

Target semantics (to be designed in P-SCOPE, smallest first): a result computed for a private
item is owned by that item and released with it ("frame-scoped nested results"); `collect`
over a domain given as an argument, possibly empty; per-key release.

**D5 (C5) Recursion state: retain within the run, release with its scope.** Units held as a
mapping cohort -> vector works and is cheap. Dead cohorts are kept (18.8 MB per run at 5,000
opening bonds) until P-SCOPE allows release. No window eviction.

**D7 (C7) Evolving universe: cohorts created at run time, owned by the run.** 5,402 rows
created and matured over a 495-month run; time per month tracks live rows; a 135-candidate pool
costs ~2 ms per decision with ~10 selected and leaves nothing cached. Correction to the draft:
decision-determined cohorts belong to `Portfolio[s]`, not `Assets[s]`; candidates are evaluated
by one uncached Cell returning `(book, values, risk)`.

**D11 (C11) Scenario dimension: ItemSpace per scenario with parallel collect.** Scaling on
4 cores is 2.7-3.3x across three different workloads.

**D13 (C13) Solver: a generic library, no modelx construct.** One core, reconciled from both
use cases:

```python
root(f, lo, hi, *, xtol, rtol=0, ftol=None, maxiter=100) -> Result      # Brent; never raises
least_feasible(pred, lo, hi, *, xtol, rtol=0) -> Result                 # bisection, monotone predicate
root_affine(f, x0, x1, *, check=True) -> Result                         # 2 evaluations + 1 check
Result: x, fx, lo, hi, evaluations, status   # converged | jump | no_sign_change | max_iter | affine_check_failed
```

* `f` is any callable; a lambda inside a cached Cell compiles (it is not demoted), and the
  call shape costs 40-225 ns against >= 100 µs per residual.
* Results carry a status and never raise inside `collect`: with product rules, 4.1% of 1,000
  premium points have **no** premium meeting the target (the residual jumps), and a
  tolerance-only solver reports them as converged.
* Funding: Brent on *deflated minimum liquidity* (near-linear) needs ~7 trials cold; bisection
  on the predicate needs 23 and is the safe fallback. Lot sizes break monotonicity (misses up
  to 1e-4); the rebalance-to-allocation rule required by the rules stayed monotone on every
  grid tested, without proof.
* Premium: target NPV at a hurdle rate, not IRR (IRR converged on 25 of 300 points: the profit
  signature changes sign more than once). A per-policy solve inside a collect item is cached,
  parallel and released, at 1.9x the cost of a script loop; it scales poorly on workers
  (1.2x) for a reason not yet found.

**D17 (C17) Future EBS: not decided; narrowed.** Asset kernels are not the constraint.
Feasibility turns on (i) how the risk margin's projected capital is obtained — a proxy is
explicitly permitted by the rules, (ii) reuse of liability projections across funding trials
and stresses, (iii) the size of the liability book. Needs the owner's acceptable run time and
X-PROXY.

**D18 (C18) SBA inner strategy: fixed-priority or pro-rata with the mandatory rebalance
overlay; no lot sizes inside the solve.** Requirements kept per path (the capital calculation
needs base and worst separately). Test frequency is a parameter (annual is the regulatory
minimum; monthly raised the worst path by 0.1-0.2% on synthetic data).

**D-UPSTREAM**: see [`D-UPSTREAM-lifelib-assets.md`](D-UPSTREAM-lifelib-assets.md). Quiet
re-run: 130,000 / 130,000 bit-equal; model 10.6 µs vs kernel 0.61 µs per valuation on the
owner's baseline (17x), 19.3 vs 0.69 µs on released modelx-cython (28x).

## Corrections to the plan's numbers

* **Liabilities dominate the outer projection, and the two wave-1 estimates differ because
  they count different things.** Measured: 61.8 s for 1,050 policies valued at 42 annual
  closes on 13 curves (base + 12 key rates), i.e. 0.059 s per policy, so ~590 s for 10,000
  policies on one thread, ~200 s on 4 workers. The cost model's 38-46 s counts the base curve
  only. Key-rate sensitivities of liabilities at every decision date are therefore the largest
  single cost of W1 and W4 (100 scenarios: ~5.5 h on 4 workers), and the first target for
  reduction (fewer key rates, discount-only sensitivities where cashflows do not react,
  model-point compression).
* dv01 here: 7.5 s on one worker, 2.5 s on four (0.39 µs per policy-month).
* Kernel on a fully active book of 10,000 bonds: 2.7 ms per valuation and 25 ms for 14 shocks
  with per-flow interpolation; 0.46 ms and 2.4 ms with a per-month discount table (valid when
  flows fall on whole months). W2 (<= 25 ms) is met only by the table form or a one-pass shock kernel.
* Nine-path funding solve, 5,000 bonds, 600 months: 3.5 s (Brent) / 9.6 s (bisection)
  compiled, 347 MB with deletes: W3's asset side is met. With real liabilities W3 is
  dominated by them.
* Multi-worker parity: sums differ by up to 1.3e-7 relative on a DV01 entry that is a
  difference of two large values. The protocol tolerance should be stated on the summed
  quantity (liability PV), not on differences.
* "Value and risk at decision dates only" does not hold when the funding rule sells in other
  months: valuation at any month is a first-class need.

## Platform defects found (each has a reproducer in the named experiment)

| # | Defect | Where |
|---|---|---|
| 1 | Export rewrites a keyword argument named like a Reference (`f(x, rtol=rtol)` -> `self.rtol=self.rtol`): the package fails to import | x-sba `probe_export.py`, x-prem `probe_baseline.py` |
| 2 | Export binds `space[(x,)]` to the tuple; live modelx unpacks it | x-prem |
| 3 | A 2-D array Cell read from another Space is typed as a memoryview; passing a row to NumPy then fails in the compiled model | x-sba |
| 4 | A Space the compiler's sample never evaluates compiles without its parameter attributes | x-unit `repro_untraced_space.py` |
| 5 | `math.expm1` is not compiled natively (`exp(a) - 1` loses 1.7e-10) | x-unit |
| 6 | Reassigning a collect domain leaves stale dependents in exported and compiled models | x-unit `repro_domain_reassign.py` |
| 7 | Reading native collect outputs from Python builds a view per field per record (+1 GB, ~1 s at W1) | x-unit |
| 8 | Dense compiled caches are allocated inside every item (dv01's `Market.rate`: 1.8 GB over ~1,000 items) | x-skel |
| 9 | `copy()` drops the collect declaration; derived Spaces do not inherit it | x-skel, x-unit |
| 10 | Export crash on a collect output function without retrievable source | x-unit |
| 11 | Compiled inner-trial Cell layer slower than exported at 5,000 instruments | x-cost |
| 12 | An uncached Cell cannot share a result within one evaluation (candidate pool built 3x) | x-skel |

## Owner's decisions, 2026-12-01

| Topic | Decision |
|---|---|
| Upstream alignment | **Required.** Open a well-argued discussion with fumitoh now (draft: [`../upstream/DISCUSSION-lifelib-assets.md`](../upstream/DISCUSSION-lifelib-assets.md)). |
| Where experiments run | Timing-sensitive experiments may run in separate cloud sessions. |
| Key-rate shocks | **Five** shocks, not twelve (tenors assumed 2, 5, 10, 20 and 30 years until the owner says otherwise). Liability sensitivities at a decision date therefore need 6 curves instead of 13: about 590 s -> about 270 s per scenario for 10,000 policies on one thread, before any other reduction. |
| SBA opening assets | Proportional scaling of the portfolio is accepted for now. |

## Wave 2 decisions (added as packages are reviewed)

### X-DERIV — derivatives, hedges, collateral (reviewed 2026-12-01)

Orchestrator re-run here (`../reviews/quiet-rerun/x-deriv.txt`, load 1.1-1.9): 5 tests pass;
worst difference from QuantLib 1.25e-16 per unit on values and 7.2e-16 on risk; cross-currency
par basis equal to 1.5e-18; no-look-ahead exact; risk snapshot for 10,000 mixed instruments
(274,391 live flows) 12.1 ms for base + 7 shocks and 12.6 ms for base + 13 (the session
reported 15.4 / 16.2 ms on its machine); portfolio identities <= 4.3e-14 on a balance of ~127;
replay exact. One discrepancy: the benchmark process peaked at 2.3 GB here, against 163 MB
reported — book preparation through live BondPortfolio is memory-hungry and slow (3-12 ms per
instrument), which supports generating flows outside live modelx.

* **D9 (C9) Derivatives are packages of legs.** One leg kernel covers fixed bonds, floaters,
  swaps, FX forwards and cross-currency swaps; a dedicated swap kernel is only 8-24% faster.
* **D10 (C10) Collateral v1: cash variation margin per netting set at the model step**, with the
  liquidity buffer sized on a stressed margin estimate (shown to avoid forced sales in the
  +150bp stress month). Not covered: intra-month peaks, thresholds, initial margin, non-cash
  collateral, settlement lag.
* **D15 (C15) Contracts keep exact dates**; month indices are used only for receipts.
* H13 holds. W2 is met for mixed instruments.
* New platform gaps: assigning another model's input inside a formula is refused and the
  refusal surfaces as a `TypeError`; instruments cannot be created in BondPortfolio from a Cell.
* Open questions for the owner: FX quote held fixed under rate shocks or today's FX; key rates
  shifted per currency or jointly; buffer sized gross per netting set or net; overnight-compounded
  floating legs in v1.

### Owner's answers on X-DERIV and P-SCOPE, 2026-12-02

| Topic | Decision |
|---|---|
| P-SCOPE design | The recommended design is accepted as the direction: a cached call that is handed a private collect item stores its result in that item and is released with it (no new option; existing models unchanged). Merge still waits for a line-by-line review and the compiler side. |
| Key-rate shocks | Applied **per currency**, not jointly. |
| Overnight-compounded floating legs | Not in the first version. |
| FX under a rate shock | Orchestrator's default, since the owner saw no difference: hold the quoted spot fixed (QuantLib's convention, keeps oracle parity). The alternative differs only by two days of interest differential on the bump. |
| Liquidity buffer for margin calls | **Net across netting sets** (owner's decision, 2026-12-02): margin received under one agreement is assumed available to pay margin under another. Kept as a parameter so gross can be tested. |

Owner's requirement, 2026-12-02: it must eventually be possible to track different CSAs and non-cash margining. The reserved structure is in `ARCHITECTURE.md` §4.6.

### P-FIX — platform defect fixes (reviewed and merged 2026-12-02)

Nine commits (5 modelx, 4 modelx-cython), each fix with a regression test, merged into the
`claude/lifelib-asset-alm-library-s3l80l` branches of both repositories; notes and patch files
in `../experiments/p-fix/`. Orchestrator's checks: modelx-cython suite 509 passed, 1 skipped
(lifelib sample tests left out: packages missing); modelx export and collect tests 253 passed,
2 skipped; the DV01 example rebuilt on the fixed branches gives identical totals
(129,960.616141) in 7.86 s for 1,050 policies on one worker, against 7.65 s before — no
regression from the memoryview fix.

Fixed: defects 1, 2, 3, 4, 5, 10 of the table above, and `copy()` of a collect declaration
(half of 9). Documented, not changed: 6 (an export never clears values when a Reference is
reassigned; a model-wide clear is proposed). Open: inheritance of the collect declaration;
`write_model` on a formula without source.

**Correction to D3:** "the compiled Cell layer of the inner trial is slower than the exported
one" was a benchmark-order artefact (the exported run reused memory pages freed by the
compiled run in the same process). In separate processes: compiled ~31 µs per month, exported
34-38. The remaining cost is the new array retained each month; a bounded cache window for a
Cell read only at `u-1` would remove it.

### X-MKT — scenario schema and market context (reviewed 2026-12-02)

Orchestrator's check here: the 22 tests pass uncompiled and with the compiled extension
(QuantLib parity, BondPortfolio parity, covered interest parity, the BMA scenario template,
no-look-ahead, shock identities). Timings below are the session's, measured alone on its
machine; not re-run here (the four compiled model variants take ~13 minutes each to build).

* **Built**: `scenariolib.ScenarioSet` (continuous Act/365F zero rates per curve role —
  discount per (currency, collateral currency) so the cross-currency basis lives in a curve;
  projection; spread per bucket — plus FX, cash rates, fixings), lazy per scenario, with
  derived sets that copy nothing (conditional view from a node, shocked set, the nine
  prescribed paths); G2++ adapters for one and two currencies; an adapter to BondPortfolio's
  curve inputs; `marketlib.MarketContext` in Cython pure-Python mode; shocks (five key rates,
  parallel, spread, FX, basis); dv01_sec's `Market` rebuilt over the context **without
  changing the liability formulas** (liability PV and DV01s agree to 2e-16).
* **Speed and memory** (session's figures): a 361-month market curve in compiled modelx 0.64 ms
  from scalar Cells vs 0.24 ms from the context, 4.5 µs from a table; memory per Market item
  129-403 KB vs 73 KB; risk snapshot of 10,000 bonds over 11 contexts 12.2 ms.
* **Finding that changes the design**: a 30-node tenor grid is too coarse for lifelib's G2++
  curve (up to 12 bp in zero rates, 30 bp in one-year forwards, 1e-4 of liability PV). A
  107-node grid, dense at the short end, is within 0.3 bp; the monthly grid is exact and can be
  generated lazily per path (33-78 ms) with nothing stored.
* **Correction to X-SBA**: the BMA template fixes the three twist scenarios X-SBA had as
  placeholders; two labels were swapped and one sign flipped. The set of shifts was the same,
  so maxima over the nine paths are unaffected.
* Not done: workers on free-threaded Python, a full outer run on the context market, time
  interpolation for sparse sets, credit migration inputs, floating legs in its kernel.
* Open questions for the owner: tenor-grid policy (monthly generated lazily for model-generated
  sets, short-dense for stored sets?); key-rate bumps in continuous or annual compounding
  (dv01_sec uses annual); whether spreads are held flat in conditional views. Unverified
  regulatory points: tenors below one year take the one-year shift; shifts apply to all
  currencies at once.

### Owner's decisions on market conventions, 2026-12-02

| Topic | Decision |
|---|---|
| Tenor grid | Monthly, generated on demand, for scenarios produced by a model inside the run; a short-end-dense grid (about 107 points) for stored or imported sets; never the 30-point grid. |
| Key-rate bump compounding | **Continuous by default**; the compounding is an attribute of the shock so annual stays available. Consequence: the DV01 example bumps annually-compounded rates today, so its liability sensitivities must be taken from the market library's shock definition (a 1bp continuous bump is a (1+r) bp annual bump, so each sensitivity becomes larger by a factor of about (1+r): 4% at a 4% rate) before assets and liabilities are compared. |
| Credit spreads in forward views | Spread evolution **can be supplied as a scenario** (spread paths are part of the scenario set). When it is not supplied, the default is **grading to a long-term level**; flat and forward-implied remain as settings. The long-term levels and the grading period are inputs. |
| Prescribed regulatory shifts, short end | Tenors under one year take the one-year shift. |
| Prescribed regulatory shifts, currencies | For EBS, all currencies are shifted at once. |

### P-SCOPE — independent review (2026-12-02): merge after fixes

Review: `../reviews/REVIEW-p-scope.txt`, reproducers `../reviews/p-scope-repro/` (r01-r12).
The reviewer ran the core, export and serialize suites on both builds (base 1831 passed,
patched 1852; the only differences are the tests the patch itself changed) and confirmed
that 14 of 15 kinds of edit invalidate correctly, that failure paths leave clean state, and
that the implicit trigger is the right design.

| Finding | Severity | Status |
|---|---|---|
| F1 editing the Space formula of a scoped callee (or renaming its parameter, or `del_formula`) leaves a stale result | high — **reproduced by the orchestrator** (returns 2.0 where 12.0 is correct) | fix assigned |
| F2 exports keep private items alive for scoped Cells calls | medium (memory, not answers) | fix assigned |
| F3 compiled models: answers correct, but every item is retained and workers are refused; the author's "silently wrong result" hazard was **not** confirmed | medium | guard on the modelx side assigned; compiler support to be specified |
| F4 empty domain: sums read as integer 0 and hide misspelt names | low | keep raising by default, explicit option |
| F5 tracebacks lose line numbers through scoped calls | low | fix assigned |
| F6 +135 ns per external call from inside a collect item; F9 a domain passed as a parameter is O(N^2) | low | fix assigned |
| F7 a scoped Cells that assigns its own value writes a private key into durable data | low | fix assigned |
| F8 (pre-existing) wrapping the item in a namedtuple, closure or partial makes the call durable | known limit | to be documented |

The prototype stays unmerged until these are fixed and re-verified.

### D4 revised — lifetimes come from allocating calculations to the right level (2026-12-02)

The owner's challenge ("reusable parts should be allocated to the right levels; why redesign
caching?") was tested on **unmodified** modelx in `../experiments/x-levels/` and is right.

* Layout: path-independent data in a static Space; everything the trials share in `Path`,
  collected over the path; the monthly recursion in `Trial[b]`, an ordinary **child Space of
  `Path`**. No clean-up code. Answers bit-identical to the first funding experiment in live,
  exported and compiled; nothing retained after the solve.
* Orchestrator's re-measurement (exported, Brent solve, 5,000 bonds, 9 paths): child layout
  peak 392 MiB with no path items left; sibling layout (Trial reading `Path[k]` by key) peak
  824 MiB with all 9 path items and 134 trial results left. Agent's full table:

  | Layout | 7 / 23 / 40 trials per path, peak MB (live) |
  |---|---|
  | child Space, today | 409 / 862 / 1409 |
  | child Space, each trial released when read | 336 / 338 / 339 (emulated in live; real in export and compiled: ~322) |
  | sibling Spaces | 840 / 849 / 849 |

* **The one real gap**: in live modelx a formula of the temporary `Path` item cannot release a
  finished `Trial[b]` item (`del Trial[b]` raises `TypeError: 'Namespace' object does not
  support item deletion`), so all trials of a path stay alive until the path ends. Exports
  and compiled models can already do it.
* Collect at both levels, as it stands: `Trial.collect(k, b)` from a sibling Space reads
  `Path[k]` by key, which creates a second, durable path item (data duplicated and retained);
  `collect` is not available on a child of a temporary item; passing the temporary item as an
  argument is refused in live and silently accepted in exports (a defect).

**Decision.** The "scoped calls" design (results cached in the item that is passed as an
argument) is **withdrawn**: it is not needed for the funding solve or for nesting it under
valuation dates. Its prototype and review are kept for reference
(`../experiments/p-scope/`, `../reviews/REVIEW-p-scope.txt`); work on it has stopped.
Platform changes now pursued, smallest first (prototype in progress, `../experiments/p-child/`):

1. live modelx: let a formula of a temporary item release an item of its own child Space;
2. exports: break the deleted item's reference cycles; refuse a temporary item as an argument;
3. parallel paths in compiled models: a relative Reference to the parent resolves differently
   in live and in exports, and the compiler goes serial silently in one case;
4. `collect` on a child of a temporary item (nested collect) — needed for parallel trials and
   for sums inside a level, not for the basic solve;
5. a release control for durable sibling Spaces (designed, not built) — only if a use case
   needs shared inner Spaces that cannot be children.

Modelling guidance that follows: put each calculation at the level whose lifetime matches its
usefulness, make the short-lived level a child of the longer-lived one, and collect the outer level.

### X-OPT — mandate optimiser and portfolio actions (reviewed 2026-12-02)

Orchestrator's check here (`../reviews/quiet-rerun/x-opt.txt`; machine load 2-5 from other
agents, so timings are rough): 13 tests pass; per decision at 5,000 held and 10,000
candidates 174 ms (session: 171), 100 ms with grouped sells and column pricing (104), 63 ms at
1,000 candidates (44-61); simplex 85 ms against 945 ms for interior point; mixed-integer found
no feasible point in ~46 s without an incumbent; rule 4 ms with six named rows violated; LP
purchases 16-19 candidates of the pool. The 600-month portfolio rows did not print in the
re-run, so the identity and replay figures are the session's only.

* **D8 (C8).** Outer management: an LP on units of tradable units, stateless per decision,
  HiGHS dual simplex without presolve, deterministic perturbation tie-break. Lots, minimum
  tickets and name limits: round-and-repair on the LP solution (<= 0.08 bp of assets,
  session's figure). Inner regulatory projections: rules checked against the same named
  constraints. Mixed-integer and quadratic solves are not recommended.
* **C7 holds at 10,000 candidates**: nothing from unselected candidates survives a decision.
* **H12 (2 s per run for ~50 decisions): met at about 1,000 candidates, not at 10,000**
  (5-9 s). About half the decision time is outside the solver (pool generation in Python and
  assembly); a compiled pool kernel is the next step.
* Explainability: results are bit-reproducible, but a 1% change in liability key rates moves
  20-30% of the LP's purchases (rules: 2%).
* Open questions for the owner: decision-time budget at 1,000 and 10,000 candidates; sells per
  held unit or pro rata by group; buy-only inner rule or one that also sells; carry objective
  (one-year carry makes the LP turn over ~10% of the book a year).

### X-INT — the integrated core (reviewed 2026-12-02)

Orchestrator's check here: the 9 tests pass in pure-Python mode and against the compiled
kernels (QuantLib parity of 12 instruments, risk, FX quote fixed under rate shocks, annual
shocks routed through contexts, take / concat / reprice round trip). Timings and the
three-runtime parity are the session's, measured alone on its machine; not re-run here (two
compiled models at ~15 minutes each).

**Built**: `almcore/` (scenariolib, marketlib, assetlib, portfoliolib, solverlib; ~3,400 lines,
one set of conventions) and one two-currency modelx model (Scenarios, Market, Assets,
Liabilities from dv01_sec, Portfolio, Results) with bonds on three credit roles, floaters, an
asset swap, a foreign bond with a cross-currency swap, a foreign bond with an FX forward,
swaps in both currencies, two CSAs; deterministic, G2++ and stress paths. Block interfaces as
built: `../experiments/x-int/INTERFACES.md`.

**Session's figures**: QuantLib parity <= 2.2e-16 per unit; identities <= 1.1e-15 of balance;
replay exact; live == exported == compiled bit-equal on deterministic and stress paths;
risk snapshot of 10,000 mixed units (513,000 live flows) 23.6 ms; assets + portfolio for 360
months and 29 decisions 2.5-3.3 s; peak RSS 790-935 MB; a 120-month run 129 s live, 11.6 s
exported, 0.76 s compiled. Not reached: a sustained 5,000-active book over 600 months, 10,000
policies, workers.

**What did not fit together** (the purpose of the exercise) — each now resolved in `almcore`
and to be carried into the architecture:

| Conflict | Resolution in the integrated code |
|---|---|
| Two markets: the derivatives experiment used log-linear curves on a day grid with its own fixings and FX quote; the market library used linear zero rates, no dates, FX "today" | one context that carries the node date, spot date, quote held fixed under rate shocks, a fixing view |
| Two shock mechanisms (shocked contexts vs analytic deltas in the kernel) agree only for continuous bumps on grid nodes | a risk plan routes each shock; annually compounded shocks must go through contexts |
| Two notions of spread (instrument z-spread vs bucket curve) and two time bases (months/12 vs Act/365 days), no dates in the scenario schema | dates added to the schema; one definition of each |
| An index defined three times; books' integer curve labels silently tied to the scenario set's role order | one index definition; labels still unchecked (open question) |
| Receipts are per leg but value and risk per package: the architecture's single instrument index does not hold | two indices, leg and package |
| "Value at decision dates only" is impossible with variation margin: every derivative is valued every month, which is 70-80% of asset time | to decide: value only derivative legs monthly |
| Strategy cannot be a separate Space: its rules are Portfolio Cells | strategy = parameters plus overridable Portfolio Cells |
| A linear, rates-only margin buffer under-sizes a stress call by a third (the stress also moves FX and spreads) | buffer multiplier now; composite-stress revaluation as the alternative |
| Market key order and names differ between dv01 and the architecture | open question |

Open questions for the owner: keep dv01's Market key order and names; value only derivative
legs monthly and cash instruments in sale months; linear buffer times a multiplier or full
stress revaluation; should books carry labels checked against the scenario set.
Platform gaps: a Cell named `info` is shadowed; modelx-cython's sample runner fails with a
bare AssertionError if the sample changes `sys.path[0]`; compiled parameter ranges come from
the trace unless the spec declares them; per-month valuations cannot be released.

**X-INT addendum (modularity for other regulatory frameworks), merged 2026-12-02.** The nine
Bermuda paths and their conventions were inside the core scenario library; they now live in a
separate `frameworks/bermuda_sba.py` on a generic "shifted set" mechanism, and nothing in
`almcore` imports the framework (orchestrator's check: 10 tests pass compiled and in pure
Python; no Bermuda symbol in `almcore`). `INTERFACES.md` §8 maps the five framework-neutral
calls of `ARCHITECTURE.md` §4.6a onto the code:

| Call | Status in the integrated code |
|---|---|
| Build a scenario set from the market at a node | offered (conditional, shifted, stressed, shocked); not a stochastic set re-simulated from a node, nor relative shocks |
| Joint projection from a given opening portfolio under a given strategy | **partly**: read-backs exist, but the opening portfolio and the strategy are References, not arguments, and a run always starts at node 0 |
| Revalue at a node under a shock | assets: any shock; liabilities: only shocks in a fixed list, on one curve |
| Solve for a scalar | solver exists; over a projection it is blocked by the previous point |
| Aggregate across paths, shocks, blocks | **not offered** |

Generic mechanisms still missing: haircuts on receipts and sale proceeds; eligibility and
limit constraints; a discount-curve adjustment for liabilities; book-value columns. These,
and making a projection startable from any node with the opening portfolio and strategy as
arguments, are the work needed before any regulatory layer is rebuilt on the core.

### Owner's answers on the optimiser, 2026-12-02

| Topic | Decision |
|---|---|
| Decision-time budget | None at this stage: explore the best performance achievable and report where the remaining time goes. |
| Sell granularity | Both supported; **grouped (pro rata) is the default**, per held unit is an option. |
| Inner rule | Need not be buy-only. Consistent with R1: the rules require sales to cover shortfalls and to keep the allocation within duration limits, so the predetermined inner rule must be able to sell. |
| Configuring the mandate | There must be an easy, PuLP-like way to write constraints and the objective as algebra over named decision variables. Constraint: variables must be blocks over labelled index sets (arrays), not one object per variable, so that 10,000-candidate pools stay fast. Follow-up experiment X-OPT2 builds this layer and compares it with PuLP and linopy. |

### Owner's answers on the integrated core, 2026-12-02

| Topic | Decision |
|---|---|
| Market key order and names | The DV01 example was only a vehicle for developing `collect`; it need not be followed. The architecture's convention applies (`Market[s, v, shock]`, names of `ARCHITECTURE.md` §2.1). |
| When instruments are valued | Both modes are supported: value everything every month, or selective valuation (derivative legs monthly for margin, cash instruments only in months with sales and at decision and report dates). |
| Margin buffer sizing | **Revaluation under combined stresses is the default** (owner, 2026-12-02): a few named stress scenarios moving rates, FX and spreads together are inputs of the mandate; the derivatives are revalued under each and the worst change in value sets the buffer. The linear estimate times a multiplier stays as a setting. |
| Curve and other labels on prepared books | **Books store names, resolved when the book is attached to a scenario set** (owner, 2026-12-02): each name (curve role, currency, index, spread bucket, netting set) is looked up once and turned into the integer the kernels use; a missing name raises. New cohorts are checked when created. |

### X-OPT2 — mandate modelling layer, best decision time, a rule that sells (reviewed 2026-12-02)

Orchestrator's re-run here (`../reviews/quiet-rerun/x-opt2.txt`, load ~2.4): 23 tests pass
once the kernel is built; live, exported and compiled portfolio runs give bit-equal cash,
units and all 50 plans.

| Same mandate, 5,000 held, 10,000 candidates (median ms) | build | solve call | total | peak RSS |
|---|---:|---:|---:|---:|
| own layer (`almopt`) | 13.6 | 53.9 | 67.5 | 105 MB |
| highspy modelling interface | 847 | 69 | 915 | 111 MB |
| linopy | 511 | 339 | 850 | 289 MB |
| PuLP | 886 | 226 | 1,106 | 143 MB |

All four agree on the objective to 1e-13. Decision time with the compiled term kernel, grouped
sells and column pricing: 18.5 ms at 5,000 held / 1,000 candidates; 54 ms at 10,000 / 10,000
(152 ms with per-unit sells); 212 ms at 100,000 candidates, or 52 ms after pre-screening to
the best 20 per bucket at a loss of 0.0007 bp of liabilities. Basis reuse across similar
decisions roughly halves a decision (plans equal to 1e-11, not bit-equal).

* **Mandate API: the own layer is recommended** (session) — PuLP-style algebra over named
  blocks of variables on labelled index sets, constraints and duals reported by business
  labels; 60x faster to build than PuLP at this size, dependencies numpy, scipy and highspy
  only. A hazard was found in linopy: its default alignment matched two issuer groupings by
  position, silently putting one issuer into another's limit. API description:
  `../experiments/x-opt2/MANDATE-API.md`.
* **Rule that sells** (session's figures, not re-measured): 6.5 ms against 41 ms for the LP;
  leaves 1.6% of the liability key-rate exposure open (buy-only: 8%); two named constraints
  violated (buy-only: seven). Haircuts on sale proceeds are not built.
* Portfolio, 600 months, live (session): 4.1 s at 5,000 / 10,000; 13.8 s with a 100,000
  pool. The monthly recursion outside decisions is now the larger half.
* Open questions for the owner: adopt the layer as the mandate API; for 100,000-candidate
  pools exact pricing or pre-screening; allow warm-started plans that are equal to 1e-11 but
  not bit-equal; the rule's rebalancing turns over 11-15% a year pro rata — acceptable or
  priority order; the carry objective still uses the whole turnover allowance.

### Child-item release and nested collect — independent review (2026-12-02): merge after fixes

Prototype: `../experiments/p-child/` (9 commits, three separable parts). Review:
`../reviews/REVIEW-p-child.txt`, reproducers `../reviews/p-child-repro/`. The reviewer re-ran
the suites (base 1,841 passed, head 1,969; no common test changes status), the memory
demonstrations (bit-equal to the first funding experiment; ~322-337 MB), and confirmed the
overhead (+2-3% on collect-heavy microbenchmarks, nothing measurable elsewhere).

| Part | Verdict | Main findings |
|---|---|---|
| A. Release of a child item from a temporary item's formula | merge after fixes | live side sound; **export regression reproduced by the orchestrator**: deleting a durable item now breaks a cached Cells that returned it; `del` with a default parameter raises in exports; a released item's Cells can still be called in live; released items linger until the outer item ends (~3 KB each) |
| B. Relative Reference to the parent resolves to the item | merge after one fix; right meaning; no lifelib model or existing test changes | binding looked up by name can pick the wrong base |
| C. Nested collect | merge after fixes into a development branch; not ready for upstream | **stale result reproduced by the orchestrator**: at three levels, editing the middle Space's formula leaves 5.0 where a fresh model gives 13.0; a temporary item's collect can leak into a durable cache in live; traceback line numbers shift per level |

Fixes are assigned. Open questions for the owner from the review: (1) should editing a Space
formula clear the durable items built from it (the root cause behind the stale result), at
the cost that existing models lose stale durable children, or keep per-feature checks;
(2) may exports keep accepting `del` of a durable item, which live refuses; (3) is the
parent-reference fix wanted before nested collect; (4) parallel collect adds results in
completion order, so sums can differ in the last bit between runs — acceptable for
reporting, or should results be added in coordinate order.

### X-LIAB — cost of liability values and key-rate sensitivities (reviewed 2026-12-02)

Orchestrator's partial re-run here (`../reviews/quiet-rerun/x-liab.txt`; model rebuilt, 1,050
policies, 42 annual closes, one thread, load ~2): 12 key rates 68.6 s; five key rates 32.4 s
(2.1x, the ratio of 13 to 6 curves); base curve only 5.3 s; about 120 µs per policy
valuation in every case. Scaled to 10,000 policies and 50 dates that is ~780 s and ~370 s on
this machine (the session's host gave 680 s and 301 s). Not re-run: compression accuracy,
in-item shocks, worker scaling (three further builds).

Session's findings:

* **Every key rate needs a full re-projection.** The behavioural part of a liability key-rate
  sensitivity is large (parallel sensitivity -85.5k against -115.4k with cash flows held
  fixed), so discount-only estimates err by up to 1.7x. One-sided 1 bp bumps are accurate.
* **Five keys against twelve**: consistent to first order, but five-key profit and loss misses
  3.7% of the twelve-key figure at t0 (median over dates 11%, worst 31%) on one-year G2++ moves.
* **Compression is the main lever**: 10,000 policies to 1,000 representative points changes
  values by <= 1.3% of book value and five-key sensitivities by <= 9% of the parallel
  sensitivity at the worst date (median <= 2.5%).
* All shocks inside one policy item: exact but 9-31% slower than one item per curve.
* Recommended combination: five keys + dense market rate cache + 10x compression: 32 s on one
  thread (21x), 19 s on four workers (37x).
* **Platform**: a hash-store cache on a shared Space serialises free-threaded workers (four
  workers 0.63x of one); with a dense cache 1.72x. The dense form is the one that cost 1.8 GB
  in X-SKEL: the compiler needs a cache for shared Spaces that is both compact and
  concurrent. Caches above 65,536 entries move to the hash store silently.

Open question for the owner: is 10x compression at those error levels the default for
liability sensitivities at decision dates, or a lower ratio, or full precision.

**Fixes verified (2026-12-02).** The author fixed every review finding except one documented
limit (an export does not check use after release or deletion of an item being calculated;
live raises). Branch `alm/p-child` is now 22 commits, still separable: Part A (release),
Part B (parent reference), Part C (nested collect); patches refreshed in
`../experiments/p-child/patches/`. Orchestrator's checks on the fixed branch: the stale-result
reproducer now returns 13.0, equal to a fresh model; the export regression is gone (8.0, as
in live); the wrong-base binding and the released-item call are fixed; 518 collect-related
tests pass, 2 skipped. Author's figures: full suites 2,135 passed on head against 1,841 on
base, no common test changing status; the reviewer's 26-edit x 5-target matrix (130 cases)
passes; funding solve bit-identical to the first experiment at 321-344 MB with release.

The stale result was fixed at the root: **editing a Space formula now clears the durable
items built on that Space**, as editing a Cells formula already did. No existing test
changes; only values that were already stale are affected. This is a behaviour change of
modelx and is listed as such in the branch's release notes; it needs the owner's agreement.

Not merged into the modelx working branch: awaiting the owner's decision on which parts to take.

### X-ABS — loans and ABS in Cells (reviewed 2026-12-02)

Orchestrator's full rebuild and re-run on the idle machine (`../reviews/quiet-rerun/x-abs.txt`,
load ~1): 13 tests pass; parity with the independent oracle 1.6e-13 for all three
representations compiled, and on four workers.

| 10,000 loans, compiled, one thread unless stated | scalar Cells via collect | vector Cells | batch kernel |
|---|---:|---:|---:|
| one 360-month path | 0.91 s, 88 MB | 0.33 s, 347 MB | 0.19 s, 75 MB |
| valuation at one date, base + 5 key rates + spread, 4 tranches | 3.66 s (1.43 s on 4 workers) | 1.89 s | 1.08 s; 0.73 s with shocks nested in the loan loop |
| 30 annual valuation dates | 22.9 s on 4 workers | — | 9.0 s |

Kernel alone on four threads: 0.20 s for the six views.

* **D6 (C6).** Loan mechanics in a batch kernel called from Cells; waterfall, triggers, state
  hand-off and valuation in scalar Cells; scalar per-loan Cells through collect kept as the
  parity-tested, inspectable reference model (and usable directly for pools up to a few
  thousand loans). Vector Cells are not recommended: slower than the kernel, 4-5x its memory,
  less inspectable than scalar Cells.
* **H11 holds narrowly**: scalar Cells are 2.7x vector Cells at 10,000 loans.
* **W6** (<= 1 s per valuation date): met by the kernel with nested shocks on one thread
  (0.73 s), not by Cells on one thread.
* **Interface for any Cell-modelled asset** (session): receipts along a path; state at a path
  and date as one array; expected flows from that state under a market view; value under
  discount-only bumps; a hand-off giving the same receipts / value / risk tables as standard assets.
* Platform: on free-threaded Python a hit in the native hash cache takes a lock and
  serialises workers (found independently by X-LIAB); caches the spec does not size are sized
  from the sample and raise at full size; a compiled Cell returning a 2-D array hands Python
  a memoryview.
* Not built: delinquency states, a house-price path, curtailments, seasonality, early
  amortisation; the prepayment and credit models are simplified placeholders.
* Open questions for the owner: is the 1 s budget for one thread or for the worker pool;
  should Cell-modelled assets standardise on shocks inside the item; who owns the prepayment
  and credit models and their calibration; should the residual tranche be valued.

Owner, 2026-12-02: the 1 s per valuation-date budget for ABS (workload W6) is dropped; like the optimiser, the aim is the best achievable time. Prepayment and credit parameters are inputs to the projection, not constants of a kernel.

### Owner's decisions, 2026-12-02 (modelx prototype, ABS, optimiser)

| Topic | Decision |
|---|---|
| modelx prototype | Integrate release of a child item (`del Trial[b]`) and nested collect. The parent-reference fix sits between them on the branch and does what the owner expected (inside `Path[3].Trial[b]`, a reference to `Path` means `Path[3]`), so the whole reviewed branch (22 commits) is merged into the modelx working branch at `cf0da32`. It includes the behaviour change that editing a Space formula clears the durable items built on it. |
| Shocks inside the item | Standard for kernels only (1.5x there, no gain for scalar Cells). |
| ABS behavioural models | Prepayment and credit rates are inputs to the projection; the kernel must not contain the behavioural formulas (X-ABS built them in — to be reworked). |
| Residual tranche | Ignored: the ABS model is an illustrative prototype. |
| Candidate pools | There will not be 100,000 candidates; even 10,000 is likely too many. Design point is about 1,000 or fewer (measured: 18.5 ms per decision at 5,000 held / 1,000 candidates). Pre-screening is not needed. |

### Owner's decisions, 2026-12-02 (continued)

| Topic | Decision |
|---|---|
| Parent reference | Agreed: inside `Path[3].Trial[b]` a reference to `Path` means `Path[3]`. All three parts of the modelx prototype are therefore accepted and merged. |
| Liability compression | Embedded in the model as an option (full precision remains available). |
| ABS split | Agreed as recommended: a generic amortisation kernel plus standard behavioural-model formulas kept in the library with their coefficients passed in as inputs (confirmed by the owner, 2026-12-02); a user who wants a different behavioural model supplies their own rates; waterfall, triggers, state hand-off and valuation in Cells; the residual tranche ignored. |
| Optimiser | Assume up to 10,000 candidates. Investigate alternatives to an own modelling layer and assess the cost of owning one: experiment X-OPT3. The mandate-layer choice is open until it reports. |
| Cohorts | Open question from the owner: why cohorts are not merged over the projection. Answer recorded in the conversation: at annual decisions there are at most ~50 small books and the kernel's cost does not depend on the number of blocks; merging (compaction) is the right policy when instruments are created monthly, and is to be added and measured. |

Check after merging the modelx prototype (2026-12-02): the modelx-cython test suite run against the merged modelx working branch (`cf0da32`), lifelib sample tests left out: 530 passed, 6 skipped, 4 deselected, 7 warnings in 1755.85s (0:29:15).

### X-OPT3 — optimisation-layer alternatives and the cost of an own layer (reviewed 2026-12-02)

Orchestrator's re-run on the idle machine (`../reviews/quiet-rerun/x-opt3.txt`): 29 tests pass
(after installing the HiGHS binary package PyOptInterface needs); every candidate reaches the
same optimum (<= 3e-15) with 26-29 named duals and bit-equal repeats.

| One decision, median ms (build + hand-off + solve) | 5,000 held / 1,000 candidates | 10,000 / 10,000 |
|---|---:|---:|
| own layer as built (`almopt`, 1,237 lines) | 20 | 109 (37 with column pricing) |
| arrays straight into HiGHS (no layer) | 22 | 147 |
| **minimal own layer (248 lines of code)** | 33 | 137 |
| PyOptInterface (rows passed as arrays) | 48 | 154 |
| CVXPY | 66 | 344 |
| linopy, tuned | 632 | 857 |
| PuLP | 728 | 1,906 |

Sequences with changing data: CVXPY's parametrised form costs 2.1 s on the first decision
then 33 ms (5,000 / 1,000); `almopt` with basis reuse 24 ms at 10,000 / 10,000; the minimal
layer 95 ms. Worker threads on free-threaded Python (4 threads, 10,000 / 10,000): 1.4-1.6x
only. Session's findings not re-run: OR-tools 62 | 348 ms, Pyomo 141 | 1,087 ms;
PyOptInterface, CVXPY and linopy do not install on free-threaded 3.14; OR-tools re-enables the
GIL; hazards — linopy's default alignment silently mis-assigns groups (fixed by a setting),
OR-tools' model builder over HiGHS returned a wrong dual, a PyOptInterface call turned
one-sided rows into equalities, CVXPY's parametrised models go stale silently if a changing
number is not declared a parameter.

Session's recommendation and decision rule: if best decision time and free-threaded workers
are both requirements, keep an own layer but the **minimal one (248 lines: named blocks,
named duals, infeasibility explanation, plan checker, round-and-repair)** in place of the
1,237-line `almopt`, adding column pricing (133 lines) only if pools above ~5,000 become
routine; if either requirement is dropped, **CVXPY with ~65 lines of glue** is good enough up
to 10,000 candidates. Mixed-integer solves remain unusable; round-and-repair stays.

Open for the owner: whether best decision time and free-threaded worker threads are firm
requirements (they decide own layer against CVXPY); whether the minimal layer's stricter
behaviour (labels must match, else an error) is acceptable.

### Owner's decision on the optimisation layer, 2026-12-02

**Keep the full own layer (`almopt`).** Execution time is critical, because faster decisions
allow the optimiser to be used inside inner-loop runs; about 1,000 lines of code is not a
concern; a flexible and intuitive way of defining the objective function and the constraints
is key. Consequences: column pricing and warm start stay; the minimal layer and CVXPY are not
adopted; work package X-OPT4 improves the layer's user-facing API (eight worked mandates,
fewer concepts, strict labels, readable reports) and its speed for repeated calls
(build once and update in place, basis reuse, concurrency), keeping the boundary to the core
(mandate in, trade plan and named constraint report out).

### X-OPT4 — mandate API and inner-loop speed (first review 2026-12-02: returned for one fix)

Orchestrator's re-run on the idle machine (`../reviews/quiet-rerun/x-opt4.txt`): 166 of 167
tests pass before the kernel is built (the remaining one needs the build).

Reproduced: the selling rule 2.7 ms per decision at 5,000 held / 1,000 candidates; sequences of
50 decisions at 5,000 / 1,000: cold 13-15 ms, update in place 11.4 ms, plans within 3e-10 of
cold and bit-equal from run to run; 10,000 / 10,000 with pricing 41 ms (X-OPT2's layer 39 ms);
four free-threaded workers 3.96x at 5,000 / 1,000 and 1.47x at 10,000 / 10,000.

**Not reproduced**: the session reported the new layer as fast as X-OPT2's on one cold decision
at 5,000 / 1,000 (13.8 against 17.1 ms). Here it is slower: 20.4 ms against 14.0 ms, in every
phase including the solve (7.0 against 4.8 ms). Returned to the session to explain and remove,
with a benchmark guard against regressions relative to X-OPT2.

Session's API work (not yet reviewed in detail): labels are always matched, never positions,
with an error naming a missing label — which also fixed a silent bug in X-OPT2's layer;
bands, absolute values, max/min, piecewise-linear costs with a convexity check; tiers of
goals; filters by attribute; a text dump of the model; typed errors; eight cookbook mandates
each tested against a dense LP or closed form; concepts to learn 36 -> 22 for the cookbook
(30 for the whole surface); maximum complexity 29 -> 16; coverage of the layer 96%.
Session's inner-loop cost for one nine-path solve with 4,500 decisions on one core: optimiser
46 s at 5,000 / 1,000 and 136 s at 10,000 / 10,000 with pricing; rule 11 s and 27 s.

Open questions for the owner: accept plans equal to 1e-8 (update in place) and pricing's
occasional alternative optimum (objective within 1e-5) in inner loops, or require bit-equality
at ~1.6x the cost at 10,000 / 10,000; inner loop on the optimiser, on the rule, or on the rule
with the optimiser only at the first decision of each trial; whether to build the parametric
fast path (session's estimate: 30-40% on same-structure sequences).

Owner, 2026-12-02 (optimiser in inner loops): all three strategies must be possible and
selectable — optimiser at every decision, selling rule at every decision, rule with the
optimiser only at the first decision of each trial. Both reproducibility modes are to be
available as an explicit setting (exact: bit-equal to a cold solve; fast: equal to about
1e-8). The parametric fast path for sequences with unchanged structure is to be built, with a
guard against undeclared changes (orchestrator's call, on the owner's "time is critical";
explained to the owner, who may still object).

**X-OPT4 follow-up (2026-12-02): the regression was measurement noise, on both sides.** The
session showed that both layers build the identical LP (244 rows, 1,253 columns, 24,258
non-zeros, 81 iterations at 5,000 / 1,000) and that one configuration measures 11-22 ms
depending on the process on these machines, so neither its "13.8 against 17.1" nor the
orchestrator's "20.4 against 14.0" stands. Orchestrator's check with the new back-to-back
speed guard (both layers alternating in one process, minimum of repeats), three runs: new /
previous = 1.02, 1.09, 1.04 at 5,000 / 1,000 (13.3-13.8 ms against 12.6-13.2 ms); 1.03-1.07 at
10,000 / 10,000 (79-81 against 75-77 ms); 1.02-1.04 with pricing (35-36 ms). So the
redesigned layer is 2-9% slower than the previous one on a cold decision, not 45%.

Protocol lesson: for timings of 10-30 ms, separate fresh processes cannot rank two variants on
these machines; compare back to back in one process, alternating, and take the minimum. The
guard test fails above 1.10; one of the three runs here was at 1.09, so the margin is thin.

Owner, 2026-12-02: the fast optimiser mode (warm start and pricing; plans equal to a cold
solve to about 1e-8) is agreed for inner loops, with the exact mode kept as a setting. The
parametric fast path for unchanged structure is **not** to be built at this stage: too
specific an optimisation for an illustrative model. (This reverses the orchestrator's earlier
call recorded above.)

Owner, 2026-12-02 (ABS): keep the behavioural interface simple for now — rates supplied to the
engine are enough; no balance-dependent behaviours (curtailments, delinquency transitions).

Owner, 2026-12-02 (ABS-2 questions):
- Q1: the prototype keeps the **exact** loan-level calculation only; no bucketed
  approximation at this stage.
- Q3: keep **only the kernel implementation**; the reference Cells that mirror it are removed
  (the kernel is tested against an independent oracle instead).
- Q4: the standard default (credit) model does **not react to rates**, for simplicity of the
  prototype.

The X-OPT4 session built the parametric fast path before the instruction to drop it reached
it (commit 74b00fc). It has been asked to remove it from `almopt` and park that commit on
`claude/alm-x-opt4-param-s3l80l`; nothing from 74b00fc is merged.

## ABS-2 (loan library and Cells split) — orchestrator's review, 2026-12-02

Merged at 11ddf2e. Rebuilt here from source (library 3.13 and 3.14t, model compile 767 s) and
re-run (`reviews/quiet-rerun/abs2.txt`): 15 tests pass; every variant equals the independent
oracle to ≤ 2.9e-13 compiled (3.13, and fused on 3.14t with 4 threads).

Timings here, 10,000 loans, 360 months, one thread, s (session's figure in brackets): fused
path 0.32 (0.18), date 0.89 (0.63), 30 dates 13.6 (10.5); tables per loan 0.24 / 0.85; tables
per chunk 0.24 / 0.87; buckets 0.14 / 0.45; rates from Cells 0.95 / 2.8; reference Cells
3.1 / 13.0; fused date on 4 threads 0.26 (0.19). This machine ran about 1.4x slower than the
session's (load 1.2-2.0 during the run), so absolute figures are not confirmed to better than
that; the ranking and ratios are: generic engine with tables ≈ fused, buckets about 0.5x,
rates from Cells about 3x, reference Cells about 15x. One difference: here the fused *path*
was slower than the table variants (0.32 against 0.24); the session had them equal. Not
pursued, since the date cost (the one that matters) agrees.

Conclusion stands: the agreed split (generic engine in the library, standard formulas in the
library with coefficients passed, user rates as inputs) costs nothing measurable when tables
are per chunk. Following the owner's decisions above, the session has been asked to remove
the bucket option and the reference Cells and to make the standard default model
rate-independent; that follow-up is reviewed separately.

## X-OPT4 follow-up (inner-loop strategies, exact / fast) — orchestrator's review, 2026-12-02

Merged at 05a746d. The parametric fast path was removed from the layer by the session
(8765f9e); `expr.py`, `model.py`, `index.py` are identical to 970e2d5 (checked by diff: only
`xmandate.py` and the new `policy.py` differ). The parametric work stays reachable as commit
74b00fc in the history; no separate branch was pushed.

What remains: `Decider(reproducibility='exact'|'fast')` (exact = cold, bit-equal to
`decide()`; fast = update in place from the previous basis, pricing available) and
`InnerLoop(mandate, use_optimiser)` with presets OPTIMISER, RULE, FIRST_OF_TRIAL or any
predicate `(trial, k, as_of) -> bool`; every decision returns a TradePlan.

Re-run here (`reviews/quiet-rerun/x-opt4-followup.md`, idle machine): 171 passed, 3 skipped;
speed guard against X-OPT2's layer 1.01 / 1.06 / 1.05 (one first attempt at 1.106, re-measured
by the guard); warm plans equal cold to 3.3e-10 units. Policies at 5,000 / 1,000, per trial of
49 decisions: optimiser 0.54 s fast, 0.70 s exact; rule 0.14 s; first-of-trial 0.15 s — i.e.
about 50 / 63 / 13 / 14 s for a nine-path solve of 10 trials on one core (session: 39 / 44.5 /
8.4 / 13-14.5 s on its machine). The rerun summary's "nine-path" column covers 3 trials, not
10; the label is misleading and the figures above are rescaled. The 10,000 / 10,000 policy
rows (session: 351 exact, 177 fast, 111 fast with pricing; rule 25-29; first-of-trial 30-37 s)
were not re-run here.

`tiebreak_sells` is on by default since 1238a7b (my note that it was off was wrong); left as
is pending the owner. CORE-1 built its own selection policy and reproducibility setting; one
of the two is to be kept when CORE-1 is merged.

Owner, 2026-12-02 (ABS): with the reference Cells removed, the engine gets an **opt-in
per-loan output** (balance and flows by month for chosen loans, one view), off by default and
free when off, exposed as an inspection Cell. Also asked: use a like-for-like comparison with
a bond portfolio of similar tenor to make sure the ABS kernel is efficient (assigned to the
ABS-2 session: measured comparison, cost attribution, exact optimisations, stated floor).

## CORE-1 (core v1) — orchestrator's review, 2026-12-02: not merged, corrections requested

Commit 30e0f88 on `claude/alm-core1-s3l80l`. Rebuilt from source here and re-run
(`reviews/quiet-rerun/core1.txt`); independent adversarial review in
`reviews/REVIEW-core1.txt`.

Re-run: library tests 20 passed (19 + 1 skip as pure Python); model tests 30 passed, 1
skipped; live tests 3 passed. W1 compiled, one core, min / median of 7: total 10.3 / 11.3 s
(session 11.3 / 12.8), run 7.5 / 8.3, liabilities 1.9 / 2.0, market 0.6; 'selective'
valuation 8.9 s total, run 6.1 (one repeat). Four paths on 3.14t: 37.5 s on one worker,
15.6 s on four (2.41x), same checksum, peak 4.6 GB. Cohorts: no merging 7.3 s, every decision
6.4, above 12 cohorts 5.2, above 48 6.7; end value identical. The session's timing claims are
confirmed. **Runtime parity (live == exported == compiled) was not re-run**: the parity
compile was killed for memory here because I ran it alongside the W1 compile (the generated
`_mx_classes.c` is ~917,000 lines); to be re-run alone on the corrected commit.

The review found accounting errors that every identity and the replay pass, so the core is
not accepted yet. Verified by me against the code: (1) a margin call in a decision month is
not funded (blocker); (2) a scaled opening holds the derivative MTM as collateral without the
cash, so net opening value is target − MTM; (5) with a CSA in a non-reporting currency the
sweep runs before variation margin, giving a false shortfall. Confirmed by the reviewer's
runs: (3) per-path Market / Liabilities / Scenarios items are never released; (6) the
decision floor input is read by neither strategy. Also: (4) the collateral identity is a
tautology and the replay reads margin from the model; (7) supplied FlowBook rows use realised
receipts after the node; (8) the rule assumes two currencies and template order, and a few
Bermuda-specific defaults sit in `almcore`; (9) several vacuous tests.

Sent back to the session with each must-fix requiring a test that fails on 30e0f88, and with
the instruction to adopt X-OPT4's `almopt` (merged) as the core's mandate package in place of
its own selection policy. Working answers given to its questions pending the owner: W1 on the
rule plus a second reference run on the optimiser with a mandate that sustains the book;
liability closes declared at build for now; defaults 'selective' valuation and merge above 12
cohorts; buffer policy held for the owner.

Platform item: generated C of ~0.9M lines for the T = 36 parity model (15-17 min compile,
several GB of compiler memory) — compile size, not only run time, needs attention upstream.

Owner, 2026-12-02 (compilation): tracing is to be done on a **carefully selected sample,
representative and small**; **range extension is defined as part of compilation** (declared
bounds in the spec, not inferred from what the sample visited). Consequences assigned to
CORE-1: a designed sample with a coverage check (no Cell or Space untraced), ranges as
explicit compile parameters, a clear error when a run leaves a declared range, parity of the
small-sample build on the full horizon. Compiler items to follow up in modelx-cython: range
declaration and out-of-range behaviour as first-class features; an error for a spec entry
naming an unknown Space; generated-code size.

## ABS-2 follow-ups (owner's decisions; efficiency against bonds) — orchestrator's review, 2026-12-02

Merged at aeed603 (bucket option and reference Cells removed, oracle in `tests/`; bond
comparison and attribution; exact kernel optimisations with a one-unit build). Rebuilt and
re-run here (`reviews/quiet-rerun/abs2-efficiency.txt`); oracle parity ≤ 2.7e-13 on every
variant.

Before / after here, alternating builds, min of 3 rounds, 10,000 loans, s (session's figures
in brackets; this machine is ~1.35x slower throughout):
fused path 0.229 → 0.195 (−15%; 0.173 → 0.149); fused date 0.840 → 0.530 (−37%; 0.649 →
0.419); 30 dates 13.1 → 8.7 (−34%; 10.4 → 6.5); date on 4 threads 0.247 → 0.154 (−38%);
30 dates on 4 threads 3.69 → 2.48 (−33%); tables date 0.846 → 0.654 (−23%). The relative
gains are confirmed.

Loans against 10,000 bonds with the pool's coupons and remaining months, one process,
alternating, one thread (here at v = 0, bond kernel = CORE-1's compiled `legkern`): loans
value + key-rate risk 0.77 s, 48 ns per step-view (session at month 60: 0.42 s, 34 ns);
monthly bonds 0.083 s, 4.5 ns (session 3.5); semi-annual bonds 0.014 s. **A loan step costs
about 10x a bond flow**; my earlier estimate of 20 ns per bond flow (3.5x) was wrong — it
came from a different workload with cold discount factors.

Session's attribution of the pre-optimisation loop (49.7 ns per loan-month-view, items
overlap; not re-measured here): monthly conversion 17.2, scheduled-principal factor 15.1,
S-curve exp 11.9, row writes 5.7, lag buffer 3.3, note rate 3.8. Floor: the exact
specification's libm calls cost 12.7 ns; the loop without them 18-20 ns.

Owner, 2026-12-02: these three calculations should be reusable between loans. Agreed by the
orchestrator from the formulas (prepayment depends on age, incentive and burnout only; the
pool has ~45 distinct coupons): assigned as exact-key sharing (tables by distinct rate group,
no bands, bit-equal, automatic), plus "project once, discount many" for loans whose flows do
not depend on the view, and the opt-in per-loan output (pushed as 7e0ba53, awaiting its
parity and timing report). Assessment recorded for the owner: keep two kernels (stateless
legs for bonds and derivatives; the stateful loan loop), share the market context and shocks,
and value tranche flows with the leg kernel.

ABS-2 per-loan output merged at efc28d1 (2026-12-02). Checked by diff: purely additive
(`engine.rate_path`, `api.loan_rows_fused / loan_rows_tables`, `Path.loan_rows(i)`,
`Date.loan_rows(i, x)`, tests); `fused.py` and the `amortise` loop are unchanged, so the pool
path cannot have slowed. Session's figures (not yet re-run here; to be re-run with the next
kernel change): 20 tests pass, per-loan rows equal the oracle to 9.6e-15 across 25 parity
runs.

## ABS-2 final (sharing between loans, project once, per-loan output) — review, 2026-12-02

Merged at 7551e42. Rebuilt from source and re-run here (`reviews/quiet-rerun/abs2-final.txt`):
25 tests pass; oracle parity ≤ 2.7e-13 on every variant, compiled 3.13 and 3.14t (4 threads).

Against the aeed603 build, alternating, 10,000 loans, s (session's figure in brackets; this
machine ~1.3x slower): fused date 0.552 → 0.202 (−63%; 0.418 → 0.153); 30 dates 8.34 → 3.55
(−57%; 6.16 → 2.39); path 0.196 → 0.114 (−42%); date on 4 threads 0.161 → 0.068; 30 dates on
4 threads 2.62 → 1.25. Tables paths unchanged (−3%), as expected. View-independent cases
against aeed603: all loans fixed with CPR by age 0.179 → 0.094 per date; standard pool with
CPR by age 0.215 → 0.161.

Loans against bonds at month 60, one process: loan value + key-rate risk 19.6 µs per loan,
15.8 ns per step-view (session 15.2 µs, 12.3 ns); monthly bond 6.3 µs, 4.3 ns; semi-annual
bond 1.1 µs. The gap to a monthly-pay bond is about 3x (was 8-10x).

PLAN §13 milestone B hypothesis (a valuation date for 10,000 loans ≤ 0.2 s on one thread,
bit-equal): met on the session's machine (0.153 s), at the limit here (0.202-0.217 s).
Milestone B is closed. Remaining for ABS: integration on the core's market context and
tranche valuation by the leg kernel (milestone C; the session measured 1.0-2.5 µs per
tranche-view on the leg kernel against 4-5 µs in Cells, values within 2.5e-6 from the
interpolation convention).

## CORE-1 second review (28867b9), 2026-12-02 — not merged, corrections requested

Second independent adversarial review: `reviews/REVIEW-core1-second.txt`, reproductions in
`reviews/core1-second-repro/`. Earlier findings: 1, 2, 3, 4, 5, 7, 8, 10, 12 fixed; 6 partly;
9 replaced by one new vacuous test; 11 partly; 13 platform. Checked and correct: 12-month
window and no look-ahead, exact == fast plans, limits binding, no framework leakage.
New: **N1** the default cash-flow buffer is sized on the pre-trade book and derivative
purchases are unconstrained by stress (liquidity 44,920 short with `floor_gap` 0 in the
reproduction); **N2** monthly reinvestment concentrates each bucket in one issuer (46.5%
against a 3% limit) and ignores limits; **N3** the LP slowdown 10.7 → 52 s is a dense
`buy_names` formulation (confirmed by the orchestrator in `xmandate.r_names`), not a real
cost; minors N4–N9. Sent to the session with the owner's two buffer amendments (2% of total
portfolio including cash; derivative gains offset). Orchestrator's rebuild and re-run of
28867b9 in progress (compiled claims unverified by the reviewer).

## X-OPT5 — PuLP syntax for the mandate optimiser (merged 2026-12-03 at 2d50a1b)

Owner: "Use pulp syntax unless it has performance implications". `almopt.pulp` gives PuLP's
names and semantics on the X-OPT4 engine; real PuLP models run unchanged (10 mandates, same
status, objective, values, duals on PuLP 3.3 and 4.3.1). Ten documented extensions where the
literal idiom is a per-element loop (data columns on an Index in place of `A`; whole-dict
`lpSum` / `lpDot`; `by=` grouping; matrix columns; named constraint families; `penalty=`,
`band=`, `tier=`), each with its measurement (MANDATE-API.md §1). Standard mandate and the
eight cookbook mandates rewritten; plans bit-equal to X-OPT4. Orchestrator's re-run
(`../reviews/quiet-rerun/x-opt5.txt`): tests pass; PuLP surface / X-OPT4 surface 1.045
(5,000/1,000), 0.99 (10,000/10,000), 1.02 (with pricing); 1.06-1.08 on free-threaded 3.14t —
the 5% target is met on 3.13 and missed on 3.14t at the small size; the cost is a fixed
~0.5 ms of Python per model build. Real PuLP: 418 ms and 1,468 ms for the same decisions.
Not independently reviewed adversarially yet (to be done before the core adopts it). Open for
the owner: accept ~0.5 ms per decision; classic PuLP or PuLP 4 names in the documentation;
rename Index to Table and make the engine's Model / A private; an infeasible mandate returns
Infeasible with the relaxed plan in the variables.

## CORE-1 third review (faaac4e), 2026-12-03 — not merged, three points open

`reviews/REVIEW-core1-third.txt` (scripts in `reviews/core1-third-repro/`): 1,378 decisions of
38 runs on 18 paths scanned. Closed: N1 for rule and LP decisions (worst unreported shortfall
6.47, 8e-6 of the requirement), N3 (same feasible set), N4–N9, both owner amendments (2% base
recomposed to the cent; gain offset 96,104 by hand and in the model). N2 partly (no purchase
breaches a limit; drift breaches unreported). New: **F1** funding after a decision can end
below floor + post-trade buffer unreported (12,080 short, 7.1%, with free units left);
**F2** under `turnover_basis='net'` the LP may sell 25% and buy 25% plus excess cash (41.1%
traded in the example), and the rule's sales are not capped by turnover under either setting;
**F3** the LP buys derivatives that gain under both named stresses to cancel the buffer.
Sent to the session; F2's reach and F3 put to the owner.

## CORE-1 fourth review (b11b219), 2026-12-03 — not merged, three major points open

`reviews/REVIEW-core1-fourth.txt` (scripts in `reviews/core1-fourth-repro/`). Passed: F1 (1,566
decisions on 18 paths, no unreported shortfall where something could be sold), the derivative
accounting under the owner's bid-offer rule (off-mid terms, day-one value, margin; swap, FX
forward, hedged package and asset swap recomputed independently; identities to 6e-10), and the
bid-offer penalty (once, both directions, objective only). Open: **M1** an infeasible decision
is relaxed with a slack penalty scaled on the costs, so the bid-offer multiplier has no effect
and gains on newly bought derivatives still cancel the buffer (owner's choice pending; clip
kept off); **M2** LP with monthly reinvestment sells at the next decision about 70k of the 94k
reinvested in the year, at every multiplier, because the monthly cash target is below the
decision's requirement (31–36k held against 94–160k required); **M3** the rule churns 12–45% a
year at the model default `rebalance=True` (REPORT.md:201 holds only for W1). Minors: funding
pass oversells by up to 28k; one swap's bid-offer measured three ways; REPORT levels table
wrong; forced sales defined differently in rule and LP; LP raises when an over-limit issuer is
wholly pledged; `fx_cost` not scaled by the multiplier. Orchestrator's rebuild of b11b219: tests
pass, T=36 parity 5.2e-13, W1 runs 0–4 consistent with the session's. All sent to the session
(now at 9003ff8, which already has packages struck off-mid, key rates by swaps, lexicographic
relaxation and hybrid reinvestment — unverified); full compile cycle released after the fixes.

## CORE-1 fifth review (c08e6f4, code 6265d8b), 2026-12-03 — not merged

`reviews/REVIEW-core1-fifth.txt` (scripts in `reviews/core1-fifth-repro/`). 216 tests pass;
identities and replay hold (1.7e-14); funding sized exactly (max oversell 0.15) and the single
bid-offer measure per derivative confirmed from flows. Open: **F1** the rule adds the 12-month
ladder to the whole buffer when sizing swap margin (elsewhere max of the two): 101k of bonds
sold for 6.4k needed, then 90.6k bought back — the whole residual 7.3% turnover; the swap
overlay never unwinds (gross notional 54k → 1,138k with offsetting positions). **F2** the new
reinvestment target removes the LP round trip on the fixture by stopping reinvestment (0–2k
against 96k), and its test would pass with reinvestment disabled; with 6-monthly decisions the LP
still sells 53k of 76k reinvested, by choice. **F3** 'clip' re-decides every relaxed decision
and clips per unit, so a bought hedge cannot offset a held derivative's loss. Minors F4–F8
(pro-rata funding undersell in a corner; target reserves 23–31k beyond the owner's rolling
buffer; REPORT fixture numbers not backed by result files; `limit_breaches` label matching).
Sent to the session.

## CORE-1 sixth check (a50f502, code 437f45c), 2026-12-03 — no major finding; not merged yet

`reviews/REVIEW-core1-sixth.txt` (scripts in `reviews/core1-sixth-repro/`): fit to merge on the
reviewed points — 225 tests pass, identities and replay to 1.7e-14, rule round trip gone (7,525
sold for margin, was 101,139), clip setting correct, 41 of 42 REPORT numbers match their files.
Minors: m1 the rule unwinds a swap and re-strikes the reverse at the same key in 93 of 116
unwinding decisions; m2 margin sized on the first swap batch (3.4k–6k raised above need);
m3 'at_next_decision' drops the current rolling buffer and has no test; m4 test bounds tight;
m5 one REPORT mislabel. Orchestrator's rebuild of c08e6f4 green (`reviews/quiet-rerun/
core1-c08e6f4.txt`) but W1 run 11 differs from the session's (7.88% against 3.51% turnover):
LP ties resolved by noise (seed, exported vs compiled); `reproducibility='exact'` does not
remove it. Gate before merge: a tie-break the solver must honour, minors m1–m5, then one full
compile cycle and the orchestrator's rebuild.

## CORE-1 seventh check (f23970d, code ead1416) — not fit to merge

Independent targeted check of the diff a50f502..f23970d on the fixture
(`reviews/REVIEW-core1-seventh.txt`, scripts in `reviews/core1-seventh-repro/`).

- Major M1: the margin fix (sixth check m2) removed the margin held back for the
  post-purchase swap overlay; purchases spend the room and the final overlay's swaps are
  capped to zero. Key-rate gap left at the first decision: run 15 57,651 -> 2,312,563,
  run 24 667,167 -> 3,396,672, run 38 159 -> 425,472; sum over fixture rule decisions
  26.3M -> 39.7M. Not disclosed, not tested.
- Minors: tie-break face tolerance absolute (changes 75 of 204 fixture plans that are not
  ties, up to 2.35e-6 relative given up); ladder cap re-applied per planning pass; two
  assertions that cannot fail; no tie-break on relaxed / presolve-retry decisions; cost of
  the pass understated; positional derivative sale-group keys.
- Passed: suites, identities and replay, REPORT numbers (25 of 25), plan stability under
  hash seed / solver seed / candidate order, the stated overlay properties, the
  'at_next_decision' formula.
- W1 run 10 ('bonds' setting) regression 30.63% -> 39.79% turnover: cause found by the
  session and independently by the reviewer (capped plan executed in candidate-index order);
  fixed at 888edc9 (session's figure 30.53%, not yet re-run here).

Sent back to the CORE-1 session; gate unchanged (fixes, one full compile cycle, the
orchestrator's rebuild, a check of the new diff).

### Orchestrator's rebuild of f23970d

Output in `reviews/quiet-rerun/core1-f23970d.txt` (per-run trading rows in
`core1-f23970d-w1_trading.jsonl`). Suites, parity, W1 exported = compiled and the tie-break
seed check (0 months differing, runs 2/4/11/12) are green. The W1 trading figures are close to
the session's but not equal, and the difference starts before any decision: `base` at month 11
is 1137189.1611777404 here and 1137189.7459492295 on the session's machine (5e-7 relative), in
every run. Runs 4/11/12/13 then differ in the third or fourth digit of turnover; runs 5 and 7
by 2-4% relative. Sent to the session: locate the machine-dependent input (fingerprint script),
and test plan sensitivity at 1e-7 perturbations.

## CORE-1 accepted and merged (62db253) — 2026-12-03

- Eighth independent check (`reviews/REVIEW-core1-eighth.txt`): fit to merge, no major. The
  key-rate fix holds (fixture gap left 26.30M at a50f502, 39.70M at f23970d, 16.64M now; causes
  recomputed independently), ladder shortfall 42 decisions / 25.4, new assertions fail under
  mutation.
- Orchestrator's rebuild (`reviews/quiet-rerun/core1-62db253.txt`): library 57, pure 25 + 1
  skipped, model 124, live 5; T=36 exported vs compiled 9.1e-13; W1 exported = compiled (worst
  relative 0); whole-run seeds 0 of 599 months differ on runs 2/4/11/12; `w1_trading.jsonl`
  identical to the session's file; input fingerprint 0 of 233 common items differ.
- Earlier W1 tables from the session (between 6af5ca9 and 4a80b64) used a stale cached opening
  book (201 EUR swaps in the USD netting set) and are superseded.

W1 (5,000 units, 600 months), compiled, this machine:

| Run | Setting | Turnover | Forced sales | Cost | Reinvested | Mean cash |
|---|---|---|---|---|---|---|
| 9 | rule, key rates by swaps | 1.52% | 5.08% | 4,000 | – | 17.1% |
| 10 | rule, key rates by bond sales | 18.82% | 3.84% | 13,601 | – | 16.0% |
| 2 | LP, annual, no reinvestment | 1.68% | 3.78% | 7,434 | – | 23.7% |
| 4 | LP + reinvestment, target next_decision (default), source saa | 12.25% | 3.83% | 7,976 | 2.56M | 5.2% |
| 14 | target at_next_decision | 12.25% | 3.83% | 7,976 | 2.56M | 5.2% |
| 13 | target current (owner's original) | 12.32% | 4.84% | 8,514 | 2.94M | 4.0% |
| 12 | source hybrid | 5.71% | 3.55% | 8,197 | 2.98M | 5.4% |
| 11 | source decision | 7.85% | 3.36% | 8,231 | 2.73M | 7.4% |

Open after the merge (follow-up batch sent to the CORE-1 session): derivative key crash in a
diagnostic path, seed-dependence of relaxed decisions (6 of 16 fixture plans, up to 2.9e-4
units), tie-break face scaling, gap-cause labels, cache hash and fingerprint coverage, REPORT
errors. `reinvest_source='decision'` amplifies plan differences (W1 turnover 4.33% vs 7.85%
from a 2.2k difference at the first decision): to be documented as not recommended.

### Owner's decisions, 2026-12-03 (after the CORE-1 merge)

- **Reinvestment source: 'hybrid' becomes the default** (the decision's purchases first, the
  allocation representatives for what the limits leave unplaced). 'saa' and 'decision' stay
  as settings; 'decision' is documented as unstable and not recommended.
- **Reinvestment target: 'next_decision' stays the default**; 'current' and
  'at_next_decision' stay as settings.

Sent to the CORE-1 session for the follow-up batch (same full compile cycle as the minors).

### Owner's direction, 2026-12-03: no fine-tuning of investment strategies

"Don't spend time on fine tuning investment strategies. The objective is to have a prototype
which is flexible enough to implement different strategies."

Consequences (orchestrator's reading):
- No further strategy measurement or tuning work: outcome measures across strategies, several
  scenarios for the strategy table and the "reserve for the next decision" variant are dropped.
- Existing alternatives stay as settings with their current defaults; open strategy questions
  (gains on newly bought derivatives in infeasible decisions; decisions reserving for the next
  one) are closed as "setting exists / not built", not brought back to the owner.
- The built strategies are examples. What is to be demonstrated instead is flexibility: a new
  strategy can be written against the Strategy interface without changing the core. A small
  user-written strategy becomes part of the end-to-end milestone (F) and of the user guide (G).
- Reviews of strategy code check correctness, reproducibility and the interface, not the
  quality of the investment outcome.

## X-OPT5 (`almopt.pulp`) independent review, 2026-12-03 — fit with conditions

`reviews/REVIEW-x-opt5.txt`, scripts in `reviews/x-opt5-repro/`.

- Correctness passes (400 random LPs against PuLP + HiGHS and scipy; plans bit-equal to X-OPT4);
  fixed cost confirmed at +0.47–0.49 ms per model build (0.6% to about 6% of a decision; the
  1.7–5.7% band itself is within this machine's noise); real PuLP is 25–40x slower on the same
  model; thread fix confirmed.
- Major F1: after changing a right-hand side, a bound or the sense of a solved model, the next
  solve silently returns the old answer (5 of 24 unchanged PuLP programs give a wrong result).
- Major F2 (for adoption): x-opt5 sits on X-OPT4's engine, which lacks the core's
  reproducibility machinery (tolerances, keyed tie-break, presolve retry, relaxation phases):
  4 different plans across 4 seeds where the core gives 1.

Decision (orchestrator): adopt `almopt.pulp` as the **user-facing syntax over the core's own
solve engine**, not as the core's engine. Conditions: fix F1 with tests against real PuLP;
expose keys, hard groups and the core's solver defaults on the surface; rewrite the core's
mandate definition (`xmandate.py`) in the syntax and prove an identical LP and bit-equal
plans, also under seeds and perturbations; keep column generation, sessions and the tie-break
in the engine; close the test gaps. Sequenced after the CORE-1 follow-up batch (same files).

## CORE-1 ninth check (7a45005, follow-up batch) — not fit to merge yet

`reviews/REVIEW-core1-ninth.txt`, scripts and the reviewer's two strategies in
`reviews/core1-ninth-repro/`. Solver and rule fixes pass (keys, relaxed decisions within
1.4e-6 units, gap causes, cache hash and fingerprint, 'hybrid' default). Two majors at the new
strategy boundary: `plan_from_units` charges derivative bid-offer twice; the model does not
validate a strategy's plan (overselling, encumbered sales, NaN accepted silently; identities
and replay pass on NaN). Strategy interface rated "yes, with listed gaps": two strategies
(barbell; barbell with a par-swap overlay) were written from the documentation alone with no
core change, live = exported bit for bit, identities 4.5e-17, replay 1e-14; nine undocumented
points listed. Sent back to the CORE-1 session.

### Owner's requirements for nested calculations, 2026-12-03

- Liability valuation is per path, not per trial (already so in the model).
- **Instrument valuation must not be repeated per trial**: per-unit receipts, values and risk
  depend on path, instrument and month only. Today only the opening book is shared per path;
  purchased cohorts and decision candidate pools are recomputed per run.
- **Options, precise and simplified**: candidates created ad hoc inside each run (precise) or
  a predefined set of future candidates per path (shareable); decisions inside the trial loop
  at full precision, replayed from a reference run, or none. Cost of decisions in the trial
  loop to be reported. Precise modes stay the defaults until the owner decides on numbers.

Sent to the FW-1 session as requirements for the funding solve, to be built as generic core
settings.

### Owner's direction on compiling, 2026-12-03

"Compile should be on a much smaller model with fewer instruments, scenarios and steps. The
compiler should use optional ranges instead." One compiled model per model structure, built
from a small model with ranges declared for the largest case; a large case's inputs are bound
to the compiled model at load. ABS-3 implemented it first (`compile_model(ranges_T=600)`,
`bind`); CORE-1 is asked to move the generic part into the core; FW-1 follows. What remains
after that (the C compile of about 0.94M generated lines, independent of the sample) belongs
to the platform milestone.
