# PC5 Incremental compile of the W1 model after a one-Cell change (measure only)

| | |
|---|---|
| Plan reference | PLAN-M2 v7 §6 axis J (build time of J1 against J2 to J4), axis K (PC5); P0 item B1 |
| Worker, dates | worker B, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-b` (this folder); modelx-cython `alm/m2-platform` (13f065a holds 4b79c6b `--incremental`; no change for this item); modelx: the venv's `/home/user/modelx` at cf0da32 |
| State | done (measurement; no pass/fail threshold was set) |

## Question

How long does a rebuild of the compiled W1 model take after a change to one Cell's formula, with
and without `mx2cy --incremental`, and how does it split between tracing (running the sample to
learn types), translating (generating Cython), and the C compile (cythonize and gcc)? What is
the fix of review M1 (`--incremental` reuses modules whose cimported `.pxd` changed) and its size?

## Pass condition (fixed before running)

None: a measurement. Stated before running: the answer decides whether J1's "one build of the
whole model" is acceptable for edit-compile cycles, or whether J2 to J4 (blocks compiled apart)
are needed for build time.

## Setup

- W1 model: core `bench/w1_build.py` exported with its trace runs, spec and sample as the core's
  `model.compile.compile_model` does (`prepare_w1.py`), from the core tree
  `/home/user/alm_build/integ/devnotes/alm/core` (`PC5_CORE`; identical to this branch's core:
  `diff -r` empty, verified; the core's `almcore_path` refuses another checkout because its
  compiled kernels were built from that tree).
- Builds (`measure_pc5.sh`): `entry.py core_model --sample sample.py --spec spec.py --log-level
  INFO -j 2`, under `nice -n 10`, wall time by `rusage.py` (also the largest child's peak RSS),
  with the 1/5/15-minute load average recorded before and after (machine-sharing rule: a
  multi-minute build is not run under `quiet-run`). Then one Cell changed in the exported source:
  `Run.floor`, `return self.R.cash_floor(self.dm)` → `... * 1.0` (same value), and the build
  repeated with `--incremental`.
- modelx-cython 13f065a + PC2's 2bcf366 (does not touch the build path; inferred from the diff),
  Python 3.13.18, Cython 3.3.2, gcc 13.3.0; fingerprint in the package's `_mx_build.json`.
- Work directory `/root/alm_build/m2/b/pc5/w1` (526 MB: export 131 MB, each compiled package
  186 MB; regenerate with the commands below). Not committed.
- Load: the machine is shared; my own modelx test suite (one process, `nice -n 10`) ran during
  both builds. Load average 1.16 before the full build, 2.05 after it, 2.33 after the incremental
  build (`results/pc5_runs.log`). Times are therefore upper bounds for an idle 4-core machine.

## Results

Wall time and phases (verified; `results/pc5_runs.log`, `results/build_full.log`,
`results/build_incr_run_cell.log`; the phase lines are mx2cy's own `phase ...` INFO lines; the C
compile is the wall time minus the phases, because mx2cy logs no phase for it):

| Build | Wall | Trace | Translate (parse 13–14, usage 2, transform 18–19, cache entries 13, formula passes 25, setup 2) | Cythonize + gcc (remainder) | Modules cythonized / compiled | Peak RSS (largest child) |
|---|---|---|---|---|---|---|
| full (from the export) | 323.0 s | 104.2 s | 73.3 s | 145.5 s | 7 / 7 | 3,197 MB |
| one Cell changed, `--incremental` | 197.0 s | 105.7 s | 76.4 s | 14.9 s | 1 / 1 (`_m_Path/_m_Run/_mx_classes`, 3.4 MB of C) | 3,196 MB |

- Without `--incremental`, a rebuild after the same change repeats all the work of a full build
  (mx2cy translates into a fresh package and compiles every module): about 323 s here (inferred
  from the code path; a second full build was not timed, to keep machine time down).
- The incremental build reused 6 modules (`_mx_sys`, the root, `_m_Path`, `_m_Liabilities`, two
  helpers) and compiled 1 (log line `incremental build: 6 modules reused ...`; verified).
- Only `_m_Path/_m_Run/_mx_classes.py` differed between the two generated packages; every
  `.pxd` was byte-identical (verified with `cmp` over the two packages), so the M1 defect does
  not apply to this change and the reuse was correct for it.
- The rebuilt package's extension modules import without the "size changed" warning (verified
  with `-W error::RuntimeWarning`; the model itself was not run, see limits).
- PLAT-1's figures on the same model (modelx-cython `devnotes/plat1/REPORT.md` at 13f065a):
  full 259.5 s (trace 96, translate 76, cythonize 9, gcc 79) and, with `--incremental`, full
  288 s, one Run formula changed 242 s, a library-only change 176 s. Ours are close given the
  load (read; not re-run).

So: **`--incremental` removes the C compile of unchanged modules (145 s → 15 s here) but not
trace and translate (about 180 s), which every rebuild repeats.** A one-Cell change costs about
3.3 minutes instead of 5.4 on this shared machine.

## Result against the pass condition

No threshold. Measured: with `--incremental` 197 s, without about 323 s; trace 104–106 s,
translate 73–76 s, C compile 145 s full and 15 s incremental.

## What this means

- **Axis J**: the edit-compile cycle of the whole model (J1) is dominated by trace and translate,
  not by the C compiler, once `--incremental` works. Splitting the model into blocks compiled
  apart (J2 to J4) shortens a cycle only if trace and translate are also per block: a block's
  trace runs its own sample (PC2's liability block built in 7 s against 8 s for the whole toy,
  `../pc2/results/build_block.log`; inferred that the saving on W1 scales with the share of the
  model a block holds). Incremental tracing (reuse types of unchanged Cells) would help J1 more
  than any C-side change; not designed here.
- Recommendation: **recommend for later** the M1 fix (below), before `--incremental` is used in
  any workflow that adds or removes Cells or changes ranges; for formula-only edits, as here, it
  is correct today. It does not change the J choice.

**M1 fix (inferred, not built):**
1. In `incremental.reuse_unchanged`, reuse a module only if its source and every `.pxd` it
   cimports, transitively (the generated `from <pkg> cimport ...` and `cimport <pkg>....` lines of
   its `.pxd` and source, including `_mx_sys.pxd` and the helper `.pxd`), are byte-identical to
   the previous build's. A conservative variant: reuse nothing if any `.pxd` of the package
   changed (a formula-only change, as here, keeps every `.pxd`).
2. In `incremental.fingerprint`, replace `modelx_cython.__version__` (constant across commits)
   with a hash of the modelx-cython package's `.py`, `.pxd` and `.pyx` files.
3. Make the compiled test cover the reviewer's reproducers: add a Cell to a child Space (the
   parent must be recompiled), and a spec-only range change.
   Size: about 20 to 30 lines in `incremental.py` (`incremental.py` is 120 lines today) and a
   test of about 40 lines (inferred from the code read).

## Not done, limits

- The rebuilt W1 model was not run, so its numbers were not compared with the full build's
  (the import check only shows the binary layout is consistent).
- One measurement each, on a shared machine with my own test suite running at nice 10; no
  repeats. A second full build (the "without `--incremental`" rebuild) was not timed.
- A change that alters a `.pxd` (a new Cell, a range change) was not timed; with the M1 fix it
  would recompile the changed module and its dependents (inferred).
- Peak RSS is the largest single child process (the trace/translate child), not the tree.

## Failed or abandoned attempts

1. `prepare_w1.py` against this branch's core tree failed: `almcore_path` refuses a checkout
   other than the one its compiled kernels came from; fixed with `PC5_CORE` pointing to the
   integ tree (identical sources) and `PYTHONDONTWRITEBYTECODE=1` (no writes into that tree).
2. `/usr/bin/time` is not installed; `rusage.py` measures wall time and peak RSS instead.

## Reproduce

```sh
export HOME=/root PYTHONDONTWRITEBYTECODE=1
E=/home/user/alm_build/m2-b/devnotes/alm/experiments/m2/pc5; W=/root/alm_build/m2/b/pc5
mkdir -p $W && cd $W
PYTHONPATH=/home/user/alm_build/m2-mxcy nice -n 10 /root/.venv-alm/bin/python $E/prepare_w1.py w1
$E/measure_pc5.sh $W        # full build, the Run.floor edit, the --incremental build; appends to pc5_runs.log
grep "phase" build_full.log build_incr_run_cell.log
```
