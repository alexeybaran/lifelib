# X15 (task) = PLAN-M2 X6: checkpoint and restart of the carry

| | |
|---|---|
| Plan reference | hypothesis H4, PLAN-M2 experiment X6 (this task's X15; PLAN-M2's X15 is policies as functions), axis B3; risk "the optimiser's basis lives outside Cells" |
| Worker, dates | A2, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a2`; Milestone I build `/root/alm_build/core1` |
| State | done: pass (replay, cold and warm restarts bit-equal over 13 and 37 months; restart cost about the period's share or less; warm basis cheap but not picklable as held) |

## Question
H4: detail after the fact can be had by re-running from a checkpoint with recorded trades.
Is a restart from a saved carry equal to the full run over a period with a funding sale, a
reinvestment and an optimised decision? What does a checkpoint cost (size), and what about
the solver's warm basis (in the carry if cheap, otherwise a restart solves cold)?

## Pass condition (fixed before running)
- Restart replaying the recorded trades: equal to the full run to T-1 (1e-12 relative to
  balance), every month of the period, zero different decisions.
- Cost about the period's share of a run.
- Re-deciding from the checkpoint: reported (cold and with the strategy's state restored);
  no pass threshold (PLAN: a re-solved optimisation can differ by about 1e-9).

## Setup
- `checkpoint.py RUN [--L 13]`: run4 (W1, LP annually + monthly reinvestment), strategy mode
  (decisions solved in the run, 'fast' reproducibility: the optimiser carries its basis
  from one decision to the next). A full run keeps every month's carry (`run_loop`
  checkpoints); the period is the first L = 13 months around an optimised decision that hold
  a funding sale and a reinvestment. A second identical run is stopped at k and its strategy
  object pickled (or, if it does not pickle, kept live in the process: its state is k's).
- Restarts from the pickled carry at month k: `replay` (recorded plans at decisions,
  funding and reinvestment recomputed by the step), `cold` (a fresh strategy object
  re-decides), `warm` (the strategy object at k re-decides, basis kept).
- Compared every month of the period with the full run: cash, collateral, value, value before
  the month's trades, cash floor, funding need, receipts, units of every cohort; worst
  absolute difference relative to the month's balance.
- One process under quiet-run, `taskset -c 3`, one repeat (the times are shares of the same
  process's full run, which keeps every month's carry).

## Results (`results/run4.json`, `results/run4_L37.json`)
Period A: checkpoint after month 220, months 221-233 (reinvestment 222 and 228, LP decision
227, funding sale 233). Period B (`--L 37`): checkpoint after 196, months 197-233 (LP decisions
203, 215, 227).

| Restart | worst difference / balance, A | months differing, A | worst, B | months differing, B | time, A: s (share of full run) | time, B |
|---|---|---|---|---|---|---|
| replay (recorded plans) | **0.0** | 0 of 13 | **0.0** | 0 of 37 | 0.108 (0.85 %) | 0.291 (2.7 %) |
| cold (fresh strategy) | **0.0** | 0 | **0.0** | 0 | 0.153 (1.2 %) | 0.460 (4.3 %) |
| warm (strategy at k) | **0.0** | 0 | **0.0** | 0 | 0.162 (1.3 %) | 0.515 (4.8 %) |

Full run 12.7 s (A's process) and 10.6 s (B's), keeping all 600 carries; the period is 2.2 % (A) and 6.2 % (B) of the months.
A second full run is bit-equal to the first (`second_full_run_vs_first`).

Checkpoint size (the carry at k, pickled): A 13.1 MB = receipts tables 10.2 MB + books 2.9 MB +
the rest 19 kB; B 10.4 MB.

Solver state: the strategy object does **not pickle** (the mandate's rules are local lambdas,
`decision_data.<locals>.<lambda>`) and does not deep-copy (`highspy.HighsBasis` is not
copyable). The warm state is one HiGHS basis in the decider session's column-generation cache
(`..._loops[...].loop.decider.session._cg[2]`): 598 columns + 1,136 rows at month 220 (622 +
1,136 at 196), i.e. **about 1.7 kB as int8 status arrays**: cheap enough for the carry.

- **H4 holds on this run**: a restart from a saved carry replaying the recorded trades equals
  the full run bit for bit over a period with a funding sale, reinvestments and optimised
  decisions; funding and reinvestment are recomputed by the step and agree.
- **Re-deciding also reproduces bit for bit**, cold or warm, over one and three LP decisions:
  in this run the warm basis does not change the solution (the PLAN allowed about 1e-9). So
  the binding decision's fallback (a restart solves cold) costs nothing in results here.
- **Cost**: replay costs less than the period's share of the run (0.85 % for 2.2 %; 2.7 % for
  6.2 %): the full run's months include its solves and decision-month work. Re-deciding adds the
  solves (cold 1.4x replay, warm 1.5-1.8x: warm was not faster).
- **Size**: three quarters of a checkpoint is the receipts tables, which the step builds from
  the books; whether they can be dropped from a checkpoint and rebuilt on restart was not
  tested.

## Result against the pass condition
- Replay equal to T-1: pass (0.0, every month, zero different decisions; two periods).
- Cost about the period's share: pass (below it).
- Re-deciding: reported: bit-equal cold and warm.

## Proposals for the plan (not edited)
- Binding decision "warm basis in the carry if cheap": it is cheap (about 1.7 kB) but held as a
  `HighsBasis` inside the strategy object, next to closures that do not pickle. If a warm
  restart across processes is wanted, the solver adapter should export the basis as status
  arrays in the decision state (and accept it back); otherwise cold restart is enough on this
  evidence.
- A checkpoint format could omit the receipts tables (78 % of its size) if they are rebuilt
  from the books on restart (to be tested for equality).

## Not done, limits
- One run (run4: LP annually + monthly reinvestment), two periods, both ending at 233; runs
  with other solvers or a degenerate LP (where the basis could pick another vertex) not tried.
- Warm restart was in process (the live object of a run stopped at k), not from a file: the
  object does not pickle.
- Times are one repeat; the full run keeps every month's carry, so it is slower than a plain
  run; the plain run4 loop was not timed here.
- Detail after the fact (H4's purpose) was checked through the figures compared above, not
  through a detailed-output reducer on the restart (X3's reducers would attach unchanged).

## Reproduce
    cd devnotes/alm/experiments/m2/p1/x15
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python checkpoint.py run4            # results/run4.json
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python checkpoint.py run4 --L 37    # results/run4_L37.json
