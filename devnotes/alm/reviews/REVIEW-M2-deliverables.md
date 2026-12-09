# Review of the Milestone II deliverables (independent reviewer, 2026-12-09)

Scope: `decisions/M2-architecture.md`, `experiments/m2/RUNTIME-BUDGET.md`,
`decisions/M2-market-layer.md`, `decisions/M2-platform-changes.md`,
`decisions/M2-owner-decisions.md`, `decisions/M2-remaining-work.md`, checked against
`PLAN-M2.md`, `NEEDS.md`, the experiment records under `experiments/m2/` and their raw result
files and driver code. Nothing was rebuilt or re-timed. Line numbers are those of the files as
they stand on 2026-12-09.

**Verdict.** Not ready to go to the owner as the first gate as they stand. Two blockers concern
what the owner is recorded as having decided; both are text corrections, not new work. After
those two and the majors M1 to M3 are corrected, the set can go. The measured figures are
overwhelmingly traceable (about 110 checked, 9 mismatches, none of them in a headline
throughput figure).

---

## Blockers

### B1. Orchestrator text presented as the owner's ruling on D8 and D2; #29 and #12 marked "Decided" on it

- **What is wrong.** The owner's recorded answer to D2 and D8 is only "Superseded in part by the
  owner's clarification that reproducibility means re-running an older model to within a
  tolerance, not exact bits". The sentences "A library-defined plain summation order checked to
  tolerance is sufficient; emulation of Milestone I's arithmetic order remains only as a test
  mode" and "The solve runs to its stated tolerance" are in the **"What follows"** column, which
  is the orchestrator's consequence, not the owner's words. The deliverables quote them as the
  owner's ruling and mark the rows Decided by the owner.
  - The owner's clarification in `NEEDS.md` (lines 117-122) is framed as a platform-selection
    criterion, "a qualitative assessment ... not something to measure in a pilot". It does not
    by itself choose contract (b), and it says nothing about a solve tolerance or warm start.
- **Evidence.**
  - `PLAN-M2.md` line 506 (owner's answer vs What follows columns; table header line 501-502).
  - `M2-architecture.md` lines 44-46 (summary "Decided by the owner"), 814-816 (#29 Status,
    quoted as owner's), 466-469 (#12 "Decided in principle by the owner ... 'The solve runs to
    its stated tolerance.'").
  - `M2-owner-decisions.md` lines 99-103 ("Owner's ruling." with the quote), line 65 ("Owner's
    ruling: 'The solve runs to its stated tolerance'").
- **Correction.** Quote only the owner's words (the clarification). Mark #29 and #12
  "Recommended, owner to confirm" (or "Decided by the orchestrator following the owner's
  clarification", explicitly labelled), and put D8 and D2 back in the owner-decision list as
  confirmations: (b) as library contract with (a) as test mode; solve to a stated tolerance with
  warm start admissible. Adjust the "Decided: 18" count (line 66) accordingly.

### B2. D4 recorded as the opposite of the only recorded recommendation

- **What is wrong.** The owner's answer to D4 is "Agreed with the recommendation". The plan's
  recorded recommendation/default for D4 is "Lot identity as W1 carries it; book value and
  realised gains **not built**; walk-through only" (it notes v9 had proposed building them and
  "the owner can restore it"). The "What follows" column, and every deliverable, records the
  outcome as "book value and realised gains are built in this milestone". Either the owner meant
  some other recommendation (none is cited) or the decision is recorded backwards. The
  justification "lots already carry purchase price" is also false by the deliverables' own text.
- **Evidence.**
  - `PLAN-M2.md` line 368 (D4 default: not built) vs line 505 (What follows: built).
  - `M2-owner-decisions.md` lines 90-94 ("Owner's words: 'Agreed with the recommendation.'"
    followed by "built ... lots already carry purchase price").
  - `M2-architecture.md` lines 41-42 and 757-758, 763 ("the plan's fallback, now overruled"),
    775 ("Nothing built natively"); `M2-remaining-work.md` section 3 (a new per-row price field
    is required).
  - `experiments/m2/w1` records carry cohort ids, origin and encumbrance per row; no purchase
    price per row natively.
- **Correction.** Do not start R2 (book value) on this record. Put D4 to the owner as an
  explicit either/or: (i) plan default, lot identity only, walk-through; (ii) build book value
  and realised gains (size from `M2-remaining-work.md`). Delete "lots already carry purchase
  price" everywhere; replace with "the Python prototype kept lots at purchase price; the native
  book does not yet".

---

## Majors

### M1. The decisions-and-funding cost (12.95 ms of a 32.9 ms trial) is mis-explained, the comparison with W6 is not like-for-like, and #7 is marked Decided with an owner condition unmet

- **What is wrong.**
  - Architecture #7 (lines 345-348) and RUNTIME-BUDGET §3 set W15's 12.95 ms against W6's
    1.71 + 1.97 ms (+2.1 ms trade cash, 5.8 ms) and attribute the gap to "W6's simpler state".
    The code and raw data do not support that attribution:
    - `kreal.pyx` timer `tm[1]` accumulates `k_none`, `k_plan`, `k_fund` and `k_decide`;
      `_k_fund2` walks every row of every held cohort, including zero-unit rows, twice when
      s > 0. Its cost scales with book rows (54,294 at 5,000) times funding months.
    - Per-trial raw data (`w15/.../time_w15_A.jsonl`, process 1): dec+fund 9.3 ms on the first
      over-funded trial (b0 = 583,978), 12.4 to 20.3 ms on near-BEL and infeasible trials, 3.4
      to 5.8 ms on the lapse trials. The 12.95 ms is a median over heterogeneous trials (range
      3.4 to 27.8 ms in `summary.json`).
    - W6's 5.8 ms is one repeat run at run-0's amount with 60 funding months on the `kbookb`
      kernel. N2 trials on N1's state cost about 33 ms per trial (0.229 s / 7), the same as
      W15's 32.9 ms; W1 on the real 30.5k-row state gives dec+fund about 5 ms per run on a
      replayed tape. So "simpler state" is not what separates the figures; amount, number of
      funding months, kernel, and native decide versus replay are.
  - Direction 5e/5f asks that decisions and funding take "no noticeable time". 12.95/32.9 =
    39 % of a trial is noticeable; #7 is nonetheless marked Decided without stating the unmet
    condition.
- **Evidence.** `M2-architecture.md` 339-360; `RUNTIME-BUDGET.md` §3; `w6/RECORD.md` 239-247;
  `w15` `summary.json` trial parts; `time_w15_A.jsonl`; kernel `kreal.pyx` timers.
- **Correction.** Replace the "simpler state" explanation with the stated differences (amount,
  funding months, kernel, decide native vs replayed). Report dec+fund per trial with funding
  months and rows scanned, not a median. Status of #7: "Decided as the rule; the cost condition
  of 5e/5f is not met (39 % of a trial)". Make remaining-work R5 a diagnosis first (zero-row skip
  in `_k_fund2`, one pass instead of two), with an expected gain stated as [I].

### M2. The parallel figures: one conflict mis-explained, one non-conflict reported as a conflict, the process-versus-thread memory comparison not like-for-like, no uncertainty on the extrapolation efficiency

- **What is wrong.**
  - RUNTIME-BUDGET line 243 explains W14's own 4-process 3.64/s against the W15 rerun's 2.61/s
    by "The load differed". Both used the same code and `W14_TRIM=1` (`par_w14.py`
    `setdefault`). Loads overlap (W14 own 2.35 to 3.84, rerun 2.24 to 2.97), and W14's own
    4-process runs span 2.24 to 3.64/s. The difference is run-to-run spread, not load.
  - RUNTIME-BUDGET line 66 calls W14's serial 5.86 s against the rerun's 5.64 s a "Conflict".
    5.64 s is inside W14's own range [5.30, 5.99]: it is noise.
  - The memory comparison that supports D11 uses **W14 code** for processes (402 MB shared +
    353 MB per worker) against **W15 code** for free-threaded threads (1,365 MB). W15's own
    process runs give about 401 MB shared plus about 194 MB per worker at 4 workers, and
    RUNTIME-BUDGET §5 uses 194 MB per worker in its extrapolation. The table thus disfavours
    processes and contradicts §5.
  - W15 4-process throughput ranges 4.36 to 5.56/s (median 5.00, loads 2.5 to 3.7). The
    extrapolation uses efficiency 0.649 (processes) and 0.792 (FT threads) as point values; the
    4-process range alone implies 0.57 to 0.79. The "18 % lower with FT" (RUNTIME-BUDGET line
    261, owner-decisions line 183) is from the efficiency ratio; the median rates 5.92 vs 5.00
    give 15.5 %.
  - The architecture summary (lines 30-32) puts serial 1.7 to 2.5 valuations/s (book set-up
    included) beside 5.92/s parallel, which excludes book and liability set-up (shared before
    fork) and uses a 24-valuation batch.
- **Evidence.** `RUNTIME-BUDGET.md` 61-66, 220-262; `M2-architecture.md` 30-32, 650-662;
  `M2-owner-decisions.md` 172-185; `w14` and `w15` `par_summary`; `par_w14.py`, `par_w15.py`.
- **Correction.** Replace "The load differed" with "spread between runs of the same code; W14's
  own 4-worker runs span 2.24 to 3.64/s". Drop the serial "conflict". Use W15's process memory
  (about 401 MB + 194 MB per worker) in the D11 table, `M2-architecture.md` 656 and
  RUNTIME-BUDGET 226. Give the extrapolation a band from the measured ranges and say "about
  15 to 18 %". State in the summary that the parallel rate excludes set-up.

### M3. WL-C and the extrapolation to 330,000 valuations contain no liability computation; the "linked runs valid on path 0 only" framing does not describe WL-C

- **What is wrong.**
  - `batch_w15.py` `plan()`: captured outers k = 0, 1, 2 use book k with liabilities `'cap'`
    (their own captured flows); generated outers use book 0 and path 0's captured liabilities.
    The liability package is not even loaded in WL-C (5e-6 s). Forward valuations use base
    flows. The 12.90 s, the 90.7 s per outer and the 9,000 / 33,000 / 330,000 extrapolations are
    therefore asset-only plus re-discounting of fixed flows.
  - The architecture summary (line 63) and owner-decisions line 60 say linked runs are "valid on
    path 0 only"; WL-C does not use the linked model at all, so it is not valid on path 0
    either as a linked run.
  - W15 `RECORD.md` line 321 and W14 `RECORD.md` line 37 say the outers use the path-0
    liability; that is wrong for captured outers (RUNTIME-BUDGET lines 145-148 has it right).
- **Correction.** Label WL-C and every extrapolation "assets with captured liability flows;
  no liability projection". Add the expected liability cost per outer as [I] (RUNTIME-BUDGET
  §6 already has 0.023 s per scenario at 14 policies) with the policy-count scaling. Fix the
  W14/W15 record wording (or add a correction note; records are owned by their authors).

### M4. Conclusions stronger than the workload scope

- **What is wrong.** All workload figures are for the simple policy, 14 liability policies,
  parallel shifts, a stand-in scenario generator and a shared 4-core machine. W3 (rule and
  optimiser policies) was not run. Yet the architecture states the stack is settled and that
  there is "no Python per month (also on rule tapes)"; #9 to #11 (rule and optimiser layer,
  solver protocol) are recommended on synthetic data only. The rule-tape claim rests on replay
  of decisions, not native decide.
- **Correction.** Add one line to the summary: "stack choices #2 to #6 are tested on the simple
  policy only; rule and optimiser policies (W3) may change #6 and #7". Mark #10/#11 evidence
  as synthetic in the owner-decisions table.

### M5. Several "Decided" rows rest on weaker evidence than the status says

- **#3 kernel contract.** W10 not done; the path table is mutable (cursors, scratch memo) and is
  safe only because runs hold the GIL; there is no guard. Under free-threaded threads (the
  recommended parallelism) a shared path item would race. W15's parallel campaign never shared
  a path item across threads (`par_w15.py`: lapse runs share their copy's base path item on the
  same worker), so the hazard was not exercised.
- **#4 kernel technology.** Wheels built for this glibc only; macOS and Windows untested.
- **#6 valuation table.** The adoption rule (200 MB) fails at 30k rows (502 MB virtual, about
  390 MB resident, W1); and the comparison is first vs repeat, not table vs no table.
- **#21 lock (c7).** Rejected on single-worker evidence (6.725 vs 6.717 s) while parallel is the
  deployment; the +7 to 10 % at 4 threads is not explained.
- **#2.** The owner's D3 words cover the measure; C was never run on the real state and K+ not
  on the base model.
- **#17.** Grid question Q4 is open in the market note.
- **Correction.** Status "Decided, with open condition: ..." for each; add the path-table guard
  to remaining work before any free-threaded deployment.

### M6. Market layer: product coverage and measure labelling

- **What is wrong.** The layer carries rates, spreads, FX and fixings. The representative SEC
  products in `NEEDS.md` (VA, FIA, RILA, IUL, VUL) need equity indices, volatility surfaces and
  inflation; none is designed. Non-market stresses (lapse) are not on the layer. No real-world
  vs risk-neutral measure label on a scenario set. The monthly grid costs about 23 MB per
  scenario (`zero[601, 8, 601]`), which at 9,000 outers is not addressed. Liability Market
  Cells read arrays, not "the same object" as stated.
- **Correction.** Add an "extension points" section (equity, vol, inflation; measure tag;
  non-market stress registry) and a memory line per scenario with the 9,000-outer total.

### M7. Platform dependency understated

- **What is wrong.** `M2-platform-changes.md` lines 49-55: "Without any fork change the library
  still runs: compiled models with the fork's earlier compiler (PLAT-1)". The fork's earlier
  compiler, `native_kernels` (aa2867b) and `bind` are themselves fork changes not upstream. D6
  in owner-decisions does not mention the PLAT-1 dependency. The plan's risk row asks the
  document to state what works on released modelx/modelx-cython; it does not.
- **Correction.** State plainly: on released versions, only live or exported modelx with kernel
  wheels runs (46.6 / 302 ms per run at 5,000); compiled models need the fork. Add PLAT-1 to D6.

### M8. Warm-start gain not like-for-like

- **What is wrong.** Batch B 3.65 → 3.30 s (architecture line 462, owner-decisions D2) compares
  5 cold runs at load 1.57 to 1.81 with 3 warm runs at load 1.18 to 1.22. Batch A warm 3.53 s
  against cold 3.50 s (no gain) is omitted.
- **Correction.** Quote both A and B, state run counts and loads, or say the time gain is
  unestablished; keep the trial count (91 → 76) as the measured effect.

---

## Minors

1. `M2-architecture.md` 176: "K is 7 to 18x faster in every part". W6 counters give 8.6x
   (decision+funding incl. trade cash), 9.9x (book update+trade cash), 17.5x (closing sums),
   32.7x (valuation+receipts, 228.6/6.99).
2. `M2-architecture.md` 188-189: "At W6's C/K ratio, a C trial would be about 0.47 to 0.49 s";
   that is C's absolute run time (467-487 ms). At the ratio 17.5x, 32.9 ms gives 0.58 s and an
   8-trial solve about 4.6 s.
3. `RUNTIME-BUDGET.md` 61: "W14's code was rerun at load 0.7 to 1.2, W15's at 1.6 to 1.7". Raw
   `loadavg_start`: rerun 0.69 to 1.73 (C keys 1.45 to 1.73), W15 1.33 to 1.83. The conclusion
   "gain understated" holds for A only.
4. 142.2 s liteA build (`M2-architecture.md` 918, `M2-owner-decisions.md` 196,
   `M2-remaining-work.md` 65) is gcc -O0 (`s0a` table header); other build figures quoted beside
   it are clang -O0 (52.8 s lite). Label the compiler.
5. `M2-platform-changes.md` 70 (and W7 record line 25): "53 lines with test"; W7 line 507 gives
   28 + 30 = 58.
6. `M2-owner-decisions.md` 117: "base valuation about 0.66 s" is arithmetic (1.258 − 0.598),
   labelled [M]; should be [I].
7. "1 unit, about 1.8e-6 relative" (`M2-architecture.md` 454, `M2-owner-decisions.md` 67) holds
   only at x ≈ 545k; at v120 (x ≈ 92k) it is 1.1e-5.
8. `RUNTIME-BUDGET.md` §3 "rest ≈ 2 ms" is a difference of medians of wide distributions; say so.
9. #29 (line 787): "(b) bit-reproducible across ... worker counts" was not measured under (b);
   all parallel runs were under (a) (`kreal.pyx` line 84 picks (a) when OpenBLAS is found).
10. W0's -O3 build 46.7 s was timed while check suites ran; not quoted with that caveat.
11. WL-A "0 unread" fill check covered 3 of the 5 stress kinds.
12. Counts line 66-70: Decided 18 includes rows whose own text says open for the rest (#1, #6,
    #8, #14); after B1, #12 and #29 move; and "#24 is decided by owner" in the Open list is
    contradictory.
13. `experiments/m2/STATUS.md` still shows W1 and W6 "running"; `HANDOVER.md` cites plan v9.
14. Market note cites the DV01 test as `tests/...` (relative); full path is
    `lifelib/libraries/uslib/tests/test_fixed_deferred_annuity_us_sec_dv01.py`.

---

## Figure mismatches (Part 1)

| # | Document, line | Stated | Source | Source file |
|---|---|---|---|---|
| 1 | M2-architecture 176 | K 7 to 18x faster in every part | 8.6x to 32.7x | `w6/RECORD.md` 239-260 (`results/parts_c1.json`) |
| 2 | M2-architecture 188 | "At W6's C/K ratio" 0.47-0.49 s per C trial | Those are C's absolute 467-487 ms; ratio gives 0.58 s | `w6/RECORD.md` §5, §7 |
| 3 | RUNTIME-BUDGET 61 | Rerun load 0.7-1.2, W15 1.6-1.7 | 0.69-1.73 and 1.33-1.83 | `w15` `summary.json` `loadavg_start` |
| 4 | RUNTIME-BUDGET 243 | 3.64 vs 2.61/s: "the load differed" | Same code and settings; overlapping loads; W14's own range 2.24-3.64 | `w14`, `w15` `par_summary`; `par_w14.py` |
| 5 | RUNTIME-BUDGET 66 | Serial 5.86 vs 5.64 s a conflict | 5.64 inside W14's own [5.30, 5.99] | `w14` summary |
| 6 | M2-architecture 656, RUNTIME-BUDGET 226, M2-owner-decisions 175 | Processes 353 MB per worker | W15 processes about 194 MB per worker (used in §5) | `w15` `par_summary` |
| 7 | M2-architecture 918, M2-owner-decisions 196, M2-remaining-work 65 | 142.2 s (no compiler) | gcc -O0 | `s0a/RECORD.md` table header |
| 8 | M2-platform-changes 70 | 53 lines with test | 28 + 30 = 58 | `w7` record line 507 |
| 9 | M2-owner-decisions 117 | 0.66 s [M] | Derived 1.258 − 0.598, [I] | `w15` `summary.json` |

Not counted as figure mismatches but misattributed or mis-stated: B1 quotes (PLAN-M2 506), B2
outcome (PLAN-M2 368 vs 505), "1.8e-6 relative" (minor 7), "18 %" (M2), WL-C liability wording
in W14/W15 records (M3).

---

## Checked and found correct

- **W15 `summary.json` against RUNTIME-BUDGET §2a-2c and the architecture summary.** A 5,000
  5.641 → 3.4985 s, 1.064 → 1.715 vals/s, 0.982 → 1.484 w/process, peak 778 → 613 MB; A 100
  2.372 → 1.015 s, 2.53 → 5.91, 557 → 396 MB; B 5,000 6.636 → 3.650 s, 1.356 → 2.466, 754 →
  606 MB; B 100 2.288 → 1.058; C 5,000 21.36 → 12.90 s, 1.404 → 2.325, 1,244 → 833 MB; C 100
  8.236 → 3.243.
- **Trial and parts.** Trial 42.1 → 32.9 ms; receipts 10.3 → 5.95; dec+fund 15.46 → 12.945;
  book update 13.5 → 11.32 ms; per month 68.1 → 53.4 µs; book 0.598 s +264 MB (100: 0.544 s,
  +203 MB); attach 0.334 s; rate stress 0.679 s (fill 0.342, solve 0.287, item 0.041, shock
  0.018, scenario arrays 0.014, receipts 0.014, liabilities 0.0039, release 0.0037); asset
  stress 0.432 s (fill 0.078).
- **Warm start.** 91 → 76 trials over 11 valuations; max relative change 1.85e-6.
- **Parallel medians.** W15 processes 1.93/3.17/5.00; FT threads 1.87/3.86/5.92; FT processes
  1.80/2.80/4.48; W14-code rerun 1.04/2.21/2.61, 1.10/1.70/2.03, 1.10/2.21/2.69; W14 own
  1.16/2.25/3.64 and 1.15/1.78/2.40; FT process memory 759/957/1,365 MB.
- **Extrapolation** (`extrapolation.json`, `extrap_w15.py`): 6.5/3.2/1.9 s; 9,000: 30 min /
  12 min / 87 s / 22 s; 33,000: 2.5 h / 58 min / 7.3 / 1.8 min; 330,000: 25 h / 9.7 h / 73 min /
  18 min; 90.7 s per outer; W14 brackets; efficiencies 0.649 and 0.792; 0.4 GB + 194 MB.
- **W6.** 27.8 / 48.2 / 487 ms; whole 1.190 / 1.384 / 1.848 s; 17.5 [15.2, 22.3];
  1.55 [1.44, 1.76]; item creation 1.1 / 16.5 / 19.4 ms; builds 20.8 / 31.5 / 41.9 s; memory
  15 / 66 / 144 MB; live C 8.3 s, 1.4 GB; MemoryError month 275 at 12 GB; 8 of 24 configs.
- **W7.** Zero pages C 19.7 → 0.02, K+ 22.6 → 1.07 ms, DV01 item 0.41 → 0.042 ms; repeat at 100
  C 33.0 → 16.2, K+ 24.0 → 2.6; 5,000 C 566 → 467, K+ 53.2 → 29.5; 32.0 / 46.6 / 302 ms;
  wheels 21.4 / 10.2 / 59.5 s; lock 6.725 vs 6.717, 0.181 vs 0.186; FT 121.4 → 39.2 ms, 3.1x;
  DV01 192 s clang -O0.
- **W1, W0, N2, N3, S0a.** 2.3e-14; 193 lines; 0.114 vs 0.126 s; OpenBLAS 4 threads 1 ulp,
  2.5x; 502 MB / 390 MB at 30k rows; 35 cpdef entries; first 0.424 s, repeat 0.0333 s; +63 MB;
  117.3 MB book arrays; 27.0 s build; 1.5e-15; 9 of 13 at cap; 9.4e-7; 8 trials; N3 50.5 /
  130.1, 12.1 / 25.4 s, 797-805 MB, 16.5 %, 2 ulp; liteA 397 Cells.
- **Contract (a) in the workloads** (`kreal.pyx` line 84; no `set_plain` in W14/W15 drivers) —
  the documents say so correctly.
- **Market note against code.** Price/rate adapter in `cells_market.py`; annual compounding
  shock z' = ln(e^z + w·size) and key-rate weights in `shocks.py` (lines 51-68) following
  `dv01_sec`; key tenors (2, 5, 10, 20, 30); DV01 1213.0078861005604 and CS01
  1532.7233241095673 with rtol 1e-10, atol 1e-7 in the DV01 test; CS01 difference 2.3e-10;
  `outer.py` cs01 is base flows re-discounted on Market(month+1, ...), as stated.
- **Drafter-reported conflicts resolved.** (1) WL-C liabilities: RUNTIME-BUDGET is right, the
  W14/W15 records are wrong (M3). (2) Contract (a): workloads ran under (a), as stated.
  (3) 12.95 vs 5.8 ms: not a state difference (M1). (4) W14 own vs rerun parallel and serial:
  run-to-run spread (M2).
- **M/I labels** are correct for every figure checked except minors 6 and the [M] on the
  architecture C-trial estimate (minor 2).

## Not checked

- modelx and modelx-cython commit contents and line counts beyond those quoted in W7
  (only 6669a87's line count was cross-checked).
- P0, P1, PC1, PC2, PC5 and N1 records in detail; `NATIVE-EXECUTION-ANALYSIS` and critiques
  other than plan v10 item m6.
- The `m2opt` optimiser code (#10, #11) and its synthetic tests.
- Liability model code beyond `outer.py` and the DV01 test constants.
- Effort sizes (S/M/L) in `M2-remaining-work.md` and `M2-market-layer.md` were read for
  consistency only, not estimated independently.
- No figure was re-measured; the per-trial analysis in M1 used W15's raw JSONL from one process.
- `devnotes/platform-study/` was not read, as instructed.

---

## Dispositions (orchestrator)

Applied 2026-12-09 to the six reviewed documents (`decisions/M2-architecture.md`,
`M2-market-layer.md`, `M2-platform-changes.md`, `M2-owner-decisions.md`, `M2-remaining-work.md`,
`experiments/m2/RUNTIME-BUDGET.md`), and kept consistent with `PLAN-M2.md`'s last section,
including "Further owner decisions, 2026-12-09". Figures changed were re-read from the raw files
the review cites. Status counts after the changes: **Decided 14, Recommended 13, Open 9** (36
rows).

| Finding | Disposition | What changed |
|---|---|---|
| B1 | Accepted, then overtaken | Only the owner's own words are quoted. The recommendation's text is labelled as the orchestrator's everywhere. After the review, the owner answered D8 ("Agreed with recommendation") and D2 ("Agreed": solve to 1e-7 relative) in "Further owner decisions, 2026-12-09", so #29 and #12 are **Decided** on those answers, with the recommendation quoted as the basis. Consequences stated: workloads to be re-run under plain order (R4); per-quantity tolerance still to state (proposal 1e-10 relative; 1e-7 on the BEL) |
| B2 | Partly | Premise not accepted: the owner's "Agreed with recommendation" answered the recommendation put that day ("Build book value and realised gains ... Leave defaults and downgrades as a written design for the next milestone"), which replaced the plan's earlier default; the owner has since confirmed it ("Agreed"). D4 stays Decided, quoting that recommendation as basis. Second half accepted: "lots already carry purchase price" removed; every document says the native book holds no purchase price, a per-row field must be added, and nothing is built natively |
| M1 | Accepted | #7 and RUNTIME-BUDGET §3 rewritten from `kreal.pyx` (`tm[1]` holds `k_none`, `k_plan`, `k_fund`, `k_decide`; `_k_fund2` scans every row incl. zero-unit rows, twice when s > 0) and `time_w15_A.jsonl` per trial (9.3; 12.4 to 20.3; lapse 3.4 to 5.8 ms; range 3.4 to 27.8). "Simpler state" removed; differences named (amount, funding months, kernel, native vs replayed decisions). #7 Recommended with "no noticeable time" marked NOT met. R5 is now a concrete cut (skip zero rows, scan once), estimate 5 to 8 ms a trial saved [I]. Funding months and rows scanned are not in the raw data; stated so |
| M2 | Accepted | "The load differed" replaced by run-to-run spread; serial "conflict" dropped. Memory made like for like (W15 processes about 401 MB + 194 MB per worker, about 1,180 MB at 4, against 1,365 MB FT threads). Extrapolation given an efficiency band 0.57 to 0.79, carried into every multi-core figure; "18 %" now "about 15 to 18 %". Summary says the parallel rate excludes set-up |
| M3 | Accepted | WL-C and every extrapolation of 9,000+ labelled "no liability projection (captured flows; package not loaded)" wherever they appear; WL-B described precisely (one projection on path 0 at t0, base flows re-discounted forward). Expected liability cost per outer added [I]: about 1.2 s (14 policies) or 9.4 s (1,050) against 90.7 s. Outers' liabilities corrected. The W14/W15 records were not edited (outside the six files); the documents carry the correction |
| M4 | Accepted | Summary and #1 scope everything to the simple policy, with other strategies' decisions replayed from recordings; the line "stack choices #2 to #7 are tested on the simple policy only; rule and optimiser policies may change #6 and #7" added. #10/#11 marked synthetic in a new owner-decisions table of rows to confirm |
| M5 | Accepted | #3, #4, #6, #21 now Recommended, each with missing evidence and smallest experiment. #2 and #17 kept Decided (owner decisions D3 and D1) with open conditions listed beside them. Path-table guard added to remaining work (R9) |
| M6 | Accepted | Market note section 10 "Extension points": equity, volatility and inflation (E1); real-world vs risk-neutral label (E2); lapse and other non-market stresses (E3); memory per scenario at large outer counts (E4), each with options. "Same object" corrected to "same arrays" |
| M7 | Accepted | Platform-changes summary and new section 8 state that nothing ran on released versions; compiled models need the fork (PLAT-1 `native_kernels` and compiler); live/exported ran only on the fork's modelx 0.33.0 wheel. Section 5 marks each PLAT-1 commit's use by the reference model. D6 lists the PLAT-1 dependency |
| M8 | Accepted | Warm-start batch gain no longer claimed: A 3.50 cold vs 3.53 warm (no gain) and B 3.65 vs 3.30 quoted with run counts and loads; trial count 91 → 76 kept as the measured effect |
| Minor 1 | Accepted | Parts ratios now 8.6 to 32.7x, with where K's trade cash is counted (dec+fund 8.6 or 13.5x, book update 9.9 or 11.9x) |
| Minor 2 | Accepted | C trial 0.58 s and 8-trial solve 4.6 s [I] |
| Minor 3 | Accepted, corrected further | Loads now 0.69 to 1.73 (rerun) and 1.33 to 1.83 (W15). "Gain understated" holds for A **and B** (rerun 1.20 to 1.59 vs W15 1.70 to 1.83), not A only; C's rerun was at the same or higher load |
| Minor 4 | Accepted | 142.2 s labelled gcc −O0 in all three documents |
| Minor 5 | Partly | `git show --stat 6669a87`: 53 insertions, 5 deletions; 28 and 30 are changed lines per file. 53 was right as insertions; the parenthetical now says so |
| Minor 6 | Accepted | 0.66 s marked [I] |
| Minor 7 | Accepted | 1 unit is 1.8e-6 at x ≈ 545,900, 1.1e-5 at v = 120 (x ≈ 90,000 to 92,800) |
| Minor 8 | Accepted | "Rest ≈ 2 ms" flagged as a difference of medians |
| Minor 9 | Accepted | (b) bit-equal across worker counts marked expected, not measured |
| Minor 10 | Accepted | W0's −O3 46.7 s carries the check-suite caveat |
| Minor 11 | Accepted | Fill check covered 3 of WL-A's 6 valuations |
| Minor 12 | Accepted | Counts recomputed; #24 counted Decided with an open condition; #22, #35 counted Open with their settled parts named |
| Minor 13 | Not applied | `STATUS.md` and `HANDOVER.md` are outside the six documents this edit may touch |
| Minor 14 | Accepted | Full path `lifelib/libraries/uslib/tests/test_fixed_deferred_annuity_us_sec_dv01.py` |
| Fig. 1 | Accepted | As minor 1 |
| Fig. 2 | Accepted | As minor 2 |
| Fig. 3 | Accepted | As minor 3 |
| Fig. 4 | Accepted | As M2 |
| Fig. 5 | Accepted | As M2 |
| Fig. 6 | Accepted | 194 MB per worker (W15) in architecture #20, RUNTIME-BUDGET §4 and D11 |
| Fig. 7 | Accepted | As minor 4 |
| Fig. 8 | Partly | As minor 5: 53 insertions is correct; wording fixed |
| Fig. 9 | Accepted | As minor 6 |

Also added at the orchestrator's request: a "Comparability" paragraph near the top of
`M2-architecture.md` listing the comparisons that are not like for like; D13's answer ("No
target, evaluate results") applied, with proposed batch targets removed and results reported as
they are.
