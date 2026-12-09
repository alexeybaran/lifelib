# Pilot addendum: the incumbent (modelx, modelx-cython, Cython kernels)

Read with `PILOT-BRIEF.md`. Your platform name is `incumbent`: directory `pilot/incumbent/`, branch
`pilot/incumbent`.

## Platform
The project's current stack. Models are modelx Spaces of formula Cells in Python (the relationship style);
`Model.export` writes a self-contained Python package; modelx-cython (`mx2cy`) compiles the export to C
extension types with typed, dense caches; direct code is a Cython kernel called natively from compiled
Cells. Live modelx is the reference and the explain path.

## Installation (part of your budget)
1. Python 3.13 and a C compiler (gcc; clang if present) from the system; a virtual environment of your own.
2. `pip install numpy pandas scipy openpyxl cython setuptools` (scipy and openpyxl are needed by the
   economic scenario model that `dv01_sec` loads). Clone with git (`--single-branch`), branch
   `claude/lifelib-asset-alm-library-s3l80l`, the repositories `alexeybaran/modelx` and
   `alexeybaran/modelx-cython` (tip 3d1d955 at the time of writing), and `pip install` both clones (not
   from the package index). Record the commits.
3. Clone `alexeybaran/lifelib` (same branch; `--depth 1` is enough) and put the clone on `PYTHONPATH`
   (the compiled model imports `lifelib` at load); do not `pip install lifelib`.

Checked before the pilot, from fresh clones in a clean virtual environment on a 4-core machine:
`run_dv01_sec.py --compiled --build DIR` (full scope) built in 392 s with a load average of 4 to 8 from
other work, and its `dv01` equalled the live model's bit for bit.

## What already exists, and how the pilot treats it
The full-scope task A model exists and has been tuned over months (`dv01-sec.md`). You do the same two
phases as every other platform, on the pilot's reduced scope, under the brief's starting-material rule:
- **Phase 1 ("first")** is the platform's straightforward route: the live model with
  `INPUTS/dv01/reduce.py` applied after `build_model()`, exported and compiled by `mx2cy` with default
  settings, run by a plain driver (for example `report.pooled_report`) and an adapter that writes the
  brief's files (`liability_pv.bin` needs every item's PV: `pooled_report` holds them).
- **Phase 2 ("tuned")**: you may use every tuned route and lever the project has (the `collect` route,
  build levers in `devnotes/alm/experiments/m2/s0a/RECORD.md`: no annotation, `-g0 -w`, clang `-O0`
  for `_mx_classes.c`), and new ones. Say which route each final figure uses. The evaluator reports
  beside your figures that this tuning effort predates the pilot.
- **Task A runner**: `lifelib/libraries/uslib/products/fixed_deferred_annuity/run_dv01_sec.py`
  (`--compiled --build DIR [--collect] [--policies 1050] [--workers N] [--json FILE]`) and
  `dv01_sec/compiled.py`, `report.py`; `dv01-sec.md` documents them. The reduced scope changes nine Cell
  formulas, so a build made for the full scope does not serve it. Checked before the pilot: applying `reduce` to the model
  that `compiled.build` exports (for example by wrapping `build_model`) gives a working reduced build from
  fresh clones in about 6 minutes, whose reports pass the references.
- **Task B**: the kernels of the project's asset step build from the remote clones: the compiled
  `almcore` copy with `python devnotes/alm/core/build_ext.py DEST` (21 s), then from a copy of
  `devnotes/alm/m2/native/`: `ALMCORE_PKG=DEST python setup_w6.py build_ext --inplace` (`kbookb`, W6's
  kernel of this very step, 11 s with `CC='clang -pthread' NKERN_OPT=-O0`) or `setup.py` (`kreal`).
  The compiled asset **models** around them (`w6alm.py`, `w0alm.py`, `w14alm.py`) cannot be built as they
  stand: they read Milestone I capture data from a directory on the project's own machine that is in no
  repository, through machine paths set in `devnotes/alm/m2/env.py`. So: either drive a kernel from `INPUTS/asset/` (its
  tables are a compact pack of the path tables, see `INPUTS/README.md`), or write the step as the platform
  prescribes for direct code (a `cdef class` holding the book, typed memoryviews, `nogil` where possible)
  with a thin modelx Space or plain Python driver on top. Note that GCC with `-march=native` contracts `a*b + c`
  into fused multiply-adds by default (`-ffp-contract=fast`): allowed if every output still passes, but
  state it (brief, section 7); `-ffp-contract=off` keeps the reference's rounding.
- **Task C1** is an edit of the model sources (a copy of `dv01_sec` and of the MYGA formulas it installs,
  or a second set of rewrites applied like `reduce.py`) followed by a rebuild; the rebuild is part of
  "edit to verified report". Build the changed model in `setup`.
- **Task C2**: a compiled model has no invalidation; nothing clears a cache when a Reference changes,
  and the only reset is a new item. Show the best way the platform serves the change and state in
  `timing_rerun.json` whether it needed a restart or a rebuild. Live modelx does invalidate; it may be
  the route if you say so.
- **Four workers**: the remote compiler tip (3d1d955, "Deterministic native collect") says the
  four-worker `collect` route now gives the same results as one worker; the brief requires only that both
  pass the references.
- **Workers**: threads scale only on a free-threaded interpreter (3.13t/3.14t). None was found on the
  allowed hosts before the pilot (`www.python.org` is refused, and the uv-managed builds come from GitHub
  releases, also refused); if you cannot install one, use worker processes or threads under the GIL, and
  set `workers_kind` accordingly.
- **Task F**: live modelx gives precedents (`cell.precedents(...)`), on the exported or live model.
- **Task U**: for this platform the unseen model's formulas run as they are in live modelx; your port is
  compiling it and producing the outputs. The model's own `spec_sec.py` and `sample_sec.py` lie beside
  it; you may open them only after the message arrives, like the model itself.
