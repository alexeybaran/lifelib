# cpp (the C/C++ candidate): back-end report

Platform id `cpp`, folder `backends/cpp/`. It replaces the modelx incumbent as a candidate (owner's decision). The
Python-hosted entry `backends/python/` stays as an extra entry: the same kernels under a Python host. It is not a
candidate.

Numbers marked "cloud" were measured on the agent's machine (4 cores, Intel Xeon 2.30 GHz, no GPU) by
`cloud_runs.sh`; their JSON is in `results/cloud/`. The laptop numbers come from the runner.

## Summary

- **No GPU execution was done in the cloud.**
- **No Python at run time.** Each model and precision builds one C++ program, `build/MODEL/PREC/bin/pilot`. It:
  - reads the prepared inputs (`data.json`, `data/*.bin`) and the schedule-derived metadata compiled into it
    (`meta.h`);
  - runs the CPU loop form on OpenMP workers;
  - runs the GPU form through NVIDIA's own C interfaces: NVRTC compiles the generated kernel, the CUDA driver API
    loads it, uploads the book, launches the chunks and the reduction, and copies back;
  - writes the same output files as before.

  Python runs only at build time, as `gen.py` (schedule → `model.h`, `meta.h`), as on every platform. The pilot's
  checkers and precision test are Python scripts of the pilot; `gpu-check-cpu` calls them as external tools.
- Delivered for MYGA, ULSG and VA, each in `f64`, `f32` and `mixed`:
  - **Loop form.** All f64 checks pass, shipped and timing books, 1 and 4 workers.
  - **GPU form, checked without a GPU:**
    - NVRTC → PTX (compute_86);
    - nvJitLink → sm_86 cubin, with registers, stack and spills;
    - the kernel's per-thread code run on the CPU in the GPU's block and reduction order (C++ shim). f64 passes
      every checker; f32 and mixed are judged by the precision test.
  - **Precision tests** (against this back end's own f64), loop and GPU form: all PASS except ULSG f32, which fails
    (iii) at 4.82e-3, as `PRECISION.md` predicts. ULSG mixed passes.
  - **Asset step** in direct style, C++ (`asset/`): checker PASS; warm run 0.041 s on 1 worker.
- **The GPU route is native: `cuda-cpp-native`.** CUDA C++ is this platform's own language. The kernel is the
  generated C/C++ bodies compiled as CUDA C++, and the host is C++ calling NVIDIA's C APIs (NVRTC, CUDA driver).
  There is no foreign host language and no binding layer in between, as there was with CuPy for Python or with
  ILGPU for .NET.
- **Missing:** any run on a GPU (`gpu-run` is written and compiled, not executed; in the cloud it reports that
  `libcuda.so.1` is absent).
- **Stage 2 (DV01)** is done: see the section "Stage 2: DV01" at the end.

## Tool chain

| item | value |
|---|---|
| language and version | C++17 (`-std=gnu++17`), standard library only; the generated model code is in the common subset of C and C++ (plain functions, structs, arrays, one typedef per precision, no templates) |
| CPU compiler and flags (FMA contraction, fast-math) | g++ 13.3.0 (Ubuntu 24.04): `-std=gnu++17 -O3 -march=native -fno-fast-math -fopenmp`. **FMA contraction at GCC's default**: `-ffp-contract=fast` in the GNU dialects, so with `-march=native` on an FMA machine, multiply–add pairs may be fused (BACKEND-SPEC 6a). No fast-math; GCC does not reassociate without it |
| parallel mechanism for W workers | OpenMP threads: `#pragma omp for schedule(dynamic, 1)` over tasks (the shared counter); a task = `clamp(ceil(N/(8W)), 64, 4096)` consecutive policies; per-worker float64 totals added in worker order; W = 1 is a plain loop with no parallel machinery |
| GPU route; library and version | `cuda-cpp-native`: NVRTC 13.0.88 (C API) compiles `kernel.cu` for the device's `sm_XX` to a cubin at run time; the CUDA driver API (`cuModuleLoadData`, `cuLaunchKernel`, `cuMemcpy*`) runs it. Both are loaded with `dlopen`, so the program has no link-time CUDA dependency |
| GPU compiler and FMA setting | NVRTC 13.0.88: `--gpu-architecture=compute_86` (check) or `sm_<device>` (run), `-std=c++17`. **FMA contraction at NVRTC's default** (`--fmad=true`); no fast-math options (`--use_fast_math` not given). nvJitLink 13.0.88 assembles the sm_86 cubin for the check |
| CUDA version needed; driver-only or Toolkit | driver supporting CUDA 13.0 or newer (WSL2: the Windows driver). No Toolkit: NVRTC and nvJitLink come from NVIDIA's wheels, used only as a download source by `setup.sh` (or from NVIDIA's WSL-Ubuntu repository, `cuda-nvrtc-13-0`) |
| `pow` used (CPU, GPU) | CPU: glibc `pow`/`powf`; GPU: CUDA's `pow`/`powf`; behind `pyrt.h`'s error-flag checks (section 7 flags stay as written) |
| `round` | native (BACKEND-SPEC 6a): `round(x, n)` = `nearbyint(x·10ⁿ)/10ⁿ` (half to even; n ≤ 22); `round(x)` = `nearbyint`. Integer `//` and `%` are Python's (floor) |
| how the code is produced, and its size | `gen.py` (460 lines, Python standard library, build time) writes `model.h` (MYGA 1,967, ULSG 1,734, VA 4,339 lines) and `meta.h` per model and precision. Hand-written: the host 1,082 lines (`host/pilot.cpp` 491, `common.h` 258, `cudadyn.h` 226, `json.h` 107); the runtime 237 (`pyrt.h` 166 built-ins, `kernel_driver.cuh` 71 GPU driver); `run.sh` 60, `setup.sh` 65 |

**Depends on, at build time:** g++ (13.3 used) with libgomp; python3 (standard library only) for `gen.py`.
**At run time:** the host program; libstdc++, libgomp, libm, libc; for the GPU commands `libnvrtc.so.13` (with
its builtins library) and `libcuda.so.1`; for `gpu-check-cpu`, also `libnvJitLink.so.13`, plus python3 with NumPy
for the pilot's checkers (not part of the back end).

**Build times per model (cloud):** generate 0.04–0.07 s; compile 3.9–4.1 s (MYGA, ULSG), 4.9–5.2 s (VA); link
0.06–0.07 s. NVRTC to PTX: MYGA 1.2–1.4 s, ULSG 0.5 s, VA 6.1–6.4 s.

## Correctness (cloud)

### Loop form (cloud CPU, 4 cores; timing book; best of 3 after a warm-up)

| model | precision | build s (generate + compile + link) | shipped check (1 worker) | timing check (4 workers) | 1 worker s | 4 workers s | policies/s (4) |
|---|---|---|---|---|---|---|---|
| myga | f64 | 0.05 + 4.1 + 0.07 | PASS, 110874/110880 bit-eq | PASS, 2965/7920 bit-eq | 0.755 | 0.203 | 55,109 |
| myga | f32 | 0.05 + 4.1 + 0.06 | FAIL (f64 tolerance; see the precision tests), 54971/110880 bit-eq | FAIL (f64 tolerance; see the precision tests), 2952/7920 bit-eq | 0.544 | 0.143 | 78,271 |
| myga | mixed | 0.05 + 3.9 + 0.06 | FAIL (f64 tolerance; see the precision tests), 54971/110880 bit-eq | FAIL (f64 tolerance; see the precision tests), 2952/7920 bit-eq | 0.531 | 0.143 | 78,446 |
| ulsg | f64 | 0.05 + 3.9 + 0.06 | PASS, 100617/102195 bit-eq | PASS, 6222/11355 bit-eq | 0.489 | 0.128 | 70,356 |
| ulsg | f32 | 0.04 + 4.0 + 0.06 | FAIL (f64 tolerance; see the precision tests), 81834/102195 bit-eq | FAIL (f64 tolerance; see the precision tests), 6184/11355 bit-eq | 0.391 | 0.105 | 86,055 |
| ulsg | mixed | 0.04 + 3.9 + 0.07 | FAIL (f64 tolerance; see the precision tests), 81834/102195 bit-eq | FAIL (f64 tolerance; see the precision tests), 6184/11355 bit-eq | 0.425 | 0.108 | 83,386 |
| va | f64 | 0.06 + 5.2 + 0.07 | PASS, 336758/338100 bit-eq | PASS, 3526/14700 bit-eq | 1.318 | 0.356 | 18,679 |
| va | f32 | 0.07 + 5.2 + 0.07 | FAIL (f64 tolerance; see the precision tests), 225952/338100 bit-eq | FAIL (f64 tolerance; see the precision tests), 3385/14700 bit-eq | 1.276 | 0.336 | 19,761 |
| va | mixed | 0.06 + 4.9 + 0.07 | FAIL (f64 tolerance; see the precision tests), 225952/338100 bit-eq | FAIL (f64 tolerance; see the precision tests), 3385/14700 bit-eq | 1.231 | 0.334 | 19,877 |

### GPU form checked without a GPU (`gpu-check-cpu`)

| model | precision | NVRTC -> PTX | sm_86 cubin: registers, stack, spills | shipped (CPU run, GPU order) | timing (CPU run, GPU order) | precision test |
|---|---|---|---|---|---|---|
| myga | f64 | ok (214 KB, 1.421 s) | 255 regs, 1528 B stack, 96 B spill | PASS 110880/110880 in tol, 110874 bit-eq; max rel 8.188e-17 | PASS 7920/7920 in tol, 2963 bit-eq; max rel 1.409e-13 | (reference) |
| myga | f32 | ok (195 KB, 1.223 s) | 250 regs, 936 B stack, 0 B spill | 81095/110880 in tol, 54971 bit-eq; max rel 2.069e-05 | 3354/7920 in tol, 2952 bit-eq; max rel 1.795e-05 | precision myga: PASS |
| myga | mixed | ok (195 KB, 1.170 s) | 250 regs, 936 B stack, 0 B spill | 81095/110880 in tol, 54971 bit-eq; max rel 2.069e-05 | 3354/7920 in tol, 2952 bit-eq; max rel 1.795e-05 | precision myga: PASS |
| ulsg | f64 | ok (123 KB, 0.494 s) | 250 regs, 1824 B stack, 0 B spill | PASS 102195/102195 in tol, 100617 bit-eq; max rel 9.101e-15 | PASS 11355/11355 in tol, 6203 bit-eq; max rel 9.198e-14 | (reference) |
| ulsg | f32 | ok (116 KB, 0.470 s) | 218 regs, 1056 B stack, 0 B spill | 85347/102195 in tol, 81834 bit-eq; max rel 4.222e-04 | 6448/11355 in tol, 6184 bit-eq; max rel 2.355e-04 | precision ulsg: FAIL |
| ulsg | mixed | ok (116 KB, 0.473 s) | 218 regs, 1064 B stack, 0 B spill | 85347/102195 in tol, 81834 bit-eq; max rel 3.078e-05 | 6448/11355 in tol, 6184 bit-eq; max rel 2.522e-05 | precision ulsg: PASS |
| va | f64 | ok (669 KB, 6.401 s) | 152 regs, 4888 B stack, 0 B spill | PASS 338100/338100 in tol, 336758 bit-eq; max rel 2.049e-16 | PASS 14700/14700 in tol, 3534 bit-eq; max rel 7.686e-14 | (reference) |
| va | f32 | ok (649 KB, 6.280 s) | 144 regs, 2888 B stack, 0 B spill | 258236/338100 in tol, 225952 bit-eq; max rel 1.461e-04 | 4612/14700 in tol, 3385 bit-eq; max rel 1.689e-05 | precision va: PASS |
| va | mixed | ok (649 KB, 6.514 s) | 144 regs, 2888 B stack, 0 B spill | 258236/338100 in tol, 225952 bit-eq; max rel 1.461e-04 | 4612/14700 in tol, 3385 bit-eq; max rel 1.689e-05 | precision va: PASS |

### Precision tests (against this back end's own f64)

| model | form | variant | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result |
|---|---|---|---|---|---|---|---|
| myga | loop | f32 | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS  | PASS |
| myga | GPU (CPU run) | f32 | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS  | PASS |
| myga | loop | mixed | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS  | PASS |
| myga | GPU (CPU run) | mixed | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS  | PASS |
| ulsg | loop | f32 | PASS 4.94e-04 | PASS 3.50e-06 | FAIL 4.82e-03 | PASS  | FAIL |
| ulsg | GPU (CPU run) | f32 | PASS 4.94e-04 | PASS 3.50e-06 | FAIL 4.82e-03 | PASS  | FAIL |
| ulsg | loop | mixed | PASS 1.21e-04 | PASS 3.50e-06 | PASS 1.29e-04 | PASS  | PASS |
| ulsg | GPU (CPU run) | mixed | PASS 1.21e-04 | PASS 3.50e-06 | PASS 1.29e-04 | PASS  | PASS |
| va | loop | f32 | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS  | PASS |
| va | GPU (CPU run) | f32 | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS  | PASS |
| va | loop | mixed | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS  | PASS |
| va | GPU (CPU run) | mixed | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS  | PASS |

The f32 and mixed checker lines are information: the checker's float64 tolerance is not the binary32 test. MYGA and
VA have empty double sets, so their mixed build equals f32.

**Bit-equal counts are information** (spec 6a). With FMA contraction at GCC's default, a few f64 values move in the
last bits: MYGA shipped 110,874 of 110,880 bit-equal, ULSG 100,617 of 102,195, VA 336,758 of 338,100, all within
tolerance. The Python-hosted entry, compiled with `-ffp-contract=off`, is bit-equal on all three. **Against the
reference interpreter (`PRECISION.md`):** ULSG f32 (iii) 4.82e-3 at the same place (`sg_pp`, policy 2, month 731);
the runner repeats the tests against the reference f64.

### Asset step (direct style, `asset/`)

`asset/asset_step.cpp` (412 lines, C++17, standard library only) is a line-for-line port of the incumbent
prototype's Cython. It reads `INPUTS/asset`, runs the five trial amounts and the 40-step bisection, and writes
`asset_months.bin`, `asset_units.bin`, `asset_solve.json` and `timing_asset.json`. `asset/build.sh` builds, runs and
checks it (`check_outputs.py asset`).

| build | months | units | solve | warm run, 1 worker (cloud) |
|---|---|---|---|---|
| default flags (FMA contraction at GCC's default) | 102,000/102,000 in tolerance, 56,560 bit-equal | 1,125/1,125, 904 bit-equal | bit-equal | 0.041 s (first run 0.043 s; inputs 0.03 s) |
| `PILOT_ASSET_CONTRACT=off` (`-ffp-contract=off`) | 102,000/102,000, all bit-equal | 1,125/1,125, all bit-equal | bit-equal | 0.042 s |

## Verification without a GPU (`gpu-check-cpu`)

- **Verified:** for each model and precision:
  - NVRTC (called from the C++ program) compiles the generated kernel to PTX for compute_86;
  - nvJitLink assembles it into an sm_86 cubin. Registers, stack and spills are in the table above. MYGA f64 spills
    96 bytes at 255 registers; VA has the largest stack, 4,888 B per thread in f64.
- **Verified:** the kernel's per-thread code (`PolInit`, `Month`, `Disc`, from the same `model.h`) on the CPU,
  driven by the host's shim as `kernel_driver.cuh` drives it:
  - blocks of 128 stepping through the months together;
  - the warp tree 16, 8, 4, 2, 1, then the warps in order, into one float64 partial per block, quantity and month;
  - the blocks added in block order.

  f64 passes the shipped and timing checkers for all three models; f32 and mixed pass the precision tests as above.
- **Not verified before the laptop:**
  - `gpu-run` itself: NVRTC's compile for the device, `cuModuleLoadData`, uploads, chunked `cuLaunchKernel`, copies
    back;
  - the shuffles and barriers on the device;
  - timings and `peak_device_mb`.

  In the cloud, `gpu-run` returns `ok: false` with "cannot load libcuda.so.1"
  (`results/cloud/gpu-run_myga_shipped_f32.json`).

## Timings (cloud CPU only; the laptop table comes from the runner)

The loop-form table above uses the timing book, best of 3 after a warm-up. A 100,000-policy MYGA book in f32 on 4
workers takes 1.29 s (77,601 policies/s, cloud).

The C++ host is 5–10% slower per worker than the Python-hosted entry on the same bodies (MYGA f64, 1 worker:
0.745 s against 0.702 s, measured back to back; VA 1.265 s against 1.162 s). FMA contraction does not explain it:
`-ffp-contract=off` gives 0.755 and 1.275 s. Nor does `-fno-strict-overflow` (one of CPython's extension flags):
0.713 and 1.339 s. The remaining difference is the bodies compiled as C++ by g++ against C by gcc under CPython's
flags; I did not investigate further.

## Device memory per policy

The kernel and the book layout are those of the Python-hosted entry:
- book data, materialised per policy: MYGA 320 / 248 bytes (f64 / f32 build), ULSG 224 / 172, VA 432 / 316; shared
  tables and scalars once;
- partials per block of 128: Q·T·8 bytes, MYGA 63,360, ULSG 90,840, VA 117,600;
- local memory per thread (the cubin's stack frame): MYGA 1,528 / 936 B, ULSG 1,824 / 1,056, VA 4,888 / 2,888
  (f64 / f32).

The chunk is chosen at run time, from a first chunk of 8,192, to about 0.25 s per launch (1,024 to 262,144 policies).

## Differences from BACKEND-TASK.md and why

- **One generated source** (`model.h`) serves the CPU loop (compiled as C++ into the host), the GPU kernel (CUDA C++,
  `PILOT_GPU`) and the shim. Only `pyrt.h`'s macros differ.
- **The CUDA libraries are loaded with `dlopen`**, not linked. The same program runs the CPU loop on a machine
  without CUDA, and the GPU commands name the missing library. The prototypes are declared in `cudadyn.h`, so no
  CUDA headers are needed at build time.
- **The GPU run compiles for the device's own architecture** (`sm_XX`, a cubin), so the driver does no PTX JIT;
  `compile_s` is NVRTC plus `cuModuleLoadData`.
- **The checkers run as external tools** from `gpu-check-cpu` (`PILOT_PYTHON`, default `python3`).
- **FMA contraction** is at each tool chain's default, as section 6a allows (stated above).

## Open points for the coordinator

- `gpu-run` has never executed. On the laptop it needs a driver for CUDA 13.0 or newer; under WSL2, `libcuda.so.1`
  comes from the Windows driver. Run `./run.sh gpu-check-cpu MODEL f64` before f32 and mixed: it builds the f64
  outputs that the precision test reads.
- `setup.sh` takes NVRTC and nvJitLink 13.0.88 from NVIDIA's PyPI wheels, used only as a download source: fetched
  with the Python standard library, sha256 checked, shared libraries unpacked into `.deps/lib`. It needs no pip.
  The alternative from NVIDIA's WSL-Ubuntu CUDA repository is written in the script's header. Tested in the cloud,
  apart from the apt step, since g++ was present.


## Worker buffers and false sharing (coordinator's check)

Each worker's buffers belong to that worker:
- its float64 totals, and DV01's base cash flows;
- its error record, and DV01's largest horizon.

They sit in a `WorkerBuf` (`host/common.h`):
- the struct is `alignas(64)` and padded to whole cache lines;
- the totals are a separate `aligned_alloc(64)` block, padded to whole lines;
- each worker allocates and zeroes its own buffer inside the parallel region, so the pages are first touched by the
  thread that uses them;
- the model's `State` and `v_State` (with their rings) are `alignas(64)` locals on the worker's own stack. They were
  stack locals before too.

Results are unchanged: checkers PASS, totals summed in worker order. Speed-up from 1 to 4 workers, f64, cloud
(4 cores), best of 3 (`results/cloud/speedup/`):

| model | book | 1 worker s | 4 workers s | speed-up | before (shared arrays) |
|---|---|---|---|---|---|
| MYGA | timing (11,200) | 0.679 | 0.175 | 3.89× | 0.755 / 0.203 = 3.72× |
| ULSG | timing (9,000) | 0.450 | 0.110 | 4.11× | 0.489 / 0.128 = 3.82× |
| VA | timing (6,647) | 1.160 | 0.283 | 4.10× | 1.318 / 0.356 = 3.70× |
| DV01 | twins1050 | 3.496 | 0.899 | 3.89× | 3.55 / 0.90 = 3.94× |

There was little false sharing to remove. The states were already on the workers' stacks, and the shared arrays were
the totals (Q × T doubles per worker, sharing at most one line at each boundary) and the error records, which are
written only on an error. The 1-worker times in this run are also lower than in the first cloud run (MYGA 0.679 s
against 0.755). That puts the C++ host on par with the Python-hosted entry (0.702 s). The earlier 5–10% gap was
within this machine's run-to-run spread.


# Native data layer (task P2 for the C/C++ candidate)

`./run.sh data-prep MODEL OUT` prepares a model's data in C++ from the stored model folder
(`pilot-package/models/<product>/`, its CSVs; `PILOT_MODELS` points at `pilot-package/models`). It writes
`OUT/data.json` and `OUT/data/NAME.bin`: every input field the schedule names, with the same names, types and
shapes. `loop-run`, `gpu-run` and `gpu-check-cpu` read that folder (`PILOT_DATA`; by default
`build/MODEL/data`, prepared on first use). The old prepared folders (`round2/*-inputs`) are now read only by the
checkers, for the scripts and the reference outputs. No ESG scenario is generated. JSON and checker outputs are in
`results/cloud/dataprep/`.

## The way taken

Option 2 of P2, a native data layer written by hand. There is a general library, plus a builder per model that
follows that model's `Data/__init__.py` formula by formula. Nothing in it is Python: the layer is C++17 with the
standard library and its own JSON reader, and it is built by `run.sh` with g++ (`build/dataprep/dataprep`, 9.8 s
from scratch).

| part | file | lines |
|---|---|---|
| general: CSV reader (RFC 4180 quoting, BOM), typed columns with pandas' number and truth reading, sorted group keys (pandas' groupby order, numeric or text), column-major arrays, step fill, the prepared-folder writer and a shipped-file copy | `data/table.h` | 264 |
| general: command line, `compare NEW OLD` | `data/main.cpp` | 93 |
| general: JSON reader (shared with the host) | `host/json.h` | 107 |
| MYGA builder (56 fields) | `data/myga.cpp` | 170 |
| ULSG builder (43 fields) | `data/ulsg.cpp` | 140 |
| VA builder (70 fields) | `data/va.cpp` | 293 |
| DV01: MYGA's layer through a field filter, plus 2 shipped files (27 fields) | `data/dv01.cpp` | 29 |

**What the builders do by hand**, for every model:
- the `Data` constructs: column reads with type, 0/1 decodes of text values, `bool()` and `str.lower() == 'true'`
  flags;
- joins by key (numbered from 1 in sorted key order, or in order of first appearance where `Data` does that: VA's
  fund sets);
- arrays indexed by age, year or month, padded with NaN or 0.0 as `Data` pads them;
- step-filled scenario arrays; `fillna`; the derived extents and counts.

Nothing is translated automatically.

**Checks kept** from `Data`'s refusing checks:
- a missing file or column;
- a key or integer column that is not a whole number below 2^53, refused with the file, column and row.

All other checks are not reproduced: ranges, repeats and gaps in keys, opening-state consistency, and joins to
missing keys (a missing join gives number 0, as `Data`'s `.get(key, 0)` does).

## Results (cloud)

**Fields against the old prepared folders** (`dataprep compare`, every field, value by value, NaN pattern
included):

| model | fields | bit-equal | max difference |
|---|---|---|---|
| MYGA | 56 | 56 | 0 |
| ULSG | 43 | 43 | 0 |
| VA | 70 | 70 | 0 |
| DV01 | 27 | 27 | 0 |

No CSV number parsed differently (g++'s `strtod` against pandas).

**Checkers on runs that read the new data** (f64; `results/cloud/dataprep/check_*.txt`):
- MYGA, ULSG, VA: shipped (1 worker) PASS, timing on 1 worker PASS, timing on 4 workers PASS. The bit-equal counts
  are those of the old data (MYGA shipped 110,874/110,880).
- DV01: shipped and twins1050 on 1 and 4 workers PASS, liability_pv and dv01 bit-equal.
- `gpu-check-cpu myga f64` on the new data: PASS.

**Prepare time** (cloud; inside the program / whole process, mean of 5):

| model | prepare | process |
|---|---|---|
| MYGA | 0.8 ms | 5.5 ms |
| ULSG | 0.7 ms | 4.8 ms |
| VA | 2.4 ms | 8.6 ms |
| DV01 | 1.5–1.8 ms | 4.9 ms |

Build of the data layer: 9.8 s, once for all models. Run times are unchanged, for example VA timing on 1 worker
1.10 s.

**No Python at prepare or run time**, shown with `env -i` and a PATH of
`bash sh env g++ as ld date awk tr tail find mkdir cp grep cat rm dirname head ls` (`python3` and `python` not
found). On it:
- the data layer was built from scratch;
- `data-prep va` and `data-prep dv01` ran;
- `loop-run va timing 4` and `loop-run dv01 twins1050 4` ran and pass their checkers;
- `gpu-run va` reached the CUDA driver load, absent in the cloud (`results/cloud/dataprep/nopython_*.txt`).

`loop-build` still runs `gen.py` (Python at build time, which the coordinator's rule allows). The checkers are the
evaluator's Python tools.

**DV01: fields from the data layer and fields shipped.**
- From MYGA's data layer, the same CSVs (25 fields, all equal to the shipped DV01 inputs):
  - point fields: `age_at_entry`, `av_pp_init`, `credit_rate_init`, `declared_rate_initial`, `duration_mth`,
    `gmir`, `guar_period`, `is_annual_redeclare`, `is_rollover`, `mort_schedule`, `point_id`, `policy_count`,
    `premium`, `premium_tax_rate`, `wd_schedule_number`;
  - tables: `mort_age_firsts`, `mort_age_lasts`, `mort_table_array`, `surr_charge_age_cap_array`,
    `surr_charge_array`, `surr_charge_last_years`, `wd_amount_array`;
  - scalars: `surr_charge_age_cap_first`, `surr_charge_age_cap_last`, `wd_last_mth`.
- Shipped, copied as files from `round2/pilot-inputs/dv01`: `esg_P` (`esg_P.bin`, the ESG discount prices
  [41, 601]) and `shock_key_months` (`data/shock_key_months.bin`).
- Not data: `valuation_month` and `shock` (item parameters) and `imp_av_pp_open`, `imp_credit_rate_open`,
  `imp_pols_if_open` (imports). The host program sets these per item; they are not in the Book.
- The Python step `models/dv01/make_inputs.py` is no longer used by this back end.

**Working time per model, in the order done.** These are approximate: the container restarted during the task and
its clock reset.
- MYGA with the general library: about 20 minutes. The library was most of it; the builder itself took about 8.
- ULSG: about 8 minutes.
- VA: about 12 minutes. It is the largest `Data`: unsorted fund-set numbering, three-key return scenarios and the
  GAWA band search.
- DV01: about 5 minutes.
- Wiring into `run.sh` and the host, and the checks: about 10 minutes.

# Stage 2: DV01 (nested level, BACKEND-SPEC 10)

JSON in `results/cloud/dv01/` (`cloud_runs_dv01.sh`); the double-set search in `results/dv01/`.

## Summary

- **No GPU execution was done in the cloud.**
- **Same commands**, with `MODEL` = `dv01` and `BOOK` = `shipped`, `twins1050` or N (policy n = shipped policy
  n mod 14). The outputs are `liability_pv.bin`, `dv01.bin` and `cs01.bin`. The back end did not need a rewrite:
  - `gen.py` emits both levels into one `model.h`: the policy level, and the valuation level prefixed `v_`. It
    handles the loop start (`month.start`: ring slots and `hist` relative to it), item parameters and imports as
    State fields set by a generated `v_SetItem`, and the import and result indices.
  - `host/nested.h` (435 lines) adds the loop driver, the report, the GPU-order shim and the GPU host.
  - `kernel_dv01.cuh` (138 lines) is the GPU driver of spec 10.
- **f64 loop:** checker PASS on shipped and on twins1050 (1 and 4 workers). liability_pv (546 and 40,950 values)
  and dv01 (36) are bit-equal; cs01 is within tolerance.
- **f32 fails** DV01's precision test as the reference does. Shipped: liability_pv per policy 3.12e-5 (limit
  1e-5), dv01 6.60e-2 and cs01 3.14e-1 of the book total (limit 1e-3), dv01 per policy 1.02e-1 (limit 1e-3).
  twins1050: dv01 1.19e-1, cs01 8.76e-1.
- **Mixed passes with a double set of 21 names.** Worst values: dv01 per policy 2.98e-4 (shipped), dv01 per close
  1.70e-4 (twins1050), against 1e-3. The set and the reason for each member are below.
- **GPU form**, the mapping of spec 10, checked without a GPU:
  - a policy kernel, then an item kernel with one thread per (item, policy), item-major, then float64 block-partial
    reductions;
  - NVRTC and nvJitLink build it for all three precisions;
  - the CPU run in GPU order passes the checker in f64. With CPU dv01, from the per-policy liability_pv in index
    order, it passes on both books. With GPU dv01, from the device reductions, it passes on shipped and is 5.3e-8
    relative on twins1050: outside the checker's 1e-9, far inside the precision test's 1e-3.
- **Laptop book:** N = 32,000, from the cloud rate (below). Device memory is 499 bytes per policy with its 39 items.

## Tool chain

As stage 1. In addition:
- `find_double_dv01.py`, a search tool using the Python standard library;
- `dv01_double.txt`, the double set, which `run.sh` applies to `dv01 mixed` (`PILOT_DOUBLE` overrides it);
- DV01's prepared inputs, made at build time by `models/dv01/make_inputs.py` when missing.

## Correctness (cloud)

| book | precision | liability_pv | dv01 | cs01 | checker |
|---|---|---|---|---|---|
| shipped, 1 worker | f64 | 546/546 bit-equal | 36/36 bit-equal | 36/36 in tolerance (3 bit-equal) | PASS |
| twins1050, 1 worker | f64 | 40,950/40,950 bit-equal | 36/36 bit-equal | 36/36 in tolerance (max rel 5.5e-10) | PASS |
| twins1050, 4 workers | f64 | 40,950/40,950 bit-equal | 36/36 bit-equal | 36/36 in tolerance (max rel 3.9e-9) | PASS |

FMA contraction at GCC's default does not move a DV01 loop value: the f64 loop is bit-equal.

**Precision test** (`precision_check.py dv01`, against this back end's f64):

| variant | book | liability_pv per policy | liability_pv totals | dv01 per close/key | cs01 per close/key | dv01 per policy | result |
|---|---|---|---|---|---|---|---|
| f32 | shipped | FAIL 3.12e-5 | PASS 2.17e-6 | FAIL 6.60e-2 | FAIL 3.14e-1 | FAIL 1.02e-1 | FAIL |
| f32 | twins1050 | FAIL 3.12e-5 | FAIL 2.34e-5 | FAIL 1.19e-1 | FAIL 8.76e-1 | FAIL 1.02e-1 | FAIL |
| mixed | shipped | PASS 2.13e-7 | PASS 4.66e-8 | PASS 8.13e-5 | PASS 1.26e-6 | PASS 2.98e-4 | PASS |
| mixed | twins1050 | PASS 2.13e-7 | PASS 1.69e-7 | PASS 1.70e-4 | PASS 4.73e-6 | PASS 1.16e-4 | PASS |

The f32 values match `PRECISION.md`'s reference (3.10e-5, 7.33e-2, 3.05e-1, 1.03e-1). The GPU form run on the CPU
gives the same verdicts (`gpu-check-cpu_dv01_*.json`).

### The double set (mixed)

`credit_rate, credit_rate_mth, av_pp, surr_value_pp, surr_benefit_pp, lapse_rate, lapse_rate_mth,
pols_if_at_BEF_NB, pols_if_at_BEF_DECR, pols_if, pols_if_at_BEF_LAPSE, pols_lapse, pols_decr_LAPSE,
claim_pp_LAPSE, withdrawals, claims_LAPSE, claims_ALL, net_cf, pv_acc, mkt_price, mkt_base_price`
(21 of the valuation level's 78 floating names; the same names are double in the policy level where they occur).

**How it was found** (`find_double_dv01.py`; every trial = build, shipped run, precision test):
1. `find_double_set.py`'s method, every subset smallest first over the candidates of `PRECISION.md` and the ring
   cells, finds nothing up to size 2 (37 subsets; the Python-hosted entry's
   `results/dv01/double_search_size_le2.jsonl`). The best pair, `pv_acc` + `mkt_price`, brings cs01 to 4.3e-6 but
   leaves dv01 at 8.0e-2.
2. All 78 candidates double: passes (worst ratio 0.005 of a limit).
3. Each candidate dropped alone from the full set, to find the necessary ones.
4. The necessary ones alone failed (1.83 × a limit); greedy addition of the best candidate added `pols_if`.
5. Elimination: each member dropped in turn, a drop kept if the set still passes.

The result is **minimal**: dropping any one member fails, with the ratio to the limit shown below. It is not proven
the smallest. Four of step 3's 78 trials failed to run because I edited `run.sh` while the search was running;
step 5 dropped all four of those names.

**Why each member is needed.** DV01 and CS01 are differences between a base item and a shocked item that agree to 4
to 6 digits. Rounding in a quantity that does not depend on the shock is the same in both items and cancels. Rounding
in a quantity that does depend on it does not cancel. So the members are the chain from the shocked curve to the
present value:

| member(s) | role | worst test ÷ limit without it |
|---|---|---|
| `pv_acc` | the present value, accumulated over up to 494 months | 328 |
| `mkt_price`, `mkt_base_price` | discount factors. The shocked price is (base^(−12/tenor) + bump)^(−tenor/12): a 1 bp bump on an annual factor near 1.04 keeps only about 3 digits in binary32 | 44, 48 |
| `credit_rate`, `credit_rate_mth` | the renewal credited rate follows the (shocked) market curve; it drives the account | 110, 110 |
| `av_pp` | the account value, carried month to month (a ring) | 9.2 |
| `lapse_rate`, `lapse_rate_mth` | dynamic lapse reacts to the shocked market rate; 1 − (1 − w)^(1/12) cancels in binary32 for small w | 5.7, 54 |
| `pols_if_at_BEF_NB`, `pols_if_at_BEF_DECR`, `pols_if`, `pols_if_at_BEF_LAPSE`, `pols_lapse`, `pols_decr_LAPSE` | the in-force chain, carried (a ring) and decremented by the shock-dependent lapse | 61, 2.2, 1.8, 3.0, 2.1, 2.1 |
| `surr_value_pp`, `surr_benefit_pp` | the surrender benefit, in the lapse haircut and the lapse claims | 1.9, 1.9 |
| `claim_pp_LAPSE`, `claims_LAPSE`, `claims_ALL`, `withdrawals`, `net_cf` | the cash-flow lines that differ between the base and the shocked item | 1.9, 3.1, 3.3, 1.1, 5.3 |

## Verification without a GPU (`gpu-check-cpu dv01 PREC`)

- **NVRTC → PTX (compute_86) and nvJitLink → sm_86 cubin pass for f64, f32 and mixed:**

  | kernel | f64 | f32 | mixed |
  |---|---|---|---|
  | `dv01_item` | 207 regs, 920 B stack | 114 regs, 584 B | 185 regs, 720 B |
  | `dv01_policy` | 110 regs, 600 B | 80 regs, 416 B | 97 regs, 488 B |
  | `dv01_reduce` | 37 regs | | |

  No spills.
- **The kernels' per-thread code on the CPU in GPU order** (`host/nested.h`, `dv_shim`):
  - the policy kernel per policy;
  - the item kernel per block of 128 (one item, 128 consecutive policies, item-major), stepping through the months
    from the close's start month to the block's longest horizon;
  - the base items' net_cf and every item's liability_pv through the warp tree and the warps in order;
  - the blocks added in block order.

  Results in f64:
  - CPU dv01: checker PASS on shipped and twins1050 (liability_pv within 1.9e-15; contraction differs from the loop
    build, so 13,500 of 40,950 are bit-equal);
  - GPU dv01: PASS on shipped; on twins1050, 24 of 36 within the checker's 1e-9 (max 5.3e-8), precision test PASS
    (5.3e-8 of a 1e-3 limit).

  Mixed passes the precision test, f32 fails it, as in the loop.
- **Not verified before the laptop:** `gpu-run` itself (three kernels per chunk through the driver API, copies),
  and device timings.

## Timings (cloud CPU, 4 cores; best of 3 after a warm-up; including the report)

| book | workers | f64 s | f32 s | mixed s |
|---|---|---|---|---|
| shipped (14) | 1 | 0.042 | 0.027 | 0.049 |
| twins1050 | 1 | 3.55 | 2.31 | 4.06 |
| twins1050 | 4 | 0.90 | 0.57 | 1.03 |
| N = 4,200 (n mod 14) | 4 | 3.32 (1,265 policies/s) | 2.20 | 3.71 |

**What mixed costs against all-single on the CPU loop:**
- **1.76× f32's time on 1 worker and 1.81× on 4** (twins1050);
- also about 14% slower than f64, because 21 double names among 57 single ones means conversions at every
  boundary.

On the CPU, mixed buys nothing over f64. Its case is the GPU, where binary64 throughput is low on consumer parts.
There, `dv01_item` in mixed needs 185 registers (f64 207, f32 114), which is not measured here.

**Laptop book: N = 32,000** (policy n = shipped policy n mod 14).
- **Sizing.** In the cloud, the N-book runs f64 at 1,265 policies/s on 4 workers, about 316 per core. On the
  laptop's 8 workers, equal to 6 to 8 cloud cores, that is 1,900 to 2,530 policies/s, so 32,000 policies take
  12.6 to 16.9 s.
- If the laptop's cores are much faster than this 2.3 GHz Xeon's, take N = 15 s × the laptop's f64 rate on 8
  workers (twins1050 runs about 8% slower per policy than the n mod 14 book).

## Device memory per policy (with its 39 items)

| item | bytes per policy |
|---|---|
| captured imports, `cap` (3 closes × 3 quantities, float64) | 72 |
| `liability_pv` of the 39 items (float64), copied back | 312 |
| block partials of liability_pv (39 per 128 policies) | 2.4 |
| block partials of the base items' net_cf (3 × 600 per 128 policies) | 112.5 |
| **total** | **499** |

- The book is the 14 shipped rows of both levels, read as n mod 14, as the spec allows; per-policy data adds
  nothing. A materialised book would add about 15 fields × 8 bytes per policy.
- Local memory per thread (stack) is in the table above. It applies to resident threads, not to policies.
- N = 32,000: about 16 MB in one chunk. The chunk size is `PILOT_DV01_CHUNK`, default 65,536 policies, so
  65,536 × 39 = 2.6 million threads per item launch.

## Differences from BACKEND-TASK.md and why

- The GPU result's dv01 (from the device reductions) is written to `OUT/gpu_dv01/`. `OUT` itself holds the CPU dv01
  (index order from the copied per-policy liability_pv), as spec 10 asks, so that it is bit-equal on the CPU.
- cs01's j-sum is sequential (the spec's note allows it).
- The double-set search is not exhaustive beyond size 2 (method above). A minimal set is reported, not a proven
  minimum.

## Open points for the coordinator

- `gpu-run dv01` has never executed. Run `./run.sh gpu-check-cpu dv01 f64` before f32 and mixed (the precision
  test's reference).
- The double set is large because DV01's sensitivity runs through the whole shocked chain. A smaller set might
  exist outside a greedy search. The ratios above show how far each member sits from its limit.

# DV01 at 25 bp (`MODEL=dv01_25bp`, the scored DV01; lifelib 1773674)

`schedule/dv01_25bp.json` differs from `dv01.json` only in the bump literal of `mkt_price`. The bump reaches the
code through the schedule: `gen.py` writes `0.0025` into both levels' `mkt_price`, and nothing in the host or the
kernels names a shock size. The data is DV01's: `data-prep dv01_25bp` gives the same 27 fields, bit-equal to the
old folder. The checker is `reference/dv01_25bp_expected/check_outputs.py`, taken from the schedule's `check`
block. JSON is in `results/cloud/dv01_25bp/`.

**f64 loop** (cloud), all PASS:

| book | workers | liability_pv | dv01 | cs01 | best s |
|---|---|---|---|---|---|
| shipped | 1 | 546/546 in tolerance (543 bit-equal) | 36/36 bit-equal | 36/36 (20 bit-equal) | 0.044 |
| twins1050 | 1 | 40,950/40,950 (40,650 bit-equal) | 36/36 bit-equal | 36/36 (max rel 2.8e-12) | 3.64 |
| twins1050 | 4 | 40,950/40,950 (40,650 bit-equal) | 36/36 bit-equal | 36/36 (max rel 1.4e-10) | 0.93 |

The reference interpreter computes without FMA. GCC's default contraction moves 3 of 546 liability_pv values in the
last bit (max rel 2.9e-16).

**GPU form, f64, checked on the CPU:**
- NVRTC → PTX and nvJitLink → sm_86 cubin pass, with the same kernels as at 1 bp (dv01_item 207 registers, 920 B
  stack).
- CPU run in GPU order, CPU dv01 (index order of the copied-back liability_pv): checker PASS on shipped and
  twins1050.
- GPU dv01 (device-order totals): checker PASS on both books too. At 25 bp the sensitivities are 25 times larger,
  so the reduction order's effect, 1.7e-9 relative on twins1050, sits within the checker's absolute-plus-relative
  tolerance. It also passes the precision test against the f64 index-order result (dv01 1.7e-9 of a 1e-3 limit).

**Mixed and the precision test: held**, as the coordinator asked. The double set in 1773674 (11 names) and the
thresholds are provisional. When the final commit comes, the mixed build will use the schedule's
`precision.double` as published, with no override (`dv01_double.txt` applies only to the 1 bp `dv01` model), and
each test will be reported with its margin.

# Published double sets (lifelib b1cb970): precision tests and costs

The sets are the schedules' `precision.double`, used as published, with nothing searched and no override:
- MYGA: `credit_rate`, `credit_rate_mth`;
- ULSG: `sg_rate_mth`;
- VA: empty;
- dv01_25bp, both levels: `mkt_price`, `mkt_base_price`, `pv_acc`, `credit_rate`, `credit_rate_mth`, `av_pp`,
  `pols_if_at_BEF_NB`, `claim_pp_LAPSE`, `claims_LAPSE`.

The earlier searched 1 bp set and its `run.sh` override are retired (`results/dv01/dv01_double_searched_1bp.txt`,
history). All builds were regenerated from the b1cb970 schedules by `cloud_runs_precision.sh`, with the updated
`precision_check.py` and `thresholds.json` (the owner's key-rate rule for DV01). JSON and text are in
`results/cloud/precision/`.

**Precision tests, loop form, against this back end's f64.** Each cell is the worst value, then its ratio to the
limit.

| model | variant | test (limit) | worst | ratio | result |
|---|---|---|---|---|---|
| MYGA | f32 | (i) monthly totals (1e-3) / (ii) cash-flow sums (1e-5) / (iii) state per policy (1e-3) / (iv) discrete | 1.40e-4 / 9.43e-6 / 2.14e-5 / 0 | 0.14 / **0.94** / 0.02 / – | PASS |
| MYGA | mixed | same | 1.27e-4 / 3.02e-6 / 2.12e-5 / 0 | 0.13 / **0.30** / 0.02 / – | PASS |
| ULSG | f32 | same | 4.94e-4 / 3.50e-6 / 4.82e-3 / 0 | 0.49 / 0.35 / **4.82** / – | FAIL (iii) |
| ULSG | mixed | same | 1.21e-4 / 3.50e-6 / 1.29e-4 / 0 | 0.12 / **0.35** / 0.13 / – | PASS |
| VA | f32 | same | 1.35e-4 / 3.95e-6 / 1.79e-5 / 0 | 0.14 / **0.40** / 0.02 / – | PASS |
| VA | mixed (= f32, empty set) | same | 1.35e-4 / 3.95e-6 / 1.79e-5 / 0 | 0.14 / **0.40** / 0.02 / – | PASS |

For MYGA, ULSG and VA, the tests (i) and (ii) are equal on the shipped and timing books.

| dv01_25bp | book | liability_pv per policy (1e-5) | liability_pv totals (1e-5) | (a) key-rate / close total (1e-3) | (b) close total (1e-3) | (c) per policy (1e-3) | (d) cs01 (1e-3) | result |
|---|---|---|---|---|---|---|---|---|
| f32 | shipped | 3.25e-5 (**3.2**) | 2.62e-6 (0.26) | 7.77e-5 (0.08) | 2.07e-4 (0.21) | 7.75e-2 (**77.5**) | 1.26e-2 (**12.6**) | FAIL |
| f32 | twins1050 | 3.25e-5 (**3.2**) | 2.48e-5 (**2.5**) | 9.48e-5 (0.09) | 3.41e-4 (0.34) | 1.45e-4 (0.15) | 3.53e-2 (**35.3**) | FAIL |
| mixed | shipped | 1.07e-6 (0.11) | 5.97e-8 (0.01) | 4.55e-6 (0.005) | 9.16e-6 (0.009) | 3.18e-4 (**0.32**) | 1.38e-6 (0.001) | PASS |
| mixed | twins1050 | 1.07e-6 (**0.11**) | 8.70e-7 (0.09) | 6.36e-6 (0.006) | 1.26e-5 (0.013) | 7.14e-6 (0.007) | 8.59e-6 (0.009) | PASS |

Worst ratios in mixed, against the reference interpreter's: dv01_25bp 0.32 (reference 0.30), MYGA 0.30 (0.30),
ULSG 0.35 (0.30), VA 0.40 in f32 (0.44). All published sets pass here. In f32:
- ULSG fails (iii) at 4.82e-3 (`sg_pp`), as before;
- dv01_25bp fails on liability_pv per policy, on (c) on shipped (77×), and on (d) cs01 on both books.

**GPU form (the kernel code on the CPU in GPU order), same verdicts.** f32 and mixed are each tested against this
back end's f64 run in GPU order:
- MYGA f32 and mixed PASS;
- ULSG f32 FAIL and mixed PASS;
- VA f32 and mixed PASS;
- dv01_25bp f32 FAIL and mixed PASS, on shipped and on twins1050.

Registers and stack per thread, sm_86 cubin:

| kernel | f64 | f32 | mixed |
|---|---|---|---|
| MYGA | 255 regs, 1,528 B | 250 regs, 936 B | 240 regs, 936 B |
| ULSG | 250 regs, 1,824 B | 218 regs, 1,056 B | 218 regs, 1,064 B |
| VA | 152 regs, 4,888 B | 144 regs, 2,888 B | = f32 |
| dv01_25bp `dv01_item` | 207 regs, 920 B | 114 regs, 584 B | 184 regs, 656 B |
| dv01_25bp `dv01_policy` | 110 regs, 600 B | 80 regs, 416 B | 97 regs, 464 B |

**Loop times** (cloud, 4 cores, best of 3; timing book for MYGA, twins1050 for dv01_25bp):

| model | workers | f64 | f32 | mixed | mixed ÷ f32 | mixed ÷ f64 |
|---|---|---|---|---|---|---|
| MYGA | 1 | 0.778 s | 0.542 s | 0.614 s | 1.13 | 0.79 |
| MYGA | 4 | 0.197 s | 0.140 s | 0.157 s | 1.12 | 0.80 |
| dv01_25bp | 1 | 3.859 s | 2.488 s | 3.617 s | 1.45 | 0.94 |
| dv01_25bp | 4 | 0.946 s | 0.644 s | 0.903 s | 1.40 | 0.95 |

With the published 9-name DV01 set, mixed is slightly faster than f64 on the CPU loop. The earlier searched
21-name set made it 14% slower than f64.

ULSG and VA times are in the same JSON folder (ULSG 4 workers f64/f32/mixed 0.132/0.112/0.108 s; VA
0.334/0.333/0.326 s).

# DV01 precision target: totals at time 0 (lifelib 45dcb40)

The owner's target is total DV01 and total CS01 at the first close (time 0), each within 0.5%. Each total is the
sum of that close's 12 key-rate values. Everything else is information only.

`dv01_25bp` has `precision.double = []` at both levels, so mixed is the f32 build (its `dv01.bin` is identical).
`dv01_25bp` was rebuilt from 45dcb40 and the new `precision_check.py` was run against this back end's f64; the f64
outputs pass the 25 bp checker on both books. Files are in `results/cloud/precision_total/`.

| book | total DV01 at t0 (limit 5e-3) | ratio | total CS01 at t0 (limit 5e-3) | ratio | result |
|---|---|---|---|---|---|
| shipped | 6.01e-5 (11,947.3099 vs 11,946.5924) | 0.012 | 6.58e-4 (14,703.8291 vs 14,713.5163) | **0.132** | PASS |
| twins1050 | 6.67e-5 | 0.013 | 9.16e-5 | 0.018 | PASS |

The worst scored ratio is 0.132, a margin factor of 7.6. The reference interpreter gives 0.137.

Information lines, with ratios to the earlier limits:
- liability_pv per policy: 3.2 on both books.
- liability_pv book totals: 0.26 on shipped, 2.5 on twins1050.
- (a) 0.08 and 0.10; (b) 0.21 and 0.34.
- (c) per policy: 77.5 on shipped, 0.15 on twins1050.
- (d) cs01 per key: 12.6 and 35.3.
- total CS01 over all closes: 2.0 and 1.8.

These follow from the books:
- twins1050 repeats shipped rows 0–6 150 times, so their f32 errors add up instead of averaging with rows 7–13.
- Test (c)'s floor is relative to the book's largest policy.

# New node kinds `expm1` and `log1p` (prepared ahead of the spec)

Following the coordinator's heads-up, the converter will write cancellation-prone shapes in stable forms. Changes:
- `gen.py`: `{"op": "expm1"|"log1p", "type": "f64", "x": ...}` becomes `expm1_d` / `log1p_d` (f64) or `expm1_r` /
  `log1p_r` (f32), in the operand's precision, like `abs`;
- `pyrt.h`: these are native functions. libm `expm1`/`log1p`/`expm1f`/`log1pf` on the CPU; on the GPU (CUDA C++,
  same text), CUDA's own functions of the same names.

No error flag is set for a domain error (x ≤ −1 for `log1p`) or an overflow until the spec defines one; the value is
the library's (NaN or ±inf).

**Check.** A throwaway copy of MYGA's schedule had three floating operands wrapped as `expm1(log1p(x))`, an
identity up to rounding. That copy was not kept.
- The generator wrote the three nodes in f64 and in f32.
- The f64 loop passes MYGA's shipped checker: 110,880/110,880 within tolerance, 91,590 bit-equal, max abs
  difference 3.5e-10 (the identity's rounding).
- NVRTC → PTX (compute_86) and nvJitLink → sm_86 cubin pass in f64 and f32.
- The f64 kernel code run on the CPU in GPU order passes the checker.

The report (CS01 route) is unchanged, pending the spec text.

# After the precision study (lifelib 8bd26eb)

Built from the 8bd26eb schedules, which hold the converter's stable forms (`REWRITES-<model>.md`), by
`cloud_runs_study.sh`. JSON and checker texts are in `results/cloud/study/`.

## Changes

1. **`expm1` and `log1p`** (spec 6, 6b): native `expm1`/`expm1f` and `log1p`/`log1pf`. `log1p` of x < −1 sets
   `POW` and gives 0, and x = −1 gives −inf; the macro form reaches the policy's flags. `A + A*r` is evaluated as
   written; the optional single evaluation of A is not used.
2. **One-route CS01** (spec 10): cs01[m][k] = Σ_j cf[m][j] · (P_k − P_base). Both prices come from the valuation
   level's `mkt_price` in the build's precision; the difference and the sum are binary64. The same code serves the
   CPU report and the GPU report, which takes the reduced cash flows.
3. **Scored DV01 = `dv01` (1 bp)**, with the checker the schedule names (`reference/dv01_expected/check_outputs.py`,
   dv01 and cs01 at 1e-7). `dv01_25bp` still works (below).
4. **f64 and f32 only.** Every published set is empty, so `mixed` builds the f32 code (identical output); the
   runner no longer calls it. `backends/python` is frozen at the earlier schedules (its `README.md`).
5. Two changes take float64 work out of the f32 kernel's month loop. Each is behind a switch and on by default;
   `PILOT_RED_F64=1` / `PILOT_ROUND_F64=1` at build time turn them off.
   - **5a, f32 reduction.**
     - In an all-binary32 build, Month hands the quantities over as `float` (`pilot_out_t`), and the per-thread
       value, the warp shuffle tree and the four warp-order adds are `float` (`pilot_red_t`).
     - The block's sum is converted to float64 once per block, quantity and month, by the thread that writes the
       partial. Partials, the block-order reduce kernel and the totals stay float64.
     - The same applies to DV01's per-item liability_pv block sums and the base items' net_cf partials.
     - The CPU shims use the same types, so the GPU-order check stays exact.
     - The policy kernel now converts its captured quantities to float64 once per month.
     - The f64 build is unchanged.
   - **5b, f32 rounding.** In the f32 build, `round(x, n)` is `rintf(x·10ⁿ)/10ⁿ` (10ⁿ exact in binary32 up to n =
     10), `round(x)` is `rintf`, and float-to-integer casts compare in binary32 (`f2i_r`). Flags and limits are as
     in binary64.

## f64 checkers (all PASS)

| model | books (loop) | GPU form, CPU run in GPU order |
|---|---|---|
| MYGA | shipped (55,404/110,880 bit-equal), timing 1 worker, timing 4 workers | shipped, timing PASS |
| ULSG | shipped, timing 1, timing 4 | shipped, timing PASS |
| VA | shipped, timing 1, timing 4 | shipped, timing PASS |
| dv01 (1 bp, scored) | shipped, twins1050 on 1 and 4 workers: dv01 max rel 2.8e-8, cs01 9.6e-9 (twins1050), liability_pv 6.8e-14 | CPU dv01 PASS on both books; device-order dv01 PASS at 1e-7 (max 5.4e-8, twins1050) |
| dv01_25bp (optional) | shipped, twins1050 4 workers PASS | PASS |

The bit-equal counts fell from the earlier schedules (MYGA 110,874 → 55,404) because the stable forms change the
float64 rounding. Every value is within tolerance, as `PRECISION.md` predicts. The DV01 values match the spec's
note exactly (2.8e-8, 9.6e-9, 6.8e-14).

## f32 precision tests (against this back end's own f64)

**Loop form** (5a does not apply; 5b on). The ratio is worst ÷ limit; the reference interpreter's ratios are in the
last column.

| model | (i) monthly totals (1e-3) | (ii) cash-flow sums (1e-5) | (iii) state (1e-3) | (iv) discrete | result | worst ratio | reference |
|---|---|---|---|---|---|---|---|
| MYGA | 1.27e-4 (0.127) | 5.64e-7 (0.056) | PASS | PASS | PASS | **0.127** | 0.127 |
| ULSG | 4.48e-5 (0.045) | 1.79e-7 (0.018) | PASS (1.29e-4, 0.129, GPU form) | PASS | PASS | **0.129** | 0.129 |
| VA | 9.95e-5 (0.100) | 2.95e-6 (0.295) | PASS | PASS | PASS | **0.295** | 0.291 |

| dv01 (1 bp) | total DV01 at t0 (5e-3) | total CS01 at t0 (5e-3) | result |
|---|---|---|---|
| shipped | 1.33e-3 (**0.266**) | 5.35e-5 (0.011) | PASS |
| twins1050 | 1.37e-3 (**0.274**) | 2.63e-5 (0.005) | PASS |

The reference interpreter gives 0.368 on total DV01. In this loop form GCC's FMA contraction lands lower, at
0.27; the GPU-order CPU run below gives 0.37–0.40.

**GPU form (CPU run in GPU order), 5a on (default) and off**, each against the f64 GPU-order run:

| model | test | 5a on | 5a off |
|---|---|---|---|
| MYGA | (i) / (ii) timing / (iii) | 1.27e-4 / 5.71e-7 / 1.37e-5, PASS | 1.27e-4 / 5.64e-7 / 1.37e-5, PASS |
| ULSG | (i) / (ii) timing / (iii) | 4.48e-5 / 1.84e-7 / 1.29e-4, PASS | 4.48e-5 / 1.79e-7 / 1.29e-4, PASS |
| VA | (i) timing / (ii) / (iii) | 9.96e-5 / 2.95e-6 / 1.36e-5, PASS | 9.95e-5 / 2.95e-6 / 1.36e-5, PASS |
| dv01, checked dv01 (index order of liability_pv), shipped / twins1050 | total DV01, total CS01 | 1.86e-3 (0.372), 5.35e-5 / 2.01e-3 (0.402), 2.63e-5 | identical (5a does not touch it) |
| dv01, device-order dv01 (`dv01_device.bin`), shipped / twins1050 | total DV01 at t0 | 2.14e-3 (**0.429**) / 2.10e-3 (**0.419**) | 1.86e-3 (0.372) / 2.01e-3 (0.402) |

5a changes the shipped-book totals in the last digit at most, (ii) by 1–3%. On DV01, only the device-order totals
change:
- the scored total DV01 at time 0 goes from 0.37–0.40 to 0.42–0.43 of the limit;
- the worst key-rate error relative to the close's total moves from 9.2e-4 to 8.2e-4 (shipped) and from 1.27e-3 to
  1.16e-3 (twins1050), information lines;
- a 5a-on against 5a-off comparison of single key-rate values shows up to 15%, on small key rates; against f64 the
  error is no larger;
- cs01, which uses the reduced net_cf, moves by 9e-8 relative.

## Float64 instructions in each f32 kernel's PTX (compute_86)

A PTX instruction counts when its opcode names `.f64`: arithmetic, conversions, f64 loads, stores, moves and
compares. "Inside the loop" is the kernel as built minus the same kernel compiled without its month loop
(`-DPILOT_PTX_NO_MONTH`, which keeps the setup alive). Before = 5a and 5b off; after = both on (default). Counts are
static instructions.

| kernel | before: inside / outside the month loop | 5a only off (5b on) | after: inside / outside | what remains after |
|---|---|---|---|---|
| MYGA `pilot_kernel` | 153 / 0 | 153 / 0 | **34** / 0 | per quantity: the shipped book's per-policy store (convert + store) and the block partial's one conversion and store |
| ULSG `pilot_kernel` | 184 / 0 | 144 / 0 | **32** / 0 | the same |
| VA `pilot_kernel` | 189 / 0 | 189 / 0 | **42** / 0 | the same |
| DV01 `dv01_item` | 23 / 22 | 23 / 22 | **4** / 8 | net_cf partial's conversion and store; outside: liability_pv store and partial |
| DV01 `dv01_policy` (25 months) | 24 / 0 | 24 / 0 | **6** / 0 | the three captured quantities at an import month: convert and store |
| reduce kernels (`pilot_reduce`, `dv01_reduce`) | 16, 32 | | 16, 32 | float64 by design (partials and totals) |

5b mattered on its own only for ULSG (184 → 144), the model with `round(x, n)` in the month loop. 5a removed the
rest of the in-block reduction. With both on, the f32 month loops hold no float64 arithmetic: what remains is one
conversion and store of each result.

## Loop times (cloud, 4 cores, best of 3)

| model, book | f64, 1 worker | f64, 4 workers | f32, 1 worker | f32, 4 workers |
|---|---|---|---|---|
| MYGA, timing | 0.597 s | 0.185 s | 0.622 s | 0.227 s |
| ULSG, timing | 0.489 s | 0.121 s | 0.425 s | 0.110 s |
| VA, timing | 0.899 s | 0.320 s | 0.986 s | 0.330 s |
| dv01, twins1050 | 2.988 s | 0.829 s | 2.605 s | 0.713 s |

These are less reliable than earlier tables: in this session the cloud machine's run-to-run spread was large. The
same MYGA f32 build took 0.61 and 0.64 s; the 5a/5b-off build took 0.64 and then 1.05 s; f64 took 0.67 and 0.83 s.
So f32 against f64 on the CPU is not resolved here. The laptop runner's times are the ones to use.

## Update to lifelib a01b7a0 (spec text for 5a and 5b)

- **5a and 5b are now the rule** (BACKEND-TASK section 3 rule 3, spec 2a, rule 7) and are always on. The switches
  `PILOT_RED_F64` / `PILOT_ROUND_F64` stay for analysis only, as the "before" builds above used them.
- **`expm1` and `log1p` set no flag** (spec 6 as corrected). A domain error or overflow gives the native result:
  log1p(−1) = −inf, log1p(x < −1) = NaN, expm1 overflow = +inf. The `POW` flag I had set for log1p of x < −1 is
  removed. The books never reach these cases, so no output changed.
- Schedules are unchanged from 8bd26eb; only the reference interpreter changed. After a rebuild of every model in
  f64 and f32 (`results/cloud/study_a01b7a0/`):
  - f64 loop checkers PASS: MYGA, ULSG and VA on shipped and on timing with 4 workers; dv01 (1 bp) on shipped and on
    twins1050 with 4 workers;
  - f64 GPU form (CPU run in GPU order) PASS for all four;
  - f32 precision tests in the GPU form PASS for all four;
  - float64 instructions in the f32 month loops as before: MYGA 34, ULSG 32, VA 42, dv01_item 4 (8 outside),
    dv01_policy 6.

# Alignment round before the laptop benchmark (frozen list)

Evidence: `review/REVIEW-CPU-LOOP.md` and `REVIEW-GPU.md` (lifelib 7a821ece). The specification is unchanged
(a01b7a0). Gate results are in `results/cloud/alignment/`.

| item | done | what |
|---|---|---|
| (a) R1, CPU loop: native target, contraction OFF, no fast-math | yes | `run.sh`: `-std=gnu++17 -O3 -march=native -ffp-contract=off -fno-fast-math -fopenmp`. `asset/build.sh`: `-ffp-contract=off` is the default (`PILOT_ASSET_CONTRACT=fast` gives GCC's default). The GPU kernels keep NVRTC's default contraction (`--fmad=true`, R2) |
| (b) DV01 CPU task size | yes | `host/nested.h`: task = clamp(ceil(N / 8W), 64, 4096), as the spec says; the floor of 64 was missing |
| (c) R5, DV01 GPU | yes | **Book materialised on the device**: both levels' Books hold one row per policy (row n = shipped row n mod 7 for twins1050, mod 14 otherwise), and the kernels read row n, with no `n mod 14`. The GPU-order CPU check uses the same materialised book. **Chunk calibrated:** a first chunk of min(N, 1,024) policies (policy, item and reduce kernels) is timed, scaled to about 0.25 s per launch, clamped to [128, 65,536] and rounded to a multiple of 128. `chunk`, `calibration_chunk`, `calibration_s` and `launches` are reported; `PILOT_DV01_CHUNK` overrides the chunk, for experiments |
| (d) R4, GPU timing fields | yes | `best_s` is kernel execution only: every chunk's kernels including the reduce kernel, synchronised before the clock stops; the resets of the device accumulators run before the clock starts. `compile_s`: NVRTC to the device's cubin plus module load and function lookup. `launches`: kernel launches in one timed pass; the flat models counted one per chunk and now count both kernels (2 per chunk), DV01 counts 3 per chunk. `peak_device_mb`: the largest sum of this process's device allocations. Added: `transfer_s` (h2d + d2h) and `report_s` (DV01's host report; null for the flat models, which have none) |
| (e) R3, no memoising or hoisting beyond the schedule | confirmed | The only memoising is the per-month cache of `call_pure` nodes the schedule marks `cached: true` (spec 6, `month_cached` in the schedule). No hoisting of maths calls, no other cache. Nothing to switch off |

**Gate (cloud):**
- f64 shipped checker PASS on the loop form:
  - MYGA, 55,375/110,880 bit-equal;
  - ULSG, 90,570/102,195;
  - VA, 236,288/338,100;
  - dv01 (1 bp).
- DV01 GPU form, CPU run in GPU order with the materialised book: shipped and twins1050 PASS. NVRTC → PTX and the
  sm_86 cubin pass.
- f32 precision tests PASS for all four. DV01 total DV01 at time 0 is 1.87e-3 (0.374); with contraction off the loop
  lands next to the reference interpreter's 0.368.
- Asset checker PASS, now all bit-equal by default: months 102,000/102,000, units 1,125/1,125, solve bit-equal.
- MYGA timing book, f64, before → after: 1 worker 0.675 s → 0.605 s, 4 workers 0.199 s → 0.181 s. That is within
  this machine's run-to-run spread, so contraction off costs nothing visible here.

**Ideas, not done (frozen list):** none needed for these items.

# Settings used for the benchmark (the owner's R1: optimal settings; replaces item (a) above)

**CPU loop form** (`run.sh`; compile and link; updated by the speed round, see "Speed round" below):
`-std=gnu++17 -O3 -march=native -flto=auto -fno-fast-math -fno-math-errno -fopenmp`, and in the code (CPU only):
the generated and built-in functions `always_inline`, no index / history-window range checks.
- `-O3`: GCC's highest standard optimisation level.
- `-march=native`: the host's instruction set (AVX2/FMA on the laptop's CPU).
- Floating-point contraction ON, as GCC's default in the GNU dialect (`-ffp-contract=fast`): multiply–add pairs may
  fuse into FMA. This is what a competent GCC user gets, and it is allowed.
- `-flto=auto`: link-time optimisation, the tool chain's normal option. One translation unit, so its effect is small;
  it is set because it is the standard choice.
- `-fno-fast-math` (GCC's default, written out): no reassociation, no simplification, finite-math rules kept. The
  stable forms (`expm1`, `log1p`) are evaluated as written.
- `-fno-math-errno` (speed round): the maths library calls need not set `errno`, so GCC inlines `floor`, `fmod`,
  `rint` and the like as instructions. No value changes: with `-ffp-contract=off` on both sides every output is
  bit-equal; with contraction on, only GCC's FMA placement moves (MYGA: 49 of 7,920 totals, at most 4.4e-14 relative).
- `-fopenmp`: the workers (OpenMP, dynamic schedule, chunk 1).
- Code (speed round, CPU only; the GPU kernel is unchanged): generated and built-in functions always inlined
  (`PILOT_CPU_NOFORCEINLINE=1` restores plain `static inline`); a guard-free month function `MonthG` for months of
  at most 120 cells (`PILOT_NO_MONTHG=1` turns it off); glibc's pow core without the errno wrapper
  (`PILOT_CPU_LIBM_POW=1`: plain `pow`). The index and history-window checks are ON (coordinator's ruling);
  `PILOT_NO_BOUNDS=1` drops them, for analysis only.
- **PGO: an option, off by default** (`PILOT_PGO=1`; the owner allows it for the candidates). It was measured once and
  lost on both models (below), so it stays off. No other flags; no tuning search.

**Asset step** (`asset/build.sh`): `-std=gnu++17 -O3 -march=native -flto=auto -fno-fast-math`, for the same reasons.
`PILOT_ASSET_CONTRACT=off` stays as an option: with `-ffp-contract=off` every value is bit-equal to the reference.

**GPU kernels** (R2): NVRTC `--gpu-architecture=sm_<device>` (compute_86 for the check), `-std=c++17`, contraction at
NVRTC's default (`--fmad=true`), no `--use_fast_math`.

**Unchanged:** R3 (only the schedule's `cached: true` per-month cache), R4 (timing fields) and R5 (DV01 GPU book
materialised, chunk calibrated), as delivered at 8fb2e5e0.

**Quick gate with these settings** (`results/cloud/settings/`):
- f64 checkers PASS: MYGA, ULSG and VA on shipped and on timing with 4 workers; dv01 (1 bp) on shipped and on
  twins1050 with 4 workers.
- DV01 GPU form (CPU run in GPU order) PASS.
- f32 precision tests PASS for all four; dv01 total DV01 at t0 is 1.33e-3 (0.266).
- Asset checker PASS, solve bit-equal (56,598/102,000 months bit-equal with contraction on).

**MYGA timing book, f64, 1 worker:** before (contraction off) 0.615 s, after 0.689 s (runs 0.79, 0.79, 0.69 s). The
difference is within this cloud machine's run-to-run spread; as rule (5) says, there is no tuning and no repeat. The
laptop runner's times decide.

## Profile-guided optimisation (owner's correction to limit 3): an option, off

`PILOT_PGO=1 ./run.sh loop-build MODEL PREC`, CPU loop form only (the GPU kernels are untouched):
1. GCC's `-fprofile-generate` build;
2. a training run on the **shipped book only** (1 worker, one pass);
3. a `-fprofile-use -fprofile-partial-training` rebuild.

`loop-build` reports `build_s` (compile and link including every PGO step and the training) and `wall_s` (from
generation), plus `pgo` (on/off) and `pgo_train_s`.

**Measured once (cloud, f64, 1 worker, best of 3; `results/cloud/pgo/`):**

| model, book | without PGO | with PGO | build_s without / with (training) |
|---|---|---|---|
| MYGA, timing | 0.738 s | 0.960 s (+30%, slower) | 3.96 s / 9.67 s (0.03 s) |
| DV01, twins1050 | 3.362 s | 3.444 s (+2%, slower) | 5.11 s / 12.65 s (0.64 s) |

There is no gain of 5% on either model; both are slower, so PGO stays an option and is off. The shipped book's 14
policies are a poor profile for the timing books' paths. The PGO builds' outputs still pass the checkers (MYGA
timing, DV01 twins1050). The default build (PGO off) was rebuilt and passes the shipped checkers.

## Asset step: harmonised measurement (toolkit eval/harmonised a2302972)

`asset/asset_step.cpp` now does a first run and then 25 warm runs in the same process. `timing_asset.json` carries:
- `first_run_s`;
- `warm_run_s` (the minimum);
- `warm_median_s` (the 13th of the 25 sorted);
- `warm_runs_s` (all 25);
- `load_inputs_s`.

Inputs and outputs are unchanged, and output writing stays outside the timed runs. Checker PASS (solve bit-equal).
Cloud, 1 worker, default flags: first 0.0406 s, warm minimum 0.0396 s, warm median 0.0479 s, inputs 0.0331 s
(`results/cloud/asset/timing_asset.json`).

## Speed round (owner's decision: the execution is free, the model fixed)

Method: callgrind profile first (valgrind needs an AVX2 build of the same code, `-march=haswell`: it has no AVX-512);
each change A/B on the timing book (twins1050 for DV01), f64, 1 worker, interleaved runs, best of 5
(`speed_ab.sh`); kept only with >= 3% on some model and no loss; quick gate after each kept change (`speed_gate.sh`:
f64 checkers on shipped and timing / twins1050, f32 precision test on shipped, all four models). Every A/B is in
`results/cloud/speed/`. This cloud machine's run-to-run noise is about +-3% to +-7%: a single A/B within that is not
a result, so marginal changes were repeated and dropped when the gain did not repeat.

**Before / after** (f64, best of 5 interleaved; before = the 6aa8f095 code, built with the switches that restore it):

| Model (book) | 1 worker before | 1 worker after | after/before | 4 workers before | 4 workers after | after/before |
|---|---|---|---|---|---|---|
| MYGA (timing) | 0.608 s | 0.467 s | 0.767 | 0.164 s | 0.130 s | 0.791 |
| ULSG (timing) | 0.382 s | 0.318 s | 0.834 | 0.100 s | 0.081 s | 0.814 |
| VA (timing) | 0.968 s | 0.426 s | 0.440 | 0.263 s | 0.123 s | 0.468 |
| DV01 (twins1050) | 3.079 s | 2.662 s | 0.865 | 0.795 s | 0.714 s | 0.899 |

**Kept** (commits on pilot/incumbent):
1. Generated and built-in functions always inlined on the CPU (940e4340). The profile showed VA's Month calling 46
   helpers out of line (GCC's inliner gave up on the large generated file). A/B: VA 0.978 -> 0.549 s, ULSG 0.444 ->
   0.342, MYGA 0.608 -> 0.530, DV01 3.222 -> 2.902.
2. No index / history-window range checks on the CPU (d23466d4; Python's negative-index wrap kept). ULSG 0.337 ->
   0.313, VA 0.461 -> 0.429; MYGA, DV01 within noise (repeated).
3. `-fno-math-errno` (7122a5f2). MYGA 0.502 -> 0.471, ULSG 0.334 -> 0.319, DV01 2.827 -> 2.650; VA within noise.

**Tried and dropped:** branch-free accumulation in the driver (no gain); `__restrict__` on the generated functions'
State (gain did not repeat); data scalars as compile-time literals (3 to 6 scalars per model, 1 to 6 uses each; gain
did not repeat at 7 rounds); `-O2` (MYGA +13%, VA +7%); `-fno-plt`; `-fno-trapping-math`; OpenMP pinning at 4
workers (`OMP_PROC_BIND=close OMP_PLACES=cores`); PGO stays off (it lost before the round). Asset step:
`-fno-math-errno` (-2.4%, below 3%) and a branch-free held-unit scan (-0.6%, outputs bit-equal). Pinning one
worker per core (`OMP_PLACES=cores OMP_PROC_BIND=spread`, bulletin idea 9): MYGA +9% at 2 workers, repeated, so not a
default (this machine has no SMT; see below).

**Asset step, kept (bulletin idea 1):** the per-unit tables (`tab_pv`, `tab_pvc`, `tab_pvd`, `tab_lv`, `tab_R`) are
transposed at load time, outside the run timer, to month-major `[T + 1][rows]`: each month's loop over the held units
reads one month's row of values instead of one value per unit row. Outputs bit-equal, checker PASS. warm_run_s best
of 7 processes 0.0329 -> 0.0299 s (-9%), warm_median_s 0.0391 -> 0.0309 s (-21%); load_inputs_s +1 to 3 ms.

## Transferable ideas (for the coordinator's second bulletin)

| Idea | Gain here | What another platform needs to copy it |
|---|---|---|
| Force inlining of every generated helper into the month body | VA -44%, ULSG -23%, MYGA -13%, DV01 -10% (1 worker) | Check that the compiler really inlined the generated functions: with a large generated file GCC's inliner stopped and left 46 VA helpers as calls. Mark them always-inline (`__attribute__((always_inline))`, Rust `#[inline(always)]`, Julia `@inline`, .NET `AggressiveInlining`, Mojo `@always_inline`) and confirm with a profile or symbol list. |
| No range checks on index and history-window reads | ULSG, VA -7% | Unchecked reads in the hot loop (bulletin idea 2); keep the language's negative-index wrap where the schedule has it. |
| `-fno-math-errno` | MYGA -6%, ULSG -4.5%, DV01 -6% | C/C++/LLVM: maths calls need not set errno, so floor, fmod and rint become instructions. No value changes (check: bit-equal with contraction off). LLVM languages may get this by default. |
| Month-major per-unit tables (asset step) | warm min -9%, median -21% | Bulletin idea 1, confirmed for C++. |

Not transferable from here: thread pinning (it lost on a machine without SMT; worth one laptop trial with
`OMP_PLACES=cores OMP_PROC_BIND=spread` before run.sh) and the dropped trials above.


**Not changed, by the fixed rules:** DV01's remaining time is mostly glibc `pow` (about a third of its instructions:
discount factors per item and month) and `log1p`/`expm1`; no caching or tabulation is allowed, and a faster `pow`
within the last-bit accuracy was not attempted in the budget.

**GPU candidates (not done; no GPU here, benefit not clear without measuring):**
- the same range-check removal in the kernel (fewer branches and registers);
- `__restrict__` on the State pointer in the kernel;
- MYGA f64 at 255 registers with a spill: `__launch_bounds__` / `--maxrregcount` trials, or splitting Month's
  live ranges;
- VA's 4.9 kB stack frame: State rings in shared memory or a smaller ring layout;
- block size and reduction order stay as specified.
CPU f32 gets the three kept changes with no separate work.

## Bulletin 3 and the ruling on checks

**Ruling: the removed checks are restored.** Speed-round change 2 (d23466d4) dropped the index range check (INDEX)
and the history-window check (HIST) everywhere on the CPU. Nothing proves either cannot fire: the indices come from
data (fund, sub-account, scenario, table ages) and the generator does not prove the history windows. Both checks are
back on every path (`PILOT_NO_BOUNDS=1` keeps the drop for analysis only). The gain of change 2 (ULSG, VA -7%) is
given up.

**Kept: guard-free month step (bulletin item 1).** gen.py also writes `MonthG`: the same cells in the same order
without the per-cell month-range test `t >= T0 && t < L`. The CPU drivers call it only for `T0 + DMAX <= t0 < L`.
Proof that the dropped test cannot fail there: each cell's month is `t = t0 - delay` with `0 <= delay <= DMAX`
(asserted by gen.py), so `T0 <= t0 - DMAX <= t <= t0 < L`. The index and history checks inside the cells are
unchanged. Emitted only for month functions of at most 120 cells: VA's 175-cell month lost 3 to 12% with two inlined
copies, and making Month / MonthG separate functions lost more (ULSG +11%, VA +26%); MYGA, ULSG and DV01 have
DMAX 0, so MonthG covers all their months. Outputs bit-equal to the build without it, all four models.

**Kept: glibc's pow core (bulletin item 5).** `__pow_finite@GLIBC_2.15` (an alias of `__ieee754_pow`), looked up
once with `dlvsym`, `pow` as fallback; CPython's special cases stay in `pow_d_`. Outputs bit-equal.

**Instruction counts** (callgrind, x86-64-v3 builds, loop function only, per policy and pass; base = checks on,
no MonthG, plain pow): MYGA 645,663 -> 595,180 (-7.8%), ULSG 516,479 -> 509,555 (-1.3%), VA 1,274,427 ->
1,278,997 (+0.4%), DV01 26.75M -> 25.17M (-5.9%). Wall time, best of 5: MYGA -3 to -6%, DV01 -6% (one run),
VA and ULSG within noise. Gate PASS (f64 checkers, f32 precision, all four; GPU form DV01 and VA PASS).

**Not tried, budget:** totals-only loop (item 2; the similar branch-free accumulation gave no gain here), finer
worker tasks (item 3), worker totals layout (item 4), DV01 item-level inline depth (item 5b), month split into parts
(item 6), single unsigned index compare and pow's common case first (item 7).

**Before / after the whole round** (f64, best of 5 interleaved; this machine was slower and noisier in this last
run than in the first table: the same "before" binary measured MYGA 0.714 s here and 0.608 s there):

| Model | 1 worker before | after | ratio | 4 workers before | after | ratio |
|---|---|---|---|---|---|---|
| MYGA | 0.714 s | 0.525 s | 0.735 | 0.178 s | 0.170 s | 0.951 |
| ULSG | 0.386 s | 0.326 s | 0.845 | 0.112 s | 0.112 s | 0.999 |
| VA | 0.968 s | 0.470 s | 0.486 | 0.276 s | 0.139 s | 0.501 |
| DV01 | 2.994 s | 2.979 s | 0.995 | 0.944 s | 0.814 s | 0.862 |

## GPU book in horizon order (owner's correction: summation order is free)

The flat models' GPU form (MYGA, ULSG, VA) now runs the book sorted by projection horizon, longest first (stable),
so the 32 threads of a warp, and the 128 of a block, step through similar month counts.
- **Order:** the host computes each shipped policy's horizon once with the CPU `PolInit`, outside the timer. Device row
  r holds policy perm[r] (`load_book` materialises the rows in that order).
- **Mapping back:** per-policy results and the discrete outputs are mapped back to policy order after the copy back.
  The error report's first policy becomes the policy index of the lowest device row with an error.
- **Totals:** summed in device order: equal within the checkers' tolerance, not bit-equal to the index order (MYGA
  timing totals: largest relative difference 1.8e-13, f64 checker PASS).
- **Switch:** `PILOT_GPU_UNSORTED=1` at run time gives the index order; `gpu-run` reports `book_order`.
- **The CPU check of the GPU form** uses the same order and reports the warp lane use (the share of lane-months that
  do work when each warp runs to its longest policy + DMAX). Timing books, horizon order (index order):

| Model | warp lane use, horizon order | index order | idle lane work removed |
|---|---|---|---|
| MYGA | 1.000 | 0.875 | 12.5% |
| ULSG | 0.999 | 0.682 | 31.7% |
| VA | 0.998 | 0.853 | 14.5% |

The shipped books are one warp (no change). **Not done:** DV01's GPU form (policy and item kernels; its book is
materialised the same way, and the item-level per-policy outputs would need the same mapping); no other reduction or
block-size change (nothing measurable without a device). The CPU loop is unchanged (each worker runs one policy at a
time, so the order gives it nothing to gain).

Gate: f64 checkers PASS on shipped and timing / twins1050, all four (loop form); GPU form (CPU check) f64 PASS for
MYGA, ULSG, VA (shipped and timing, horizon order) and DV01; f32 precision PASS, loop and GPU form.

**DV01's GPU form: not sorted (measured, below 3%).** The CPU check of the GPU form now reports the warp lane use of
both DV01 kernels on twins1050, from the CPU code's horizons (policy kernel: L + DMAX months per thread; item kernel:
Lv + V_DMAX - T0 per item and thread): policy kernel 0.994 in index order and 0.994 in horizon order, item kernel
0.994 and 0.994. The seven twin policies have nearly equal horizons, so only 0.6% idle work exists; by the
coordinator's rule (under 3%) the order change is skipped and DV01 runs in index order.
