# P0-A3 Capture of the two comparator runs (with the monthly-loop measurements for A2)

| | |
|---|---|
| Plan reference | PLAN-M2.md v7 §10 P0, item A3 (and the measurements behind A2 §5 and §7); experiment X1 (its comparator); hypotheses H1, H3, H5, H6 (inputs only) |
| Worker, dates | P0 worker A, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a` (from 0c861190): capture 9f5579b5; measurements and this record in the commit that adds this file. Milestone I core tree = `integ` f7f104a5 (identical to `devnotes/alm/core` on this branch). modelx `/home/user/modelx` cf0da32 (0.33.0); modelx-cython `/home/user/alm_build/review-plat1` dbca747 |
| State | done: pass |

Marks: **[ran]** I ran it; **[read]** I read the file or code cited; **[inferred]** reasoned, not run.

## Question

Can the two comparator runs of X1 -- W1 run 0 (the rule) and W1 run 2 (the LP mandate) -- be
captured once from Milestone I's compiled build, so that X1's step can later be fed the same
inputs and compared month by month, without running Milestone I again?

Secondary (for A2 §5 and §7): what does Milestone I's monthly loop cost, and what is the
floor of its library calls when the model around them is removed?

## Pass condition (fixed before running)

From the task message for A3 (PLAN-M2 §10): "Milestone I's `replay.py` reproduces each run
from the capture, or the report explains what it cannot check." [read]

The measurements have no pass condition of their own; they feed X1-SPEC §5 and §7.

## Setup

Environment [ran]:
- CPython 3.13.18, `/root/.venv-alm/bin/python`; `HOME=/root`;
  `PYTHONPATH=/home/user/alm_build/review-plat1`; `ALM_BUILD=/root/alm_build/core1`.
- Build: the one compiled model `/root/alm_build/core1/small`, with the W1 export
  `/root/alm_build/core1/w1` bound at load (`model.export.load(W1, 'core_model_cy')`).
- Core imported from `/home/user/alm_build/integ/devnotes/alm/core`, because the
  `almcore_path` guard requires the tree named in `core1/pkg/SOURCE.txt`. That tree equals
  this branch's `devnotes/alm/core`: `git diff f7f104a5 HEAD -- devnotes/alm/core` is empty
  [ran]. Nothing was rebuilt.
- One core (`taskset -c 1`).

Runs [read: `capture/results/manifest_run0.json`, `manifest_run2.json`, field `spec`]:

| Run | Spec |
|---|---|
| 0 | `RunSpec(opening=Scaled(1.05), strategy=StrategySpec('rule', …limits issuer 2 %, rating BBB ≤ 30 %, A ≤ 50 %…), horizon=600, decision_every=12, valuation='all', merge=MergePolicy(False, 0), haircuts=None)` |
| 2 | the same with `StrategySpec('mandate', …)` |

Both runs have the following properties (from `run_spec.pkl` and cells_run.py [read]):
- decisions at months 11, 23, …, 587 (49 decisions);
- `between='fund'`, so there is no monthly reinvestment;
- no merging, no haircuts, no encumbrance.

Scripts (all under `experiments/m2/p0/`):

| Script | What it does |
|---|---|
| `capture/capture.py RUN OUT` | Runs the phases as `perf/full_run.py` does, then writes the files listed below. Runs `model/replay.py` in-process and checks that the market context is rebuilt bit-equal. |
| `capture/loader.py` | `use_core()`, `Capture(root, run)`. |
| `capture/check.py RUNS…` | The pass check, in a fresh process with no modelx. |
| `measure_monthly_floor.py RUN` | Hot loop of the monthly library calls over the captured months. |
| `monthly_loop_components.py` | Arithmetic on perf/REPORT's committed attribution. |
| `measure_reduce_cost.py` | Cost of B2's reductions at W1 size (H3). |

The full file list, with sizes, is in `capture/MANIFEST.md`.

Inputs and outputs (outside the repository, 842 MB in all) [ran `du`]:

| Folder | Size |
|---|---|
| `/root/alm_build/m2/capture/path0/` | 149 MB |
| `/root/alm_build/m2/capture/run0/` | 354 MB |
| `/root/alm_build/m2/capture/run2/` | 339 MB |

Logs are in `/root/alm_build/m2/a/`. Regenerate the data with the commands under Reproduce.

## Results

### Capture and replay [ran]

Source: `capture/results/check.jsonl` (written by `check.py` in a fresh process) and
`capture/results/manifest_run{0,2}.json`.

| | Run 0 | Run 2 |
|---|---|---|
| replay: closing cash, relative to balance | 7.6e-14 | 1.8e-13 |
| replay: worst month, cash relative to balance | 8.1e-13 | 2.9e-12 |
| replay: units, every month | 0 | 0 |
| replay: collateral, worst month, relative | 3.3e-15 | 1.8e-15 |
| replay: opening value | 8.0e-15 | 5.6e-15 |
| short cash leg / oversold free units | 0 / 0 | 0 / 0 |
| months checked | 600 | 600 |
| total value from captured state × captured unit values vs `month_row.value` (worst relative) | 6.0e-16 | 4.5e-16 |
| derivative MTM per netting set from captured leg values vs `mtm(t, True)` | 8.9e-17 | 5.7e-17 |
| operating base, cash floor, liquidity, funding need recomputed vs the Cells | ≤ 1.6e-15 | ≤ 2.7e-15 |
| `month_row` cash, collateral, receipts, liability payment vs the monthly record | 0 | 0 |
| market context rebuilt from `market.pkl` vs the model's, on unit values | bit-equal | bit-equal |
| capture process, total seconds (not a timing measurement) | 22.4 | 19.3 |
| capture process, peak RSS | 2.5 GB | 2.6 GB |

The in-process replay (`manifest_run*.json`, field `replay`) and the fresh-process replay
(`check.jsonl`) give identical figures [ran].

### Milestone I's monthly loop, from perf/REPORT [computed from committed files]

Source: `results/monthly_loop_components.json`, made by `monthly_loop_components.py` from
`perf/results/attribution.json` and `perf/results/full/w1_ex_r{0,2}_cells_1.json`. The rule
for what counts as monthly is in X1-SPEC §5.

| Component counted as monthly | Run 0 (s) | Run 2 (s) |
|---|---|---|
| Valuation of the book | 1.484 | 1.180 |
| Receipts | 0.224 | 0.253 |
| Collateral and netting (monthly share) | 0.151 | 0.147 |
| Trade application (monthly share) | 0.224 | 0.165 |
| Plan checks (monthly share) | 0.052 | 0.058 |
| Funding sale | 0.024 | 0.000 |
| Cell evaluations (monthly share) | 0.564 | 0.589 |
| **Sum, measured** | **2.72** | **2.39** |
| Sum, predicted by the component model | 2.15 | 2.32 |
| 3x target (sum / 3) | 0.91 | 0.80 |

For comparison, the whole of W1 run 0 compiled takes 13.93 s median (perf/REPORT.md, table
"W1 compiled") [read].

### Floor of the same library calls with no model around them [ran]

Source: `results/monthly_floor_run{0,2}.json`. Measured with `measure_monthly_floor.py` under
`quiet-run`, on core 1, minimum of 3 repeats. Load average at start was 0.23–0.52 (recorded
in the JSON).

| | Run 0 | Run 2 |
|---|---|---|
| cohort-months valued | 11,958 | 11,802 |
| package rows valued (sum over months) | 3,648,536 | 3,993,782 |
| of which live (units ≠ 0, not matured) | 2,520,798 | 669,634 |
| `assetlib.values` alone, all months (s) | 1.039 | 0.662 |
| values + `receipts_ccy` + `mtm_by_netting` (s) | 1.356 | 0.947 |
| 12 sample months: per-cohort calls (s) | 0.0213 | 0.0141 |
| the same months, one stacked call per month (s) | 0.0227 | 0.0144 |
| the same months, live rows only (s) | 0.0229 | 0.0076 |
| stacked result equals per-cohort | yes | yes |

### Cost of output reductions at W1 size (for H3) [ran]

Source: `results/reduce_cost.json` from `measure_reduce_cost.py`, under `quiet-run` on core 1,
minimum of 7 × 600 months. The inputs are synthetic arrays of run 0's mean row count (6,081
package rows, 8 figures); the cost depends only on sizes. Load at start was 0.92.

| Reduction per 600 months | Seconds |
|---|---|
| portfolio sums | 0.006 |
| class × currency (24 groups) | 0.034 |
| cohort (25 groups) | 0.079 |
| all three plus a weighted mean | 0.123 |

## Result against the pass condition

**Pass** [ran]. Milestone I's `core/model/replay.py`, run on the captured `log.pkl` in a fresh
process, reproduces both runs:
- cash to 2.9e-12 of balance in the worst month;
- units exactly;
- collateral to 3.3e-15.

The extra checks recompose the value, the derivative MTM, the floor and the funding need from
the captured state and unit values to 2.7e-15 or better.

The replay cannot check the following. It takes them from the model by design
(`replay.py` docstring [read]):

| Not checked by the replay | Partly covered by the extra checks? |
|---|---|
| the market: cash accrual and FX | no |
| the liability payments | no |
| the leg values per unit | yes: value and MTM are recomposed from them |
| the plans: their effect is checked, not how they were decided | no |
| the haircut rates (W1 has none) | no |
| that the unit values themselves are right: they are kernel outputs, tested against QuantLib in the core's suite | no |

## What this means

1. **X1 has a fixed, checked comparator.** [ran] The step can be fed:
   - the captured market, rebuilt by `make_context` bit-equal;
   - the liability payments;
   - the opening position;
   - the plans at decisions.

   It can then be compared month by month on cash, units, collateral and value without
   running Milestone I.
2. **The carry must hold the solver's warm state.** [ran] The LP plan's diagnostics carry a
   HiGHS basis (`diagnostics['pricing']['warm']['basis']`, type `highspy._core.HighsBasis`).
   It does not pickle, and the warm state lives on the strategy object (`Run.strategy()`),
   outside Cells. A checkpoint of the carry therefore needs an explicit, serialisable
   solver-state field, or a rule that a restart from a checkpoint solves cold. For the LP,
   warm and cold agree to about 1e-9, by session.py's docstring [read]. This is in
   X1-SPEC §1.
3. **The 3x rule on the monthly loop cannot be met by restructuring alone on run 0.**
   [ran + computed]
   - The identical library calls with no model around them take 1.36 s.
   - The 3x target is 0.91 s.
   - So, with today's valuation kernel and today's rows, at most about 2.0x is attainable on
     run 0. Valuation alone (1.04 s) is above the target.
   - Stacking cohorts into one call gains nothing: 0.0227 vs 0.0213 s.
   - Run 2 can reach about 3x only if the step stops valuing zero-unit rows: live rows are
     17 % of the rows valued, and the live-only call takes 54 % of the time.

   X1-SPEC §5 states the options. This finding bears on how §9's 3x rule is posed, not on
   whether X1 is worth running.
4. **Runs 0 and 2 do not exercise these policies:** reinvestment, merging, haircuts and
   encumbrance [read: run spec]. X2 needs further captures: W1 run 4 at least, and a Bermuda
   trial for haircuts. `capture.py` takes any W1 run id. See X1-SPEC §3 and §8.

## Not done, limits

- Run 4 and the Bermuda trial are not captured. They are not part of A3. Capturing them is
  one command each for W1, and about 25 s, which I inferred from runs 0 and 2.
- The decision inputs are captured at three decisions only: 11, 299 and 587. They are
  enough to time a strategy (X4, X10), not to replay all 49 decisions from inputs.
  `--decision-inputs` takes any list.
- The LP's HiGHS basis is not in the capture. Only its type name is recorded.
- The capture process's phase seconds are not timing measurements: the process was not under
  `quiet-run`. Milestone I's timing is perf/REPORT's.
- The floor measurement times library calls on captured inputs. It does not time building
  the 600 contexts, attaching the books or building the receipts tables. Together these take
  0.40 s (run 0) and 0.32 s (run 2) (`setup_s` in the JSON); the split between them was not
  measured. Some of this is real step work, so the floor is a lower bound, not an achievable
  figure [inferred].
- For run 0, the same three library calls sum to 1.86 s inside the run and 1.36 s in the hot
  loop. The in-run figure is valuation 1.484 + receipts 0.224 + collateral 0.151, from
  `results/monthly_loop_components.json`. I have not explained the difference; caches and
  memory traffic are my guess [inferred].

## Failed or abandoned attempts

1. **Run 0, first capture, failed** [ran]: `KeyError: month -1 is not a time node` on
   `P.acc(-1)`. The cash accrual has no node at -1; FX does. Fixed by taking `acc` over
   0..T-1. Rerun passed.
2. **Run 2, first capture, failed** [ran] while writing `plans.pkl`:
   `TypeError: cannot pickle 'highspy._core.HighsBasis'`. Fixed by a recursive `picklable()`
   that replaces unpicklable leaves by their type name. The replaced paths are recorded in the
   manifest (`plan_parts_not_picklable`). Run 0 was captured before this change and before the
   `acc` fix to the start month. Both changes leave run 0's files unchanged, because run 0's
   plans have no basis.
3. **Pool file names, first version** [ran]: the names used Python's `hash(key)`, which
   differs between processes. Changed to the md5 of `repr(key)` before the final captures.
4. **`check.py`, first version** [ran]: it compared the liability payment after an FX
   multiplication. The payment is already in the reporting currency, so I fixed it to compare
   directly. It also lacked `use_core()` and could not unpickle the RunSpec; I added the call.
5. **Stacked-book valuation** [ran]: tried as a way to the 3x rule. It gave no gain
   (0.0227 vs 0.0213 s, table above). Kept as a result, not pursued.

## Reproduce

Run from `devnotes/alm/experiments/m2/p0/` on branch `alm/m2-a`. The build
`/root/alm_build/core1` and the integ tree at f7f104a5 must exist.

    export HOME=/root PYTHONPATH=/home/user/alm_build/review-plat1 ALM_BUILD=/root/alm_build/core1
    PY=/root/.venv-alm/bin/python
    # A3 capture (correctness, no lock needed); about 25 s and 2.6 GB each
    (cd capture && taskset -c 1 $PY capture.py 0 /root/alm_build/m2/capture)
    (cd capture && taskset -c 1 $PY capture.py 2 /root/alm_build/m2/capture)
    # the pass check, fresh process, about 1 min -> capture/results/check.jsonl
    (cd capture && taskset -c 1 $PY check.py 0 2)
    # monthly-loop floor (timing: under the lock), one run per locked command
    /home/user/alm_build/quiet-run taskset -c 1 $PY measure_monthly_floor.py 0 > results/monthly_floor_run0.json
    /home/user/alm_build/quiet-run taskset -c 1 $PY measure_monthly_floor.py 2 > results/monthly_floor_run2.json
    /home/user/alm_build/quiet-run taskset -c 1 $PY measure_reduce_cost.py > results/reduce_cost.json
    # components of Milestone I's monthly loop (no run; reads perf/results)
    $PY monthly_loop_components.py
