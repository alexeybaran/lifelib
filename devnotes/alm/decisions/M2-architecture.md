# Milestone II: architecture choices for the asset, portfolio and optimisation libraries

Written 2026-12-09 from the records, as plan version 11 section 1 item 1 asks. It replaces the
16-component skeleton. One entry per row of the choice register (`../PLAN-M2.md` section 3, rows
#1 to #36), updated for what was learned after version 11 was written:
- records W1, W6, W0, W7, W14 and W15;
- the owner's clarifications in `../NEEDS.md`;
- the owner decisions taken on 2026-12-09, recorded at the end of `../PLAN-M2.md`: D3, D1 and
  D4 decided, D9 superseded; then, in "Further owner decisions, 2026-12-09", D8 and D2 agreed
  with the recommendation put to the owner, D4 confirmed, and D13 answered "No target, evaluate
  results".

Scope: these are choices **on the current stack** (modelx, modelx-cython, Cython kernels). The
platform itself is being reconsidered in a separate pilot (`../NEEDS.md`, "What is open"); nothing
here pre-empts that.

**Comparability.** Every performance comparison in this document is like for like in calculation
structure (same model, same workload, same kind of run, same campaign) unless it is marked
otherwise. The comparisons that are not like for like, and how they differ:
- **Serial batch rates against parallel rates.** The serial rates (1.7 to 2.5 valuations/s)
  are whole batches that include the book set-up. The parallel rates (5.92 and 5.00/s) are a
  24-valuation batch of WL-A kinds with the book and liability set-up done once before the
  workers start, so excluded.
- **WL-A against WL-B and WL-C.** WL-A projects the liabilities (14 policies) for each scenario.
  WL-B projects them once, on path 0 at the start, and re-discounts the base flows at forward
  dates. WL-C projects no liabilities at all: it uses captured flows, and the liability package
  is not loaded. The per-trial times of the three (32.9, 29.1 and 27.0 ms) also cover different
  horizons: forward trials run months v to 599 only.
- **W6's form comparison against W15's real state.** W6 compared K, K+ and C on N1's state (one
  cohort per decision, no merges, `kbookb` kernel). Ratios from W6 applied to W15's trial
  (#2, "in a batch") are estimates across two states.
- **W6's decisions and funding (5.8 ms) against W15's (12.95 ms).** They differ in the opening
  amount, the number of funding months, the kernel (`kbookb` against `kreal`) and what is timed
  (one repeat run against the median of 245 solve trials, most of them near the BEL). W1's
  figure (about 5 ms on the 30.5k-row state) has decisions replayed, not decided (#7).
- **K+ after zero pages against K.** K+ (29.5 ms, W7's campaign) is set against K (27.8 ms, W6's
  campaign); the small-book C/K ratio after zero pages also mixes the two campaigns (#2).
- **Before and after W15.** "Before" is W14's code rerun in W15's campaign, but at other load:
  A and B were rerun at lower load than W15's own runs, C at the same or higher load (#20,
  `../experiments/m2/RUNTIME-BUDGET.md` §1).
- **Warm against cold solve.** The batch times of warm and cold runs were taken at different
  load and with different run counts; only the trial count (91 → 76) is like for like (#12).
- **The lock test (#21).** It was measured with one worker; the deployment is parallel.
- **Prebuilt against development environment (#4).** Separate builds of the same source.
- **Python-host figures** (L-numbers, `p1/...`) quoted beside native figures are another runtime
  and are marked as such.

## Summary (a reader can stop here)

- **What is decided or recommended on this stack, and for what scope.** All of it is tested on
  the simple policy deciding natively, with 14 liability policies, parallel rate shifts, a
  stand-in scenario generator and a shared 4-core machine. Decisions of other strategies (the
  Milestone I rule run) ran natively only as replays of tapes recorded in Python; no rule or
  optimiser policy decides natively (W3 not run). **Stack choices #2 to #7 are tested on the
  simple policy only; rule and optimiser policies (W3) may change #6 and #7.** Within that scope:
  - The projection runs as compiled modelx Cells, one set per month, that call Cython kernels
    natively. No Python runs per month for the simple policy, nor for the rule run with its
    decisions replayed from tapes (W0 callgrind).
  - Per-instrument asset state lives in the kernel; the month-level balance sheet stays as
    Cells.
  - The model is three kinds of item: `Book[k]` (shared, scenario-independent), `Path[p]` (one
    scenario), `Run[p, b]` (one run or solve trial). Deleted items free their memory.
  - Scenarios enter as plain arrays and are set up natively. The liability link is one way.
  - Kernels and compiled models ship as wheels that run with no C compiler, on this machine's
    Linux only (recommended, #4). The lock change on cache misses is recommended for rejection
    (#21).
- **What the three workloads cost now** (5,000 instruments, one process, one core, simple policy
  only) [M, `w15`]:
  - capital at one date (WL-A): 6 valuations in 3.50 s, liabilities projected per scenario;
  - forward balance sheet (WL-B): 9 valuations in 3.65 s, liabilities projected once on path 0,
    base flows re-discounted at forward dates;
  - outer scenarios (WL-C): 5 outers carrying 30 valuations in 12.90 s, **assets with captured
    liability flows; no liability projection** (the liability package is not loaded). A
    liability projection would add about 0.02 s per scenario at 14 policies and 0.18 s at 1,050
    [I, from WL-A and `w7` §5].

  That is 1.7 to 2.5 valuations per second including the book set-up, against 1.1 to 1.4 before
  W15. On 4 workers, on a 24-valuation batch of WL-A kinds that **excludes** the book and
  liability set-up (done once before the workers start), free-threaded threads reach 5.92
  valuations/s [5.82, 6.23] and processes 5.00/s [4.36, 5.56]. The machine was shared; at 4 workers
  the fastest run of a configuration is 7 to 35 % above the slowest.
- **Decided by the owner on 2026-12-09** (`../PLAN-M2.md`, last section).
  - **#2, D3.** Per-instrument asset state lives in the kernel. The comparison is "kernel
    including integrated call to it from the model": 27.8 ms against 487 ms per run at 5,000
    (W6). Formula-backed per-instrument Cells on request are kept as the transparency route.
    Open conditions are listed under #2.
  - **#16 and #17, D1.** One market layer that belongs to neither side.
    - Scenarios arrive as plain arrays, with one market object per scenario.
    - Shocks and stresses are defined once, on that layer.
    - Assets read it through kernels; liability Market Cells become a thin reading layer over
      the same arrays.
    - Designed in `M2-market-layer.md`; not yet built. Open conditions are listed under #17.
  - **#28, D4.** The owner's answer, "Agreed with recommendation", answers the recommendation
    put to the owner that day: "Build book value and realised gains, because your stated
    objective includes earnings and because seasoned purchases are already in scope. Leave
    defaults and downgrades as a written design for the next milestone." Nothing is built
    natively yet: the kernel book holds no purchase price, and a per-row field must be added.
    The owner confirmed D4 again in "Further owner decisions, 2026-12-09".
  - **#29 and #12, D8 and D2** ("Further owner decisions, 2026-12-09"). The owner answered
    "Agreed with recommendation" (D8) and "Agreed" (D2) to the recommendations put to the owner:
    a library-defined plain summation order, results checked to a stated tolerance, Milestone
    I's exact order kept only as a test mode (D8); the best-estimate funding solve run to 1e-7
    relative (D2). The words of the recommendation are
    the orchestrator's; the owner's answer is the agreement. Consequences: the workloads were
    measured under Milestone I's order, so a re-run under the plain order is remaining work, and
    the tolerance per quantity is still to be stated (proposal: 1e-10 relative on balance-sheet
    quantities and accounting identities, 1e-7 relative on the BEL through the solve).
  - **D13, the reference batch and its target.** "No target, evaluate results": no pass mark is
    set for batch performance. The figures in this document are results to evaluate, not
    measured against a requirement.
- **Recommended, owner to confirm.**
  - #3, #4, #6 and #21: the choices stand, but the evidence is weaker than "decided" needs; each
    row names the missing evidence and the smallest experiment.
  - #7: the rule (fixed proportions, pro-rata funding) is recommended, but the owner's direction
    that it take "no noticeable time" is **not met**: decisions and funding are 12.95 of 32.9 ms
    per trial [M, `w15`].
  - #20: parallelism over whole valuations.
  - #10 and #11: the optimiser layer and the solver protocol (tested on synthetic data only).
  - #19, #23, #27, #34 and #36.
- **Open.** These need work that has not been done:
  - #9: rule and optimiser policies inside the native model (all workload figures are for the
    simple policy);
  - #15: liabilities reacting to assets;
  - #22: checkpoints and outputs in native form (aggregates are decided, detail recommended);
  - #25 and #26: extensibility by a user;
  - #30, #32, #33 and #35: design notes (#35's ABI check is built).

  Gaps in the workloads themselves are also open:
  - liabilities in force are not re-projected at a forward date;
  - the single market layer is decided but not built. The two market sources agree on path 0
    only, so WL-C carries no liability projection at all, and no linked run has been made on
    any other path;
  - stresses are unverified against the regulation.
- **Counts** (36 rows):
  - Decided: 14 (#1, #2, #5, #8, #12, #13, #14, #16, #17, #18, #24, #28, #29, #31). Of these,
    #1, #8 and #14 are decided for what was built (the simple policy, the state rules, the
    one-way link) and open for the rest; #2, #17 and #24 carry open conditions; #16 and #28 are
    decided as direction or scope and not yet built; #12 and #29 are decided as rules, with the
    workloads still to be re-run under them.
  - Recommended, owner to confirm: 13 (#3, #4, #6, #7, #10, #11, #19, #20, #21, #23, #27, #34,
    #36).
  - Open: 9 (#9, #15, #22, #25, #26, #30, #32, #33, #35). #22 and #35 are counted Open although
    a part of each is settled (aggregates; the ABI check).
- **The largest remaining costs per valuation** (5,000 instruments, after W15):
  - the value-table fill under a rate stress (0.34 s);
  - the solve (0.27 to 0.31 s for 8 to 9 trials, of which decisions and funding are a median
    12.95 of the 32.9 ms per trial, 3.4 to 27.8 ms by trial);
  - once per book, the Python book set-up (0.60 s).

  See `../experiments/m2/RUNTIME-BUDGET.md`.
- **Companion documents** (same folder unless marked):
  - `M2-owner-decisions.md`: D1 to D10 as they stand, and new decisions D11 to D15;
  - `M2-market-layer.md`: the design note for D1;
  - `M2-platform-changes.md`: every fork change and its status;
  - `M2-remaining-work.md`: packages not done, and a proposed Milestone III;
  - `../experiments/m2/RUNTIME-BUDGET.md`: the batches by level and part.

## How to read the entries

- Paths are under `devnotes/alm/experiments/m2/` unless they start with `devnotes/alm/` or `m2/`.
  "`w15`" means `w15/RECORD.md`. Raw files are named as the record names them, under that
  record's `results/`.
- Marks:
  - **[M]**: measured, read from the named record or raw file;
  - **[I]**: inferred, which means arithmetic or reasoning on measured figures, not run;
  - **[A]**: apportioned, a share of instructions times a measured wall time;
  - **[R]**: read from code or a commit.
- Status words:
  - **Decided**: an owner direction, or evidence that closes a choice the orchestrator owns;
  - **Recommended, owner to confirm**;
  - **Open**: with what is missing and the smallest experiment that would close it.
- Labels:
  - **Form K**: per-instrument state in kernel rows, with Cells per month.
  - **Form C**: per-instrument state as Cells per instrument-month.
  - **Form K+**: form K plus per-instrument detail Cells backed by formulas, evaluated on request.
  - **Contract (a)**: Milestone I's summation order reproduced exactly.
  - **Contract (b)**: a library-defined plain order.
  - **BEL**: best-estimate liability, found as the asset amount that funds the liabilities.
  - **Valuation**: one BEL solve, which is several funding trials of a 600-month projection.
  - **Trial**: one run at a given opening amount.
  - **WL-A, WL-B, WL-C**: the three workloads of plan section 0a. They are capital at one date,
    the forward balance sheet, and outer scenarios.
  - **FT**: free-threaded CPython 3.14t with the GIL off.
- **Conditions of every timing.**
  - One 4-core Linux container, 15 GB (`w6` §6).
  - Python 3.13.18 or 3.14.6t; OpenBLAS on one thread; `-O3` builds unless stated.
  - The timing lock `quiet-run`; serial runs pinned to core 3; 5 fresh processes per
    configuration (3 for parallel runs), median [min, max].
  - The machine was shared in most campaigns. Each entry carries the record's own caveat.

## Register

### #1 Months of the projection

- **Choice.** Compiled modelx Cells per month, calling kernels natively.
- **Options.**

  | Option | For | Against |
  |---|---|---|
  | Compiled Cells per month calling kernels natively | Transparent month layer; owner direction 5j; no Python per month | Long builds; fixed declared ranges; no invalidation |
  | Step in one function | Bit-equal reference to Milestone I on 8 captures (L15) | Opaque; not modelx Cells |
  | Cells per month, live or exported only | No compiler | Slower: live form K 0.30 s against compiled 0.028 s per repeat at 5,000 (`w6` §5) |

- **Evidence.**
  - Zero Python calls per month in months 1 to 599, at 100 and 5,000, on the base model. This
    holds for the simple policy and for the Milestone I rule run replayed from tapes. The 10 to
    12 watched calls per 599-month region are the boundary of one `value(599)` call [M, `w0`,
    `results/cg_summary.json`].
  - On the real state (registry, merges, 30k rows), the month layer as Cells costs about 4.5k
    instructions per month, under 1.5 % of a repeat [M, `w1`, "Findings"].
  - The three workloads run this way end to end [M, `w14`, `w15`], all with the simple policy.
- **Limits.** Decisions of the rule and optimiser runs are replayed from tapes recorded in
  Python (`w1`, "What remains open"). No native model decides by a rule or an optimiser. The
  zero-Python result for the rule run is therefore a result for replayed decisions, not for a
  rule deciding natively.
- **Status.**
  - **Decided** (owner direction 5j) for the simple policy deciding natively, and for other
    strategies' decisions replayed from recordings. It is not settled beyond that scope.
  - For the rule and optimiser policies deciding natively, the confirmation goes with #9 (Open).
- **Designed, not built.** The rule as compiled Cells (plan W3).

### #2 Where per-instrument state lives

- **Choice.** The kernel form.
  - State is held in kernel rows, called natively from the compiled month Cells.
  - The month layer stays as Cells.
  - Per-instrument detail Cells backed by formulas, evaluated only when asked (form K+), are kept
    as the transparency route.
- **Options.**

  | Option | For | Against |
  |---|---|---|
  | K | Fastest; 15 MB per run at 5,000; forward start is one kernel call | Below the month layer, numbers are kernel rows with no formula |
  | C | Every number has a formula and precedents | 17.5x slower run; live at 5,000 out of memory; built per book size; 144 MB per run |
  | K+ | K's speed when detail is not asked; formulas for units, trades, values and receipts on request | Decision iterations and sums stay in the kernel; detail Cells must be checked against kernel rows |

- **Evidence.** All three forms are bit-equal to one plain reference, compiled, exported and
  live, with zero Python per month [M, `w6` §1–2]. Live C at 5,000 is the exception: it could
  not be run.

  Compiled, 5,000 instruments, medians [M, `w6` §5, `results/d3_c1.json`]:

  | | Run, repeat | Whole process, repeat (path and load included) |
  |---|---|---|
  | K | 27.8 ms | 1.190 s |
  | K+ | 48.2 ms | 1.384 s |
  | C | 487 ms | 1.848 s |
  | C / K | **17.5** [15.2, 22.3] | **1.55** [1.44, 1.76] |

  Further evidence:
  - **Parts.** By counters, K is about 9 to 33x faster in every part except the month layer,
    which is the same text in both forms [M, `w6` §5, `results/parts_c1.json`]:
    - valuation with receipts and margin: 32.7x (228.6 against 6.99 ms);
    - closing sums: 17.5x (61.6 against 3.51 ms);
    - decision and funding: 8.6x if K's trade cash (2.1 ms) is counted with it, 13.5x if not
      (49.5 against 5.78 or 3.68 ms);
    - book update: 9.9x if K's trade cash is counted with it, as C's counter does, 11.9x if not
      (124.4 against 12.54 or 10.44 ms).
  - **Item creation after W7's zero pages.** K+ "cost of detail" was the dense-flag memset at
    item creation. With zero pages [M, `w7` §2, `results/zpcost.jsonl`]:
    - K+ repeat: 24.0 → 2.6 ms at 100 and 53.2 → 29.5 ms at 5,000. K is 27.8 ms in W6's
      campaign, so K+ now costs about what K costs. This mixes two campaigns (not like for
      like).
    - C repeat at 100: 33.0 → 16.2 ms. At 5,000: 566 → 467 ms, with overlapping ranges.
  - **Small books after W7** [I]. K at 100 is 2.3 ms (`w6`), so C/K on the run at 100 falls from
    about 13x (W6: 30.1 against 2.3 ms) to about 7x (16.2 against 2.3 ms). This mixes two
    campaigns.
  - **In a batch, the run is paid per trial.**
    - A K trial is 32.9 ms at 5,000 on the real state [M, `w15` §3].
    - At W6's C/K ratio of 17.5, a C trial would be about 0.58 s (17.5 × 32.9 ms), and an
      8-trial solve about 4.6 s against 0.27 s [I: `w6` §5 ratio applied to `w15` §3; not
      measured]. W6's C was built on N1's state, so this is an estimate across two states. (C's
      own run on N1's state, 467 to 487 ms, is not a trial on the real state.)
  - **Forward start.** It is one kernel call copying the state, 3 ms at 5,000, bit-exact
    [M, `w14` B]. Under C, the state would have to be copied or recomputed per date [I, `w14`].
  - **Scorecard** [M, `w6` §6].
    - Memory per run at 5,000: K 15 MB, K+ 66 MB, C 144 MB (before zero pages).
    - Live C at 100: 8.3 s per run and 1.4 GB. Live C at 5,000 raised `MemoryError` at month
      275 with a 12 GB cap.
    - Lines to change valuation, receipts and margin: K 128 kernel lines plus 18 Cell lines,
      against 52 formula lines in C.
    - K+ detail asked at 5,000: one month 26 ms, all months 1.73 s.
  - **Parts cannot be chosen one by one.** Valuation, receipts, decision, funding and book update
    share one units state. Only the month layer is separable [M, `w6` §7].
  - **D3 as first proposed** (whole process, repeat, at least 2x) is not met at 1.55x. On the run
    it is met at 17.5x [M, `w6` §7]. The owner settled D3 on the run, as called from the
    model. Plan section 0a says that for a batch the run is the relevant ratio, because fixed
    costs are paid once. The owner's clarification supports this:
    performance means batches of valuations end to end (`../NEEDS.md`).
  - The owner's split between relationship style and direct kernels also points this way. The
    month-level roll-forward is relationships, so it stays in Cells. Per-instrument arithmetic is
    "straightforward calculation", so it goes to kernels where they are clearly faster
    (`../NEEDS.md`).
- **Limits.**
  - W6 compared the forms on N1's state: one cohort per decision and no merges. C was never
    built on the real state (W1), and K+ detail Cells exist only on W6's model, not on the base
    model (W0/W15).
  - The C estimate in a batch is inferred.
  - Eight of 24 W6 configurations had another process on about one core.
- **Status.** **Decided** by the owner, 2026-12-09 (D3).
  - The owner's words: "kernel including integrated call to it from the model". The ratio that
    decides is the run as called from the compiled model: 27.8 against 487 ms, 17.5x
    (`../PLAN-M2.md`, "Owner decisions taken on 2026-12-09").
  - **Open conditions beside the decision** (they do not reopen it; they bound it):
    - form C was never run on the real state (W1's registry and merges); the ratio is N1's;
    - K+ detail has not been built on the base model (W0/W15);
    - only the simple policy was compared; rule and optimiser decisions may shift the balance
      of parts;
    - 8 of 24 W6 configurations ran beside another process.
  - Still to build: K+ detail on the base model. Add W6's formula-backed detail Cells (`units`,
    `trade`, `value_d`, `receipt`) to the W0/W15 model, check them against kernel rows on the 14
    tapes, and time one asked month at 5,000 (`M2-remaining-work.md`).
- **Designed, not built.** K+ on the real-state kernel. Form C on the real state.

### #3 Kernel contract

- **Choice.** Top-level `cpdef` functions with a shipped `.pxd`, called through
  `native_kernels`. The contract:
  - each entry takes the book, the item key and C numbers;
  - every entry checks owner, `None` and month;
  - one kernel book per run item, and sharing raises;
  - read-only shared arrays (`const` memoryviews);
  - the `freethreading_compatible` directive in every kernel;
  - an ABI stamp checked at import.
- **Options.** Top-level `cpdef` functions (chosen). Methods on a typed Reference (c6, size M,
  not planned).
- **Evidence.**
  - **Base kernel.** 35 cpdef entries, all native calls. Guards: 7 passed, among them a shared
    book raises naming both owners, a missing attach raises, and months out of order raise
    [M, `w0`, `results/guards.json`].
  - **Ties found by building wheels** [M, `w7` §1b, `results/ties.jsonl`]:
    - a changed C signature fails at import;
    - a changed type layout gives only a warning, so a stamp is needed;
    - a wrong interpreter gives a misleading `AttributeError`;
    - declared ranges raise `IndexError`;
    - a wrong dtype raises `ValueError`.
  - **Import check of the interpreter and the `.pxd` hashes** (modelx-cython 74bf872). It refuses
    the FT build under 3.13 and a changed `kreal.pxd`, naming each [M, `w15` §5,
    `check_abi.json`].
  - **Free-threading directive.** With it in every kernel, the GIL stays off for a whole compiled
    model [M, `w7` §4]. Without it, the GIL is re-enabled at import of `nkern.nstep`.
- **Limits.**
  - The path table holds mutable cursors and a scratch memo. It is safe today only because runs
    hold the GIL. Two threads must not run items of the same path at once, and no guard
    enforces this (`w0`, "Not done, limits"). Under free-threaded threads, the recommended
    parallel mode where available (#20), a shared path item would race. W14 and W15 ran
    distinct path and run items per thread (`par_w15.py`: a lapse run shares its copy's base
    path item on the same worker), so the hazard was never exercised.
  - Out-of-range indices from direct Python calls are not guarded (`n2` §2).
  - No user outside the project has written a kernel (W10 not done).
- **Status.** **Recommended, owner to confirm.**
  - Missing evidence: a guard on the shared path table, and one kernel written by someone who
    did not build the contract.
  - Smallest experiment: add a per-path busy flag in the kernel (size S [I]) and a test on 3.14t
    in which two threads run items of the same path item, which must raise; then W10's outsider
    kernel. The guard is needed before any free-threaded deployment (`M2-remaining-work.md`).
- **Designed, not built.** `noexcept` typed-array accessors when bounds checks are off (`w6` §2).
  A checked debug build (#35).

### #4 Kernel technology

- **Choice.** Cython with `.pxd`, native entries through `native_kernels`.
- **Options.** Cython; Numba; array entries.
- **Evidence.**
  - A native call per instrument costs 209 ns against 210 ns per cohort, so call cost needs no
    batching (direction 5b) [M, L17, `p1/x01`].
  - Prebuilt kernel wheels and a model wheel run bit-equal in an environment with no compiler.
    They run within 7 % of the development environment (repeat at 5,000 compiled 32.0 against
    29.9 ms) [M, `w7` §1c]. The two compiled packages are separate builds of the same source.
  - NumPy 2.2.6 in place of 2.5.5 still runs bit-equal; the kernels use no NumPy C API
    [M, `w7` §1b].
- **Limits.**
  - Wheels are for this machine's glibc: there is no manylinux repair.
  - macOS and Windows are untested.
  - Numba was not tried in Milestone II.
- **Status.** **Recommended, owner to confirm**, for the current stack. The kernel technology is
  also part of the platform question that the separate pilot reopens.
  - Missing evidence: a build and run anywhere but this machine's Linux and glibc.
  - Smallest experiment: build the three kernel wheels as manylinux wheels (auditwheel repair),
    install them in a container of another Linux distribution without a compiler, and run W7's
    `nocc` check (K live, exported and compiled, bit-equal under contract (b)). macOS and Windows
    builds follow on a build service.
- **Designed, not built.** A manylinux build matrix.

### #5 Reset between runs, paths and trials

- **Choice.** A new ItemSpace item per run, scenario and trial. No reuse with reset.
- **Options.**
  - New item (chosen).
  - Clear and recompute.
  - Reuse with reset.
  - A compiler clear operation.
- **Evidence.**
  - Item creation with zero pages: C 19.7 → 0.02 ms, K+ 22.6 → 1.07 ms [M, `w7` §2].
  - A trial item at 5,000 costs 0.14 ms [M, `w15` summary, trial `item_s`].
  - A clear operation is sized at 150 to 250 lines (M), medium risk. With zero pages it buys
    memory return, not speed [I, `w7` §3].
  - A compiled model has no invalidation (`NATIVE-EXECUTION-ANALYSIS.md` A4). A Reference changed
    after a run leaves the item stale [M, L43].
- **Limits.** None material to the workloads.
- **Status.** **Decided.** The clear operation is deferred.
- **Designed, not built.** The clear operation (`w7` §3: generated `_mx_clear_<cls>`, plus a
  public `clear_cache`).

### #6 Valuation, per-scenario table, candidate set

- **Choice.**
  - Each scenario item holds a per-unit value table of the opening book and pools. It is filled
    ahead in one thread.
  - Asset stresses reuse the unchanged rows of their base table.
  - Candidates for the simple policy are the decisions' pools with tenor-matched top-up.
- **Options.**
  - Value per run, or a per-scenario table filled lazily or ahead, in one thread or several.
  - Candidates: new issues, tenor-matched, or seasoned.
- **Evidence.**
  - **Fill size.** The fill values exactly the row-months the runs read: 935,314 at 5,000,
    0 unread under WL-A [M, `w15` §2, `fill_read_A_5000.json`; `n2`]. The check covered 3 of
    WL-A's 6 valuations (base, ir_up, spread); ir_down, fx and lapse_up were not checked.
  - **Fill cost.** 0.34 s in one thread at 5,000. In 4 threads it is 0.205 s, only 1.6x
    [M, `w15`, `fill_threads_5000.json`].
  - **Reuse.** Asset stresses reuse the base table: fill 0.335 → 0.078 s, bit-equal. Rate
    stresses cannot reuse it, because every discount factor changes [M, `w15` §2].
  - **The v9 adoption rule** (at least 30 % less per repeat at no more than 200 MB per path).
    - At 5,000 rows: repeat 0.033 against first 0.424 s; the filled table adds +63 MB
      resident (574 MB virtual) [M, `w0` "Shared and per item"]. This compares a first run with
      a repeat, not a run with the table against a run without it, so it does not test the rule
      as written.
    - Not met on 30k-row books: the value table there is up to 502 MB virtual and about 390 MB
      resident [M, `w1` "Memory"].
  - **Seasoned candidates** make decisions 5x dearer (L19, Python host).
- **Limits.**
  - The rule and optimiser analytics table (L35, Python host: rule decisions 5.11 → 1.60 s) is
    not built natively.
  - Memory of large books is not reduced: leg values could be dropped, or the table stored
    month-major (`w1`).
- **Status.** **Recommended, owner to confirm**, for the simple policy.
  - Missing evidence: a run with the table against the same run without it (lazy valuation
    only), and memory within the rule at 30k rows.
  - Smallest experiments: (1) WL-A at 5,000 with the fill against lazy valuation only, timed in
    one campaign (`fill_read.py` already runs both ways, untimed); (2) drop leg values from the
    table on the `0_fixed` tape and measure resident memory.
  - **Open** for the rule and optimiser analytics table (with #9).
- **Designed, not built.** A duration-based shifted table as a proxy for rate stresses. It is not
  exact; saving about 0.34 s per rate stress [I, `w14` Sharing].

### #7 Simple rebalancing and funding

- **Choice.** Fixed proportions with top-up at decisions. Pro-rata funding is the default of
  every policy, and the priority sale is kept as an option.
- **Evidence.**
  - T-3 is met on the Python host up to 50k rows and 10k candidates (E29, `p1/f8`).
  - Natively on the real state, decisions and funding take a median **12.95 ms of a 32.9 ms
    trial** at 5,000 (W14: 15.5 of 42.1 ms), over 245 trials ranging from 3.4 to 27.8 ms
    [M, `w15` §3, `summary.json` `trial`].
  - **What the counter holds** [R, `m2/native/nkern/kreal.pyx`]. Timer `tm[1]` accumulates
    `k_none` (the empty plan of every month without one), `k_plan`, `k_fund` and `k_decide`.
    The simple policy's funding, `_k_fund2`, walks every row of every held cohort, zero-unit
    rows included, and walks them a second time when the funding factor s > 0. Its cost
    therefore scales with the rows scanned (the book has 54,294 rows at 5,000) times the number
    of funding months.
  - **Per trial** [M, `w15/results/time_w15_A.jsonl`, first process, WL-A at 5,000]:
    - the first, over-funded trial of a solve (b0 = 583,978 on the base): 9.3 ms;
    - trials near the BEL and infeasible trials: 12.4 to 20.3 ms;
    - the lapse stress's trials: 3.4 to 5.8 ms.

    The 12.95 ms is a median over these unlike trials. Funding months and rows scanned are not
    recorded per trial; the book bytes copied per trial (5.0 to 22.9 MB) move with them.
  - **Against W6** (decision 1.71 + 0.50 and funding 1.97 + 1.60 ms with trade cash, 5.8 ms
    [M, `w6` §5]). Not like for like: W6's figure is one repeat run at run 0's amount with 60
    funding months, on the `kbookb` kernel. The state is not what separates them: on N1's state
    a whole N2 trial cost about 33 ms (0.229 s for 7 trials [M, `n2`]), as W15's does, and W1 on
    the 30.5k-row real state gives decisions and funding of about 5 ms per run with decisions
    replayed [M, `w1`]. What differs is the amount, the number of funding months, the kernel,
    and native decisions against replayed ones.
  - The priority sale over lots is built natively and bit-equal (`w1` W1b).
- **Limits.**
  - Owner directions 5e and 5f ask that funding and decisions take "no noticeable time". At a
    median 39 % of a trial (12.95 of 32.9 ms), and the largest part of a trial at 5,000, that
    is **not met**.
  - Zero-unit rows are still iterated in the funding passes, twice (`n2` "Not done"; code above).
- **Status.** **Recommended, owner to confirm.** The rule (fixed proportions with top-up,
  pro-rata funding) follows owner directions 5c and 5e; their condition "no noticeable time" is
  NOT met at present.
  - Work to cut the cost: skip zero-unit rows and scan once in `_k_fund2`
    (`M2-remaining-work.md`, R5). Expected: decisions and funding from about 13 to about 5 to
    8 ms a trial, 0.04 to 0.06 s a valuation [I: one pass instead of two removes up to half of
    the funding pass; the lapse trials, with fewer rows held, take 3.4 to 5.8 ms]. Not measured.
- **Designed, not built.** Compacted passes over held rows only. Under contract (b) (now decided,
  D8), compacting no longer changes the bits through OpenBLAS blocking [I]; under (a) it can.

### #8 Other between-decision rules

The rules are sweep, buffer, haircut schedule, encumbrance, monthly reinvestment and merging.

- **Choice.** State rules are kernel functions called by Cells.
- **Options.** Cells calling kernels; plain Python functions (prototyping only, direction 5j).
- **Evidence.** W1 built these natively, bit-equal every month on 14 tapes, live, exported and
  compiled [M, `w1`]:
  - haircut clocks on receipts and sales;
  - encumbrance;
  - sweep over every foreign currency;
  - merges;
  - the growing registry;
  - FX in valuation and trades;
  - the priority sale.
- **Limits.**
  - Only 2 currencies and 3 netting sets are exercised by any capture.
  - Monthly reinvestment trades and the buffer after decisions come from tapes recorded in
    Python.
  - CSA threshold and minimum transfer are not implemented.
- **Status.**
  - **Decided** for the state rules built in W1.
  - **Open** for reinvestment and buffer decisions, which are decisions and go with #9.
- **Designed, not built.** Threshold and minimum transfer (#27).

### #9 Rule and optimiser policies in the native model

- **Choice.** None made.
- **Options.**
  - Rule:
    - a Python callable inside a decision Cell (prototyping);
    - compiled Cells;
    - a compiled kernel;
    - the policy outside the model.
  - Optimiser: problem assembly native or in Python. The solver call stays a Python library call.
- **Evidence.**
  - Python host only:
    - input assembly is about 0.6 s of Python per run (plan row 9, citing `p1/f6`);
    - rule decisions take 1.60 s per repeat with the analytics table, of which the rule itself
      is 0.77 s;
    - optimiser decisions take 3.20 s per repeat, of which the LP is 2.3 s (L35).
  - W1 replays decisions from tapes. "Exactness forced decisions onto tapes. A kernel that also
    decides would have to reproduce the strategies' Python arithmetic, or accept a tolerance"
    (`w1`, last section).
  - The owner agreed that results are checked to a stated tolerance (D8, #29). The second branch
    is therefore acceptable.
- **Limits.** Every workload figure in this milestone is for the simple policy. The rule and
  optimiser cost per valuation in a batch is unknown.
- **Status.** **Open.**
  - What is missing: any native rule or optimiser run.
  - Smallest experiment (the W3 core): on the W0/W15 base model, run Milestone I's rule run
    two ways, as a Python callable in a decision Cell and as compiled Cells. Compare each with
    Milestone I by tolerance and the accounting identities. Time the decision split into input
    assembly, the policy's own time and the rest. One path at 100 and 5,000.
  - The optimiser's 49 real decisions through `m2opt` follow as a second step.
- **Designed, not built.** Plan W3 (`../PLAN-M2.md` section 4).

### #10 Optimiser problem layer

- **Choice.** PuLP syntax, extended with `lpSumSquares`.
- **Options.** Extended PuLP syntax; CVXPY; other.
- **Evidence.**
  - Seven problems (LP, QP, integer and a mixed-integer quadratic) are written in 9 to 26 user
    lines each [M, L23, `p1/x04`].
  - Their objectives equal an independent CVXPY statement to 7e-15.
  - Build takes 5 to 10 ms at 5,000 held and 1,000 candidates. CVXPY needs 60 to 130 ms per LP
    decision before solving.
- **Limits.** Synthetic data only. One LP build took 10.25 ms against a 10 ms limit (`REVIEWS.md`).
- **Status.** **Recommended, owner to confirm.** Owner direction 1 asks for PuLP syntax unless it
  costs performance, and so far it does not. Confirm on the 49 real decisions (W3).

### #11 Solver protocol

- **Choice.** A thin protocol: standard form in, result record out, routing by problem class,
  optional verification, native warm state with arrays on demand.
- **Evidence** [M, L24, L25, `p1/x16`, `p1/x10`]:
  - it ties with direct HiGHS (4.5 % without verification, 8.1 % with);
  - it routes QP to Clarabel (HiGHS 2.6x slower, inexact duals) and integer problems to SCIP
    (HiGHS 9.5x slower on one problem);
  - verification caught two wrong "optimal" answers;
  - a NaN cost hangs HiGHS without an input check;
  - the basis checkpoint is 7 kB and resume is bit-equal; a cold restart differs by 6.8e-8.
- **Limits.**
  - Not run on real decisions.
  - SCIP holds the interpreter lock (`REVIEWS.md`, worker C), so its place in FT and prebuilt use
    is unchecked.
  - scipy and highspy are missing from almcore's requirements (`w7` §1a).
- **Status.** **Recommended, owner to confirm** with #10. Run the 49 real decisions (W3), and
  check SCIP under 3.14t.

### #12 BEL solve tolerance and numerical solves

- **Choice.** The best-estimate funding solve runs to 1e-7 relative on the funding amount, with a
  warm-started bracket allowed.
- **Options.**
  - f10's stopping rule: 1 currency unit. That is about 1.8e-6 relative at the base BEL
    (x ≈ 545,900) but 1.1e-5 at the forward valuations at v = 120 (x ≈ 90,000 to 92,800)
    [I, from `w15` `summary.json` x values].
  - A 1e-7 solve.
  - A warm start of the bracket from the base BEL.
- **Evidence.**
  - f10's answer is 9.4e-7 relative above the least feasible amount [M, `n2` "The tolerance"].
  - A secant to 1e-7 needs 8 trials. Dropping the verification trial keeps f10's digits with 7.
  - Warm start [M, `w15` §3, `warm_vs_cold.json`, `summary.json`]:
    - trials over the 11 stress valuations go from 91 to 76 (like for like: the measured
      effect);
    - x changes by up to 1.85e-6 relative;
    - batch time: **no gain is established.** WL-A: 3.50 s cold (5 runs, load 1.57 to 1.69)
      against 3.53 s warm (5 runs, load 1.24 to 1.30), no gain. WL-B: 3.65 s cold (5 runs, load
      1.76 to 1.81) against 3.30 s warm (3 runs, load 1.18 to 1.22), at different load and run
      counts, so not like for like.
  - W0's stand-in scenarios hit the 8-trial cap in 9 of 13 solves; W14 raised the cap to 16
    (`w0`, `w14` item 7).
- **Limits.** The workload figures use f10's solver and tolerance (cold start), under contract
  (a).
- **Status.** **Decided** by the owner, 2026-12-09 (D2, "Further owner decisions, 2026-12-09"):
  the owner answered "Agreed" to the recommendation that the best-estimate funding solve run to
  1e-7 relative. The warm start is admissible under it, since exact bits are not required (a
  consequence, not part of what was put to the owner).
  - Still to do: adopt the 1e-7 secant (with warm start) in the batch runner and re-run the
    workloads under it, with the plain order (#29); time warm against cold in one campaign at
    the same load.

### #13 Trials of a nested solve

- **Choice.** Trials are items `Run[p, b]`. The solver runs in Python over them.
- **Evidence.**
  - A trial costs 32.9 ms at 5,000, item 0.14 ms [M, `w15`].
  - All batch valuations are bit-equal to the same valuation alone [M, `w14` Correctness].
- **Status.** **Decided.**

### #14 Liability link

- **Choice.** One-way: per scenario item, the liability collect is read as a typed array, with no
  Python per month.
- **Evidence.**
  - 0 interpreter calls per month from the link [M, `n3`].
  - The link is held per path item in the base model (`w0`: `liab_res`, `pay_vec`).
  - Liability cost per scenario at 5,000 [M, `w15` summary]:
    - 0.023 s for the base;
    - 0.004 s for a rate stress, on the shock axis;
    - 0.2 ms when shared by an asset-only stress.
  - Liability package load is 0.25 s per process.
- **Limits.**
  - 14 policies only. The lite liability collect at 1,050 policies takes 0.181 s [M, `w7` §5].
  - Liabilities at forward dates use the base flows from month v: they are not re-projected in
    force at v (`w14` item 4).
- **Status.**
  - **Decided** for the one-way link.
  - The in-force re-projection at a forward date is **Open**: see "Gaps" below.

### #15 Liabilities reacting to assets

- **Choice.** None.
- **Options.**
  - Liability Spaces inside the asset package, with items kept alive month by month.
  - A native per-month gather (c3, size M).
  - A cross-package `.pxd` (size M).
- **Evidence.**
  - A collect cannot do it (`n3` Limits).
  - Cross-item calls in Python cost about 100 ns each: 8,400 a run at 14 policies, 630,000 at
    1,050 (`n3`).
  - PC2: a compiled liability block stepped from a host with the credited rate as a step input
    gives equal values, at 0.83 to 0.85 µs per step call. This is a toy [M, `pc2`].
- **Status.** **Open** (D5).
  - Smallest experiment: the W9 spike. A coupled case of 14 policies kept alive with the
    crediting rate read from the asset month. With the reaction off it must equal the one-way
    run. Time per month and memory per policy.

### #16 Single market source

- **Choice.** One market layer that belongs to neither side (owner decision D1, 2026-12-09).
  - Scenario input is plain arrays: curves, spreads, FX and fixings by month.
  - One market object per scenario is built from them.
  - Shocks and stresses are defined once, on that layer.
  - Assets read it through kernels (a typed object, `NMarket`, built from the arrays). Liability
    Market Cells become a thin reading layer over the same arrays: they read array rows, not
    the asset side's object.
  - The DV01 model's own ESG stays only as one supplier of arrays, and for its existing test.
  - Design note: `M2-market-layer.md`.
- **Options.**
  - (1) The asset-side MarketContext or W15's `NMarket` feeds DV01's Market Cells (size S to M).
    This is direction (1) of `n3`, and what Milestone I's adapter did.
  - (2) DV01's ESG feeds MarketContext (size L).
  - (3) A neutral layer, chosen: (1)'s mechanics, with the arrays, not either side's object, as
    the source. Shocks move to the layer.
- **Evidence.**
  - The two sources agree to 2 ulp on path 0 only. On G2++ path 1, the policies' projection
    differs from the linked vector by up to 16.5 % a month [M, `n3` Element 11].
  - In WL-C [R, `w15/batch_w15.py:91-98`; M, `w15` `summary.json`]:
    - captured outers k = 0, 1, 2 carry their own captured liability flows;
    - generated outers carry book 0's, that is path 0's, captured liability flows;
    - no liability is projected: the liability package is not loaded (6 µs), and forward
      valuations re-discount fixed base flows. WL-C's figures are assets only.
    - The W14 and W15 records say the outers use the path-0 liability; that is wrong for the
      captured outers (records unchanged; this note corrects them).
  - W15 now builds the kernel's market natively from scenario arrays (`NMarket`), which makes
    direction (1) the natural feed [R, `w15` §1].
- **Limits.**
  - Not built.
  - Shock definitions differ today:
    - DV01 key rates are 12 tenors of 12 to 240 months, on annual rates (`dv01_sec/market.py`);
    - marketlib key rates are 2, 5, 10, 20 and 30 years, on the zero nodes (`shocks.py`);
    - W14's liability stresses shift the liability's own curve on its shock axis, not the asset
      scenario (`w14/build_liab14.py`).
- **Status.** **Decided (direction), not yet built** (D1).
  - It still blocks WL-C with liabilities and any stochastic linked run.
  - Work: the design note (written), then the liability Market Cells reading the shared object,
    then WL-C re-run with liabilities on stochastic paths. Sizes are in `M2-market-layer.md` and
    `M2-remaining-work.md`.
- **Designed, not built.** The reading layer (`n3`: `Market.price` = `df_month`, `rate` =
  `annual_rate_months`, as Milestone I's adapter did in `core/model/cells_market.py:120-150`),
  and the shock mapping in `M2-market-layer.md`.

### #17 Market and scenario input

- **Choice.** Scenarios enter as plain arrays: zero curves `[601, 8, 601]`, FX `[601, 2]` and
  cash `[601, 2]`. Fixings, accrual and FX by month are derived from them. The generator is
  outside the library.
- **Evidence.**
  - Arrays are bit-equal to the capture for the base scenario [M, `w14` item 6].
  - Native set-up from arrays costs 0.007 s for the base, 0.041 s for a rate stress and
    0.015 s for an asset stress [M, `w15` §1].
- **Limits.** The generated outers are a stand-in annual random walk, not a calibrated ESG.
  `exp` and `expm1` are left to NumPy, whose AVX-512 versions are not libm's (`w15` §1). That is
  a cross-machine bit difference, acceptable under a tolerance contract [I].
- **Status.** **Decided** with #16 (D1): the array interface is the market layer's input.
  Generators are suppliers outside the library; the stand-in random walk stays a test supplier.
  - **Open conditions beside the decision** (`M2-market-layer.md`, Q4 and "Extension points"):
    - the array conventions for the liability side (annual against continuous compounding, the
      month grid of tenors) are written but untested;
    - the tenor grid for many scenarios (Q4): the monthly grid is about 23 MB per scenario
      [I], 23 GB for 1,000 outers held at once;
    - no equity index, volatility or inflation arrays, which the SEC products other than fixed
      annuities need;
    - no label of a scenario set as real-world or risk-neutral;
    - non-market stresses (lapse) sit outside the layer.

### #18 Path set-up, market and load

- **Choice.**
  - `Book[k]` holds the scenario-independent data, read only and shared.
  - `Path[p]` holds the scenario-dependent part: market, value table, liability link and start
    state.
  - Set-up is native from arrays.
- **Evidence.**
  - Per book [M, `w15` summary]:
    - 0.60 s and +264 MB at 5,000;
    - 0.54 s and +203 MB at 100;
    - of which `attach` takes 0.33 s, in Python.
  - The scenario item costs 0.007 to 0.041 s [M, `w15` §1].
  - Once per process, 0.50 to 0.54 s: imports 0.28 s and the liability package 0.25 s.
  - Without the `Book` split, every path on the same book would repeat 0.5 to 0.58 s and about
    250 MB [I, `w0`].
- **Status.** **Decided.** Plan D9 (the scope of the "Bermuda under 1 s" target) is superseded by
  section 0a.

### #19 Build and packaging

- **Choice.**
  - The liability package is built once.
  - The asset package is built against it.
  - clang −O0 for prototyping and −O3 for timing.
  - Kernels and compiled models are shipped as wheels per interpreter, with an ABI stamp.
- **Evidence.**
  - **Liability builds** [M, `n3`, `s0a`]:
    - lite liability 52.8 s at clang −O0, of which translation is 31.7 s;
    - lite liability 50.5 s at clang −O0 and 130.1 s at −O3, once;
    - asset rebuild after an edit 12.1 s (clang −O0) or 25.4 s (−O3).
  - **Results do not depend on the build.** They are bit-equal at every optimisation level, with
    gcc and clang (`s0a` §2).
  - **Wheels** [M, `w7` §1a]:
    - build times: almcore 21.4 s, k17 10.2 s, nkern 59.5 s (cp313);
    - they run without a compiler (`w7` §1c).
  - **Translation profile.** libcst metadata and walks are about half; three small changes gave
    no gain. Two M-sized changes would save about 5 s of 30 [I, `w7` §6].
  - **Base-model build.** 27.0 s at clang −O0 and 46.7 s at −O3 [M, `w0`]; the −O3 build was
    timed while the check suites ran, so it is high by an unknown amount.
- **Limits.**
  - Builds are not byte-reproducible (pickle ids; `w7` §1b).
  - There is no manylinux repair.
  - macOS and Windows are not testable here.
- **Status.** **Recommended, owner to confirm** (D6; list in `M2-platform-changes.md`).
- **Designed, not built.**
  - Translation speed-ups (a) and (b).
  - Split translation units (L).
  - The transitive incremental rule (M).

### #20 Parallelism and many scenarios

- **Choice proposed.** Parallel over whole valuations:
  - free-threaded threads where every dependency has an FT build;
  - forked processes after the shared set-up otherwise;
  - one fill thread per valuation.
- **Options.**
  - Threads with the GIL released.
  - Free-threaded Python.
  - Processes.
  - A scenario axis inside the kernels.
  - A native collect over path items.
- **Evidence.**
  - **Throughput at 5,000 instruments** in valuations per second, for 1/2/4 workers
    [M, `w15` §4, `par_summary.json`]:

    | Workers | W14 processes | W14 FT threads | W15 processes | W15 FT threads |
    |---|---|---|---|---|
    | 1 | 1.04 | 1.10 | 1.93 | 1.87 |
    | 2 | 2.21 | 1.70 | 3.17 | 3.86 |
    | 4 | 2.61 | 2.03 | 5.00 | **5.92** |

    The W14 columns are W14's code rerun in W15's campaign. Medians of 3 runs; the ranges at 4
    workers are W15 processes [4.36, 5.56] and FT threads [5.82, 6.23]. The rate covers the 24
    valuations only: the book and liability set-up is done once before the workers start.
  - **Spread, not load.** W14's own campaign gave 3.64/s for 4 processes against 2.61/s in the
    rerun of the same code with the same settings (`W14_TRIM=1`). The loads overlap (W14 2.35 to
    3.84, rerun 2.24 to 2.97), and W14's own 4-process runs span 2.24 to 3.64/s: the difference
    is spread between runs of the same code [M, `w14`, `w15` `par_summary.json`].
  - **Efficiency at 4 workers** (rate at 4 / (4 × median rate at 1)) [I]: processes 0.65 (0.57
    to 0.72 over the 4-worker runs), FT threads 0.79 (0.78 to 0.83).
  - **Why W14's threads lagged.** A `gc.collect()` after each release stopped every thread
    (putting it back gives 4.27/s), and Python-object set-up was contended [M, `w15` §4].
  - **Inside one process.** Fill threads give 1.6x at 4 [M, `w15` §2]. GIL threads do not scale:
    1.22 / 1.21 / 1.02 per second [M, `w14`].
  - **Memory**, W15 code for both [M, `w15` §6, `par_summary.json`, `extrapolation.json`]:
    - one FT process: 759 / 957 / 1,365 MB at 1/2/4 threads;
    - processes: about 401 MB shared plus about 194 MB per worker (worker peak above the shared
      set-up) at 4 workers, so about 1,180 MB for 4 workers [I];
    - FT processes: about 442 MB shared plus about 200 MB per worker at 4 workers.

    (An earlier version set W14's processes, 402 + 353 MB per worker, against W15's threads; that
    was not like for like.)
  - **Scenario axis in the kernel.** Not needed for throughput [I, `w14` implications].
  - **Order of sums.** The multi-worker liability collect was not reproducible; it now adds in
    coordinate order [M, `w15` §5].
- **Limits.**
  - The machine was shared: one core was held by another job, with load 1.4 to 4.2 at the start
    of the parallel runs. At 4 workers the fastest run of a configuration is 7 % (FT threads)
    to 35 % (FT processes) above the slowest; differences inside that spread are not effects.
  - Only 4 cores; 32 and 128 cores are not measured.
  - SCIP holds the GIL.
  - FT needs FT builds of almcore, the liability package and the model (`w14`).
- **Status.** **Recommended, owner to confirm.** It is new decision D11 in
  `M2-owner-decisions.md`, because it is a deployment choice.
  - Before free-threaded threads are deployed, the path-table guard of #3 is needed.
  - Smallest experiment for more cores: the W15 parallel campaign on a quiet machine with 16 or
    more cores.

### #21 Lock on locked-Space misses (c7)

- **Evidence.** Removing every lock changes nothing measurable [M, `w7` §5, `lock_time.jsonl`]:
  - full DV01, 1,050 policies: 6.725 against 6.717 s;
  - lite liability: 0.181 against 0.186 s.
- **Limits.** Both figures are single-worker runs, while the deployment is parallel (#20). At 4
  FT threads a valuation's fill is about 7 % and its solve about 10 % slower than at one
  (`w15` §4); that is not explained, and the lock was not tested as its cause.
- **Status.** **Recommended, owner to confirm: reject the change.** S0a's 6 % of instructions does
  not show in wall time with one worker.
  - Missing evidence: the lock's effect with several threads.
  - Smallest experiment: the lite liability collect and WL-A's 24-valuation parallel batch on 4
    FT threads, with and without the lock removal, in one campaign.

### #22 Outputs, detail on request, memory, checkpoints

- **Choice.**
  - Aggregates as month Cells by default.
  - Detail as K+ formula Cells (with #2) or kernel-row reads.
  - Checkpoints not chosen.
- **Evidence.**
  - Aggregates are already Cells, at under 1.5 % of a run: value by rating class, currency,
    encumbered value, cohorts and rows held [M, `w1`].
  - K+ detail at 5,000: one month in 26 ms and +39 MB; all months in 1.73 s and +279 MB
    [M, `w6` §4].
  - Kernel books and tables cannot be pickled [M, `w0` guards, `w6` §6].
  - Forward start (`k_open_from`) copies a run's state inside a process in 3 ms [M, `w14`].
  - Python-host checkpoint: 10 to 13 MB, restart bit-equal (L22).
- **Limits.** No native checkpoint, no restart into a new process, no output specification for
  the dashboard.
- **Status.**
  - Aggregates: **Decided**.
  - Detail: **Recommended** (with #2).
  - Checkpoints and outputs for a dashboard: **Open**.
  - Smallest experiment (W4 core): serialise a month's kernel state (cohorts, units,
    encumbrance, cash, collateral, registry) to arrays, restart into a new item in a new process,
    and check against an uninterrupted run.
- **Designed, not built.** The W4 brief. c4, lazy dense caches (made unnecessary in part by zero
  pages).

### #23 Platform changes

- **Choice.** See `M2-platform-changes.md`.
  - Adopt c2, zero pages, the incremental fix, the warning, the self-reference release, the
    deterministic collect, the ABI check and the wheels.
  - Reject the lock.
  - Defer the clear operation, translation speed-ups, the buffer view and typed References.
- **Status.** **Recommended, owner to confirm** (D6). Users would depend on the forks until the
  changes go upstream; that is the owner's call.

### #24 Assembly on the real library blocks

- **Choice.** Plain modelx (owner directions 5i and 5l).
- **Evidence.**
  - The base model is assembled with plain modelx (`w0`: `new_space_from_module`, ItemSpaces,
    References).
  - On stubs, inheritance, composition and `import_module` plus `copy` give identical numbers
    live and exported (L29 to L31).
  - Compiled models take inheritance only through export, which flattens it (L30, read from
    documentation).
- **Limits.** Not confirmed on the library blocks (almcore libraries, frameworks); only on the
  base model, which is one author's assembly.
- **Status.** **Decided** (owner directions 5i and 5l), with an open condition: confirmation on
  the real blocks. It is counted as Decided.
  - Smallest experiment for the condition: W11. Assemble the base model from library block modules with `bases=`.
    Compile through export, and check live, exported and compiled against W0's checks.

### #25 A user adds a regular instrument type

- **Status.** **Open.** W10 not done.
  - The provisional option is both a kernel under #3's contract and a numpy fallback.
  - Exported Python on kernel wheels is a no-compiler path at 1.5x the compiled repeat at 5,000
    [M, `w7` §1c].
  - Smallest experiment: W10's regular instrument added by a worker who built nothing, both
    ways, with core files unchanged.

### #26 Irregular assets

- **Status.** **Open.** It is untouched in Milestone II. The supplier contract is from
  Milestone I (ABS only). Smallest experiment: a second irregular asset with no core edit (W10).

### #27 Collateral, derivatives, cash

- **Choice.** Keep Milestone I's design, generalised in the kernel to any number of currencies and
  netting sets (C < 16, NS < 16 in the kernel; NS < 8 in the Cells).
- **Evidence.** Bit-equal on 14 tapes [M, `w1`].
- **Limits.** Only C = 2 and NS = 3 are exercised. CSA threshold and minimum transfer are not
  implemented.
- **Status.** **Recommended, owner to confirm.**
  - The threshold and minimum transfer are **Open**. Smallest experiment: a fixture with a third
    currency and a CSA threshold (W10).

### #28 Credit events and accounting basis

- **Choice.** Book value and realised gains are built in this milestone. Defaults, downgrades and
  amortised cost are a written design for the next milestone (owner decision D4, 2026-12-09,
  confirmed in "Further owner decisions, 2026-12-09").
  - Basis: the owner's answer "Agreed with recommendation" answers the recommendation put to the
    owner in the session that day: "Build book value and realised gains, because your stated
    objective includes earnings and because seasoned purchases are already in scope. Leave
    defaults and downgrades as a written design for the next milestone." It replaced the plan's
    earlier default (lot identity only, not built) (`../PLAN-M2.md`, last section).
- **Options.**
  - Book value kept per lot (kernel row) at its purchase price, relieved at that price on sale or
    maturity.
  - Book value as a weighted average per instrument (simpler; changes realised gains).
  - Lot identity only, no accounting (the plan's earlier default, replaced by the recommendation
    the owner agreed to).
- **Evidence.**
  - Lot identity is carried natively: cohort ids, each row's stable origin, encumbrance per row
    [M, `w1`]. **No purchase price is held per row**: a per-row purchase-price field must be
    added.
  - A merge keeps the nonzero rows of its parts, each pointing at its source row
    [R, `w1` W1a "Merges"]. So a price array per row, carried as encumbrance is, would survive
    merges without any rule [I].
  - Sales take units by row, pro rata or by priority over lots [R, `w1` W1b], so each lot's
    relief would be known once the lot carries a price [I].
  - The Python prototype kept lots at purchase price; the book value roll-forward held to
    ≤ 2.4e-15 [M, `p1/x17` lines 249-265]. The native book does not yet.
- **Limits.** Nothing is built natively. The FX basis of book value for foreign-currency lots is
  not stated.
- **Status.** **Decided** (scope). Not built.
  - Design and size: `M2-remaining-work.md`, "Book value and realised gains".
  - The accounting basis details (lots relieved as the existing sale logic takes units; FX at
    purchase or at current rate) are a new owner confirmation, D14 in `M2-owner-decisions.md`.

### #29 Numerical contract

- **Choice.** Contract (b): a library-defined plain order, with no BLAS and no set-order
  emulation.
  - It is bit-reproducible across runtimes (live, exported, compiled) on one machine [M, `w0`,
    `w6`]. Across worker counts it is expected to be [I: plain order has no thread-dependent
    BLAS], but not measured: every parallel run was under (a) (`kreal.pyx` line 84 picks (a)
    when OpenBLAS is found).
  - It is checked against Milestone I by tolerance and the accounting identities.
  - Contract (a) is a test mode only.
- **Options.**
  - (a) Milestone I's order: OpenBLAS `ddot` found by path, CPython set order, an FMA chain, and
    CPython 3.12+ compensated `sum`.
  - (b) Plain order.
- **Evidence.**
  - **Size of the difference.** Plain order differs from (a) by at most 2.3e-14 relative in
    value and never changes a plan branch on 14 tapes [M, `w1` "Order emulation"].
  - **Cost of (a).** 193 lines of emulation and two platform ties, but no time: repeat 0.114
    against 0.126 s [M, `w1`].
  - **Thread dependence of (a).** It depends on the OpenBLAS thread count once a merged cohort
    passes 10,000 rows: 1 ulp off and 2.5x slower with 4 threads [M, `w1` W1a].
  - **All forms under (b).** All three forms are bit-equal to one plain reference. Against (a):
    value 2.8e-14, cash 6.7e-14, need up to 1.7e-11 relative [M, `w6` §1].
  - **Plain mode on the base model.** It is bit-equal across live, exported and compiled
    [M, `w0` "Both numerical modes"]. The BEL at 5,000 differs by 1.5e-15 relative.
  - **Portability of (a).** The OpenBLAS lookup by path blocks portability under (a), and in
    `kbook` under (b) until a fallback is added [M, `w7` §1b]. W15 added it: plain order is used
    when NumPy has no bundled OpenBLAS [M, `w15` §5].
  - **The owner's clarification** on reproducing a past run, given as a platform-selection
    criterion: "results of an older version of a model can be reproduced later, to within a
    tolerance ... Exact bits are not the requirement" (`../NEEDS.md`).
- **Limits.**
  - Under (b), bits are not established across machines: libm, and NumPy's `exp` in scenario
    set-up.
  - The W14 and W15 workloads ran under (a), with OpenBLAS present.
  - No tolerance per quantity has been set.
- **Status.** **Decided** by the owner, 2026-12-09 (D8, "Further owner decisions, 2026-12-09").
  The owner answered "Agreed with recommendation" to the recommendation put to the owner: a
  library-defined plain summation order, results checked to a stated tolerance, Milestone I's
  exact order kept only as a test mode. (The recommendation's words are the orchestrator's; the owner's answer is the
  agreement.)
  - Consequences still to do: re-run the workloads under (b), since every timing in this
    milestone was measured under (a); and state the tolerance per quantity.
  - Proposal for the tolerance [I, from the observed differences above: at most 2.3e-14 in value,
    1.7e-11 in the funding need]: relative 1e-10 on balance-sheet quantities and accounting
    identities, and the solve tolerance (1e-7 relative, D2) on the BEL.

### #30 Public interface a user sees

- **Status.** **Open** (design note W13 not written).
  - The base model's keys are `Book[k]`, `Path[p]` and `Run[p, b]`, with b a float amount (`w0`).
  - The References a user sets are `inputs` and `books` through `attach`.
  - Smallest step: the note, listing shipped Space and Cell names, item keys and References, read
    against the W0 model.

### #31 Item lifecycle and memory release

- **Choice.**
  - Delete items after use; they are freed by reference count.
  - Release a book item after its last outer.
  - Set `MALLOC_MMAP_THRESHOLD_=131072` on glibc.
- **Evidence.**
  - Deleting a run item frees its kernel book [M, `w0`].
  - A self-reference (`self.PathS = self`) kept deleted path items in a cycle with about 130 MB
    of table. Fixed in modelx-cython 2ff4ea4, which is 87 lines with a test [M, `w15` §6; R, git].
  - Without the mmap threshold, WL-A at 5,000 peaks at 1,151 MB and keeps 1,207 MB at the end
    [M, `w15`, `mem_nothreshold.jsonl`].
  - With it, the peaks are 613 MB (A), 606 MB (B) and 833 MB (C) [M, `w15`].
- **Limits.** The allocator setting is an environment variable. It is untested on other systems.
- **Status.** **Decided.** The clear operation is deferred (#5).

### #32 Time grid other than monthly

- **Status.** **Open** (design note).
  - `DPM = 365.25 / 12` is fixed in the kernel, and months are integers.
  - Forward valuations use absolute months on the book's date grid (`w14`).
  - Smallest step: the note.

### #33 Instrument and position data model

- **Status.** **Open** (design note).
  - W0's `BookData` holds read-only instrument data and cash-flow schedules (117.3 MB at
    5,000), per-row attributes, candidates and pools.
  - These were built for the run, not published as a schema.

### #34 Operation with no C compiler

- **Choice proposed.** Prebuilt kernel and model wheels per interpreter. Exported Python or live
  modelx on kernel wheels is used where formulas change.
- **Evidence.** Repeat at 5,000 [M, `w7` §1c]:
  - compiled 32.0 ms;
  - exported 46.6 ms;
  - live 302 ms.

  Such a user cannot compile, widen ranges, or run on another interpreter. The clean environment
  had the fork's modelx 0.33.0 wheel; released modelx and modelx-cython were not tried
  (`M2-platform-changes.md`, "What runs on released versions").
- **Status.** **Recommended, owner to confirm.** The numpy fallback (#25) is not built.

### #35 Testing, debugging and versioning

- **Status.**
  - **Decided** for versioning: the ABI and interpreter check at import (74bf872, 111 lines with
    test) [M, `w15` §5; R, git].
  - **Open** for the rest (design note).
    - Captures serve as fixtures today. Guards replaced two `noexcept` segfaults (`n1`, `n2`).
    - No checked debug build exists.
    - CI without valgrind is not set up.

### #36 Revaluation under a shock at a node

- **Choice proposed.** W14's mechanism: a derived scenario that shares the base before v and is
  rebuilt from v, and a run opened from the outer run's state at v−1 by one kernel call
  (`k_open_from`, `state_mv`).
- **Evidence.**
  - An inner run at the outer's amount reproduces the outer's later months exactly, with 0
    differing months at v = 12, 60 and 120 [M, `w14`, `check_fwd_5000.json`].
  - A forward stress costs 0.29 to 0.34 s at 5,000 after W15 [M, `w15` summary].
- **Limits.**
  - The simple policy only.
  - Rate shocks are parallel.
  - Liabilities are not stressed or re-projected forward.
- **Status.** **Recommended, owner to confirm.** The liability side goes with the gaps below.

## Cross-cutting: the three workloads and what is shared

| Workload | Batch measured | Shared across valuations | Paid per valuation |
|---|---|---|---|
| WL-A capital at one date | base, ir_up, ir_down, spread, fx, lapse_up (6) | process (imports, liability package); book item; for asset stresses, the base table's unchanged rows; for the liability stress, the whole base scenario item | scenario item (native); table fill (rate stress: all of it); 8 to 9 trials |
| WL-B forward balance sheet | outer path 0; v = 12, 60, 120; base, spread, fx (9) | as A; the outer's scenario item and table for forward base valuations; contexts before v; one date grid | start state (3 ms); fill from v−1; trials over v..599 |
| WL-C outer scenarios | 5 outers (3 captured, 2 generated on book 0), B at v = 60, 120 (30) | process; book per captured outer (released after its last outer) | outer run; forward valuations as B. **No liability projection**: captured liability flows only, liability package not loaded |

Figures are in `../experiments/m2/RUNTIME-BUDGET.md`.

Simplifications that bound every figure (`w14` items 1 to 7):
- simple policy only;
- stresses unverified against the regulation, with parallel rate shifts;
- one-way liability link, 14 policies;
- generated scenarios that are a stand-in random walk;
- forward valuations on base liability flows;
- WL-C, and every extrapolation to 9,000 or more valuations built on WL-B and WL-C, contains no
  liability projection: its figures are assets plus re-discounting of fixed liability flows;
- contract (a) arithmetic (the decided contract is (b), D8).

## Gaps that remain (not covered by any built model)

| Gap | Register row | What exists | What is missing |
|---|---|---|---|
| Rule and optimiser policies inside the native model | #9, #10, #11 | Python-host figures; tapes replayed natively | Any native decision by rule or LP; batch cost |
| Liabilities in force re-projected at a forward date (D12) | #14, #36 | Base flows from month v | Liability state at v (Actual roll-forward; `s0a` liteA, 397 Cells, 142.2 s build at gcc −O0) |
| Single market layer (decided, D1) | #16, #17 | Asset market from arrays (`NMarket`); DV01's own `Market` and ESG; two sources equal on path 0 only | The liability reading layer; shocks defined once; WL-C re-run with liabilities on stochastic paths (`M2-market-layer.md`) |
| Book value and realised gains (decided, D4) | #28 | Lot identity in the native book; Python prototype (`p1/x17`) | Price per lot in the kernel book; book value and realised gains outputs |
| Liabilities reacting to assets | #15 | One-way link; PC2 toy | Coupled month loop |
| Outputs, detail and checkpoints in native form | #22 | Aggregates as Cells; K+ on W6's model | Native checkpoint and restart; output specification for a dashboard |
| Extensibility by a user | #25, #26, #27 | Kernel contract; wheels | A user-added instrument, both ways; a second irregular asset |
| Assembly on real library blocks | #24 | Base model only; stubs | The real blocks, compiled through export |
| Stresses as a regulator defines them | WL-A | Parallel shifts | The stress list (plan section 0a, "To define in W14"). D13 sets no performance target ("No target, evaluate results") |
| Liability projection in the outer-scenario workload | #14, #16 | Captured flows in WL-C | A liability projection per outer and per forward valuation (market layer, R1; D12) |
