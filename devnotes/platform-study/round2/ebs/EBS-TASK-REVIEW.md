# Task E (EBS BEL with portfolio interaction): independent review

Reviewed 2026-12-09 by an independent reviewer (not the author). Scope: `PILOT-EBS-TASK.md`, `ebs-inputs/`
(formulas, inputs, expected results, README, checker), `ebs_reference.py`, `ebs_loop.py`, `check_ebs.py`,
`make_ebs_inputs.py`, `mxlite.py` and `EBS-TASK-NOTES.md`. These were read against brief sections 7a to 7c,
`PILOT-MYGA-TASK.md`, `PILOT-TASK-P.md`, `PILOT-TASK-P2.md` and the stored `MYGA_US_SEC`. Nothing was
committed.

**Verdict: ready to send after the corrections below.** I found one blocking problem, the owner's data
rule (task P2), which was missing from the text. It is fixed. The design, the reference and the checker
are sound. Every claim of the coordinator header was reproduced. The open items are owner decisions
(last section).

## 1. Findings

### Blocking (fixed)

**B1. The owner's data rule (task P2) was missing.** The text cited only the task P rule ("no modelx, and no
file written by modelx") and said "reuse your task P front end". Task P allowed Python, pandas and NumPy
for data preparation, and P2 withdrew that. Nothing said that the new inputs (`zero_curves.csv`,
`opening_portfolio.csv`, `params.json`) must be read natively. So an agent could have prepared the curves
in Python and been within the text. Fixed in the text (*What you are given*) and in the README:
- the P2 rule applies to all inputs;
- Python may only translate `formulas/*.py` at build time;
- the expected results are never read by a run.

### Should fix (all fixed)

**S1. The Cell set grew, and the text did not say so.** By name reachability, 126 of the stored model's
160 `Projection` Cells are reachable from task M's 16 quantities. `av_at`, which `Portfolio.total_av`
calls, is not among them. A front end that prunes to the reachable set, as task P item 5 asks, would leave
it out. The text now names the extra roots (`av_at`, `proj_len`, `av_pp_init`, `pols_if_init`).

**S2. "Interaction on a monthly basis" needed a plain statement.** The text opened with "act on each other
month by month" and mentioned the 85 redeclaration months only as something not to exploit. Measured:
- The portfolio does read every policy's cash flow every month.
- The liability reads the portfolio only at redeclaration months: 85 distinct valuation months of 495
  (counted from the memo of `renewal_rate` in a base trial). In the other months its only scenario link is
  the exogenous rate shift.
- Between `A[0]` and the base BEL the liability cash flows move by at most 7.5e-6 of their scale, and
  months 0 to 29 do not move at all.

So the coupling is monthly in structure but sparse and weak in effect. It is still well above the
solve's precision: reusing a liability computed once moves the base BEL by 6.7e-5 relative. A paragraph
*How strong the interaction is, plainly* now says this. Owner question 2 (a monthly-declared variant)
stays open.

**S3. The "holdings in place" permission rested on a condition that was not stated.** The text said month
`t - 1`'s holdings are not read after month `t`'s are made. But `earned_rate(t)` and `mv(t)` read
`holdings(t)`, and they are output series. In the reference they are evaluated after the whole run, from
memoised copies. An engine that overwrites in place without evaluating them first gets wrong series. The
text now says to evaluate them before the next month's trades.

**S4. `A[0]` was ambiguous.** Three questions had no answer:
- Is it computed once per process, or per scenario? The rule says "nothing at all between scenarios".
- Is it counted in `n_projection_items`?
- `expected_bel.json` carries `start_amount`, which a run could read.

Now: compute it in each scenario's solve, inside the timed run, never read from the expected file; it is
not counted.

**S5. Cross-Space cycle.** `Portfolio` holds 1,120 `Projection` items and every `Projection` item holds its
`Portfolio`. That is a cycle at the Space level, though not at the Cell level. Typed translators (Rust,
Mojo, Julia struct types) may need a handle to express it. The text now allows any handle that returns
the same trial's Cell value. It also states the causality, which I checked on the reference: a liability
value of month `t` needs the portfolio only up to `t - 1`. This includes `av_at(t, EOM)`, which reads
`pols_if_at(t + 1, BEF_NB)`. In a base trial evaluated liability-first each month, no violation was found
over 495 months.

**S6. JSON and CSV practicalities under P2.**
- Some languages have no JSON reader in their standard library. The text now says that the `params.json`
  scalars equal the References at the end of `Scenario.py` and `Portfolio.py` and may be taken from them
  at build time.
- `scenarios.csv` has quoted fields that contain commas. It is marked as not needed for the calculation.
- The README now states the scenario order (the same in `params.json`, in `scenarios.csv` and in the row
  blocks of `zero_curves.csv`).

### Minor (fixed)

- **Secant:** the update is now written with explicit parentheses (the reference's Python evaluation
  order). `k = 0` is stated as included in the stop rule. The text says what to do when 12 trials are not
  enough.
- **`bel` and `bel_hex`:** `bel` must round-trip; `bel_hex` is information only, in any hexadecimal form.
  The checker ignores `bel_hex`.
- **`variant` field:** brief section 5 requires it in timing files, but the `results.json` list and the
  checker's field list left it out. Added to both; it is information only, and `ref_out` still passes. The
  extra variant is named `PILOT_VARIANT=shared` (brief 7a).
- **`warm_run_s`:** it is the median of 3, while the brief has the best of 3. Kept, and the text now says
  it differs on purpose. See owner question 9.
- **BEL wording:** under the scenario-based approach the BEL is the largest scenario requirement. "The
  scenario's BEL" is now defined as that scenario's requirement.
- **Memory:** about 37,600 cached values a policy, about 340 MB a trial as 8-byte values; with 4 workers,
  4 trials are in flight at once; free a trial's items when it ends.
- **Debug hint:** with `credit_rate` switched back, `scenario_rate` stays changed (the base shift is 0.0).
- **Priority order** if time runs short: one base trial, then the 1-worker solve, then 4 workers, then
  the timings, then the report.

### Minor (not changed; for the coordinator)

- **Remove bytecode caches before publishing.** Running `ebs_reference.py` writes
  `ebs-inputs/formulas/__pycache__/`, because it imports `portfolio_kernels` from there. I deleted the one
  my runs created. Check again before publishing `ebs-inputs/`.
- **Keep the trial-history check.** A liability driven by the previous trial's portfolio gives a base BEL
  only 8.0e-10 relative from the reference. That is inside the 1e-9 BEL tolerance. It is caught by the
  trial counts (9 against 5) and the trial history (4.4e-5). Removing either check would let this
  shortcut through.
- **Some rules can be enforced only by code review.** No numerical check can see whether bond values are
  shared between trials, whether the redeclaration sparsity is exploited, or whether policies are
  deduplicated, because each gives the same numbers. The report's *Calculation structure* table and the
  item counts are the only evidence.
- **Some liability errors fail only the BEL.** Errors that vanish when the shift is 0 (for example a
  missing shift on the MVA yield) leave the base series unchanged. They are caught by the other
  scenarios' BELs (3.6e-3 relative); see table 3.
- **Optional within-month parallel splitting favours threads.** Platforms with cheap shared-memory
  synchronisation gain from it; it is optional, so I left it.
- **Build-time parameters are baked in.** Taking `book_size` and `T` from formula References at build time
  bakes them into the build, as for the stored model's References. Owner question 10.
- **Notes still say "task P".** `EBS-TASK-NOTES.md` was left unchanged and still speaks of "task P". It is
  not sent to agents.

## 2. What I verified, with numbers

All runs used `/root/.venv-alm/bin/python` on this machine (4 cores, load average below 0.4).
Scripts are in the scratchpad, outside the repository.

1. **Regeneration.** `make_ebs_inputs.py` regenerates `opening_portfolio.csv`, `zero_curves.csv`,
   `scenarios.csv` and `params.json` byte for byte. `ebs_reference.py run --workers 4` took 12.7 s
   (53 trials, about 0.7 s a trial). It reproduces the three `.bin` files and `ref_out/` byte for byte, and
   `expected_bel.json` equal in every field except `reference_wall_s`. I restored the original
   `expected_bel.json`, so its timings are the author's.
2. **No modelx.** No script imports modelx, and the stored source's `from modelx...` line is never
   executed. The reference, `nofeedback` and `ebs_loop.py compare` were run under an import hook that
   refuses `modelx`. Nothing failed, and `sys.modules` held no modelx module at exit. (modelx is installed
   in that environment, so the test is meaningful.)
3. **Feedback off.** `nofeedback` matches 7,920 of 7,920 task M totals within 1e-12 relative (max 1.7e-13;
   2,959 bit-equal).
4. **Full book.** `fullbook` evaluates the published Cells over 1,120 separate items and PASSES. Series
   differ from the weighted reference by 2.0e-15 to 1.6e-14 of scale. 73.7 s, 37,586 cached values a policy.
5. **Independent loop.** `ebs_loop.py compare` on base, up_down, down_flatten and up: worst 2.8e-13 of
   scale outside the tail. `ebs_loop.py write`, then the checker: PASS (BEL max 1.02e-15, the same 53
   trials, series money max 9.2e-8).
6. **Checker on perturbed copies of `ref_out`.**

   | Perturbation | Result |
   |---|---|
   | none | PASS |
   | BEL x (1 + 2e-9) | FAIL (bel) |
   | BEL x (1 + 5e-10) | PASS (as intended) |
   | trial count changed | FAIL |
   | history one trial short | FAIL |
   | BEL as a string | FAIL (unreadable) |
   | BEL NaN | FAIL |
   | wrong `max_bel_scenario` | FAIL |
   | first-trial earned rate + 1e-10 | FAIL |
   | first-trial policies + 2e-6 | FAIL |
   | BEL-series cash + 0.5 | FAIL |
   | earned rate + 2e-8 at month 478 (last checked month) | FAIL |
   | policies + 2e-8 | FAIL |
   | tail earned rate + 1e-6 | PASS (as intended) |
   | truncated file | FAIL |
   | column-major layout | FAIL |
   | missing file | MISSING |

7. **Conditioning: the reference solve rerun with perturbations, all 9 scenarios, then checked.**

   | Perturbation | Verdict | BEL max relative difference | Trial counts | Largest move in checked rates |
   |---|---|---|---|---|
   | every month's liability cash flow x (1 + 1e-12) | PASS | 1.0e-12 | same | 5e-16 |
   | liability cash flow x (1 + 1e-12 x a month-varying sign pattern) | PASS | 1.7e-12 | same | 2.9e-15 |
   | discount factors moved by up to 2 ulp (native `pow`) | PASS | 9.6e-16 | same | — |
   | book yield x (1 + 1e-14 pattern) (bond sum order) | PASS | 2.8e-15 | same | — |

   Real differences from summation order are 2e-15 to 1.6e-14 (item 4), so these perturbations are about
   100 times larger than a legitimate port will see. The stopping margins are 1.67x the threshold (down_up,
   the trial before it stops) and 0.49x (up_down, the stopping trial). A 1e-12 perturbation moves `V/A` by
   at most 1.6e-11, against distances to the threshold of 6.7e-8 and 5.1e-8: more than 3,000 times
   smaller. The tolerances are loose enough by about 600x on BEL (1e-9 against 1.7e-12) and by more than
   3,000x on the rate series (1e-8 against 2.9e-15).
8. **Plausible porting errors: all fail the checker.**

   | Error | BEL max relative error |
   |---|---|
   | shift on the market rate only, not the MVA yield | 3.6e-3 |
   | shift read at `min(t, last month)` | 7.0e-3 |
   | stored `scenario_rate` kept | 7.0e-3 |
   | new bonds priced on the curve of time `t` | 3.5e-3 |
   | cash grown on the curve of time `t + 1` | 2.1e-5 |
   | book yield x (1 + 1e-6) | 1.4e-7 (plus series failures) |

   `renewal_rate` reading `earned_rate(t)` is a cycle (the evaluator recursed without end), so it cannot
   produce output.
9. **Shortcuts.**

   | Shortcut | Scenario | Result |
   |---|---|---|
   | liability computed once, at `A[0]`, reused for later trials | base | BEL 6.7e-5 off |
   | the same | up_down | BEL 4.1e-5 off |
   | liability driven by the previous trial's portfolio | base | BEL 8.0e-10 off, 9 trials against 5, history 4.4e-5 off |
   | the same | up_down | BEL 1.6e-8 off, 9 trials against 7 |

   The feedback is genuinely two-way at the checked precision, but see the trial-history remark in
   section 1.

## 3. Feasibility (2 hours)

The building blocks are small: about 25 short Cells, 7 kernels (about 100 lines), three input files, a
ten-line solve and a 13-quantity debug file. Each would fit in 2 hours. Two things make it tight.

**(a) The coupling, the riskiest part.**
- An engine built for task M projects a policy at a time and reuses a cache. It has to change to
  month-outer order across 1,120 live items.
- It also has to express the Space-level cycle between `Portfolio` and `Projection` in its type system.
- `Portfolio.liab_cf` is a new construct for the translators: a Cell that loops over a list of items of
  another Space.

The prototypes' task A (Valuation reading Market and Actual items) is the nearest precedent. It had no
cycle and no loop over items, so most prototypes will need engine work, not only translation.

**(b) The volume of timed runs and memory.**
- `run.sh ebs` runs 4 complete solves. At the notes' estimate of 16 to 48 s a solve on one worker, that is
  1 to 3 minutes a call, run for 1 and 4 workers, plus debugging reruns.
- Memory is about 340 MB a trial in dense arrays. With hash-map caches it is several GB: the Python
  evaluator used 4.7 GB for one full-book trial.

My estimate: the stronger prototypes finish in 2 to 2.5 hours. Others reach a passing 1-worker solve but
not all the timings. The priority order added to the text makes a partial result comparable.

## 4. For the owner (design choices not changed)

Owner decisions 1 to 7 from `EBS-TASK-NOTES.md` section 6 stand as they are:
1. two changed Cells or one;
2. feedback at redeclaration months (85 of 495 here) or monthly;
3. the shipped book's new business;
4. the simplifications against the Bermuda rules;
5. the uncalibrated parameters;
6. sharing per-unit bond values between trials;
7. memory credit for a rolling window.

New from this review:

8. **Allowance.** 2 hours as written, or 3 hours given the engine change and the timed-run volume
   (section 3).
9. **`warm_run_s`.** The median of 3 here against the best of 3 in brief section 5. Choose one rule for
   all tasks, or keep the difference, which is now stated.
10. **Build-time parameters.** Taking `params.json` values from the formula References at build time, as
    the text now allows for languages without a JSON reader, bakes `book_size` and `T` into the build.
    This is consistent with how the stored model's References are treated. Confirm.
11. **Honesty of the headline.** If "interaction on a monthly basis" must bind every month, decision 2's
    monthly variant is the way. As built, the text now says plainly that the binding is sparse.

## 5. Changes made

- **`PILOT-EBS-TASK.md`:** header (P and P2, a pointer to this review); the scenario-based BEL wording;
  the P2 rule and file-reading rules; the `portfolio` handle; the Cell set; memory; causality; *How strong
  the interaction is, plainly*; *Holdings in place*; `A[0]` (per scenario, not read, not counted); stop
  and secant wording; failure; margins with numbers; `bel` and `bel_hex`; the debug hint; `warm_run_s`
  stated as a median; `variant`; `n_projection_items`; `PILOT_VARIANT=shared`; the priority order; "task P"
  changed to "task P2" throughout.
- **`ebs-inputs/README.md`:** the P2 rule; `params.json` optional (same values as the References);
  `scenarios.csv` not needed, with quoted commas; `expected_bel.json` for checking only; scenario order.
- **`ebs-inputs/results.json` and `check_ebs.py` (both copies, identical):** `variant` added to the
  timing field list (information only).
- **No numerical input or expected file changed.** The checker still passes on `ref_out/` and on the
  independent loop's output.
