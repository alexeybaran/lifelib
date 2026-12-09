# M2 S0a: a stripped-down DV01 SEC for asset prototyping (record)

Stage 0a of `devnotes/alm/NATIVE-EXECUTION-ANALYSIS.md`. Branch `alm/m2-s0a`, worktree
`/home/user/alm_build/m2-s0a`. Build outputs are in `/root/alm_build/m2/s0a/`, outside the repo.
Small raw outputs are copied into `results/` next to this file. Every figure below names its file.
Marks: **[measured]** is read from a saved raw file. **[inferred]** is derived (arithmetic on
measured values, or reading file mtimes) and the derivation is stated.

Compilers:
- **52ed2a8**: `/home/user/alm_build/m2-mxcy` with modelx 1b82902 (`/home/user/alm_build/m2-modelx`).
  Unless a row says otherwise, every build uses it.
- **9599e52**: the venv default (`/home/user/modelx-cython` with modelx cf0da32). Used only for the
  reference build `dv01-9599` and its rerun `full9599`.

Timing rules:
- Every build and every timed run ran under `/home/user/alm_build/quiet-run`. Each build ran once.
- Runs are fresh processes pinned to core 3, 5 rounds each. They report the median and range.

## Harness (scripts in this directory)

**Builds**
- `build_cfg.py`
  - Takes the full, lite or liteA model, on the shipped book (14 points) or the 7 twins, with a
    chosen shock file, the full or small `cells_param_size`, a sample, and the locked Spaces.
  - Exports through the `dv01_sec/compiled.py` route and runs the compiler entry
    (`s0a_entry.py`, which is `compiled._ENTRY` plus phase marks).
  - Writes `s0a_build.json`: the phase split, the time of each cc call (from the wrapper
    `timecc.sh`), the C line counts and the admitted Cells.
- `builds.sh NAME` holds every build definition. `builds.log` records the exact arguments and
  flags of each build.
- `summarize_builds.py` turns the build records into `results/builds_table.md`.
- `gcc_levers.sh` compiles a finished build's `_mx_classes.c` alone under different cc settings.
  Its output is in `results/cc/*_gcc_levers.txt`.

**Small configuration**
- The one-tenor `shock_steps.csv` (`--shocks 60`) is a parallel 1 bp shift, so 2 curves (base
  and shock) instead of 13.
- `--spec small`:
  - `t` = book end + 2;
  - curve length = `t` + tenor count + 1;
  - closes (-1, 0); scenarios (1, 2);
  - Market rate (61, t).
- The samples `samples/sample_small.py` and `samples/sample_lite.py` cover valuation month -1
  only, every shock in the file, and the direct route then the collect route.

**Runs and proof**
- `run_cfg.py`: Actual.collect if present, then Valuation.collect for (-1, 1, s) with s in
  {-1, 0}. Values are written as hex.
- `runs.sh`, `time_runs.sh` and `stats.py` produce the timed runs (`results/runs.txt` and
  `results/runs_stats.txt`).
- `proof.sh`, `sweep.py` and `compare_sweeps.py` produce `results/proof/proof.log`. Every build
  is compared against the reference build `/root/alm_build/m2/native-analysis/dv01-9599` (9599e52,
  full spec):
  - all collected outputs on 7 twins (`twins_p60`) and on 14 shipped points (`shipped_p60`),
    each at month -1;
  - the shipped points with the 13-tenor shock file (`shipped_k12`), which also includes
    Actual's openings;
  - a sweep of every Cell of every Valuation item over its whole domain, every Actual Cell to
    t=0, and Market price and rate. It covers about 1.3 to 1.7 M values and records one sha per
    item-Cell.
- `report_check.py`: the full DV01/CS01 report (collect and pooled) against 1213.0078861005604.

**Model variant and lock study**
- `lifelib/.../fixed_deferred_annuity/dv01_sec_lite/` is the derived model, made with plain
  modelx operations; see step 4.
- `asset_demo.py` and `asset_timed.sh` are for step 5.
- `cg_run.sh` and `cg_calls.py` are for step 6 (callgrind).
- `make_inputs.py` creates the input folders.

## 1. Build-time split of the existing full build

The existing build is `dv01-9599`, compiler 9599e52, built before S0a. Its total was
**757.9 s [measured]** (`results/na_build_mtimes.txt`, from `build_dv01-9599.log`). The phase split
comes from that build's file mtimes, in the same file, so every phase below is **[inferred]**:

| phase | s | evidence |
|---|---|---|
| export (`build_model` + `export`) | ≈10 | 757.9 s before the stamp is 01:17:32; `spec.py`/`_mx_sys.pxd` at 01:17:42 |
| trace (sample) + translate | ≈420 | `_mx_sys.pxd` 01:17:42 to `setup.py` 01:24:42 |
| cythonize, annotation on | ≈17 | `setup.py` to the last `.html` at 01:24:58.7; `_mx_classes.html` alone took ≈3.3 s |
| cc `_mx_sys` | ≈8 | sequential build: to 01:25:06.5 |
| cc `_mx_classes` (-O3 -g -Wall) | ≈291 | 01:25:06.5 to 01:29:58.5 |
| cc helpers | ≈7 + 1.5 | to 01:30:06.6 |

The full build was not rerun as-is. Instead, 9599e52 was rerun as `full9599` in the S0a harness
(`results/builds/full9599.json`) to split trace from translate:

| phase | s [measured] |
|---|---|
| trace | 341.2 |
| translate | 62.0 |
| cythonize (annotate on) | 15.4 |

The cc times of that run are **not valid**. An empty `CFLAGS` in the environment replaced
Python's flags (see Failures). The rerun cc of the same 9599 C with the 9599 flags (-O3 -g -Wall)
took **262.8 s [measured]** (`results/cc/full9599_gcc_levers.txt`).

## 2. Build-settings levers (no model change)

**Compiler switch: 52ed2a8 defaults** (no annotation, `-g0 -w`, `-j` = number of CPUs).

- Build `full`: **401.9 s [measured]** (`builds_table.md`). The split is trace 129.3, translate
  60.5, cythonize 12.5, cc 192.9.
- Against 757.9 s this saves 356 s. Most of that is the faster trace in 52ed2a8 (341→129 s) and
  the cc flags.
- The full report (72 values) is bit-equal (`proof/report_full.json`). The sweep is equal
  (proof.log, `full`).

**cc flags on one `_mx_classes.c`** (`cc/*_gcc_levers.txt`; all [measured]):

| C file | 9599 flags -O3 -g -Wall | -O3 -g0 -w | -O1 | -O0 | clang -O3 | clang -O1 | clang -O0 |
|---|---|---|---|---|---|---|---|
| full model, 547k lines (9599 C) | 262.8 | 191.3 | – | 86.0 | – | – | **6.9** |
| lite model, 300k lines | 118.4 | 83.2 | 57.2 | 36.7 | 48.0 | 46.3 | **5.4** |

**Bit-equality of the cc settings.**
- The full report gives DV01 1213.0078861005604 with CS01 equal, and all 72 values are equal,
  for each of:
  - py9599, O3, O0 and clangO0 on the 9599 C (`proof/report_cc_full9599_*.json`);
  - `full_clangO0` (`proof/report_full_clangO0.json`).
- The full sweep with Actual to t=24 has **0 differences** for O0 and clangO0
  (`proof/sweep_cc_full9599_a24_compare.txt`).
- Every lite cc variant is sweep-identical (proof.log, `cc_lite_*`).
- So, at every optimisation level and with both compilers, **results stay bit-equal**
  [measured].

**Other levers.**
- **Parallel build.** `-j 1` (`lite_j1_O0`) took 92.8 s against 84.4 s at the default `-j`.
  That saves about 8 s [measured; single builds]. The gain is small because one file,
  `_mx_classes.c`, is most of the cc time.
- **Annotation off.** It saves about 3 s of cythonize: the `_mx_classes.html` write took ≈3.3 s
  [inferred from mtimes].
- **ccache.** Not installed, and not installed by S0a (rule on new packages). It would only help
  an unchanged C file, and an asset edit does not recompile the liability anyway (step 5).

## 3. Small configuration (same model)

All builds below use compiler 52ed2a8 [measured] (`builds_table.md`).

| build | total s | trace | translate | cythonize | cc | C lines |
|---|---|---|---|---|---|---|
| full (full spec, 13 curves, -O3) | 401.9 | 129.3 | 60.5 | 12.5 | 192.9 | 548,275 |
| small_O3 (small spec, month -1, 13 curves traced) | 330.0 | 50.5 | 56.6 | 14.7 | 201.4 | 532,635 |
| s1_O3 (as small, one-tenor shock: 2 curves) | 267.5 | 7.4 | 54.6 | 10.3 | 188.4 | 532,635 |
| s1_O0 | 162.1 | 7.3 | 52.5 | 9.5 | 86.1 | 532,635 |
| s1_clangO0 | 85.1 | 7.0 | 54.5 | 9.5 | 7.4 | 532,635 |
| s1_twins_O0 (7 twins traced) | 167.0 | 4.3 | 52.6 | 11.2 | 92.4 | 532,815 |
| s1_collect_O0 (collect route only) | 166.5 | 4.2 | 56.0 | 10.5 | 88.2 | 532,473 |
| s1_fullspec_O0 (full `cells_param_size`) | 164.1 | 7.0 | 54.8 | 9.5 | 86.2 | 532,637 |
| full_clangO0 (full spec) | 209.3 | 124.3 | 60.5 | 10.5 | 7.3 | 548,275 |

What the configuration changes:
- It cuts only the **trace**: 129→7 s, which saves about 122 s.
  - Fewer curves account for 50→7 s of that.
  - Valuation month -1 alone accounts for 129→50 s.
- Translate (about 55 s) and cc are unchanged, because the same 495 Cells are generated.
- The twins, the collect route alone, and a smaller `cells_param_size` each change the build by
  less than the noise. Single builds vary by ±5 s.

What is given up:
- **Fixed ranges.** A build traced on the 7 twins fails on the 14 shipped points with
  `cashflow_at_offset k=482 out of range` (proof.log, `s1_twins_O0` and the `lite_twins_*`
  builds). Index ranges are fixed by the sample and spec. This is why the recommended build
  traces the shipped book.
- **Valuation month.** The build supports valuation month -1 only.

**Proof** (proof.log) [measured]:
- For full, small_O3/O1/O0, s1_O3/O0/clangO0, s1_collect, s1_fullspec, s1_nolock and
  s1_noactlock, all collected outputs are **EQUAL** to the reference:
  - twins_p60: 482 values;
  - shipped_p60: 497;
  - shipped_k12: 508, including the Actual openings.
- The sweep differs only in Actual `lapse_dyn_market` (11), `lapse_dyn_rate` (11) and
  `lapse_rate` (1) item-Cells:
  - The small sample does not reach these at t > 0. They compile as object/dict-cache Cells, and
    their `**` arithmetic can differ in the last bit.
  - No collected output reads them at month -1.
  - `full` and `full_clangO0` (full spec) have 0 differences.
- s1_twins was proved on twins_p60 only, the book it was built for: EQUAL.

## 4. Simplified model: `dv01_sec_lite`

`dv01_sec_lite/model.py`, function `build_model(keep_actual=False)`, uses only modelx calls:
`dv01.build_model`, `del` of Spaces, Cells and References, and setting formulas.
`dv01_sec` is unchanged: `git diff` of `dv01_sec/` is empty.

The variant removes:
- `Outer`, the report.
- `Actual`, when `keep_actual=False`. Valuation's 11 `*_init` Cells get MYGA_US_SEC's
  `Projection` formulas, read with `mx.read_model`. Valuation admits valuation month -1 only.
- Every Cell that no kept formula names, by name reachability from the roots (liability_pv,
  cashflow_at_offset, the collect outputs, the tables).

Size, before and after [measured] (`builds_table.md`; Cells from `s0a_build.json`):

| model | Cells | `_mx_classes.c` lines | build at -O0 (gcc) | build at clang -O0 |
|---|---|---|---|---|
| full DV01 (small config, s1) | 495 (Data 77, ESG 56, Market 6, Actual 176, Valuation 171, Outer 9) | 532,635 | 162.1 | 85.1 |
| lite, keep_actual (liteA_O0) | 397 | 450,144 | 142.2 | – |
| **lite** | **243** (Data 70, ESG 27, Market 6, Valuation 140) | **300,161** | **84.4** | **52.8** |

The lite model saves [measured]:
- 78 s at gcc -O0;
- 135 s at -O3 (s1_O3 267.5 against lite_O3 132.1);
- 32 s at clang -O0.

Translate drops from 54.5 to 31.7 s.

**Proof** (proof.log, `lite_*`) [measured]:
- All collected outputs are **EQUAL** to the reference on twins_p60, shipped_p60 and shipped_k12.
- Every Valuation Cell is equal over its domain except the two redefined opening Cells:
  - `free_wd_allow_init`: 14 items;
  - `free_wd_remain_init`: 16 items.
- MYGA's formulas give a different value from Actual's openings for those Cells. No other Cell
  reads them at the valuation date, and every output is equal.
- So `liability_pv` and the monthly cash flows of the lite model are the full model's
  bit-for-bit, on these books, at month -1, on the base curve and the 1 bp shock.

What is given up:
- No Actual roll-forward: the model values at month -1 only.
- No DV01/CS01 report.

Variant builds [measured]:

| build | total s |
|---|---|
| lite_collect_clangO0 | 49.8 |
| lite_twins_clangO0 | 57.0 (twins only) |
| lite_nolock_clangO0 | 54.8 |

## 5. Liability package built once, asset package rebuilt

`asset_demo.py` defines a Space `Assets`. Its Reference `liab` is the compiled liability module
`model_cy` of `b/lite_clangO0`, exported by name. It has a few Cells: liab_pv, liab_dv01,
liab_cf(t), and asset_value(t) over 480 months. The Space is compiled to its own package,
`asset_cy`, by the compiler entry.

Results (`results/asset/`) [measured]:

| asset build | export s | compile s (trace, translate, cythonize, clang -O0) | total s |
|---|---|---|---|
| first build | 0.73 | 3.52 | **4.25** |
| edit (one formula changed), rebuild | 0.60 | 3.35 | **3.95** |

- **Liability untouched.** The liability package's 34 files have equal sha256 before and after
  both builds (`liability_unchanged: true`).
- **Two packages in one process.** The run takes **0.049 s median (0.049–0.066)** before the edit
  and **0.062 (0.048–0.081)** after it.
- **Same values.**
  - liab_pv is 0x1.1d2545b04ea20p+19, equal to the lite run's base `pv`
    (`proof/lite_clangO0_run_shipped_p60.json`).
  - Only asset_value changed with the edit.
- So **an asset edit needs no liability rebuild** [measured]. The two packages work side by side
  in one process through a modelx Reference to the compiled module. No Component was needed.

## 6. Python RLock on locked-Space misses

**Mechanism** (`lock_sites.txt`, generated `_mx_classes.py`):
- Each locked Cell checks a flag first. On a miss it takes `with self._mx_lock:`, the model's
  single `threading.RLock`, checks again, computes and stores.
- Lock sites in the generated code:
  - full: Data 77, ESG 56, Market 7, Actual 177;
  - lite: Data 70, ESG 27, Market 7;
  - `--locked none`: 0.

**Callgrind** on the region inside the compiled collects (twins_p60, base and shock;
`results/cg/`) [measured]:

| build | Ir | rlock_acquire calls | acquire + release Ir |
|---|---|---|---|
| s1_O0 | 199.2 M | 11,018 | 2.28 M (1.1 %) |
| s1_noactlock_O0 (Actual unlocked) | 198.7 M | 10,829 | 2.21 M |
| s1_nolock_O0 | **186.4 M (−6.4 %)** | 0 | 0 |
| lite_O0 | 196.9 M | 10,813 | 2.21 M |
| lite_nolock_O0 | **184.6 M (−6.2 %)** | 0 | 0 |
| small_O3 (−O3) | 103.6 M | 11,018 | 2.28 M (2.2 %) |
| full collect_report on 7 twins (9599 ref; `cg/full9599ref_collect_twins.sum`) | 1,017 M | 82,251 | 31.5 M (3.1 %) |

Findings:
- The lock functions themselves cost about 1 to 3 %.
- Removing the lock saves about 6 % of instructions. The `with` statement's
  `__enter__`/`__exit__` dispatch is counted outside `rlock_*` [inferred: the Ir difference minus
  the rlock Ir].
- Almost all misses are in Data, ESG and Market. Unlocking Actual removes only 189 acquires.

**Wall time** (`runs_stats.txt`, median of 5) [measured]:

| build | twins run s | shipped run s |
|---|---|---|
| s1_O0 | 0.0481 | 0.0489 |
| s1_nolock_O0 | 0.0379 | 0.0488 |
| s1_noactlock_O0 | 0.0360 | 0.0573 |
| lite_O0 | 0.0326 | 0.0496 |
| lite_nolock_O0 | 0.0341 | 0.0414 |

The run-to-run ranges (for example 0.0378–0.0521) are wider than the effect, so no wall-time
gain can be claimed. Callgrind says about 6 %.

**Bit-equal:** yes. The nolock and noactlock builds are EQUAL on all outputs. Their sweeps match
the locked builds exactly (proof.log).

**Proposed compiler change (not made):**
- When a collect runs with one worker, or for a Space only read during the run, skip the miss
  lock. For example, `_mx_sys` could keep a "threads > 1" flag set by the collect runner, and
  each miss site would test it before `with self._mx_lock`.
- Alternatively, replace the Python-level RLock with a C-level mutex taken without the
  context-manager protocol.
- Expected gain: about 6 % of run instructions [inferred from callgrind]. That is about 1 to
  3 ms of a 0.03 to 0.05 s run, which is small compared with Python and numpy overhead.

## Run time of the liability side (target < 0.05 s)

`runs_stats.txt` [measured]. Medians with min–max over 5 fresh processes, 2 curves, month -1:

| build | 7 twins | 14 shipped | load |
|---|---|---|---|
| ref dv01-9599 (-O3 -g) | 0.024 (0.023–0.025) | 0.028 (0.024–0.032) | 0.32 |
| full (52ed2a8 -O3) | 0.023 (0.022–0.026) | 0.030 (0.025–0.038) | 0.32–0.37 |
| s1_O3 | 0.033 (0.028–0.036) | 0.028 (0.023–0.042) | 0.31–0.41 |
| lite_O3 | **0.022 (0.022–0.025)** | **0.032 (0.025–0.035)** | 0.36 |
| lite_O1 | 0.020 (0.020–0.024) | 0.032 (0.025–0.052) | 0.33 |
| lite_O0 | 0.033 (0.032–0.038) | 0.050 (0.048–0.066) | 0.31 |
| lite_clangO0 | 0.041 (0.035–0.051) | **0.055 (0.045–0.058)** | 0.32 |
| liteA_O0 | 0.035 (0.034–0.053) | 0.058 (0.055–0.086) | 0.31–0.42 |

- The target of **under 0.05 s is met with -O3 or -O1 code** (0.02–0.03 s).
- At -O0 it is borderline: clang -O0 gives 0.055 s on 14 points.
- Module load takes about 0.3 s per process, more than the run itself.
- At this size, the model (as opposed to the liability count) does not set the run time.
  Callgrind puts about 50 % in python3.13 and numpy.

## Recommendation for asset prototyping

1. **Liability: build `dv01_sec_lite` once.** Rebuild it only when the liability changes, since
   asset edits do not touch it (step 5).
   - For short loops, use **clang -O0, 52.8 s** [measured] (49.8 to 57.0 s over four variants).
     Its run is about 0.04 to 0.055 s.
   - When the liability will be reused across many asset edits, -O3 (lite_O3, 132.1 s,
     run 0.022/0.032 s) costs about 80 s once.
2. **Asset: its own package against the compiled liability.** A rebuild takes **about 4 s**
   [measured].

Exact build command (under the lock, output in `/root/alm_build/m2/s0a/b/lite_clangO0`):

```
devnotes/alm/experiments/m2/s0a/builds.sh lite_clangO0
# which runs:
CFLAGS="$(python -c 'import sysconfig;print(sysconfig.get_config_var("CFLAGS"))') -O0" \
S0A_REALCC=clang \
PYTHONPATH=/home/user/alm_build/m2-mxcy:/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-s0a \
/home/user/alm_build/quiet-run /root/.venv-alm/bin/python devnotes/alm/experiments/m2/s0a/build_cfg.py \
  /root/alm_build/m2/s0a/b/lite_clangO0 --shocks 60 --model lite --spec small \
  --sample devnotes/alm/experiments/m2/s0a/samples/sample_lite.py -- --log-level INFO
```

Without the timing wrapper, set `CC=clang` instead of `S0A_REALCC` (setuptools keeps Python's
flags when only CC is set).

Breakdown of the 52.8 s build [measured]:

| phase | s |
|---|---|
| export | 4.0 |
| trace | 6.9 |
| **translate** | **31.7** |
| cythonize | 5.9 |
| clang | 3.7 |

**Translate is now 60 % of the build.** It is the next lever, and it belongs in the compiler
(not done).

## Targets

| target | verdict |
|---|---|
| Liability under 0.05 s per run | **Confirmed at -O3/-O1** (0.022 to 0.032 s). **Borderline at clang -O0** (0.041 to 0.055 s). |
| Prototyping build under 60 s | **Confirmed**: 52.8 s, lite with clang -O0. Not met by any gcc build; the best is lite_O0 at 84.4 s. |
| No liability rebuild on an asset edit | **Confirmed**: asset rebuild 3.95 s, liability files unchanged. |

## Failures, caveats, not done

- **`full9599` cc times are invalid.** `CFLAGS=""` replaced Python's flags (setuptools 84
  *replaces* CFLAGS from the environment). The log is `results/builds_attempt1_cflags_empty.log`,
  and builds.sh was fixed. Its trace, translate and cythonize figures are valid.
- **`lite_O1_untraced`** (73.5 s): `S0A_ROUTES=""` made the sample trace nothing, so every Cell
  was an object. It is kept only as a data point, and the samples were fixed.
- **The `small_*` builds traced 13 curves** (no `--shocks 60`). They are kept, and the `s1_*`
  builds are the one-shock runs.
- **The twins-traced builds fail on the shipped book** (fixed index ranges). This is expected
  and is recorded in proof.log.
- **Wall-clock comparisons between builds are single builds.** Their noise is ±5 to 8 s
  (`lite_nolock_O0` 92.6 s against `lite_O0` 84.4 s, with lock sites the only difference).
- **Not done:**
  - ccache, which is not installed;
  - lite at clang -O3 as a whole build (only its cc was timed: 48.0 s);
  - an asset package against an -O3 liability (the mechanism is the same) [inferred];
  - a Component-based composition (not needed);
  - the lock change itself, which is only proposed;
  - translate-time reduction.
