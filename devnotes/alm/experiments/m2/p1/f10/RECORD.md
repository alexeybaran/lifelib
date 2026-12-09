# F10 The simple-policy Bermuda solve on one path below 1 second

| | |
|---|---|
| Plan reference | Owner item F10 (after F6 part 1), with the owner's corrected lever 2 (the projection as modelx Cells compiled with modelx-cython; no Python crossings between compiled Cells and kernels); plan v9 section 7 |
| Worker, dates | A3, 2026-12-09 |
| Branches and commits | lifelib `alm/m2-a3`; `m2/native` changed (exact); Milestone I core and the frameworks read, not edited |
| State | **In progress; stopped at an item boundary.** Lever 1 (exact kernel) is done and bit-equal: solve 3.27 → **3.01 s**, first trial 1.15 → 0.98 s. Levers 3 and 4 are analysed on the recorded trials (no new solver). Lever 2 (modelx Cells, compiled) and lever 5 (lockstep) are **not started**. The 1 s target is **not met** |

## Question
The simple-policy Bermuda solve on run 0's path takes 3.03 s for 8 trials (f8 section 4). Can
it go below 1 s? The owner gave five levers, each to be measured alone and then combined:
1. the table fill;
2. the repeated trial as compiled modelx Cells;
3. early stop;
4. fewer trials;
5. trials in lockstep.

## Pass condition (fixed before running)
- Where instruments, trades and funding are unchanged, results are bit-equal: the same trial
  digests and the same solved b, 545,879.07.
- Timings follow section 7: 5 processes per configuration, configurations in turn, under
  `quiet-run` on core 3.

## Setup
- **`m2/native/nkern`** (F10 change, exact). This is F9's best exact option, put into the
  production kernel.
  - `nlegkern.leg_value` reads the per-day memo inline (`_dfd`). It calls `df_day` only for a day
    not yet in the memo, which fills it.
  - `nstep.value_held` keeps a cursor per leg past its paid flows (`NBook.cur`). It is reset when
    a context dated earlier than the last one arrives, such as a new trial.
  - `leg_value_from(b, mk, l, lo)` is the leg kernel from flow `lo` on. `leg_value` is
    `leg_value_from(..., cf_lo[l])`.
- **Builds.**
  - F10 build: `/root/alm_build/m2/a3/native` (`nhost.NATIVE`, rebuilt in place).
  - F8 build, the reference: `/root/alm_build/m2/a3/native_f8`, from a `git archive` of
    `m2/native` at the F6 commit (`time_seq.sh` names both).
- **`seq10.py`.**
  - `seq TAG` runs f8's solve unchanged (framework `funding_solve`, TableHost, checks off).
  - `check TAG` gives the trial digests and solved b against f8's, and the table against the
    py host.
  - `solve-sim` gives the recorded residuals and their slopes.

## Results

### Bit-equality of the kernel change
| Check | Result | File |
|---|---|---|
| Identity with the Milestone I captures (`f2/native_run.py check`, py host): run 0 strategy, run 0 replay, run 2 replay | 0 on every measure; 0 plan and 0 cohort mismatches | `f2/results/identity_*_f10.json` |
| Simple-policy solve | x = 545,879.0668731803 (= F8); 8 trials; all 8 digests equal to F8's | `results/check_f10.json` |
| Table host against the py host, first and repeated run | 0.0 | `results/check_f10.json` |

`history_equal: false` in the check file is a JSON round-trip artefact: tuples against lists.
The digests and x are equal.

### Lever 1, exact kernel: 5 processes per build, in turn (`results/seq.jsonl`)
| | F8 build | F10 build |
|---|---:|---:|
| Solve, median (min) | 3.270 (3.207) s | **3.012 (2.879) s** |
| CPU (process, incl. path setup) | 3.81 s | 3.61 s |
| Trial 1: wall / kernels (table fill) | 1.151 / 0.863 s | **0.976 / 0.707 s** |
| Repeated trial (median of trials 2-8): wall / kernels | 0.309 / 0.096 s | 0.291 / 0.092 s |
| Solved b, trials | 545,879.07, 8 | 545,879.07, 8 |

The load at the start was 0.4-0.7, from another process. The F8 figure measured this session,
3.27 s, is above F8's own 3.03 s; the comparison is within this session.

### Levers analysed, not built
- **Lever 1, fill only what is read: does not apply to this run.**
  - The cash floor is 2 % of the *current* value (`operating_base='current'`). So every month
    reads pv of every row held.
  - The margin call needs pvd of the derivative rows every month.
  - Only pvc is month-selective (funding and decision months), and its sums are a few % of the
    kernel (F9 A2).
  - Lazy fill by month or block would therefore serve almost every row computed.
- **Lever 1, z-spread split (4 ulp, F9): not applied.** F9 measured a further -20 %. It would
  change results by up to 4 ulp; the owner has not accepted that.
- **Lever 1, parallel fill: not done.** The fill can be made independent of the trial: value
  every opening row in every month. F9 measured every row at 0.43 s warm on one thread for this
  run. That fill splits over months, so 4 threads or processes would take about 0.12 s
  [inferred, not measured].
- **Lever 3, early stop** (`results/solve_sim.json`).
  - **What the test needs.** The framework's feasibility needs every month's cash by currency
    (a shortfall above tolerance fails) and the terminal value.
  - **The solver needs the full horizon.** It uses each trial's *residual* (deflated terminal
    surplus) for its secant and Brent steps on both sides of the root. That includes the
    infeasible trials (trials 2, 3, 5 and 6 fail at months 164, 356, 479 and 479).
  - **So stopping early changes the residual the solver uses.** A cheaper residual that would
    do: the feasible side's line. Near the root the residual is almost linear in b; its slopes
    between recorded trials are 1.31-1.38 above the root and 1.15-1.27 below (borrowing).
    An infeasible trial could stop at its failing month and report r = s · (b - b_f) from the
    nearest feasible trial b_f and the feasible-side slope s.
  - **Saving.** The four infeasible trials would run 27 %, 59 %, 80 % and 80 % of the months:
    about 0.46 s of the 2.0 s of repeated trials [inferred from 0.29 s per trial].
- **Lever 4, fewer trials.** The sequence is b0 = the liability value 583,978 (residual 52,616),
  then 531,309, 544,128, 545,982, 545,870, 545,878.1 and 545,879.07, plus a verification at
  546,425.
  - Where the trials go: three trials narrow from 2,000 to 1 currency unit, and two certify the
    bracket to `xtol` = 1 unit (feasible x, infeasible below x - 1).
  - One Newton step from b0 with the feasible-side slope (52,616 / 1.381) lands at 545,850:
    29 units from the answer.
  - With a slope from a second feasible probe, then the estimate, the bracket pair and the
    verification, the count would be **5 trials** instead of 8 [inferred from the recorded
    residuals].
  - That needs a different driver in `m2/` (the framework's `solve.py` is not edited).
    Worker C's N2 in `devnotes/alm/m2opt` was not checked.
- **Lever 2, compiled Cells: not started.** The owner's direction is the simple-policy run as
  modelx Cells (units, value, receipts, margin, cash, funding and decision per month), compiled
  with modelx-cython, with every Python crossing listed and removed. Known starting points:
  - F2's `CompiledHost` already runs the kernel loop in a compiled Cell with `native_kernels`.
  - In the repeated trial, 0.20 of the 0.29 s is Python outside the kernels: decisions 0.03,
    funding 0.07 and the step's rest 0.09 (f8). That is about 270 µs a month, which this lever
    targets.
- **Lever 5, lockstep: not started.**

### Waterfall (measured lines only)
| Step | Solve, s (median) |
|---|---:|
| F8 build, this session | 3.27 |
| + exact kernel (inline memo + cursor) | **3.01** |
| + early stop for infeasible trials | ~2.55 [inferred] |
| + 5 trials instead of 8 | ~1.9 [inferred] |
| + fill in parallel (4 threads) | ~1.3 [inferred] |
| Remaining gap to 1 s | Repeated trials (0.29 s each): lever 2 or 5 is needed |

Outside the solve, path setup is 0.5-0.65 s (f8) and is not in these figures. Load and
liabilities are in F7, not done.

## What this means
- The exact kernel change is a plain gain for every host and policy: it is bit-equal with
  Milestone I's captures. It belongs in `m2/native`.
- Below 1 s for the solve needs both of the following:
  - the repeated trial without the step's Python per month: lever 2 (compiled Cells) or a
    lockstep pass;
  - fewer or shorter trials (levers 3 and 4).

  The table fill alone cannot get there.

## Not done, limits
- Levers 2 and 5, the parallel fill and the z-spread split were not built.
- The lever 3 and 4 figures are inferred from recorded trials. No run with early stop or another
  driver was made.
- An abandoned attempt at a single native call for the whole run, the coordinator's withdrawn
  instruction, was not built beyond reading the step. Notes: a native run cannot be bit-equal
  to the Python step where the step uses BLAS `ddot` (`u @ pv`, `v @ (1 - h - hs)`; OpenBLAS
  Haswell kernel with several accumulators). numpy's pairwise sums and `bincount` can be
  matched.

## Reproduce
```
# F8 build (reference): git archive HEAD~ devnotes/alm/m2/native | tar -x -C /root/alm_build/m2/a3/native_f8 --strip-components=4
#   then (there) ALMCORE_PKG=/root/alm_build/core1/pkg python setup.py build_ext --inplace -q
# F10 build: copy m2/native/{setup.py,nkern/*.pyx,nkern/*.pxd} to /root/alm_build/m2/a3/native, same command
python seq10.py check f10;  python seq10.py solve-sim
/home/user/alm_build/quiet-run sh time_seq.sh
```
