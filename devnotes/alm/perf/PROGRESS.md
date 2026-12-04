# Run-time attribution: progress and how to resume

Branch `alm/perf-attrib` (worktree `/home/user/alm_build/perf-attrib`), pushed to
`origin claude/lifelib-asset-alm-library-s3l80l` (fast-forward only). Everything lives in
`devnotes/alm/perf/`; the builds live outside the repository under `$ALM_BUILD`.

## Environment

    export HOME=/root PYTHONPATH=/home/user/alm_build/review-plat1 ALM_BUILD=/root/alm_build/perf
    PY=/root/.venv-alm/bin/python        # CPython 3.13 with the core's requirements
    cd /home/user/alm_build/perf-attrib/devnotes/alm/perf

## Builds (not in git; rebuilt by `rerun.sh` if missing, about 15 minutes)

* `$ALM_BUILD/pkg`: the core's Cython kernels (`core/build_ext.py`)
* `$ALM_BUILD/small`: the one compiled model (`core/bench/parity.py build`, ~4 min)
* `$ALM_BUILD/w1`, `trial`, `w1_n2500_t600`, `w1_n5000_t240`, `w1_n1000_t120`: exports
  (`core/bench/w1_build.py`, `core/bench/perf_trial.py build`, `sizes.py build`)
* `$ALM_BUILD/tiny`: the modelx-machinery model (`units_cells.py build`)
* `$ALM_BUILD/abs3/...`: ABS-3's kernels, the W1-ABS export, the small compiled W1-ABS
  (`measure_abs.sh` builds them first)

## Measurements (resumable)

Every job writes one JSON file under `results/` when it finishes; a job whose file is already
there is skipped. To redo a job, delete its file. One heavy job at a time, on core 0.

    bash measure.sh core      # W1, trial proxy, sizes, unit costs (units_lib, liab, readback, gc, cold)
    bash measure_abs.sh       # W1 with ABS, its supplier, the loan-kernel unit costs
    $PY attribute.py          # -> results/attribution.json, results/tables.md
    bash rerun.sh             # all of it, builds included

`results/probe.jsonl`: a fixed machine-speed probe before each job (since 14:15): shows the
host's slow spells (W1-ABS run 2 noise).

## Done

* All measurements (W1 runs 0 and 2 compiled and exported; trial proxy runs 15 -> 16; three
  other sizes; direct-call benches x3; liabilities, read-back, tiny model, gc, cold bracket;
  W1 with ABS runs 0 and 2 x5 plain + instrumented; ABS supplier counts; loan-kernel unit
  costs; small W1-ABS)
* `attribute.py` (default: the middle of three bench runs) and `ATTR_MERGE=min attribute.py`
  (sensitivity, `results/min_units/`); `report.py` -> `REPORT.md`

## To refresh after a change

    $PY attribute.py && ATTR_MERGE=min $PY attribute.py && $PY report.py

## Open

* W1 with ABS at another size (not run); the exact (LP) Bermuda trial (not run)
* Pushes after the first commit were refused by the session's permission check; the later
  commits are local on `alm/perf-attrib` only
