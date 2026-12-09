# Platform pilot: common brief

You are one of several independent agents. Each agent builds the same prototype on a different
calculation platform. Your platform, its installation and its known pitfalls are in your addendum,
`PILOT-ADDENDUM-<platform>.md`, beside this file. A separate evaluator will re-run every prototype on one
machine and score them side by side. Read this brief, your addendum and `inputs/README.md` before you start.

All paths below are relative to the root of the repository `alexeybaran/modelx-benchmark-toolkit`, branch
`pilot/base`, unless a repository is named. `PKG` is `pilot-package/` (this directory) and `INPUTS` is
`pilot-package/inputs/`.

## 1. Purpose

The owner wants to assemble new financial models quickly with an AI assistant, run them fast, and put
interactive dashboards on them. The pilot measures, on the project's real model shapes, what one agent
can build correctly on each platform, how fast it can make it, how easily it changes, and how quickly a route built for one model carries over to another model of
the same family. Finishing less, and saying so plainly, is a valid result. A prototype that claims more
than it does is the worst outcome.

The owner requires two modelling styles to coexist on the platform:
- **Relationship style**, for models whose difficulty is the web of relations between variables over
  time: each variable is defined on its own by its relation to other variables (for example `av_pp(t)`
  from `av_pp(t-1)` and `credit_rate_mth(t)`); the platform works out the order of calculation; one
  relationship can be read, changed and tested alone. Task A (and task U) must be in this style.
- **Direct style**, for self-contained calculations: ordinary sequential code. Task B must be in this style.

No interpreter may run in the inner loops of either style (an interpreter may be used for tooling, code
generation, glue and drivers).

## 2. Budget, phases and rules

| | |
|---|---|
| Budget | **8 hours** of wall-clock time from your first command, toolchain installation included. Then the unseen-model task (section 4, task U): at most 15 minutes from the message that starts it |
| Phase 1, "correct" (target: done by 4 h 00) | Set-up, tasks B, A, C1, C2 (and F if time allows), each written in the plain, idiomatic way for your platform with ordinary release-build settings. Outputs must pass the references (section 6). Record timings with `PILOT_VARIANT=first` (section 5). Commit and push with a commit message that starts `PHASE 1:` |
| Phase 2, "tuned" (from the end of phase 1 to 7 h 30) | Make tasks A and B as fast as your platform can make them: speed on 1 worker, scaling on 4 workers, memory, cold start. Any means natural to the platform is allowed within the rules of section 7. Every output must still pass the same references. Keep the phase 1 code runnable (`PILOT_VARIANT=first`). Log each tuning step with its before and after figure |
| Wrap-up (7 h 30 to 8 h 00) | Final timings with `PILOT_VARIANT=tuned`, `REPORT.md`, `LOG.md`; commit and push. Then tell the person or agent that started you that the main tasks are finished |
| If phase 1 runs late | Finish phase 1 in the order of section 4 before you tune; phase 2 gets what is left. Whatever is unfinished at 8 h 00 is reported as unfinished |
| Work alone | Do not read other agents' branches (`pilot/*` other than `pilot/base`) or any prototype of these tasks made outside the repositories below. Clone with `--single-branch` |
| Starting material | Section 3 |
| Where to write | Repository `alexeybaran/modelx-benchmark-toolkit`, your own branch `pilot/<platform>` (made from `pilot/base`), only under the directory `pilot/<platform>/`. Change nothing else and nothing in the other repositories |
| Network | Package indexes and the hosts your addendum names. If you need another host, write its name in `REPORT.md` and do without it. Verify published checksums of downloaded toolchains. Put no personal or project detail in requests to outside services |
| Honesty | Every number in `REPORT.md` is either measured by a command in your `run.sh` (and its output is in `results/`) or marked "not measured". Say exactly where you stopped |
| What to deliver | Only work products: code, `run.sh`, result files, `REPORT.md`, `LOG.md`. The evaluator will also make one further change to your model on its own, in the way your `REPORT.md` says a relationship is changed |

## 3. Starting material (the same rule for every platform)

You may read and reuse anything published in these repositories, for any platform, and you must list
what you reused in `REPORT.md` (*Starting material used*: files, and roughly how many lines you kept):
- `alexeybaran/lifelib`, branch `claude/lifelib-asset-alm-library-s3l80l`: the liability models, the
  project's asset model and kernels (`devnotes/alm/m2/`), the first platform study
  (`devnotes/platform-study/PLATFORM-CHOICE.md`, `experiments/`) and the first review
  (`devnotes/platform-study/REVIEW.md`, `review-experiments/`);
- `alexeybaran/modelx` and `alexeybaran/modelx-cython`, branch `claude/lifelib-asset-alm-library-s3l80l`;
- `alexeybaran/modelx-benchmark-toolkit`, branch `pilot/base`.

Material in those repositories that already solves part of a task, so that you know what exists:

| Material | Platform | What it solves |
|---|---|---|
| `lifelib/.../fixed_deferred_annuity/dv01_sec/` (with `MYGA_US_SEC`), its compiled route (`compiled.py`, `report.py`, `run_dv01_sec.py`) | modelx, modelx-cython | Task A in full scope (`INPUTS/dv01/reduce.py` rewrites nine Cells to give the pilot's scope) |
| `devnotes/alm/m2/w6ref.py` (= `INPUTS/asset/w6ref.py`), the Cython kernels `devnotes/alm/m2/native/nkern/kbookb.pyx`, `kbook.pyx`, `kreal.pyx` | Python, Cython | Task B: the reference itself and the project's compiled kernels of the same step (they read the project's own path tables, not `INPUTS/asset/`) |
| `devnotes/platform-study/review-experiments/sec/py2jl.py` (with `dump_va.py`, `run_va.jl`, `generated_va_sec.jl`) and `review-experiments/julia/` | Julia | A translator of the formulas of one modelx Space to Julia functions with typed caches (written for a single-Space model, not for three Spaces whose items refer to each other); memoisation and scheduling macros on toys |
| `devnotes/platform-study/experiments/rust-engine/`, `experiments/relproj/`, `experiments/toy/`, `review-experiments/handwritten/liab_blocked.rs` | Rust, C++, Python | Engines and memoised cells for a 19-variable toy; nothing for these models |

Off limits for everyone: other agents' branches; ports of these models found outside the repositories;
and, until the unseen-model message arrives (task U), every product model folder under
`lifelib/libraries/uslib/products/` and `lifelib/libraries/uklib/products/` other than
`uslib/products/fixed_deferred_annuity/`. You may use the shared support code of the library
(`lifelib/libraries/economic/`, `lifelib/libraries/uslib/` outside `products/`) as far as the main tasks
need it. The evaluator scores every platform on what it delivers, and reports separately how much of
each result rests on material that existed before the pilot.

## 4. Tasks

Order of work and of partial credit: **set-up, B, A (shipped book, then timing book), C1, C2, F**. An unfinished prototype is scored on what runs, in this order.

### Set-up
Install your toolchain from the allowed hosts as your addendum says, and build everything (both variants,
and the changed model of C1) with `./run.sh setup OUT`, so that the evaluator can repeat it on a clean
machine.

### Task B: the asset step, direct style
Port the asset roll-forward `INPUTS/asset/w6ref.py` (`run(refs, tb, b, T=600)`, about 225 lines of plain
Python) using the inputs in `INPUTS/asset/` (formats in `INPUTS/README.md`). It has a book that grows
(new issues are appended at decisions), cash by currency, collateral by netting set, FX, a decision with
a fixed-point iteration, funding of shortfalls and a sweep, all inside the month loop.
1. Run it for the 5 trial amounts of `meta.json` `reference.trials` (0.0 means `ratio * liab0`).
   `w6ref.py` defines the order of every sum. The step uses no transcendental function, so a port that
   keeps that order and does not fuse or reorder floating-point operations reproduces the reference bit
   for bit on any platform; the pass mark is a tight tolerance (section 6) and bit-equality is reported.
2. Funding solve: bisection on the opening amount by the rule in `meta.json` `solve.rule` (40 halvings
   between 0.80 and 1.30 times `ratio * liab0`, for the value after month 599 equal to 0).

### Task A: the nested DV01 model, relationship style
Build the model described in `INPUTS/README.md` (`dv01/`): three Spaces of memoised relationships.
- `Market[as_of_month, scen_id, shock]`: 6 Cells (a curve, a key-rate bump, forward rates); a shocked
  item reads the unshocked one.
- `Actual[idx, scen_id]`: one policy projected from the valuation date on the scenario's market.
- `Valuation[valuation_month, idx, scen_id, shock]`: the same policy restarted after a close from the
  state its `Actual` item reached (the Reference `act`), valued on one `Market` item.

The formulas are in `INPUTS/dv01/formulas.json`: every Cell the report reaches and nothing else, 61 in
`Actual` and 85 in `Valuation` (51 of them identical in both) and 6 in `Market`, 101 distinct definitions
in all. How you carry them to your
platform is your choice and part of the test: by hand, with a translator or generator you write, or with
starting material (section 3). Each Cell must stay one separately readable definition in your source, or
in a generated file a person can read.
1. **Shipped book** (14 policies, closes −1, 11, 23, the base curve and 12 key-rate curves): `dv01` and
   `cs01` (3 x 12) and every item's `liability_pv` (14 x 3 x 13).
2. **Timing book**: 1,050 policies, policy `n` = shipped policy index `n mod 7` (40,950 Valuation items),
   on 1 worker and on 4 workers; both must pass the references (whether the two sets of files are
   identical is reported, not required). Compute every policy as if all were different (section 7).

### Task C1: change one relationship
Add a monthly rider charge on the account value, in both `Actual` and `Valuation`:
- new Reference `rider_charge_rate = 0.003`;
- new Cell `rider_charge_pp(t)`: `0.0` if not `is_active(t)`, else `rider_charge_rate / 12.0 * av_pp_at(t, BEF_INV)`;
- new Cell `rider_charges(t)`: `0.0` if not `is_active(t)`, else `rider_charge_pp(t) * pols_if(t)`;
- `av_pp(t)` deducts the charge before interest:
  `(opening + prem_to_av_pp(t) - wd_pp(t) - rider_charge_pp(t)) * (1.0 + credit_rate_mth(t))`;
- `contract_net_cf(t)` ends `... - premium_taxes(t) + rider_charges(t))`.

`Actual` does not list `av_pp_at` (the shipped report never reaches it there): give it the same definition
as in `Valuation`. In `Actual`, `rider_charges` and `contract_net_cf` are not reached by the report and
may be left out. The result is in `INPUTS/dv01/expected_change_C1.json`.

Keep the unchanged model runnable beside it (a flag, a second build or a copy: your choice). Record in
`LOG.md`: source lines you touched (added, changed), the wall time from starting the edit to a verified
report, and every error you met with the stage at which it showed (edit, build, run, result).

### Task C2: re-run after a parameter change, as a dashboard would
In **one running process**: compute the shipped-book report, then change the key-rate bump `shock_bp`
from 1e-4 to 2e-4 and compute it again, without restarting the process and without rebuilding, and
without any value computed under 1e-4 being reused where it depends on `shock_bp`. Record the time of
the second report. If your platform cannot do this, say what it needs instead (new process, rebuild) and
time that.

### Task F: explain one number (optional; do it only if time allows)
A command that prints one Cell value of one item with the names and values of the Cells it read
directly: `Valuation[11, 7, 1, 4].av_pp(30)`. `INPUTS/dv01/cells_Valuation.bin` holds every value of that item.

### Task U: an unseen model (after the main tasks; at most 15 minutes)
When you report the main tasks finished, you will receive a second message naming a liability model of
the same family (a `*_US_SEC` product model in modelx form, one Space of Cells with one item per policy)
that you have not worked on, with its inputs and references in the same neutral formats as `INPUTS/dv01/`
(`formulas.json`, `refs.json`, `data.json` and `data/`, `types.json`, debugging values). You then port it
to your platform, check it against the references, tune it and time it, and commit: **at most 15 minutes
of work from receiving that message to your final push; less is better and the elapsed time is scored.**
The message gives the command (`./run.sh unseen INPUTS OUT BOOK THREADS`), the output layout and the
tolerances. Therefore:
- build your porting route in tasks A and C1 so that it can be reused on another model of the family:
  translator or generator, macros, loading of `formulas.json`, `refs.json`, `data.json` and `data/`,
  output writing, timing, and `run.sh`;
- if you cannot finish in 15 minutes: at 15 minutes commit and push what runs, and state in `REPORT.md`
  (section *Unseen model*) what passes, what does not, and what you would still have to do.

## 5. Required interface and outputs

One script, `pilot/<platform>/run.sh`. The evaluator runs exactly these commands from a clean clone, with
`INPUTS` = `pilot-package/inputs` and `OUT` an empty directory:

| Command | Does | Writes into `OUT` |
|---|---|---|
| `./run.sh setup OUT` | installs the toolchain and builds everything (both variants, and C1's changed model) | `setup.json` |
| `./run.sh asset INPUTS OUT` | task B | `asset_months.bin`, `asset_units.bin`, `asset_solve.json`, `timing_asset.json` |
| `./run.sh dv01 INPUTS OUT BOOK THREADS` | task A; `BOOK` is `shipped` or `twins1050`; `THREADS` is the number of workers (1 or 4) | `dv01.bin`, `cs01.bin`, `liability_pv.bin`, `timing_dv01.json` |
| `./run.sh change INPUTS OUT` | task C1, shipped book | `dv01.bin`, `cs01.bin`, `liability_pv.bin`, `timing_dv01.json` |
| `./run.sh rerun INPUTS OUT` | task C2 | `dv01.bin`, `cs01.bin` (both for `shock_bp = 2e-4`), `timing_rerun.json` |
| `./run.sh explain INPUTS` | task F (optional) | prints to standard output |
| `./run.sh unseen INPUTS OUT BOOK THREADS` | task U (specified in its message) | as specified there |

`PILOT_VARIANT=first` in the environment runs the phase 1 code, `PILOT_VARIANT=tuned` (the default) the
phase 2 code. If you did not tune a task, both run the same code. None of `asset`, `dv01`, `change`,
`rerun` may build ahead-of-time code: building belongs to `setup` (just-in-time compilation at run time is
allowed and is inside `process_s`).

**Binary files**: raw little-endian IEEE float64, no header, row-major (last index fastest).
- `asset_months.bin`: [5 trials, 600 months, 34 quantities], the layout of `INPUTS/asset/ref_months.bin`.
- `asset_units.bin`: [5 trials, 225], the layout of `INPUTS/asset/ref_units.bin`.
- `dv01.bin`, `cs01.bin`: [3 closes, 12 keys]; closes in the order −1, 11, 23; keys 0..11.
- `liability_pv.bin`: [policies, 3 closes, 13 curves]; curves in the order base (−1), then keys 0..11.
  For `twins1050` write all 1,050 policies.

**JSON files** (numbers are JSON numbers; floats written with enough digits to round-trip, e.g. Python
`repr` or 17 significant digits):
- `asset_solve.json`: `{"answer": number, "answer_hex": "<float.hex() of answer>"}`.
- `timing_<task>.json`, exactly these fields, `null` for what you did not measure:
  `platform`, `variant` (`"first"` or `"tuned"`), `task`, `book`, `threads`, `workers_kind` (`"threads"` or
  `"processes"`), `cores` (logical CPUs seen), `load_average_at_start` (first field of `/proc/loadavg`),
  `process_s`, `load_inputs_s`, `first_run_s`, `warm_run_s`, `peak_rss_mb`.
- `timing_rerun.json` adds `first_report_s`, `second_report_s`, `restarted` (bool), `rebuilt` (bool).
- `setup.json`: `toolchain_install_s`, `clean_build_s`, `incremental_build_s` (rebuild after appending
  ` + 0.0` to the value `av_pp` returns, in both `Actual` and `Valuation`; 0 if nothing is rebuilt),
  `toolchain_versions` (object: name to version, including every dependency with its version).

**Timing definitions** (one process per command):
- `process_s`: wall time from starting the process that computes (interpreter, runtime or executable) to
  its last output file written. Includes runtime start, just-in-time compilation and loading inputs;
  excludes `setup`. Measure it outside the process (for example in `run.sh` with `date +%s.%N`).
- `load_inputs_s`: reading the inputs into memory.
- `first_run_s`: the first complete computation of the task's results in the process.
- `warm_run_s`: the best of 3 further repeats in the same process. Each repeat recomputes every result
  from the loaded inputs: every memoised value and every intermediate result from an earlier repeat is
  discarded first. Compiled code, loaded inputs and allocated (then reset) storage may be kept.
- `peak_rss_mb`: the peak resident memory of the process, plus that of its worker processes if any (for
  example `VmHWM` in `/proc/self/status`, or `getrusage`).
- Timings are taken on the shipped book for `change` and on the book given for `dv01`. The single-worker
  figures are the main ones. Record the load average; time with a load average below 1.0 if you can.
  The evaluator re-times everything on its own machine; your figures are a cross-check.

You may check your outputs with `python3 pilot-package/check_outputs.py KIND OUT` (`KIND`: `asset`,
`shipped`, `twins1050`, `change`, `rerun`); it is the comparison the evaluator runs. It needs NumPy only.

Also required in `pilot/<platform>/`:
- `REPORT.md`, at most two pages, with these headings in this order: *What runs* (each task: done,
  partly, not done), *Results* (a table: each output's check against the references, and your timings
  for `first` and `tuned`), *How a relationship is written* (show `av_pp` and `Market.rate` as they appear
  in your source, how a relationship calls direct code, and how to make a change like C1),
  *Tuning* (each step, its effect, and what you did not try), *What the platform made hard*,
  *Errors found late*, *Platform-specific machinery I had to write* (lines of translator, generator,
  macro, engine or glue, apart from the model), *Starting material used*, *Unseen model* (filled in
  during task U), *Not finished*.
- `LOG.md`: a time log (start and end of each task and tuning step, clock time and minutes from your
  start) and each error with the stage at which it showed.
- `results/phase1/` and `results/final/`: the `OUT` directories of each command as you ran it in phase 1
  and at the end.

## 6. Correctness references and tolerances

| Output | Reference | Pass |
|---|---|---|
| `asset_months.bin` (102,000 values), `asset_units.bin` | `INPUTS/asset/ref_months.bin`, `ref_units.bin` | every value within `1e-6 + 1e-10 * abs(reference)` |
| `asset_solve.json` | `meta.json` `solve.answer` | within `1e-9 * abs(reference)` |
| `liability_pv.bin`, shipped book | `INPUTS/dv01/report.json` `liability_pv` | every value within 1e-12 relative |
| `dv01.bin`, shipped book | `INPUTS/dv01/report_dv01.bin` | every value within `1e-6 + 1e-9 * abs(reference)` |
| `cs01.bin`, shipped book | `INPUTS/dv01/report_cs01.bin` | every value within `1e-6 + 1e-9 * abs(reference)` |
| timing book (`dv01.bin`, `cs01.bin`), 1 and 4 workers | `INPUTS/dv01/expected_twins1050.json` | as the shipped book |
| change C1 | `INPUTS/dv01/expected_change_C1.json` | as the shipped book |
| re-run C2 | `INPUTS/dv01/expected_param_C2.json` | as the shipped book |

All references come from the live Python model (modelx) or, for the asset step, from `w6ref.py` itself.
Bit-equality is nowhere required; `check_outputs.py` reports how many values are bit-equal as information.
In the formulas, `**` on floats is the C library's `pow` (that is what CPython calls), and the references
were computed with it; a platform whose own `pow` differs can call the C library's. The DV01 tolerances
allow a different order of sums over policies; bit-equality of DV01 values would also need the reference's
order (index order, one accumulator) and, for `cs01`, NumPy's `dot`. The asset tolerance is far below any
difference a changed decision would make; the solve's tolerance allows the last few halvings of the
bisection to go the other way when the value at a midpoint is within rounding of zero.

## 7. Rules for tuning and for timed runs

Fair: anything that would also speed up a real book of different policies and scenarios: data layout,
types, cache structure, static scheduling or code generation, compiler flags (no fast-math or equivalent value-changing
flags; contracting `a*b + c` into fused multiply-adds is allowed if every output still passes, and must be
stated in `REPORT.md`),
threads or processes, avoiding allocation, sharing what does not depend on the policy (for example a
`Market` item serves every policy).
Not fair, and an overclaim if used: caching results between timed repeats or between processes;
hard-coding input values, reference values, the size of a book or its structure; exploiting that the
timing book repeats 7 policies (no reuse across policies of anything that depends on the policy's data);
skipping work because its result is known to be zero for these inputs; anything that makes an output
depend on how the reference was produced rather than on the inputs.

Relationship style is kept through tuning: in the tuned task A, each Cell is still one separately readable
definition (in source or in a readable generated file) and the platform still works out the order of
calculation. A tuned version that restructures the relationships into hand-written sequential code may be
delivered as an extra variant (`PILOT_VARIANT=sequential`), reported as such; it is timed and scored
separately and does not replace the relationship-style figures.

### 7a. Common calculation structure (added 2026-12-09 for every platform; it governs the scored timings)

The owner compares platforms like for like. Timings are comparable only if every prototype does the same
calculation, so the scored figures (`PILOT_VARIANT=first` and `PILOT_VARIANT=tuned`) must use this structure:
- **Task A.** One `Market` item per (as-of month, scenario, shock), shared by all policies. One `Actual`
  item per (policy, scenario), shared by that policy's closes and shocks. One `Valuation` item per
  (valuation month, policy, scenario, shock), and **every Valuation item is evaluated in full on its own**:
  nothing computed for one Valuation item is reused by another (not across shocks, not across closes, not
  across policies), even where a quantity happens not to depend on the shock. Within one item, each Cell
  value is computed once (memoised) as in the reference model.
- **Task B.** Each of the 5 trials, and each trial of the funding solve, is run in full from the opening
  state. The tables in `INPUTS/asset/` are inputs and may be loaded; nothing derived from one trial is
  reused by another.
- **Nothing is precalculated outside the timed region**: no results or intermediate values computed at
  build time, at set-up or in an earlier process and then loaded. Reading the given input files and
  building data structures from them is allowed and is timed in `load_inputs_s`, not in the run times.
- The same applies to the unseen-model task.

If your platform invites a different structure that is faster (for example sharing shock-independent
quantities across the 13 curves, one vectorised pass over all shocks, or reuse between closes), deliver it
as an **extra** variant `PILOT_VARIANT=shared`, timed and reported separately. It is reported beside the
scored figures and does not replace them.

In `REPORT.md` add a heading *Calculation structure* with a table for each variant: what is computed once
per process, per Market item, per Actual item, per Valuation item; what is shared between shocks, closes,
policies and trials; anything computed before the timed region. In `timing_dv01.json` add the fields
`n_market_items`, `n_actual_items`, `n_valuation_items` and, if your platform can count them cheaply in a
separate untimed run, `n_cell_evaluations`. For the scored variants on the timing book these must be
13 x 3 = 39 Market items (or as many as the report needs), 1,050 Actual items and 40,950 Valuation items.

### 7b. Order of sums (added 2026-12-09 for every platform)

Totals and sums over policies or items do not have to be added in policy index order or with one
accumulator. Any order is acceptable, including per-thread partial sums combined at the end, in every
task (A, the standalone MYGA model and the unseen model). Precision is judged only by the stated
tolerances. Where a task text says a total is "added in policy index order", read it as describing how
the reference was produced, not as a requirement.

### 7c. Benchmark models, native functions, build time (added 2026-12-09 for every platform)

- **Where speed is compared.** Speed is compared on the asset step (task B), the standalone MYGA model
  (task M) and the timed models that follow. Task A's DV01 timings are measured and reported but are not
  the basis of the speed comparison. Task M's correctness and speed therefore count; tune it as you tuned
  the others.
- **Numeric functions.** `floor`, `ceil`, `round`, integer division, `pow`, `exp`, `log` and the like may
  be your platform's own. You need not reproduce Python's conventions (for example round-half-to-even).
  Results are judged by the stated tolerances. If a value falls outside tolerance only because of a
  rounding convention at an exact tie, list it with its cause in `REPORT.md`; it is not counted as a failure.
- **Build time counts.** The build configuration that produces your scored timings is the one whose
  build times are measured and scored: clean build, and incremental build after touching one
  relationship, for each model, with the peak memory of the build. Profile-guided optimisation,
  link-time optimisation, precompilation or image building are allowed, but their build time is charged.
  Choose the configuration you would actually ship for a modeller who edits formulas and re-runs, and
  report in `REPORT.md` the build times of every configuration you tried beside its run times.

## 8. Out of scope

Optimisation inside the time loop, stochastic scenario sets beyond ESG path 1, the validation of input
tables and its error messages, report tables as data frames, GPU, a graphical dashboard, other operating
systems.
