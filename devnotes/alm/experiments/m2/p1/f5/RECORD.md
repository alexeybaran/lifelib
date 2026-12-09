# F5 Rule and optimiser runs captured on two more paths: identity and loop timings

| | |
|---|---|
| Plan reference | X1 follow-up (identity shown on one path only); P0 capture (`p0/capture/capture.py`) |
| Worker, dates | A3, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a3`; Milestone I compiled build `/root/alm_build/core1` (unchanged) |
| State | done: bit-equal on paths 1 and 2 (runs 0 and 2, replay and strategy, both kernel entries); capture 20-27 s per run |

## Question
Does the step reproduce Milestone I on paths other than path 0? Specifically: W1 run 0 (rule) and
run 2 (optimiser, LP) on G2++ paths 1 and 2, captured with A2's capture script. And what are the
loop timings there?

## Pass condition (fixed before running)
- Every monthly figure compared by `compare.compare` differs by 0 (cash, collateral, MTM, units,
  value, value before trades, floor, need, receipts, plan units, encumbrance), with no plan or
  cohort mismatch. This holds in replay mode (recorded plans) and strategy mode (the step
  decides).
- Capture cost: if more than about 20 minutes of machine time per path, one path only.

## Setup
- **Capture.** `f5/capture_path.py S RUN` runs `p0/capture/capture.py` unchanged.
  - The loaded model is wrapped so that `m.Path[0]` is `m.Path[S]`. This is Milestone I's G2++
    path S, the way `bench/parallel.py` runs paths 1..N.
  - Each path is written to its own capture root, `/root/alm_build/m2/capture_p<S>`.
    `path0/` there holds path S's market, liabilities and pools.
  - Path 1's `scen_path` differs from path 0's, which confirms a different market.
  - Milestone I's own replay check passed for all four captures (cash relative 1e-13, units 0;
    `capture_p<S>/run<R>/manifest.json`).
- **Check.** `paths_run.py check S RUN MODE HOST`: hosts `m1` (Milestone I entry) and `py`
  (F2's native entry, rows held).
- **Timing.** `paths_run.py time`, the f2 protocol, under `quiet-run`, `taskset -c 3`, 3
  repeats, medians.
  - Path 0 was re-timed in the same session as the reference: the machine load average was
    about 0.9 at the start of these batches, and F2's absolute numbers were lower.
  - Replay `m1` / replay `py` measure the loop. Strategy `py` adds the decisions.

## Results
### 1. Capture cost (`capture_p<S>/path_note_run<R>.json`)
| | run 0 | run 2 |
|---|---|---|
| path 1 | 25.6 s | 19.2 s |
| path 2 | 26.6 s (wall) | 20.6 s (wall) |

That is about 45 s per path for both runs, far below the 20-minute limit, so both paths were
done.

### 2. Identity (`results/identity_p<S>_<RUN>_<MODE>_<HOST>.json`)
| path / run | replay py | strategy py | strategy m1 | rows valued (py / m1) |
|---|---|---|---|---|
| 1 / 0 rule | 0 | 0 | 0 | 2,583,052 / 3,702,050 |
| 1 / 2 optimiser | 0 | 0 | 0 | 755,580 / 3,640,824 |
| 2 / 0 rule | 0 | 0 | 0 | 2,555,230 / 3,683,644 |
| 2 / 2 optimiser | 0 | 0 | 0 | 792,134 / 3,946,602 |

"0" means the worst difference over every figure is 0.0, with 0 plan and 0 cohort mismatches.

### 3. Loop timings (`results/timing_summary.json`; s, medians of 3)
| path / run | replay m1: loop (kernel) | replay py: loop (kernel) | strategy py: loop (kernel / decisions / rest) |
|---|---|---|---|
| 0 / 0 (reference) | 2.52 (1.95) | 1.80 (1.28) | 7.37 (1.21 / 5.82 / 0.35) |
| 1 / 0 | 2.46 (1.91) | 1.80 (1.29) | 7.12 (1.21 / 5.56 / 0.35) |
| 2 / 0 | 2.47 (1.91) | 1.87 (1.32) | 7.08 (1.20 / 5.55 / 0.33) |
| 0 / 2 (reference) | 1.94 (1.45) | 1.04 (0.58) | 8.30 (0.52 / 7.51 / 0.27) |
| 1 / 2 | 1.82 (1.31) | 0.99 (0.52) | 7.74 (0.53 / 6.90 / 0.32) |
| 2 / 2 | 1.98 (1.49) | 1.07 (0.61) | 7.91 (0.54 / 7.10 / 0.27) |

## Result against the pass condition
- **Pass**: bit-equal on both new paths, both runs, both modes, both entries.
- Capture cost is about 45 s per path for both runs.

## What this means
- Identity with Milestone I is not specific to path 0. The step, the rule and the optimiser
  re-decide identically on other market paths.
- Loop times differ by path by at most 7 % (rows valued within 8 %). The F2 entry's gain holds
  on every path: run 0 is about 1.37x, and run 2 is 1.8-1.9x (rows held 20-21 % of all rows).
- The decisions dominate strategy-mode loops on every path, at 5.5-7.5 s of 7-8 s (F6).

## Not done, limits
- Two paths, W1 runs 0 and 2 only. The other captured specs (run3/4, run2x, berm, enc, gm) are
  on path 0 only.
- Absolute timings in this session are about 30 % above F2's for the same configuration
  (machine load about 0.9 at the start). Compare paths with the path-0 rows of this record, not
  with F2.
- The compiled host was not run here (F2: equal to the Python host).

## Failed or abandoned attempts
- None.

## Reproduce
```
cd devnotes/alm/experiments/m2/p1/f5
for S in 1 2; do for R in 0 2; do
  HOME=/root PYTHONPATH=/home/user/alm_build/review-plat1 ALM_BUILD=/root/alm_build/core1 \
    taskset -c 1 python capture_path.py $S $R; done; done
python paths_run.py check 1 0 strategy py        # etc. (S, RUN, replay|strategy, py|m1)
/home/user/alm_build/quiet-run ./time_all.sh 0 1; /home/user/alm_build/quiet-run ./time_all.sh 2
python summarize.py
```
