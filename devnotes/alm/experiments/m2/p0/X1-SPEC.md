# P0-A2 Specification of experiment X1 (the step contract)

| | |
|---|---|
| Plan reference | PLAN-M2.md v7 §6 A (step contract, A2c/A2s/A2w), B (B2/B3), S (S2); §8 H1, H2, H3, H5, H6; §9 (3x rule); §10 P0 item A2 |
| Worker, dates | P0 worker A, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a` (from 0c861190). Milestone I core = `devnotes/alm/core` (identical to integ f7f104a5) |
| State | done: specification. Its measurements are in `RECORD.md` and `results/` |

Marks:
- **[read]** I read the code at the location cited. Line numbers are in `core/model/cells_run.py` unless another file is named.
- **[ran]** measured or run in this work.
- **[inferred]** reasoned, not run.

Sections 1–9 follow the nine items of the task.

---

## 1. The carry record

**Rule.** The carry is everything month t hands to month t+1 (PLAN §6 A). The mapping table
below accounts for every Cell of `Path[s].Run[r]` in four classes:
- **carry**: passes between months;
- **input**: run- or path-level, the same for every month's step, or a per-month market or
  liability figure;
- **within-month**: computed and dropped inside the step;
- **emitted**: an output, not needed by the next month.

No Cell is unmapped. [read: every `def` in `cells_run.py`, 1,344 lines, listed by `grep -n "^def "`]

### 1.1 Fields

Shapes: `C` currencies (2 in W1), `NS` netting sets, `D` cohorts held, `n_d` packages of
cohort d.

| Field | Type, shape | Meaning | Milestone I source |
|---|---|---|---|
| `t` | int | the last month completed (the carry is the state "after month t"); the opening carry has `t = v0 - 1` | `qty(v0-1)` convention :265 |
| `qty` | `{cohort id: float64[n_d]}` | units held per package, by cohort. Matured packages are kept at zero units until the cohort is merged or dropped (Milestone I keeps them, :231 `pf.apply`). A stacked layout (one array over all rows with `cohort[n]`, `row[n]`) is allowed if `(cohort, row)` stays recoverable | `qty(t)` :265 |
| `enc` | `{cohort id: float64[n_d]}`, only cohorts with an encumbered unit | units posted or pledged (not sellable). Milestone I posts none during a run; it only carries the opening ones | `enc(t)` :280 |
| `books` | `{cohort id: attached book}` | registry of every cohort held:<br>• opening (ids from the position);<br>• bought at a decision (`t+1`);<br>• bought by monthly reinvestment (`t+1` in a month without a decision);<br>• supplied rows (`FLOW_BASE+t+1`);<br>• merged (`MERGE_BASE+t+1`, with its `rowmap` and `ids`).<br>Each book carries `pk_origin` (stable origin id per package: holding period, haircut clock, sale tie-break). Books are immutable once created; the carry only adds and drops entries. A book's receipts table `R` (`cohort_R` :188) is computed once per cohort and belongs with it | `cohort(d)` :167, `merged(d)` :253, `books(t)` :219, `cohort_R` :188 |
| `cash` | float64[C] | cash by currency, after the sweep | `cash(t)` :881 |
| `coll` | float64[NS, C] | collateral held per netting set as cash by currency (> 0 held from the counterparty) | `coll(t)` :353 |
| `last_decision` | int (-1: none) | latest decision month at or before t. Closed form from the RunSpec (`spec.py` `last_decision`); carried for checkpoints | `last_decision(t)` :976 |
| `dec.saa` | `{bucket key: weight}` | the SAA weights measured after the latest decision; the monthly reinvestment targets them | `saa(dm)` :535 |
| `dec.buy_rows` | int64[k] | rows of the latest decision's candidate template it bought (reinvestment sources `'decision'`, `'hybrid'`) | `decision(dm)['plan'].buy_rows`, read in `reinvest_pool` :622 |
| `dec.held_buffer` | float | the buffer on the book left by the latest decision (or at the opening if `buffer_at_open`) | `held_buffer` :981 → `buffer_after(d)` :1057 |
| `dec.value` | float | total value after the latest decision (or the opening value). Needed only when `operating_base='decision'` | `operating_base` :1161 → `value(d)` |
| `reinvest_born` | frozenset[int] | cohorts bought by monthly reinvestment since the latest decision (the decision reports what it sells of them) | `reinvest_born(t)` :916 |
| `reinvest_spent` | float | reinvestment spending since the latest decision (`plan(u).diagnostics['spent']`) | `reinvest_sold(t)` :931 |
| `strategy_state` | opaque, must serialise | the strategy object's state between decisions. For `MandateStrategy`:<br>• `_loops` → `mandate.Decisions` (= `policy.InnerLoop`), holding `Decider.session`: the HiGHS instance, the **last basis**, the CSC structure cache and the active column set;<br>• the decision counter `_trial`, `_k`;<br>• `counts`.<br>For the rule: none (`RuleStrategy` keeps `params` only) | `strategy()` :43; `portfoliolib/strategy.py:194-225`; `mandate/policy.py:38-57`; `mandate/xmandate.py:703-723` |

Derived each month, not carried:
- `merge_ids`, which the merge policy recomputes from `qty`;
- months held, from `pk_origin` (`helpers.py:33` `months_held`);
- `decision_index`, in closed form.

**The solver state is a real carry field, and the plan must decide how to treat it**
[read, ran]:
- W1 run 2 runs with reproducibility `'fast'` (the default, `strategy.py:208-212`). Its
  `Decider` therefore builds a `Session` in mode `'warm'` (`xmandate.py:720-721`), and each
  decision starts from the previous decision's basis.
- The basis is a `highspy._core.HighsBasis`. It does not pickle: the A3 capture had to drop it
  (`capture/results/manifest_run2.json`, `plan_parts_not_picklable`).

Two consequences:
1. A checkpoint (a saved carry) cannot hold today's solver state. Either the carry stores the
   basis as plain arrays (column and row statuses by label; `session.py:123` `to_basis` and
   `:131` `statuses` already convert), or a restart from a checkpoint solves cold.
2. Cold and warm agree only to about 1e-9 (`session.py` docstring). So a re-run from a
   checkpoint does not reproduce the original decisions to T-1's 1e-12 unless it either
   replays the recorded plans (B3) or restores the basis exactly. With `'exact'`
   reproducibility (mode `'cold'`), there is no solver state at all.

### 1.2 Mapping of every Cell

| Cell (line) | Class | Carry field or where it goes |
|---|---|---|
| `run_spec` 29, `v0` 34, `last` 38, `param` 47, `is_decision` 51, `csa_ccy` 59, `csa_rate_ccy` 63, `trial_id` 970, `decision_index` 964, `receipts_months` 596, `floor_close` 1197 | input (run) | RunSpec, parameters, calendar |
| `ctx` 55 (= `Path.ctx`) | input (month) | `month_inputs.ctx` |
| `opening` 69, `opening_coll` 142, `opening_cash` 150, `id_opening` 158 | input → **initial carry** | `qty`, `enc`, `books`, `cash`, `coll` at `t = v0-1` |
| `resupplied` 127 | input (path) | the book registry, at the opening |
| `cohort` 167 | **carry** | `books` |
| `shared` 182, `cohort_R` 188 | carry (with the book) / input | `books[d].R`. For the shared opening book, the path's `opening_R` |
| `val` 194, `dval` 201, `vals` 224 | within-month | unit values at close t. For the shared opening book: the path table `opening_val` (an A3-style per-path table that exists today) |
| `rval` 211 | within-month (decisions) | value and risk at decisions |
| `books` 219 | **carry** | `books` |
| `qty_pre` 231 | within-month | units after trades, before merging |
| `merge_ids` 238 | within-month | the merge policy's output |
| `merged` 253 | **carry** (new entry) | `books[MERGE_BASE+t+1]` |
| `qty` 265 | **carry** | `qty` |
| `enc` 280 | **carry** | `enc` |
| `haircut_rates` 302, `haircut_masks` 312, `sale_haircuts` 443 | within-month (the masks can be cached with the book) | from `books[d].pk_origin` and the RunSpec haircuts |
| `receipts_detail` 317, `receipts` 330, `cash_pre` 334, `coll_pre` 338, `mtm` 343, `vm` 361, `call_pre` 366, `vm_pre` 371, `cash_call` 378, `liquidity_pre` 384, `liquidity_before_call` 390 | within-month | step identities |
| `coll` 353 | **carry** | `coll` |
| `new_cohorts` 395 | within-month → carry | new entries in `books` and `qty` |
| `held_after_decision` 411, `after_decision` 421, `liquidity_after_decision` 437 | within-month (decisions) | |
| `plan` 448, `fund_where` 521, `trades` 834, `sweep` 862 | within-month | the policies and the plan of the month |
| `bucket_keys` 529 | within-month | |
| `saa` 535 | **carry** (at decisions) | `dec.saa` |
| `cash_target` 543, `target_buffer` 549, `cf_extended` 606 | within-month (reinvestment months) | |
| `reinvest_pool` 622, `reinvest_pool_ndec` 666, `reinvest` 681 | within-month; they read the carry | `dec.buy_rows`, `last_decision`, and the path's template `Universe.template(dm)` (input) |
| `holdings_by_label` 748 | within-month | |
| `cash` 881 | **carry** | `cash` |
| `decision` 895 | within-month (decision months) | it reads the child `Decision[t]` (see below) |
| `reinvest_born` 916 | **carry** | `reinvest_born` |
| `reinvest_sold` 931 | within-month; it reads the carry | `reinvest_spent`, `reinvest_born` |
| `last_decision` 976 | **carry** (closed form) | `last_decision` |
| `held_buffer` 981 | **carry** | `dec.held_buffer` |
| `funding_need` 990, `operating_base` 1161, `cash_floor` 1188 | within-month; they read the carry when `operating_base='decision'` | `dec.value` |
| `stress_dmtm` 1011, `stress_fx_ratio` 1028, `linear_dmtm` 1037, `buffer` 1050, `buffer_on` 1062, `stressed_change` 1091, `expected_receipts` 1105, `buffer_cf` 1118, `liab_window` 1133, `window_receipts` 1144, `deriv_cohort` 1150 | within-month (decisions; with `buffer_method='cashflow'` and monthly reinvestment, also in reinvestment months through `target_buffer`) | |
| `buffer_after` 1057 | **carry** at decisions | `dec.held_buffer` |
| `strategy` 43 | **carry** | `strategy_state` |
| `shortfall` 888, `kr_gap_left` 954, `limit_breaches` 768, `saa_drift` 823, `valued` 1204, `mv` 1214, `value` 1224, `value_pre` 1233, `position` 1242, `live_packages` 1249, `live_flows` 1253, `id_cash` 1260, `id_units` 1282, `id_value` 1306, `floor_gap` 1316, `month_row` 1328 | emitted | B2 reductions. `value_pre` is also within-month, as the base of the cash floor |
| `Decision[t]`: `ctx`, `pool_struck`, `pool`, `pool_dcost`, `pool_values`, `pool_risk`, `flow_pool`, `margin_kind`, `stresses`, `stress_names`, `linear_dvd`, `pool_dvd`, `unit_dvd`, `bracket`, `pool_window`, `settings`, `held`, `issuer_codes`, `cands`, `n_offered`, `buffer`, `floor`, `inputs`, `plan`, `bought`, `new_cohort`, `new_units`, `new_flow_cohort`, `new_flow_units`, `gap_pre`, `gap_post` (`cells_decision.py`) | within-month (decision months) | `inputs()` is the strategy's `DecisionInputs`. `new_cohort` and `new_flow_cohort` become `books` entries |
| `Path[s]`: `set_info`, `scen_source`, `scen_path`, `fixings`, `ctx`, `ctx_shock`, `acc`, `fxv`, `pool_struck`, `risk_plan`, `opening_book`, `opening_R`, `opening_val`, `opening_dval`, `opening_risk`, `dval_of`, `liab_payment`, `liab_value`, `liab_kr`, `liab_ladder` (`cells_path.py`) | input (path) | `month_inputs` or path data (§2) |

### 1.3 Corrections to the docstring's month order [read]

The docstring of `cells_run.py` (lines 13-22) lists the sweep under step 4, before variation
margin. The code sweeps **after** variation margin:
- `sweep(t)` :862 sweeps `cash_pre + trades.cash + vm.sum`;
- its docstring says "AFTER the variation margin", review finding 5.

The step must follow the code. §2 gives the order as coded.

---

## 2. Step signature, month inputs, order of operations

    step(carry: Carry, month_inputs: MonthInputs, policies: Policies, strategy: Strategy)
        -> (carry': Carry, emitted: dict)

`month_inputs` for month t holds only what the market and liabilities give that month, plus
handles for what a decision may request. Nothing realised after node t+1 may be in it.

| Field | Shape | Milestone I source | When |
|---|---|---|---|
| `t`, `date`, `is_decision` | int, date, bool | `ctx(t).date`, `is_decision` :51 | every month |
| `ctx` | MarketContext at node t+1, base | `Path.ctx(t)` (cells_path :41) | every month |
| `acc` | float64[C] cash accrual factors for month t | `Path.acc(t)` :50 | every month |
| `fxv` | float64[C] FX to the reporting currency at close t | `Path.fxv(t)` :55 | every month |
| `liab_payment` | float, reporting currency | `Path.liab_payment(t)` :115 | every month |
| `fixings` | path table (static) | `Path.fixings()` :34 | for receipts of new cohorts |
| `opening_tables` | the shared opening book's `R`, `val(t)`, `dval(t)`, `risk(t)` | `Path.opening_*` :85-98 | when the opening book is shared |
| `ctx_shock(j)` | callable → shocked context | `Path.ctx_shock` :46 | decisions, and stressed buffers in reinvestment months; lazy |
| `liab` at the latest close | `value`, `kr`, `ladder(edges)`, `expected_flows` | `Path.liab_value/kr/ladder` :121-132, `Liabilities.expected_flows` | decisions and buffer windows; lazy |
| `pool(key)` | the struck candidate pool at decision t | `Path.pool_struck(dm, key)` :61 | decisions; lazy |
| `template(dm)` | the latest decision's candidate template | `Universe.template(dm)` | reinvestment months; lazy |

`policies`, in their stated order:
- funding;
- reinvestment;
- sweep;
- cash floor and buffer;
- merging;
- haircut rules.

Each is a plain function of the carry and the month's identities; the choice between plain
functions and Cells is X15.

`strategy` is called at decisions only, with `DecisionInputs` (`cells_decision.py:217`).

**Order inside month t, as Milestone I does it** [read]:

| # | Operation | Cells |
|---|---|---|
| 1 | Accrue: `cash_pre = cash·acc + receipts − liab_payment`; `coll_pre = coll·acc[csa_rate_ccy]` | `cash_pre` :334, `coll_pre` :338 |
| 2 | Receipts per cohort on `qty(t-1)`, less the haircut on receipts | `receipts_detail` :317 (`pf.receipts_ccy`) |
| 3 | Liability payment | `Path.liab_payment` via `cash_pre` |
| 4 | Value the held book at close t (every cohort under `valuation='all'`); MTM per netting set before trades; margin call on unchanged positions; `cash_call`; `liquidity_pre` | `val` :194, `mtm(t, False)` :343, `vm_pre` :371, `cash_call` :378, `liquidity_pre` :384 |
| 5 | Cash floor on the operating base (`value_pre(t)` every month under `'current'`) and the funding need | `operating_base` :1161, `cash_floor` :1188, `funding_need` :990 |
| 6 | The month's plan:<br>• **decision month**: `Decision[t].inputs()` → `strategy.decide`. If liquidity after the plan and its margin call is still below the floor plus the post-trade buffer, up to three passes of the funding rule with relief;<br>• **other months**: the funding rule if the need is > 0. Otherwise reinvestment if `between='reinvest'`, else an empty plan | `plan` :448, `decision` :895, `reinvest` :681 |
| 7 | Apply the plan: check against holdings and encumbrance; dq by cohort; trade cash at close values less the sale haircut; costs; FX conversions; entry cost of off-mid derivatives | `trades` :834 (`pf.check_applied`, `mh.plan_trades`, `mh.plan_fx`) |
| 8 | New cohorts into the registry; units after trades (matured packages dropped) | `new_cohorts` :395, `cohort` :167, `qty_pre` :231 |
| 9 | Variation margin: collateral reset to the post-trade MTM per netting set in the CSA currency | `mtm(t, True)`, `coll` :353, `vm` :361 |
| 10 | Sweep foreign cash to the reporting currency, after VM, at the FX cost | `sweep` :862 |
| 11 | `cash = cash_pre + trade cash + vm + sweep` | `cash` :881 |
| 12 | Merge cohorts if the policy says so; carry encumbrance through the merge | `merge_ids` :238, `merged` :253, `qty` :265, `enc` :280 |
| 13 | At decisions, update the decision state: SAA weights, buffer after, value after; reset `reinvest_born` and `reinvest_spent` | `saa` :535, `buffer_after` :1057, `reinvest_born` :916 |
| 14 | Emit the requested reductions | `month_row` :1328 and the emitted Cells of §1.2 |

---

## 3. Inputs to capture, and format

Done in A3 for W1 runs 0 and 2 (`capture/MANIFEST.md`, `RECORD.md`). Data are in
`/root/alm_build/m2/capture/` (842 MB) and loaded by `capture/loader.py`.

**Format.** Pickle protocol 5 files of dicts of NumPy arrays. Files that hold almcore objects
(books, plans, RunSpec, CSA table, pools) need `loader.use_core()`. Market contexts are not
picklable, so they are rebuilt from their ingredients:
`make_context(set_info, scen_path, t+1, Shock('none'), n_table, fixings)`. The rebuild is
checked bit-equal [ran].

What X1 reads from the capture:

| Purpose | Files |
|---|---|
| Path inputs | `path0/market.pkl` (contexts, `acc`, `fxv`), `path0/liabilities.pkl` (payments, closes, expected flows, value, kr), `path0/universe.pkl` (CSAs, codes, opening book), `path0/pools_*.pkl` (struck pools by decision) |
| Opening carry | `run<r>/opening.pkl`, `run<r>/books.pkl` (opening cohorts) |
| Plans, for "replay mode" (below) | `run<r>/plans.pkl`, or the plan dicts in `run<r>/monthly.pkl` |
| Reference, month by month | `run<r>/monthly.pkl` (every within-month identity and the closing `q`, `enc`, `cash`, `coll`), `run<r>/values.pkl` (unit values), `run<r>/month_rows.json` |
| Decision inputs (for timing a strategy alone) | `run<r>/decision_inputs.pkl` at months 11, 299, 587 |

**Two modes for X1, both needed** [inferred]:
- **Replay mode.** The step applies the captured plan at each decision and decides only the
  funding (and reinvestment) itself. This isolates the monthly loop. The comparison is month
  by month against `monthly.pkl`, to T-1's tolerance.
- **Strategy mode.** The step calls the strategy. For run 0 (the rule) the plans must come out
  equal. For run 2 see §6.

**Further captures needed** [read: `core/bench/w1_build.py:27-80`; inferred]. Runs 0 and 2
exercise none of the following:
- monthly reinvestment (`between='fund'`);
- merging (`MergePolicy()` off);
- haircuts (`None`);
- encumbrance (none in the opening position).

X2 therefore needs:
- **W1 run 4**: LP annually, monthly reinvestment, merging above 12 cohorts;
- **W1 run 3**: the rule, merged at decisions;
- **one Bermuda trial**: haircuts on receipts and sales, holding-period clock, scaled opening.

Each is one `capture.py` command. A Bermuda trial needs a small extension to load the Bermuda
build instead of W1 [inferred].

---

## 4. Comparator runs and exact commands

**Correctness comparator.** The capture (A3). Environment and commands are in `RECORD.md`
§Reproduce. The pass check is `capture/check.py 0 2`, which writes `capture/results/check.jsonl`.

**Timing comparator.** perf/REPORT's component model, as measured; it is not rerun here. To
rerun it (from `perf/measure.sh`, lines 42-46 [read]), use the perf tree that matches the perf
build's `SOURCE.txt`:

    cd /home/user/alm_build/perf-attrib/devnotes/alm/perf
    export HOME=/root PYTHONPATH=/home/user/alm_build/review-plat1 \
           ALM_BUILD=/root/alm_build/perf ALM_COMPILED=/root/alm_build/perf/small
    PY=/root/.venv-alm/bin/python
    for i in 1 2 3; do   # one locked command per process
      /home/user/alm_build/quiet-run taskset -c 0 $PY full_run.py /root/alm_build/perf/w1 core_model_cy 0 plain
      /home/user/alm_build/quiet-run taskset -c 0 $PY full_run.py /root/alm_build/perf/w1 core_model_cy 2 plain
    done
    # library attribution: mode 'lib'; exported Cell counts: core_model ... cells
    python3 ../experiments/m2/p0/monthly_loop_components.py   # the monthly-loop sum (§5)

The X1 step is timed on the same machine with the same protocol (§6): the monthly loop only,
with path inputs prepared before the clock starts, as `measure_monthly_floor.py` does.

---

## 5. What counts as "the monthly loop" for the 3x rule

Source: `results/monthly_loop_components.json` (from `perf/results/attribution.json` and the
Cell counts in `perf/results/full/w1_ex_r{0,2}_cells_1.json`). The script is
`monthly_loop_components.py`.

Rule for each component:

| Class | Rule |
|---|---|
| monthly | counted whole |
| share | counted in proportion to its monthly calls (from call counts) |
| decision-only | not counted: decisions are compared separately |
| path-level | not counted: market and liabilities are common to all options |
| read-back | not counted: it is outputs, axis B |

| Component | Class | Run 0 (s) | Run 2 (s) |
|---|---|---|---|
| Monthly valuation of the book | monthly | 1.484 | 1.180 |
| Receipts per cohort per month | monthly | 0.224 | 0.253 |
| Collateral and netting | share 0.83 | 0.151 | 0.147 |
| Trade application | share 0.92 | 0.224 | 0.165 |
| Plan checks | share 0.92 | 0.052 | 0.058 |
| Funding sale | monthly | 0.024 | 0.000 |
| Model code in the run (Cells) | share 0.89: monthly Cell evaluations 52,531 + path-monthly 2,764 of 61,856 | 0.564 | 0.589 |
| **Monthly loop, measured** | | **2.72** | **2.39** |
| Monthly loop, component model's prediction | | 2.15 | 2.32 |
| **3x target** | | **≤ 0.91** | **≤ 0.80** |

Not counted, for run 0 [from the same JSON]:
- derivative valuation at decisions, 0.43 s;
- market, 0.49 + 0.18 s;
- read-back, 3.39 + 0.20 s;
- liabilities, 0.90 s;
- decisions.

**Finding: the 3x rule as posed cannot be met on run 0 with today's valuation kernel and today's rows** [ran]:
- The same library calls in a hot loop on the captured inputs, with no Cells around them,
  take **1.36 s** for run 0: values 1.04, receipts and margin 0.32
  (`results/monthly_floor_run0.json`). The target is 0.91 s.
- The best a step can reach without changing the kernel or the rows valued is therefore about
  **2.0x** (2.72 / 1.36).
- Stacking the cohorts into one call does not help (0.0227 vs 0.0213 s at 12 sample months).
- For run 0, valuing live rows only does not help either: 69 % of the rows are live, and
  matured rows are already cheap.
- Run 2's floor is 0.95 s against a 0.80 s target. The LP sells much of the opening book, so
  only 17 % of the rows valued are live, and valuing live rows only takes 54 % of the time.
  Run 2 can reach the target only if the step drops zero-unit rows from valuation.

Options for the plan:
- **(a) Keep the rule and change the kernel.** Value a cohort over a block of months in one call
  (k4 in `core/STRUCTURAL-DESIGN.md`, estimated at about 0.2 s, never built), or use the
  per-month discount table (D-M0 lines 126-128: 0.46 vs 2.7 ms per valuation of 10,000
  bonds, valid when flows fall on whole months; the core's leg kernel uses `df_day` today,
  `legkern.py:261`). Either is a kernel change, and PLAN §8 lists "a block kernel" as not in
  this milestone. That would need to be reconsidered.
- **(b) Restate the rule on what the architecture controls** [proposed]. The non-kernel
  part of the monthly loop must be at least 3x cheaper:
  - Run 0: 2.72 − 1.36 = 1.36 s, so ≤ 0.45 s.
  - Run 2: 2.39 − 0.95 = 1.44 s, so ≤ 0.48 s.
  - Kernel time per package-month valued must be no worse than Milestone I's in-run figure.
  - The step must value no more rows than Milestone I does.

  This isolates the choice X1 is about, which is where the loop lives and how much model code
  surrounds the kernel.
- **(c) Keep 3x on the total and accept failure on run 0.** That would make the migration
  decision rest on a kernel that X1 does not change.

I recommend (b), with whole-run time and the kernel floor reported beside it [inferred].
Under (b) the full monthly loop would be at most 1.81 s (run 0) and 1.43 s (run 2), which is
1.5x and 1.7x.

A second point on the comparison: inside the run, the same three library calls take 1.86 s
(attribution), against 1.36 s in the hot loop. Some of the gain a step shows will come from
memory locality, not from architecture. That is why the kernel floor is measured separately
[inferred].

---

## 6. Tolerance and timing protocol

**Tolerance (T-1, PLAN §2 lines 159-162).** Every common figure must agree to 1e-12 of the
gross terms summed, with zero different decisions. Concretely, per month:

| Figure | Tolerance |
|---|---|
| cash by currency | relative to the sum of absolute flows of the month: \|cash_pre\| + \|receipts\| + \|payment\| + \|trade cash\| + \|vm\| + \|sweep\| |
| units per package | exact (0) |
| collateral per netting set | relative to \|mtm\| |
| value | relative to the sum of \|q·pv\| |
| plans (decisions) | same rows traded; units within 1e-12 relative |

The capture shows what Milestone I's own replay achieves: cash 2.9e-12 of **balance**, units
0, collateral 3.3e-15 (`capture/results/check.jsonl`). Against gross terms that is inside
1e-12 [inferred: gross ≥ balance].

**The tolerance cannot hold for run 2 in strategy mode as stated** [read, inferred]:
- Run 2's decisions chain a warm HiGHS basis (§1.1).
- Any difference of order 1e-16 in the decision inputs can change the simplex path. The step's
  summation order differs from Milestone I's per-cohort loop.
- Plans then differ by about 1e-9 (session.py), and the months after follow.

Proposal:
- **Run 0, both modes, and run 2 in replay mode:** 1e-12 of gross terms, zero different
  decisions.
- **Run 2 in strategy mode:** the same rows bought and sold at every decision, units within
  1e-8 relative, cash and value within 1e-8 of gross terms. Reported, not a pass condition of
  X1.
- **Alternatively, make run 2 deterministic:** use reproducibility `'exact'` (mode `'cold'`;
  `xmandate.py:720-721`) in both Milestone I and the step. That needs a new Milestone I
  capture of run 2 with `'exact'`: one command, no rebuild if the parameter is run data
  [inferred].

**Timing protocol (as perf/REPORT, PLAN §9)** [read: `perf/measure.sh`]:
- A fresh process per repeat.
- Pinned to one core (`taskset -c N`), under `/home/user/alm_build/quiet-run`, one measurement
  per locked command.
- Minimum of 3 repeats; the median is reported beside it.
- The load average at start is recorded.
- Inputs that are path-level (contexts, liability arrays, pools) are built before the clock
  and reported separately.
- The clock covers the month loop from the opening carry to the last month: decisions in
  replay mode are applied, not solved.
- Compiled and exported variants are timed alike.

---

## 7. Proposed thresholds for the §8 "(P0)" placeholders

### H3: "aggregated run within (P0) of the same run emitting nothing"

**Proposed: within 10 % of the step's monthly-loop time, and within 0.10 s per 600-month run at
W1 size, for the default output (portfolio and class by currency).** Memory must be flat in
months (peak at 600 months ≤ peak at 120 months + 5 %).

Justification:

| Item | Value | Source |
|---|---|---|
| Reductions per 600 months at W1 size (6,081 package rows, 8 figures): portfolio sums | 0.006 s | `results/reduce_cost.json`, `measure_reduce_cost.py` [ran, quiet-run, synthetic arrays] |
| class × currency (24 groups) | 0.034 s | same |
| cohort (25 groups) | 0.079 s | same |
| all three plus a weighted mean | 0.123 s | same |
| default output (portfolio + class) | about 0.04 s | sum of the two rows above |

- The default output costs about 4 % of a 0.91 s loop and 1.5 % of the 2.72 s Milestone I
  loop. 10 % leaves room for a real reducer (labels, masks) at two or three times this cost.
- All levels at once cost 0.12 s, about 13 % of a 0.91 s loop. A full-detail run is therefore
  expected to fail the 10 % bound and should be reported, not held to it.
- Instrument-level detail for one year (R1d) is proposed at ≤ +15 % of the aggregated run
  [inferred].

### H5: per-path tables adopted "only if the gain exceeds (P0) at acceptable memory"

**Proposed: adopt A3 if a nine-path R4 takes at least 15 % less total CPU time, with at most
150 MB more peak memory per worker process at W1 size.**

Justification:
- **Gain.** Run-to-run spread in perf/REPORT is 3–7 %, and the component model misses by
  4–8 % (`perf/REPORT.md` §2). A gain below 15 % could not be told apart from noise across
  configurations.
- **What is at stake.** A trial is 6.35 s, of which monthly valuation is 0.78 s, receipts
  0.37 s, collateral 0.17 s and derivative valuation 0.23 s (`perf/REPORT.md` §3). The
  opening book is the largest per-path candidate. Once the step removes the Cell overhead,
  valuation is a larger share, so the 15 % bar is reachable [inferred].
- **Memory.** The opening-book table at W1 size is 5,000 packages × 601 months × 3 figures
  (pv, pvc, pvd) × 8 B = 72 MB, plus 7,005 legs × 601 × 8 B = 34 MB, so about **106 MB** per
  path. Shapes are from the capture [ran: `books.pkl`, `values.pkl`]. 150 MB holds it with
  margin; 4 workers add 0.6 GB.
- **Already in Milestone I** [read]. The opening book's per-path tables exist:
  - `Path.opening_val(t)`, `opening_R`, `opening_dval`, `opening_risk` (`cells_path.py:85-98`);
  - used by `val(d, t)` when `shared(d)` (:182-199).

  So "A3" already exists in Milestone I for the opening book. X7 compares a step with it to a
  step without it; it is not a new feature.

### H6: "build time per decision within (P0)"

**Proposed: for the LP problems of the gap test at W1 size (about 5,000 held, 1,000 candidates),
statement through the layer to the standard form must take ≤ 10 ms per decision, warm or
cold. For the quadratic and integer problems, ≤ 2x the LP build of the same size (≤ 20 ms).
In every case the build must stay below the solve time of the same decision.**

Justification:

| Item | Value | Source |
|---|---|---|
| LP build and extraction in W1 run 2 | 6.70 ms per decision | `perf/REPORT.md` line 102 |
| HiGHS solve, same runs | 0.96 s over 49 decisions, about 19.6 ms each | `perf/REPORT.md` line 92 |
| X-OPT4, 5,000/1,000 cold, whole decision | 11.6–18.2 ms | `experiments/x-opt4/REPORT.md` Part B |
| PuLP surface overhead | +0.4–0.5 ms per build | `experiments/x-opt5/REPORT.md` |
| CVXPY with glue | +41 ms per decision at 1,000 candidates | `experiments/x-opt3/REPORT.md` §7 |

- 10 ms keeps the build under half of today's whole decision and leaves the solve dominant.
- CVXPY's +41 ms fails the bound. That is intended: D3 is the fallback only where D1 cannot
  state the problem (PLAN §8 H6).

### Component budget for R1 with aggregated output

R1 is bonds and swaps, liability cash flows, fixed proportions, aggregated monthly output, one
path, 600 months, at W1 size. Compiled, one core.

| Component | Budget (s) | Basis |
|---|---|---|
| Load the model and inputs | 0.3 | capture `load` 0.35 s (`capture/results/manifest_run0.json`; informational) |
| Market (path) | 0.6 | perf/REPORT run 0: 0.49 + 0.18 |
| Liability cash flows (path) | 0.9 compiled (0.4 if liabilities arrive as arrays, J3) | perf/REPORT run 0: 0.90 |
| Monthly valuation of the book | 1.0 | hot-loop floor 1.04 s (`monthly_floor_run0.json`) |
| Receipts and margin | 0.3 | floor 0.32 s |
| Trades, policies, plan checks | 0.15 | Milestone I 0.30 s monthly share, halved [inferred] |
| Step overhead outside kernels (Python per month) | 0.1 | 600 × about 150 µs [inferred] |
| Fixed-proportions decisions (49) | 0.05 | closed form, about 1 ms each [inferred] |
| Aggregated outputs | 0.05 | `results/reduce_cost.json` (portfolio + class 0.04) |
| **Total, one run** | **≈ 3.5** | against Milestone I run 0 at 13.93 s, which includes 3.6 s of read-back |

- The monthly-loop part of this budget (valuation through step overhead) is 1.55 s, against
  2.72 s: 1.75x on the full loop. The non-kernel part is 0.25 s against 1.36 s, which meets
  option (b) of §5.
- The candidate pool for decisions that buy (R2) adds about 1.5 s per path today (pool
  strike). It is not in R1.

---

## 8. Inventory of monthly policies and rules for X2

Columns:
- **Lot identity**: does the rule need to know which purchase a unit came from (origin, purchase month) and not only the instrument?
- **Exercised by**: which W1 run or framework trial exercises it [read: `bench/w1_build.py`].

| # | Policy or rule | Implementing Cells / functions | Lot identity | Exercised by |
|---|---|---|---|---|
| 1 | Cash accrual by currency; collateral at the CSA rate | `cash_pre` :334, `coll_pre` :338, `Path.acc` | no | all runs |
| 2 | Receipts by currency | `receipts_detail` :317, `pf.receipts_ccy` (`portfoliolib/__init__.py:63`), `cohort_R` | no | all |
| 3 | Haircut on receipts (credit cost), order-dependent: applied before the payment and the trades | `haircut_rates(d, t, 'receipts')` :302, `Haircuts` (`haircuts.py:71`), `HaircutRule` :32 | **yes**: the holding-period clock reads `pk_origin` (`helpers.py:33` `months_held`) | Bermuda trials only |
| 4 | Haircut on sale proceeds | `sale_haircuts` :443, `mh.plan_trades`, `pf.funding_sale(haircuts=)` | **yes** (same clock) | Bermuda trials |
| 5 | Liability payment | `Path.liab_payment` | no | all |
| 6 | Variation margin per netting set, fully collateralised, CSA currency; margin call before trades | `mtm` :343, `vm_pre` :371, `coll` :353, `vm` :361, `pf.mtm_by_netting` (:130), `csa.coll_matrix` | no | all (W1 has swaps) |
| 7 | Cash floor on the operating base (`'current'` / `'decision'`) | `operating_base` :1161, `cash_floor` :1188, `value_pre` :1233 | no | `'current'`: runs 0, 2; `'decision'`: run 1 |
| 8 | Funding need and buffer use (`'cash'` / `'margin'`) | `funding_need` :990, `held_buffer` :981 | no | `'cash'`: all W1 runs |
| 9 | Funding sale: pro rata or by priority, netted with relief, encumbered units excluded, sized exactly | `strategy.fund` (`strategy.py:128`) → `pf.funding_sale` (:195), `mh.check_fund` | **partly**: priority orders by `liq_rank`, then cohort, then row (a fixed order over lots); pro rata does not | pro rata: W1 (`sale_mode='pro_rata'`); priority: the core default (`build.py:60`) and Bermuda's LLSBA code '1' (`frameworks/bermuda/assumptions.py:17`) [read] |
| 10 | Funding after a decision (up to three passes with relief from the bracket) | `plan` :448-519, `dec.post_buffer`, `dec.post_bracket` | no | all decision months where needed |
| 11 | Gross or net stressed buffer (`buffer_mode`), cash-flow bracket (`buffer_method='cashflow'`) | `buffer_on` :1062, `pf.buffers.bracket` (`buffers.py:36`), `stress_dmtm` :1011 | no | net / cashflow: W1 |
| 12 | Monthly reinvestment to the latest decision's SAA weights, from a small pool struck on the month's market, clipped by issuer limits, `'saa'` / `'decision'` / `'hybrid'` sources, target `'next_decision'` / `'current'` / `'at_next_decision'` | `reinvest` :681, `reinvest_pool` :622, `cash_target` :543, `target_buffer` :549, `saa` :535, `strategy.reinvest` (:71), `saa.reinvest_plan` (`saa.py:128`), `saa.representatives` (:82), `saa.limit_caps` (:112) | no for the purchase. **Yes** for the decision's report: `reinvest_born` tracks which cohorts reinvestment bought | runs 4, 7, 8, 11–14 |
| 13 | Limits and SAA buckets (issuer, rating, sector), measured monthly | `holdings_by_label` :748, `limit_breaches` :768, `saa_drift` :823, `bucket_keys` :529 | no | all (limits in W1's parameters) |
| 14 | Trade application: checks, trade cash at close values, costs, FX conversions, off-mid derivative entry cost | `trades` :834, `pf.check_applied`, `mh.plan_trades`, `mh.plan_fx` (`helpers.py:220, 293`), `pf.apply` (`portfoliolib/__init__.py:162`) | **yes**: sales name `(cohort, row)`; new purchases become new lots `t+1` | all |
| 15 | Sweep foreign cash to the reporting currency after VM, at an FX cost | `sweep` :862, `pf.fx_convert` (:301) | no | all (`sweep=True`) |
| 16 | Encumbrance: opening pledged units carried, never sold, followed through merges | `enc` :280, `pf.funding_sale(enc=)`, `pf.check_applied(enc)` | **yes** (per lot) | none in W1. A position with `enc` is needed (fixture) |
| 17 | Merging cohorts (at decisions, or above a threshold), leg books only | `merge_ids` :238, `merged` :253, `pf.merge_candidates` (:312), `assetlib.merge` | **yes**: each package keeps its stable origin id through a merge | run 3 (at decisions), runs 4, 7, 8, 11–14 (threshold 12) |
| 18 | Maturity: packages that matured dropped at the trade application | `pf.apply` in `qty_pre` :231 | no | all |
| 19 | Shortfall flag (cash below zero, never hidden) | `shortfall` :888 | no | all (reported) |
| 20 | CSA threshold and MTA (new in M2) | `csa.py:29-30` reserved | no | none. Hand-built fixture (PLAN §1a) |

What needs lot identity: rules 3, 4, 9 (priority), 12 (report only), 14, 16 and 17.

A stacked book for X1 must therefore keep, per row, the origin id and the purchase month, and a
`(cohort, row)` key for plans. `pk_origin[:, 0]` already holds the origin per package
[read: `helpers.py:37`].

---

## 9. Optimisation solver back end: protocol proposal (S2)

**Purpose.** One interface between the problem layer (the `almcore/mandate` engine with
PuLP syntax) and any solver, so that solvers can be swapped and reporting is uniform. Today
`lp.py` passes CSC arrays to `highspy` directly (`lp.py:335` `pass_model`, `:360` `highs_run`),
and `solve.py` reads HiGHS results (`lp.py:377` `fill`).

**In: `StandardForm`** (a frozen record of plain arrays; nothing solver-specific):

| Field | Type | Notes |
|---|---|---|
| `sense` | 'min' | the layer negates for max |
| `c` | float64[n] | linear objective |
| `c0` | float | constant |
| `Q` | CSC [n, n] or None | quadratic objective ½xᵀQx, symmetric, positive semidefinite (checked) |
| `A` | CSC [m, n] | constraint matrix, column-major as `lp.csc` builds it |
| `row_lo`, `row_hi` | float64[m] | ±inf allowed; equal for equalities |
| `col_lo`, `col_hi` | float64[n] | |
| `integrality` | int8[n] or None | 0 continuous, 1 integer, 2 semi-continuous (if supported) |
| `row_names`, `col_names` | lazy callables (index → name) | the layer's labels (`LP.row_name`, `col_name`); never materialised unless asked |
| `row_groups`, `col_blocks` | `{name: slice}` | for reporting by group or block |
| `warm` | `WarmStart` or None | basis as int8 statuses by label (`session.basis_by_label`), or a primal start for MIP |
| `options` | dict | the protocol's options (below), not the solver's |

**Out: `SolverResult`:**

| Field | Type | Notes |
|---|---|---|
| `status` | 'optimal' \| 'infeasible' \| 'unbounded' \| 'time_limit' \| 'iteration_limit' \| 'error' | never raises on a solver outcome |
| `x` | float64[n] | primal values |
| `obj` | float | |
| `row_dual`, `col_dual` | float64[m], float64[n] or None | None for MIP (or the fixed-integer LP's duals if requested) |
| `row_activity` | float64[m] | |
| `basis` | `WarmStart` or None | statuses by index, convertible to labels |
| `mip_gap`, `bound` | float or None | |
| `iterations`, `seconds` | int, float | |
| `solver`, `version`, `options_used` | str, str, dict | reproducibility record |
| `diagnosis` | dict | raw solver messages; for infeasible problems, an IIS if the solver gives one |

Reporting stays above the protocol:
- `Solution.binding`, `relaxation`, `tiers`, `unbounded_columns` (`solve.py:72, 105, 110, 428`);
- the elastic relaxation (`solve.py:502`) and the lexicographic pass (`solve.py:199`).

These are built from `SolverResult` arrays and the layer's names, so they work for every back
end. A back end that gives no duals reports `binding` from activities only, and says so.

**Rules.**
1. **Determinism.** Each adapter documents and sets its own deterministic options. HiGHS:
   `lp.py:25` `DEFAULT_OPTIONS`, i.e. simplex, presolve off, one thread, seed 0, tolerances
   1e-9 and 1e-10. X16 checks repeated solves for bit-equality.
2. **Threads.** One solver instance per thread. An adapter declares whether it releases the
   interpreter lock (HiGHS yes; OR-Tools and pyscipopt no, X-OPT3 §3). The run's parallel
   layer refuses to put a lock-holding back end on threads and uses processes instead.
3. **Warm start.** Warm state is passed in and returned out, never held inside the adapter
   across calls without being returned. Then the carry (§1) can hold it as plain arrays and a
   checkpoint can restore it.
4. **Capabilities.** Each adapter declares `{lp, qp, milp, miqp, duals, basis, iis}`. The
   layer refuses a problem class the back end cannot take, with a named error, before
   building.
5. **Standard form first.** The layer can write the standard form to a file (`text.to_lp`
   for LPs; MPS or QPS as an option) so that any problem can be replayed against another
   solver outside the model.
6. **Two adapters in M2:** HiGHS (LP, QP, MILP) and one solver for MIQP, chosen in X16.

---

## Not done, limits

- The 3x-rule finding uses run 0's and run 2's captured inputs and the hot-loop floor. A real
  step will carry overheads the floor does not; see RECORD.md "Not done".
- The reduction cost for H3 is measured on synthetic arrays of the right size, not on the
  step.
- The R1 budget's trades/policies, step overhead and fixed-proportions lines are estimates
  [inferred]. Every other line has a source.
- The run 2 `'exact'` capture proposed in §6 was not made.
- The perf comparator was not rerun; its numbers are perf/REPORT's.
