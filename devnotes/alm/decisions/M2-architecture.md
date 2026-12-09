# Milestone II: architecture choices for the asset, portfolio and optimisation libraries

Written 2026-12-09 from the records, as plan version 11 section 1 item 1 asks. It replaces the
16-component skeleton. One entry per row of the choice register (`../PLAN-M2.md` section 3, rows
#1 to #36), updated for what was learned after version 11 was written:
- records W1, W6, W0, W7, W14 and W15;
- the owner's clarifications in `../NEEDS.md`;
- the owner decisions taken on 2026-12-09, recorded at the end of `../PLAN-M2.md`: D3, D1, D4,
  D2 and D8 in part, and D9 superseded.

Scope: these are choices **on the current stack** (modelx, modelx-cython, Cython kernels). The
platform itself is being reconsidered in a separate pilot (`../NEEDS.md`, "What is open"); nothing
here pre-empts that.

## Summary (a reader can stop here)

- **What is settled on this stack.** The projection runs as compiled modelx Cells, one set per
  month, that call Cython kernels natively. No Python runs per month (W0 callgrind, also on the
  rule tapes). Per-instrument asset state lives in the kernel; the month-level balance sheet
  stays as Cells. The model is three kinds of item: `Book[k]` (shared, scenario-independent),
  `Path[p]` (one scenario), `Run[p, b]` (one run or solve trial). Deleted items free their memory.
  Scenarios enter as plain arrays and are set up natively. The liability link is one way. Kernels
  and compiled models ship as wheels that run with no C compiler. The lock on cache misses is
  rejected.
- **What the three workloads cost now** (5,000 instruments, one process, one core, simple policy
  only) [M, `w15`]:
  - capital at one date: 6 valuations in 3.50 s;
  - forward balance sheet: 9 valuations in 3.65 s;
  - outer scenarios: 5 outers carrying 30 valuations in 12.90 s.

  That is 1.7 to 2.5 valuations per second, against 1.1 to 1.4 before W15. On 4 workers,
  free-threaded threads reach 5.92 valuations/s and processes 5.00/s. Both are lower bounds,
  because the machine was shared.
- **Decided by the owner on 2026-12-09** (`../PLAN-M2.md`, last section).
  - **#2, D3.** Per-instrument asset state lives in the kernel. The comparison is "kernel
    including integrated call to it from the model": 27.8 ms against 487 ms per run at 5,000
    (W6). Formula-backed per-instrument Cells on request are kept as the transparency route.
  - **#16 and #17, D1.** One market layer that belongs to neither side.
    - Scenarios arrive as plain arrays, with one market object per scenario.
    - Shocks and stresses are defined once, on that layer.
    - Assets read it through kernels; liability Market Cells become a thin reading layer.
    - Designed in `M2-market-layer.md`; not yet built.
  - **#28, D4.** Book value and realised gains are built in this milestone; defaults and
    downgrades are a written design for the next.
  - **#29 and #12, D8 and D2 in part.** A library-defined plain summation order checked to
    tolerance. Emulation of Milestone I's arithmetic order stays as a test mode only. The solve
    runs to its stated tolerance.
- **Recommended, owner to confirm.**
  - #20: parallelism over whole valuations.
  - #10 and #11: the optimiser layer and the solver protocol (tested on synthetic data only).
  - #19, #23, #27, #34 and #36.
- **Open.** These need work that has not been done:
  - #9: rule and optimiser policies inside the native model (all workload figures are for the
    simple policy);
  - #15: liabilities reacting to assets;
  - #22: checkpoints and detail in native form;
  - #24: assembly on the real library blocks;
  - #25 and #26: extensibility by a user;
  - #30, #32, #33 and #35: design notes.

  Gaps in the workloads themselves are also open:
  - liabilities in force are not re-projected at a forward date;
  - the single market layer is decided but not built, so linked runs are valid on path 0 only;
  - stresses are unverified against the regulation.
- **Counts:**
  - Decided: 18. Of these, #1, #6, #8 and #14 are decided for what was built (the simple policy,
    the state rules, the one-way link) and open for the rest. #16 and #28 are decided as
    direction or scope and not yet built.
  - Recommended, owner to confirm: 8 (#10, #11, #19, #20, #23, #27, #34, #36).
  - Open: 10 (#9, #15, #22, #24, #25, #26, #30, #32, #33, #35). #24 is decided by owner
    direction but unconfirmed on the real blocks; #35 is open apart from its ABI check.
- **The largest remaining costs per valuation** (5,000 instruments, after W15):
  - the value-table fill under a rate stress (0.34 s);
  - the solve (0.27 to 0.31 s for 8 to 9 trials, of which decisions and funding are 13 of the
    33 ms per trial);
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
  - The three workloads run this way end to end [M, `w14`, `w15`].
- **Limits.** Decisions of the rule and optimiser runs are replayed from tapes recorded in
  Python (`w1`, "What remains open"). No native model decides by a rule or an optimiser.
- **Status.**
  - **Decided** (owner direction 5j) for the simple policy.
  - For the rule and optimiser policies, the confirmation goes with #9 (Open).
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
  - **Parts.** By counters, K is 7 to 18x faster in every part except the month layer, which is
    the same text in both forms [M, `w6` §5].
  - **Item creation after W7's zero pages.** K+ "cost of detail" was the dense-flag memset at
    item creation. With zero pages [M, `w7` §2, `results/zpcost.jsonl`]:
    - K+ repeat: 24.0 → 2.6 ms at 100 and 53.2 → 29.5 ms at 5,000. K is 27.8 ms in W6's
      campaign, so K+ now costs about what K costs.
    - C repeat at 100: 33.0 → 16.2 ms. At 5,000: 566 → 467 ms, with overlapping ranges.
  - **Small books after W7** [I]. K at 100 is 2.3 ms (`w6`), so C/K on the run at 100 falls from
    about 13x (W6: 30.1 against 2.3 ms) to about 7x (16.2 against 2.3 ms). This mixes two
    campaigns.
  - **In a batch, the run is paid per trial.**
    - A K trial is 32.9 ms at 5,000 on the real state [M, `w15` §3].
    - At W6's C/K ratio, a C trial would be about 0.47 to 0.49 s, and an 8-trial solve about
      3.8 s against 0.27 s [I: `w6` C run 487 ms × 8, against `w15` solve 0.274 s]. W6's C was
      built on N1's simpler state, so this is an estimate.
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
    it is met at 17.5x [M, `w6` §7]. The owner settled D3 on the run, as called from the model. Plan section 0a says that for a batch the run is the relevant
    ratio, because fixed costs are paid once. The owner's clarification supports this:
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
  - The path table holds mutable cursors and a scratch memo. Two threads must not run items of
    the same path at once, and no guard enforces this (`w0`, "Not done, limits"). W14 and W15 ran
    distinct path and run items per thread.
  - Out-of-range indices from direct Python calls are not guarded (`n2` §2).
  - No user outside the project has written a kernel (W10 not done).
- **Status.** **Decided** for the contract. The path-item threading rule needs a guard: a
  per-path busy flag in the kernel, size S [I].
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
    29.9 ms) [M, `w7` §1c].
  - NumPy 2.2.6 in place of 2.5.5 still runs bit-equal; the kernels use no NumPy C API
    [M, `w7` §1b].
- **Limits.**
  - Wheels are for this machine's glibc: there is no manylinux repair.
  - macOS and Windows are untested.
  - Numba was not tried in Milestone II.
- **Status.** **Decided** for the current stack. The kernel technology is part of the platform
  question that the separate pilot reopens.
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
    0 unread under WL-A [M, `w15` §2, `fill_read_A_5000.json`; `n2`].
  - **Fill cost.** 0.34 s in one thread at 5,000. In 4 threads it is 0.205 s, only 1.6x
    [M, `w15`, `fill_threads_5000.json`].
  - **Reuse.** Asset stresses reuse the base table: fill 0.335 → 0.078 s, bit-equal. Rate
    stresses cannot reuse it, because every discount factor changes [M, `w15` §2].
  - **The v9 adoption rule** (at least 30 % less per repeat at no more than 200 MB per path).
    - Met at 5,000 rows: repeat 0.033 against first 0.424 s; the filled table adds +63 MB
      resident (574 MB virtual) [M, `w0` "Shared and per item"].
    - Not met on 30k-row books: the value table there is up to 502 MB virtual and about 390 MB
      resident [M, `w1` "Memory"].
  - **Seasoned candidates** make decisions 5x dearer (L19, Python host).
- **Limits.**
  - The rule and optimiser analytics table (L35, Python host: rule decisions 5.11 → 1.60 s) is
    not built natively.
  - Memory of large books is not reduced: leg values could be dropped, or the table stored
    month-major (`w1`).
- **Status.**
  - **Decided** for the simple policy.
  - **Open** for the rule and optimiser analytics table (with #9) and for memory at 30k rows.
    The smallest experiment for memory: drop leg values from the table on the `0_fixed` tape and
    measure resident memory.
- **Designed, not built.** A duration-based shifted table as a proxy for rate stresses. It is not
  exact; saving about 0.34 s per rate stress [I, `w14` Sharing].

### #7 Simple rebalancing and funding

- **Choice.** Fixed proportions with top-up at decisions. Pro-rata funding is the default of
  every policy, and the priority sale is kept as an option.
- **Evidence.**
  - T-3 is met on the Python host up to 50k rows and 10k candidates (E29, `p1/f8`).
  - Natively on the real state, decisions and funding cost **12.95 ms of a 32.9 ms trial** at
    5,000 (W14: 15.5 of 42.1 ms) [M, `w15` §3, kernel counters].
  - On W6's simpler state, decision plus funding was 1.71 + 1.97 ms plus trade cash 2.1 ms
    [M, `w6` §5].
  - The priority sale over lots is built natively and bit-equal (`w1` W1b).
- **Limits.**
  - Owner direction 5f asks that decisions and the rest of the loop take "no noticeable time".
    Per trial, decisions and funding are now the largest part at 5,000.
  - Zero-unit rows are still iterated in the funding passes (`n2` "Not done").
- **Status.** **Decided** (owner directions 5c and 5e). The time is reported, not hidden: the
  remaining per-trial cost is in `../experiments/m2/RUNTIME-BUDGET.md` section 6.
- **Designed, not built.** Compacted passes over held rows only. Under contract (b), compacting
  no longer changes the bits through OpenBLAS blocking [I].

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
  - The owner's reproducibility standard is now tolerance (`../NEEDS.md`). The second branch is
    therefore acceptable.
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

- **Choice.** A solve to a stated relative tolerance (proposal: 1e-7), with a warm-started bracket
  allowed.
- **Options.**
  - f10's stopping rule: 1 currency unit, about 1.8e-6 relative.
  - A 1e-7 solve.
  - A warm start of the bracket from the base BEL.
- **Evidence.**
  - f10's answer is 9.4e-7 relative above the least feasible amount [M, `n2` "The tolerance"].
  - A secant to 1e-7 needs 8 trials. Dropping the verification trial keeps f10's digits with 7.
  - Warm start [M, `w15` §3, `warm_vs_cold.json`]:
    - trials over the 11 stress valuations go from 91 to 76;
    - x changes by up to 1.9e-6 relative;
    - batch B goes from 3.65 to 3.30 s.
  - W0's stand-in scenarios hit the 8-trial cap in 9 of 13 solves; W14 raised the cap to 16
    (`w0`, `w14` item 7).
- **Limits.** The workload figures use f10's solver and tolerance (cold start).
- **Status.** **Decided in principle** by the owner, 2026-12-09 (D2 superseded in part): "The
  solve runs to its stated tolerance." Exact bits are no longer the standard, so the warm start
  is admissible.
  - Still to do: state the tolerance. Proposal: 1e-7 relative on the funding amount [I, from
    E19's 9.4e-7 and the 1.9e-6 warm-start drift above].
  - Smallest experiment: workload A at 5,000 with the 1e-7 secant and warm start, timed against
    the current solve. No campaign: a single quiet run is enough to adopt it.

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
  - Assets read it through kernels. Liability Market Cells become a thin reading layer over the
    same object.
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
  - In WL-C [M, `w14` item 4; R, `w15/batch_w15.py:91-98`]:
    - generated outers carry book 0's captured liabilities;
    - captured outers carry their own captured liabilities.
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
  - Open within it: the array conventions for the liability side (annual against continuous
    compounding, the month grid of tenors) are written in `M2-market-layer.md` but untested.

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
  - **Base-model build.** 27.0 s at clang −O0 and 46.7 s at −O3 [M, `w0`].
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

    The W14 columns are W14's code rerun in W15's campaign.
  - **Why W14's threads lagged.** A `gc.collect()` after each release stopped every thread
    (putting it back gives 4.27/s), and Python-object set-up was contended [M, `w15` §4].
  - **Inside one process.** Fill threads give 1.6x at 4 [M, `w15` §2]. GIL threads do not scale:
    1.22 / 1.21 / 1.02 per second [M, `w14`].
  - **Memory** [M, `w15` §6, `w14` parallel]:
    - one FT process: 759 / 957 / 1,365 MB at 1/2/4 threads;
    - processes: 402 MB shared plus about 353 MB per worker at 4 workers (W14 code).
  - **Scenario axis in the kernel.** Not needed for throughput [I, `w14` implications].
  - **Order of sums.** The multi-worker liability collect was not reproducible; it now adds in
    coordinate order [M, `w15` §5].
- **Limits.**
  - The machine was shared: one core was held by another job, with load 1.5 to 4.2 during the
    parallel runs. 4-worker figures are lower bounds.
  - Only 4 cores; 32 and 128 cores are not measured.
  - SCIP holds the GIL.
  - FT needs FT builds of almcore, the liability package and the model (`w14`).
- **Status.** **Recommended, owner to confirm.** It is new decision D11 in
  `M2-owner-decisions.md`, because it is a deployment choice.
  - Smallest experiment for more cores: the W15 parallel campaign on a quiet machine with 16 or
    more cores.

### #21 Lock on locked-Space misses (c7)

- **Evidence.** Removing every lock changes nothing measurable [M, `w7` §5, `lock_time.jsonl`]:
  - full DV01, 1,050 policies: 6.725 against 6.717 s;
  - lite liability: 0.181 against 0.186 s.
- **Status.** **Decided: rejected.** S0a's 6 % of instructions does not show in wall time.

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
- **Status.** **Decided** (owner direction). Confirmation on the real blocks is **Open**.
  - Smallest experiment: W11. Assemble the base model from library block modules with `bases=`.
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
  amortised cost are a written design for the next milestone (owner decision D4, 2026-12-09).
- **Options.**
  - Book value kept per lot (kernel row) at its purchase price, relieved at that price on sale or
    maturity.
  - Book value as a weighted average per instrument (simpler; changes realised gains).
  - Lot identity only, no accounting (the plan's fallback, now overruled).
- **Evidence.**
  - Lot identity is carried natively: cohort ids, each row's stable origin, encumbrance per row
    [M, `w1`].
  - A merge keeps the nonzero rows of its parts, each pointing at its source row
    [R, `w1` W1a "Merges"]. So a price array per row, carried as encumbrance is, survives merges
    without any rule.
  - Sales take units by row, pro rata or by priority over lots [R, `w1` W1b], so each lot's
    relief is already known.
  - The Python prototype kept lots at purchase price; the book value roll-forward held to
    ≤ 2.4e-15 [M, `p1/x17` lines 249-265].
- **Limits.** Nothing built natively. The FX basis of book value for foreign-currency lots is not
  stated.
- **Status.** **Decided** (scope). Not built.
  - Design and size: `M2-remaining-work.md`, "Book value and realised gains".
  - The accounting basis details (lots relieved as the existing sale logic takes units; FX at
    purchase or at current rate) are a new owner confirmation, D14 in `M2-owner-decisions.md`.

### #29 Numerical contract

- **Choice proposed.** Contract (b): a library-defined plain order, with no BLAS and no set-order
  emulation.
  - It is bit-reproducible across runtimes (live, exported, compiled) and worker counts on one
    machine.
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
  - **The owner's standard.** "Results of an older version of a model can be reproduced later,
    to within a tolerance ... Exact bits are not the requirement" (`../NEEDS.md`).
- **Limits.**
  - Under (b), bits are not established across machines: libm, and NumPy's `exp` in scenario
    set-up.
  - The W14 and W15 workloads ran under (a), with OpenBLAS present.
  - No tolerance per quantity has been set.
- **Status.** **Decided** by the owner, 2026-12-09 (D8 superseded in part): "A library-defined
  plain summation order checked to tolerance is sufficient; emulation of Milestone I's
  arithmetic order remains only as a test mode."
  - Still to do: state the tolerance per quantity, and run the workloads under (b) once.
  - Proposal [I, from the observed differences above]: relative 1e-10 on balance-sheet
    quantities and identities, and the solve tolerance on BEL.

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

  Such a user cannot compile, widen ranges, or run on another interpreter.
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
| WL-C outer scenarios | 5 outers (3 captured, 2 generated on book 0), B at v = 60, 120 (30) | process; book per captured outer (released after its last outer) | outer run; forward valuations as B |

Figures are in `../experiments/m2/RUNTIME-BUDGET.md`.

Simplifications that bound every figure (`w14` items 1 to 7):
- simple policy only;
- stresses unverified against the regulation, with parallel rate shifts;
- one-way liability link, 14 policies;
- generated scenarios that are a stand-in random walk;
- forward valuations on base liability flows.

## Gaps that remain (not covered by any built model)

| Gap | Register row | What exists | What is missing |
|---|---|---|---|
| Rule and optimiser policies inside the native model | #9, #10, #11 | Python-host figures; tapes replayed natively | Any native decision by rule or LP; batch cost |
| Liabilities in force re-projected at a forward date (D12) | #14, #36 | Base flows from month v | Liability state at v (Actual roll-forward; `s0a` liteA, 397 Cells, 142.2 s build) |
| Single market layer (decided, D1) | #16, #17 | Asset market from arrays (`NMarket`); DV01's own `Market` and ESG; two sources equal on path 0 only | The liability reading layer; shocks defined once; WL-C re-run with liabilities on stochastic paths (`M2-market-layer.md`) |
| Book value and realised gains (decided, D4) | #28 | Lot identity in the native book; Python prototype (`p1/x17`) | Price per lot in the kernel book; book value and realised gains outputs |
| Liabilities reacting to assets | #15 | One-way link; PC2 toy | Coupled month loop |
| Outputs, detail and checkpoints in native form | #22 | Aggregates as Cells; K+ on W6's model | Native checkpoint and restart; output specification for a dashboard |
| Extensibility by a user | #25, #26, #27 | Kernel contract; wheels | A user-added instrument, both ways; a second irregular asset |
| Assembly on real library blocks | #24 | Base model only; stubs | The real blocks, compiled through export |
| Stresses as a regulator defines them (D13) | WL-A | Parallel shifts | The stress list (plan section 0a, "To define in W14") |
