# P1 worker A3: progress (follow-ups F1-F5 to A2's step harness)

Branch `alm/m2-a3`, worktree `/home/user/alm_build/m2-a3`. Harness code: `devnotes/alm/m2/`.
Scratch and logs: `/root/alm_build/m2/a3/`. Records: `p1/f1` ... `p1/f5`.

## Done
1. F1 (`f1/RECORD.md`): the step's in-loop kernel time is P0's bare loop on cold contexts plus
   the post-trade margin call. Run 0: warm bare 1.28 + margin 0.05 = step warm 1.29; + cold
   memo fill 0.26 = step cold 1.57 (A2 1.61). Run 2: 0.90 + 0.05 + 0.26 = 1.18 (A2 1.32).
   Floor for one run 1.57 / 1.21 s; 1.33 / 1.00 s per run where contexts are shared.

2. F2 (`f2/RECORD.md`): native entry `m2/native/nkern/nstep` (.pxd; books own arrays and
   outputs, units bound once a month, sums in an accumulator), step hooks `month_kernel`,
   `margin_post`; hosts `m2/nhost.py` (Python; modelx Cell compiled with native_kernels).
   Bit-equal on 9 captures (Python host) and runs 0, 2 (compiled host). Loop 1.41 / 0.80 s
   (Milestone I 2.72 / 2.39; A2 2.07 / 1.75; in-session Milestone I entry 1.92 / 1.55).
   Compiled host = Python host within noise.

3. F3 (`f3/RECORD.md`): 8 trials from the framework's funding solve (7 + 1 verification)
   on runberm's path; shared table bit-equal; valuation 3.31 -> 1.70 s, trials 33.3 -> 32.2 s;
   table 162 MB (sequential trials: no lockstep). Funding rule ~2.2 s a trial dominates.

4. F4 (`f4/RECORD.md`): fixed proportions at array level (`m2/fixedprop2.py`: `rebalance`
   24 lines; `ArrayPlan` applied by `apply_array_plan`, step dispatch; pro-rata funding
   between decisions). Identities 0 / 1e-15, shares exact, liquidity >= floor (+0.65 % max).
   Decision 1.05 ms (48-57 ns per held row + ~0.5 ms new issue); loop 1.22 s (m1) / 0.89 s
   (rows held) vs rule 8.28 / 7.73 s; rows max 5,044, 46 at the end (rule 9,345 peak).
   Milestone I funding rule with cash at the floor: 60 months, 2.6 s (replaced).

5. F5 (`f5/RECORD.md`): runs 0 and 2 captured on G2++ paths 1 and 2 with P0's capture script
   (wrapped: `m.Path[0]` -> `m.Path[S]`; roots `/root/alm_build/m2/capture_p<S>`), ~45 s per
   path. Bit-equal on both paths, both runs, replay and strategy, m1 and py entries. Loops
   within 7 % of path 0's.

6. F8 (`f8/RECORD.md`): pro-rata funding the default of every policy (`fixedprop2.prorata_funding`;
   'm1' option for identity); haircut rates as a table (bit-equal); new-issue table; per-path value
   table host `nhost.TableHost` (bit-equal). Bermuda rule 8 trials 39.3 -> 26.6 s, funding 15.7 ->
   0.98 s (3.7 %, target 2 % not met); b 541,594.6 -> 541,659.8 (+0.012 %), 9 trials to verify.
   Simple policy repeat on run 0's path 0.218 s (target 0.3 met; decisions+funding+rest 0.130).
   T-3 met to 50k rows / 10k candidates. F3 record corrected (funding share within its series).

7. F9 (`f9/RECORD.md`): part 2 counted and staged on the held rows of rule run 0 and the simple
   run (82.4 M / 34.3 M live flow-months; 32.6 / 36.3 live flows per row-month). Production
   11.4 ns per live flow warm, 12.5 cold (rule): equal to or faster than the early benchmarks
   like for like. Time: paid-flow scan 17 %, df_day call 20 %, z-spread exp 21 %, projected
   floats 23 %. Exact: inline memo + cursor -19 % warm (bit-equal); z-spread split -37 % (4 ulp);
   quarterly output about -50 % [estimate]; -march=native no gain, not bit-equal (FMA). Memo
   fill 0.09 s a run (F1's 0.26 overstated). F2's 31 % rows / 6 %: dropped rows hold 1.3 % of
   live flows.

8. F6 part 1 (`f6/RECORD.md`): decision-time analytics by item; per-path decision table
   (`m2/dectab.py`: held unit-table columns, buffer receipts, shocked values keyed by universe row;
   new cohorts from the new-issue table). Bit-equal (plans, months, records; 98 tables byte for
   byte). Rule repeat decisions 5.11 -> 1.60 s (wall 6.47 -> 3.04); optimiser 7.15 -> 3.20 s (its
   LP 2.3 s). First runs -6 %.

9. F10 (in progress, `f10/RECORD.md`): exact kernel change in `m2/native` (inline memo read,
   per-leg cursor): bit-equal with the Milestone I captures and F8's solve (x, 8 digests); solve
   3.27 -> 3.01 s, first trial 1.15 -> 0.98 s. Early stop and fewer trials analysed on recorded
   residuals (~0.46 s; 5 trials instead of 8, inferred). Compiled-Cells lever 2 and lockstep not
   started; 1 s not met.

## Running
- Nothing.

## Next
- F10 levers 2 (simple-policy run as compiled modelx Cells, crossings removed) and 5 (lockstep);
  early stop and an m2/ solve driver; then F6 parts 2-4 (scripts written), F7.

## Open questions
- F8: machine load about 1 during all F8 batches (another process); section 7 asks for none.
- F4: under top-ups at the tenor the book concentrates to 1-2 issues per class after the
  opening book runs off (46 rows from month 360). Wanted, or a minimum issue count per class?
