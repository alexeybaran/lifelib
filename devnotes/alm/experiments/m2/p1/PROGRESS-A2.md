# P1 worker A2: progress (step harness; X1, X2, X17, X3, X6, X15)

Branch `alm/m2-a2`, worktree `/home/user/alm_build/m2-a2`. Harness code: `devnotes/alm/m2/`.
Scratch and logs: `/root/alm_build/m2/a2/`. New captures: `/root/alm_build/m2/capture/<name>`.

Naming: this task's X6 = fixed proportions (PLAN-M2's X10) and X15 = checkpoint/restart
(PLAN-M2's X6, H4); PLAN-M2's X15 is policies as functions. Records follow the task's names.

## Done
1. Harness (A2s, plain Python, Milestone I compiled kernels): `m2/env.py`, `m2/pathdata.py`,
   `m2/step.py`, `m2/compare.py`, `m2/decide.py` (decision inputs + strategy slot),
   `m2/reinvest.py`, `m2/outputs.py`.
   Identity BIT-EQUAL (every figure 0, every month) in replay mode for all eight captures
   (0, 2, run2x, run3, run4, runberm, runenc, rungm) and in strategy mode for all
   (`p1/x01/results/identity_*`, `p1/x02/results/coverage_*`). Needs Milestone I's summation
   order (first version: run 0 strategy units off 8.3e-11 at month 527).
2. X2 done, pass (`p1/x02/RECORD.md`): 19 Milestone I items reproduced; item 20 (CSA threshold
   and MTA, new) on a fixture + identities. Extra captures run3, run4, run2x (exact), runberm,
   runenc, rungm (gross buffer, 'margin' buffer use). Found: `held_buffer` at the opening and
   in decision months (fixed).

3. X1 done, pass (`p1/x01/RECORD.md`): A2s outside-kernel 0.32 s (run 0, <= 0.45) and
   0.27 s (run 2, <= 0.48); kernel 0.36 us/row vs Milestone I 0.41; same rows. Memory: carry
   only (+13 % RSS 600 vs 120 months). A2c / A2w (live, exported, compiled) bit-equal, time
   equal within noise; A2c +83 MB over 120->600 months, A2w as A2s. Scaling 1k/5k/20k:
   outside grows superlinearly from Milestone I's funding rule and trade application, step
   overhead flat. Native calls: per-package native = per-cohort (209 vs 210 ns); missing in
   legkern: .pxd and an array-free entry.
4. X17 (i)-(iv) (`p1/x17/RECORD.md`): (i) block of months fail (no shared work with a
   context per month; more rows valued); (ii) month table fail (not exact); (iii) zero-unit
   rows pass (run 0 0.82x, run 2 0.51x of assetlib.values); (iv) pass where policies allow
   (runberm 0.33x; run 0's cash floor needs the value monthly). Best on run 0 1.00 s vs
   1.04 (0.78x of the in-session baseline): H18 "several times" not supported on run 0.

5. X17 (v) (`p1/x17/RECORD.md`): per-path universe with shared per-unit tables; 5 runs on
   runberm's path at 0.8-1.2x opening: bit-equal to independent valuation (and capture at
   1.0x); valuation of 5 runs 2.25 s vs 3.40 s; rows computed 3.16 M vs 10.1 M; table 168 MB
   kept, 2.8 MB in lockstep.
6. X17 (vi) done: (a) new = identity; (b) seasoned and (c) tenor (6 months) checked by
   accounting identities to <= 2.4e-15. Universe 49,294 -> 9,618 instruments with (c); 80 %
   of candidates created are never bought; (b) offers up to 13,759 candidates. Timed
   (runberm): loop 5.65 / 15.27 / 9.27 s for (a)/(b)/(c); decisions 2.12 / 10.91 / 5.40 s.
7. X3 done, partial pass (`p1/x03/RECORD.md`): reducers by portfolio / class / cohort /
   instrument, in memory or streamed; class level 0.128 s (5.7 % of the loop; <= 10 % pass,
   <= 0.10 s fails); memory flat; detail reconciles to <= 1.6e-14.
8. X1 addendum (A2w on PC1/PC2's terms, `p1/x01/RECORD.md` section 8): decisions in their own
   kept Cell, state windowed; re-reads exact and solve nothing (14 runs x 52 re-reads); INL
   (solve in the windowed Cell) re-solves and month 59 differs. Checkpoint every 12: re-read
   14 ms, +18 MB RSS; W1 0.5 s per re-read. Forward time = A2S (solve-dominated). PC2 step
   0.63-0.69 us per call. Live not measured (prototype).
9. X6 (= PLAN X10) done, partial pass (`p1/x06/RECORD.md`): decide 28 lines; own arithmetic
   0.20 ms at 5,000 rows, call with `plan_from_units` 1.02 ms (median 1.59 ms timed; 8 ms with
   sales, `post_units` dictionary); plan checks pass; 5 floor gaps where only selling helps.
   Book grows to 24-30k rows (buys all 984 candidates per decision).
10. X15 (= PLAN X6) done, pass (`p1/x15/RECORD.md`): run4, replay / cold / warm restarts
   bit-equal over 13 and 37 months (1 and 3 LP decisions); replay 0.85 % / 2.7 % of the run
   for 2.2 % / 6.2 % of the months; checkpoint 10-13 MB (78 % receipts tables); the warm basis
   is 1.7 kB but the strategy object neither pickles nor deep-copies.

## Running
- Nothing.

## Next
- Coordinator review. Proposals for the plan are in each RECORD (not edited in the plan).

## Open questions
- X1-SPEC §8 "exercised by" should name rungm for items 8/11 (proposal in x02/RECORD.md).
- H7: does "per decision" include the plan conversion and floor check? Should fixed
  proportions sell to meet the floor, and buy all of a group's candidates? (x06)
- Warm basis across processes: export it as status arrays from the solver adapter, or accept
  cold restarts (bit-equal here)? (x15)
- A2w checkpoint interval: 12 chosen; 60 if RSS matters more than re-read latency. (x01 §8)

## How to resume
    cd devnotes/alm/experiments/m2/p1/x01
    /root/.venv-alm/bin/python identity.py 0 replay
    cd ../x02 && /root/.venv-alm/bin/python coverage.py 0
