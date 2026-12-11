# Follow-up item 3: change test (cpp, rust, codon, julia, dotnet)

This test gives evidence for two criteria: changing the model, and the edit-build-run cycle. Each change was made in the
Python formulas, the single source: `round2/<model>-inputs/formulas.json`, one Python function per Cell. The change was
then taken through:
1. the converter (`backends/export_schedules.py` → `schedule/<model>.json`);
2. the reference interpreter, whose shipped-book output gives the new expected values;
3. each of the five back ends, with every step timed.

**Where it ran.** All work ran in a scratch tree (`~/ctest/lifelib`). It mirrors the repository's layout, because the
back ends find their schedules, inputs and model folders by relative paths:
- tracked files were copied from HEAD 2f070de0;
- the tool chains are links to the main tree.

The repository's models, schedules and back ends were not touched and nothing was restored in place. The schedules
regenerated in the scratch tree from the unchanged formulas were byte-identical to the committed ones.

**Machine and timing.** The laptop was on mains, Best performance, with other programs closed. Steps ran one at a
time; there were no repeats, so each time is a single wall-clock measurement.

**Incremental builds.** Each back end was first built and run on the unchanged models in the scratch tree. That
warm-up was a clean build; its times are in `json/base*`. The change was then applied and rebuilt, so every time
below is the incremental cycle a modeller sees after an edit.

## The changes (exact diffs: `diff-A.txt`, `diff-B.txt`, `diff-C.txt`)

- **A (MYGA), inside the writing rules.**
  - New Cell `expense_year_load(t)`: 0.25 per contract per month for each contract year, level from year 10, zero outside cover.
  - Changed Cell `expenses(t)`: `acquisition + maintenance * pols_if(t)` becomes `acquisition + (maintenance + expense_year_load(t)) * pols_if(t)`.
  - The change flows into `net_cf`.
- **B (VA).**
  - The same new Cell.
  - `expenses(t)` adds it per contract: `(acq + per_contract + per_av + expense_year_load(t)) * pols_if(t)`.
- **C (MYGA, on top of A).** Valid for the converter, wrong at run time:
  - `expense_year_load` becomes `0.25 * min(policy_year(t), 10) * 30.0 / (duration_mth_init() - 30)`.
  - The divisor is zero for shipped policies 8 and 9, whose `duration_mth` is 30.

**Files touched besides the formula: none.** The new Cell needed no entry in `types.json`, `refs.json`, `cells.json` or
the data; the converter infers types and reads only `formulas.json`, `refs.json` and the adjustments. VA's adjustments
do not touch `expenses`.

## Times (wall seconds)

**How the totals are defined.**
- **Edit to verified CPU** = converter + interpreter + loop-build f64 + loop-run on the shipped book with its check.
- **Edit to verified GPU** = converter + interpreter + both GPU builds + the f64 shipped run with its check + the f32
  shipped run with the precision test.
  - The precision test compares against the platform's own f64 GPU outputs and against the interpreter's.
  - C++'s GPU binaries are its loop binaries, so its loop builds are counted in its GPU total.

**What the run columns include.** They include the process's start-up and, for Julia, its compilation of the generated
code at first call. Julia's 8–35 s CPU "runs" of a 14- or 23-policy book are almost all compile time.

### Change A (MYGA)

Shared steps: converter 0.18 s; reference interpreter, shipped book 1.44 s (installing its output as the expected values 1 ms). The edit itself was scripted (a few ms).

| platform | loop-build f64 | loop-run shipped f64 + check | loop-build f32 (cpp only) | gpu-build f32 | gpu-build f64 | gpu-run shipped f64 + check | gpu-run shipped f32 + precision test | edit to verified CPU | edit to verified GPU | all checks |
|---|---|---|---|---|---|---|---|---|---|---|
| cpp | 4.65 | 0.02 | 5.15 | 1.12 | 1.20 | 1.11 | 1.16 | **6.3** | **16.0** | pass |
| rust | 7.28 | 0.03 |  | 9.05 | 9.20 | 2.32 | 1.27 | **8.9** | **23.5** | pass |
| codon | 8.46 | 0.05 |  | 13.82 | 14.02 | 1.20 | 1.28 | **10.1** | **31.9** | pass |
| julia | 11.91 | 8.02 |  | 17.19 | 11.02 | 16.04 | 15.86 | **21.5** | **61.7** | pass |
| dotnet | 3.35 | 0.18 |  | 3.48 | 3.46 | 5.00 | 4.03 | **5.1** | **17.6** | pass |

### Change B (VA)

Shared steps: converter 4.17 s; reference interpreter, shipped book 5.27 s (installing its output as the expected values 3 ms). The edit itself was scripted (a few ms).

| platform | loop-build f64 | loop-run shipped f64 + check | loop-build f32 (cpp only) | gpu-build f32 | gpu-build f64 | gpu-run shipped f64 + check | gpu-run shipped f32 + precision test | edit to verified CPU | edit to verified GPU | all checks |
|---|---|---|---|---|---|---|---|---|---|---|
| cpp | 17.67 | 0.05 | 30.55 | 6.97 | 5.35 | 5.02 | 4.09 | **27.2** | **79.1** | pass |
| rust | 23.17 | 0.06 |  | 25.54 | 25.31 | 4.73 | 3.69 | **32.7** | **68.7** | pass |
| codon | 12.49 | 0.09 |  | 21.32 | 21.36 | 3.57 | 3.66 | **22.0** | **59.3** | pass |
| julia | 38.57 | 34.89 |  | 22.11 | 16.63 | 22.92 | 22.58 | **82.9** | **93.7** | pass |
| dotnet | 3.74 | 0.37 |  | 3.95 | 3.93 | 18.12 | 16.15 | **13.6** | **51.6** | pass |

### Change C (MYGA)

Shared steps: converter 0.17 s; reference interpreter, shipped book 1.48 s (installing its output as the expected values 1 ms). The edit itself was scripted (a few ms).

| platform | loop-build f64 | loop-run shipped f64 + check | loop-build f32 (cpp only) | gpu-build f32 | gpu-build f64 | gpu-run shipped f64 + check | gpu-run shipped f32 + precision test | edit to verified CPU | edit to verified GPU | all checks |
|---|---|---|---|---|---|---|---|---|---|---|
| cpp | 4.67 | 0.02 | 5.09 | 2.04 | 1.22 | 1.08 | 1.12 | **6.3** | **16.9** | pass |
| rust | 7.30 | 0.03 |  | 9.31 | 9.19 | 1.11 | 1.27 | **9.0** | **22.5** | pass |
| codon | 8.40 | 0.05 |  | 13.77 | 13.74 | 1.21 | 1.28 | **10.1** | **31.7** | pass |
| julia | 11.99 | 8.20 |  | 16.80 | 11.11 | 16.05 | 16.00 | **21.8** | **61.6** | pass |
| dotnet | 3.31 | 0.18 |  | 3.44 | 3.56 | 4.90 | 3.96 | **5.1** | **17.5** | pass |

**Warm-up, for information (clean builds on the unchanged models).** VA loop-build f64 took cpp 18.9 s, rust 24.4 s,
codon 13.0 s, julia 34.1 s and dotnet 3.8 s; the GPU builds took up to 28 s (rust). The incremental rebuilds after the
change are about as long, apart from .NET.
- Only .NET's builds are short: about 3.5 s, nearly all MSBuild and SDK start-up.
- Every other platform recompiles the whole generated program on each change. Rust takes 7–9 s on MYGA and 23–26 s on
  VA; Codon 8–14 s and 12–21 s; C++ 1–5 s and 5–31 s.

## Manual steps

**All platforms (shared steps):**
1. Edit `formulas.json`; this was the only file.
2. Run the converter.
3. Run the reference interpreter on the shipped book and copy its output over the inputs folder's
   `results_shipped.bin`. This is a manual step because every checker compares against the files in the inputs folder
   (`run_platforms.Refs`, the models' `check_*.py`); no command makes new expected values for a changed model.
   Without it, every platform's check fails against the old values. The timing book's expected totals
   (`expected_timing.bin`) are also stale after a change; they were not used here.
4. Once per platform and model, not per change: `data-prep` with `PILOT_MODELS` pointing at the model products, then
   `PILOT_DATA` set for every command. This is what the benchmark runner does; by hand it is easy to miss:
   - Julia refuses to run without it ("no prepared data for myga: run ./run.sh data-prep myga OUT first").
   - C++'s default data path (`../modelx-benchmark-toolkit/pilot-package/models` beside the repository) does not exist
     on this machine, and without the variable its `loop-run` and `gpu-build` failed with no message at all.

**Per platform:**

| platform | extra manual step | what went wrong without it |
|---|---|---|
| cpp | `loop-build f32` (and `loop-build f64`) before `gpu-build`. Its `gpu-build` reuses the existing binary if one is there (`ensure` only tests that the file exists; there is no stamp) | **Change A: `gpu-build f32` reported `ok: true` in 0.16 s on the binary from before the change, and `gpu-run f32` produced the unchanged model's results with `ok: true`.** Only the f32 precision test caught it: expenses off by 32% in month 111, cash-flow sums off by 18%. An f64 GPU run after a forgotten `loop-build f64` would be stale in the same way. The failed run is kept in `json/A/myga/stale/` |
| rust | none: every build is stamped and rebuilt on a schedule change | — |
| codon | none | — |
| julia | none | — |
| dotnet | none | — |

## Change C: the error report

| platform | loop f64 (CPU) | GPU f64 | GPU f32 | process exit / ok |
|---|---|---|---|---|
| reference interpreter | `{"policies_with_errors": 2, "first_error": {"policy": 8, "flags": 2, "cell_id": 0}}` | | | exit 0 |
| cpp | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | exit 0, ok true |
| rust | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": null}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": null}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": null}` | exit 0, ok true |
| codon | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | exit 0, ok true |
| julia | `{"first_cell_id": null, "first_policy": 8, "flags": 2, "policies": 2}` | `{"first_cell_id": null, "first_policy": 8, "flags": 2, "policies": 2}` | `{"first_cell_id": null, "first_policy": 8, "flags": 2, "policies": 2}` | exit 0, ok true |
| dotnet | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | exit 0, ok true |

What the reports show:

- **Does the run report the error?** Every platform reports it, on CPU and on GPU, in f64 and f32. They agree:
  - 2 policies;
  - flag 2 = DIV0;
  - first policy 8;
  - the same as the reference interpreter.
  CPU and GPU give the same first policy everywhere.
- **The run still counts as a success.** No platform prints a message: the report is only the `errors` object in its
  JSON result line. The process exits 0 with `ok: true`, by design ("a flag never stops the policy"). The f64 check
  also passes, because the expected values come from the interpreter, which applies the same rule.
- **Which Cell and which month: no platform says.** Per the spec, `err_cell` is set only by a `raise` statement (RAISE
  flag); DIV0, INDEX, POW, HIST and the rest record no Cell and no month. C++, Codon, .NET and the interpreter report
  `first_cell_id: 0` for "none"; Rust and Julia report `null`. To find the Cell you have to search the formulas for
  divisions, or evaluate policy 8 month by month in the interpreter.
- **The outputs of the failing policies.** By the spec's rule, `div_checked` with a zero divisor gives 0.0, and
  evaluation continues. So `expense_year_load` is 0 for policies 8 and 9 in every month, and their 16 outputs are
  bit-identical to the unchanged model's: plausible numbers with no NaN and no zeros to give them away.
  - Every platform matches the interpreter on these policies: f64 within 1.2e-10, bit-equal for Julia and .NET loop;
    f32 within its precision, at most 0.5 absolute on values in the thousands.
  - Only the flags show anything is wrong.

## A change that breaks a writing rule (the converter, shared by all platforms)

- **A look-ahead with no feedback is accepted.** `expenses` reading `pols_if(t + 1)` was scheduled by delaying the
  readers one month (2 delayed cells), as rule 2 allows. A `pols_lapse` reading `pols_if(t + 1)` was also accepted (5
  delayed cells): only the output `pols_decr` reads `pols_lapse`, and the in-force chain applies the rates itself. The
  interpreter ran that schedule without errors.
- **A real cycle is rejected.** `av_pp(t)` reading `av_pp(t + 1)` (`… + 0.0 * av_pp(t + 1)`, diff in `diff-LOOK3.txt`)
  made the converter stop, exit 1, in 0.15 s, with a Python traceback ending in:

  ```
  RuntimeError: not schedulable: av_pp: reads a later month on a cycle of references across months (no delay of the readers can order it)
  ```

  It names the Cell and the reason, but not the line or the month offset.
- **The converter leaves the old schedule on failure.** It raises before writing, so `schedule/myga.json` stays the
  previous good one. A back-end build after a failed conversion therefore builds and verifies the last good model
  without complaint; only the converter's exit code says the edit did not go through.

## Files

- `diff-A.txt`, `diff-B.txt`, `diff-C.txt`, `diff-LOOK.txt`, `diff-LOOK2.txt`, `diff-LOOK3.txt`: the formula diffs.
- `tables.md`: the tables above, as generated.
- `json/<run>/<model>/`: every step's record. Runs:
  - `base`, `base2`: the warm-up, the second pass with data-prep;
  - `A`, `B`, `C`: the changes;
  - `LOOK*`: the converter attempts.
  Each record holds the command's JSON line, wall seconds, check results and stderr tail.
- `scripts/`:
  - `mkscratch.sh`: the scratch tree;
  - `change.py`: the edits;
  - `ct.py`: the timed steps and checks;
  - `chg.sh`, `warm.sh`, `warm2.sh`, `cppfix.sh`: the drivers;
  - `ctsum.py`, `cview.py`, `cview2.py`: the tables and the C analysis.
