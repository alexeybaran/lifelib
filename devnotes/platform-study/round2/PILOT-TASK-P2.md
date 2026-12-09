# Pilot task P2: data preparation in the platform's own language

Correction to task P. The owner's rule is that data preparation is handled **within the platform**. Running
the model's `Data` formulas in Python with pandas and numpy, as task P allowed, removes modelx but leaves
the data processing in Python. That is no longer accepted.

## Rule

- Reading the CSV files and building every value the `Projection` Cells read as `data.NAME()` is done in
  your platform's own language and runtime. No Python, pandas or numpy at prepare time or at run time.
- Python stays allowed only as the build-time translator of formulas you already have (parsing the model
  sources and generating code). It must not read a CSV or compute a data value.
- Two ways are open; say which you took:
  1. your generator translates the `Data` formulas automatically into native code (best: a new model then
     needs no hand work);
  2. a native data layer written by hand: a general reader library plus what each model needs. Code written
     for one model is model code: report its lines per model and the working time per model.
  A mix is fine; report the split.
- The checks in the `Data` formulas that refuse bad input files need not be reproduced. Say which you keep.
- Values must reproduce the reference within the tolerances already in force (a CSV number may parse one
  unit in the last place differently).
- Everything else in task P stands: start from `pilot-package/models/` and `results.json` only; none of the
  old `formulas.json`, `refs.json`, `data.json`, `data/*.bin`, `types.json`; the Cell set from the result
  quantities; no engine retuning.

## Done means

For MYGA, ULSG and VA, from clean work directories: prepare, build, run; the shipped check and the timing
check pass; and the prepare and run steps work on a machine where Python is absent (show how you checked,
for example by running them with an empty PATH apart from your toolchain).

## Time and reporting

Allowance 90 minutes of working time; stop at 90 and report what works. Push to your pilot branch. Add
`PREP2-REPORT.md`: the way taken; lines of general data-layer code and of per-model code; which `Data`
constructs are handled automatically and which by hand; working time per model, in the order you did them
(MYGA, then ULSG, then VA, so the third shows the cost of a new model); preparation, build and run time
per model; the check outputs.
