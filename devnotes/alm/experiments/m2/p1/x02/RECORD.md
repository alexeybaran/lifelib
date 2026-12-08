# X2 Monthly policies on the step harness, item by item

| | |
|---|---|
| Plan reference | hypothesis H2, experiment X2 (PLAN-M2 §8 line 425; P1 worker A item (2)); inventory `p0/X1-SPEC.md` §8 |
| Worker, dates | A2, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a2` (this record's commit); modelx, modelx-cython untouched (Milestone I build `/root/alm_build/core1`) |
| State | done: pass (20 of 20 items reproduce Milestone I bit for bit or meet the fixture; limits listed below) |

## Question
Can every monthly rule of Milestone I be stated on the step harness (`m2/step.py`,
`m2/decide.py`, `m2/reinvest.py`, `m2/outputs.py`) and reproduce Milestone I's figures? Which
rules need lot identity?

## Pass condition (fixed before running)
For every item of X1-SPEC §8 exercised by a captured run: the step in strategy mode (the run's
own strategy decides on inputs the harness builds; funding, reinvestment, merging, haircuts are
the step's) agrees with the Milestone I capture within T-1 (1e-12 relative), zero different
decisions, for all 600 months. Item 20 (new in M2, no Milestone I reference): a hand fixture
agrees, the zero-threshold case is the identity, and the accounting identities hold with
nonzero thresholds.

## Setup
- Harness: `devnotes/alm/m2/` (A2s, plain Python; Milestone I compiled kernels from
  `/root/alm_build/core1`), standard Python `/root/.venv-alm/bin/python`.
- Captures (`/root/alm_build/m2/capture/`): `run0`, `run2` (P0); `run3`, `run4`, `run2x`
  (run 2 with reproducibility 'exact'), `runberm`, `runenc`, `rungm` made here by
  `capture_x2.py` (the P0 procedure plus three additions, see its docstring). Each capture's own
  Milestone I replay check is in its manifest; logs `/root/alm_build/m2/a2/capture_*.out`.
  - `runberm`: a Bermuda-style funding trial on W1's base path (D&D haircuts with clock 'run',
    SBA_PARAMS, operating base 'decision', no buffer, sale mode 'priority', merging above 12).
    Not the framework's own model (no shifted paths, no kind 'llsba'; that kind only sets
    the priority sale mode, `frameworks/bermuda/assumptions.py:17`).
  - `runenc`: run 0's opening as a Position with half the units of the first 1,000 packages
    with a cash part encumbered; merging above 12.
  - `rungm`: run 0 with `buffer_mode='gross'`, `buffer_use='margin'` (items 8 and 11, which no
    W1 run exercises).
- `coverage.py RUN` runs the step in strategy mode and compares: the identity figures
  (`m2/compare.py`), decision records (buffer before/after, floor, candidates offered,
  liquidity after the decision, reinvestment sold), shortfall and limit breaches against
  Milestone I's `month_rows`, and the captured DecisionInputs (decisions 11, 299, 587 of runs
  0 and 2) field by field. It also counts what each capture exercises from its monthly record.
- `threshold_mta.py`: item 20.

## Results
All comparisons below are the worst over 600 months; 0 means bit-equal.

| Capture | identity, all figures | plan / cohort mismatches | decision records | DecisionInputs | shortfall, limit breaches | file |
|---|---|---|---|---|---|---|
| run0 (rule) | 0 | 0 / 0 | 0 (49 decisions) | 0 at 11, 299, 587 | 0, 0 | `results/coverage_0.json` |
| run2 (LP 'fast') | 0 | 0 / 0 | 0 | 0 at 11, 299, 587 | 0, 0 | `results/coverage_2.json` |
| run2x (LP 'exact') | 0 | 0 / 0 | 0 | not captured | 0, 0 | `results/coverage_run2x.json` |
| run3 (merge at decisions) | 0 | 0 / 0 | 0 | not captured | 0, 0 | `results/coverage_run3.json` |
| run4 (LP + reinvestment) | 0 | 0 / 0 | 0 | not captured | 0, 0 | `results/coverage_run4.json` |
| runberm | 0 | 0 / 0 | 0 | not captured | 0, 0 | `results/coverage_runberm.json` |
| runenc | 0 | 0 / 0 | 0 | not captured | 0, 0 | `results/coverage_runenc.json` |
| rungm | 0 | 0 / 0 | 0 | not captured | 0, 0 | `results/coverage_rungm.json` |

Replay mode (captured plans applied) is also bit-equal for all eight captures
(`../x01/results/identity_*_replay.json`).

### Item by item

Evidence counts are months (of 600) in which the item acted, from each capture's monthly record
(`exercised` in the coverage files).

| # | Item | Exercised by (evidence) | Result | Lot identity used by the harness |
|---|---|---|---|---|
| 1 | Cash accrual by currency; collateral at the CSA rate | all | equal | no |
| 2 | Receipts by currency | all | equal | no |
| 3 | Receipts haircut, before payment and trades | runberm (200 months) | equal | yes: holding-period clock from the row's origin (`pk_origin`) |
| 4 | Sale haircut | runberm (46) | equal | yes (same clock) |
| 5 | Liability payment | all | equal | no |
| 6 | Variation margin per netting set; call before trades | all (600; runberm 358) | equal | no |
| 7 | Cash floor on operating base 'current' / 'decision' | 'current' all W1; 'decision' runberm | equal | no |
| 8 | Funding need, buffer use 'cash' / 'margin' | 'cash' all W1; 'margin' rungm (71 funding months) | equal | no |
| 9 | Funding sale, pro rata / priority, encumbered excluded | pro rata run0 (1), run4 (115), rungm (71); priority runberm (59); with encumbrance runenc | equal | priority: a fixed order over (cohort, row) |
| 10 | Funding after a decision (up to 3 passes) | runberm (5 months 'rule+fund') | equal | no |
| 11 | Buffer net / gross, cash-flow bracket | net: all W1; gross: rungm; method 'none': runberm | equal | no |
| 12 | Monthly reinvestment | run4 (96 buying months; source 'saa', target 'next_decision') | equal | report only (`reinvest_born`) |
| 13 | Limits, measured monthly | run0 68, run2 89, run4 286, runberm 218 breach months | equal (keys and shares) | no |
| 14 | Trade application (checks, trade cash, costs, FX, entry cost) | all | equal | yes: sales name (cohort, row); purchases become cohort t+1 |
| 15 | Sweep after VM | all (run0 406, run2 598 months) | equal | no |
| 16 | Encumbrance carried, never sold, through merges | runenc (360 months encumbered; followed into merged cohorts 1000144, 1000288; cohort 0 sold in 13 months, free units only) | equal | yes, per row |
| 17 | Merging (at decisions / above a threshold) | run3 (49), run4 (10), runberm (4), runenc (4) | equal | yes: stable origin per package through the merge |
| 18 | Maturity: matured packages dropped | run0 370 months / 8,400 rows; run3 350 / 50,027 | equal | no |
| 19 | Shortfall flag | runberm (51 months) | equal | no |
| 20 | CSA threshold and MTA (new) | fixture; run 0 with thresholds | see below | no |

### Item 20: threshold and minimum transfer amount
`Policies.collateral(mtm, coll_pre, fc)` (`m2/step.py`): per netting set, exposure E in the CSA
currency, target `sign(E)·max(|E|−H, 0)`, kept at the carried balance if
`|target − balance| < MTA`. Used for the call before trades, for VM after trades, and in the
decision's liquidity after the plan (`decide._after_decision`). With both fields None, it is
Milestone I's `coll_matrix` call unchanged.
`results/threshold_mta.json`:
- hand fixture, 2 cases × 3 netting sets (two CSAs in USD, one in EUR): worst 8.9e-16 absolute;
- run 0 with H = MTA = 0 passed explicitly (the general branch): identity 0 in every figure;
- run 0 with H = 2 % and MTA = 0.5 % of each netting set's largest |MTM| (captured plans
  replayed): the collateral equals an independent scalar loop's rule (0 difference); cash
  identity 0; value moves only by costs and haircuts, 2.5e-15 relative; collateral carried =
  collateral × CSA accrual, 0. The MTA held the balance in 913 netting-set-months; the
  threshold reduced collateral in 912.

## Result against the pass condition
Pass. All 19 Milestone I items are reproduced bit for bit by the step in strategy mode and in
replay mode across eight captures; item 20 meets its fixture and identities.

## What this means
- H2 holds on the stacked step for everything Milestone I does, so axis A loses no rule by
  leaving Cells. The step carries cohorts with their origin ids and a (cohort, row) key; lot
  identity is needed exactly where X1-SPEC §8 said (items 3, 4, 9 priority, 12 report, 14,
  16, 17), and nothing else needed it.
- Two Milestone I behaviours the step must copy and the specification did not state:
  - `held_buffer` before the first decision is the buffer on the opening book when
    `buffer_at_open` (core default True), and in a decision month `funding_need` reads that
    month's own buffer after its trades (a reported figure only; the plan is the decision's).
    The first version used the previous decision's buffer: funding_need differed in 35
    decision months of rungm (all other figures equal). Fixed in `step.py`
    (`funding_need(..., held=)`, `opening_carry`) and `decide.held_buffer`.
  - Bit equality needs Milestone I's summation order (`../x01/RECORD.md`).
- Proposed for STATUS/PLAN (not edited): X1-SPEC §8's "exercised by" column should name
  `rungm` for items 8 ('margin') and 11 ('gross'), and `runberm`/`runenc` for 3, 4, 9
  priority, 10, 16, 19; no W1 run exercises them.

## Not done, limits
- The Bermuda framework itself: shifted paths, its trial Space, kind 'llsba', haircut clocks
  other than 'run'. `runberm` uses the framework's assumptions on W1's base path.
- Reinvestment sources 'decision' / 'hybrid' and targets 'current' / 'at_next_decision'
  (item 12): ported, but only 'saa' / 'next_decision' (run 4) is exercised.
- Flow books / supplied candidate rows (W1 has none; `new_cohort_from_pool` raises).
- Non-cash collateral: a design check in PLAN §1a. Walk-through of the carried state: posted
  assets would be `enc` on the poster's (cohort, row) (as item 16 already carries) plus a
  per-netting-set map to those rows with eligibility haircuts; received non-cash collateral is
  a held position outside the balance (not valued in `value`) unless re-used. `coll` stays the
  cash part. Not built.
- SAA drift (`saa_drift`) is not compared (read-back, not in the month's state).
- DecisionInputs were captured for runs 0 and 2 only; other runs are compared through their
  decisions and decision records.

## Failed or abandoned attempts
- `funding_need` under 'margin' at decision months (above).
- `matured_drop_months` was a placeholder (always 0) in the first coverage run; recounted
  from the captures (`coverage.py --exercised-only`).

## Reproduce
    cd devnotes/alm/experiments/m2/p1/x02
    HOME=/root PYTHONPATH=/home/user/alm_build/review-plat1 ALM_BUILD=/root/alm_build/core1 \
      taskset -c 1 /root/.venv-alm/bin/python capture_x2.py {run3|run4|run2x|berm|enc|gm}
    /root/.venv-alm/bin/python coverage.py 0 2 run3 run4 run2x runberm runenc rungm
    /root/.venv-alm/bin/python threshold_mta.py
