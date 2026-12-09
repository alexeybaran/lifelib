# Pilot task P: data preparation inside the platform, with no modelx

Owner's rule (2026-12-09): **all data preparation is handled within each platform, without any reliance
on live modelx.** Until now every challenger started from files a live modelx run had written
(`formulas.json`, `refs.json`, `data.json`, `data/*.bin`, `types.json`). From this task on a platform
starts from the model as it is stored, and from nothing else.

## What you start from

`pilot-package/models/<product>/<MODEL>/` and the CSV files beside the model folder:

| Model | Folder | Inputs |
|---|---|---|
| MYGA | `models/fixed_deferred_annuity/MYGA_US_SEC/` | the CSVs in `models/fixed_deferred_annuity/` |
| ULSG | `models/guaranteed_ul/ULSG_US_SEC/` | the CSVs in `models/guaranteed_ul/` |
| VA | `models/variable_annuity/VA_US_SEC/` | the CSVs in `models/variable_annuity/` |

A model folder holds `__init__.py`, `_system.json`, `Projection/__init__.py` (the Cell formulas, then the
References as plain assignments at the end of the file) and `Data/__init__.py` (the Cells that read the
CSVs and build the arrays `Projection` reads as `data.NAME()`; `input_dir()` is the model folder's parent).
These are unchanged copies of the lifelib files.

You may still read, from the earlier input directories: `results.json` (which quantities to produce, the
`calls`, the timing book rule), the expected results and the checker, and, for debugging only, the
`cells*.bin` files and the old `data/*.bin` (to compare your prepared values with). You may **not** feed
the old `formulas.json`, `refs.json`, `data.json`, `data/*.bin` or `types.json` to your build or run.

## What to deliver

One front end, the same for the three models, reached as `./run.sh prep MODEL_DIR WORK_DIR` (or as part of
your build, if you say so), that produces everything your engine needs:

1. the Cell formulas of `Projection`;
2. the References;
3. every `Data` value the kept `Projection` Cells read, computed from the CSVs as the `Data` formulas define;
4. the types your generator needs (the old `types.json` held types observed in a live run; you now find
   them your own way);
5. the Cell set: the Cells reachable, by the names in the sources, from the result quantities in
   `results.json`. State the count per model.

Rules:

- modelx is not imported, not installed in the environment the front end runs in, and no file written by
  modelx at run time is read. The line `from modelx.serialize.jsonvalues import *` in the sources is a
  file header; do not execute it against modelx. Show that the front end runs where `import modelx` fails.
- How you do it is your choice (translate the `Data` formulas as you translate `Projection`; run them
  with a small evaluator of your own; read the CSVs natively; anything else). Whatever you choose is
  counted: the front end's code as machinery you own, any code written for one model as model code (list
  it; none is best, since a new model should need none), and every outside dependency the front end needs
  at prepare time or run time (for example CPython, pandas, numpy) as an operational dependency.
- The checks in the `Data` formulas that refuse bad input files need not be reproduced. Say which you keep.
- Preparation time counts in the edit, build, run measurements. Report it per model, apart from build time.
- The calculation structure rules of the brief (sections 7a to 7c) are unchanged. Do not retune the engine
  in this task.

## Done means

For each of MYGA, ULSG and VA: from a clean work directory, `prep` then build then run, using only the
model folder, its CSVs and `results.json`; the shipped check and the timing check pass as before.

## Time and reporting

Allowance: 90 minutes of working time. Stop at 90 minutes and report what works. Push to
`pilot/prep-<platform>`, branched from your latest work that holds M, U and V. Add `PREP-REPORT.md`:
the approach in a few lines; what it depends on; lines of front-end code (and of any per-model code);
which constructs of the `Data` formulas it handles and which it would not; preparation, build and run
time per model; working time used; anything edited by hand; the three check outputs.
