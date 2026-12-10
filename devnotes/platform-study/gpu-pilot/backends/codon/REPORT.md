# codon: back-end report

"cloud" = the agent's machine: 4 vCPUs (Intel Xeon @ 2.30 GHz), Linux, no GPU. "laptop" = the runner's results,
filled in later.

## Summary

- **No GPU execution was done in the cloud.** Every GPU figure below comes from the GPU kernel source run on the CPU
  (`gpu/shim.cpp`) or from the NVRTC compile for sm_86, which needs no device.
- What is delivered (BACKEND-TASK priority steps 1 to 7, all done; stage 2 (DV01) not started, as instructed):
  - **loop form:** MYGA, ULSG, VA in `f64`, `f32` and `mixed`. Code is generated from the schedule into Codon source
    and built with `codon build -release`. W workers use OpenMP (`@par`, dynamic schedule).
  - **GPU form:** route `cuda-cpp-hosted`, MYGA/ULSG/VA in `f64`, `f32` and `mixed`:
    - CUDA C++ is generated from the schedule;
    - NVRTC 13.0.88 (pip wheel) compiles it to PTX for compute_86;
    - a Codon program hosts it through the CUDA driver API (`libcuda.so.1`, loaded with `dlopen`).
  - **missing:** a native Codon GPU route. The pinned Codon toolchain has no NVPTX target (below). And no run on a
    GPU: that is the laptop's.
- The three things a reader should know about this platform's GPU route:
  1. **It is hosted CUDA C++, not Codon's own `@gpu`.** The Codon 0.20.8 toolchain kept in the toolkit repository is
     built with `LLVM_TARGETS_TO_BUILD=X86`. `@gpu.kernel` fails at compile time:
     `couldn't lookup target: invalid target 'nvptx64'` (`codon/cir/llvm/gpu.cpp:881`). The host side (book,
     uploads, chunking, launches, timing) is Codon. The kernel is the generated CUDA C++, as route a of the
     reference.
  2. **Only the NVIDIA driver is needed, not the CUDA Toolkit.**
     - NVRTC is NVIDIA's `nvidia-cuda-nvrtc` 13.0.88 wheel, which `setup.sh` downloads with curl, checks with
       sha256sum and unpacks with unzip into `.toolchain/nvrtc`.
     - It compiles at `gpu-build` (no device needed).
     - `gpu-run` loads the PTX through `cuModuleLoadData`; that driver JIT is the reported `compile_s`. The NVRTC
       time from the build is reported beside it as `nvrtc_s`.
  3. **The CUDA host path was exercised end to end without a GPU,** against `gpu/mock_libcuda.cpp`. That is a CPU
     `libcuda.so.1` which implements the driver calls the host makes. It runs each launch's packed parameters
     through the shim's kernel and checks the launch geometry. So the following ran in the cloud and produced
     checker-passing output: `dlopen`, context, module load, allocation, copies, parameter packing, chunk
     calibration and copy-back. What it cannot show: the real PTX on a real device, timing, register pressure at run
     time.

## Tool chain

| item | value |
|---|---|
| language and version | Codon 0.20.8 (LLVM 20.1.7). It is the relocatable build kept in the toolkit repository (`pilot-package/toolchains/codon/`, sha256 `715da8e6…64f83`). |
| CPU compiler and flags | `codon build -release -exe`: host-native code (Codon's default), Python numerics. No `--fast-math`: LLVM does not contract `a*b+c` into FMA without it, so there is no contraction. |
| parallel mechanism for W workers | `@par(num_threads=W, schedule='dynamic', chunk_size=task)` (OpenMP, shipped with Codon). `task = clamp(ceil(N/(8W)), 64, 4096)`. One totals array per worker, added in worker order. W = 1 runs a plain loop with no parallel machinery. Each worker has its own `State`, allocated once. |
| GPU route | `cuda-cpp-hosted`: generated CUDA C++, NVRTC 13.0.88, hosted by Codon through the CUDA driver API. Why: the native route (Codon `@gpu`) is impossible with the pinned toolchain (no `nvptx64` target). Rebuilding LLVM with `;NVPTX` is a multi-hour build, outside the 3-hour allowance, and the laptop would then not use the toolkit's toolchain. |
| GPU compiler and FMA setting | NVRTC 13.0 `--gpu-architecture=compute_86 --fmad=false -default-device --std=c++17` (PTX). For the figures, also `--gpu-architecture=sm_86 --ptxas-options=-v` (CUBIN). No fast-math. |
| CUDA version needed | Driver only: `libcuda.so.1` of a CUDA 13 driver (PTX ISA of NVRTC 13.0). No Toolkit. NVRTC comes from the pip wheel. |
| `pow` used | CPU: Codon's `**` on floats, i.e. LLVM `pow`/`powf` (libm), after CPython's special cases (`rt.codon: pow_f`). GPU: CUDA `pow`/`powf`, after the same special cases (`py.cuh`). `round(x, n)`: the platform's own arithmetic, x·10ⁿ rounded half-even then divided by 10ⁿ, in binary64. There is no exact decimal emulation (owner's rule). Integer `//` and `%` are exact (Python semantics). |
| how the code is produced, and its size | The generator is a Codon program, `gen.codon` (896 lines; built once by `setup.sh` into `build/tools/gen` in about 19 s; it generates one model in 0.01 to 0.02 s). It reads only `schedule/<model>.json` and writes a Codon module for the loop form (two for DV01's levels), a CUDA C++ header for the GPU form (DV01: namespaces `top` and `val`) and a small Codon module with the book layout for the host. It replaced a CPython generator (`proof/gen_reference.py`, 755 lines, kept only for the proof): both write byte-identical files for all 4 models × 3 precisions × 3 outputs (`proof/check_gen.sh`, `proof/gen_diff.txt`: 36 of 36 the same). Generated: loop MYGA 1,857, ULSG 1,597, VA 4,551, DV01 845 + 1,192 lines; CUDA MYGA 2,072, ULSG 1,746, VA 4,320, DV01 2,280 lines. Hand-written, model independent (DV01: within spec section 10): Codon `loop.codon` 114, `loop_dv01.codon` 198, `gpu.codon` 413, `gpu_dv01.codon` 242, `rt.codon` 234, `tools/cmpbin.codon` 32; bash `run.sh` 340 (all six commands) and `setup.sh` 91; `gpu/`: `kernel.cuh` 75 and `shim.cpp` 97 (adapted from the reference `gpu/runtime/`), `kernel_dv01.cuh` 145, `shim_dv01.cpp` 174, `py.cuh` 119 (the reference file, unchanged), `codon_rt.cuh` 17, `mock_libcuda.cpp` 86. |
| what runs, and where Python is | **No CPython in generate, build or run** (the owner's rule). Generate is the Codon generator. Build is `codon`, `g++` and NVRTC, driven by `run.sh` (bash). Run is `run.sh` and the Codon-compiled binaries. `setup.sh` is bash, apt, git, curl, sha256sum and unzip. Shown by running every command under `env -i` with a PATH that has no `python3` (below). The only Python left is the evaluator's own tools that `gpu-check-cpu` calls from outside: the pilot's checkers and `precision/precision_check.py` (interpreter from `PILOT_CHECK_PYTHON`, else `backends/.venv/bin/python`, else `python3`). |
| g++ (CPU check only) | 13.3.0 in the cloud: `-O2 -std=c++17 -ffp-contract=off -fno-fast-math` |

`setup.sh` (WSL2 Ubuntu 24.04; idempotent; installs no NVIDIA driver):
1. `apt-get` installs only what is missing: g++, xz-utils, git, python3-venv.
2. Codon comes from the toolkit repository. It takes the folder in `CODON_TOOLCHAIN_DIR` if set (e.g. an existing
   checkout's `pilot-package/toolchains/codon`). Otherwise it makes a shallow, single-branch, sparse clone of
   `https://github.com/alexeybaran/modelx-benchmark-toolkit.git`, branch `pilot/base`, into `.toolchain/toolkit`.
   The repository is private, so git uses the owner's GitHub credentials; `CODON_TOOLKIT_URL` overrides the URL.
   Then it runs the toolkit's `install-codon.sh`: reassemble the parts, check sha256, unpack into
   `.toolchain/codon-0.20.8-linux-x86_64`.
3. NVRTC: NVIDIA's `nvidia-cuda-nvrtc` 13.0.88 wheel from PyPI's file host (pinned URL and sha256 `ad9b6d2e…e8575`),
   with curl, sha256sum and unzip, into `.toolchain/nvrtc`.
4. The Codon generator, built once into `build/tools/gen`.
5. It reports whether `libcuda.so.1` is present.

Tried in the cloud with `CODON_TOOLCHAIN_DIR` (7 s). The clone branch was not tried there.

## Correctness (cloud)

| model | check | result (checker line: within tolerance; bit-equal) |
|---|---|---|
| MYGA | loop f64 shipped / timing (1 and 4 workers) | PASS / PASS (shipped 110,880 of 110,880 within tolerance) |
| MYGA | GPU f64: kernel source on the CPU (`shim.cpp`, blocks of 128, warp tree, block-order reduce, same Codon host) | shipped PASS 110,880 of 110,880, all bit-equal; timing PASS 7,920 of 7,920 (2,961 bit-equal) |
| MYGA | GPU f64 through the CUDA host path with the mock `libcuda.so.1` | shipped PASS (bit-equal to the shim run), timing PASS |
| MYGA | GPU f32 and mixed: largest relative difference, per policy, against the float64 references | 1.40e-4 (`mva_pp`, policy 3, month 478); 54,971 of 110,880 bit-equal |
| ULSG | loop f64 shipped / timing (1 and 4 workers) | PASS / PASS |
| ULSG | GPU f64 on the CPU shim; mock CUDA path | shipped PASS, 102,195 of 102,195 bit-equal; timing PASS; mock: PASS |
| ULSG | GPU f32 / mixed: largest relative difference against the references | f32 3.97e-2 (`sg_pp`, policy 1, month 502); mixed 1.30e-2 (`mth_deduction_forgone_pp`, policy 1, month 244) |
| VA | loop f64 shipped / timing (1 and 4 workers) | PASS / PASS |
| VA | GPU f64 on the CPU shim; mock CUDA path | shipped PASS, 338,100 of 338,100 bit-equal; timing PASS; mock: PASS |
| VA | GPU f32 / mixed: largest relative difference against the references | 2.58e-2 (`withdrawals`, policy 4, month 252), both variants |

The relative differences of single precision are largest at values that pass near zero (e.g. `withdrawals`). Test
(iii) of the precision test measures the same thing scaled by the policy's maximum.

**Loop and GPU forms agree.** For every model and precision, the loop form's shipped per-policy results equal the GPU
form's CPU-run results in value; for MYGA the files differ only in signs of zero. Against `reference/interp.py
--prec`, per policy:
- f64: bit-equal for all three models.
- f32: MYGA largest relative difference 5.7e-5 (93,118 of 110,880 bit-equal); ULSG 5.4e-4 (92,525 of 102,195);
  VA 2.6e-3 (283,292 of 338,100).
- mixed: the same as f32.

The f32 differences come from native `powf`/`pow`, the native `round`, and the C library's float32 functions in
place of the interpreter's emulation (owner's rule 1).

**N books.** These match the totals made from the shipped references (counts per row × references):
- loop MYGA 100,000 on 4 workers: max rel 4.2e-13;
- loop VA 1,000,000 on 4 workers: 2.4e-12, 56 s per run in the cloud;
- GPU-on-shim ULSG 100,000 (f64): 9.6e-14, 26 launches of 8,192.

## Precision test (`backends/precision/precision_check.py`, f32 and mixed against our own f64)

GPU rows: the GPU kernel source run on the CPU (shim) against the same route's f64, also run on the CPU. Loop rows:
loop f32/mixed against loop f64.

| model | form | variant | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result | reference interpreter (PRECISION.md) |
|---|---|---|---|---|---|---|---|---|
| MYGA | loop | f32 | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS | PASS | PASS |
| MYGA | GPU (CPU shim) | f32 | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS | PASS | PASS |
| MYGA | loop | mixed (= f32, empty double set) | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS | PASS | PASS |
| MYGA | GPU (CPU shim) | mixed | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS | PASS | PASS |
| ULSG | loop | f32 | PASS 4.95e-04 | PASS 3.50e-06 | **FAIL 4.82e-03** | PASS | FAIL | FAIL (iii) 4.82e-3 |
| ULSG | GPU (CPU shim) | f32 | PASS 4.95e-04 | PASS 3.50e-06 | **FAIL 4.82e-03** | PASS | FAIL | FAIL (iii) 4.82e-3 |
| ULSG | loop | mixed `{sg_rate_mth}` | PASS 1.21e-04 | PASS 3.50e-06 | PASS 1.29e-04 | PASS | PASS | PASS |
| ULSG | GPU (CPU shim) | mixed `{sg_rate_mth}` | PASS 1.21e-04 | PASS 3.50e-06 | PASS 1.29e-04 | PASS | PASS | PASS |
| VA | loop | f32 | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS | PASS | PASS |
| VA | GPU (CPU shim) | f32 | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS | PASS | PASS |
| VA | loop | mixed (= f32) | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS | PASS | PASS |
| VA | GPU (CPU shim) | mixed | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS | PASS | PASS |

(i) and (ii) are the worst of the shipped and timing books; the two are equal in every row. The results are the
reference interpreter's: the same pass/fail and the same failing value for ULSG f32 (iii). The worst values of (i)
and (ii) are not compared with the interpreter's here, as PRECISION.md gives only its failures.

## Verification without a GPU (`gpu-check-cpu`)

`./run.sh gpu-check-cpu MODEL PREC` runs, for each model and precision, these checks (full JSON in `cloud-runs/`):
1. **NVRTC compile without a device:** PTX for compute_86 and CUBIN for sm_86, `--fmad=false`, all 9 variants OK.
   The `pilot_kernel` figures from `ptxas -v`:

   | model | precision | registers | stack bytes | spill stores / loads (bytes) |
   |---|---|---|---|---|
   | MYGA | f64 | 228 | 1,392 | 0 / 0 |
   | MYGA | f32, mixed | 168 | 888 | 0 / 0 |
   | ULSG | f64 | 179 | 1,792 | 0 / 0 |
   | ULSG | f32 | 128 | 1,048 | 20 / 20 |
   | ULSG | mixed | 141 | 1,032 | 0 / 0 |
   | VA | f64 | 168 | 4,968 | 250 / 244 |
   | VA | f32, mixed | 128 | 2,832 | 112 / 112 |

   `pilot_reduce` uses 40 registers, no stack.
2. **Kernel source on the CPU:**
   - `gpu/shim.cpp`: the generated `model.cuh` and `py.cuh` compiled by g++ with `-ffp-contract=off`, driven in
     blocks of 128 with the kernel's reduction order;
   - driven by the same Codon host binary (`gpuhost cpu shim.so …`) as the GPU (`gpuhost cuda kernel.ptx …`);
   - shipped and timing books, then the model's checker. Results in the table above.
3. **Per-policy comparison** with the float64 references (`tools/cmpbin.codon`). The comparison with `interp.py
   --prec` was made once in the first cloud run, when CPython was still allowed (figures below); it is no longer part
   of `gpu-check-cpu`.
4. **Precision test** of the CPU-run f32/mixed against the CPU-run f64.
5. **Host CUDA path** against the mock `libcuda.so.1`: shipped and timing books. f64: checkers PASS. All variants:
   shipped results bit-equal to the shim run.

**Not verified before the laptop:**
- the real driver's acceptance of the PTX;
- `cuLaunchKernel` on a device: launch limits, local memory for the stack sizes above;
- the warp shuffles and `__syncthreads` on hardware (the shim emulates their order);
- `atomicMin`/`atomicOr` on `errinfo`;
- device timings and the calibrated chunk size;
- WSL2 specifics: `libcuda.so.1` from `/usr/lib/wsl/lib`.

## Timings (cloud CPU only; the laptop table comes from the runner)

Loop form, timing book, PILOT_REPS = 3 after one warm-up, best run. W = 4, the cloud machine's vCPU count. Build is
the build of that variant (`loop-build`, `gpu-build`), including NVRTC for the GPU form.

| model | book | precision | loop 1 worker s | loop 4 workers s | policies/s (1 w / 4 w) | loop build s | GPU build s |
|---|---|---|---|---|---|---|---|
| MYGA | timing (11,200) | f64 | 0.535 | 0.140 | 20,938 / 80,124 | 6.8 | 10.1 |
| MYGA | timing (11,200) | f32 | 0.407 | 0.114 | 27,527 / 98,608 | 6.8 | 9.6 |
| MYGA | timing (11,200) | mixed | 0.406 | 0.114 | 27,554 / 97,908 | 7.7 | 10.4 |
| ULSG | timing (9,000) | f64 | 0.392 | 0.134 | 22,952 / 67,142 | 6.8 | 8.3 |
| ULSG | timing (9,000) | f32 | 0.309 | 0.084 | 29,089 / 107,733 | 6.5 | 9.0 |
| ULSG | timing (9,000) | mixed | 0.314 | 0.086 | 28,701 / 104,176 | 6.6 | 8.4 |
| VA | timing (6,647) | f64 | 0.525 | 0.159 | 12,668 / 41,876 | 11.8 | 20.5 |
| VA | timing (6,647) | f32 | 0.514 | 0.145 | 12,940 / 45,724 | 12.2 | 23.4 |
| VA | timing (6,647) | mixed | 0.510 | 0.149 | 13,028 / 44,638 | 12.4 | 22.9 |

**What single precision gains on the CPU (step 5):** 1 worker, f32 against f64: MYGA −24 %, ULSG −21 %, VA −2 %.
The loop form evaluates one policy at a time with scalar code, so the gain is not from vector width. It comes from
cheaper single-precision `powf`/division and smaller state. Codon did not vectorise across policies; that would need
a different (policy-batched) loop form.

**False sharing, found and fixed.** In a first measurement the 4-worker runs scaled badly: VA f32 took 0.520 s on 4
workers against 0.514 s on 1. Each worker's history rings were tiny separate allocations, made one after another, so
the rings of different workers shared cache lines. Padding every ring allocation by 32 elements (≥ 256 bytes, in
the generator) gave the 4-worker figures above: 2.9× to 3.8× on 4 vCPUs. Results were unchanged; all checks were re-run.

GPU form in the cloud, as information only: the kernel source on the CPU shim, 1 thread, f32 timing book. MYGA
0.519 s, ULSG 0.409 s, VA 0.756 s. These are not GPU figures.

## Device memory per policy

- **Book data** (policy fields and per-policy tables, materialised one row per policy), bytes per policy, f64 / f32:
  - MYGA 320 / 248;
  - ULSG 224 / 172;
  - VA 432 / 316.

  Shared tables, once per book: MYGA 5.2 / 2.6 KB; ULSG 4.7 / 2.5 KB; VA 2.04 / 1.02 MB.
- **Partials per block of 128:** Q·T float64. MYGA 63,360 bytes, ULSG 90,840, VA 117,600.
- **Shipped book only:** per-policy results of Q·T float64 per policy, plus the discrete cells.
- **Local memory per thread:** the stack frame from `ptxas` (state, rings and the Q outputs), e.g. VA f64 4,968 bytes
  and VA f32 2,832 bytes. The driver reserves it for the resident threads; it is not included in `peak_device_mb`,
  which counts only the host's allocations.
- **Largest chunk:** 262,144 policies, i.e. 2,048 blocks of partials (MYGA 130 MB, ULSG 186 MB, VA 241 MB).
  - The chunk is calibrated as the task says: a chunk of 8,192 timed and scaled to 0.25 s per launch, clamped to
    [1,024, 262,144], a multiple of 128.
  - The calibration chunk is run once untimed first, so that one-time first-launch costs do not shrink C.
  - A 1,000,000-policy VA f64 book needs about 432 MB of book data plus the partials above.

## Differences from BACKEND-TASK.md and why

- **Native route not delivered:** see the summary. The toolchain lacks the `nvptx64` target, so Codon `@gpu` cannot
  compile any kernel, so the route could not be tried. Reading the toolchain's own GPU module
  (`lib/codon/stdlib/internal/gpu.codon`) shows what a rebuilt toolchain would offer:
  - **offered:** thread, block and grid indices, the warp size and `syncthreads`. float64 is used as on the CPU.
  - **missing:** a shared-memory allocation (its launch wrapper passes `shared_mem = 0`) and a warp shuffle. Both
    would need hand-written `@llvm` code (NVVM intrinsics, address space 3).
  - **thread-local arrays:** these would have to be fixed-size tuples or LLVM allocas. Codon lists are heap objects.
  - **launches:** `@gpu.kernel` copies its arguments to and from the device on every launch. A book kept on the
    device would have to be passed as raw pointers.
  - **context:** it creates its own context with `cuCtxCreate_v2`; its behaviour under the CUDA 13 driver was not
    checked. This host uses the primary context instead.

  Rebuilding LLVM with NVPTX is outside the allowance and would change the pinned toolchain.
- **`compile_s`** is the driver's PTX load/JIT (`cuModuleLoadData`) at `gpu-run`. NVRTC runs at `gpu-build` and is
  reported as `nvrtc_s` in `gpu-run`'s JSON (about 0.4 to 5.6 s per variant in the cloud).
- **Error info on the GPU:** count, OR of flags and the first policy are exact (atomics). The first policy's cell id
  is the last writer's when several policies fail (the shim and the loop form report the first policy's cell). No
  policy raised an error in any run here.
- **`PILOT_DEVICE_ROUTE=sim`** runs `gpu-run` on the CPU shim, like the reference adapter's option. It is for testing
  and is not a route.
- **Cloud check files** are in `cloud-runs/`: small JSON and text files only, no outputs.

## Open points for the coordinator

1. **Laptop:** `./setup.sh` needs either `CODON_TOOLCHAIN_DIR` pointing at a toolkit checkout's
   `pilot-package/toolchains/codon`, or git access to the private toolkit repository (the owner's credentials).
2. **Register pressure on the GPU:** VA spills in f32/mixed (112 bytes) and in f64 (250 bytes), and its stack is up to
   4.97 KB per thread. This is the first thing to look at if the laptop's VA times are poor.
3. **Stage 2 (DV01):** not started; waiting for the schedule.
   - The generator works from one schedule level at a time (constants, month cells, functions, state record).
   - A level of SPEC section 10 becomes one more state record and one more month function set; the book-scope level
     becomes a table built once per worker or tabulated on the host for the GPU.
   - The host already takes any list of book fields.


# Stage 2: DV01 (nested valuation level)

Stage 2 started at 01:51 UTC. It runs on lifelib `claude/loop-gpu-pilot` bc91f98 (`schedule/dv01.json`, spec section 10
as exported). The DV01 inputs are made by `models/dv01/make_inputs.py`; the build runs it when they are missing.

## Summary (stage 2)

- **No GPU execution was done in the cloud.**
- **Loop form**, DV01 f64 / f32 / mixed (`loop_dv01.codon`, two generated level modules). The loop's per-policy
  order:
  1. the policy level's months;
  2. the three imports per close, taken from its quantities at month close + 1;
  3. the 39 valuation items (close by close, base curve first), each with its own month loop from `loop_start`.

  Rings and history checks count from the start. The report follows spec section 10: liability_pv sums in policy
  index order; dv01; cs01 from the base items' cash flows and the level's `mkt_price`.
- **GPU form**, `cuda-cpp-hosted`, f64 / f32 / mixed, the prescribed mapping:
  - `dv01_policy`: one thread per policy, which captures the imports;
  - `dv01_items`: one thread per (item, policy), item-major. A block of 128 holds one item for 128 consecutive
    policies. liability_pv per policy, and its block sum, use the warp tree and then the warps in order. The base
    items also sum net_cf per block and month;
  - `dv01_reduce`: block order, float64;
  - `dv01_price`: mkt_price for cs01.

  `dv01.bin` and `cs01.bin` hold the host's policy-index-order sums of the liability_pv copied back (spec section 10,
  "CPU dv01", bit-equal to the CPU). The device reductions (the "GPU dv01") go to `dv01_gpu.bin` and `cs01_gpu.bin`.
- **Double set (mixed): withdrawn.** The coordinator's rule: sets are published in the schedule and not searched by
  the back ends. The 1 bp schedule's set is empty, so DV01 mixed equals f32 and fails as f32 does. The 21-name set
  below was found before that rule arrived and is kept as information only; it is not used.
  With that set, mixed passed DV01's precision test on both books; f32 alone fails it by up to 1.2e-1 (dv01) and 8.8e-1
  (cs01) of the book total.
- **Run-time path:** `loop-run` and `gpu-run` are now bash (`run.sh`) and the Codon binaries, with no CPython. Python
  remains at build time (the generator) and check time. This applies to all four models.

## Correctness (cloud, `check_outputs.py`)

| form | book | liability_pv | dv01 | cs01 |
|---|---|---|---|---|
| loop f64, 1 worker | shipped | 546 of 546 bit-equal | 36 of 36 bit-equal | 36 within tolerance (max rel 3.3e-10) |
| loop f64, 1 and 4 workers | twins1050 | 40,950 of 40,950 bit-equal | 36 of 36 bit-equal | within tolerance (max rel 6.2e-10 on 1 worker, 3.9e-9 on 4) |
| GPU f64, kernel source on the CPU shim | shipped | bit-equal | 36 bit-equal | within tolerance (max rel 2.9e-10) |
| GPU f64, kernel source on the CPU shim | twins1050 | bit-equal | 36 bit-equal | within tolerance (max rel 3.7e-9) |
| GPU f64, device-reduction dv01/cs01 (information) | shipped / twins1050 | | PASS / **24 of 36 within tolerance**, max rel 5.3e-8 | PASS / 24 of 36, max rel 9.0e-9 |
| GPU f64 through the mock `libcuda.so.1` | shipped | PASS; outputs bit-equal to the shim run | | |

The dv01 from the device reductions misses the checker's tolerance on twins1050. That tolerance is relative 1e-9 of
dv01, a difference of two book sums; the reduction order (warp tree, blocks) differs from the index order. This is
why `dv01.bin` holds the index-order sums, which are bit-equal.

The GPU form's chunking was checked on 2,800 policies in 2 chunks of 2,048 (shim). Against the loop: liability_pv and
dv01 bit-equal; cs01 within 2.3e-9 relative (the cash flows' summation order).

The 56,000-policy book (loop f64, 4 workers) gives liability_pv rows bit-equal to the shipped rows. dv01 is within
1.0e-6 relative of 4,000 × the shipped dv01 and cs01 within 8.6e-8; the difference is summation rounding over 56,000
policies, so compare by the runner's tolerance.

## Double set (mixed precision)

Method (`find_double.py`, since removed): `precision/find_double_set.py`'s method, run with this back end's CPU loop on the shipped
book. Each trial builds the mixed loop form with the set (`PILOT_DOUBLE`; the reference's own `annotate()` sets every
node's precision) and runs the precision test against our f64. The steps:
1. f32 alone: FAIL.
2. Every single candidate (12: `pv_acc`, the market functions `mkt_price`, `mkt_rate`, `mkt_base_price`, `mkt_esg`,
   `net_cf`, and the state-carrying rings): none passes.
3. Every pair of the present-value and discounting candidates (21 pairs): none passes.
   - `{pv_acc, mkt_price}` fixes cs01 (4.3e-6) but not liability_pv per policy (3.2e-5) or dv01 (8.0e-2): the
     projection itself loses too much over about 480 months.
4. Prune from all 68 floating variables of the valuation level (chunks of 8, then member by member): 21 names remain.
5. A second prune pass from those 21 drops none, so **every member is needed** (1-minimal, not proven globally
   smallest).

**The set** (information only; `double_sets.json`, since removed), with what dropping each one alone gives in the second pass (shipped book, worst
failing test):
- present value and discounting:
  - `pv_acc`: dv01 1.4e-1, cs01 3.3e-1;
  - `mkt_price`: dv01 4.4e-2, cs01 1.2e-3;
  - `mkt_base_price`: dv01 4.8e-2;
  - `net_cf`: dv01 per policy 4.3e-3.
- account and crediting chain:
  - `credit_rate`, `credit_rate_mth`: liability_pv per policy 2.8e-5, dv01 8e-2;
  - `av_pp`: dv01 4.8e-3;
  - `surr_value_pp`, `surr_benefit_pp`: dv01 1.8e-3.
- lapse chain (the shock moves the market rate, which moves dynamic lapses):
  - `lapse_rate`: dv01 per policy 5.7e-3;
  - `lapse_rate_mth`: dv01 1.5e-2;
  - `pols_lapse`, `pols_decr_LAPSE`, `claim_pp_LAPSE`, `claims_LAPSE`: dv01 or dv01 per policy 1.2e-3 to 3.0e-3.
- in-force chain: `pols_if_at_BEF_NB` (dv01 3.6e-2), `pols_if_at_BEF_DECR`, `pols_if`, `pols_if_at_BEF_LAPSE` (dv01
  per policy 1.5e-3 to 3.0e-3).
- totals: `withdrawals` (dv01 per policy 1.1e-3), `claims_ALL` (dv01 per policy 1.8e-3).

Why so many: dv01 and cs01 are differences between the base curve's and a shocked curve's present values. They agree
to about 4 to 6 significant digits. The shock changes the cash flows themselves through the market rate (crediting
and dynamic lapse), so every chain that carries the shock's effect over the projection must keep it to about 1e-7.
The same names are used in both levels where they exist. The policy level (25 months) stays single except where a
name matches. No input field is in the set.

**Precision test** (`precision_check.py dv01`, against our own f64; loop and GPU-on-CPU give the same values):

| book | variant | liability_pv per policy | liability_pv totals | dv01 per close/key | cs01 per close/key | dv01 per policy | result |
|---|---|---|---|---|---|---|---|
| shipped | f32 | **FAIL** 3.12e-05 | 2.17e-06 | **FAIL** 6.60e-02 | **FAIL** 3.14e-01 | **FAIL** 1.02e-01 | FAIL |
| shipped | mixed | 2.15e-07 | 4.67e-08 | 7.77e-05 | 1.25e-06 | 2.98e-04 | PASS |
| twins1050 | f32 | **FAIL** 3.12e-05 | **FAIL** 2.34e-05 | **FAIL** 1.19e-01 | **FAIL** 8.76e-01 | **FAIL** 1.02e-01 | FAIL |
| twins1050 | mixed | 2.15e-07 | 1.71e-07 | 1.69e-04 | 4.71e-06 | 1.16e-04 | PASS |

The reference interpreter's f32 (PRECISION.md): dv01 7.33e-2, cs01 3.05e-1, dv01 per policy 1.03e-1, liability_pv
per policy 3.10e-5. Ours is close to that: native pow and round, otherwise the same rules.

**What mixed costs** (CPU loop, twins1050, cloud 4 vCPUs, best of 3):

| variant | 1 worker s | 4 workers s |
|---|---|---|
| f64 | 3.021 | 0.809 |
| f32 | 2.157 | 0.577 |
| mixed | 3.135 | 0.839 |

Mixed is 1.45× the time of f32 and 1.04× f64 on 1 worker. On the
CPU, the 21 doubles plus the conversions between single and double cost all of single precision's gain. On the GPU
the trade-off is different (float64 throughput): measured only on the laptop.

## Verification without a GPU (`gpu-check-cpu dv01 PREC`)

- **NVRTC**, PTX compute_86 and CUBIN sm_86 (`--fmad=false`). Registers / stack bytes / spill-store bytes:

  | kernel | f64 | f32 | mixed |
  |---|---|---|---|
  | `dv01_items` | 158 / 920 / 0 | 92 / 584 / 0 | 128 / 736 / 20 |
  | `dv01_policy` | 96 / 600 / 0 | 64 / 424 / 4 | 94 / 480 / 0 |

  `dv01_reduce` and `dv01_price` use no stack.
- **Kernel source on the CPU** (`gpu/shim_dv01.cpp`): the same entry points, taking the launch's argument array;
  item-major blocks of 128 in lockstep, the same reductions; driven by the same Codon host. Both books, checker, and
  the precision test, as above.
- **Mock `libcuda.so.1`**: it dispatches each launch to the shim by kernel name. `gpu-run`'s driver path gives
  outputs bit-equal to the shim run (f64: checker PASS).
- **Not verified:** the device itself (PTX acceptance, shuffles, atomics, local memory, timings). An item kernel
  with 158 registers (f64) gives at most 3 blocks of 128 per SM; the laptop's figures will show whether that limits
  it.

## Timings (cloud CPU only)

- **Loop:** see "What mixed costs".
- **Build:** loop about 7 to 8 s per variant; GPU (`gpu-build`, including NVRTC) f64
  12.3 s, f32 11.8 s, mixed 11.2 s.
- **Larger book for the laptop: N = 56,000** (4,000 copies of each shipped policy).
  - The cloud loop f64 on 4 workers takes 37.4 s per run (1496 policies/s,
    about 375 per worker).
  - 10 to 20 s on 8 threads needs 2,800 to 5,600 policies/s, i.e. 350 to 700 per thread. That brackets the laptop
    from the cloud's per-worker rate to twice it.
  - If the laptop is faster still, 112,000 keeps the same ratio.

## Device memory per policy (DV01)

- **Book data**, materialised one row per policy, for both levels' fields: f64 112 + 104 = 216 bytes per policy;
  f32 and mixed 88 + 84 = 172. The mixed set holds no input field.
- **Shared tables** (ESG prices, mortality, …): 202 KB (f64) or 101 KB (f32/mixed) per level, once per book.
- **Per policy, the whole book:** liability_pv, 39 float64 = 312 bytes (copied back for the index-order report).
- **Per chunk policy:** imports, 3 closes × 3 float64 = 72 bytes.
- **Per block of 128 (per chunk):**
  - liability_pv partials: 39 × 8 bytes;
  - base items' net_cf partials: 3 × 600 × 8 = 14,400 bytes, about 115 bytes per policy.
- **Local memory per thread:** the item kernel's stack (f64 920, f32 584, mixed 736 bytes). There are 39 item threads
  per policy, but local memory is reserved per resident thread, not per policy.
- **Total:** about 0.7 KB per policy plus the stacks of the resident threads.
  - 56,000 policies: about 40 MB.
  - 1,000,000 policies: about 0.7 GB.
  - The largest chunk (262,144) adds about 30 MB of partials.

## Differences from BACKEND-TASK.md and why (stage 2)

- `dv01.bin` and `cs01.bin` are the CPU dv01 (index-order host sums of the liability_pv copied back), not the device
  reductions. Spec section 10 asks for both; the device reductions miss `check_outputs.py`'s 1e-9 relative tolerance
  on twins1050 (5.3e-8), by summation order. Both are written; the device version is in `dv01_gpu.bin` and
  `cs01_gpu.bin`.
- The double set was searched on the shipped book with our CPU loop, not with `interp.py`, which takes about 24 s per
  f64 shipped book against 0.04 s. It was confirmed on twins1050 and on the GPU form run on the CPU.
- `timing` means `twins1050` for DV01.

## Open points (stage 2)

1. The 21-member double set is 1-minimal by pruning, not proven globally smallest; a different pruning order may find
   another set.
2. On the CPU, mixed costs as much as f64. Whether it pays on the GPU (float32 throughput against float64) is a
   laptop measurement.
3. The device-reduction dv01 (`dv01_gpu.bin`) cannot meet the checker's tolerance in general. It is reported as
   information.


# The candidate without CPython (coordinator's rule, after stage 2)

**Rule.** No CPython in generate, build or run, and `setup.sh` without Python. The only Python left is the evaluator's
checkers and `precision_check.py`, which `gpu-check-cpu` calls from outside.

**What changed:**
- **Generator.** The CPython generator was ported line for line to Codon: `gen.codon`, 896 lines, using Codon's
  native `json` module. `setup.sh` builds it into `build/tools/gen` (about 19 s), and `run.sh` rebuilds it when its
  source is newer. It generates one model in 0.010 s (MYGA), 0.009 s (ULSG), 0.016 s (VA) and 0.011 s (DV01, both
  levels) per precision and output.
  - It no longer calls the reference's Python `annotate()`: every floating node of the four published schedules
    carries its `"p"` (708, 712, 2,454 and 790 nodes, all annotated).
  - The double set is the schedule's own `precision.double`.
- **Proof.** `proof/check_gen.sh` runs the old CPython generator (`proof/gen_reference.py`, kept only for the proof)
  and the Codon generator on all 4 models × 3 precisions × 3 outputs: **36 of 36 byte-identical**
  (`proof/gen_diff.txt`). Python's float `repr` and Codon's agree on all 71 float literals of the schedules.
- **Driver.** `driver.py` is gone; `run.sh` (bash) runs all six commands.
  - The schedule facts it needs come from the generator (`gen SCHEDULE info`).
  - The per-policy comparison with the references is a Codon tool, `tools/cmpbin.codon`.
  - The ptxas figures are parsed with awk.
- **Removed:** the double-set search (`find_double.py`) and our DV01 set (`double_sets.json`), by the coordinator's
  rule (sets are published, not searched).
- **`setup.sh`:**
  - apt (only what is missing): g++, xz-utils, git, curl, unzip, ca-certificates;
  - Codon from the toolkit repository, as before;
  - NVRTC: NVIDIA's wheel by pinned URL, with curl, sha256sum and unzip;
  - no venv, no pip.
  Tried in the cloud: 22 s including the generator build.

**Shown without Python:**
- **Environment:** every command ran under `env -i PATH=<a folder of symlinks to every tool in /usr/bin, /bin, …
  except python*, pip*> HOME=/tmp`. `command -v python3` finds nothing there.
- **Commands run:** `loop-build`, `loop-run` (shipped and timing; 2 and 4 workers), `gpu-build`, `gpu-run` (the CPU
  shim; the CUDA path fails cleanly with "no libcuda.so.1" JSON), `gpu-routes`, for MYGA and DV01.
- **`gpu-check-cpu`, all 4 models × 3 precisions:** run there too, with `PILOT_CHECK_PYTHON` set to the evaluator's
  interpreter by absolute path. Results, in `cloud-runs/nopython/`:
  - MYGA, ULSG and VA: as in stage 1.
  - DV01 f64: liability_pv and the index-order dv01 bit-equal; checker PASS on both books.
  - DV01 device-reduction dv01/cs01 in f64, judged by the precision test against the f64 index-order outputs (the
    coordinator's rule): PASS, dv01 worst 3.05e-10 (shipped) and 5.26e-8 (twins1050) of the book total, cs01 2.25e-11
    and 7.35e-9 (limit 1e-3).
  - DV01 f32: FAILS, as reported (shipped: liability_pv per policy 3.12e-5, dv01 6.60e-2, cs01 3.14e-1, dv01 per
    policy 1.02e-1; twins1050: liability_pv totals 2.34e-5, dv01 1.19e-1, cs01 8.76e-1).
  - DV01 mixed: identical to f32, since the 1 bp schedule's published set is empty.

**Shock size.** The back end takes the shock from the schedule. The curves and shocks are the schedule's items,
`report.curves` and the keyed `mkt_*` functions with their data. No shock size is a constant in this back end's code,
so the 25 bp schedule needs no code change.


# Native data layer connected (`./run.sh data-prep MODEL OUT`)

**What it is.** The task P2 native data layer, unchanged, now lives in `data/`. It consists of:
- `csvlib.codon` (336 lines): CSV reading, decimal parsing with `strtod`, keys, joins, tables, the writer;
- `pio.codon` (156 lines);
- one Codon recipe per model: `myga_data.codon` 83, `ulsg_data.codon` 66, `va_data.codon` 198 lines.

**What `data-prep` does:**
- It builds the model's recipe once into `build/tools/` and runs it on the model's folder and CSVs:
  `pilot-package/models/<product>/<MODEL>/`, from the toolkit repository. `setup.sh` records where (sparse clone or
  `CODON_TOOLCHAIN_DIR`'s checkout); `PILOT_MODELS_DIR` overrides.
- It writes every input field the schedule names into OUT (`data.json`, `data/<field>.bin`) and records OUT in
  `build/inputs_<model>.env`.
- From then on, `loop-run`, `gpu-run` and `gpu-check-cpu` read that folder instead of the old `round2/*-inputs`.
  Their JSON names it under `"inputs"`; `PILOT_INPUTS` overrides.
- No CPython at prepare or run time: all of it ran under the `env -i` PATH without Python. ESG scenarios are not
  generated.

**The prepared fields equal the old data.** Bitwise comparison with the old prepared folders, every field the
schedule names:

| model | array fields (bit-equal / named) | scalars (equal / named) | max difference | prepare s (cloud) | recipe build s |
|---|---|---|---|---|---|
| MYGA | 51 / 51 | 5 / 5 | 0 | 0.0117 | 16.2 |
| ULSG | 37 / 37 | 6 / 6 | 0 | 0.0099 | 12.2 |
| VA | 65 / 65 | 5 / 5 | 0 | 0.0127 | 11.0 |
| DV01 | 22 from the MYGA data layer + 2 shipped = 24 / 24 | 3 / 3 (data layer) | 0 | 0.0095 | (MYGA's recipe) |

The scalars are compared with the schedule's values, which the generator writes into the code.

**DV01:**
- **From the MYGA data layer:** every per-policy and table field DV01 shares with MYGA, each bit-equal to DV01's
  shipped field. These are `age_at_entry`, `av_pp_init`, `credit_rate_init`, `declared_rate_initial`,
  `duration_mth`, `gmir`, `guar_period`, `is_annual_redeclare`, `is_rollover`, `mort_age_firsts`, `mort_age_lasts`,
  `mort_schedule`, `mort_table_array`, `point_id`, `policy_count`, `premium`, `premium_tax_rate`,
  `surr_charge_age_cap_array`, `surr_charge_array`, `surr_charge_last_years`, `wd_amount_array` and
  `wd_schedule_number`, plus the scalars `surr_charge_age_cap_first`, `surr_charge_age_cap_last` and `wd_last_mth`.
- **Remaining shipped, copied from DV01's prepared folder:** exactly two fields, `esg_P` (the ESG price table) and
  `shock_key_months`.
- **Set at run time, not data files:** the item parameters `valuation_month` and `shock`, and the imports
  `imp_av_pp_open`, `imp_credit_rate_open` and `imp_pols_if_open`.

**Checkers rerun on the prepared inputs** (no Python on PATH; the checkers use the evaluator's interpreter):
- **Loop f64, 4 workers:** MYGA, ULSG and VA shipped and timing all PASS. DV01 shipped and twins1050 PASS, with dv01
  36 of 36 bit-equal.
- **`gpu-check-cpu`, f64 and f32 for all four models:** results identical to those on the old folders. Every f64
  checker passes. The f32 precision tests are as before: MYGA and VA pass; ULSG fails (iii) at 4.82e-3; DV01 fails
  (1 bp).
  JSON in `cloud-runs/dataprep/`.


# DV01 at 25 bp (`MODEL=dv01_25bp`, the scored DV01; lifelib 1773674)

`schedule/dv01_25bp.json` differs from `dv01.json` only in the bump literal of `mkt_price` (in each level) and in the
per-node precision marks of its provisional double set. It was built and run with no code change: the generator reads
the bump from the schedule. Its inputs come from `data-prep` (22 arrays and 3 scalars from the MYGA data layer;
`esg_P` and `shock_key_months` shipped), and everything ran with no Python on PATH.

**f64, checker `reference/dv01_25bp_expected/check_outputs.py`:**

| form | book | liability_pv | dv01 | cs01 |
|---|---|---|---|---|
| loop, 1 worker | shipped | 546 / 546 bit-equal | 36 / 36 bit-equal | 36 / 36 bit-equal |
| loop, 4 workers | shipped | bit-equal | bit-equal | bit-equal |
| loop, 1 worker | twins1050 | 40,950 / 40,950 bit-equal | 36 bit-equal | 36 bit-equal |
| loop, 4 workers | twins1050 | bit-equal | 36 bit-equal | within tolerance (max rel 1.5e-10; cash flows summed per worker) |
| GPU on the CPU shim (index-order dv01, the checked output) | shipped / twins1050 | bit-equal | 36 bit-equal | max rel 1.8e-12 / 1.5e-10 |
| GPU device-reduction dv01/cs01 (information) | shipped / twins1050 | | checker PASS (max rel 1.2e-11 / 1.7e-9) | PASS |
| GPU device-reduction, precision test against f64 index order | shipped / twins1050 | 0 | worst 1.2e-11 / 1.7e-9 of the book total | 9.0e-13 / 3.0e-10 (limit 1e-3) |
| GPU through the mock `libcuda.so.1` | shipped | outputs bit-equal to the shim run; checker PASS | | |

**Loop timings** (cloud, f64, best of 3): shipped 0.037 s on 1 worker and 0.039 s on 4;
twins1050 3.041 s on 1 worker and 0.805 s on 4.

**NVRTC sm_86, f64:** `dv01_items` uses 158 registers, a 920-byte stack and no spills; `dv01_policy` 96 registers
and a 600-byte stack.

**Mixed and the precision test: on hold,** as the coordinator asked, until the final double set and thresholds are
published. Then mixed will be built with the published set, with no search; our own DV01 set is already removed.

**Fix found here:** the shell parser of `ptxas -v` counted the stack line of a device function that a kernel calls
(`__internal_accurate_pow`) as the kernel's own. It now reads only the kernel's line. The ptxas figures in the JSON of
`cloud-runs/nopython/` and `cloud-runs/dataprep/` were taken before the fix and may show a 0-byte stack for kernels
that call `pow`. The figures in this report's tables come from the earlier, correct parser or from after the fix.

# Published double sets (lifelib b1cb970): mixed builds and precision tests

**Builds.** Every model and variant was regenerated from the published schedules and rebuilt: loop and GPU forms,
f64, f32 and mixed. There was no search; mixed uses each schedule's `precision.double`:
- MYGA: `credit_rate`, `credit_rate_mth`;
- ULSG: `sg_rate_mth`;
- VA: none;
- DV01 25 bp: 9 names in both levels: `mkt_price`, `mkt_base_price`, `pv_acc`, `credit_rate`, `credit_rate_mth`,
  `av_pp`, `pols_if_at_BEF_NB`, `claim_pp_LAPSE`, `claims_LAPSE`.

All commands ran with no Python on PATH. Inputs come from `data-prep`. The f64 checkers pass for every model, on the
loop and on the GPU form run on the CPU.

**Precision test** (the updated `precision_check.py`, against our own f64; the loop and the GPU form on the CPU give
identical values). Each entry is worst / limit = ratio; "max ratio" is the largest over the tests. Full listing:
`cloud-runs/published_sets/precision_table.txt`.

| model | variant | result | max ratio | worst tests (ratio) | interpreter's (PRECISION.md) |
|---|---|---|---|---|---|
| MYGA | f32 | PASS | 0.94 | (ii) cash-flow sums 9.43e-6 / 1e-5 (0.94); (i) 1.40e-4 / 1e-3 (0.14) | |
| MYGA | mixed | PASS | **0.30** | (ii) 3.02e-6 / 1e-5 (0.30); (i) 1.27e-4 (0.13); (iii) 2.12e-5 (0.02) | 0.30 |
| ULSG | f32 | **FAIL** | 4.82 | (iii) state per policy 4.82e-3 / 1e-3 (4.82), at `sg_pp` (the published set's reason) | FAIL (iii) 4.82e-3 |
| ULSG | mixed | PASS | **0.35** | (ii) 3.50e-6 / 1e-5 (0.35); (iii) 1.29e-4 (0.13); (i) 1.21e-4 (0.12) | 0.30 |
| VA | f32 = mixed (empty set) | PASS | **0.40** | (ii) 3.95e-6 / 1e-5 (0.40); (i) 1.35e-4 (0.14) | 0.44 |
| DV01 25 bp, shipped | f32 | **FAIL** | 77.5 | (c) per-policy key rate 7.75e-2 / 1e-3 (77.5); (d) cs01 1.26e-2 (12.6); liability_pv per policy 3.25e-5 / 1e-5 (3.2) | fails |
| DV01 25 bp, twins1050 | f32 | **FAIL** | 35.3 | (d) cs01 3.53e-2 (35.3); liability_pv per policy (3.2) and totals 2.48e-5 (2.5) | fails |
| DV01 25 bp, shipped | mixed | PASS | **0.32** | (c) per-policy key rate 3.18e-4 / 1e-3 (0.32); liability_pv per policy 1.07e-6 / 1e-5 (0.11); (b) 9.2e-6 (0.01); (a) 4.6e-6 (0.005); (d) 1.4e-6 (0.001) | 0.30 |
| DV01 25 bp, twins1050 | mixed | PASS | **0.11** | liability_pv per policy (0.11), totals (0.09); (b) 1.3e-5 (0.01); (d) 8.6e-6 (0.009) | |

Every test of every published set passes on this platform, with a margin of at least 2.5× (largest ratio 0.40, VA).

**The device-reduction dv01/cs01 (DV01 25 bp)** was judged by the precision test against the f64 index-order outputs:
- f64: PASS on both books.
- mixed: PASS on both books.
- f32: fails as f32 does above.

**Loop times** (cloud, 4 vCPUs, timing book, best of 3 after a warm-up, seconds):

| model | variant | 1 worker | 4 workers |
|---|---|---|---|
| MYGA (11,200 policies) | f64 | 0.523 | 0.131 |
| MYGA | f32 | 0.394 | 0.102 |
| MYGA | mixed | 0.420 | 0.107 |
| DV01 25 bp (twins1050) | f64 | 2.982 | 0.793 |
| DV01 25 bp | f32 | 2.107 | 0.570 |
| DV01 25 bp | mixed | 2.831 | 0.763 |

- **MYGA:** mixed (2 doubles) costs 7% over f32 and keeps 20% of the gain over f64.
- **DV01 25 bp:** mixed (9 doubles) costs 34% over f32 and gains 5% over f64 on the CPU. The GPU trade-off is a
  laptop measurement.

# DV01 precision target changed (lifelib 45dcb40)

**The owner's new target:** total DV01 and total CS01 at the first close (time 0), each the sum of that close's 12
key-rate values, within 0.5%. Everything else is printed as information.

**Build.** `dv01_25bp` now has `precision.double = []` in both levels, so mixed is the same build as f32. It was
rebuilt in f64 and f32, loop and GPU forms, with no Python on PATH. The f64 checks all pass again.

**Scored values, f32 against our own f64** (loop and GPU on the CPU identical; the device-order totals give the same):

| book | total DV01 at time 0 | total CS01 at time 0 | result | interpreter |
|---|---|---|---|---|
| shipped | 6.04e-5 (ratio 0.012) | 6.58e-4 (ratio 0.132) | PASS | 0.007 / 0.137 |
| twins1050 | 6.63e-5 (ratio 0.013) | 9.16e-5 (ratio 0.018) | PASS | 0.012 / 0.024 |

Values (shipped): total DV01 11946.5924 against 11947.3138; total CS01 14713.5163 against 14703.8291.

**Information lines worth a note:**
- **(c) per-policy key-rate dv01, shipped book: ratio 77.5.** This comes from policy 10 at close -1, whose 12 key
  rates nearly cancel: total DV01 −0.76 against a liability of 1.08e5. Its f32 key-rate error, 0.098, is 9e-7 of the
  liability. The ratio reflects the normalisation by a near-zero total, not a fault of the build; the floor
  (`policy_floor_of_book_max` 1e-3) does not catch it. twins1050 (rows 0 to 6) does not contain that policy: 0.145.
- **Total CS01 over all closes:** 2.0e-3 (shipped) and 1.8e-3 (twins1050), above the earlier 1e-3, while time 0
  is 6.6e-4 and 9.2e-5. The later closes lose more in f32. Information only under the new target.

# Prepared: `expm1` and `log1p` nodes (ahead of the published spec)

**Assumed node form:** the other unary floating nodes' shape, `{"op": "expm1" | "log1p", "type": "f64", "p": …, "x":
…}`, evaluated in the node's precision. If the published form differs, the change is one line in `gen.codon`.

**How each route provides them (never `exp(x) - 1`):**

| route | f64 | f32 | accuracy |
|---|---|---|---|
| CPU loop (Codon, `rt.codon`: `expm1_`, `log1p_`) | glibc `expm1`, `log1p` (by `from C import`) | glibc `expm1f`, `log1pf` | measured 0 to 1.0 ulp at x = 1e-12 … 2 (f32 0.01 to 0.79 ulp, including the rounding of x); naive `exp(x) - 1` in f64 is 24 ulp off at x = 0.03 and 4.4e11 ulp at 1e-12 |
| GPU (`gpu/codon_rt.cuh`: `Py::Expm1`, `Py::Log1p`) | CUDA `expm1`, `log1p` (libdevice) | CUDA `expm1f`, `log1pf` | CUDA's documented maximum error: 1 ulp (`expm1`, `log1p`, `expm1f`), 2 ulp (`log1pf`) |
| CPU shim (g++) | glibc `expm1`, `log1p` | glibc `expm1f`, `log1pf` | as the CPU loop |

**Checked end to end** with a test copy of `myga.json`, kept only in `build/`: the returns of `mort_rate_mth` and
`lapse_rate_mth` are rewritten as `expm1(log1p(x))`, an identity for these small rates. Through the Codon generator,
then:
- **f64 loop and shim:** `check_myga.py` shipped and timing PASS (110,622 of 110,880 bit-equal; max difference
  1.4e-14).
- **f32:** the precision test against that f64 passes, with the same values as before.
- **Loop against shim:** identical in value in both precisions (110,880 of 110,880).
- **NVRTC:** PTX for compute_86 and CUBIN for sm_86 compile in both precisions. The f64 PTX has no approximate
  instruction; the f32 PTX's `rcp.approx` belong to CUDA's `expm1f` and `log1pf`.

There are no error flags for these nodes yet: the result is native (overflow gives inf; `log1p(x ≤ −1)` gives −inf or
NaN), pending the spec. Per the coordinator, only `gen.codon` is extended; `proof/gen_reference.py` stays as the
proof for the published schedules.

# After the precision study (lifelib 8bd26eb and a01b7a0)

**What changed in this back end:**
1. **Node kinds `expm1`, `log1p`** (spec 6, 6b), in `gen.codon` and the runtimes:
   - CPU: glibc `expm1`/`log1p` and `expm1f`/`log1pf`;
   - GPU: CUDA's same four functions;
   - CPU shim: glibc.

   The native result on domain error or overflow, with no flag, as corrected (`log1p(-1)` = −inf, `log1p(x < −1)` =
   NaN). `A + A*r` is evaluated as written (`A` twice).
2. **DV01 report, CS01 by one route** (spec 10): cs01[m][k] = Σ_j cf[m][j] · (P_k − P_base). Both prices come from
   the valuation level's keyed `mkt_price` in the build's precision; the difference and the sum are binary64.
   - **Loop:** `loop_dv01.codon`.
   - **GPU:** `dv01_price` now prices every curve, the base included, and the host forms cs01 from the
     device-reduced cash flows.
   - **Output files:** the device-order totals are written as `dv01_device.bin` and `cs01_device.bin`, the names the
     runner reads.
3. **Scored DV01 = `dv01` (1 bp)**, with the checker `reference/dv01_expected/check_outputs.py`. `dv01_25bp` keeps
   working (f64 loop, checker PASS on both books).
4. **Variants f64 and f32.** Every published set is empty, so `mixed` builds the same code as f32.
5. **No float64 work in the f32 month loop** (BACKEND-TASK section 3, rules 3 and 7; spec 2a):
   - **(a)** f32 build: the per-thread value, the shuffle tree and the four warp-order adds are float32 (the month
     function's outputs are float32, `PILOT_OUT_T`). The block's sum is converted to float64 once per block,
     quantity and month by the writing thread. Partials, the reduce kernel and the totals stay float64. The same
     applies to DV01's per-item liability_pv block sums and net_cf partials.
   - **(b)** `round_n` in f32 is `rintf(x · 10ⁿ) / 10ⁿ` with 10ⁿ formed in binary32. `round_i` is `rint` of the value
     in its own precision. This holds in both the loop and the GPU form.
   - Both are now the rule (the default). The build switches `PILOT_F32_REDUCE=0` and `PILOT_ROUND_F64=1` remain
     only to reproduce the earlier code for comparison.

**Float64 instructions in each f32 kernel's PTX** (static counts; "loop" = between markers placed around the month
loop; called device functions are all inlined):

| model | kernel | after: in month loop / outside | 5a off | before (5a and 5b off) |
|---|---|---|---|---|
| MYGA | `pilot_kernel` | **46** / 0 | 207 / 0 | 207 / 0 |
| ULSG | `pilot_kernel` | **44** / 0 | 198 / 0 | 278 / 0 (5b: the 2 `round_n` sites) |
| VA | `pilot_kernel` | **54** / 0 | 243 / 0 | 243 / 0 |
| DV01 | `dv01_policy` | **0** / 0 | 12 / 0 | 12 / 0 |
| DV01 | `dv01_items` | **2** / 4 | 21 / 25 | 21 / 25 |
| all | reduce kernels (`pilot_reduce` 16, `dv01_reduce` 32), `dv01_price` 3 | outside, float64 by design | | |

- **What remains in the loop is no float64 arithmetic,** only result conversions and stores (`cvt.f64.f32` and
  `st.global.f64` in pairs):
  - the per-policy results of the shipped book (written only when `perpol` is set);
  - the one conversion per block, quantity and month of the partials.

  MYGA's 46 are 23 such pairs.
- **ptxas, f32:** MYGA `pilot_kernel` 159 registers (was 168), 896 B stack, no spills; ULSG 128 registers and 4 B of
  spills; VA 72 registers, 2,928 B stack and 196 B of spills (was 128 registers and 112 B). The compiler chose fewer
  registers and more spills for VA with the float32 reduction. That is a point to watch on the laptop.

**Precision tests, f32 against our own f64** (the loop form, the GPU form run on the CPU, and the GPU form with 5a off;
worst value and ratio to the limit; full listing in `cloud-runs/stable_forms/summary_table.txt`):

| model | max ratio, loop | GPU on the CPU | GPU 5a off | reference | worst test |
|---|---|---|---|---|---|
| MYGA | 0.127 | 0.127 | 0.127 | 0.127 | (i) monthly totals 1.27e-4 / 1e-3; (ii) 9.08e-7 (0.091); (iii) 0.014 |
| ULSG | 0.129 | 0.129 | 0.129 | 0.129 | (iii) state per policy 1.29e-4 / 1e-3; (i) 0.035; (ii) 0.014 |
| VA | 0.291 | 0.291 | 0.291 | 0.291 | (ii) cash-flow sums 2.91e-6 / 1e-5; (i) 0.095; (iii) 0.013 |
| DV01 1 bp, shipped | 0.374 | 0.374 | 0.374 | 0.368 | total DV01 at t0 1.87e-3 / 5e-3; total CS01 5.35e-5 (0.011) |
| DV01 1 bp, twins1050 | 0.406 | 0.406 | 0.406 | | total DV01 at t0 2.03e-3; total CS01 2.63e-5 (0.005) |
| DV01 device-order totals, shipped / twins1050 | | 0.429 / 0.411 | | | total DV01 2.14e-3 / 2.05e-3 |

All pass. The float32 reduction (5a) changes no test's ratio, only a few last digits of the GPU form's (ii) values.
The `(iv)` discrete outcomes are 0 everywhere.

**Checkers, f64** (no Python on PATH; the inputs from `data-prep`):
- Loop and GPU form on the CPU: MYGA, ULSG and VA shipped and timing PASS.
- DV01 1 bp shipped and twins1050 PASS with the new checker copy (rel 1e-7). Loop dv01 max rel 6.1e-10 (shipped) and
  2.8e-8 (twins1050); cs01 7.7e-11 and 9.6e-9.
- The mock-libcuda path: PASS.
- `dv01_25bp` f64 loop: PASS on both books.
- `dv01_device.bin` and `cs01_device.bin` are written by every DV01 GPU run. In f64 they pass the precision test
  against the index-order outputs.

**Loop times** (cloud, 4 vCPUs, timing book, best of 3, seconds):

| model | f64 1 w | f64 4 w | f32 1 w | f32 4 w |
|---|---|---|---|---|
| MYGA | 0.530 | 0.149 | 0.568 | 0.181 |
| ULSG | 0.402 | 0.183 | 0.434 | 0.149 |
| VA | 0.561 | 0.171 | 0.582 | 0.209 |
| DV01 1 bp (twins1050) | 3.014 | 0.813 | 2.850 | 0.773 |

**f32 no longer gains on the CPU.** MYGA f32 took 0.394 s before the stable forms. The stable forms put `expm1`/`log1p`
library calls in the month loop, which cost about 4 ns each in either precision (glibc, measured). MYGA makes about 44
million of them on the timing book (8 per month), about 0.18 s, which accounts for the change. The 4-worker figures on
this shared 4-vCPU machine vary by ±20% between runs.

The precision-study changes were verified again after the `log1p` correction: every loop and GPU output is
bit-identical to the run above.

# Alignment round (coordinator's frozen list; evidence REVIEW-CPU-LOOP.md and REVIEW-GPU.md at 7a821ece)

Only the listed items were changed. The specification is unchanged (lifelib a01b7a0). The route label stays
`cuda-cpp-hosted`.

**(a) R2, GPU kernels: contraction on. Done.** `--fmad=false` is removed from the NVRTC options (`gpu.codon`,
`nvrtc_compile`). The options are now `--gpu-architecture=compute_86 -default-device --std=c++17` (plus
`--ptxas-options=-v` for the sm_86 statistics CUBIN). `--fmad` stays at its default (true), and there is no
`--use_fast_math`. The toolchain JSON in `run.sh` states this.
- The CPU shim (`gpu/shim*.cpp`) stays at `g++ -O2 -ffp-contract=off -fno-fast-math`. The cloud `gpu-check-cpu`
  therefore checks the kernel source without FMA fusion. The device's fused results are judged only by the laptop
  run (checker and precision test on the real `gpu-run` output).
- The float64 PTX counts and `ptxas` figures in `nvrtc.json` change with this (`fma.rn` replaces
  `mul` + `add` pairs). See the gate table below.

**(b) R1 and R3, CPU loop. Confirmed at first. R1 was then replaced by the owner's decision: see "R1 replaced" below; the loop now builds with FMA contraction on.**
- R1:
  - Flags: `codon build -release -exe`. Codon targets the host CPU by default (`-disable-native` is not given). No
    `--fp-contract` or `--enable-unsafe-fp-math`/`no-nans`/`no-infs` options are given, so there is no fast-math.
  - The emitted LLVM IR (`codon build -release -llvm`, MYGA) has no `contract`/`fast`/`reassoc` flags, no
    `llvm.fmuladd` and no `llvm.fma`. A test `a*b + c` compiles to separate `vmulsd`/`vaddsd`.
  - The loop binaries hold a few `vfnmadd132sd` (MYGA 2, DV01 4, ULSG and VA 0). They stay with
    `--fp-contract=off`. Their constants are 0.5 and 2.0: LLVM's exact expansion of `frem x, 2.0`
    (`x − trunc(x·0.5)·2`, exact for a power of two). It comes from our runtime's `pow_f` (`rt.codon`, CPython's float_pow special cases), which
    tests whether the exponent is an odd integer (`fmod(|w|, 2) == 1`) for a negative base (corrected in the speed round: Codon's own `float.__pow__` is a plain `llvm.pow`). This is not contraction of model
    arithmetic, and the result is bit-identical to `fmod`.
- R3: the generator memoises only what the schedule says: `cached` constants and `month_cached` cells. Keyed
  functions are evaluated at every call site. There is no hoisting option and nothing to switch off.

**(c) R4, GPU timing fields. Done** (`gpu.codon`, `gpu_dv01.codon`):
- `best_s`: kernel execution only, the best of the timed passes. Each pass runs every chunk's kernels and the
  reduce kernels (DV01: `dv01_policy`, `dv01_items`, `dv01_reduce` per chunk, then `dv01_price`), then
  `cuCtxSynchronize`, then the clock stops. The per-pass reset is now done and synchronised before the clock starts.
  The reset zeroes the device totals and writes the 32-byte error record; it was inside the timed region before.
- DV01 had a mid-pass copy-back of the book projection end (8 bytes) before `dv01_price`. It is gone: `dv01_price`
  now reads the projection end from device memory (`const i64* bpe_p`; the shim and the host were changed alike).
- `compile_s` = `nvrtc_s` + `module_load_s`:
  - `nvrtc_s` is NVRTC from the generated `kernel.cu` to PTX, timed by `gpu-build` and passed to `gpu-run` as
    `PILOT_NVRTC_S`. The sm_86 CUBIN compile only produces the `ptxas -v` statistics and is not counted.
  - `module_load_s` is `cuModuleLoadData` (the driver's PTX JIT) plus `cuModuleGetFunction`, with no launch.
  - On the CPU-shim route all three are `null`: there is no device module.
- `launches`: the kernel launches of one timed pass (unchanged).
- `peak_device_mb`: the peak of the bytes the process has allocated with `cuMemAlloc` (allocation-based, as R4
  asks).
- New: `transfer_s` = `h2d_s` (book upload) + `d2h_s` (results copied back), and `report_s` (host report: DV01's
  index-order sums and the file writes; the other models' file writes).
- Nothing is `null` on the CUDA route. `warmup_s` (the first full pass) is still reported and also counts kernels
  only.

**(d) R5, DV01 on the GPU. Done.**
- The book was already materialised on the device, one row per policy (rule 5).
- Chunking (rule 6): a first chunk of 1,024 policies is run once untimed, then timed (kernels only). C is scaled to
  about 0.25 s per launch, rounded down to a multiple of 128 and clamped to [128, 65,536]. The CPU-shim route keeps
  2,048.
- `chunk` (C) and `launches` are in the JSON.
- MYGA, ULSG and VA keep their rule-6 calibration (first chunk 8,192; clamp [1,024, 262,144]); R5 names DV01 only.

**(e) PTX kept with the results. Done.**
- `gpu-run` copies the `kernel.ptx` it loads into OUT and names it in the JSON (`"ptx"`).
- `gpu-check-cpu` keeps it in `build/check/MODEL_PREC/`.
- The PTX of this round's builds is in `cloud-runs/alignment/ptx/` (gzip), so the instruction counts can be read
  again.

**Quick gate (cloud, no GPU). All pass.**
- Loop form, f64, shipped book, 1 worker, the pilot's checker: MYGA, ULSG, VA and DV01 (1 bp) PASS. The loop code is
  unchanged in this round.
- GPU form, `gpu-build` and then `gpu-check-cpu` with f64 and f32 for MYGA, ULSG, VA and DV01:
  - 0 failed checks in 8 runs.
  - f64: the checkers on the CPU-run kernel PASS on both books.
  - The mock-libcuda path PASS. It now also exercises the DV01 price kernel reading the projection end from device
    memory.
- The f32 precision tests against our own f64 give the same worst values as the precision-study run: MYGA 1.27e-4
  (ratio 0.127), VA 2.91e-6 (0.291), DV01 shipped 1.87e-3 (0.374), DV01 device-order totals 2.14e-3 (0.429).
- These cloud checks run the shim, which has no FMA fusion. They cannot see R2's effect; the laptop run can.

**PTX after R2** (static counts; `fma.rn` = fused multiply-adds in the whole PTX):

| build | float64 instructions in the month loop / outside (main kernels) | `fma.rn` | ptxas: registers, stack, spills |
|---|---|---|---|
| MYGA f64 | 1,434 / 160 | 248 | 228, 1,400 B, 0 |
| MYGA f32 | 46 / 0 | 225 | 157, 896 B, 0 |
| ULSG f64 | 1,002 / 40 | 172 | 168, 1,808 B, 0 |
| ULSG f32 | 44 / 0 | 90 | 128, 1,040 B, 4 B |
| VA f64 | 2,301 / 81 | 212 | 168, 4,976 B, 250 B |
| VA f32 | 54 / 0 | 157 | 72, 2,928 B, 196 B |
| DV01 f64 | `dv01_policy` 753 / 19; `dv01_items` 1,887 / 43 | 290 | items 168, 920 B, 0; policy 96, 600 B, 0 |
| DV01 f32 | `dv01_policy` 0 / 0; `dv01_items` 2 / 4 | 795 | items 96, 584 B, 0; policy 64, 408 B, 0 |

**MYGA timing book, loop form, before and after the round** (cloud, 4 vCPUs, best of 3, seconds):

| | f64 1 w | f64 4 w | f32 1 w | f32 4 w |
|---|---|---|---|---|
| before | 0.555 | 0.148 | 0.585 | 0.167 |
| after | 0.535 | 0.174 | 0.674 | 0.163 |

The loop code and its binaries are the same in both columns. The differences are noise on this shared machine: the
single runs range 0.53–0.68 s.

**Observations (no change made; frozen list):**
- **The loop form's 4-worker timing-book totals are not bit-reproducible between runs** (up to 1.4e-14 relative;
  2,489 of 7,920 values differ between two runs).
  - The cause: the dynamic schedule (`@par(schedule='dynamic')`) gives each worker different policies from run to
    run, and the workers' partial sums are then added.
  - 1-worker runs are bit-identical between runs.
  - Possible fix, not made: fixed task-indexed partials added in task order.
- **The GPU's device-order totals depend on the chunk C** (the per-block partials are added per chunk). C now
  follows the timed first chunk. The index-order outputs (`dv01.bin`, `cs01.bin`, per-policy results) do not
  depend on C.

## R1 replaced (owner's decision: each platform at its best settings)

- **The change is one flag**: the loop form is built with `codon build -release --fp-contract=fast` (`run.sh`,
  `LOOP_CODON_FLAGS`). There is no source or generator change.
  - Codon's IR carries no `contract` flags. So `--fp-contract=on` fuses nothing; `fast` is the setting at which the
    LLVM back end fuses `a*b + c`.
  - The IR still has no `reassoc`/`nnan`/`ninf`/`nsz`/`afn` flags, so `expm1` and `log1p` and every other form are
    evaluated as written.
  - Fused multiply-adds in the f64 loop binaries: MYGA 18, ULSG 19, VA 110, DV01 34. Before, only the 2–4 exact
    `frem` ones described above.
- **Gate. All pass.**
  - f64 checkers: MYGA, ULSG and VA on shipped and timing; DV01 (1 bp) on shipped and twins1050.
  - f32 precision tests against our own f64 loop (max ratio): MYGA 0.127, ULSG 0.129, VA 0.295 (was 0.291), DV01
    shipped 0.372 (was 0.374), twins1050 0.402 (was 0.406). The `(iv)` discrete outcomes are 0 differences.
- **MYGA timing book, loop form, best of 3, seconds:**

  | | f64 1 w | f64 4 w | f32 1 w | f32 4 w |
  |---|---|---|---|---|
  | contraction off (after the alignment items) | 0.535 | 0.174 | 0.674 | 0.163 |
  | contraction on | 0.623 | 0.161 | 0.541 | 0.150 |

  The single runs range 0.54–0.71 s on this shared 4-vCPU machine. The difference is within the noise: MYGA's
  time is dominated by `pow`/`exp`/`expm1`/`log1p` calls, not by mul-add chains. There was no tuning search.

## Settings used for the benchmark

| setting | value | why |
|---|---|---|
| CPU loop compiler | Codon 0.20.8 (LLVM 20.1.7), `codon build -release -exe`; a model with an item level (DV01) also `--inline-threshold=1000` (speed round) | `-release` is Codon's optimised build (LLVM O3 pipeline). DV01's item month code calls chains of keyed functions; deeper inlining measured −8 to −9% there, and no gain elsewhere (ULSG +2% instructions) |
| generated code: inlining | the item level's keyed functions marked `@inline` (`PILOT_INLINE_KEYED=1`) | DV01 −5% instructions; not applied to single-level models, where it added +0.7–0.9% |
| maths: f64 `pow` | glibc's pow core through `__pow_finite@GLIBC_2.15` (`dlvsym`), fallback `pow` | the same values without the errno wrapper: MYGA −4.8%, DV01 −6.1% instructions |
| data layer | recipes compiled by `setup.sh` | `data-prep` no longer compiles on first use (about 14 s → 0.07 s) |
| CPU instruction set | host-native (Codon's default; `-disable-native` not given) | uses the host's vector extensions and FMA units (LLVM -mcpu=native) |
| FP contraction, CPU loop | `--fp-contract=fast` | the only Codon/LLVM setting that fuses `a*b+c` (no `contract` flags in Codon's IR); it is contraction only, without reordering |
| fast-math, CPU loop | none (`--enable-unsafe-fp-math`, `no-nans`, `no-infs`, `no-signed-zeros`, `approx-func` all off) | the owner's limit 2: no reordering or simplification |
| link-time optimisation | not applicable: Codon compiles the whole program (generated model, runtime, stdlib) as one LLVM module | whole-program optimisation is already what LTO would add |
| PGO | none | Codon has no profile-guided build option (allowed in the speed round if it gained) |
| CPU workers | `@par(schedule='dynamic')` over tasks of consecutive policies; 1 and 4 workers measured | the dynamic schedule balances uneven policy terms |
| GPU kernels | NVRTC 13.0.88, `--gpu-architecture=compute_86 -default-device --std=c++17`; `--fmad` default (true), no `--use_fast_math` | R2 |
| GPU module | PTX JIT-loaded by the driver (`cuModuleLoadData`) for the device present | the driver's default; `compile_s` includes it |
| GPU launch | blocks of 128 threads; chunk C calibrated by timing a first chunk (DV01: 1,024, C in [128, 65,536]; others: 8,192, C in [1,024, 262,144]) | R5 / rule 6 |
| GPU CPU-emulation shim (cloud checks only) | `g++ -O2 -std=c++17 -ffp-contract=off -fno-fast-math` | not benchmarked; it emulates the kernel source in lockstep for the checks |
| host programs and tools (GPU host, generator, data-prep) | `codon build -release` | not in the timed regions |

# Speed round (owner decision, PILOT-EVALUATION.md e4f91ce6): the execution as fast as Codon allows

Started 14:48 UTC, budget 2 hours. The model, its arithmetic and the caching extent are fixed (see the coordinator's
rules). No GPU here.

## Profile (callgrind, a portable copy of each loop binary, 1 worker)

Valgrind cannot run the host-native binaries (AVX-512), so the profile uses `-disable-native` copies. Function
names come from assembling Codon's `-asm` output with local labels kept (`as -L`).

| model | generated month code | `pow` (glibc core + wrapper) | `expm1` + `log1p` | other |
|---|---|---|---|---|
| MYGA | 62% | 19% | 15% | Codon runtime 3.5% (OpenBLAS thread start, outside the timed passes) |
| ULSG | 69% | 9% | 16% | |
| VA | 81% | 3% | 6% | |
| DV01 (twins) | 57%: `policy` 35%, keyed `k_mkt_rate` 10%, `k_mkt_shock_weight` 6%, `k_mkt_price` 5% | 28% | 13% | |

Inside the generated code (VA's instruction mix):
- loads 20%, stores 13%, compare-and-branch about 25%;
- floating-point arithmetic about 7%.

The data arrays and history rings are already raw pointers (`Ptr`): there are no list bounds checks in the month
code. The "list bounds checks" starting point does not apply to this back end.

Measurement:
- Wall time on this shared 4-vCPU machine varies ±10% between runs of the same binary. Each A/B is therefore run
  interleaved, best of 5 per run, over 3–4 rounds (min of the rounds).
- It is backed by callgrind instruction counts (deterministic) on the portable builds.

## Changes kept

1. **DV01: the item level's keyed functions are inlined.**
   - The generator marks them `@inline` (`PILOT_INLINE_KEYED=1`, default; item level only).
   - The loop build of a model with an item level uses `--inline-threshold=1000`.
   - Instructions −5% (`@inline` alone).
   - Time, twins1050, 1 worker: −8.0% and −9.4% (threshold alone, two A/Bs); a further −4.1% with `@inline` (B faster
     in 2 of 3 rounds); −2.1% for `@inline` against the base, B faster in all 4 rounds.
   - Outputs bit-identical.
   - MYGA, ULSG and VA generate byte-identical code, so they cannot lose.
   - Applied to all models instead, the counts were MYGA +0.9%, ULSG +0.7–2%, VA −0.8%; so the change was
     restricted to the item level.

2. **f64 `pow` without glibc's errno wrapper.** `rt.codon` calls `__pow_finite@GLIBC_2.15` (found with `dlvsym`).
   - That symbol is glibc's alias of `__ieee754_pow`: the same ifunc-selected core (`__ieee754_pow_fma`) that `pow`
     calls after its errno wrapper. The values are identical; the wrapper only sets errno, which nothing reads.
   - Falls back to `pow` if the symbol is absent (another C library). `PILOT_POW_WRAPPER=1` forces `pow`.
   - `powf` has no wrapper (it is the same ifunc as `__powf_finite`), so f32 is unchanged.
   - Instructions: MYGA −4.8%, DV01 −6.1%.
   - Time, 1 worker: MYGA −6.7% (timing book); DV01 −0.9% at the best (rounds −9.2%, −1.8%, +1.1%).
   - Outputs bit-identical on both. Gate PASS for all four models; `gpu-check-cpu dv01 f64` 11 of 11.

3. **The data layer's recipes are compiled by `setup.sh`**, next to the generator, instead of on the first use by
   `data-prep`.
   - `data-prep` still rebuilds a recipe whose source is newer.
   - Each recipe compiles in about 14 s here. `data-prep myga` wall time was about 14 s on first use (the laptop
     reported 12–15 s); it is now 0.07 s, of which the recipe runs 0.013 s (`prepare_s`).
   - Output files bit-equal to the earlier preparation (all files compared).

## Tried and dropped

| change | result |
|---|---|
| `--inline-threshold=1000` for every model | instructions MYGA −2.0%, ULSG +2.0%, VA −1.0%; ULSG loses |
| `@inline` on every keyed function | MYGA +0.9%, ULSG +0.7% instructions |
| ring-buffer and discrete-cell stores moved to the end of the month iteration (generator; only rings whose reads all have shift < 0, so no read can reach the current month) | MYGA −1.8% instructions, −1.2% time: below 3% |
| `State` allocated inside `run_policy` (so LLVM sees it as not aliasing the rings and data) | VA −2.2% time (worse), within noise |
| `OPENBLAS_NUM_THREADS=1` (stops the 3 spinning BLAS threads Codon's runtime starts) | no measurable change at 1 or 4 workers: the spinning ends before the timed passes |

## Before and after (CPU loop, f64)

- "Before" = the binaries built from commit 4fae3b38 (the state before the speed round); "after" = the current
  build.
- Interleaved runs, best of 5 per run, 3 rounds, seconds; timing book (DV01: twins1050). Instructions:
  callgrind, portable builds, 1 worker, small books.
- Wall time on this machine varies ±10% between runs. The instruction counts are the deterministic evidence: VA's
  code changed only in its few `pow` calls, so its 1-worker time gain is noise.

| model | 1 worker before → after | gain | 4 workers before → after | gain | instructions |
|---|---|---|---|---|---|
| MYGA | 0.556 → 0.517 | 7.0% | 0.154 → 0.141 | 8.1% | −5.5% |
| ULSG | 0.390 → 0.369 | 5.3% | 0.154 → 0.143 | 7.1% | −2.6% |
| VA | 0.565 → 0.516 | (8.8%, noise) | 0.187 → 0.189 | −0.9% (noise) | +0.3% (start-up `dlvsym`) |
| DV01 (twins1050) | 3.476 → 2.931 | 15.7% | 0.897 → 0.817 | 8.9% | −11.1% |

Outputs:
- 1 worker: MYGA, VA and DV01 are bit-identical before and after.
- ULSG differs in 11 timing-book values by at most 5.4e-14 relative:
  - Before, `pow_f` used `iv ** iw`, which Codon emits as LLVM's `llvm.pow` intrinsic. LLVM may rewrite that
    intrinsic for particular arguments.
  - After, every call goes to glibc's pow core, as CPython calls C `pow`. With `PILOT_POW_WRAPPER=1` the values
    are the same, so the core is not the cause.
  - The checkers pass.
- 4 workers: outputs differ by about 1e-14 between any two runs (the dynamic schedule; see the alignment round).

## GPU candidates (not done: no GPU here, and none has a benefit that is clear without measuring)

1. **VA's per-thread state in local memory.**
   - Stack: 4,976 B in f64, 2,928 B in f32. Spills: 250 B in f64, 196 B in f32 (72 registers).
   - The fix would move the history rings to a structure-of-arrays layout in global memory, coalesced across the
     block's threads, or to shared memory for short rings.
2. **Load the sm_86 CUBIN when the device is sm_86.** This moves the PTX JIT from `cuModuleLoadData` into NVRTC. It
   changes `compile_s` only, possibly not at all.
3. **Register cap.** `__launch_bounds__(128, minBlocks)` or `-maxrregcount` for the f64 kernels (MYGA 228, ULSG
   168, VA 168 registers), trading spills for occupancy.
4. **DV01 items kernel.** The keyed functions of the item level are already inlined by NVCC. Its 168 f64
   registers are the occupancy limit.
5. **The `pow` route on the device.** `Py::Pow`'s special cases before CUDA `pow`. These are cheap branches; the
   benefit is unclear.

## Not tried (outside the budget or the rules)

- **Vectorising across policies** (4–8 policies per SIMD lane group). The month code is branchy and calls scalar
  libm, and glibc's vector maths (libmvec) is only accurate to 4 ulp. This is the largest remaining structural
  lever, and a large rewrite.
- **Current-month cells as local variables instead of `State` fields.** The ring-store experiment suggests the
  reloads are a small part of the cost (−1.8% instructions).
- **PGO.** Codon has no profile-guided build option.
- **Own `log1p`/`expm1`.** `expm1` is already a direct ifunc with no wrapper. `log1p`'s wrapper is about 10% of its
  7% share, under 1% in total.

## Finding: ULSG f32 GPU-form test (iii) 4.8e-3 in the runner's cloud gate (lifelib cee8e75)

**Cause: a stale GPU build was reused.** The kernel and the shim were not at fault.
- The runner's MYGA, ULSG and VA GPU builds have no `ptx_f64_instructions` in their `nvrtc.json`, a field every
  `gpu-build` writes since 53fa9f39. So they predate the stable forms. DV01's build has it.
- `gpu-check-cpu` rebuilt only when `gpuhost` or `nvrtc.json` was missing, so it checked those old builds against
  the current schedule. Their figures are the old ones: ULSG f32 (iii) 4.82e-3 is the value REPORT.md records for ULSG
  f32 before the stable forms; (i) 4.95e-4 against 3.48e-5 now.
- The same check here at 4fae3b38 and now passes: (iii) 1.29e-4, ratio 0.129, the same as the loop form.
- The device kernel was not affected: a fresh `gpu-build` generates the stable forms into `model.cuh` for both the
  device and the shim.

**Fix (run.sh):**
- Every `loop-build` and `gpu-build` writes `DIR/stamp`, a hash of all its inputs: the schedule, `gen.codon`,
  `rt.codon`, `run.sh`, the loop drivers or the GPU host, `gpu/*`, and the switches.
- `gpu-check-cpu` rebuilds a GPU build whose stamp differs, its f64 reference build included.
- The f64 reference outputs of an f32/mixed precision test carry the stamp of the build that made them, and are
  regenerated when it differs.
- `loop-run` and `gpu-run` refuse a stale build with "stale build ... rebuild".
- Tested:
  - A stamp-less ULSG f32 build is rebuilt by `gpu-check-cpu` and passes (iii) 1.29e-4.
  - `loop-run` on a stamp-less build is refused.
  - ULSG and DV01 f64/f32 `gpu-check-cpu` pass with stamped builds and references; the loop gate passes for all
    four models.

## Ideas bulletins 1 and 2 (coordinator), checked against this back end

| idea | here |
|---|---|
| month-major tables / unchecked reads | the month code already reads raw `Ptr` arrays. The per-policy tables are `[offset][row]` with only 9–23 rows, so a policy's months sit 9–23 values apart and the data stay in cache |
| host instruction set, whole program | host-native by default; one LLVM module (no LTO step to add) |
| scalars as literals, thread pool, DV01 task size | already so: literals in `genmod`, OpenMP's pool, clamp(ceil(N/8W), 64, 4096) |
| forced inlining of helpers (C/C++ VA) | LLVM already inlines everything in VA's `run_policy` except `p_unit_growth_any` (3.2% of instructions, its own body). Forcing `@inline` on all keyed functions: VA −0.8%, MYGA +0.9%, ULSG +0.7% instructions. Kept only for DV01's item level (change 1) |
| no errno in maths calls | done for `pow` (change 2). `expm1` has no wrapper; `log1p`'s glibc wrapper has no exported core (about 1% of the total) |
| no index/history range checks | not done: the generator has no proof of the offsets, and the error flags are outputs |
| one worker per physical core | `PILOT_BIND_CORES=1` (opt-in) sets libomp `OMP_PLACES=cores`, `OMP_PROC_BIND=spread`. Here (4 vCPUs, no SMT) it was 8% slower at 4 workers (0.147 against 0.136 s), so it is off by default; worth one A/B on the laptop at 8 workers |
| PGO | Codon has no option |

## Transferable ideas (for the next bulletin)

1. **Call the maths core without the errno wrapper when the library exports it.** glibc keeps `__pow_finite`
   (`GLIBC_2.15`), an alias of the pow core. Any platform that calls C `pow` (Codon, Julia via `ccall`, .NET
   P/Invoke, Rust FFI) can bind to it with `dlvsym`, with a `pow` fallback. The values are identical. Here: MYGA
   −4.8%, DV01 −6.1% instructions, MYGA −6.7% time. For C/C++ this is what `-fno-math-errno` does.
2. **Inline the item level's keyed-function chain for DV01.** Here: an `@inline` attribute plus a higher inline
   threshold for that build only, −8 to −16% on DV01 with bit-identical outputs. Applying it to single-level models
   gained nothing here, because LLVM had already inlined them.
3. **Build stamps.** Hash every input of a build and refuse or rebuild on a mismatch. This is a correctness lesson,
   not speed: a stale build produced a false precision failure.
4. **Compile helper tools at setup, not on first use** (`data-prep`: 14 s → 0.07 s wall time).

## Ideas bulletin 3 (coordinator), tried here

No change kept. The generator and drivers are as at cc3611bc.

| item | here | result |
|---|---|---|
| 1. guard-free month step | applies to VA only (`max_delay` 11; MYGA, ULSG and DV01 have no per-cell range tests). Built as one test per month, `T0 + DMAX <= t0 < L`, choosing an unguarded copy of the body. Proof: for 0 ≤ delay ≤ DMAX every cell month t0 − delay lies in [T0, L) | VA **+7.7% instructions**, about 20% slower: the month function doubles (4,555 → 5,028 lines) and LLVM optimises it worse. Outputs also changed in the last bits (different contraction in the larger function). Dropped |
| 2. totals-only loop | the timing runs already accumulate into the worker totals through a raw pointer, with no per-policy buffer | nothing to do |
| 3. finer worker tasks, ceil(N/64W) in [1, 4096] | 4 workers, best of 4–5 interleaved rounds | MYGA +3.3%, ULSG +6.9%, DV01 +0.3%, VA −2.9% (rounds split 2:3) and −11% in a first run. VA may lose, so it was not kept. Worth repeating on the laptop at 8 workers |
| 4. totals in [month][quantity] layout | not tried: needs the per-policy result and DV01 driver layouts transposed, and is a cache effect that instruction counts cannot show | — |
| 6. split large month functions | a .NET JIT effect; LLVM has no such budget | — |
| 7. pow's common case first | `pow_f` tests base > 0, ≠ 1, exponent finite and non-zero first, then calls the core | DV01 −1.0% instructions, outputs identical: below 3%. Dropped |
| 8. placement | `PILOT_BIND_CORES=1` exists for the laptop's A/B | — |

# Summation order is free (owner correction, PILOT-EVALUATION.md 66aa99f7)

## GPU form: the book in descending projection horizon (default; `PILOT_GPU_SORT=0` turns it off)

How:
- All kernels take a permutation `perm` (optional) and read their policy as `n = perm[n0 + i]`. Book rows,
  per-policy outputs (`perpol`, `disc`, DV01's `liability_pv`) and the error record's first policy all use that
  own index, so nothing has to be mapped back. The host passes the outputs' base pointers.
- One untimed pass with `lens` records each policy's horizon (`L` after the horizon cap; DV01: the top level).
  The host sorts stably by (−L, index) and uploads the permutation.
- Calibration and the timed passes then run in that order. `sort_s` reports the cost (outside every timed field).
- The JSON also reports `book_order` and `warp_lane_use`.

Why: the lanes of a warp run until the warp's longest policy ends. `warp_lane_use` = Σ L / Σ over warps (32 ×
longest L), as given → sorted (static, from the recorded horizons):

| book | as given | sorted | lane-months saved |
|---|---|---|---|
| MYGA timing (11,200) | 0.875 | 1.000 | 12.5% |
| ULSG timing (9,000) | 0.682 | 0.999 | 32% |
| VA timing (6,647) | 0.851 | 0.998 | 15% |
| DV01 twins1050, top level | 0.994 | 0.994 | none (the twins' horizons are nearly equal) |

The month-loop work of the main kernels shrinks about in proportion; the laptop measures it. The shipped books
(fewer than 32 policies, one warp) are unchanged.

Checks (owner ruling: correctness by tolerance; bit-equality only information):
- `gpu-check-cpu` for all four models in f64 and f32: no failed check. The f64 checkers pass on both books; the
  f32 precision tests are as before (DV01 total DV01 1.87e-3 / 2.03e-3).
- `PILOT_GPU_SORT=0` was checked on MYGA f64.
- The mock-libcuda check no longer requires bit-equality with the shim run: f64 is judged by the checker, f32 by
  an error-free run, and bit-equality is reported as information.

## CPU loop

Nothing held back by the order:
- The loop form runs one policy per worker at a time, so the horizon order does not matter there. JAX gained from
  it because it vectorises across policies.
- The 4-worker totals' run-to-run differences (alignment-round observation) are now within the rules.
- Finer tasks (bulletin 3) remain the one order-related CPU candidate for the laptop.

GPU block size and reduction tree: unchanged (128; warp tree, then warps, then blocks). A different choice needs a
device to judge.
