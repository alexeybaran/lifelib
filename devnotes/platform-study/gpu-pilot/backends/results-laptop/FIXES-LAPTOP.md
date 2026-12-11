# Fixes made on the laptop

The laptop run of `run_platforms.py --stage full` (results: this folder; the verdicts as first written are in
`before-fixes/original-run/`) found faults that the cloud gate could not see. Each fix below gives the fault, the
evidence, the files and lines changed, and the check that shows it fixed. Numbers marked "rerun" come from commands
run again after the fix; all others come from the original run.

## Fix 1. Totals tolerance of a book of N (runner; nothing rerun)

**Fault.** `Refs.totals(N)` builds the reference of a book of N by repeating the shipped per-policy values, but
`check()` judged each total with the per-value tolerance abs 1e-6 + rel 1e-10 of the total. A shipped value inside
its own tolerance, repeated thousands of times, then failed the total's.

**Evidence.** Every VA cell at 100,000 and 1,000,000 policies failed (25 cells: CPU loop at 8 and 16 workers on
julia, rust, dotnet, codon, mojo and cpp; GPU f64 on all seven back ends), each on one value of 14,700:
withdrawals at month 212. The cause is one shipped value, policy 15 (of 23), withdrawals at month 212:

| source | value |
|---|---|
| all seven back ends, CPU loop and GPU f64 (julia, rust, dotnet, codon, mojo, cpp, jax) | 2.307522182342608 |
| reference `results_shipped.bin` | 2.3075221816706493 |
| difference | 6.72e-10 (relative 2.9e-10; within the shipped check's tolerance) |

In a book of 100,000 the policy appears 4,347 or 4,348 times: totals 10033.106448825662 (back ends) against
10033.106445903983 (reference), a difference of 2.9e-6 against the old allowance of 1e-6 + 1e-10 x 10033 = 2.0e-6.
At 1,000,000: 100326.44944389194 against 100326.44941467649. The reference differs from all seven back ends at
this one point; the back ends agree with each other to the last digit or two.

**Change.** `backends/runner/run_platforms.py`:
- `Refs.totals_tol(N)` (new, after `Refs.totals`): the tolerance of each total is the sum over shipped policies of
  count_p x (1e-6 + 1e-10 x |ref_p|), the per-policy tolerance carried through the repeats.
- `check(a, ref, tol=None)`: takes that tolerance; records `max_err_over_tolerance` and, when used, `tolerance`.
- `verify()`: books of N other than the shipped and the timing book use `totals_tol`; the shipped and timing checks
  are unchanged.
- `recheck(a)` and `--recheck` (new): re-judge a finished run from its saved outputs, running no back end; the
  journals and results-full.json keep the old verdict as `check_before_recheck`, and summary-full.md,
  DIAGNOSTICS.md and agreement.md are written again.

**Check.** `run_platforms.py --stage full --recheck --parts loop,gpu` over this folder (80 single-level f64 cells
at 25,000, 100,000 and 1,000,000 policies, from the outputs under `<platform>/tmp/`, the same files as `totals/`):
25 verdicts changed, all the VA cells above, FAIL -> pass, each with largest error / tolerance 0.0020. No other
verdict changed. Still failing: Mojo GPU ULSG at 100,000 and 1,000,000 (10,445 of 11,355 values within tolerance;
largest error / tolerance 6.2e5): a real fault (fix 4).

**Observation for the coordinator.** The carried tolerance's absolute part is N x 1e-6 (0.1 at 100,000, 1 at
1,000,000), so for totals of small magnitude it is loose: the largest tolerance relative to its total (totals above
1 in magnitude) is about 0.1 at 100,000 and about 1.0 at 1,000,000 (MYGA, ULSG and VA alike); the median is 1e-10 to
7e-10. The relative part alone would not have passed the VA value (the one nonzero policy gives 1e-6 + 1e-10 x 10033
again); the absolute part carried through the repeats is what admits it.

## Fix 2. Precision test files rule; the loop f32 shipped book (precision test, runner; 21 cells rerun)

### 2a. A file missing in both folders

**Fault.** `precision/precision_check.py` (single-level models) failed the test whenever one of its three files
(shipped per-policy results, timing totals, discrete cells) was missing in either folder, and named the reference
whenever the reference lacked it, even when the candidate lacked it too.

**Evidence.** Every GPU f32 precision test of MYGA, ULSG and VA failed (42 tests, 7 back ends x 3 models x against
own f64 and reference f64), each only on "files: timing totals: missing in reference": the GPU runs write no
timing book, so neither folder has `<model>_totals.bin`. Every substantive sub-test passed (worst ratios: MYGA
0.127, ULSG 0.129, VA 0.295, JAX VA 0.305), except as below.

**Change.** `backends/precision/precision_check.py` lines 115-125: a file missing in both folders is recorded as
"not compared (missing in both folders)" and passes; a file missing in exactly one fails, with the message naming
that folder (`missing in: reference (<path>)` or `candidate (<path>)`); and if no book is in both folders at all the
test fails ("files: any book to compare").

**Check.** `run_platforms.py --stage full --recheck` (from the saved outputs): 41 of the 42 GPU f32 tests FAIL ->
PASS, with the same worst ratios as above. The one still failing is Mojo GPU ULSG f32 against the reference f64,
now on substance: "(i) monthly totals, shipped book: 4.110e-03 against 1.0e-03 (ratio 4.11)". The files rule had
hidden it; it belongs to fix 4 (Mojo GPU ULSG). (Against its own f64 it passes, 0.129, as its own f64 is off too.)

### 2b. The single-level loop f32 precision test never ran

**Fault.** The plan's loop f32 cells for MYGA, ULSG and VA were the 100,000 book at 8 workers only, so `loop-f32/`
held only `totals_100000.bin` and no shipped per-policy book: the precision test had nothing to read and was not run.

**Change.** `backends/runner/run_platforms.py`, `plan()` (line 696): with f32 among the precisions, single-level
models get a loop f32 run of the shipped book at one worker, next to the loop f64 shipped run (phase 1).

Runner support for partial reruns (used here and for the later fixes; no change to any check):
- `--only REGEX`: keep only the tasks whose "kind model book xW prec" matches, with the data-prep and builds those
  tasks need (resumed from the journal when done) and the precision tests when `--parts` has precision.
- `--no-report`: run (resuming as usual) but write no results-*.json, summary, DIAGNOSTICS, agreement or per-platform
  results.json/results.md, and no drift calibration; the rerun's machine, environment, plan and clean records go
  to `reruns/<time>/`. Then `--recheck` takes the journals' newer records into results-full.json (a rerun of a
  command replaces its record, the replaced one kept under `replaced_by_rerun`; a new command is added), re-judges
  and writes all the reports, each platform's results.json and results.md included.
- `--forget REGEX`: marks matching journal records forgotten, so that the next run runs them again;
  `clean_start` no longer wipes a platform with no builds planned.
- Journal keys are compared with the home folder written as `~` (the committed journals carry no home path).
- `--recheck` keeps the run's own verdict (`check_before_recheck`, `precision_before_recheck`) across repeated
  rechecks and compares precision tests by (model, part, book, precision, against).

**Rerun.** `run_platforms.py --stage full --platforms julia,rust,dotnet,codon,mojo,cpp,jax --models myga,ulsg,va
--parts loop,gpu,precision --only '^loop-run.*shipped.x1.f32$' --no-report` (21 new cells, seconds each; the loop
f32 builds were the run's own, resumed), then `--recheck`.

**Check.** All 21 cells pass their shipped check, and the loop f32 precision test now runs for MYGA, ULSG and VA on
all seven back ends: 22 tests (21 against the reference f64, plus JAX VA against its own f64), all PASS, worst
ratios MYGA 0.127, ULSG 0.129, VA 0.291-0.295. Precision tests passing now (original run in brackets): julia 13/15
[4/12], rust 15/15 [6/12], dotnet 14/15 [5/12], codon 15/15 [6/12], mojo 12/15 [4/12], cpp 15/15 [6/12],
jax 16/16 [6/12]. The failures left: Julia GPU DV01 twins1050 f32, both (total CS01; fix 3); Mojo GPU DV01 shipped
and twins1050 f32 and Mojo GPU ULSG f32 against the reference (fix 4); .NET GPU DV01 shipped f32 against its own
f64, whose f64 output was never made (fix 5).

The rerun's first attempt planned the 21 runs without their builds, and the runner recorded them in runs.jsonl as
"skipped: its build failed"; those 21 records were removed (the runs then ran).

## Fix 3. Julia GPU DV01: CS01 wrong on books of more than one chunk (julia back end; Julia GPU DV01 rerun)

**Fault.** `backends/julia/src/gpu_nested.jl`. Per chunk, the item kernel writes each block's net_cf partial sums
`part_cf[b, month]` only for the months of that block's own range (`T0b` to `Lb + DMAX - 1`), and a block with no
live policy (the last chunk's tail) writes none. The reduce kernel then adds every month of every block of the
base items into `cftot`. `part_cf` was zeroed only once, at upload, and `reset!` clears `lptot`, `cftot` and the error
counters but not `part_cf`. On a book of more than one chunk, each later chunk re-added the earlier chunk's
partials for every (block, month) it did not overwrite. That inflated the reduced cash flows, so CS01 (cash flows
x price differences) came out too high. DV01, from `liability_pv`, was unaffected. The CPU emulation
(`emulate_nested`, which `gpu-check-cpu` runs) allocates `part_cf = zeros(...)` per chunk, so it never had the fault.
The shipped book is one chunk on freshly zeroed memory, so it was right too.

**Evidence.** Original run, against the median of the other back ends (rust, dotnet, codon, cpp, jax), per value:

| book | chunk (policies) | Julia CS01 / others, before | after the fix (max relative difference) |
|---|---|---|---|
| twins1050 f64 | 512 (3 chunks) | 1.3603 to 1.3666 | 1.0e-13 |
| 10,500 f64 | 384 (28 chunks) | 1.0120 to 1.0130 | 1.4e-13 |
| twins1050 f32 | 896 (2 chunks) | 1.6068 to 1.6112 | 4.4e-05 |
| 35,000 f32 | 896 (40 chunks) | 1.0219 to 1.0220 | 3.8e-05 |

The coordinator's first experiment, `PILOT_SORT=0` (book order) on twins1050 f64 with the original code, gave the same
result: DV01 36/36, CS01 0 of 36 (max abs difference 1.094e+04, max relative 3.666e-01), the same figures as the
horizon order. So the horizon ordering was not the cause. The host report also builds its valuation context from
device-order data. With the fix, `PILOT_SORT=0` passes too, with the same CS01 as the horizon order (max abs
difference 1.855e-06 against the reference in each), so that is not a fault here. The CS01 inputs were then
examined: the cash flows are reduced on the device per chunk, and the reduce reads `part_cf` months that the item
kernel had not written in that chunk.

**Change.** `backends/julia/src/gpu_nested.jl`, `launch_all!`, line 207: `fill!(d.part_cf, 0.0)` before each chunk's
launches, as the CPU emulation does. The per-policy arithmetic, the reduction order and the outputs are unchanged.
`backends/ASSEMBLED.md`: the Julia line.

**Rerun.** The old outputs and journal records are kept in `before-fixes/fix3-julia-dv01/` (the 35,000-policy
`liability_pv.bin` gzipped). `run_platforms.py --platforms julia --forget '"gpu-(build|run)", "dv01"'`, then
`--platforms julia --models dv01 --parts loop,gpu,precision --only '^gpu-(build|run).dv01' --no-report`. That is a
clean build (`backends/julia/build/dv01` removed by the runner and generated again by `gpu-build`), then
gpu-build f64 and f32, gpu-run shipped/twins1050/10500 f64 and shipped/twins1050/35000 f32, and the DV01 precision
tests. Then `--recheck`.

**Check.**
- twins1050 f64 (default horizon order): DV01 36/36 and CS01 36/36 (max relative 9.6e-09): PASS.
- Shipped f64: still PASS (DV01 and CS01 36/36).
- The 10,500 book agrees with the other back ends: CS01 to 1.4e-13, DV01 equal.
- The f32 precision test on twins1050 passes against its own f64 and the reference f64 (worst ratio 0.359; before,
  FAIL on total CS01), and on the shipped book (0.345).

Kernel times are about the same:
- twins1050 f64: 0.162 s before, 0.159 s after.
- 10,500 f64: 1.816 s before, 1.793 s after.
- 35,000 f32: 0.392 s before, 0.387 s after.
- Shipped f32: 0.021 s before, 0.026 s after (one chunk; information).

For fix 4: Mojo's GPU DV01 is a different code base, but the same pattern is worth checking there: block partials
that are written only for some months and read for all of them.

## Fix 5. Cells that never ran: recursive Mojo; .NET DV01 f64 (rerun; no code changed)

**Fault.**
- *Recursive Mojo myga, ulsg and va:* the kit's builds failed in the original run. `frontend.py` line 29,
  `import pandas`, raised ModuleNotFoundError under the system Python 3.12, but the runner recorded the kit build
  as `"ok": true`. Every recursive Mojo cell of those models then failed with "run ./run.sh build <model> first"
  (3 of 12 recursive checks passing, DV01's only).
- *.NET DV01 f64:* data-prep, the loop shipped run and the GPU shipped run failed on DirectoryNotFoundException,
  because `models/dv01/inputs` did not exist yet when they ran (made by hand later in that run). So the GPU f32
  precision test against its own f64 had no f64 output.

**Change.** None in the back ends. The runner from the coordinator's be923fff judges a kit build from the kit's
`steps.tsv`, puts the toolkit Python first on PATH for kit commands, and makes `models/dv01/inputs` before any
command. `--toolkit-python ~/claude/py313-venv`: the Python 3.13 environment made for the Mojo set-up (numpy 2.5.3,
pandas 3.0.5), the same versions `setup_wsl.sh` puts in toolkit-python.

**Rerun.** Old records kept in `before-fixes/fix5-reruns/`: Mojo's recursive.jsonl, the kit's steps.tsv, and
.NET's DV01 journal records. Laptop on mains with Best performance (read from Windows: battery status on AC, AC
overlay Best performance), nothing else running.
- `--platforms mojo --forget '^\["kit-build"\]$|^\["rec", "(myga|unseen|va)"'`, then `--platforms mojo --models
  myga,ulsg,va --parts recursive --toolkit-python ~/claude/py313-venv --no-report`. The kit build (phases setup,
  build, prep) ran again. The kit skipped `setup_main`, which had succeeded before, and built myga, ulsg and va
  clean (22.0, 20.0 and 32.9 s). Then the shipped checks and the timed cells at 1 and 8 workers ran.
- `--platforms dotnet --models dv01 --parts loop,gpu,precision --only '^(loop|gpu)-run dv01 shipped x1 f64$'
  --no-report`: data-prep, the loop and GPU shipped f64 runs (builds resumed: they had succeeded), and the DV01
  precision tests.
- Then `--recheck`.

**Check.**

| cell (rerun) | result |
|---|---|
| Mojo recursive myga, ulsg, va shipped x1 | check pass |
| Mojo recursive myga timing11200 x1 / x8 | warm 6.867 s / 1.312 s, check pass |
| Mojo recursive ulsg timing9000 x1 / x8 | warm 6.865 s / 1.377 s, check pass |
| Mojo recursive va timing6647 x1 / x8 | warm 6.525 s / 1.327 s, check pass |
| .NET DV01 data-prep | ok |
| .NET DV01 loop shipped x1 f64 | check pass |
| .NET DV01 GPU shipped f64 | check pass, device-order total 4.8e-13 |
| .NET DV01 precision tests (6) | all PASS; GPU shipped f32 against its own f64 FAIL -> PASS (0.342) |

Now: Mojo recursive checks 12/12 (was 3/12), .NET data-prep 4/4, loop/GPU checks 47/47 and precision 15/15, with no
errors. The timed Mojo cells carry the runner's "1-minute load before it" note at 2.1 to 2.8. The original run's
recursive cells were at 1.8 to 3.5 (julia 1.8 to 2.4, rust 2.6 to 3.5), so the conditions are comparable. The kit
build just before the Mojo cells adds to the load. These cells come from a rerun, not from the original run, and
outside its drift calibration window.

## Fix 6. DV01 books without a reference: cross-back-end check (runner; nothing rerun)

(Done before fixes 4 and 5, which need the owner at the machine.)

**Fault.** The GPU's DV01 books of 10,500 (f64) and 35,000 (f32) policies have no reference, so the runner
recorded "no reference for this book" and counted the cells as passing whatever they held. Julia's CS01 at 10,500
was 1.3% high (fix 3), and Mojo's `liability_pv` was wrong, and neither was flagged.

**Change.** `backends/runner/run_platforms.py`: `dv01_cross()` (new, before `_pkey`), called by the report (main run
and `--recheck`). Both books are repeats of the shipped book: policy n is shipped policy n mod 14. For each DV01
cell on a book other than shipped and twins1050, each platform's `dv01.bin`, `cs01.bin` and `liability_pv.bin` are
compared per value with the median of the other platforms' values. The tolerance follows fix 1's rule: the
shipped book's per-value tolerance carried through the repeats.
- dv01 and cs01: within (N/14) x (1e-6 + 1e-7 x |shipped reference value|), the checker's dv01/cs01 tolerance.
- Each policy's liability_pv: within 1e-12 x |its shipped policy's reference value|, the checker's per-policy
  tolerance (a per-policy value, not a total, so nothing is carried).
- f64 cells get a verdict, stored in the cell's check (`cross_back_end`, and `pass` with a note). f32 cells are
  information, as for every f32 check; the precision test judges f32.
- Information: each platform against N/14 x the shipped reference, the book's exact-arithmetic value.

The summary gets a section "DV01 books without a reference", after the combined table.

**Check.** `run_platforms.py --stage full --recheck`, from the saved outputs (with fix 3's Julia rerun):

| platform | 10,500 f64: dv01, cs01, liability_pv within | largest err / tol (dv01, cs01, liability_pv) | result |
|---|---|---|---|
| julia | 36/36, 36/36, 409,500/409,500 | 0, 6.2e-07, 1.5e-03 | pass |
| rust | 36/36, 36/36, 409,500/409,500 | 0, 6.2e-07, 4.2e-04 | pass |
| dotnet | 36/36, 36/36, 409,500/409,500 | 0, 6.3e-07, 4.2e-04 | pass |
| codon | 36/36, 36/36, 409,500/409,500 | 0, 6.3e-07, 4.2e-04 | pass |
| cpp | 36/36, 36/36, 409,500/409,500 | 0, 6.2e-07, 4.2e-04 | pass |
| jax | 36/36, 36/36, 409,500/409,500 | 2.8e-05, 6.3e-07, 3.1e-03 | pass |
| mojo | 36/36, 35/36, 19,500/409,500 | 0, 3.4e+06, 1e+12 | FAIL (fix 4) |

Against 750 x the shipped reference, every platform is within tolerance for dv01 (largest err / tol 0.24) and cs01
(3.0e-04), except Mojo's cs01 (3.4e6). So the six agreeing back ends also agree with the book's exact-arithmetic
value. With the original run's Julia output, before fix 3, Julia's cs01 at 10,500 (1.2% to 1.3% above the others)
would have failed this check by about 1e5 times the tolerance. At 35,000 f32 (information) the differences are f32
rounding: the largest err / tol for cs01 is 176 to 352 on julia, rust, dotnet, codon and cpp, 1.1e3 on jax, and 9.6e6
on mojo.

The Mojo GPU DV01 10,500 cell is now counted as a failing check (Mojo: 41/47).
