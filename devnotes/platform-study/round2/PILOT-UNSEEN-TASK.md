# Task U message (coordinator only until it is sent)

**Coordinator:** send the text between the two lines below to each agent, unchanged, when it reports its
main tasks and task M finished (or its 45-minute task M allowance has run out), and at the same moment publish `round2/unseen-inputs/` (all of it, with
`round2/unseen/check_unseen.py` copied into it) to the agent as `pilot-package/unseen-inputs/`. Note the
time of sending. Send it to every agent in the same way, at the same point of its run. Do not send it to
an agent that has not finished its main tasks by 8 h 00: send it then.

Before launch, the evaluator has checked: the inputs alone reproduce every reference value bit for bit
with an independent plain-Python engine (102,195 of 102,195 results, 74,712 of 74,712 debugging values),
and `check_unseen.py` passes on the references and fails on a perturbed value.

---

## Task U: the unseen model (15 minutes from this message to your final push)

The model is **`ULSG_US_SEC`**, a universal life policy with a secondary guarantee:
`lifelib/libraries/uslib/products/guaranteed_ul/ULSG_US_SEC/` in the `lifelib` repository. From now on you
may open that folder (its `Projection/__init__.py` holds the formulas with their documentation) and
the files beside it in `guaranteed_ul/` (`model-sec.md`, `product-spec.md`, `technical-notes.md`, ...). The
other product folders stay off limits.

It is one Space, `Projection`, with one item per policy: `Projection[idx]`, `idx` = the policy's index.
Its inputs and references are in `pilot-package/unseen-inputs/` (call it `UINPUTS`), in the same neutral
formats as `INPUTS/dv01/`; its `README.md` describes every file. There is no `Market` or `Actual` Space,
no nesting, and no reference to another item.

**What to build.** Port the model with your route from tasks A and C1, keeping the relationship style
(each Cell one readable definition). Then add to `run.sh`:

`./run.sh unseen UINPUTS OUT BOOK THREADS`, with BOOK one of:
- `shipped`: the 9 shipped policies (`idx` = 0..8). Write `OUT/unseen_results.bin`: float64, row-major
  [9 policies, 15 quantities, 757 months], the 15 quantities in the order of `UINPUTS/results.json`
  `quantities`, each Cell evaluated at `t` = 0 .. `proj_len() - 1` of its policy and **0.0 for every later
  month** (757 is the longest `proj_len()`).
- `timing9000`: 9,000 policies, policy `n` = shipped policy `n mod 9`, every policy computed as if all
  were different (no sharing of results between policies, as in task A). Write `OUT/unseen_totals.bin`:
  float64, row-major [15 quantities, 757 months], the sum over the 9,000 policies of the same values,
  each (quantity, month) total added in any order (the reference was added in policy index order; precision is judged by the tolerance only, brief section 7b).

Also write `OUT/timing_unseen.json` with the fields of `timing_dv01.json` (section 5 of the brief; `task`
= `"unseen"`). On `timing9000` with THREADS = 1 and 4 both must pass.

**Check:** `python3 pilot-package/unseen-inputs/check_unseen.py shipped|timing OUT UINPUTS`. Every value
must be within `1e-6 + 1e-10 * abs(reference)`; bit-equal values are counted as information.
Integer and boolean Cells (`status`, `grace_mth`, `is_guar_active`) are written as float64 (`True` = 1.0).

**Step timings (required).** Also write `OUT/timing_unseen_steps.json`, measured by your `run.sh` or
build scripts (machine time, in seconds; `null` for a step your platform does not have), and commit the
file under `results/unseen/`:
- `translate_s`: generating your platform's source for this model from `formulas.json` (translator,
  code generator, macro expansion done ahead of the compiler);
- `clean_build_s`: compiling or building the model from nothing, release settings, with the compiler
  and flags used (`build_command`, `compiler`, `flags` as strings);
- `incremental_build_s`: rebuilding after touching one relationship of this model;
- `first_use_compile_s`: any compilation that happens at run time on first use (just-in-time
  compilation, precompilation, loading a compiled image), separated from the calculation if you can;
- `load_inputs_s`, `first_run_s`, `warm_run_s` and `process_s` for the shipped book and for the timing
  book on 1 and 4 workers (as in `timing_unseen.json`);
- `check_s`: running `check_unseen.py`;
- `binary_size_mb` and `generated_source_lines`;
- memory: `peak_rss_mb` of the run for the shipped book and for the timing book on 1 and on 4 workers
  (for worker processes, the sum over processes, and say so), `peak_rss_build_mb` of the compiler or
  build, `rss_after_load_mb` (after inputs are loaded, before any calculation), and
  `bytes_per_policy` = (peak of the timing book on 1 worker − `rss_after_load_mb`) / policies;
- CPU: `cpu_user_s` and `cpu_sys_s` of the timing-book run on 1 and on 4 workers, and `workers_kind`
  (`threads` or `processes`);
- `n_projection_items` and, if cheap in a separate untimed run, `n_cell_evaluations`; from them
  `ns_per_cell_evaluation` for the warm timing-book run on 1 worker;
- `allocations` during the warm timing-book run if your platform reports them cheaply (count and bytes);
- `disk_mb` of everything a run needs on disk (toolchain runtime excluded and stated separately).
And in `REPORT.md`, *Unseen model*, give the wall-clock minutes of your 15 spent on each of: reading the
model and inputs; changes to your translator or route; hand edits; builds (count them); debugging
failures; tuning; writing outputs and the report.

**Time.** You have 15 minutes from receiving this message to your final push of the task U work. Speed
matters: less elapsed time scores better, and the timing book is timed by the evaluator. Use the
release build you would ship (`PILOT_VARIANT` does not apply; one variant). At 15 minutes commit and push
what runs, even if it fails, and stop.

**Report.** Add a section *Unseen model* to `REPORT.md` (you may push this text up to 10 minutes after
the 15, without code changes): the time you received the message and the time of your last push; what
passes; what you did by hand, Cell by Cell (hand edits to generated code, changes to your translator or
route); and what you would still have to do.

---

## For the coordinator: what the model asks of a port (not sent)

Constructs the main task (reduced DV01) does not exercise, all present in the 134 Cells kept:
- a status state machine returning an int code from the previous month's status (`status`,
  `grace_mth`, `is_guar_active`), and a shadow account (`sg_pp`) beside the account value;
- timing-stage arguments (`av_pp_at(t, timing)` with ten stages `BEF_NB` .. `BEF_INT`) and kind arguments
  (`claim_pp(t, kind)`), beyond the DV01 model's few;
- a two-dimensional table read (`data.coi_rate_array()`, [2, 122], column-major) and arrays read by age;
- `raise ValueError(...)` in 15 Cells, 7 of them with f-string messages (only on invalid data; the
  shipped points never raise);
- `int(...)`, `bool(...)`, `abs`, `min`, `max` on mixed int and float; no NumPy calls in the kept Cells.
Not kept (never evaluated for the results): text Cells, DataFrame or list-building result Cells, and the
`check_*` loops over the whole frame.

The incumbent needs only a compile of the model for this task; the other platforms need their route to
work on a new model. That head start is the incumbent's real advantage in use and is scored as it is
(SELECTION-CRITERIA.md, C8).
