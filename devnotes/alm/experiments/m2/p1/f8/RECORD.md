# F8 Pro-rata funding as the default; a fast repeat of the simple policy on a path

| | |
|---|---|
| Plan reference | Owner directions 5e and 5f (plan v9 section 0), T-2 and T-3 (section 2), components 2, 5 and 16; measurement protocol section 7 |
| Worker, dates | A3, 2026-12-08/09 |
| Branches and commits | lifelib `alm/m2-a3`; Milestone I core read, not edited |
| State | done. Simple policy, repeat on a path: **0.218 s** median (target 0.3; decisions + funding + rest 0.130 s against 0.15): **met**. Rule Bermuda sequence: funding 15.7 → 0.98 s of 39.3 → 26.6 s (3.7 % of the total; target 2 %): **not met** |

## Question
1. With pro-rata funding as every policy's default, what differs from Milestone I's funding sale,
   for the rule, the optimiser and the Bermuda runs? Measured: sales, realised gains, liquidity
   against the floor, and the Bermuda solve (opening amount b and number of trials).
2. What does the 8-trial Bermuda sequence cost per trial with it, split into valuation,
   decisions, funding and rest?
3. With the simple policy, can decisions, funding and the rest of the loop take no noticeable
   time, so that a repeated run on a path is table look-ups and a few vector operations? Targets:
   repeat at most 0.3 s, decisions + funding + rest under 0.15 s. T-3: a decision at most
   0.3 ms + 60 ns per held row + 0.1 µs per candidate; a funding month at most 0.1 ms + 60 ns per
   held row.

## Pass condition (fixed before running)
- Funding change: accounting identities hold (cash and units roll-forward), and liquidity after
  a funding month is never below the floor. Everything that differs from Milestone I is reported
  (this is not an identity variant).
- Hosts and tables: bit-equal to the run they replace (same instruments and trades).
- Time: the targets above, under the protocol of section 7. At least 5 processes per
  configuration, taken in turn, under `quiet-run` on core 3. Minimum, median and CPU are reported;
  the noise band is the spread of the reference configuration.
- All runs here are **decided by the policy** (none replayed).

## Setup
### Code (`m2/`)
- **`fixedprop2.prorata_funding`, the default of every policy.**
  - `Policies.funding_mode = 'prorata'`; `make_policies(..., funding='m1')` restores Milestone I's
    sale. Identity scripts pass 'm1': `x01/identity.py`, which `f2`, `f5` and `x17` use.
  - One factor s on every tradeable row: s Σ v (1 - h - hs) = need (1 + fx cost), each row
    limited to its free units.
  - Tradeable rows are every package with cash legs, held long and not matured. A package's
    derivative legs go with it and settle through margin (trade cash as `mh.plan_trades`, with
    the CSA currency); pure derivatives are not sold.
    The first version sold cash-only packages. On runberm it ran out of sellable rows at month 124
    with 53k of value still held: 19k of borrowing, and the solve could not converge.
  - It loops over cohorts, never over rows. Plan checks (`check_array_plan`) run when
    `P.checks` (default on). **All timed runs here switch checks off.**
  - The month's sale haircuts are computed once and reused by the trade application.
- **Haircut rates as a look-up** (`step._haircut_table`). Milestone I's `Haircuts.apply` is
  evaluated once per book on a grid of (rule pattern, months held). A package's rate is then
  `table[pattern, months held]`: the same numbers, falling back to `apply` outside the grid.
  The rates of a month are reused within the month. Bit-equal on runberm, strategy and replay
  (`f2/native_run.py check runberm ...`: 0 differences, 0 plan or cohort mismatches).
  Haircut time per runberm trial: 0.57 → 0.17 s (profile).
- **Simple policy, on-demand only** (`FixedProportions2`). A decision reads:
  - the held rows' class, half-spread and last payment date, cached per book;
  - the pool's class, last payment and eligibility, cached per pool and path;
  - the month's per-unit values.

  It builds no candidate unit tables, risk columns, ladders or stressed contexts.
  - New issues are looked up in the path's new-issue table (`fixedprop2.new_issue`): attached,
    origin and price paid set, and priced once per path, decision and rows.
  - Receipts tables are cached on the book (`pathdata.receipts_table`).
  - Decision records are optional (`keep_records`).
- **Per-path value table for repeated runs** (`nhost.TableHost`). Books of the simple policy are
  path-level objects (the opening book and the new-issue books), so per-unit values are kept per
  book and month, in compact form (rows valued; pv, pvc, pvd; their legs' lv).
  - A later run whose held rows are within the stored rows scatters them into the book's
    arrays.
  - Otherwise the native entry (F2) values the held rows and the entry is replaced.
  - Receipts and margin come from the native entry on the bound units.
  - The table holds 53 MB for run 0's path.
- **`P.fast_hold = True`** in the simple runs (A2's option: no `pf.apply` in months without a
  trade or maturity). It changes cash by at most 1.2e-10 absolute (2e-16 relative) against
  `fast_hold` off (`results/simple_check.json`). This is the only non-bit-equal setting here.

### Harnesses
- `fund_run.py check RUN` compares the funding modes. Runs 0 (rule), 2 (optimiser) and runberm,
  strategy mode, all 600 months.
- `f3/trials.py` (F3's 8-trial Bermuda sequence on runberm's path; rule policy, shared value
  table `universe.Shared`) takes `M2_FUNDING`, `M2_OUT` and `M2_CHECKS`.
  - `seq` runs the framework's `funding_solve` with pro-rata funding.
  - `time_berm.sh` runs `time shared` for pro rata (its own sequence) and for Milestone I
    funding (F3's sequence), 5 pairs in turn.
- `simple_run.py` (W1 run 0's path, the simple policy at F4's settings):
  - `time HOST` runs a first run and 4 repeats in one process. HOST `py` is F2's native entry
    with every run valued; `table` is `TableHost`.
  - `seq` runs the funding solve driving simple trials (opening `Scaled(amount=b)`).
  - `check` checks bit-equality.
  - Output is a default aggregated reducer (month, cash, value: three floats a month).
  - Parts are named timers:
    - decisions: strategy `plan` plus its trade application;
    - funding: `P.funding` plus its application;
    - kernels: `step.KERNEL` (values, receipts, margin);
    - outputs: the reducer;
    - opening: the opening carry;
    - rest: the residual (part 3, the step's Python outside these). The parts therefore sum to
      wall time by construction, with no separate unattributed line.
  - Path-level work before the first run (path data, 600 contexts, pools) is "path".
    F7 breaks it down.
- `scale.py` runs T-3 on synthetic books, as F4's: 1k-50k held rows, 100-10k candidates,
  checks off and on, 15 repeats. The decision is timed as a repeated run sees it (new issue
  looked up).
- Machine: the load average was 0.6-1.2 at the start of every batch, so another process was
  active. Section 7 asks for none, so the absolute figures carry that caveat. Comparisons are
  within a batch, with configurations in turn.

## Results
### 1. Pro-rata against Milestone I funding (`results/check_<RUN>.json`; strategy mode, one run each)
| | run 0 rule: m1 / pro rata | run 2 optimiser | runberm (rule, D&D haircuts): m1 / pro rata |
|---|---|---|---|
| cash roll-forward (rel.) | 2e-17 / 2e-17 | 2e-17 (both) | 1e-17 / 1e-17 |
| units roll-forward (abs.) | 0 / 0 | 0 | 0 / 0 |
| funding months | 1 / 1 | 0 / 0 (identical runs) | 66 / 71 |
| value sold in funding months | 190.86 / 190.91 | — | 1,028,059 / 1,027,557 |
| rows sold (row-months) | 4,313 / 4,313 | — | 3,891 / 288,604 |
| realised gain on funding sales (rows with a recorded cost) | 0.806 / 0.806 | — | -1,626 / -1,834 |
| sale haircut lost | 0 / 0 | — | 11,898 / 9,726 |
| spread cost | 0.292 / 0.287 | — | 1,568 / 1,525 |
| liquidity after funding vs floor | -3e-16 / +2.6e-6 (rel. floor) | — | never below; overshoot at most 3.1e-4 of the need (the fx allowance) |
| closing value | 511,666.33 / 511,666.36 | equal | 639,900 / 639,559 (-0.05 %) |
| rows held, mean | 4,214 / 4,214 | equal | 4,067 / 4,723 |

The relative gap reported earlier, 37.6 x the floor, is not a finding: runberm's floor is 0, so
liquidity of a few currency units shows as a large multiple.

**Bermuda solve (`results/berm_<mode>/trial_sequence.json`)**
| | Milestone I funding | pro-rata funding |
|---|---|---|
| solved opening b | **541,594.6** (converged: 2 bracket + 5 narrow + 1 verification = 8 trials) | **541,659.8** (+65.3, +0.012 %); 2 bracket + 6 narrow = 8 trials, bracket [541,658.9, 541,659.8] within xtol 1.0, but the verification trial does not fit: 9 trials to verify |
| trials bit-equal with/without the shared table | yes (F3) | yes, 8 of 8 (`berm_prorata/check.json`) |

### 2. The 8-trial Bermuda sequence (rule policy, shared table, checks off; `results/berm_*/timing.jsonl`, `summary.json`; 5 processes each, in turn; s for 8 trials: min / median / max)
| | Milestone I funding | pro-rata funding |
|---|---|---|
| total | 38.68 / **39.34** / 41.15 (noise band 2.5 s, 6 %) | 25.90 / **26.60** / 27.08 |
| CPU | 39.07 (median) | 26.34 |
| valuation | 2.34 | 2.57 |
| decisions (rule) | 15.95 | 17.00 |
| funding (plan) | **15.74 (40 %)** | **0.98 (3.7 %)** |
| trade application (both plans) | 0.68 | 1.06 |
| rest (excl. funding) | 5.30 | 6.04 |
| per trial | 4.92 | 3.32 |

- About 4,000 funding months over the 8 trials, and several cohorts per month: about 0.25 ms per
  funding month plus its application. On 4,700 rows that is about 50 ns per held row plus a
  constant, so T-3 for funding is met on this run.
- The "under 2 % of a trial's monthly loop" target is **not met** (3.7 %). These trials have a
  funding month in 70-85 % of months (b near the feasibility edge). What remains per month:
  - the per-cohort loop (gather, haircut look-up, months held);
  - `portfoliolib.trade_cash` per cohort (leg units and two bincounts, about 0.13 ms);
  - Python call overhead.
- The floor is one native call per month over all cohorts (estimate, not built): about 20 µs + 10
  ns per row, i.e. about 0.03 s per trial (under 1 %).

### 3. Simple policy, first run and repeat on run 0's path (`results/simple_timing.jsonl`, `summary.json`; 5 processes per host, in turn; each process: first run + 4 repeats, its repeats' median; s, median of processes [min-max])
| part | py: first | py: repeat | table: first | **table: repeat** |
|---|---|---|---|---|
| decisions (49) | 0.073 | 0.038 | 0.071 | **0.030** [0.029-0.032] |
| funding (60 months) | 0.034 | 0.028 | 0.031 | **0.023** [0.022-0.026] |
| kernels (values, receipts, margin) | 0.675 | 0.518 | 0.779 | **0.085** [0.084-0.090] |
| outputs (aggregated reducer) | 0.001 | 0.001 | 0.001 | 0.001 |
| opening carry | 0.039 | 0.004 | 0.034 | 0.003 |
| rest: loop outside the above (part 3) | 0.107 | 0.112 | 0.108 | **0.077** [0.073-0.083] |
| **wall** | 0.931 | 0.699 | 1.028 | **0.218** [0.214-0.235] |
| CPU | — | 0.691 | 1.028 | 0.217 |
| rows valued | 949,968 | 949,968 | 949,968 | 5,000 (the opening carry) |

- The noise band (spread of `py` repeat) is 0.635-0.709 s, i.e. 11 %.
- Path-level work before the first run is 0.50-0.65 s (path data, 600 contexts, pools; F7).
- Process RSS is 662 MB, of which table 53 MB.
- **Repeat on a path: 0.218 s (target 0.3): met.** Decisions + funding + rest are 0.130 s
  (target 0.15): met. Bit-equal to `py` on the first and repeated runs
  (`results/simple_check.json`).
- Per-month fixed cost with the Python host (table, repeat): rest 128 µs plus kernels 142 µs
  per month. The kernels are about 9 cohorts a month: per cohort a bind, the table scatter, and
  receipts and margin by the native entry. Nearly all of this is Python per cohort and per step,
  not arithmetic.
- **A host where the whole month is one native call** was not built. Estimate from the parts:
  - The arithmetic of a repeated month is a scatter of the held rows' values plus receipts and
    margin on about 3,000 rows, about 5-10 µs.
  - The carry update and accounting add about 5 µs.
  - So about 15-25 µs per month, 0.01-0.015 s per run. With decisions (0.03) and funding
    (0.02, or about 0.005 natively) the floor for a repeat is **about 0.05-0.07 s**.

### 4. The simple policy's own Bermuda sequence (run 0's path, table host; `results/simple_seq.jsonl`; 5 processes; per trial, medians)
| trial | b | feasible | funding months | wall | decisions | funding | kernels | rest |
|---|---|---|---|---|---|---|---|---|
| 1 (first: fills the tables) | 583,978 | yes | 67 | 1.045 | 0.071 | 0.036 | 0.791 | 0.105 |
| 2 | 531,309 | no | 498 | 0.184 | 0.019 | 0.054 | 0.059 | 0.046 |
| 3 | 544,128 | no | 428 | 0.330 | 0.032 | 0.106 | 0.103 | 0.080 |
| 4 | 545,982 | yes | 165 | 0.306 | 0.035 | 0.065 | 0.111 | 0.091 |
| 5 | 545,870 | no | 293 | 0.306 | 0.033 | 0.079 | 0.093 | 0.093 |
| 6 | 545,878 | no | 292 | 0.299 | 0.032 | 0.077 | 0.093 | 0.087 |
| 7 | 545,879.07 | yes | 181 | 0.316 | 0.035 | 0.074 | 0.097 | 0.101 |
| 8 (verification) | 546,425 | yes | 141 | 0.307 | 0.036 | 0.062 | 0.106 | 0.095 |

- The solve converged to b = 545,879.07 in 8 trials, verification included. The whole
  sequence takes **3.03 s** median (2.93-3.56).
- Infeasible trials stop early in value but still run 600 months. Trial 2 values less because
  the book runs out.
- With b near the edge, funding months are 140-500 per trial: 0.2-0.25 ms each, i.e. 20-30 % of
  a repeated trial. The repeat target holds for run 0's own b (60 funding months, section 3).
  Near the feasibility edge, funding rather than valuation is the largest part of a repeat.

### 5. T-3 scaling (`results/scale.jsonl`; µs, medians of 15; checks off / on; T-3 limit in brackets)
| held rows N | decision, K = 100 | K = 1,000 | K = 10,000 | funding month |
|---|---|---|---|---|
| 1,000 | 183 / 205 [370] | 223 / 248 [460] | 513 / 574 [1,360] | 60 / 85 [160] |
| 5,000 | 319 / 351 [610] | 364 / 433 [700] | 770 / 774 [1,600] | 115-131 / 155-171 [400] |
| 20,000 | 1,052 / 1,190 [1,510] | 1,089 / 1,202 [1,600] | 1,372 / 1,373 [2,500] | 436-467 / 528-649 [1,300] |
| 50,000 | 2,512 / 2,806 [3,310] | 2,585 / 2,834 [3,400] | 2,929 / 3,300 [4,300] | 1,232-1,267 / 1,486-1,632 [3,100] |

- **Within T-3 everywhere**, with checks on as well.
- The decision costs about 47 ns per held row (1k→50k at K = 100) and about 0.035 µs per
  candidate. The new-issue constant (F4: about 0.5 ms) is gone: the decision constant is now
  about 0.14 ms.
- A funding month costs about 24 ns per held row plus about 40 µs.

## Result against the pass condition
- Funding change: **identities hold**, and liquidity is never below the floor. What differs is
  in section 1:
  - runberm: closing value -0.05 %, realised loss on sales -208, haircuts -2,172, b +0.012 %, and
    one more trial to verify;
  - run 0: one funding month, so differences are in the 5th significant figure;
  - run 2: no funding month, so the runs are identical.
- Hosts and tables: **bit-equal**, except `fast_hold` (2e-16 relative).
- Simple policy repeat: **0.218 s, met**; decisions + funding + rest **0.130 s, met**.
- T-3: **met** (decision and funding, 1k-50k rows, 100-10k candidates).
- Bermuda funding under 2 % of a trial: **not met** (3.7 %; floor about 1 % with a native month).

## What this means
- Pro-rata funding removes Milestone I's largest trial-dependent cost:
  - funding 15.7 → 1.0 s for 8 rule trials;
  - trials 39.3 → 26.6 s.

  The rule's own decisions (17 s, 64 % of the sequence) are now the dominant cost. That is F6's
  subject and the policy's own cost.
- For the simple policy, a repeat on a path is table look-ups plus Python per cohort and per
  month: 0.22 s. Valuation is 0.085 s of it.
  - The next floor is a native month step, about 0.05-0.07 s (estimate).
  - Near a feasibility edge, funding months (up to 500) dominate a repeat. A native funding month
    is the lever.
- Funding by pro rata sells a sliver of every row: up to 289k row-sales against 3.9k, and more
  rows stay held (mean +16 %). That is the intended "proportions preserved"; the cost is rows
  that stay open.
- Haircut rates as a table cut the haircut work 3.5x exactly. This affects every run with
  Milestone I haircuts, not only funding.

## Not done, limits
- One path (run 0's, and runberm's for Bermuda). Plan section 7 asks for three paths: F5 showed
  runs within 7 % across paths, but F8 itself was not repeated on paths 1 and 2.
- The machine was not quiet (load about 1 from another process).
- The native whole-month host is an estimate, not measured.
- The rule and optimiser runs keep Milestone I's candidate set. Their analytics are F6.
- Liabilities, path and load are not in a trial (F7).
- The rows-held comparison under other candidate sets is not here (variants, plan section 2).

## Failed or abandoned attempts
- Funding restricted to cash-only packages failed on runberm (shortfall from month 124; solve
  stuck). Replaced by every package with cash legs.
- Values through `universe.Shared` plus native receipts and margin (a first `TableHost`) gave
  0.28-0.34 s per repeat. Shared allocates and gathers four full arrays per cohort and month.
  It was replaced by the per-book compact table: 0.22 s.

## Reproduce
```
cd devnotes/alm/experiments/m2/p1/f8
python fund_run.py check 0; python fund_run.py check 2; python fund_run.py check runberm
cd ../f3 && M2_FUNDING=prorata M2_OUT=../f8/results/berm_prorata python trials.py seq \
  && M2_FUNDING=prorata M2_OUT=../f8/results/berm_prorata python trials.py check; cd ../f8
python simple_run.py check
/home/user/alm_build/quiet-run ./time_simple.sh
/home/user/alm_build/quiet-run ./time_berm.sh 3; /home/user/alm_build/quiet-run ./time_berm.sh 2
/home/user/alm_build/quiet-run taskset -c 3 python scale.py 15
python summarize.py
```
`results/berm_m1/trial_sequence.json` is a copy of `f3/results/trial_sequence.json`. Nothing
here depends on files under /root/alm_build other than the captures, which P0's
`capture.py` regenerates.
