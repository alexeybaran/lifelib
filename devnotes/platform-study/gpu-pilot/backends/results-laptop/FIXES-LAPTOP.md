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

## Fix 4. Mojo GPU: DV01 fixed (host memory lifetime); ULSG traced to FMA contraction, not fixed (decision needed)

**Back end replaced.** `backends/mojo` is now toolkit `pilot/mojo` e3c646ed (path `pilot/mojo/gpu-backend/mojo`),
as instructed. It was fetched through Windows Git, so the credential manager answered and no credential passed
through this session. The change from 6f81a68f covers 10 files:
- the investigation switches `PILOT_GPU_CONTRACT`, `PILOT_GPU_MATHGUARD` and `gpu-mathtest`;
- `tools/cmp_runs.py`;
- the DV01 item kernel's write bound `t0 < V.T`.

Its telemetry opt-outs are unchanged, and nothing in it reaches the network. The old copy (with its `build/`) is
kept outside the repository. Its failing GPU outputs and journal records are in `before-fixes/fix4-mojo/` (large
files gzipped). The installed `.toolchain/` (gitignored) was moved into the new copy. `ASSEMBLED.md`: the Mojo row
and line.

**a. `./run.sh gpu-mathtest f64` / `f32` on the RTX 3070** (default build; the CPU execution's figures from the
back end's REPORT.md in brackets):

| function | worst error f64 (units of 2^-53) | f64 above 4 units | device_vs_cpu f64: differ / max rel | worst f32 (units of 2^-24) | device_vs_cpu f32: differ / max rel |
|---|---|---|---|---|---|
| pow (10,000) | 9.18 [1.98] | 283 | 3,262 / 1.0e-15 | 9.80 [7.7], at a subnormal float32 result | 2,849 / 5.8e-07 |
| expm1 (12,001) | 2.00 [2.00] | 0 | 110 / 2.2e-16 | 1.92 [1.99] | 67 / 1.2e-07 |
| log1p (12,000) | 2.00 [1.99] | 0 | 2,071 / 2.2e-16 | 2.00 [1.93] | 1,462 / 1.2e-07 |

The device's f64 pow is 4.6 times less accurate than the same code on the CPU. That is information here; see c and d.

**b. Default build (e3c646ed), clean, through the runner.** The same failures as the original run:
- ULSG shipped f64: FAIL, 100,605 of 102,195 within, max relative 5.4e-03.
- ULSG 100,000 and 1,000,000 f64: FAIL (10,445 of 11,355).
- DV01 shipped f64: FAIL (device-order total 71.1). DV01 twins1050 f64: FAIL (device-order total 2.2e3).
- So the out-of-bounds bound in e3c646ed is not the cause (as its REPORT.md expected).

**c. `gpu-check-cpu` (the kernels' code on the CPU) and `tools/cmp_runs.py`, device against CPU.** The CPU execution
passes the checker on DV01 shipped and twins1050.

DV01 shipped:
- `liability_pv` differs in exactly one value, policy 0, close 0, base curve: device 4.42457324652943e-310 against
  8001.664105306217. That pattern is a heap pointer, which an allocator writes into the first bytes of a block it
  has freed.
- That value made all 12 DV01 values of close 0 wrong. The device-reduced totals of close 0 and one CS01 value were
  wrong too.

DV01 twins1050:
- `liability_pv.bin` was all zeros, yet `dv01.bin`, summed on the host from the same buffer, equalled the CPU's.
- So the report read the per-policy values before they were overwritten, and the file was written from memory
  that had been freed in the meantime.

ULSG shipped:
- Device and CPU part in two policies only (0 and 4), from month 0 or 3: claims_lapse, av_pp, sg_pp,
  mth_deduction_forgone_pp and net_cf, at most 5.7e-04 relative.
- That looks like a rounding (round_n) decision going the other way, not garbage.

**DV01 fault and fix.** `backends/mojo/drv/dv01_gpu.mojo`, `gpu()`. The host copies of the device outputs (`hlp`,
`hproj`, `htlp`, `htcf`, `herr`, `hierr`) are `List`s. `report()` and `err_fields()` got raw pointers to them
(`unsafe_ptr().unsafe_origin_cast[MutUntrackedOrigin]()`), which carry no origin. So Mojo's ASAP destruction freed
the lists right after the pointers were taken, and the report read (and its own allocations reused) freed memory.
The CPU execution (`emu`) keeps its buffers in never-freed `shared_*` memory, which is why it passed.

Change, lines 553-564: `_ = hlp^` and the same for the other five lists, after `err_fields`, so the lists live until
the report and the error summary are done. No device code, arithmetic or output changed. The single-level driver
(`gpu_main.mojo`) uses its output lists directly in `write_file`, so its outputs are not affected. Only its
`host_err` is read the same way, and that feeds the error summary alone; it is left as it is.

The orig mapping, suspected first, is right: device rows are written at `orig[n]` in both the device and the CPU
code, and with the fix the device's per-policy values equal the CPU's.

**DV01 rerun** (clean build: the runner removed `backends/mojo/build`). `--forget '"gpu-(build|run)", "dv01"'`, then
`--platforms mojo --models dv01 --parts loop,gpu,precision --only '^gpu-(build|run) dv01' --no-report`, then
`--recheck`.

**DV01 check.**

| cell | before | after |
|---|---|---|
| shipped f64 | FAIL (dv01 24/36, device-order total 71.1) | pass, device-order total 2.4e-13 |
| twins1050 f64 | FAIL (liability_pv 0/40,950, device-order total 2.2e3) | pass, device-order total 1.6e-11 |
| 10,500 f64 (fix 6's check against the others) | FAIL | pass: dv01, cs01 36/36, liability_pv 409,500/409,500 |
| precision gpu shipped f32 against the reference f64 | FAIL (ratio 39,871) | PASS (0.378) |
| precision gpu twins1050 f32 against the reference f64 | FAIL (ratio 2.74) | PASS (0.395) |
| device against the CPU execution, twins1050 f64 | liability_pv 40,950 of 40,950 differ | 0 differ (max rel 2.9e-16); dv01, cs01 0 differ |

**d. ULSG, each switch in its own build folder** (`results-laptop/mojo/tmp/ulsg/item4/build-*`, gitignored), f64,
judged by the runner's `verify`:

| build | shipped | 100,000 |
|---|---|---|
| default | FAIL: 100,605/102,195, max rel 5.4e-03 | FAIL: 10,445/11,355, max rel 4.1e-03 |
| `PILOT_GPU_SORT=0` | identical to default | identical to default |
| `PILOT_GPU_MATHGUARD=1` | identical to default | identical to default |
| `PILOT_GPU_CONTRACT=off` | pass: 102,195/102,195, max rel 4.5e-14 | pass: 11,355/11,355, max rel 6.5e-14 |

With contraction off, the device's ULSG shipped output equals the CPU execution's in all 102,195 values (cmp_runs, 1e-10).

The f32 figures of the contract=off build, against the reference f64 (the precision sub-tests):
- monthly totals 3.5e-05;
- state per policy 1.29e-04, as the other back ends (about 1.3e-04);
- discrete outcomes 0 differing.

The default f32 is at 4.1e-03 on monthly totals (ratio 4.11, FAIL).

Kernel time at 100,000 (3 reps, best):
- f64: default 0.243 s, contract=off 0.295 s (+21%);
- f32: 0.108 s both.

**ULSG cause.** FMA contraction in the model code on the device. It is not the book order, and not the exact
products of the maths library (`MATHGUARD` protects those and changes nothing). The fused multiply-adds move a
value in policies 0 and 4 by the last bits. A rounding decision (round_n) then goes the other way, and the difference
carries through the projection: 5.4e-03 relative at worst on the shipped book. MYGA, VA and DV01 pass with
contraction on.

**Not fixed: a decision for the coordinator.** Mojo's GPU default is the compiler's contraction, by the rules (R2:
"the compiler's contraction"; the build record's fp says "contract=fast (FMA fusion on), no fast-math"). Building
ULSG, or the whole Mojo GPU form, with `--fp-mode contract=off` would make ULSG pass, at +21% kernel time in f64.
That is a change to the platform's declared build mode, not a correction within it. So it is left at its default,
and the ULSG GPU cells stay FAIL (shipped, 100,000 and 1,000,000 f64; precision gpu shipped f32 against the
reference f64). No device maths was rewritten.

Mojo now: loop/GPU checks 44/47 (the three ULSG GPU f64 cells), precision 14/15, recursive 12/12.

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

The Mojo GPU DV01 10,500 cell is now counted as a failing check (Mojo: 41/47). After fix 4 it passes: dv01, cs01
36/36 and liability_pv 409,500/409,500.

## Fix 7. Mojo GPU form built with contraction off (coordinator's decision A); latent pointer fault in gpu_main.mojo

**Fault.** With contraction on (`contract=fast`, Mojo's default), fusion in the model code flips round_n in ULSG
policies 0 and 4 on the device, and ULSG f64 fails its checks (fix 4, d). The other back ends pass with contraction
on. The setting is per platform and must not depend on the model.

**Change.**
- `backends/mojo/adapter.py`, `gpu_fp()`: `--fp-mode contract=off` is now the declared setting of every Mojo GPU
  build (all four models; kernels and their host code). `PILOT_GPU_CONTRACT=fast` (or `on`) is the switch back to the
  old behaviour. The build record's `fp` says "contract=off, no fast-math". `gpu_mathtest` writes to
  `mathtest/<prec>_nofma` or `<prec>_fma`. The PTX check's note names the setting. The comment block on the
  settings says so.
- `backends/mojo/drv/gpu_main.mojo`, `gpu()`, after the RESULT print: `_ = host_err^`. `err_summary` read
  `host_err` through an origin-less pointer, the pattern that freed the DV01 lists (fix 4). Here it fed the error
  summary only and was not seen to misbehave; fixed the same way.
- The CPU loop form is unchanged (contraction on).

**gpu-mathtest on the RTX 3070**, worst error in units of the last place, and device against the CPU execution of
the same code (values that differ):

| function | f64 off | f64 on | f64 on + maths guard | f32 off | f32 on | f32 on + maths guard |
|---|---|---|---|---|---|---|
| pow | 1.98 (0 differ) | 9.18 (3,262) | 1.98 (1) | 7.66 (0) | 9.80 (2,849) | 7.66 (0) |
| expm1 | 2.00 (0) | 2.00 (110) | 2.00 (0) | 1.99 (0) | 1.92 (67) | 1.99 (0) |
| log1p | 1.99 (0) | 2.00 (2,071) | 1.99 (5) | 1.93 (0) | 2.00 (1,462) | 1.93 (0) |

"Maths guard" is `PILOT_GPU_MATHGUARD=1`: contraction on, but the exact products of the double-double / float-float
arithmetic (`rt.mojo` `_two_prod`, `_tp32`: `p = a*b`, `e = fma(a, b, -p)`) are explicit `mul.rn`.

**pow, explained.** With contraction off, the device pow is back at 1.98 ulp (f64) and equal to the CPU execution in
every value. The 9.18 ulp with contraction on comes from the error-free product: the compiler fuses `p = a*b` into
the following addition, so the sum no longer uses the rounded `p` that `e` is the exact error of, and the
double-double carries a wrong low part. Protecting only those products (maths guard) gives 1.98 again. The f32 pow's
7.66 ulp is the same with contraction off and on the CPU (the back end's REPORT.md gives 7.7 for the CPU); it is a
property of the float-float pow, not of the device. Maths guard alone did not fix ULSG (fix 4, d): ULSG's failure is
contraction in the model code, which only `contract=off` removes. No maths was rewritten.

**Rerun.** Old journal records in `before-fixes/fix7-mojo-contract/` (the outputs of the contraction-on runs are
kept from fix 4 in `before-fixes/fix4-mojo/` and were overwritten here). `--platforms mojo --forget '"gpu-(build|run)"'`,
then `--platforms mojo --parts gpu,precision --only '^gpu-(build|run) ' --no-report`: a clean build (the runner
removed `backends/mojo/build`, 8.8 MB), every Mojo GPU build and run of phase 1 and phase 3 (not the labelled extra),
and the precision tests. Then `--recheck`.

**Check.**
- f64 checks, all pass: MYGA shipped, 100,000, 1,000,000; ULSG shipped, 100,000, 1,000,000 (was FAIL); VA shipped,
  100,000, 1,000,000; DV01 shipped, twins1050, and 10,500 against the other back ends.
- f32 against the reference f64: MYGA 2.2e-05 / 1.5e-05, ULSG 1.3e-04 / 2.4e-05 (was 4.1e-03), VA 7.6e-04 /
  9.5e-05, DV01 1.6e-01: the other back ends' figures.
- Precision tests: all 15 PASS; ULSG GPU f32 against the reference FAIL (4.11) -> PASS (0.129).
- Mojo now: loop/GPU checks 47/47, precision 15/15, recursive 12/12.

The timed cells of this rerun are superseded by the phase 3 rerun (decision C). The contraction cost is measured
there as a labelled extra.

## Fix 8. Runner: GPU calibration in f32 and f64, repeated when off; calibrated partial reruns (decision B)

**Fault.** The phase 3 drift calibration ran in f32 only (cpp, MYGA, 100,000). Mojo's GPU f64 cells in the
original run were 20% to 36% slower than the same binary an hour later, while the f32 calibration read +2.0% just
after them (`REPORT.md`, "Which numbers come from reruns"). So an f64 slowdown was invisible. A calibration that read
high (+24.7% after cpp) was recorded once, with nothing to show whether the GPU was still in that state for the next
platform.

**Change.** `backends/runner/run_platforms.py`:
- `Runner.calibrate(label, gpu, prec)`: the GPU calibration in f32 (`calibration/gpu`, as before) or f64
  (`calibration/gpu-f64`); drift keys `gpu cpp myga 100000 f32` and `... f64`. It returns the best seconds and the
  first of its series.
- `main`, `calibrate(ph, label)`: in phase 3 both precisions run at the start of the phase (before the first
  platform), after every platform, and at the end. If one is more than 5% off the first of its series
  (`CAL_REPEAT_OFF`), the runner waits 60 s (`CAL_REPEAT_WAIT_S`) and repeats it once before the next platform. Both
  are recorded, the repeat labelled "..., repeated after 60 s". The CPU calibration of phase 2 follows the same rule.
- `calibration_ready(a, gpu, prec)`: checks for cpp's MYGA GPU build in the precision asked.
- `calibration_plan`: the phase 3 prediction allows for the two calibrations.
- `--calibrate LABEL` (with `--no-report`): a partial rerun runs the calibration as a full run does and records it in
  `drift-LABEL.json`, beside the run's own `drift.json`. `--recheck` shows each such series in the Drift table as
  "LABEL: <calibration>".
- `EXTRAS`: Mojo with `PILOT_GPU_CONTRACT=fast` (contraction on, the old behaviour) on ULSG 1,000,000, f64 and f32,
  a labelled extra that measures the cost of fix 7's setting.
- The docstring describes the calibration and the new extra.

**Check.** The runner compiles, and `--predict` plans the phase 3 rerun with both calibrations. The calibrations
themselves run in the phase 3 rerun (fix 9).

## Fix 9. Clean rerun of phase 3 (GPU) on the final code, all seven platforms (decision C; no code changed)

**Fault.** The original phase 3 ran before fixes 3, 4 and 7. Mojo's GPU form now has a different declared setting
(contraction off). The original run's GPU calibration read +24.7% after cpp, with no f64 calibration and no repeat.
So its GPU timings could not stand as the result of record.

**What was rerun.**
- Conditions, read from Windows before the start: on mains (battery status 2), AC overlay Best performance. The
  owner closed other programs first.
- `--forget '"gpu-build"|"gpu-run", "[a-z0-9]+", "(100000|1000000|twins1050|10500|35000)"|^\["extra-'
  --why "laptop fix 9: clean phase 3 rerun"` marked 218 journal records: the GPU builds of all seven platforms, every
  phase 3 GPU run, and every labelled extra.
- Then `run_platforms.py --stage full --platforms julia,rust,dotnet,codon,mojo,cpp,jax --parts gpu,precision,extras
  --only '^(gpu-run \S+ (100000|1000000|twins1050|10500|35000) |extra )' --no-report --calibrate phase3-rerun
  --toolkit-python ~/claude/py313-venv`, then `--recheck`.
- 2026-12-11, 03:03 to 03:47 UTC. 43.4 min: GPU builds 9.5 min (8.0 predicted), phase 3 33.9 min (30.5 predicted).
  Exit 0, no failed command.
- Same cells as the original phase 3: every GPU cell at 100,000 and 1,000,000 policies (DV01 twins1050, 10,500,
  35,000), the labelled extras (unsorted order per platform, Rust libm maths, .NET hoist, JAX memo and sort), the GPU
  precision tests, and fix 8's new Mojo `PILOT_GPU_CONTRACT=fast` extra. JAX GPU f64 at 1,000,000 was skipped by
  prediction again (62, 46 and 78 s), as in the original run.
- Phases 1 and 2 were not rerun. The GPU precision tests read the shipped-book GPU outputs from phase 1 (the
  original run's; Mojo's from fix 7).
- Side effect of the clean start: the runner removed each platform's build folders before building, and for Codon,
  Mojo and JAX that folder holds the loop builds too. Only the GPU builds were rebuilt (and the loop builds of the
  .NET and JAX loop extras, restored after them). A later loop rerun on those platforms must `--forget` their loop
  builds first. The loop results of record are unaffected.

**Archive** (`before-fixes/original-phase3/`):
- `journal-records/<platform>.jsonl`: the original phase 3 journal records (julia 28, rust 34, dotnet 40, codon 28,
  mojo 28, cpp 28, jax 35);
- `drift.json`: the original run's drift series;
- `totals/`: the original GPU totals (49 folders), moved out of `totals/`;
- `dv01/<platform>/gpu-<prec>/<book>/`: the original GPU DV01 sensitivities;
- `phase3-original.tsv`: every original phase 3 cell with its time, check and start.

**The GPU result of record** is now this rerun: `results-full.json`, `summary-full.md` and `REPORT.md` take every
GPU cell at 100,000 and 1,000,000 policies, and every labelled extra, from it. `totals/<platform>/<model>/*gpu-*` hold
its totals (93 files copied), and `totals/SHA256SUMS` is regenerated (139 files). Its calibrations are in
`drift-phase3-rerun.json`.

**Calibrations** (cpp, MYGA, 100,000, best of 3; change against the first of each series):

| when | original f32 s | change | rerun f32 s | change | rerun f64 s | change |
|---|---|---|---|---|---|---|
| phase 3 start | 0.0673 | +0.0% | 0.0685 | +0.0% | 0.2662 | +0.0% |
| after julia | 0.0666 | -1.0% | 0.0684 | -0.3% | 0.2658 | -0.2% |
| after rust | 0.0689 | +2.3% | 0.0691 | +0.8% | 0.2693 | +1.2% |
| after dotnet | 0.0690 | +2.5% | 0.0688 | +0.3% | 0.2690 | +1.0% |
| after codon | 0.0682 | +1.4% | 0.0695 | +1.4% | 0.2716 | +2.0% |
| after mojo | 0.0686 | +2.0% | 0.0696 | +1.5% | 0.2877 | +8.1% |
| after mojo, repeated after 60 s | - | - | - | - | 0.2729 | +2.5% |
| after cpp | 0.0839 | +24.7% | 0.0839 | +22.4% | 0.2694 | +1.2% |
| after cpp, repeated after 60 s | - | - | 0.0690 | +0.7% | - | - |
| after jax | 0.0713 | +6.0% | 0.0695 | +1.4% | 0.2706 | +1.6% |
| phase 3 end | 0.0714 | +6.1% | 0.0696 | +1.5% | 0.2696 | +1.3% |

The "after cpp" f32 reading repeats in the rerun (+22.4%) and is gone 60 s later (+0.7%). The f64 calibration does
not rise at the same moment (+1.2%). Likely cause, not proven: cpp's labelled extra (`PILOT_GPU_UNSORTED=1`, MYGA
1,000,000 f32) rebuilds cpp's MYGA GPU f32 binary, with the switch and then without. That is the f32 calibration's own
binary, so the "after cpp" calibration is the first run of a freshly built binary.

**Cells that differ from the original by more than 10%** (24 of 126 compared; calibrations as best s and change
against the first of the series):

| platform | model | book | prec | original s | rerun s | change | original calibration f32 after the platform | rerun calibration f32 after | rerun calibration f64 after |
|---|---|---|---|---|---|---|---|---|---|
| julia | myga | 1000000 | f64 | 2.7125 | 3.0882 | +13.9% | 0.0666 (-1.0%) | 0.0684 (-0.3%) | 0.2658 (-0.2%) |
| julia | myga | 1000000 | f32 | 0.6453 | 0.5369 | -16.8% | 0.0666 (-1.0%) | 0.0684 (-0.3%) | 0.2658 (-0.2%) |
| dotnet | va | 100000 | f32 | 0.5269 | 0.4036 | -23.4% | 0.0690 (+2.5%) | 0.0688 (+0.3%) | 0.2690 (+1.0%) |
| dotnet | va | 1000000 | f32 | 5.3543 | 4.1748 | -22.0% | 0.0690 (+2.5%) | 0.0688 (+0.3%) | 0.2690 (+1.0%) |
| mojo | myga | 100000 | f64 | 0.3199 | 0.4174 | +30.5% | 0.0686 (+2.0%) | 0.0696 (+1.5%) | 0.2877 (+8.1%), 0.2729 (+2.5%) |
| mojo | myga | 1000000 | f64 | 3.8304 | 4.4070 | +15.1% | 0.0686 (+2.0%) | 0.0696 (+1.5%) | 0.2877 (+8.1%), 0.2729 (+2.5%) |
| mojo | ulsg | 1000000 | f64 | 3.4279 | 4.3219 | +26.1% | 0.0686 (+2.0%) | 0.0696 (+1.5%) | 0.2877 (+8.1%), 0.2729 (+2.5%) |
| mojo | dv01 | 10500 | f64 | 2.7306 | 3.3415 | +22.4% | 0.0686 (+2.0%) | 0.0696 (+1.5%) | 0.2877 (+8.1%), 0.2729 (+2.5%) |
| cpp | myga | 100000 | f64 | 0.3037 | 0.2684 | -11.6% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | myga | 1000000 | f64 | 3.5468 | 2.7146 | -23.5% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | myga | 100000 | f32 | 0.0790 | 0.0695 | -12.1% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | myga | 1000000 | f32 | 0.8116 | 0.6596 | -18.7% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | ulsg | 100000 | f64 | 0.2964 | 0.2104 | -29.0% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | ulsg | 1000000 | f64 | 3.4624 | 2.1121 | -39.0% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | va | 100000 | f64 | 0.7816 | 0.6387 | -18.3% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | va | 1000000 | f64 | 9.9379 | 8.0798 | -18.7% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | va | 100000 | f32 | 0.3579 | 0.3171 | -11.4% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | dv01 | twins1050 | f64 | 0.1923 | 0.1427 | -25.8% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | dv01 | 10500 | f64 | 2.2235 | 1.8256 | -17.9% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| jax | myga | 1000000 | f32 | 2.0562 | 2.3124 | +12.5% | 0.0713 (+6.0%) | 0.0695 (+1.4%) | 0.2706 (+1.6%) |
| jax | ulsg | 100000 | f32 | 0.3773 | 0.4288 | +13.7% | 0.0713 (+6.0%) | 0.0695 (+1.4%) | 0.2706 (+1.6%) |
| jax | dv01 | twins1050 | f32 | 0.4159 | 0.4725 | +13.6% | 0.0713 (+6.0%) | 0.0695 (+1.4%) | 0.2706 (+1.6%) |
| jax | dv01 | 35000 | f32 | 6.4050 | 5.1243 | -20.0% | 0.0713 (+6.0%) | 0.0695 (+1.4%) | 0.2706 (+1.6%) |
| jax | myga PILOT_JAX_MEMO_ALL=1 | 100000 | f32 | 0.2151 | 0.2379 | +10.6% | 0.0713 (+6.0%) | 0.0695 (+1.4%) | 0.2706 (+1.6%) |

- cpp: 11 cells faster by 12% to 39%. The calibration just before cpp's original cells read +2.0%, so the
  calibrations do not explain this.
- Mojo f64: 15% to 30% slower; that is fix 7's contraction-off setting (the original run had contraction on).
- The others (julia MYGA, dotnet VA f32, JAX): not investigated.

**Check.** `--recheck` after the rerun:
- julia, rust, dotnet, codon, mojo, cpp: loop/GPU checks 47/47, precision 15/15, recursive 12/12;
- jax: 44/44, 16/16;
- the DV01 cross checks (fix 6): all True;
- no errors.

The only failing check is the labelled extra Mojo `PILOT_GPU_CONTRACT=fast` ULSG 1,000,000 f64, as expected. Its
cost: f64 4.322 s off against 3.045 s on (+42%), f32 1.064 s against 1.079 s (-1.3%).
