# Task V message (coordinator only until it is sent)

**Coordinator:** send the text between the two lines below to each agent, unchanged, when it has pushed its
task U work (at the latest when its 15 minutes of task U have run out; the agent may still be writing its
*Unseen model* report section, which it finishes within its 10 minutes as task U allows), and at the same
moment publish `round2/va-inputs/` (all of it; `check_va.py` is already inside, and `round2/va/check_va.py`
is the same file) to the agent as `pilot-package/va-inputs/`. Note the time of sending. Send it to every
agent in the same way, at the same point of its run. Agents that finished task U before this message existed
receive it now, as soon as it can be sent; note for each agent how long it waited.

Before sending, the evaluator has checked: the inputs alone reproduce every reference value bit for bit
with an independent plain-Python engine (338,100 of 338,100 results, 14,700 of 14,700 timing-book totals,
71,605 of 71,605 debugging values), and `check_va.py` passes on the references and fails on a perturbed
value (`VA-TASK-NOTES.md`).

---

## Task V: the variable annuity model (15 minutes from this message to your final push)

The model is **`VA_US_SEC`**, an individual deferred variable annuity with a guaranteed lifetime withdrawal
benefit (GLWB) and a guaranteed minimum death benefit (GMDB), projected from a valuation date:
`lifelib/libraries/uslib/products/variable_annuity/VA_US_SEC/` in the `lifelib` repository. From now on you
may open the product folder `lifelib/libraries/uslib/products/variable_annuity/` (`VA_US_SEC/Projection/__init__.py`
holds the formulas with their documentation; beside it `model-sec.md`, `product-spec.md`,
`technical-notes.md`, `spec_sec.py`, `sample_sec.py`, `run_sec.py` and the tables). The other product folders
stay off limits.

**Structure.** The model has two Spaces: `Data` (no parameters; it reads the tables once) and `Projection`,
with one item per policy: `Projection[idx]`, `idx` = the policy's index. In the inputs, `Data` is replaced by
the files of `data/`; the formulas read it through their `data` Reference, as `data.NAME()` or, for three
Data References (`read_last_mth`, `read_last_sub_id`, `read_last_age`), as `data.NAME` without a call
(`data.json` field `access`). There is no `Market` or `Actual` Space, no nesting, no reference to another
item, and no item key but `idx`. There are no stochastic inputs and no loop over scenarios: each policy reads
one deterministic row of the scenario tables, chosen by its `return_scenario_number` and
`rate_scenario_number` (`return_array` [18 rows, 10 subaccount ids, 1142 months], `vix_sq_array` and
`cmt10_array` [18, 1142]). The fund dimension is inside the item: each policy holds the subaccounts of its
fund set (the shipped policies hold subaccounts 1 and 2), Cells such as `sa_pp(t, i)`,
`sa_pp_at(t, i, timing)`, `unit_growth(t, i)` are keyed by a subaccount id `i`, and `av_pp(t)`,
`av_pp_at(t, timing)` and others sum over the held subaccounts in a `for` loop inside the Cell. Other Cell
keys are int: timing stages, claim kinds, a scenario column (`scenario_rate(t, name)`), contract quarter,
policy month, completed years, attained age.

Its inputs and references are in `pilot-package/va-inputs/` (call it `VINPUTS`), in the same neutral formats
as `pilot-package/unseen-inputs/`; its `README.md` describes every file. As in task M, `results.json` `calls`
gives the Cell and the arguments after `t` of each quantity (`claims_death` is `claims(t, DEATH)`;
`sa_pp_1` is `sa_pp(t, 1)`, an int literal).

**What to build.** Port the model with your route from tasks A, C1, M and U, keeping the relationship style
(each Cell one readable definition). Then add to `run.sh`:

`./run.sh va VINPUTS OUT BOOK THREADS`, with BOOK one of:
- `shipped`: the 23 shipped policies (`idx` = 0..22). Write `OUT/va_results.bin`: float64, row-major
  [23 policies, 20 quantities, 735 months], the 20 quantities in the order of `VINPUTS/results.json`
  `quantities`, each evaluated at `t` = 0 .. `proj_len() - 1` of its policy and **0.0 for every later month**
  (735 is the longest `proj_len()`).
- `timing6647`: 6,647 policies, policy `n` = shipped policy `n mod 23`. Write `OUT/va_totals.bin`: float64,
  row-major [20 quantities, 735 months], the sum over the 6,647 policies of the same values, each
  (quantity, month) total added in any order (brief section 7b; the reference was added in policy index
  order, and precision is judged by the tolerance only).

Rules (brief sections 7, 7a and 7b): the common calculation structure: every policy of the timing book is
one `Projection` item computed in full on its own, as if all policies were different (no sharing of results
between policies); within an item each Cell value is computed once; nothing is precalculated or loaded apart
from the inputs in `VINPUTS` (reading them and building data structures from them is timed in
`load_inputs_s`). Any order of sums is accepted.

Also write `OUT/timing_va.json` with the fields of `timing_dv01.json` (section 5 of the brief; `task` =
`"va"`). On `timing6647` with THREADS = 1 and 4 both must pass.

**Check:** `python3 pilot-package/va-inputs/check_va.py shipped|timing OUT VINPUTS`. Every value must be
within `1e-6 + 1e-10 * abs(reference)`; bit-equal values are counted as information.

**Step timings (required).** Also write `OUT/timing_va_steps.json`, measured by your `run.sh` or build
scripts (machine time, in seconds; `null` for a step your platform does not have), and commit the file under
`results/va/`:
- `translate_s`: generating your platform's source for this model from `formulas.json` (translator, code
  generator, macro expansion done ahead of the compiler);
- `clean_build_s`: compiling or building the model from nothing, release settings, with the compiler and
  flags used (`build_command`, `compiler`, `flags` as strings);
- `incremental_build_s`: rebuilding after touching one relationship of this model;
- `first_use_compile_s`: any compilation that happens at run time on first use (just-in-time compilation,
  precompilation, loading a compiled image), separated from the calculation if you can;
- `load_inputs_s`, `first_run_s`, `warm_run_s` and `process_s` for the shipped book and for the timing book on
  1 and 4 workers (as in `timing_va.json`);
- `check_s`: running `check_va.py`;
- `binary_size_mb` and `generated_source_lines`;
- memory: `peak_rss_mb` of the run for the shipped book and for the timing book on 1 and on 4 workers (for
  worker processes, the sum over processes, and say so), `peak_rss_build_mb` of the compiler or build,
  `rss_after_load_mb` (after inputs are loaded, before any calculation), and `bytes_per_policy` = (peak of
  the timing book on 1 worker − `rss_after_load_mb`) / policies;
- CPU: `cpu_user_s` and `cpu_sys_s` of the timing-book run on 1 and on 4 workers, and `workers_kind`
  (`threads` or `processes`);
- `n_projection_items` and, if cheap in a separate untimed run, `n_cell_evaluations`; from them
  `ns_per_cell_evaluation` for the warm timing-book run on 1 worker;
- `allocations` during the warm timing-book run if your platform reports them cheaply (count and bytes);
- `disk_mb` of everything a run needs on disk (toolchain runtime excluded and stated separately).

**Time.** You have 15 minutes from receiving this message to your final push of the task V work. Speed
matters: less elapsed time scores better, and the timing book is timed by the evaluator. Use the release
build you would ship (`PILOT_VARIANT` does not apply; one variant). At 15 minutes commit and push what runs,
even if it fails, and stop. Commit with a message that starts `TASK V:`.

**Report.** Add a section *VA model* to `REPORT.md`, after *Unseen model* (you may push this text up to 10
minutes after the 15, without code changes): the time you received the message and the time of your last
push; what passes (`shipped`, `timing6647` on 1 and 4 workers); what you did by hand, Cell by Cell (hand
edits to generated code, changes to your translator or route); what you would still have to do; and the
wall-clock minutes of your 15 spent on each of: reading the model and inputs; changes to your translator or
route; hand edits; builds (count them); debugging failures; tuning; writing outputs and the report.

---

## For the coordinator: what the model asks of a port (not sent)

Details, the mechanical scan and per-platform estimates: `VA-TASK-NOTES.md`. In short, beyond the DV01
subset, MYGA and ULSG, the 196 kept Cells newly use:
- a **subaccount dimension inside the item**: Cells keyed by a subaccount id `i` (`sa_pp(t, i)`,
  `unit_growth(t, i)`, `inv_return_mth(t, i)`, `alloc(i)`, `fund_expense_rate(i)`, `sa_pp_init(i)`), the first
  three-argument Cell `sa_pp_at(t, i, timing)`, `subaccount_id(j)`, and **`for` loops in 7 Cells** (the
  DV01 subset had one, MYGA and ULSG none): five sum over subaccounts in `for j in range(subaccount_count())`
  calling Cells at a computed argument (`sa_pp(t, subaccount_id(j))`), `is_wd_year` loops over months with
  bounds from Cells (`range(max(t_entry(), first), min(first + 12, proj_len()))`), `stepup_base_pp` over
  `range(1, 4)`;
- a **three-index data table** `return_array()[s, i, t]` and the bare Data References `data.read_last_mth`,
  `data.read_last_sub_id`, `data.read_last_age` (no call);
- Cells keyed by policy month `m`, age `x`, position `j`, id `i` (not `t`); quarter-keyed recursion
  `phi_glwb_vix(k)` → `phi_glwb_vix(k - 1)`;
- float idioms in `rollup_rate`: `v != v` (NaN test), `v - v != 0.0` (infinity test), `v // 1.0` (float floor
  division) and `raise OverflowError(...)`; `raise float.__pow__(base, n)` in `inflation_factor` (a raise whose
  expression itself raises; never reached on the shipped data); a bare `pass` branch in `rb_pp`.
- Deep cold recursion: a cold call of a late month recurses about 2,000 Cells deep (`sample_sec.py` measures
  2,092 frames in the compiled export); ports that evaluate months in ascending order stay shallow.
Not kept: the reports `result_*`, `check_*`, the text label accessors and `model_point`, and 3 float-keyed
engine Cells the shipped run never calls (`lapse_itm_mult`, `fee_rate_vix_raw`, `fee_rate_vix_clip`).

The incumbent needs only a compile of the model (the repository's `tools/build_sec_cy.py` builds
`VA_US_SEC` with `spec_sec.py`/`sample_sec.py` in about five minutes, per `run_sec.py`); the other platforms
need their route to work on a new model. That head start is the incumbent's real advantage in use and is
scored as it is (SELECTION-CRITERIA.md, C8). The test file `lifelib/libraries/uslib/tests/test_variable_annuity_us_sec.py`
lies outside the product folder: the text above does not open it; decide before sending whether it may be read.
