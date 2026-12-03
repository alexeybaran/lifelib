# FW-1: rebase plan for milestone 1 (one integrated branch, one command)

Prepared against `origin/claude/alm-core1-s3l80l` 60ccda7, before the merged core head. The
orchestrator's milestone-1 brief (2026-12-03): rebase onto the merged core head; use the
core's `compile_model` / `bind` (one compiled model shared with the core, no separate Bermuda
compile); run the nine-path W1 solve once with the LP (the default) and once with the rule, on
4 workers; deliver `frameworks/bermuda/rerun.sh` that does exactly that, and the table (BEL per
path, trials, wall time, s / trial). No new features.

## 1. Where FW-1 stands against 60ccda7

| Needed by FW-1 | At 60ccda7 | Consequence |
|---|---|---|
| A trial Space in the compiled model (`Path.Trial[b, k]`, derived from `Run` with its own `run_spec`) | `build.derive_run` exists, but the core's build and its compile sample have no derived Space; `bind` sets data References only, so it cannot add a Space or Cells | FW-1 **cannot run on the core's one compiled model** as it is built today (see §2) |
| FW-1's Path Cells `sba_*` and References (`fwm`, `fws`, `sba_configs`, ...) | not in the core model (they are added by `frameworks.bermuda.model.extend`) | move them out of modelx into plain Python on the framework side (§3) |
| D&D cost rising with years held, and initial assets counted from the run's start (`f66e82b`: schedule by holding period, 'run' clock) | `HaircutRule(max_months_held)`, and a package's rate is the largest matching rule: a rate that grows with years held cannot be expressed. `helpers.months_held` gives packages held before the run 10^6 months | the Bermuda D&D cannot be applied correctly (§2, item 2) |
| A decision on an empty book (`7764c24`) | not in 60ccda7 (the orchestrator: in the merged head, or a replacement) | needed: a trial below its answer sells out |
| The shared candidate pool (`Path.pool_struck(dm, key)`, S3) | in 60ccda7 | ad hoc == predefined, and both are shared; F3's refusal of 'predefined' can be lifted on rebase (not a new feature: the same results) |
| `compile_model(ranges_T=)`, `bind`, `load_bound`; `export.load(dir, 'core_model_cy')` binds the dir's export into `compiled_dir()` | in 60ccda7 | FW-1's local `compile.py` copy is dropped |
| Funding sales between decisions traced (`Run.books`, `vals`, `sale_haircuts`) | the core sample has funding sales (its run list: "held with no buffer (funding sales)") | to be checked on the Trial Space in the core's coverage |

## 2. What the core must add so that FW-1 runs on the one compiled model (asked of CORE-1)

1. **A generic trial Space in every core build**, traced by the core's sample, for example
   `Path.Trial[b, k]` derived from `Run` with
   `run_spec() = Runs.trial_spec(P, b, k)` and `trial_id() = (b, k)`. `Runs.trial_spec` is a
   function Reference (data for `bind`, so a framework's export carries its own). The core's
   default opens `Runs.specs[k]` scaled to b. The core sample makes a few Trial items: a
   feasible trial; a trial that sells the book out (decisions on an empty book); and a trial
   opening short of cash, so that the funding rule sells between decisions with assets left
   (FW-1's funding twin: the trace book plus opening cash −1.5 b). It keeps one item per
   strategy kind used, so that the coverage check sees `merged`, `books`, `vals` and
   `sale_haircuts`. With that, FW-1 (and PREM-1, `Pricing[p, k]`) need no Space of their own.
   The alternative, a framework hook in `compile_model` that adds the framework's Spaces and
   sample, is a second compiled model per framework, which the brief rules out.
2. **D&D by years held, with a 'run' clock**. Either `f66e82b`'s two pieces (a rate schedule
   by holding period in `HaircutRule`; `Haircuts(clock='run')`, under which packages held
   before the run count from the run's start), or an equivalent per-package rate input that
   sees the month and the run's start (for example, `Run.haircut_rates` given a
   framework-supplied function of (book, on, months held, months since the run's start)).
   Without one of them the Bermuda D&D is wrong: the BMA cumulative cost of year k is
   1 − (1 − c_k)^k, rising with k.
3. The empty-book decision (`7764c24` or its replacement).

**Probe (FW-1's framework commits cherry-picked onto 60ccda7 in a scratch worktree, pure-Python
almcore):** the cherry-picks apply without conflict. The framework tests then fail exactly on
items 2 and 3 above: `HaircutRule.__init__() got an unexpected keyword argument
'period_months'` (the D&D schedule), and `NoneReturnedError: ...Trial[...].Decision[47].held()`
(an empty book at a decision, in FW-1 and PREM-1 trials). Results: solver 21 of 24 before the
first failure (with -x); model and pricing 6 passed, 4 failed, 4 errors.

## 3. FW-1 changes on rebase (framework only)

* **The `sba_*` Path Cells become Python** (`frameworks/bermuda/run.py`): `trial(P, b, k)` makes
  `P.Trial[b, k]`, summarises it (`model.summarise`, unchanged) and deletes the item;
  `solve_path(P, k)` calls `solve.funding_solve` on it; the process pool (already FW-1's own)
  loads the bound compiled model per worker (`export.load(W1EXP, 'core_model_cy')`) and solves
  whole paths. `Path.set_collect` is no longer redeclared, and `m._mx_collect_workers` is no
  longer set (two reach-ins gone).
* **Trial opening**: `Runs.trial_spec = frameworks.bermuda.model.trial_spec_fn`, with the
  configurations as data (`Runs.trial_inputs`, or inside the function's closure as a bound
  data Reference: whichever the core's item 1 provides).
* **D&D**: `assumptions.dd_haircuts` rewritten to the core's item 2; the check of the schedule
  against the core's rates is a test (BBB year 2: 0.62%; initial assets by projection year).
* **compile.py** dropped (the core compiles); `bench/bind_check.py` kept (bound == exported on
  five W1 trials).
* **PREM-1**: the same changes (Pricing trials on the core's Trial Space); its live tests are
  kept. It is not part of milestone 1's command.
* Not changed: `solve.py` (F2 included), `assumptions.py` apart from D&D, the summary and the
  predicate, `bel_table`.

## 4. Rebase mechanics

The branch holds core commits that the merged head takes or replaces: `f66e82b` (D&D
schedule), `7764c24` (empty book), `43a0a92` (INTERFACES), `4d9c8d8` and `ec02c19` with their
revert `ac22238`, and `ba5c2e1` (runlib). The integration branch is therefore built by
cherry-picking the **framework-only** commits onto the merged core head, not by rebasing the
whole branch: 24eab882 2bc70d75 326c88ed ef13a3de 91fdd4c3 6df05a93 ab983f81 627ed12b 949c753f
84b14742 fb26d3f4 ec521742 6e2819a3 bf1cca47. These touch only `devnotes/alm/core/frameworks/`:
84b14742 also touches nothing outside it, and the runlib part is its own commit, ba5c2e1. The
§3 changes then follow as one commit. Pushed to `claude/alm-fw1-s3l80l`, either by a merge of
the merged head into the branch (no force push) or to a new branch the orchestrator names.

## 5. The milestone command (`rerun.sh`, draft `rerun_m1.sh`)

1. The core's one compiled model: `$ALM_COMPILED` (built by the core's own command, never by
   FW-1).
2. The W1-SBA inputs exported (`bench/w1_fw1.py build`, 12 s), named by the hash of their
   sources.
3. Bound == exported on five W1 trials (`bench/bind_check.py`, ~4 min).
4. Nine paths, exact (key 0), 4 pinned worker processes; then rule (key 1), the same.
5. The table: per path the required assets (BEL in bold), status and trials; per strategy the
   BEL, the binding path, trials, wall time on 4 workers and seconds per trial
   (`bench/report.py nine`, and the per-strategy line).

Expected on 60ccda7's speed-ups (S1–S3: receipts 3.06 → 0.41 s a trial, unit tables per cohort,
the pool once per path): a W1 trial of ~4–6 s instead of 9–11 s, the nine paths on 4 workers in
~1.5–2 min a strategy. To be measured, not assumed.
