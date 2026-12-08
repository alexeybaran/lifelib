# Capture of the two comparator runs (P0 item A3)

What was captured, where it is, and how to load and check it. The data are outside the
repository (about 840 MB): `/root/alm_build/m2/capture/`. Only the scripts and small result
files are committed here.

## The runs

| Run | What | Spec (bench/w1_build.py) | Captured | Replay passes |
|---|---|---|---|---|
| 0 | W1 rule | `RunSpec(horizon=600, strategy=StrategySpec('rule', W1), merge=off)`, valuation 'all', no haircuts, no reinvestment (`between='fund'`) | 2026-12-08 20:45, 22.4 s in all | yes [ran] |
| 2 | W1 LP (mandate optimiser) | same with `StrategySpec('mandate', W1)` | 2026-12-08 20:46, 19.3 s in all | yes [ran] |

Both on the Milestone I compiled build: the one compiled model `/root/alm_build/core1/small`
with the W1 export `/root/alm_build/core1/w1` bound at load (`model.export.load(W1,
'core_model_cy')`), the core imported from `/home/user/alm_build/integ/devnotes/alm/core`
(the tree the build was made from; identical to `devnotes/alm/core` of this branch),
compiler checkout `/home/user/alm_build/review-plat1` on PYTHONPATH, CPython 3.13.18, one core
(`taskset -c 1`). Nothing was rebuilt.

## Commands

    export HOME=/root PYTHONPATH=/home/user/alm_build/review-plat1 ALM_BUILD=/root/alm_build/core1
    PY=/root/.venv-alm/bin/python
    cd devnotes/alm/experiments/m2/p0/capture
    taskset -c 1 $PY capture.py 0 /root/alm_build/m2/capture      # about 25 s, peak 2.5 GB
    taskset -c 1 $PY capture.py 2 /root/alm_build/m2/capture      # about 20 s, peak 2.6 GB
    taskset -c 1 $PY check.py 0 2                                   # the pass check, about 1 min

Any other W1 run id captures the same way (run 4, LP with monthly reinvestment and merging,
is the one X2 needs; see `../X1-SPEC.md` §3). Run 0 was captured with the script before two
changes that do not affect its files (the plans' unpicklable diagnostics are replaced by a
type name -- run 0's plans have none; `acc` starts at month 0).

## Files (under `/root/alm_build/m2/capture/`)

Pickles (protocol 5). Those marked * hold almcore objects and need `almcore` importable
(`loader.use_core()`); the rest are dicts of NumPy arrays and numbers.

| File | Content | Size run 0 / 2 |
|---|---|---|
| `path0/market.pkl` * | `set_info`, `scen_path`, `fixings`, `n_table`, `shock_list`, `shock_names` (to rebuild `ctx(t) = make_context(set_info, scen_path, t + 1, Shock('none'), n_table, fixings)`, bit-equal to the model's: checked in the manifest); `acc[t]`, `fxv[t]`, `date[t]`, `cash_rate[t]` | 24 MB (shared) |
| `path0/liabilities.pkl` | `payment[t]` (reporting currency), `closes`, `expected_flows[c]`, `value[c]`, `kr[c]` | 0.1 MB |
| `path0/universe.pkl` * | `csas`, `codes`, `opening_book`, `opening_weights`, `strategy_defaults` | 23 MB |
| `path0/pools_<key>.pkl` * | per decision month: the struck candidate pool (`book`) and the derivative strike cost (`dcost`); one file per strike-cost key (runs 0 and 2 share one) | 110 MB |
| `run<r>/log.pkl` | `model.replay.trade_log(R)`: the replay's input (books' flow arrays, fixing table, opening, per month acc, fxv, liability payment, dq, leg values, haircut rates, costs, FX, merges, the model's state) | 144 / 139 MB |
| `run<r>/books.pkl` * | `{cohort: LegBook}` of every cohort held or bought (unattached; `loader.Capture.attached(d)`) | 52 / 33 MB |
| `run<r>/opening.pkl` | opening `q`, `enc`, `cash`, `coll`, free cash, stated value | 0.04 MB |
| `run<r>/monthly.pkl` | per month t: the plan (as a dict), new cohorts, dq, trade cash, haircut, FX, costs, receipts and their haircut, `cash_pre`, `coll_pre`, `vm_pre`, `cash_call`, `mtm_pre`, `mtm_post`, `vm`, sweep, `liquidity_pre`, `cash_floor`, `operating_base`, `funding_need`, `value_pre`, merges; the closing state `q`, `enc`, `cash`, `coll`; at decisions the decision record (buffer, floor, offered, key-rate gaps, liquidity and buffer after) | 36 / 36 MB |
| `run<r>/plans.pkl` * | `{t: TradePlan}` (diagnostics included; the LP's HiGHS basis replaced by its type name) | 5 MB |
| `run<r>/values.pkl` | `{t: {cohort: {pv, pvc, pvd [npkg], lv [nleg]}}}`: unit values of every cohort valued in month t (held before, traded or bought), and at the opening close | 125 / 85 MB |
| `run<r>/month_rows.json` | `[Run.month_row(t)]`: Milestone I's read-back aggregates | 0.3 MB |
| `run<r>/decision_inputs.pkl` * | `DecisionInputs` at decisions 11, 299, 587 (what a strategy sees; for X10 and X4 timing) | 9 MB |
| `run<r>/run_spec.pkl` * | the RunSpec, the strategy's kind and parameters | small |
| `run<r>/manifest.json` | provenance, phase seconds of the capture process (not a timing measurement), file sizes, the in-process replay result, the context-rebuild check | copies in `results/` |

## Result of the check (`results/check.jsonl`) [ran]

`check.py` loads the files in a fresh process (no modelx), runs Milestone I's
`core/model/replay.py` (imported by file from the Milestone I tree) on `log.pkl`, then the
checks the replay does not make.

| | Run 0 | Run 2 |
|---|---|---|
| replay: closing cash, relative to balance | 7.6e-14 | 1.8e-13 |
| replay: worst month, cash relative to balance | 8.1e-13 | 2.9e-12 |
| replay: units, every month | 0 | 0 |
| replay: collateral, worst month relative | 3.3e-15 | 1.8e-15 |
| replay: opening value | 8.0e-15 | 5.6e-15 |
| no short cash leg / no oversold free units | 0 / 0 | 0 / 0 |
| months checked | 600 | 600 |
| total value from captured state and unit values vs `month_row.value` (worst relative) | 6.0e-16 | 4.5e-16 |
| derivative MTM per netting set from captured leg values vs `mtm(t, True)` | 8.9e-17 | 5.7e-17 |
| operating base, cash floor, liquidity, funding need recomputed vs the Cells | ≤ 1.6e-15 | ≤ 2.7e-15 |
| `month_row` cash, collateral, receipts, liability payment vs the monthly record | 0 | 0 |

**Pass**: the existing independent replay reproduces both runs from the capture. What the
replay cannot check, by its design (`replay.py` docstring): the market (accrual, FX), the
liability payments and the leg values per unit are taken from the model, not recomputed; the
plans are taken as given (it checks their effect, not how they were decided); haircut rates
are taken as given (none in W1). The extra checks above close part of that: values and
derivative MTM recompose the model's aggregates from the captured unit values, and the floor
and funding test recompose from captured cash. Not checked from the capture: that the
captured unit values are right (they are kernel outputs, tested against QuantLib in the core's
suite), the decisions themselves, and the buffer at decisions (needs the decision inputs;
three are captured).
