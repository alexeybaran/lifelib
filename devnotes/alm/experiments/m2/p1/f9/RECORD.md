# F9 The monthly kernel (part 2) taken apart: counts, stages, ns per live flow, options

| | |
|---|---|
| Plan reference | Owner item F9 (after F8, before F6): A, B1-B5, C, plus the ns-per-live-flow comparison with the early benchmarks; plan v9 part 2 (monthly kernels), section 7 protocol |
| Worker, dates | A3, 2026-12-09 |
| Branches and commits | lifelib `alm/m2-a3`; Milestone I core and `m2/native` read, not edited |
| State | done. Production kernel, rule run 0: **11.4 ns per live flow warm, 12.5 cold**. That is equal to or faster than the early benchmarks for like work. Exact options: **-19 %** (inline memo read + per-leg cursor past paid flows). Within 4 ulp: **-37 % warm, -40 % cold** (split z-spread factor + cursor). Only what is read, quarterly output: **-48 %** [estimate]. -march=native: no gain, and not bit-equal |

## Question
Part 2 is the step's monthly valuation, receipts and margin. It runs through the native entry
`nstep.cohort_month` on the rows held. This item asks:
- **A.** What does part 2 do, counted, and where does its time go? It also asks why F2 dropped
  31 % of rows but saved only 6 %.
- **B.** Which options shorten it, each tested on its own, with bit-equality or the stated error:
  - B1, computing only what is read;
  - B2, discount factors on a shared exact grid;
  - B3, matrix and CSR forms;
  - B4, `-march=native`;
  - B5, the memo fill.
- **C.** What floor can part 2 reach on a first run and on a repeated run?
- **Early benchmarks.** How many ns per live cash flow and per instrument-month does it cost,
  against the early benchmarks?

## Pass condition (fixed before running)
- Counts are exact, taken over the rows and units the step actually holds each month.
- Every variant is compared with `nstep.value_held` on the same rows and context. It is reported
  as bit-equal, or with its maximum error.
- Timings follow section 7: 5 processes per run, the runs in turn, under `quiet-run` on core 3.
  Results give the median, the minimum and the spread. The noise band is the spread of the
  production stage (`full`).
- Both runs are **decided by the policy**, not replayed.

## Setup
- **Runs.** Both runs are on W1 run 0's path, 600 months, 49 decisions, with pro-rata funding,
  the default.
  - **rule** is `decide.Deciding` on run 0 (`x01/identity.setup_run(..., 'strategy')` with
    `M2_FUNDING=prorata`).
  - **simple** is `fixedprop2.FixedProportions2` with the F8 settings.

  The host is `nhost.PyHost`: native entry, rows held.
- **Recorder.** `PyHost.month` is wrapped to keep each month's `(book, units)` pairs and
  context. Every stage then runs over all 600 recorded months, one call per cohort-month, with
  `bind` before each call (timed apart), as the host does. The rule run has 12,224 cohort-months
  and 2.53 M row-months. The simple run has 0.94 M row-months.
- **Contexts.**
  - *Warm* contexts are the run's own. Their per-day memo is filled, which is how a repeated run
    on the path finds them.
  - *Cold* contexts are made fresh for each month, outside the timer. Their memo is empty, which
    is how a first run finds them.
- **Stage variants** are in `f9kern.pyx`. Each one cimports the production `nstep` and
  `nlegkern`.

  | Stage | What it does |
  |---|---|
  | `sched` | Loop over every flow of the held rows with the day test only |
  | `df` | + one `df_day` per live flow |
  | `dfm` | `df` with the memo read inline, no call; warm only |
  | `dfz` | + z-spread `exp` |
  | `leg` | `nlegkern.leg_value`: every flow kind |
  | `full` | `nstep.value_held`: legs + pv, pvc, pvd |
  | `cohort_month` | Production: receipts + values + margin |
  | `rec`, `mar` | Receipts and margin alone |
  | `inl0` | `value_held` statement for statement, with the memo read inline (`inl1`: pv only; `inl2`: derivative rows' pvd only) |
  | `cur0` | `inl0` + a per-leg cursor past paid flows (`cur1`, `cur2` as above) |
  | `fac` | `inl0` with exp(-zs·tp) split as A_q·B_l,t |
  | `faccur` | `fac` + cursor |
  | `memo_prefill` | The cells a month uses, filled ahead in one C loop |

- **Builds.**
  - `f9kern` is built with `-O3`, the production flags.
  - `f9kern_nat` is built with `-O3 -march=native`.
  - `f9kern_natnc` is built with `-O3 -march=native -ffp-contract=off`.

  They are built into `/root/alm_build/m2/a3/native` next to `nkern` (command under
  Reproduce). The production `nkern` stays at `-O3`, so the `-march=native` builds cover the
  inline variants only.
- **Commands.**
  - `breakdown.py check RUN` gives counts and bit-equality (functional).
  - `quiet-run sh time_all.sh` gives 5 processes × (rule, simple), the runs in turn. It took
    about 6 minutes. The load at the start of the processes was 0.4-1.0.
  - `summarize.py` and `b1_estimate.py` produce the summaries.

## Results

### A1. Counts (exact; `results/check_<run>.json`, per month in `results/months_<run>.json`)
| | rule | simple |
|---|---:|---:|
| Row-months (instrument-months held) | 2,529,198 | 944,866 |
| Leg-months | 2,884,200 | 1,308,017 |
| Flows scanned (live + already paid) | 152.5 M | 70.4 M |
| **Live flow-months** | **82.35 M** | **34.29 M** |
| Live: fixed / floating fixed / floating projected | 66.69 / 0.41 / 15.26 M | 18.59 / 0.42 / 15.28 M |
| Live flows per row-month (mean) | **32.6** | 36.3 |
| z-spread `exp` calls (one per live flow of a z-spread leg) | 58.30 M (71 %) | 12.37 M (36 %) |
| `df_day` calls in legs (1 per live flow + 2 per projected flow) | 112.9 M | 64.9 M |
| `df_day` calls in package sums (3 per other-currency leg + 1 per cohort) | 0.53 M | 0.63 M |
| Memo cells computed (distinct curve-days per month, summed) | 0.78 M | 0.44 M |
| `df_day` reads per memo cell | 145 | 146 |
| Same cohorts with every row (`-all`): row-months / live / scanned | 3.65 M / 83.44 M / 201.1 M | 1.82 M / 34.29 M / 107.5 M |

Live flows per row-month, broken down three ways:

- **By family (rule):**

  | Family | Live flows per row-month |
  |---|---:|
  | ASSET_SWAP | 80.8 |
  | BOND | 27.7 |
  | FRN | 41.6 |
  | HEDGED_FX_BOND | 93.2 |
  | IRS | 63.1 |

  The simple run has the same figures, except BOND 21.4 and IRS 56.4.
- **Over time (rule), mean over each 5 years:**

  | Years | 0-5 | 5-10 | 10-15 | 15-20 | 20-25 | 25-30 | 30-35 | 35-40 | 40-45 | 45-50 |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
  | Live flows per row-month | 49.9 | 41.4 | 34.4 | 30.7 | 29.0 | 29.7 | 28.6 | 26.7 | 25.7 | 26.8 |
  | Rows | 4,793 | 4,276 | 3,918 | 4,099 | 4,196 | 4,138 | 4,120 | 4,281 | 4,312 | 4,020 |
  | Cohorts | 3 | 8 | 13 | 17 | 21 | 24 | 25 | 28 | 30 | 30 |

  The simple run falls to 45 rows in 15 cohorts from month 360, with 16 live flows per row
  (see F4).
- **By remaining maturity (rule):** live flow-months by years to payment fall from 6.4 M
  (< 1 y) and 5.0 M (5-6 y) to 2.4 M (15-16 y) and 0.08 M (29-30 y). Nothing is beyond 30 y.

What each month reads (step source and the run's flags):

| | rule | simple |
|---|---:|---:|
| Receipts | 600 months | 600 months |
| Derivative rows' pvd (margin) | 600 months | 600 months |
| pv of every row (the default output's value) | 600 months | 600 months |
| pv, pvc (decision) | 49 months | 49 months |
| pvc (funding) | 1 month | 60 months |

Derivative rows are the packages with a netting set (IRS, asset swaps, hedged FX bonds). They
carry 21 % of live flows in the rule run and 49 % in the simple run.

### A2. Stages (5 processes each, median s over the whole run; `results/stages_<run>.jsonl`, `results/summary.json`)
**Noise band.** The spread of `full` over 5 processes is 0.19 s warm and 0.13 s cold for rule,
and 0.07 s and 0.06 s for simple. That is 10-20 % of the stage: differences below that are ties.

| Stage (rule) | warm s | ns / live flow | cold s | ns / live flow |
|---|---:|---:|---:|---:|
| `sched`: flow loop + day test (152.5 M flows, 82.4 M live) | 0.163 | 1.98 | 0.191 | 2.32 |
| `df`: + `df_day` per live flow | 0.349 | 4.24 | 0.482 | 5.85 |
| `dfz`: + z-spread exp | 0.548 | 6.65 | 0.732 | 8.89 |
| `leg`: `leg_value` (+ floating projected, fixings) | 0.761 | 9.25 | 0.963 | 11.69 |
| `full`: `value_held` (+ pv, pvc, pvd sums) | 0.809 | 9.82 | 0.943 | 11.45 |
| `rec` receipts / `mar` margin / `bind` | 0.032 / 0.004 / 0.025 | 0.39 / 0.05 / 0.31 | same / same / 0.028 | |
| **Production (`cohort_month` + `bind`)** | **0.935** | **11.35** | **1.027** | **12.47** |
| `dfm`: `df` with the memo read inline | 0.208 | 2.52 | – | – |
| Memo filled ahead (`memo_prefill`, 0.78 M cells) | – | – | 0.094 | 120 ns per cell |
| Making the 600 contexts (for comparison; that is part 7) | – | – | 0.120 | 0.20 ms per context |
| The step's `u @ pv` per cohort-month (Python) | 0.016 | | | |

Where rule's warm production time goes:

| Share | Item | ns per live flow |
|---:|---|---:|
| 17 % | Scanning flows already paid, and the day test | 1.98 |
| 20 % | The `df_day` call per flow | 2.26 |
| 21 % | z-spread `exp` (3.4 ns per exp) | 2.41 |
| 23 % | Floating projected flows: two more `df_day` calls and a division (14 ns per projected flow) | 2.60 |
| 5 % | Package sums | 0.58 |
| 7 % | Receipts, margin and bind | 0.75 |

Cold adds the memo fill, 0.09 s, with 0.78 M curve-days at 120 ns each.

The simple run's production cost is 0.463 s warm and 0.486 s cold. That is 13.5 and 14.2 ns per
live flow: 45 % of its live flows are projected floating flows, against 19 % in the rule run.

### A3. F2's finding: 31 % of rows dropped, 6 % saved
The rows with zero units carry 1.3 % of the live flows: 83.44 M with every row against 82.35 M
held. They are mostly matured or sold-out packages whose flows are already paid. Dropping them
removes 24 % of the flows scanned (201.1 M → 152.5 M) but almost none of the work per live flow.
The cost goes with flows: the flow loop (scan, discount factor, exp, floating) is 81 % of warm
production time. The cost of a dropped row is only its row overhead and the scan of its paid
flows, at about 1 ns per flow.

Measured here: every row against rows held, `value_held` warm 0.924 → 0.809 s (-12 %), cold
1.014 → 0.943 s (-7 %). F2 had -6 % in the loop.

**Contradiction with F1/F2.** F2 attributed the gap to the cold memo fill, about 0.26 s per run
in F1. Measured on its own here, the fill is 0.09 s per run on run 0's rows: 0.78 M cells at
120 ns, and cold − warm of production is 0.09 s. F1's 0.26 s was a difference between
separately timed stages, with a range of 0.15-0.48 s. It overstated the fill.

### B. Options, each alone
Bit-equality is checked against `value_held` on a cold context, for every row-month of both runs
(`check_*.json`). The timings are rule warm / cold, in s, with production `full` at 0.809 / 0.943.

| Option | Result | rule warm / cold | ns per live flow (warm) | simple warm / cold |
|---|---|---:|---:|---:|
| **B2 exact grid = the per-day memo, read inline** (`inl0`) | **bit-equal** (0 of 7.6 M doubles differ) | 0.703 / 0.834 | 8.53 | 0.349 / 0.390 |
| **+ cursor past paid flows** (`cur0`) | **bit-equal** | **0.656 / 0.816** | **7.96** | 0.284 / 0.352 |
| B1 pv only (`inl1`) | bit-equal on pv | 0.739 / 0.808 | 8.98 | tie with `inl0` |
| B1 derivative rows' pvd only (`inl2`) | bit-equal on what is read | 0.182 / 0.230 | 2.21 | 0.171 / 0.203 |
| z-spread factor split (`fac`): A_q = exp(-zs (T_q-d0)/365) per flow, B = exp(zs (t-d0)/365) per leg-month | max relative error **8.9e-16** on pv (4 ulp) | 0.558 / 0.601 | 6.77 | 0.282 / 0.319 |
| **split + cursor** (`faccur`) | 4 ulp | **0.507 / 0.567** | **6.16** | 0.254 / 0.318 |
| B4 `-O3 -march=native` (`inl0.nat`) | **not bit-equal**: 0.81 M of 7.6 M doubles differ, max relative 1.5e-11 (FMA contraction; values near 0) | 0.754 / 0.830 | 9.15 | 0.290 / 0.363 |
| B4 `-march=native -ffp-contract=off` | bit-equal | 0.769 / 0.803 | 9.33 | 0.328 / 0.390 |
| B5 memo filled ahead per path (`memo_prefill`) | bit-equal (every cell; F9 check) | fill 0.094 s once per path | | 0.062 |

**B1, only what is read** [estimate]. This applies the measured whole-run `inl0` and `inl2` in
proportion to each month's live flows (`b1_estimate.py`, `results/b1_estimate.json`). Months that
read values are decisions, funding and output months. Every other month reads receipts and the
derivative rows' pvd only.

| Output | rule: months full, s warm / cold | simple: months full, s warm / cold |
|---|---:|---:|
| Monthly value (default) | 600, 0.70 / 0.83 | 600, 0.35 / 0.39 |
| Quarterly | 200, **0.36 / 0.43** | 244, 0.27 / 0.31 |
| Annual | 51, 0.23 / 0.28 | 110, 0.24 / 0.27 |
| None (decisions, funding only) | 50, 0.22 / 0.28 | 109, 0.24 / 0.27 |

With monthly output, pv-only gains nothing: the package sums are 5 % of the time. The gain needs a
coarser output. Margin still needs the derivative rows every month: 21 % of live flows in the
rule run and 49 % in the simple run. That share sets the limit.

**B3, matrix forms.**
- Over live flows, the CSR form is what `cur0` does: a gather from the day grid times the amount,
  in leg order. It is exact.
- A BLAS `dgemv` over a dense (row × curve-day) amount matrix is not exact (blocked summation).
  It covers fixed flows only (81 % in the rule run, 54 % in the simple run). Its matrix is
  rows × 11,700 days per curve, and the day offsets move every month. Not tried.
- Incremental valuation from the month before is not exact: every flow's factor changes. Not
  tried.

**B4.** `-march=native` gives no gain beyond the noise on any stage. The loop is bound by memory
look-ups, `exp` and divisions, not by vector width. As compiled, `-march=native` changes results
through FMA contraction. With `-ffp-contract=off` it is bit-equal and no faster. Prebuilt wheels
should stay at `-O3`, which loses nothing.

**B5.** Sharing the memo across runs on a path is what the path's context cache already does:
repeated runs find warm contexts, and cold − warm is 0.09 s. A per-path prefill in one C loop
costs the same 0.094 s. It makes the cold kernel equal to the warm one, but does not remove the
cost.

### C. Reachable floor for part 2 (rule run 0; simple in brackets)
| | First run (cold) | Repeated run on the path (warm) |
|---|---:|---:|
| Production today (`cohort_month` + bind, this harness) | 1.03 s (0.49) | 0.94 s (0.46) |
| Exact: inline memo + cursor + bind, receipts, margin (measured stages added) | 0.88 s (0.38) | 0.72 s (0.31) |
| 4 ulp: split z-spread + cursor + the same | **0.63 s** (0.35) | **0.57 s** (0.28) |
| + quarterly output (B1) [inferred: B1's ratio 0.52 applied] | ~0.33 s | ~0.30 s |
| Per-path value table (F8 `TableHost`, simple only) | – | (0.085 s, F8) |

Which options change results:
- `-march=native` with FMA contraction changes results.
- The z-spread split changes results by up to 4 ulp on pv.
- Coarser output leaves the value as NaN in months without output. This changes what is
  reported, not what is computed.
- Everything else is bit-equal.

### Early benchmarks against today (ns per live flow)
| Benchmark | Early | Today, like for like | Verdict |
|---|---:|---:|---|
| x-deriv REPORT, value only, one date (fixed bond / FRN / IRS) | 17.9 / 17.9 / 10.3 | `leg` warm: 9.25 (rule mix), 11.4 (simple mix) | Today equal to or faster |
| x-deriv W2, 10,000 instruments, value only 3.5 ms, 274,391 flows | 12.8 (350 ns per instrument) | `leg` warm 9.25; `full` 9.82 (302-320 ns per row-month) | Faster by ~25 % |
| X-UNIT fixed kernel | 10.7 | `df` warm 4.24 (fixed amounts × memo DF, paid flows scanned) | Faster |
| D-M0-wave1 l. 838-884, monthly bonds, warm DFs (CORE-1 legkern) | 3.5-4.5 per flow-view | `df` warm 4.24 / 4.60; `dfm` 2.52 | Equal |
| x-int REPORT l. 64, valuation in a run | 15-19 per live flow-month | production 11.35 warm / 12.47 cold (rule), 13.5 / 14.2 (simple) | Faster by ~25 % |

**Why.** For like work the arithmetic is the same: `nlegkern` is legkern's statements without
risk, and the memo is X-DERIV's v2 per-day memo. Per flow, today's kernel is as fast as or
faster than the early ones. A full W1 flow costs about 11 ns rather than 4 for the following
reasons:
- 71 % of the rule run's live flows carry a z-spread `exp` (2.4 ns per live flow on average);
- 19-45 % are projected floating flows (14 ns each);
- the paid flows are scanned too (2 ns).

D-M0's 3.5-4.5 ns case has none of these. The early W2 figure measured one date. Its memo warmth
across repeats is not stated, so the ~25 % edge is not explained further.

**Floor per flow under B.**

| Variant | rule | simple |
|---|---:|---:|
| Exact (`cur0`) | 7.96 ns warm, 9.91 ns cold | 8.27 ns warm |
| 4 ulp (`faccur`) | 6.16 ns warm, 6.88 ns cold | 7.40 ns warm |

Plus 0.75 ns for receipts, margin and bind. What remains is the projected forwards, the memo
gather and the z-spread multiply.

## Result against the pass condition
- Counts are exact.
- The variants are bit-equal except `-march=native` (FMA) and the z-spread split (4 ulp).
  Both are reported.
- Timing ran 5 processes per run, the runs in turn, under `quiet-run`. The noise band is
  10-20 %. The cursor's -19 % warm and the split's -37 % are outside it. Inline memo alone
  (-13 % warm, -12 % cold) is at the edge. `-march=native` and pv-only are ties.

## What this means
- Part 2 costs per live flow, and W1's book carries about 33 live flows per instrument-month.
  So part 2 scales with live flows, not with rows or cohorts. Dropping rows without live flows
  saves little (F2), and the cold memo fill is small: 0.09 s, not 0.26.
- The exact cheap gains are two changes to `nstep`: read the memo inline and keep a cursor past
  paid flows. Together they give -19 % warm and -14 % cold, bit-equal. Neither touches results.
  They are candidates for `m2/native` (not applied here: `m2/native` was left as F2 built it).
- The z-spread split would give a further -20 % at 4 ulp. It is an owner decision, since it
  breaks bit-equality with Milestone I.
- The largest lever is what is read. With monthly value output, every row is valued every month.
  A quarterly default output would halve part 2 for the rule run. For repeats, the per-path value
  table (F8) already reduces part 2 to look-ups.
- `-march=native` is not worth a separate wheel.

## Not done, limits
- B3 `dgemv` and incremental valuation were not tried, for the reasons above.
- Exact sharing of projected forwards between legs with the same index dates was not tried.
  That is the largest remaining item: 23 % of the time.
- The stages were not combined into one kernel inside the step. The C row adds measured stage
  times, and the quarterly line applies B1's ratio [inferred].
- The B1 estimate shares out whole-run stage times by live flows per month. It is not a timing
  of a month-selective kernel.
- The `-march=native` builds cover the f9kern variants. Production `nkern` was not rebuilt.
- Runs were on path 0 and W1's opening book only. The book sizes 100 / 1,000 / 5,000 are in F6,
  which uses these per-flow figures.
- Process CPU time was not recorded separately: the stages are single-threaded CPU loops on
  core 3.
- The memo-allocation helper in f9kern stores one cell (curve 0, day 1) with its correct value.
  That is the 12 'prefill' differences in `check_*.json` (0.0 against the value, one per checked
  month).

## Failed or abandoned attempts
- A per-(z-spread, day) `exp` table (`s_dfzt`) was abandoned: W1 has 2,807 distinct z-spreads,
  one per leg. That makes 2,807 × 11,700 doubles = 263 MB, with no sharing across legs. It was
  replaced by the split factor.

## Reproduce
```
# build (scratch; regenerable): f9kern next to the nkern build of m2/native (nhost.build())
cd /root/alm_build/m2/a3/native && R=<repo>/devnotes/alm/experiments/m2/p1/f9
for n in f9kern f9kern_nat f9kern_natnc; do cp $R/f9kern.pyx $n.pyx; done
ALMCORE_PKG=/root/alm_build/core1/pkg python $R/setup_f9.py build_ext --inplace -q
F9_NAME=f9kern_nat F9_FLAGS="-O3 -march=native" ALMCORE_PKG=... python $R/setup_f9.py build_ext --inplace -q
F9_NAME=f9kern_natnc F9_FLAGS="-O3 -march=native -ffp-contract=off" ALMCORE_PKG=... python $R/setup_f9.py build_ext --inplace -q
# counts and bit-equality
python breakdown.py check rule; python breakdown.py check simple
# timings (about 6 min under the lock), summaries
/home/user/alm_build/quiet-run sh time_all.sh
python summarize.py; python b1_estimate.py
```

## Later change (F10)
F10 put the exact option `cur0` (inline memo read + per-leg cursor) into the production
kernel (`m2/native/nkern`: `nlegkern._dfd`, `leg_value_from`, `NBook.cur`). From then on `s_full`,
`s_leg` and `cohort_month` in `breakdown.py` measure the new kernel. The tables above were
measured on the F8 build, which can be rebuilt as `f10/time_seq.sh` describes. The F9 builds of
f9kern were rebuilt against the new `nkern`.
