# Task E message (coordinator: send when the owner approves)

**Coordinator:** send the text between the two lines below to each agent, unchanged, and at the same
moment publish `round2/ebs/ebs-inputs/` (all of it; `check_ebs.py` is inside) to the agent as
`pilot-package/ebs-inputs/`. Send it to every agent in the same way and note the time of sending. Task E
is for an agent that has task M (the standalone MYGA model), task B (the asset step) and tasks P and P2
(data preparation without modelx, in the platform's own language) working. Its allowance is 2 hours of
work. Review of this text: `EBS-TASK-REVIEW.md`.

Before sending, the coordinator has checked (`EBS-TASK-NOTES.md`): the reference reads only the stored
model, its CSVs and `ebs-inputs/`; with the feedback switched off it reproduces the task M totals
(7,920 of 7,920 within 1e-12 relative); the published Cells evaluated over 1,120 separate policy items
agree with the reference; an independent month loop agrees (BEL within 1e-15 relative, the same trial
counts) and passes `check_ebs.py`; `check_ebs.py` passes on the reference and fails on perturbed copies.

---

## Task E: EBS best-estimate liability with monthly asset-liability interaction

The owner asked for a Bermuda economic balance sheet (EBS) best-estimate liability (BEL) case in which
the liability and the asset portfolio act on each other month by month. Under the scenario-based
approach the asset requirement of a rate scenario is the amount of assets that just funds the
liability's cash flows in that scenario: the opening amount `A` for which the assets are worth exactly
zero after the last liability cash flow. The BEL is the largest of these over the scenarios. In this
task "the scenario's BEL" means that scenario's requirement. Here the liability's credited rate follows
what the portfolio earns, so the liability cash flows depend on the assets, and the assets depend on the
liability cash flows. This task measures how your platform builds and runs such a coupled model: a
relationship-style liability, a relationship-style portfolio roll-forward that calls direct-style
per-bond code, and a funding solve over full coupled projections.

### What you are given

- The liability model as stored: `pilot-package/models/fixed_deferred_annuity/MYGA_US_SEC/` (`MODEL`) and
  the CSVs beside it, under the rules of tasks P and P2: **no modelx and no file written by modelx; data
  preparation in your platform's own language, with no Python, pandas or NumPy at prepare time or at run
  time**. Reuse your task P2 data layer and your task M port.
- `pilot-package/ebs-inputs/` (`EINPUTS`; its `README.md` describes every file):
  - `formulas/Projection_changed.py`: the two changed `Projection` Cells and one new Reference;
  - `formulas/Scenario.py` and `formulas/Portfolio.py`: the two new Spaces, Cells in the model's own
    Python formula style, References at the end;
  - `formulas/portfolio_kernels.py`: the per-bond arithmetic as plain functions (direct style);
  - `opening_portfolio.csv` (40 bonds), `zero_curves.csv` (9 scenarios x 496 times x 30 knots, and the
    liability rate shift), `scenarios.csv`, `params.json` (book, portfolio parameters, the solve rule);
  - `results.json` (outputs, layouts, tolerances), the expected results, `debug_base_trial0.bin`, and
    `check_ebs.py`.
- **The P2 rule covers these files too.** Read `opening_portfolio.csv`, `zero_curves.csv` and, if you use
  it, `params.json` in your own language at load time. Python may only translate the formula files
  (`formulas/*.py`) at build time, as it translates the stored model; it must not read a CSV or compute a
  value. The scalars in `params.json` are the same as the References at the end of `Scenario.py` and
  `Portfolio.py`. If your language has no JSON reader, take them from those References at build time, as
  you take the stored model's References. `scenarios.csv` is a description only and is not needed for the
  calculation. Its third column is quoted and contains commas. The expected results, including
  `expected_bel.json` `start_amount`, are for checking and debugging only and must never be read by
  `./run.sh ebs`.

### The model

**Liability.** `MYGA_US_SEC` as you ported it for task M, with exactly two Cells changed and one
Reference added (`formulas/Projection_changed.py`; the changed lines end in `# EBS`). Every other Cell,
Reference and the whole `Data` Space are unchanged.

`scenario_rate(t, name)`: the EBS scenario moves the market rate and the MVA reference yield.

```python
# stored (Projection/__init__.py, line 1419)                    # task E
    if name == MVA_REF_YIELD:                                    if name == MVA_REF_YIELD:
        return float(data.mva_ref_yield_array()[s, m])               return float(data.mva_ref_yield_array()[s, m]) + portfolio.rate_shift(t)
    elif name == MARKET_RATE:                                    elif name == MARKET_RATE:
        return float(data.market_rate_array()[s, m])                 return float(data.market_rate_array()[s, m]) + portfolio.rate_shift(t)
```

`credit_rate(t)`: a renewal rate declared at valuation month `m` comes from the portfolio's earned rate
instead of the market rate. This is the feedback.

```python
# stored (Projection/__init__.py, line 1471)                    # task E
    floor_rate = gmir()                                          floor_rate = gmir()
    renewal = market_rate(m) - renewal_spread                    renewal = portfolio.renewal_rate(m)
    return max(floor_rate, renewal)                              return max(floor_rate, renewal)
```

New Reference: `portfolio`, the trial's `Portfolio` item (bound as `data` is bound to `Data`). It may be a
pointer, an index, a handle or a closure, whatever your engine uses, as long as `portfolio.renewal_rate(m)`
and `portfolio.rate_shift(t)` return that `Portfolio` Cell's value in the same trial. `Portfolio` and
`Projection` refer to each other at the Space level, but not at the Cell level (see *What this changes
for your engine*).

**Cell set.** The Cells you need are more than in task M. They are the Cells reachable from the 16 task M
quantities, plus those that the `Portfolio` Cells and the solve call: `av_at` (for `total_av`; it was not
reachable in task M; its `EOM` branch reads `av_pp` and `pols_if_at`), `proj_len`, `av_pp_init` and
`pols_if_init`. `credit_rate` no longer reads `renewal_spread`. `market_rate` is still read, by the
dynamic lapse.

The rest of each Cell is unchanged. The renewal rate is still declared only at the
redeclaration months of the stored model: every 5 years under `rollover`, every contract year after
the initial term under `annual_redeclare`. It then holds until the next one. The initial term's
declared rate and rates declared before the valuation date (`credit_rate_init()`) are untouched. The
credited rate drives the account value, the surrender value and, through
`lapse_dyn_market` (credited against market rate), the lapses, and so every cash flow.

**Book.** 1,120 policies: policy `n` = 0 .. 1119 is shipped model point `n mod 14` (its `Projection`
item has `idx = n mod 14`), as in task M. **Compute every policy as if all were different**: nothing
computed for one policy is reused by another, although the book repeats 14 points.

**`Scenario[s]`** (`formulas/Scenario.py`, 7 Cells): one item per rate scenario, from that scenario's
rows of `zero_curves.csv`. It holds the zero rate at any term (linear in years between the knots 1 to 30
years, flat outside), the discount factor `disc(tau, k) = (1 + z) ** (-k / 12)` of time `tau` for `k`
months, the one-month cash growth `1 / disc(tau, 1)`, the par coupon of a new 5-, 10- or 20-year bond,
and the liability rate shift. Everything in it depends on the scenario only.

**`Portfolio[s, A]`** (`formulas/Portfolio.py`, 18 Cells, plus `portfolio_kernels.py`): one item per
trial, the portfolio of scenario `s` funded with opening amount `A`. At time 0, cash is `0.01 A` and the
opening bonds are scaled to be worth `0.99 A` on the scenario's curve. Month `t` (time `t` to `t + 1`), in
this order:
1. cash grows one month: `cash(t-1) * one_month_growth(t)`;
2. coupons and redemptions due at time `t + 1` arrive (`receipts(t)`); a bond pays half its annual
   coupon every 6 months back from its maturity, and 1 at maturity;
3. the liability's net cash flow of month `t` is added: `liab_cf(t)` = sum over all 1,120 policies with
   `t < proj_len()` of `net_cf(t)` (premiums positive, benefits and expenses negative); this gives
   `cash_pre(t)`;
4. matured bonds leave; the rest are valued at time `t + 1` by plain discounting on the scenario curve
   (`mv_pre(t)`);
5. the buffer is `floor(t) = 0.01 * (cash_pre + mv_pre)` (0 if that is not positive). Below it, every bond
   is sold in the same fraction `sell_frac(t) = min(1, (floor - cash_pre) / mv_pre)` (pro rata to market
   value). Above it, the surplus `reinvest(t) = cash_pre - floor` buys new bonds at par on the curve of
   time `t + 1`: 25% in 5-year, 50% in 10-year, 25% in 20-year bonds, each with the par coupon of its
   term. Once every bond is sold, cash may go negative (borrowing at the same one-month rate);
6. `earned_rate(t)` is the book yield of the bonds then held: `sum(units * coupon) / sum(units)` (last
   month's value if no bond is held; the opening portfolio's at `t = -1`). The feedback is
   `renewal_rate(t) = earned_rate(t - 1) - crediting_spread` (0.0055), which `credit_rate` reads at a
   redeclaration month `t`.

`mv(t)`, `cash(t)` and `value(t) = cash(t) + mv(t)` are after the trades. The terminal value of a trial
is `value(T - 1)`, `T = 495` (the longest `proj_len()`): the assets left after every liability cash flow.
The Cell sources are the specification; where this summary and a Cell differ, the Cell is right.

**What this changes for your engine.** Month `t` of every policy needs the portfolio after month `t - 1`
(through `renewal_rate`), and the portfolio's month `t` needs month `t` of every policy (through
`liab_cf`). **Policies can no longer be projected one at a time over all months.** All 1,120 policies and
the portfolio must advance together, month by month: an explicit month loop over all policies, or the
same order reached through your memoised recursion (asking for `Portfolio.value(t)` for `t = 0, 1, ...`
pulls each policy's month `t`). Nothing of the liability may be computed outside the coupled run of its
trial. Do not use which months happen to read the portfolio in this book (85 of the 495, the
redeclaration months), or that the market-rate shift is the only link in the other months: a different
book would have redeclarations in every month. Expect every policy's memo storage to be alive at once
(all 1,120 policies are at the same month), and report the memory. The reference holds about 37,600 cached
values a policy, about 42 million a trial, or about 340 MB as 8-byte values. With 4 workers, 4 trials are
in flight at once. Free a trial's items when its trial ends.

Causality, checked on the reference: every liability value of month `t` needs the portfolio only up to
the end of month `t - 1`. This includes `av_at(t, EOM)`, which reads the policy's `pols_if_at(t + 1,
BEF_NB)`. So within month `t` you can compute all policies first and then the portfolio. Asking for
`Portfolio.earned_rate(t)` from a Cell of month `t` is a cycle, and the source never does that.

**How strong the interaction is, plainly.** The portfolio reads every policy's net cash flow in every
month. The liability reads the portfolio's earned rate only when a policy redeclares its rate: 85 of the
495 months in this book. In the other months the liability reads the scenario's rate shift, which does
not depend on the assets. The feedback still matters at the solve's precision. Between the first trial
(`A[0]`) and the solved amount, the base scenario's liability cash flows move by up to 7.5e-6 of their
size, and the liability of months 0 to 29 does not move at all. If the liability is computed once and
reused for later trials, the base BEL moves by 7e-5 relative. If it is driven by the previous trial's
portfolio, the trial counts and the trial history change. The check catches both.

**Holdings in place.** If you keep `holdings` as arrays updated in place, evaluate every Cell that reads
`holdings(t)` (`mv(t)`, `earned_rate(t)`, and the output series) before month `t + 1`'s trades overwrite
it. The reference evaluates them later, from memoised copies.

### The solve (`params.json` `solve`)

For each scenario, separately, find the opening amount whose terminal value is zero:
- `A[0]` = the sum over the 1,120 policies of `av_pp_init() * pols_if_init()` (the opening account value
  of the in-force policies; the points issued at or after the valuation date give 0). Compute it in each
  scenario's solve, inside the timed run. It needs no portfolio. Do not read it from `expected_bel.json`.
  `A[1] = 0.9 * A[0]`;
- trial `k` is one full coupled projection with opening amount `A[k]`; `V[k]` is its terminal value;
- stop after the first trial `k` (`k = 0` included) with `abs(V[k]) <= 1e-7 * abs(A[k])`: the scenario's
  BEL is `A[k]` and its trial count `k + 1`;
- otherwise, for `k >= 1`, `A[k+1] = A[k] - ((V[k] * (A[k] - A[k-1])) / (V[k] - V[k-1]))` (secant); at most
  12 trials. If a scenario has not stopped after 12 trials, the run has failed: write what you have and
  say so.

The reference needs 5 trials in 5 scenarios and 7 in 4: **53 coupled projections** in all. Every stopping
decision is far from its threshold, so a correct port runs exactly the same trials. The closest trial that
does not stop has `abs(V)` 1.67 times the threshold. The closest trial that does stop has 0.49 times it.
Changing every month's liability cash flow by 1e-12 relative, or the discount factors by 2 ulp, moves `V`
by less than 2e-11 of `A`. Report every scenario's BEL, its trial count and history, and the largest BEL
with its scenario.

### Calculation structure (the scored timings must use it)

- **Per process:** loading the stored model, the CSVs and `EINPUTS`; your task P2 data preparation
  (native); building.
- **Per scenario:** one `Scenario` item, shared by that scenario's trials. Nothing else is shared between
  trials, and nothing at all between scenarios (each scenario's solve computes its own `A[0]`).
- **Per trial:** one `Portfolio` item and 1,120 `Projection` items, all computed in full from the
  opening state. Nothing from one trial is reused in another, even values that happen not to depend on
  the opening amount (for example the months before a policy's first redeclaration). Per-unit bond
  values are computed inside the trial, not tabulated per scenario.
- **Within an item:** each Cell value computed once (memoised), as in the reference model.
- **Style:** every Cell of `Projection`, `Scenario` and `Portfolio` stays one separately readable
  definition (relationship style); the kernels are direct code called from Cells. You may write the
  `Portfolio` state (`holdings`) as arrays updated in place (see *Holdings in place* above).
- **Sums** over policies and bonds may be added in any order (brief 7b); native `pow`, `floor` and the
  like are allowed (brief 7c).
- **Workers:** scenarios may run in parallel; the trials of a scenario run one after another. You may
  also split the policies of one trial across workers within each month, but you do not have to.
- Anything faster that breaks a rule above (sharing between trials, tabulated bond values, exploiting the
  repeated policies) may be delivered as an extra, separately reported variant only
  (`PILOT_VARIANT=shared`, as in brief section 7a).

### Outputs and check

Add `./run.sh ebs MODEL EINPUTS OUT THREADS` (`THREADS` 1 or 4). It runs the whole solve (9 scenarios) and
writes into `OUT`:
- `ebs_bel.json`: `scenarios` (the 9 names in `params.json` order), `bel` (9 numbers, written so that they
  round-trip, as in brief section 5), `bel_hex` (information, not checked: any hexadecimal float form),
  `trials` (9 ints), `max_bel`, `max_bel_scenario`, `trial_history` (per scenario, the `[A[k], V[k]]` pairs
  in trial order);
- `ebs_base_trial0.bin` and `ebs_base_series.bin`: float64, row-major [7 quantities, 495 months], the base
  scenario's first trial (`A[0]`) and last trial (the BEL), the `Portfolio` Cells `liab_cf, mv, cash,
  earned_rate, renewal_rate, total_av, total_pols` at `t = 0 .. 494`, in that order;
- `timing_ebs.json` (below).

Check: `python3 pilot-package/ebs-inputs/check_ebs.py OUT EINPUTS`. Tolerances (`results.json`): BEL within
1e-9 relative; trial counts equal; trial amounts within 1e-9 relative and terminal values within 1e-7 of
the amount; the first-trial series within 1e-9 of each quantity's largest value; the BEL series: money
within 1e-8 x BEL, policies in force within 1e-8, rates within 1e-8 except in the last 16 months, where
the assets are nearly exhausted and the rates are ill-conditioned (reported, not checked). Both
`THREADS` = 1 and 4 must pass. For debugging: `debug_base_trial0.bin` holds 13 quantities of the base
scenario's first trial (`results.json` `debug_quantities`), and with `credit_rate` switched back to the
stored formula (`scenario_rate` as changed; the base shift is 0.0) the base scenario's liability totals
are your task M totals for 1,120 policies (task M's `expected_timing.bin` x 0.1, within its tolerance).

### Timing and reporting

One process per `./run.sh ebs` command: prepare (if your front end runs in the process), load the inputs,
run the whole solve once (`first_run_s`), then 3 further complete solves (`warm_runs_s`, a list).
`warm_run_s` is their **median**, not their best as in brief section 5. Each repeat recomputes everything
from the loaded inputs, Scenario items included: every memoised value and every intermediate result of
an earlier repeat is discarded first (compiled code, loaded inputs and allocated-then-reset storage may be kept). `timing_ebs.json` has the
fields of `timing_myga.json` (brief section 5, `variant` included: `"tuned"` for the scored run), with
`task` = `"ebs"`, `book` = 1120 and `warm_runs_s`, plus `prep_s` (`null` if preparation is not in this
process), `n_scenario_items` (9), `n_portfolio_items` (53 per solve), `n_projection_items` (the trials'
items, 53 x 1,120 = 59,360 per solve; whatever computes `A[0]` is not counted) and, if cheap,
`n_cell_evaluations`. `peak_rss_mb` includes worker processes. In `setup.json` add `ebs_prep_s`,
`ebs_clean_build_s`, `ebs_incremental_build_s` (rebuild after appending ` + 0.0` to the value
`Portfolio.renewal_rate` returns) and `ebs_build_peak_rss_mb`. Keep the `OUT` directories in
`results/ebs/`.

Add a section *EBS task* to `REPORT.md` (after the earlier task sections; not counted in the page
limit): start and end clock times; what passes (1 and 4 workers); how the coupling is expressed (show
`credit_rate`, `Portfolio.liab_cf` and `Portfolio.holdings` as they appear in your source, and how the
month order across policies is obtained); what you changed in your translator, generator or engine and
what you wrote by hand; the timings and memory; the *Calculation structure* table of brief section 7a for
this task; what you would change for a real book (100,000 policies, many scenarios).

### Time allowance

**2 hours of work**, from your start of task E to its final push; log the start and end in `LOG.md`.
At 2 hours, commit and push what runs, and state what passes and what does not. If time runs short, work
in this order: one coupled base trial matching `debug_base_trial0.bin`; the whole solve passing
`check_ebs.py` on 1 worker; the same on 4 workers; the timings and `setup.json` fields; the report
section. Commit with a message that starts `TASK E:`, push to your branch, and report "task E finished".
What you reuse: your task M port and task P2 data layer run the liability unchanged except two Cells; the
bond conventions are simpler than task B's (one currency, no collateral, no derivatives, plain
discounting, pro-rata sales and fixed-proportion buys as in task B). What is new: about 25 short Cells
and 7 kernel functions, the month-outer coupling, and the solve loop. The reference needs about 0.75 s
a trial in plain Python on 14 weighted points, and a compiled port should need well under a second a
trial on the 1,120 policies.

---

## For the coordinator (not sent)

See `EBS-TASK-NOTES.md` (design choices and alternatives, sizes and run times, how the reference was
verified, owner decisions, risks to like-for-like comparison).
