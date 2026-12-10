# python (the incumbent's Python/Cython stack): back-end report

Numbers marked "cloud" were measured on the agent's machine (4 cores, no GPU) by `cloud_runs.sh`; their JSON is in
`results/cloud/`. The laptop numbers come from the runner.

## Summary

- **No GPU execution was done in the cloud.**
- Delivered, for MYGA, ULSG and VA, each in `f64`, `f32` and `mixed`:
  - **loop form**: generated C bodies driven by Cython, `nogil`, OpenMP workers. All checks pass: the shipped book
    and the timing book on 1 worker are bit-equal to the references, and 4 workers are within tolerance.
  - **GPU form**, route `cuda-cpp-hosted`: the same generated bodies as CUDA C++, with a block-partial kernel,
    compiled by NVRTC at run time through CuPy. Checked without a GPU:
    - NVRTC compiles the kernel to PTX for sm_86, and nvJitLink assembles the sm_86 cubin (registers, stack and
      spills are recorded);
    - the kernel's per-thread code runs on the CPU in the GPU's block and reduction order. f64 is bit-equal on every
      shipped book; f32 and mixed are judged by the precision test.
  - **precision tests** for f32 and mixed against this back end's own f64, loop and GPU form. All PASS except ULSG
    f32, which fails test (iii) at 4.82e-3 exactly as the reference interpreter predicts (`PRECISION.md`); ULSG mixed
    passes.
  - books of any N (`totals_N.bin`). A 100,000-policy loop run is in `results/cloud/`.
- **Missing:** any run on a GPU (`gpu-run` is written, not executed), and stage 2 (nested levels; `gen.py` stops
  with "not generated yet" when a schedule has `levels`).
- Three things to know:
  1. **One generated source serves the CPU loop, the GPU kernel and the GPU check.** `gen.py` writes each model's
     bodies once as C. The CPU, CUDA and shim builds differ only by `pyrt.h`'s macros (`__device__` or
     `static inline`).
  2. **The GPU route is hosted CUDA C++**, not Numba. CuPy 14.0.1 RawModule with NVRTC 13.0 needs the driver only,
     no CUDA Toolkit, and its kernel is checkable without a GPU (NVRTC, nvJitLink, the CPU shim). A Numba CUDA
     kernel would be a second generated dialect (Python), with typing and FMA control to work out; it was not
     attempted in the 3 hours.
  3. **Builds are short here:** 8–9 s per model and precision for the loop form, 0.4–6 s of NVRTC per GPU kernel,
     against minutes for the platform's modelx-cython route.

## Tool chain

| item | value |
|---|---|
| language and version | CPython 3.13.18 (cloud; `setup.sh` uses the system `python3`), Cython 3.3.2, NumPy 2.5.5, setuptools 84.2.1 |
| CPU compiler / JIT and flags (FMA contraction, fast-math) | gcc 13.3 through Cython's extension build: `-O3 -march=native -ffp-contract=off -fopenmp`, the harmonised models' flags; no fast-math, no FMA contraction |
| parallel mechanism for W workers | OpenMP threads: Cython `prange` over tasks, `schedule='dynamic'`, chunk 1 (the shared counter); a task = `clamp(ceil(N/(8W)), 64, 4096)` consecutive policies; per-worker float64 totals added in worker order; W = 1 is a plain loop |
| GPU route: native or `cuda-cpp-hosted`; library and version; why this one | `cuda-cpp-hosted`: CuPy 14.0.1 (`cupy-cuda13x`) RawModule, NVRTC 13.0.88. It reuses the generated bodies unchanged (one semantics for CPU and GPU), needs only pip wheels and the driver, and is fully checkable without a GPU. Not the reference route a: the source is generated here from the schedule JSON, with this back end's own runtime header and driver |
| GPU compiler (to PTX / SPIR-V / cubin) and FMA setting | NVRTC 13.0.88, `--gpu-architecture=compute_86` (check) or `sm_<device>` (run), `--fmad=false`; nvJitLink 13.0.88 assembles the sm_86 cubin for the check |
| CUDA version needed; driver-only or Toolkit | driver supporting CUDA 13.0 or newer; no Toolkit (NVRTC, nvJitLink and CuPy are wheels). With a driver older than 13.0, PTX loading would fail |
| `pow` used (CPU, GPU) | CPU: glibc `pow` / `powf`; GPU: libdevice `pow` / `powf` (NVRTC built-ins), after CPython's special cases in `pyrt.h` |
| `round` | native, as the owner allows: `round(x, n)` = `nearbyint(x·10ⁿ)/10ⁿ` (ties to even; n ≤ 22), `round(x)` = `nearbyint`; no decimal emulation. Shipped f64 still bit-equal on all three models |
| how the code is produced from the schedule and its size | generator `gen.py` (354 lines) writes one C header per model and precision (MYGA 1,954, ULSG 1,709, VA 4,281 lines); hand-written: `pyrt.h` 166 (built-ins), `loop.pyx` 87 (CPU driver), `shim.pyx` 103 (CPU check in GPU order), `kernel_driver.cuh` 71 (GPU driver), `backend.py` 495 (commands, books, NVRTC and nvJitLink through ctypes, CuPy run) |

## Correctness (cloud)

Loop form, f64 (`results/cloud/loop_checks.txt`):

| model | shipped | timing, 1 worker | timing, 4 workers |
|---|---|---|---|
| MYGA | 110,880/110,880 within tolerance, 110,880 bit-equal | 7,920/7,920, 7,920 bit-equal | 7,920/7,920, 2,965 bit-equal |
| ULSG | 102,195/102,195, 102,195 bit-equal | 11,355/11,355, 11,355 bit-equal | 11,355/11,355, 6,220 bit-equal |
| VA | 338,100/338,100, 338,100 bit-equal | 14,700/14,700, 14,700 bit-equal | 14,700/14,700, 3,525 bit-equal |

### Loop form (cloud CPU, 4 cores; timing book; best of 3 after a warm-up)

| model | precision | build s (generate + Cython/C) | shipped check | 1 worker s | 4 workers s | policies/s (4) |
|---|---|---|---|---|---|---|
| myga | f64 | 0.01 + 7.6 | see checks | 0.688 | 0.172 | 65,156 |
| myga | f32 | 0.00 + 7.7 | see checks | 0.542 | 0.144 | 77,946 |
| myga | mixed | 0.00 + 7.6 | see checks | 0.535 | 0.140 | 79,810 |
| ulsg | f64 | 0.00 + 8.1 | see checks | 0.491 | 0.122 | 73,951 |
| ulsg | f32 | 0.00 + 8.2 | see checks | 0.388 | 0.104 | 86,706 |
| ulsg | mixed | 0.00 + 7.9 | see checks | 0.394 | 0.114 | 79,054 |
| va | f64 | 0.01 + 8.8 | see checks | 1.149 | 0.308 | 21,577 |
| va | f32 | 0.01 + 9.0 | see checks | 1.194 | 0.319 | 20,820 |
| va | mixed | 0.01 + 8.9 | see checks | 1.202 | 0.306 | 21,709 |

### GPU form checked without a GPU (`gpu-check-cpu`)

| model | precision | NVRTC -> PTX | sm_86 cubin: registers, stack, spills | shipped (CPU run, GPU order) | timing (CPU run, GPU order) | precision test |
|---|---|---|---|---|---|---|
| myga | f64 | ok (211 KB, 1.26 s) | 255 regs, 1536 B stack, 108 B spill | PASS 110880/110880 in tol, 110880 bit-eq; max rel 0.000e+00 | PASS 7920/7920 in tol, 2963 bit-eq; max rel 1.409e-13 | (reference) |
| myga | f32 | ok (193 KB, 1.23 s) | 250 regs, 928 B stack, 0 B spill | 81095/110880 in tol, 54971 bit-eq; max rel 2.069e-05 | 3354/7920 in tol, 2952 bit-eq; max rel 1.795e-05 | precision myga: PASS |
| myga | mixed | ok (193 KB, 1.15 s) | 250 regs, 928 B stack, 0 B spill | 81095/110880 in tol, 54971 bit-eq; max rel 2.069e-05 | 3354/7920 in tol, 2952 bit-eq; max rel 1.795e-05 | precision myga: PASS |
| ulsg | f64 | ok (118 KB, 0.47 s) | 248 regs, 1816 B stack, 0 B spill | PASS 102195/102195 in tol, 102195 bit-eq; max rel 0.000e+00 | PASS 11355/11355 in tol, 6203 bit-eq; max rel 9.198e-14 | (reference) |
| ulsg | f32 | ok (111 KB, 0.43 s) | 224 regs, 1048 B stack, 0 B spill | 85336/102195 in tol, 81834 bit-eq; max rel 4.221e-04 | 6448/11355 in tol, 6184 bit-eq; max rel 2.357e-04 | precision ulsg: FAIL |
| ulsg | mixed | ok (111 KB, 0.46 s) | 224 regs, 1056 B stack, 0 B spill | 85336/102195 in tol, 81834 bit-eq; max rel 3.078e-05 | 6448/11355 in tol, 6184 bit-eq; max rel 2.522e-05 | precision ulsg: PASS |
| va | f64 | ok (617 KB, 5.44 s) | 152 regs, 4880 B stack, 0 B spill | PASS 338100/338100 in tol, 338100 bit-eq; max rel 0.000e+00 | PASS 14700/14700 in tol, 3535 bit-eq; max rel 7.686e-14 | (reference) |
| va | f32 | ok (600 KB, 5.61 s) | 146 regs, 2880 B stack, 0 B spill | 258230/338100 in tol, 225952 bit-eq; max rel 1.461e-04 | 4612/14700 in tol, 3385 bit-eq; max rel 1.689e-05 | precision va: PASS |
| va | mixed | ok (600 KB, 6.13 s) | 146 regs, 2880 B stack, 0 B spill | 258230/338100 in tol, 225952 bit-eq; max rel 1.461e-04 | 4612/14700 in tol, 3385 bit-eq; max rel 1.689e-05 | precision va: PASS |

### Precision tests (against this back end's own f64)

| model | form | variant | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result |
|---|---|---|---|---|---|---|---|
| myga | loop | f32 | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS  | PASS |
| myga | GPU (CPU run) | f32 | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS  | PASS |
| myga | loop | mixed | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS  | PASS |
| myga | GPU (CPU run) | mixed | PASS 1.40e-04 | PASS 9.43e-06 | PASS 2.14e-05 | PASS  | PASS |
| ulsg | loop | f32 | PASS 4.95e-04 | PASS 3.50e-06 | FAIL 4.82e-03 | PASS  | FAIL |
| ulsg | GPU (CPU run) | f32 | PASS 4.95e-04 | PASS 3.50e-06 | FAIL 4.82e-03 | PASS  | FAIL |
| ulsg | loop | mixed | PASS 1.21e-04 | PASS 3.50e-06 | PASS 1.29e-04 | PASS  | PASS |
| ulsg | GPU (CPU run) | mixed | PASS 1.21e-04 | PASS 3.50e-06 | PASS 1.29e-04 | PASS  | PASS |
| va | loop | f32 | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS  | PASS |
| va | GPU (CPU run) | f32 | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS  | PASS |
| va | loop | mixed | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS  | PASS |
| va | GPU (CPU run) | mixed | PASS 1.35e-04 | PASS 3.95e-06 | PASS 1.79e-05 | PASS  | PASS |


The GPU-form f32 and mixed checker lines are information. The checker's float64 tolerance is not the binary32 test;
the largest relative difference to the references, of each quantity's largest value, is given instead. MYGA and VA
have empty double sets, so their mixed build equals f32 (same PTX).

**Against the reference interpreter (`PRECISION.md`):** ULSG f32 (iii) 4.82e-3 at `sg_pp`, policy 2, month 731, the
same value and place; ULSG mixed (i) 1.21e-4 at `av_pp`, (iii) 1.29e-4; MYGA and VA pass as there.

## Verification without a GPU (`gpu-check-cpu`)

- **Verified:** for each model and precision, NVRTC compiles the generated kernel to PTX (compute_86, `--fmad=false`),
  and nvJitLink assembles it into an sm_86 cubin. Registers, stack and spills are in the table above.
  - MYGA f64 spills 108 bytes at 255 registers.
  - VA uses the most stack: 4,880 B per thread in f64, 2,880 in f32.
- **Verified:** the kernel's per-thread code (`PolInit`, `Month`, `Disc` from the same `model.h`) on the CPU, driven
  by `shim.pyx` as `kernel_driver.cuh` drives it:
  - blocks of 128 stepping through the months together;
  - the warp tree 16, 8, 4, 2, 1, the warps in order, one float64 partial per block, quantity and month;
  - blocks added in block order.
  - Results: shipped book per policy, f64 bit-equal for all three models; timing book within tolerance; precision
    tests as above.
- **Not verified before the laptop:**
  - `gpu-run` itself: CuPy's NVRTC compile for the device, the uploads, the launches with chunking, the copies back;
  - the shuffle and `__syncthreads` behaviour on the device;
  - timings and `peak_device_mb`.

  In the cloud `gpu-run` returns `ok: false` ("CUDA driver version is insufficient") with its JSON
  (`results/cloud/gpu-run_myga_shipped_f32.json`).

## Timings (cloud CPU only; the laptop table comes from the runner)

The loop-form table above (timing book, best of 3 after a warm-up, 4-core cloud machine). On the CPU, f32 gains
about 20% on MYGA and ULSG and nothing on VA: the generated code is scalar, one policy per thread, with no SIMD
across policies. A 100,000-policy MYGA book in f32 on 4 workers took 1.33 s (75,278 policies/s, cloud).

## Device memory per policy

- Book data, materialised per policy: MYGA 320 / 248 bytes (f64 / f32 build), ULSG 224 / 172, VA 432 / 316; shared
  tables and scalars once.
- Partials per block of 128: Q·T·8 = MYGA 63,360 bytes, ULSG 90,840, VA 117,600.
- Local memory per thread (state and rings), the cubin's stack frame: MYGA 1,536 / 928 B, ULSG 1,816 / 1,048,
  VA 4,880 / 2,880 (f64 / f32).
- Largest chunk 262,144 policies: partials of 124 MiB (MYGA), 177 MiB (ULSG), 230 MiB (VA). The chunk is chosen at
  run time from a first chunk of 8,192, to about 0.25 s per launch.

## Differences from BACKEND-TASK.md and why

- **The loop form's per-model code is C emitted by the generator, driven by Cython,** not Cython syntax. The
  coordinator asked for generated Cython. I chose one C text for the bodies so that the CPU loop, the GPU kernel and
  its CPU check share one semantics. The loops over policies, tasks and workers are Cython, `nogil`. The bodies are
  ordinary C functions (constants, month cells, pure and keyed functions, cached pure functions with a per-month
  cache), the state is one stack record per task, and nothing is allocated in the policy or month loop.
- **Rounding** is native (owner's rule 1), not Python's exact decimal rounding.
- **FMA:** `-ffp-contract=off` on the CPU and `--fmad=false` on the GPU (no contraction, as the task asks; the owner
  allows the tool chain default).
- **The GPU book is materialised** (one data row per policy on the device), and the loop form indexes the shipped
  rows (`n mod P`), as the spec allows.
- **Stage 2 is not started** (as instructed). The generator is per body and per level-agnostic State, so levels add
  a second State and body prefix per level; the GPU kernel already has the per-chunk launch structure SPEC 10 needs.

## Open points for the coordinator

- `gpu-run` has never executed. On the laptop it needs a driver for CUDA 13.0 or newer. Run
  `./run.sh gpu-check-cpu MODEL f64` first: it builds the reference outputs that the precision test reads.
- `setup.sh` pins NumPy 2.5.5, Cython 3.3.2, setuptools 84.2.1, cupy-cuda13x 14.0.1, nvidia-cuda-nvrtc 13.0.88 and
  nvidia-nvjitlink 13.0.88, on the system `python3` (3.12 on Ubuntu 24.04). The pins installed and ran in the cloud
  on Python 3.13.

## Note added after stage 1: DV01 prototype (before the owner's decision)

Stage 2 was started here before the owner replaced the incumbent with the C/C++ candidate. It stays in this entry
as a prototype; MYGA, ULSG and VA behave as before:
- `gen.py` generates both levels: the policy level, and the valuation level prefixed `v_`. It handles the loop
  start, the item parameters and imports as State fields, and `v_SetItem`.
- `dv01_loop.pyx` + `nested.py` give the CPU loop. On shipped and twins1050 (1 and 4 workers), liability_pv and
  dv01 are bit-equal and cs01 is within tolerance. twins1050 takes 3.50 s on 1 worker and 0.93 s on 4 (cloud).
- `kernel_dv01.cuh` + `shim_dv01.pyx` give the GPU form of spec 10 (policy kernel, item-major item kernel,
  reductions), checked without a GPU. NVRTC and nvJitLink build it (dv01_item: 207 registers, 920 B stack, f64).
  The CPU run in GPU order gives bit-equal liability_pv and CPU dv01.
- `find_double_dv01.py`: no double set of size 2 or less passes (`results/dv01/double_search_size_le2.jsonl`).
  The stage-2 work continues in `backends/cpp/`.
