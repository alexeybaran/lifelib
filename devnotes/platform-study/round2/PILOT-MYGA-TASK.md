# Task M message (coordinator: send now)

**Coordinator:** send the text between the two lines below to each agent, unchanged, as soon as you can
(the agents are running), and at the same moment publish `round2/myga-inputs/` (all of it; `check_myga.py`
is already inside, and `round2/myga/check_myga.py` is the same file) to the agent as
`pilot-package/myga-inputs/`. Send it to every agent in the same way. Note the time of sending. An agent
does task M after its main tasks and before the timed task U; send task U's message only when the agent
reports "main tasks and task M finished", or at the latest when its 45-minute task M allowance (from its
own logged start of task M) has run out, or at 8 h 00 plus 45 minutes, whichever comes first.

Before sending, the evaluator has checked: the inputs alone reproduce every reference value bit for bit
with an independent plain-Python engine (110,880 of 110,880 results, 7,920 of 7,920 timing-book totals,
43,177 of 43,177 debugging values), and `check_myga.py` passes on the references and fails on a perturbed
value (`MYGA-TASK-NOTES.md`).

---

## Task M: the standalone MYGA model (after your main tasks, before the timed task)

Before the timed unseen-model task (brief section 4, task U), try your porting route on a model you may
already open: the **standalone `MYGA_US_SEC` model**,
`lifelib/libraries/uslib/products/fixed_deferred_annuity/MYGA_US_SEC/` (its `Projection/__init__.py`
holds the formulas with their documentation; `model-sec.md`, `product-spec.md`, `technical-notes.md`,
`spec_sec.py`, `sample_sec.py`, `run_sec.py` and the tables are beside it, and its tests are in
`lifelib/libraries/uslib/tests/test_fixed_deferred_annuity_us_sec.py`). No other folder becomes open.

Task M is a rehearsal of your route for the timed task, on a model of the form the brief describes for
it: one Space, `Projection`, one item per policy (`Projection[idx]`, `idx` = the policy's index; no
`Market`, `Actual` or `Valuation` Space, no nesting, no reference to another item). It
is the **full** model, not task A's reduced subset: `INPUTS/dv01/reduce.py` does not apply, so the market
value adjustment (`mva_*`), the minimum guaranteed surrender value (`mgsv_*`), the free-withdrawal
allowance (`free_wd_*`, with Cells keyed by policy year `y`), the accumulation cells beside the account
value, and the rate scenario read from data tables (`scenario_rate(t, name)`, in place of `Market`) are
all in. Its inputs and references are in `pilot-package/myga-inputs/` (call it `MINPUTS`), in the same
neutral formats as `INPUTS/dv01/`; its `README.md` describes every file. Its result is reported by the
evaluator beside the scores: pass or fail, elapsed time, hand edits, speed. **The point is to build the
route so that the next model of the family needs no hand work**: what you fix by hand here, fix in your
translator, generator or loader if you can, so that it does not need fixing again.

**When.** After your main tasks (phases 1 and 2, and the wrap-up) are committed and pushed, and before
the timed task. Allowance: **up to 45 minutes of work on top of the 8-hour main budget**, from your start
of task M to its final push; log the start and end clock times in `LOG.md`. Tuning within the allowance
is welcome. At 45 minutes, commit and push what runs, even if it fails, and stop.

**What to build.** Port the model with your route from tasks A and C1, keeping the relationship style
(each Cell one readable definition, in source or in a readable generated file; the platform works out the
order of calculation). Build it in `./run.sh setup OUT` like the other tasks. Then add to `run.sh`:

`./run.sh myga MINPUTS OUT BOOK THREADS`, with BOOK one of:
- `shipped`: the 14 shipped policies (`idx` = 0..13). Write `OUT/myga_results.bin`: float64, row-major
  [14 policies, 16 quantities, 495 months], the 16 quantities in the order of `MINPUTS/results.json`
  `quantities`, each evaluated at `t` = 0 .. `proj_len() - 1` of its policy and **0.0 for every later
  month** (495 is the longest `proj_len()`). Most quantities are the Cell of that name at `t`;
  `results.json` `calls` gives each one's Cell and the References passed after `t` (`claims_death` is
  `claims(t, DEATH)`, `claims_lapse` is `claims(t, LAPSE)`, and so on).
- `timing11200`: 11,200 policies, policy `n` = shipped policy `n mod 14`. Write `OUT/myga_totals.bin`:
  float64, row-major [16 quantities, 495 months], the sum over the 11,200 policies of the same values,
  each (quantity, month) total added in policy index order starting from 0.0.

Also write `OUT/timing_myga.json` with the fields of `timing_dv01.json` (section 5 of the brief; `task` =
`"myga"`); in place of the three item counts of section 7a, give `n_projection_items` (the number of
`Projection` items computed) and, if cheap, `n_cell_evaluations`. On `timing11200` with THREADS = 1 and 4
both must pass. Use the release build you would ship (`PILOT_VARIANT` does not apply; one variant). Keep
the `OUT` directories you ran in `results/myga/`.

**Rules.** Those of brief section 7 and the common calculation structure of section 7a: one `Projection`
item per policy, **every policy computed in full as if all were different** (nothing computed for one
policy is reused by another, although the timing book repeats 14 policies; within one item each Cell
value is computed once, memoised, as in the reference model), and **nothing precalculated or loaded apart
from the inputs**: no result or intermediate value computed at build time, at set-up or in an earlier
process. Reading `MINPUTS` and building data structures from it is timed in `load_inputs_s`.

**Check:** `python3 pilot-package/myga-inputs/check_myga.py shipped|timing OUT MINPUTS`. Every value
must be within `1e-6 + 1e-10 * abs(reference)`; bit-equal values are counted as information.
Integer and boolean values are written as float64 (`True` = 1.0).

**Finish.** Commit and push with a message that starts `TASK M:`. Add a section *MYGA standalone model*
to `REPORT.md`, after *Starting material used* and before *Unseen model* (it does not count toward the
two-page limit): the clock times of your start and of your last push, and the minutes taken; what passes
(`shipped`, `timing11200` on 1 and 4 workers); what you did by hand, Cell by Cell (hand edits to
generated code, changes to your translator, generator, loader or `run.sh`); your timings (the fields of
`timing_myga.json`, shipped and `timing11200` on 1 and 4 workers); and what the next model of the family
would still need by hand. Then report **"main tasks and task M finished"** to the coordinator and wait
for the timed task.

---

## For the coordinator: what the model asks of a port beyond task A (not sent)

See `MYGA-TASK-NOTES.md` (inputs, verification, timing-book size, constructs new relative to the reduced
DV01 subset, time estimates per platform).
