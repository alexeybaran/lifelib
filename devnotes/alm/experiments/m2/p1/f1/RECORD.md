# F1 Reconcile the step loop's kernel time with P0's bare loop

| | |
|---|---|
| Plan reference | X1 follow-up (orchestrator review of A2, point 2: "in-loop kernel time 1.61 s above P0's bare floor 1.36 s: not explained"); speed rule (a) |
| Worker, dates | A3, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a3`; Milestone I build `/root/alm_build/core1` (core not edited) |
| State | done: explained (cold contexts + the step's second margin call); the floor restated |

## Question
In the step loop the three kernels (`assetlib.values`, `portfoliolib.receipts_ccy`,
`portfoliolib.mtm_by_netting`) take 1.61 s (run 0, rule) / 1.32 s (run 2, optimiser)
(`../x01/results/timing_a2s.jsonl`); P0's bare loop of the same calls took 1.36 / 0.95 s
(`../../p0/results/monthly_floor_run{0,2}.json`). Explain the difference call by call and say
what the true floor is.

## Pass condition (fixed before running)
None (an explanation). Accepted when the parts add up to the step's kernel time within the
noise of repeated processes.

## Setup
`reconcile.py RUN ORDER` (one process each, `taskset -c 3`, under `quiet-run`,
`/root/.venv-alm/bin/python`): the harness's path, contexts built (never valued) and pools
attached before any clock, as in `time_a2s.py`. In the same process, on the same contexts:
- `step`: A2's step loop in replay mode with its kernel timers (`step.KERNEL`), as X1 timed it;
- `p0`: P0's bare loop (`measure_monthly_floor.py`: per month, per cohort held at t-1 from
  the capture: values, receipts, one margin call), books attached by the harness;
- `p0_vals`: values only; `ext`: `p0` plus the step's extra calls (a second margin call per
  closing cohort, the decision's new cohort valued);
- `p0_timers`: `p0` through the step's timed wrappers (`kvalues`, `kreceipts`, `kmtm`).
ORDER sets what touches the contexts first (cold: a context whose per-day discount memo has not
been filled yet): `step-first` (step cold, bare loops warm, step warm again), `bare-first`,
`vals-first`, `ext-first`. 16 processes, load at start 0.0-0.97 (`results/reconcile.jsonl`;
summary min (median) in `results/reconcile_summary.json`, by `summarize.py`).

## Results

### Call counts (`results/reconcile.jsonl`, `counts`; identical in every process)
| Calls | P0 bare loop | Step (A2) | Difference |
|---|---|---|---|
| `assetlib.values` | 11,958 calls, 3,648,536 rows (cohorts held at t-1) | 12,007 calls, 3,656,045 rows | +49 calls, +7,509 rows: the new cohort valued in its decision month |
| `receipts_ccy` | 11,958 | 11,958 | 0 (same haircut argument: run 0 and 2 have none) |
| `mtm_by_netting` | 11,958 (one per held cohort) | 23,945 | +11,987: the post-trade margin over the closing cohorts (step 9) |
| timers | none | 47,910 perf_counter pairs | 88 ns a pair (`perf_counter_pair_ns`): about 4 ms |

### Time, seconds, min (median) over processes (`results/reconcile_summary.json`)
| | Run 0 | Run 2 |
|---|---|---|
| Step kernel, cold contexts (A2's measurement; A2: 1.607 / 1.317) | **1.572 (1.732)** | **1.177 (1.198)** |
| Step kernel, warm contexts (same process, second loop) | 1.294 (1.334) | 0.954 (1.021) |
| P0 bare loop, cold | 1.524 (1.529) | 1.157 (1.174) |
| P0 bare loop, warm (P0: 1.356 / 0.947) | **1.283 (1.295)** | **0.901 (0.917)** |
| P0 bare + the step's extra calls, warm | 1.359 (1.422) | 1.015 (1.073) |
| P0 bare with the step's timers: values / receipts / margin | 1.017 / 0.198 / 0.065 | 0.672 / 0.182 / 0.057 |
| Step kernel warm: values / receipts / margin | 1.011 / 0.164 / 0.113 | 0.682 / 0.165 / 0.106 |
| Cold minus warm in the same process (values; median of the per-process differences) | 0.26 (range 0.15-0.48) | 0.26 (range 0.05-0.39) |

### Line by line (run 0; run 2 in brackets)
| Line | Seconds | Source |
|---|---|---|
| P0's bare loop, warm contexts, today | 1.28 (0.90) | `p0_warm` |
| + the step's second margin call per closing cohort (11,987 calls, about 4 us each) | +0.05 (+0.05) | step margin 0.113 vs bare 0.065 (0.106 vs 0.057) |
| + the new cohorts' valuation (49 calls, 7,509 rows) | +0.003 (+0.003) | rows x 0.3 us [inferred from the per-row cost] |
| + timers (half of 47,910 pairs falls inside a timed interval) | +0.002 | 88 ns a pair |
| = step kernel on warm contexts | 1.33 predicted; **1.29 measured** (1.00 vs 0.95) | `step_warm.kernel_s` |
| + cold contexts: each month's context is first used by the step, which fills its per-day discount memo (values only; receipts and margin read no curve) | +0.26 (+0.26) | cold minus warm, same process |
| = step kernel on cold contexts | 1.59 predicted; **1.57 measured** (1.21 vs 1.18) | `step_cold.kernel_s` |
| A2's figure (load 1.5-1.6 at start; today 0.0-0.97) | 1.61 (1.32) | `../x01/results/timing_a2s.jsonl` |

- **The difference is cold contexts, not the step.** P0's 1.36 / 0.95 s is the minimum of 3
  repeats in one process; its first repeat (cold contexts) took 2.31 / 1.35 s
  (`monthly_floor_run*.json`, `per_cohort_all`). The step runs each month once, so every
  context is cold when the step reaches it. On warm contexts the step's kernel time equals the
  bare loop plus its extra margin call (1.29 vs 1.28 + 0.05).
- **The receipts and margin calls are not affected by cold contexts** (step receipts 0.17 cold,
  0.16 warm); the whole cold cost is in valuation: filling the per-day discount memo of each
  month's context, about 0.43 ms a month, independent of rows held (run 0 and run 2 pay the
  same 0.26 s although run 2 holds nonzero units on 17 % of rows) [inferred from the equal
  cold costs of the two runs].
- Machine noise is the rest: A2 measured 1.61 / 1.32 at a load of 1.5-1.6; today 1.57 / 1.18
  at 0.0-0.97. P0's 1.36 was measured at a load of 0.1-0.5; today's warm bare loop is 1.28.
- P0's first (cold) repeat, 2.31 s on run 0, is 0.8 s above today's cold bare loop (1.52).
  Not traced (P0's process built contexts with `cap.ctx` and attached books itself; the first
  repeat may include first-call work in those objects).

## The true floor
- **For one run on its own (every context used once): about 1.52 + 0.05 = 1.57 s (run 0),
  1.16 + 0.05 = 1.21 s (run 2)** with today's kernel entry: the bare calls on cold contexts plus
  the post-trade margin. The step's kernel time is at this floor; the step adds no kernel work
  beyond the margin call and the 49 new cohorts.
- **Where contexts are shared by several runs on one path (F3's Bermuda trial): 1.33 / 1.00 s**
  per run after the first (warm).
- P0's 1.36 / 0.95 s is a warm-context floor; comparing the step's in-run kernel time with it
  overstates the gap by the memo fill (about 0.26 s a run).
- Lower floors need a cheaper entry or fewer rows (F2: native entry + zero-unit rows), or a
  cheaper memo fill (not examined).

## What this means
- Speed rule (a)'s "kernel time no worse than Milestone I's" holds on equal terms: the step's
  kernel time is the floor of the same calls on the same contexts.
- Comparisons of kernel time between experiments must state whether contexts were cold. The
  memo fill is path-level work (it depends on the month's context, not the holdings), so it is
  shared by every run on a path and belongs with F3's trial-independent items.
- The post-trade margin call (0.05 s) is Milestone I's order of operations (X1-SPEC §2 step 9)
  and is needed for identity; it could reuse the pre-trade figure for cohorts whose units did not
  change [inferred; not tried].

## Not done, limits
- Cold cost per month measured as a difference of two loops in one process: noisy (0.05-0.48 s
  over processes); the median 0.26 is used. The memo fill was not timed on its own.
- P0's cold first repeat (2.31 s) not reproduced or traced.
- The new cohort valuation's cost is inferred from the per-row cost, not timed separately.
- Load 0.0-0.97 at start (other workers' jobs outside the lock).

## Failed or abandoned attempts
- None.

## Reproduce
    cd devnotes/alm/experiments/m2/p1/f1
    for o in step-first bare-first vals-first ext-first; do
      /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python reconcile.py 0 $o; done   # and run 2
    python3 summarize.py      # results/reconcile_summary.json
