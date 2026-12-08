# X17 Valuation: block of months, month discount table, zero-unit rows, value on demand

| | |
|---|---|
| Plan reference | hypothesis H18, experiment X17, PLAN-M2 §9 speed rule (b); coordinator additions (v) per-path instrument universe and (vi) candidate selection |
| Worker, dates | A2, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a2`; Milestone I build `/root/alm_build/core1` (core not edited) |
| State | done. (i)-(iv): verdict per option below; (v) pass (bit-equal; a shared table cuts valuation of 5 runs by a third); (vi) measured: (a) identity, (b)/(c) pass the accounting identities |

## Question
H18: valuation, the largest part of the monthly loop (1.04 s of the rule run's 1.36 s kernel
floor, P0), can be cut several times without touching policies, by
(i) per-unit values for a block of months in one call, (ii) a per-month discount table,
(iii) skipping rows with zero units, (iv) valuing only in months where an output or a policy
needs a value. Each measured against the 1.04 s, results equal to T-1.

## Pass condition (fixed before running)
- Per option: T-1 (1e-12 relative to balance) on every compared figure, zero different
  decisions, replay mode; strategy mode where the option can change a decision's inputs.
  An option that breaks T-1 fails outright (PLAN §9).
- Speed: valuation time (the variant's own calls, `KERNEL.t_values`) against 1.04 s (P0,
  `p0/results/monthly_floor_run0.json`), and against the Milestone I entry `assetlib.values`
  timed in the same session (the machine is busier than in P0, see Setup). Package-months
  valued reported; "no more rows valued" (rule (a)) checked.
- No pass threshold on "several times" is stated in the plan; I read it as ≥ 2x on run 0.

## Setup
- Harness `devnotes/alm/m2/` (A2s, X1) with a new hook `Policies.valuer`: a callable
  `(cohort, attached book, units held, month inputs) -> UnitValues` that replaces
  `assetlib.values(book, ctx)` at both call sites (held cohorts each month, the new cohort at
  a decision). `Policies.value_every_month=False` computes `value_pre` / `value` only in
  decision months (iv).
- Kernels `m2/kern17/vkern.py` (Cython pure-Python mode, compiled by `m2/kern17/build.py` to
  `/root/alm_build/m2/a2/kern17/k17/`): the valuation path of `assetlib.values`
  (`legkern.leg_value_risk` + the three package passes, no risk) restated with the same
  arithmetic in the same order, so every variant except (ii) is bit-equal on what it
  computes. Variants in `m2/valuers.py`:

  | Variant | What it does | Option |
  |---|---|---|
  | `m1` | `assetlib.values` (Milestone I entry), the baseline | |
  | `lean` | same rows, one compiled call per cohort-month, no allocation inside the kernel, one package pass | entry cost |
  | `rows` | only packages with nonzero units (others left 0) | (iii) |
  | `block12`, `block600` | every package of a cohort for B months in one call at the first uncached month; each flow read once and discounted at every month of the block; served month by month | (i) |
  | `rowsblock12` | (i)+(iii): packages nonzero at the block's first month, B=12 | (i)+(iii) |
  | `mtab` | discount factor from a per-month table at the flow's model month (`df_month(c, cf_month - t)`) instead of the per-day memo | (ii) |
  | `lazy` | `UnitValues` computed when read: `pvd` alone (the margin) values only packages with a derivative part and nonzero units; `pv`/`pvc`/`lv` value the held packages; with `value_every_month=False` | (iv) (+(iii)) |

- Runs: W1 run 0 (rule), run 2 (LP), and X2's `runberm` (Bermuda-style trial on path 0, rule,
  `operating_base='decision'`, `operating_cash=0`; `../x02/RECORD.md`).
- Timing: `valuation.py RUN VARIANT --time` under `/home/user/alm_build/quiet-run`,
  `taskset -c 3`, `/root/.venv-alm/bin/python`, a fresh process per measurement, 3 rounds
  interleaved over all variants; replay mode, contexts and pools built before the clock, emit
  nothing (X1-SPEC §6). Load average at start 1.5-2.3 (other workers' unlocked jobs; per line
  in `results/timing.jsonl`): the baseline `m1` measures 1.28 s here against P0's 1.04 s, so
  both comparisons are given.
- Identity: `valuation.py RUN VARIANT [replay|strategy]` (functional, one process),
  `compare.compare` against the capture.

## Results

### Identity (`results/<run>_<variant>_<mode>.json`)

| Variant | Checked | Result |
|---|---|---|
| lean | run 0 replay, run 2 replay | bit-equal (every figure 0, 0 plan mismatches) |
| rows | run 0 replay + strategy, run 2 strategy, runberm strategy | bit-equal |
| block12 | run 0 replay + strategy | bit-equal |
| rowsblock12 | run 2 replay | bit-equal |
| mtab | run 0 replay | **NOT exact**: value 4.3e-3, cash 0.16 relative, 1 plan mismatch |
| lazy | runberm replay + strategy | bit-equal on every figure computed (`value`, `value_pre` are not computed outside decisions, by design) |
| lazy | run 0 replay | **not applicable**: run 0's cash floor reads the portfolio value every month (`operating_base` 'current' under `valuation='all'`), so the value is needed monthly; with it switched off floor/need differ (1.0 relative) |

### Time (`results/timing.jsonl`), seconds, min (median) of 3

| Variant | Run 0 values | vs 1.04 | vs m1 | pkg-months valued | Run 2 values | vs m1 | pkg-months |
|---|---|---|---|---|---|---|---|
| m1 | 1.279 (1.351) | 1.23 | 1.00 | 3,656,045 | 0.905 (0.978) | 1.00 | 4,004,030 |
| lean | 1.087 (1.104) | 1.05 | 0.85 | 3,656,045 | 0.734 (0.740) | 0.81 | 4,004,030 |
| rows (iii) | 1.051 (1.096) | 1.01 | 0.82 | 2,536,707 | 0.465 (0.482) | 0.51 | 689,628 |
| block12 (i) | 1.324 (1.341) | 1.27 | 1.04 | 3,735,078 | 0.900 (0.936) | 0.99 | 4,097,299 |
| block600 (i) | 2.283 (2.423) | 2.20 | 1.79 | 5,070,717 | 2.413 (2.419) | 2.67 | 6,012,840 |
| rowsblock12 (i)+(iii) | **1.000 (1.041)** | **0.96** | **0.78** | 2,596,919 | **0.430 (0.498)** | **0.48** | 789,571 |
| mtab (ii) | not timed (fails T-1) | | | | | | |

runberm (rule, values needed only at decisions):

| Variant | Values | vs 1.04 | vs m1 | pkg-months valued | calls |
|---|---|---|---|---|---|
| m1 | 1.236 (1.255) | 1.19 | 1.00 | 3,248,543 | 3,930 |
| rows (iii) | 0.969 (1.059) | 0.93 | 0.78 | 2,449,801 | 3,930 |
| lazy (iv)+(iii) | **0.410 (0.529)** | **0.39** | **0.33** | 577,470 | 1,137 |

µs per package-month valued, run 0: m1 0.350, lean 0.297, rows 0.414, rowsblock12 0.385.

### Why each option gives what it gives
- **Entry cost.** `lean` values the same rows 15-19 % faster than `assetlib.values`:
  allocation and the risk-capable package passes in the Milestone I entry (X1 §4 measured
  the entry at 20 % over the native floor). This is the only gain on run 0 that does not
  depend on the holdings.
- **(iii) zero-unit rows.** Run 0 holds nonzero units on 69 % of rows (X1 §3), run 2 on 17 %.
  Rows valued drop 31 % (run 0) and 83 % (run 2); time drops less than rows on run 0
  (0.82x vs lean 0.85x) because per-row cost rises from 0.30 to 0.41 µs: the per-day
  discount memo of each month's context is filled by whichever row first needs a date, so
  the shared part of the work stays while the cheap rows go (inferred; the cost of the
  skipped rows alone was not measured).
- **(i) block of months.** Each month has its own market context (its own curves), so a
  block shares no discounting across months: it shares only the read of each flow, and
  saves calls (12,007 → 1,045 on run 0; X1 §4: about 0.2 µs per call removed, under 0.01 s
  in all). It values rows in months after they were sold (3,735,078 vs 3,656,045 on run 0;
  5.07 M for B=600) and visits twelve contexts per flow (worse locality): no faster at B=12,
  1.8-2.7x slower at B=600. Fails rule (a)'s "no more rows valued". A block shares work
  only where the curve is the same across the block's months, which is not this model.
- **(ii) month discount table.** Flows fall on calendar days, not on model month ends; a
  table at month resolution changes every discount factor, so results are not exact (value
  4.3e-3 relative, run 0) and a decision changes. Fails T-1 outright. An exact table would
  need the flow dates on the table's grid (instrument design, not valuation).
- **(iv) value on demand.** What needs a value every month is set by the policies, not the
  valuation: run 0's cash floor is a share of the current portfolio value
  (`operating_base='current'`), so every held row is needed every month and (iv) saves
  nothing; the margin needs only rows with a derivative part. On runberm
  (`operating_base='decision'`, no monthly floor) values are needed at decisions and for the
  margin: 577,470 package-months instead of 3,248,543, 0.33x the Milestone I entry. Outputs
  that report a value every month (the default emit) would put the monthly need back.

## Result against the pass condition
- (i) block of months: **fail** (no speed gain at B=12, slower at B=600; more rows valued).
- (ii) month discount table: **fail** (breaks T-1).
- (iii) zero-unit rows: **pass** (exact; run 0 0.82x, run 2 0.51x of `assetlib.values`;
  1.01x / 0.45x of the 1.04 s).
- (iv) value on demand: **pass where the policies allow it** (exact; runberm 0.33x); not
  applicable to run 0's policy set.
- Best exact combination on run 0: (i)+(iii) at B=12, 1.000 s = 0.96x of 1.04 s, 0.78x of
  `assetlib.values` in the same session. The block part adds nothing over (iii) with the
  lean entry within noise (1.000 vs 1.051, medians 1.041 vs 1.096).
- **H18 ("cut several times") is not supported on run 0**: about 1.25x with today's kernel and
  holdings. It holds where holdings are sparse (run 2: 2.1x) or where policies need values
  only at decisions (runberm: 3x).

## What this means
- Keep (iii) as the step's default (value held rows only) and the lean entry (or the
  equivalent change in `assetlib.values`: no allocation per call, valuation-only package
  pass). Both are exact.
- Make (iv) a property of the policy set: a policy (or output) declares which values it reads
  per month; the step values only those. Cheap to do in the step (`Policies.valuer` +
  `value_every_month` here); the gain depends on the user's policies.
- Drop (i) and (ii) as valuation options for this model: no shared work exists across months
  with a context per month, and a month grid is not exact. Revisit (ii) only with
  month-grid instruments.
- For PLAN §9 (b): with the current kernel arithmetic per flow (one discount factor from the
  per-day memo, one spread exponential), the valuation of run 0's held rows is near its
  floor; a further cut needs fewer rows (holdings) or less arithmetic per flow (kernel),
  not a different call pattern. (v) (one table of per-unit values per path, shared by runs)
  is the remaining lever, measured below.

## (v) Instrument universe separate from holdings

### Design (`m2/universe.py`, kernel `kern17/vkern.py: universe_values`)
- The universe of a path is its instruments, defined once: the opening book (source 0) and
  each decision's pool (source dm + 1): 5,000 + 49 x 1,006 = 54,294 instruments on runberm's
  path. Nothing is created per run.
- A run holds units per cohort row (a lot: units, purchase month = the cohort's decision,
  price paid). A row maps to (source, source row) through its origin: opening rows are
  (0, r); the cohort bought at dm has origin (dm + 1, r) and row r is the pool row
  `buy_rows[r]`, recorded per run by a strategy wrapper (`Recording`). Merged cohorts keep
  their rows' origins. Per run this is one int array per cohort (the rows bought).
- Per (source, month) a table of per-unit values (`lv`, `pv`, `pvc`, `pvd`) over the rows any
  run has held: a row gets a slot the first time a run holds it; a slot is computed once per
  path and month (same arithmetic as `rows_values`, so bit-equal), then gathered into the
  run's cohort arrays. Filling and gathering are one compiled call per (cohort, source) and
  month. Only held rows (nonzero units) are valued.
- Tables kept: `keep=True` (runs one after another: every month kept) or lockstep (the runs
  advance month by month together; a month's tables are dropped when the next starts).
- Decision quantities that depend only on the path and the strategy settings (the pool's
  values with risk, the candidate unit table) are shared between runs through
  `path.shared_decision` (a hook in `m2/decide.py`); pools are kept.

### Identity (`results/universe_runberm_{shared,lockstep}_strategy.json`)
5 runs on runberm's path (Bermuda-trial capture, X2), opening `Scaled.amount` x 0.8, 0.9, 1.0,
1.1, 1.2, strategy mode (the rule decides in each run): every monthly figure and every unit of
every run equal (difference 0) to the same run valued independently (`valuers.Rows`), in both
`shared` and `lockstep`; the run at x 1.0 bit-equal to the capture (every figure 0, 0 plan
mismatches).

### Time and memory (`results/universe_runs.jsonl`), 5 runs, seconds, min (median) of 3

| Config | Valuation, 5 runs | Rows valued (package-months) | Total, 5 runs | Table memory |
|---|---|---|---|---|
| indep (each run values its own held rows) | 3.404 (3.866) | 10,099,115 | 24.08 (27.75) | 0 |
| decisions (indep + shared decision quantities) | 3.621 (3.646) | 10,099,115 | 24.83 (25.06) | 0 |
| **shared** (`keep=True`) | **2.252 (2.341)** | 3,156,381 computed, 10,074,115 served | 23.24 (23.62) | 168 MB per path |
| **lockstep** | **2.288 (2.545)** | 3,156,381 computed | 23.75 (26.00) | 2.8 MB peak (one month) |

Per run (first round, µs per package-month served): indep 0.33-0.42 after the first run;
shared 0.40 for the second run (mostly filling), 0.23 / 0.16 / 0.11 for runs 3-5 (mostly
gathering). The run at x 0.8 holds far fewer rows (383k: its book runs off early).
Against 1.04 s per run: indep 0.68 s per run (3.40 / 5), shared 0.45 s per run (0.43x).
When nothing is shared yet, a run costs about what it costs alone: the x 0.9 run (the first
with a full book) 0.895 s shared vs 0.952 indep in round 1, 0.942 vs 0.786 in round 2 (slots,
fill and gather vs direct valuation).

### What this means for (v)
- Sharing the per-unit table between runs on one path cuts valuation by a third over 5
  runs (2.25 vs 3.40 s); the computed rows fall to 31 % (the 5 runs hold overlapping but
  different rows). The gain grows with the number of runs and with their overlap; the cost
  that remains per run is the gather (about 0.1 µs per package-month).
- Lockstep keeps the table at one month (2.8 MB); runs one after another need the whole
  table (168 MB per path, 146 MB for one run's rows). Lockstep is the shape to use for the
  Bermuda trial: N runs advance month by month on the same path; it is a loop over runs
  inside the month loop, which the step contract allows (the carry is per run).
- Sharing the decision quantities (pool values with risk, candidate table) saved nothing
  measurable on runberm (24.83 vs 24.08 s total, within noise): they are 49 calls per run.
- On runberm the rest of the loop dominates (about 4.5 s per run outside valuation: the
  Milestone I funding rule, X1 §5), so the whole-run saving is 4 % (23.24 vs 24.08 s).
- A run's carry needs no instrument data of its own: cohort rows (units, price paid,
  origin) + the per-cohort rows-bought arrays; the books can be views of the universe.
  Not done: the carry here still holds the attached cohort books (as today), so the
  checkpoint saving is not measured (see X15).

## (vi) Candidate selection from the universe

### Created and never bought (the question as first asked)
- Each decision creates 1,006 candidates (981 bonds at 10 tenors x issuers, 20 swaps, 5
  packages); the rule buys about 200 (9,607 rows over 49 decisions on runberm): **806 a
  decision, 80 %, are created and never bought** by the run. Over the 5 runs of (v),
  17,309 instruments were held by any run, of which at most 5,000 opening ones: at least
  12,309 (25 %) of the 49,294 pool instruments were bought by some run, at most 75 % by none.
- With seasoned instruments serving as the shorter tenors ((c), tolerance 6 months), the
  universe shrinks from 49,294 instruments created to **9,618 (-80 %)**: new issues created
  per decision 1,006, 897, 679, 570, 570, then from the sixth decision (month 71) on 134 of
  1,006: only those have no seasoned bond of the same
  issuer and currency within 6 months of their tenor (the longest tenors, the swaps and the
  packages).

### Design (`m2/selection.py`; the universe and valuer of (v) unchanged)
The candidate set at a decision is a selection from the path's universe, a parameter:
- (a) `new`: the decision's new issues (the pool, returned as it is: identity variant);
- (b) `seasoned`: new issues plus every seasoned bond of the universe (created at an earlier
  decision, paying after the decision month), bought at market price;
- (c) `tenor`: seasoned bonds as in (b); a new bond is created only where no seasoned bond
  of the same issuer and currency has a remaining life within 6 months of its tenor
  (derivatives always created).
Seasoned candidates are bonds only: a seasoned swap or FX forward would be entered
off-market, which the plan's derivative entry cost does not cover (not attempted). The
candidate book of a decision is built from the universe's sources (`assetlib.merge` of the
rows offered) and its rows' (source, row) are recorded (`path.cand_source`); the rule
(`decide.Deciding`, Milestone I rule) is unchanged and sees one candidate table.

**Lots.** A purchase is a cohort row as today: units, purchase month (the cohort's
decision), price paid per unit (`pk_cost`: the instrument's value in the purchase month,
the price the rule saw), and the instrument as (source, source row) in the universe. The
same instrument can be held in several lots (bought at issue, bought again seasoned); all
its lots read one per-unit value from the universe table. Cost of the representation: the
cohort-to-universe map, one int per lot row (one source) or two (several sources), 8-16
bytes per lot row; nothing per instrument. Book value = sum of units x price paid; sales and
maturities relieve each lot at its own price; merges keep each row's price and origin.

### Accounting identities (functional runs, `results/selection_runberm_<mode>.json`)
Worst over 600 months, relative to the month's value:

| Identity | (a) new | (b) seasoned | (c) tenor |
|---|---|---|---|
| cash roll-forward from the path's inputs | 1.1e-17 | 1.1e-17 | 1.1e-17 |
| trade cash = proceeds - price paid - costs - haircut | 3.0e-16 | 3.0e-16 | 3.0e-16 |
| book value roll-forward (purchases at price paid, sales and maturities at lot price, merges) | 9.5e-16 | 7.7e-16 | 2.4e-15 |
| price paid = value in the purchase month | 0 | 0 | 0 |
| value: universe table vs each cohort valued on its own book (`valuers.Rows`) | equal, every month and final carry | equal | equal |
| (a) only: the capture (via (v): x 1.0 run) | bit-equal | | |

### What differs from (a)
| | (a) new | (b) seasoned | (c) tenor |
|---|---|---|---|
| Instruments created over the path | 49,294 | 49,294 | 9,618 |
| Candidates offered a decision (rule problem size): median / max | 1,006 / 1,006 | 12,996 / 13,759 | 3,404 / 3,404 |
| Rows bought / of them seasoned | 9,607 / 0 | 9,740 / 7,722 | 9,740 / 8,306 |
| Lots held at months 120 / 300 / 599 | 2,274 / 4,393 / 4,999 | 2,116 / 4,412 / 4,778 | 2,116 / 4,412 / 5,013 |
| Instruments held at decisions: first / middle / last | 5,063 / 4,410 / 5,199 | 5,063 / 2,022 / 2,490 | 5,063 / 1,542 / 1,458 |
| Package-months computed / served (universe) | 2,449,801 / 2,449,801 | 1,329,820 / 2,391,272 | 1,052,249 / 2,438,653 |
| Decisions, 49 (s), timed min (median) | 2.12 (2.25) | 10.91 (11.23) | 5.40 (5.77) |
| Valuation (s), timed | 1.19 (1.30) | 1.73 (1.78) | 1.61 (1.74) |
| Loop (s), timed | 5.65 (6.05) | 15.27 (15.58) | 9.27 (10.10) |
| Peak RSS (MB; prebuilt contexts about 900 of it) | 978 | 1,760 | 1,266 |
| Universe tables (lockstep, one month) | 2.9 MB | 2.7 MB | 2.7 MB |
| Final value / book value | 639,900 / 591,153 | 646,032 / 598,732 | 647,174 / 601,095 |

- With seasoned bonds offered, the rule buys mostly seasoned ones (79 % in (b), 85 % in (c)):
  it buys the same names again, so a lot set holds about 2-3 lots per instrument and the
  valuation computes per instrument (1.05-1.33 M package-months instead of 2.44 M): with
  shared instruments the per-unit table also saves within a run.
- (b) makes the candidate table 13 times larger by the end (13,759 rows): decisions cost
  5.1x (10.9 vs 2.1 s) and memory +780 MB peak (the candidate book, its values with risk
  and the rule's tables at a decision). (c) offers 3.4 times as many as (a) at 2.5x the
  decision time and +290 MB.
- Valuation is slower in (b) and (c) (1.73 / 1.61 vs 1.19 s) although fewer package-months
  are computed: a cohort bought from seasoned candidates draws from up to 48 sources, one
  fill-and-gather call per (cohort, source) and month with scattered access. Not tuned.
- Timed under quiet-run (`results/selection_timing.jsonl`, 3 processes each, load 2.3-2.5).
- Results differ (they are different strategies' inputs): final value +1.0 % (b), +1.1 % (c).

## Not done, limits
- Timings on a loaded machine (load 1.5-2.3 at start; the in-session baseline is 23 % above
  P0's 1.04 s). Ratios to the in-session `m1` are the more reliable figures.
- lazy not timed on runs 0 and 2 (not applicable to their policies, see above).
- mtab not timed (fails T-1).
- rows valued by Milestone I inside a run were not counted (X1 §2's inferred set).
- Compiled models (A2c, X1) call the same `valuer`; not timed separately here.
- (v): only runberm's path and the rule; the N-run saving with the LP optimiser not measured.
  The carry still holds attached cohort books (a thin carry of units + universe map was
  not built), so the checkpoint size saving is argued, not measured.
- (vi): the rule only (runberm); (b)/(c) with the LP optimiser (run 2, up to 13,759
  candidates) not run. Seasoned derivatives not offered. One tolerance (6 months). The
  rule unchanged: it was not designed for 13k candidates and no tuning was done.
- (vi) is not an identity variant: the accounting identities and the own-book valuation are
  the checks; the (b)/(c) results themselves (+1 % final value) are not evaluated.

## Proposals for the plan (not edited)
- PLAN §9 (b) / H18: record that (i) and (ii) are not available for this model (no shared
  discounting across months; a month grid is not exact); the levers are (iii) rows held,
  (iv) values a policy reads, and (v) a per-path table shared by runs.
- The instrument universe (v) and candidate selection (vi) suggest an "instruments" component
  separate from "holdings": a path-level table of instruments and per-unit values, lots as
  (instrument, units, purchase month, price paid). (c) cuts instruments created by 80 % at
  2.5x decision time with the current rule.

## Failed or abandoned attempts
- None beyond (i) and (ii) above.

## Reproduce
    cd devnotes/alm/experiments/m2/p1/x17
    /root/.venv-alm/bin/python ../../../../m2/kern17/build.py
    /root/.venv-alm/bin/python valuation.py 0 rows strategy                     # identity
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python valuation.py 0 rows --time
    /root/.venv-alm/bin/python universe_runs.py lockstep --check                  # (v)
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python universe_runs.py shared --time
    /root/.venv-alm/bin/python selection_runs.py tenor --check                    # (vi)
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python selection_runs.py seasoned --time
