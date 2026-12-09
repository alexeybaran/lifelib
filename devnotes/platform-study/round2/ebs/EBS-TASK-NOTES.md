# Task E (EBS BEL with portfolio interaction): notes for the coordinator and the owner

Written 2026-12-09. Owner's request: "add to platform selection EBS BEL case with portfolio interaction on
monthly basis". Message: `PILOT-EBS-TASK.md`. Inputs to publish as `pilot-package/ebs-inputs/`:
`round2/ebs/ebs-inputs/` (2.9 MB, `check_ebs.py` inside). Nothing is committed.

| File (in `round2/ebs/`) | What it is |
|---|---|
| `PILOT-EBS-TASK.md` | The task text for the platform agents (between the two rules), with a coordinator header |
| `ebs-inputs/` | Everything a platform needs beyond the stored model: `formulas/` (2 changed Cells, `Scenario.py`, `Portfolio.py`, `portfolio_kernels.py`), `opening_portfolio.csv`, `zero_curves.csv`, `scenarios.csv`, `params.json`, `results.json`, expected results, `debug_base_trial0.bin`, `check_ebs.py`, `README.md` |
| `make_ebs_inputs.py` | Writes the generated inputs (portfolio, curves, scenarios, parameters) from stated formulas |
| `ebs_reference.py` | The reference: exec's the stored model's Cells and the new formula files (no modelx); writes the expected results. Commands `run`, `nofeedback`, `fullbook`, `trial` |
| `mxlite.py` | Plain-Python reader and memoising evaluator of a stored modelx Space source (used by the two scripts above and by `ebs_loop.py`) |
| `ebs_loop.py` | The independent second calculation (month loop, NumPy asset side, own changed Cells). Commands `compare`, `solve`, `write` |
| `check_ebs.py` | The checker (same file as `ebs-inputs/check_ebs.py`) |
| `ref_out/` | The reference's own outputs in the platform layout (checker PASS) |

Python: `/root/.venv-alm/bin/python` (NumPy, pandas). To regenerate: `python make_ebs_inputs.py`,
`python ebs_reference.py run --workers 4`; to verify: `python ebs_reference.py nofeedback`,
`python ebs_reference.py fullbook`, `python ebs_loop.py compare base up_down down_flatten`,
`python ebs_loop.py write OUT && python3 check_ebs.py OUT ebs-inputs`.

## 1. Design as settled, with the reasons

**Liability: the stored `MYGA_US_SEC`, two Cells changed.** The platforms already ported it (task M) and
read it without modelx (task P), so they reuse their port; the change is two Cells and one Reference.
- `credit_rate` (the feedback): a renewal rate declared at valuation month `m` is
  `max(GMIR, portfolio.renewal_rate(m))` with `renewal_rate(m) = earned_rate(m - 1) - 0.0055` instead of
  `max(GMIR, MR(m) - renewal_spread)`. One line changes. The spread 55 bp makes the opening renewal rate
  4.4500002%, the shipped market rate (4.45%), so the base run starts where task M's does (opening earned
  rate 5.0000002%; the 2e-9 comes from coupons rounded to 1e-6).
- `scenario_rate` (the scenario link): the EBS scenario's 7-year rate shift is added to the market rate
  and to the MVA reference yield. Without it a rate scenario would move only the assets: the competitor
  rate driving dynamic lapses and the MVA would stay at the base level in a +1.5% world. Base shift is
  exactly 0.0, so the base scenario reads the stored table bit for bit. Measured effect in section 3.
- Alternatives considered: (a) the feedback alone (one Cell): simpler, but scenarios lose their
  liability side; (b) a monthly-declared renewal rate (`portfolio.renewal_rate(t)` in every renewal
  month): makes the feedback bind every month, but changes the product (a MYGA's renewal rate is
  guaranteed for the new period); (c) a moving-average earned rate: the book yield is already slow; no
  gain. Kept: realistic redeclaration timing, two Cells.

**How often the feedback binds (stated plainly).** In this book `credit_rate` reads the portfolio at
**85 distinct months of 495** (the redeclaration months of the 14 points: rollover every 60 months at
5 different offsets, annual redeclaration at 2 offsets). The scenario shift is read every month but is
exogenous. The structure is still month by month: month `m` of a redeclaring policy needs the
portfolio at `m - 1`, which needs every policy's month `m - 1`. A real book with issue dates spread over
the year redeclares in every month. The task forbids exploiting the sparsity. Owner decision 2 offers
the monthly variant.

**Book: 1,120 policies (80 x the 14 points).** The coordinator gives 2 to 3 s for the 11,200-policy book
compiled, so 1,120 is 0.2 to 0.3 s a projection before coupling overhead [inferred]. The month-outer
order touches every policy's memo storage each month: the full-book check holds 37,586 cached values a
policy, 42.1 million for the book, about **340 MB as 8-byte values** per trial in flight, per worker
[measured count, inferred bytes]. Expect 1.5 to 3x slower per policy than task M's policy-at-a-time
order [inferred, not measured], so roughly 0.3 to 0.9 s a trial and 16 to 48 s a solve of 53 trials on
one worker. 1,400 (100 x 14) was the first candidate; 1,120 keeps the coupled trial inside 0.2 to 0.5 s
with more margin.

**Assets: built on task B's conventions.** Same instrument index (opening rows in row order, then new
issues by month, class ascending within a month), pro-rata funding of shortfalls (every bond sold in
the same fraction), fixed-proportion reinvestment, an operating-cash buffer as a fraction of the value
before trades (task B: 2%; here 1%), cash accruing at the one-month rate, value = cash + market value.
Simpler than task B: one currency, no collateral, no derivatives, no transaction costs, bullet bonds
with semiannual coupons, and per-unit values computed by plain discounting on the scenario curve
(task B read precomputed per-unit tables). 40 opening bonds (9 to 360 months, coupons 3.25% to 6.75%,
face-weighted coupon 5.0%); new bonds 5/10/20 years at 25/50/25%, bought at par on the curve of the
purchase time. When every bond is sold, cash goes negative (borrowing at the one-month rate): this
keeps the terminal value continuous in the opening amount, which the secant needs.

**Earned rate: the book yield, face-weighted coupon of the bonds held at the end of the month.** Every
bond is held at par book value (opening bonds are taken as bought at par; new bonds are bought at
par), so the book yield is the face-weighted coupon. Pro-rata sales do not change it; reinvestment at
new-money par yields moves it. So it depends on the opening amount (a larger amount means more
reinvestment relative to holdings), and every trial needs a full coupled projection. Cash is left out
of the earned rate (it can be negative late in a run).

**Scenarios: 9, modelled on (not quoted from) the Bermuda prescribed scenarios.** Base curve
`z(y) = 3.5% + 2% (1 - exp(-y/5))` (3.86% at 1 year, 5.23% at 10, 5.49% at 30), annual knots 1 to 30
years, held flat in time in the base. Shifts reached linearly over 10 years then held: down/up 1.5%
parallel; down_up/up_down 1.5% over 5 years and back over 5; four twists (-1.5%/-1.0%, -1.0%/-1.5%,
+1.0%/+1.5%, +1.5%/+1.0% at 1 and 30 years, linear in term). All shifts are 0 at time 0, so the opening
portfolio's value is the same in every scenario. The curves are given as explicit values
(`zero_curves.csv`) so no platform interprets the construction.

**Solve: secant from data-defined start points.** `A0` = opening account value of the in-force
policies (40,178,354.71), `A1 = 0.9 A0`, secant updates, stop at `|V| <= 1e-7 |A|`, at most 12 trials.
53 trials in all (5 or 7 a scenario). Bisection (task B's rule) would need about 26 trials a scenario
for the same accuracy. The milestone-II funding solve (f10, N2/W14 records) is a bracketing solver with
a verification trial, so its trial count depends on its bracket; the secant here is simpler to state
exactly. The terminal value is close to linear in `A` (slope about 8: a time-0 unit grows to about 8
by month 495), with curvature in the up scenarios (more forced sales at a loss), hence 7 trials there.

**Outputs.** BEL, trial count and trial history per scenario; the maximum; and the base scenario's 7
monthly series at the first trial (`A0`) and at the last (the BEL).

**Why two series files, and the tail rule.** At the solved amount the assets are driven to zero at the
end. In the last 16 months (479 to 494) the asset value is below 1e-4 x BEL (0.2 down to 0.003 against
a BEL of 34.5 million), so ratios formed from it (earned rate, sale fraction) are ill-conditioned.
Measured: moving the opening amount by 1e-12 relative moves the base earned rate by 1.3e-7 in month 494
and by at most 7.7e-13 before month 479. The first trial (`A0`, terminal value 45 million) is
well-conditioned everywhere, so it is checked tightly (1e-9 of each quantity's scale). The BEL series is
checked on the scale of the opening amount (money within 1e-8 x BEL), with rates checked in every month
except the tail. Even with the BEL moved by 1e-9 relative, the largest move in checked months is about 0.3 in money against a tolerance of 0.35, and
7.7e-10 in rates against 1e-8 [measured]. A port's BEL realistically differs by 1e-15.

**Like-for-like rules.** Per scenario, only the `Scenario` item (curve, discount factors, par coupons,
rate shift) is shared between trials. Per-unit bond values are computed inside each trial, not
tabulated per scenario (task B was given such tables). They depend on the scenario only, so a real
engine would share them; forbidding it keeps every trial a full asset step. The asset side costs little
next to the liability either way (owner decision 6). Policies may not be deduplicated. No value may be
reused between trials, even liability months before the first redeclaration (they do not depend on
`A`).

## 2. Results (reference)

| Scenario | BEL | vs base | Trials | last trial abs(V)/(tol A) | previous trial abs(V)/(tol A) |
|---|---|---|---|---|---|
| base | 34,541,592.02 | | 5 | 9.7e-4 | 14.4 |
| down | 32,268,599.71 | -6.6% | 5 | 0.10 | 6.1 |
| up | 36,879,254.66 | +6.8% | 7 | 0.011 | 106 |
| down_up | 30,942,053.81 | -10.4% | 5 | 1.9e-5 | 1.67 |
| **up_down** | **38,254,502.86** | **+10.7%** | 7 | 0.49 | 292 |
| down_steepen | 32,539,867.08 | -5.8% | 5 | 0.13 | 6.7 |
| down_flatten | 32,748,942.13 | -5.2% | 5 | 6.0e-4 | 9.9 |
| up_steepen | 36,368,658.09 | +5.3% | 7 | 1.0e-3 | 5.7 |
| up_flatten | 36,616,279.05 | +6.0% | 7 | 1.3e-3 | 22.3 |

Binding scenario (maximum BEL): **up_down**, 38,254,502.86. The stopping decisions are far from the
threshold. The closest is down_up's fourth trial, 1.67x the threshold, where a port would have to differ
by 40% in `V` to stop a trial earlier; the largest last-trial ratio is 0.49. So a correct port runs the
same 53 trials.

**Why the BEL moves this way (the direction is sensible).** After month 0 the portfolio has an effective
duration of 8.3 years, against 4.6 years for the liability outflows from month 1 (82% of the
undiscounted outflows are paid by month 72, most of them in the 90%-a-year shock-lapse wave when the
5-year guarantee ends). The assets are longer than the liabilities, so rising rates raise the BEL:
bonds are sold at a loss to pay the wave. Falling rates lower it: sales are at a gain. Rates at their
peak exactly when the wave hits (up_down peaks at month 60) is the worst case; down_up is the best. The
twists sit between the parallel cases, ordered by the shift at the 5- to 15-year terms where the
portfolio sits. Decomposition (BEL in millions, the solve rerun with links switched off,
scratch run):

| Scenario | full | no feedback (stored `credit_rate`) | no liability shift (stored `scenario_rate`) | neither (task M liability) |
|---|---|---|---|---|
| base | 34.542 | 34.832 | 34.542 | 34.832 |
| down | 32.269 | 31.982 | 32.043 | 32.441 |
| up | 36.879 | 37.670 | 37.007 | 37.205 |
| down_up | 30.942 | 30.406 | 30.781 | 31.130 |
| up_down | 38.255 | 39.229 | 38.239 | 38.464 |

The asset effect alone (last column) gives the ordering. The feedback dampens it: in up scenarios the
earned rate rises with reinvestment, the credited rate follows, and dynamic lapses and forced sales
fall (up_down -1.0 million). In down scenarios the reverse (down_up +0.5 million). In the base it lowers
the BEL by 0.29 million (renewal rates 4.45% to 4.64% instead of 4.45%: fewer lapses, and so fewer sales).
The liability shift moves BEL by up to 0.23 million.

## 3. Verification (all run 2026-12-09; numbers measured)

1. **The stored model in plain Python = task M.** `mxlite` exec of the stored `Data` and `Projection`
   (from the CSVs) gives the task M shipped results 110,880 of 110,880 bit-equal (scratch run, 0.4 s).
2. **Feedback off = task M totals** (`ebs_reference.py nofeedback`): the coupled run with the stored
   `credit_rate` and the changed `scenario_rate` (base, shift 0), the 16 task M quantities summed over
   the book against `myga-inputs/expected_timing.bin` x 1,120/11,200: **7,920 of 7,920 within 1e-12
   relative** (max 1.7e-13; 2,959 bit-equal; the rest differ by the weighted sum against 11,200 additions).
3. **The published Cells over 1,120 separate items** (`ebs_reference.py fullbook`: `Portfolio.liab_cf`,
   `total_av` and `total_pols` as published, 1,120 `Projection` items, base first trial): every series
   within 2e-15 to 1.6e-14 of its scale of the weighted reference; terminal value 45,270,678.156886 both
   (1.1e-14 relative). 82 s, 4.7 GB in Python, 37,586 cached values a policy. So the reference's 14-point
   weighting does not change the result.
4. **Independent second calculation** (`ebs_loop.py`; own CSV reading, `np.interp` curve, `np.power`
   discounting, vectorised bond values and flows, NumPy sums, own month loop, the two changed Cells
   written as closures from the stored logic; shares only the 125 unchanged stored Cells, checked in 1
   and 2): `compare base up_down down_flatten`:
   - at `A0`, all 13 debug quantities within **3e-15** of their scale;
   - at each BEL, within **2.3e-13** outside the tail, terminal values within 3e-15 x A. In the tail,
     earned rate 8e-10 of scale (4.2e-11 absolute) and sale fraction 6e-7, the ill-conditioning above.
   - **its own solve**: every scenario's BEL within **1.0e-15 relative**, the same trial counts (9 of 9).
     `ebs_loop.py write` output passes `check_ebs.py` (BEL max 1.02e-15, trial amounts 1.02e-15, series
     max 9e-8 in money).
5. **Convergence**: every scenario converges (5 or 7 trials); last-trial `abs(V)/A` from 1.9e-12 to 4.9e-8,
   all within the 1e-7 tolerance.
6. **Checker** (`check_ebs.py`): PASS on `ref_out/` (all bit-equal) and on the loop's output. FAIL, each on
   the right line, on: one BEL x (1 + 3e-9); one trial count changed; one first-trial earned rate + 1e-9;
   one BEL-series market value + 1.0. PASS (as intended) on a tail-month earned rate + 1e-6 and on a
   whole market-value series x (1 + 1e-13). MISSING when a file is absent.

## 4. Sizes and run times

- Inputs: 2.9 MB (`zero_curves.csv` 2.8 MB). Opening portfolio 40 bonds; bond slots 40 + 3 x 495; at most
  280 bonds held at once (base, first trial; 161 at the BEL).
- Reference (plain Python, 14 weighted points, this machine, load average below 0.2): one coupled trial
  0.55 to 1.38 s, median 0.75 s; the whole solve (53 trials) **43.3 s on one worker**, 13.3 s on four
  (9 scenarios over 4 processes). The independent loop: 0.7 to 1.1 s a trial, 14.0 s for the solve on 4
  processes. The full-book check: 82 s for one trial.
- Platform estimate (not measured): see section 1, about 16 to 48 s a solve on one worker; four workers
  at most 3x faster (9 scenarios in 3 rounds; the 7-trial scenarios set the pace); about 340 MB of memo
  storage per worker.

## 5. Time a platform agent needs: 2 hours [estimate, not measured]

What makes 2 hours realistic for an agent with task M, task B and task P working: the liability is its
own port with two Cell edits; the formulas are given as source in the model's style, so a translator
route takes `Scenario.py` and `Portfolio.py` like any other Space (cross-item references exist in task
A: `act`, `mkt`); the kernels are 7 short functions (about 100 lines); the inputs are 3 CSVs and a JSON
file; the checker and a 13-quantity debug file localise errors; the solve is 10 lines. Rough split:
inputs and Scenario 20 min, kernels and Portfolio Cells 30 min, coupling the engine month-outer and
wiring `portfolio` into `Projection` 30 to 45 min, solve, outputs, timing and `run.sh` 20 min,
debugging 20 min. The risk is the coupling: an engine that projects one policy at a time over all
months, reusing one cache, has to keep 1,120 policies' caches alive and change its loop order (or its
memoised entry point). That is the point of the task, and an agent that cannot finish should say so.
Scope cuts if the first agents run over (none applied): drop the six non-parallel scenarios (3
scenarios, 17 trials); or drop the `scenario_rate` change (one Cell).

## 6. For the owner to decide

1. **Two changed Cells or one.** The scenario link (`scenario_rate`) makes the rate scenarios act on the
   liability too (realistic). The feedback alone would be one Cell.
2. **Redeclaration-month feedback (as built) or monthly.** As built, the earned rate enters at
   redeclaration months, 85 of 495 in this book, which is faithful to the product. A one-line variant
   (`portfolio.renewal_rate(t)` in every renewal month) binds every month but credits like a
   current-rate annuity.
3. **The shipped book includes new business.** 7 of the 14 points are issued at the valuation date
   (premium 56 million in month 0 for the book, reinvested at once) and point 14 is issued 15 months
   later. A Bermuda BEL covers business in force at the valuation date; the task keeps the shipped
   book so that the platforms reuse task M unchanged. Dropping future issues would need a book rule
   change.
4. **Simplifications against the Bermuda rules:** scenarios modelled on, not quoted from, the prescribed
   nine; no spreads, defaults or downgrades; no limit on reinvestment assumptions; no risk margin or
   capital; book value at par; borrowing allowed once assets are exhausted.
5. **Parameters** chosen, not calibrated: crediting spread 55 bp, buffer 1%, reinvestment 5/10/20 years
   at 25/50/25%, 40 opening bonds.
6. **Sharing per-unit bond values between the trials of a scenario**: forbidden here for like-for-like
   simplicity; a real engine would share them. A `shared` variant could be allowed as in brief 7a.
7. **Memory**: the coupled order keeps every policy's memo storage alive. Whether a platform that keeps
   only the months still needed (a rolling window) should be credited, and how, is open. It matters at
   100,000 policies.

## 7. Risks to like-for-like comparison

- **Trial counts**: robust (section 2), but a port with a wrong but nearly right model could stop one
  trial earlier or later. The checker requires equal counts and the trial history.
- **The tail**: handled by the two-series design and the tail rule. A port that drives the assets to
  exactly zero in a different way would still pass on money.
- **Evaluation order**: a memoised engine that pulls `Portfolio.value(T - 1)` directly recurses about
  500 months deep through the portfolio chain, plus each policy's chain. Recursion limits may bite. The
  text points to `t = 0, 1, ...` order.
- **Memory-bound timing**: month-outer access to 340 MB of memo storage makes timing depend on memory
  layout and on the machine more than in task M. Compare platforms on one machine (the evaluator's).
- **libm**: `pow` in discount factors, par coupons and the liability. Differences at 1 ulp are far
  inside the tolerances (the loop, which uses NumPy's `power`, agrees to 1e-15).
- **Task P front end**: a platform whose prepared data differ from the `Data` formulas fails the
  feedback-off totals first. That is a useful separate check (task M's `expected_timing.bin` x 0.1).

## 8. Not done or not verified

- No compiled port was built: the per-trial time on platforms (0.2 to 0.5 s target) is scaled from the
  coordinator's 2 to 3 s for 11,200 policies and from the memo counts, not measured. The coupling
  overhead and the 2-hour estimate are estimates.
- The changed model was not run in modelx (not allowed); only the unchanged numbers were compared with
  task M's live-modelx references (items 1 and 2 above).
- The direction-of-BEL decomposition (section 2, second table) is a scratch run, not a delivered
  script.
