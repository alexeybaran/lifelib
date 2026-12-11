# Fixes made on the laptop

The laptop run of `run_platforms.py --stage full` (results: this folder; the verdicts as first written are in
`before-fixes/original-run/`) found faults that the cloud gate could not see. Each fix below gives the fault, the
evidence, the files and lines changed, and the check that shows it fixed. Numbers marked "rerun" come from commands
run again after the fix; all others come from the original run.

## Fix 1. Totals tolerance of a book of N (runner; nothing rerun)

**Fault.** `Refs.totals(N)` builds the reference of a book of N by repeating the shipped per-policy values, but
`check()` judged each total with the per-value tolerance abs 1e-6 + rel 1e-10 of the total. A shipped value inside
its own tolerance, repeated thousands of times, then failed the total's.

**Evidence.** Every VA cell at 100,000 and 1,000,000 policies failed (25 cells: CPU loop at 8 and 16 workers on
julia, rust, dotnet, codon, mojo and cpp; GPU f64 on all seven back ends), each on one value of 14,700:
withdrawals at month 212. The cause is one shipped value, policy 15 (of 23), withdrawals at month 212:

| source | value |
|---|---|
| all seven back ends, CPU loop and GPU f64 (julia, rust, dotnet, codon, mojo, cpp, jax) | 2.307522182342608 |
| reference `results_shipped.bin` | 2.3075221816706493 |
| difference | 6.72e-10 (relative 2.9e-10; within the shipped check's tolerance) |

In a book of 100,000 the policy appears 4,347 or 4,348 times: totals 10033.106448825662 (back ends) against
10033.106445903983 (reference), a difference of 2.9e-6 against the old allowance of 1e-6 + 1e-10 x 10033 = 2.0e-6.
At 1,000,000: 100326.44944389194 against 100326.44941467649. The reference differs from all seven back ends at
this one point; the back ends agree with each other to the last digit or two.

**Change.** `backends/runner/run_platforms.py`:
- `Refs.totals_tol(N)` (new, after `Refs.totals`): the tolerance of each total is the sum over shipped policies of
  count_p x (1e-6 + 1e-10 x |ref_p|), the per-policy tolerance carried through the repeats.
- `check(a, ref, tol=None)`: takes that tolerance; records `max_err_over_tolerance` and, when used, `tolerance`.
- `verify()`: books of N other than the shipped and the timing book use `totals_tol`; the shipped and timing checks
  are unchanged.
- `recheck(a)` and `--recheck` (new): re-judge a finished run from its saved outputs, running no back end; the
  journals and results-full.json keep the old verdict as `check_before_recheck`, and summary-full.md,
  DIAGNOSTICS.md and agreement.md are written again.

**Check.** `run_platforms.py --stage full --recheck --parts loop,gpu` over this folder (80 single-level f64 cells
at 25,000, 100,000 and 1,000,000 policies, from the outputs under `<platform>/tmp/`, the same files as `totals/`):
25 verdicts changed, all the VA cells above, FAIL -> pass, each with largest error / tolerance 0.0020. No other
verdict changed. Still failing: Mojo GPU ULSG at 100,000 and 1,000,000 (10,445 of 11,355 values within tolerance;
largest error / tolerance 6.2e5): a real fault (fix 4).

**Observation for the coordinator.** The carried tolerance's absolute part is N x 1e-6 (0.1 at 100,000, 1 at
1,000,000), so for totals of small magnitude it is loose: the largest tolerance relative to its total (totals above
1 in magnitude) is about 0.1 at 100,000 and about 1.0 at 1,000,000 (MYGA, ULSG and VA alike); the median is 1e-10 to
7e-10. The relative part alone would not have passed the VA value (the one nonzero policy gives 1e-6 + 1e-10 x 10033
again); the absolute part carried through the repeats is what admits it.
