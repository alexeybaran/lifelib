# Loop-GPU pilot: from relationships to a fixed loop, on CPU and GPU

Date: 2026-12-09. Model: the standalone MYGA liability model (`MYGA_US_SEC`, 127 Cells), inputs and references as
verified in `../round2/myga-inputs/` (copied to `inputs/`). The GPU figures are **empty** until the owner runs
`run_pilot.ps1` on the laptop (see [README.md](README.md)). Every figure below was measured; where something
was not measured, this report says so.

## 1. Question and answer so far

Can a tool take the same relationship-style formulas (each Cell defined by its relation to other Cells, e.g.
`av_pp(t)` from `av_pp(t - 1)`) and produce a fixed schedule, without the modeller writing the sequential form?
That schedule is one loop over months in which every Cell is computed in dependency order. The follow-up
questions are how much faster that is than memoised recursion on a CPU, and whether it runs on a GPU.

- **The conversion: yes, for this model, with no hand-written rule.** The tool converts all 127 Cells of MYGA
  automatically. That covers state chains, data-dependent branches per policy, Cells keyed by policy year with a
  13-month look-back, table lookups and interpolation, scenario rates read at data-dependent months, and
  per-policy projection lengths. It needs only a 10-line declaration (`model_config.json`). The generated code
  keeps one block per Cell, with the original formula as a comment above it.
- **CPU, loop against memoised recursion:** same machine, same compiler, same generator, results checked. The
  loop form is **4.3–4.5 times faster** on one thread and on all four cores, at every book size (section 5).
- **GPU:** the same kernel body compiles for the owner's GPU (sm_86) with the real NVRTC 13.5, using 166 registers
  per thread and a 624-byte stack frame, with no spills. Its driver logic runs and is verified on the CPU. **The
  real GPU run and its speed are not yet measured.**

## 2. What the scheduler does

`looptool/` (Python, 1,657 lines including comments) reads `formulas.json`, one Python `def` per Cell, and
`model_config.json`. Nothing in the tool names a MYGA Cell.

1. **Parse** each Cell with Python's `ast`, then classify it by signature. There are four kinds:
   - constant per policy: no argument;
   - function of the month: first argument `t`;
   - keyed by another index: e.g. `free_wd_allow(y)` by policy year, `mort_rate_at(a)` by age;
   - two-argument: `t` plus a constant, e.g. `claims(t, kind)`, `av_pp_at(t, timing)`.
2. **Fold** scalar References into constants (`free_wd_util = 0` removes a branch). Each two-argument Cell is
   **specialised** on the constant it is called with: `claims(t, DEATH)` becomes an instance `claims_DEATH(t)`,
   and its constant tests fold away. 127 Cells become 143 instances.
3. **Infer** the scalar type of each instance (integer, boolean or double) by a fixed-point pass.
4. **Find every reference and the month it reads** (`absint.py`). An abstract interpretation runs over integer
   affine forms. A value is `Σ c·symbol + [lo, hi]`, where the symbols are `t` and integer per-policy constants
   such as `duration_mth_init`. It handles `//` and `%` exactly where a branch test proves divisibility
   (`duration_mth(t) % 12 == 0`). It looks through integer Cells (`policy_year(t)`) and interprets keyed Cells at
   their call sites. A read is therefore classified as:
   - `t`: this month;
   - `t − k`: history, with a proven bound `k`;
   - pure: a stateless Cell at any month, evaluated on demand as a function;
   - unschedulable, with the reason.
5. **Order**:
   - constants per policy, topologically (47 instances);
   - one month, topologically over same-month dependencies (92 assignments per month);
   - the **carried state**: every Cell read at `t − k`, with its deepest look-back, kept in a ring of the next
     power of two (12 Cells, rings of 1–16 slots).
6. **Detect and explain** what it cannot schedule (section 3).
7. **Emit** C99 (`emit_c.py`): a kernel body with `pol_init` (the constants) and `pol_month` (one month), every
   Cell one block with its formula as a comment. From the same parsed formulas, it also emits the memoised-recursion
   baseline: one function per Cell, a dense cache and a cache check per call.

The model-specific declaration (`model_config.json`) contains:
- the model files;
- the Space;
- the time parameter (`t`) and the policy parameter (`idx`);
- the Cell giving each policy's projection length (`proj_len`);
- an empty `lookback_bounds`, which would declare a bound the analysis cannot prove (MYGA needs none).

The `perturbation` block in the same file is read only by the benchmark harness.

### How each MYGA construct was converted

| construct in MYGA | where | how the loop form handles it |
|---|---|---|
| Recursion in `t` (state chains) | `av_pp`, `interest_credited_pp`, `prem_accum_gmir_pp`, `mgsv_pp`, `free_wd_avail`/`wd_free_pp`, `pols_if_at(t, BEF_NB)` | Each value is computed once per month, in order. The previous month is read from a 2-slot ring. The test `t > t_entry()` is kept as written: before entry, the opening value is the init constant. |
| Extra constant argument | `av_pp_at(t, timing)`, `pols_if_at`, `pols_decr`, `claim_pp`, `claims(t, kind)`, `scenario_rate(t, name)` | One instance per constant (e.g. `claims_DEATH`). Constant tests are folded and dead branches removed. |
| Constants per policy | 47 zero-argument Cells, including `proj_len` with its validity checks | Computed once per policy, before the month loop (`pol_init`). |
| Data-dependent branches per policy | product flags: rollover, cap rule (5 kinds), MVA family (3), withdrawal convention, free-withdrawal rule | Kept as `if`/`else` inside the Cell's block; only the taken branch runs. On a GPU, policies of different variants in one warp diverge. |
| Keyed by policy year, 13-month look-back | `free_wd_allow(y)`, `free_wd_base(y)`, called from `free_wd_avail(t)` on anniversaries | Evaluated at the call site. Under the call's test `duration_mth(t) % 12 == 0`, the analysis proves `12·(y − 1) − duration_mth_init = t`, so the reads `interest_credited_pp(start − 13)` and `(start − 1)` are `t − 13` and `t − 1`: a 16-slot ring. The read is also checked at run time (error flag if outside the kept window). |
| Keyed by attained age | `mort_rate_at(a)`, `surr_charge_age_cap_at(a)` | Plain functions with no state, called at the call site. |
| Table lookups, interpolation | mortality [3 × 121], surrender charges, MVA factors with linear interpolation, withdrawal schedule [4 × 30] | Column-major array reads with Python's negative-index rule and a bounds check (error flag). Interpolation is ordinary arithmetic. |
| Scenario rates from 2-D tables, read at data-dependent months | `credit_rate(t)` reads `market_rate(m)` at the last redeclaration month; `mva_ref_yield_locked(t)` reads `mva_ref_yield(m)` at the guarantee-period start | The analysis finds these Cells pure: no state, a function of the month and the policy data only. They are evaluated on demand at month `m` (`fn_market_rate`), so no history is kept. |
| Per-policy projection length | `proj_len` = 1 … 495; one policy issued 15 months after the valuation date | `pol_init` returns the horizon and the month loop stops there; later months are 0. On the GPU, the threads of a block step together to the block's longest horizon, and threads past their own horizon add zeros. |
| `raise` (invalid data or rule) | 13 Cells | An error flag and the Cell's id per policy, counted by the driver; the value is 0. |
| Python semantics | `**`, `//`, `%`, `min`/`max` argument order, `int()` | Hand-written helpers in `runtime/pyrt.h`, the same for C and CUDA. There is no fused multiply-add (`-ffp-contract=off`, `--fmad=false`). |

**No MYGA Cell needed a hand-written rule, and none failed to convert.** The full per-instance listing (kind, type,
ring size, constructs) is `build/generated/schedule_report.md`, written by every build.

## 3. Limits of the scheduler

The tool refuses, with a reason, anything it cannot schedule statically. `looptool/tests/` holds a toy model
with one Cell of each kind. `python -m looptool.tests.run_diagnostics` reports all seven
(`results/cloud_cpu/scheduler_diagnostics_toy.txt`), and shows that a declared bound turns the data-dependent
look-back into a scheduled ring.

| case | status |
|---|---|
| **Data-dependent recursion depth or look-back** (`x(t − lag())`, `lag` from the data) | **Not done, reachable.** It is detected ("reads a month that is not t plus a bounded offset"). With a declared bound (`lookback_bounds`) it is scheduled with a ring of that size and checked at run time; the toy shows this. A bound derived from the data range (e.g. the maximum `lag` in the book) would be a small addition. |
| **Searches and iterations inside a month** (a goal-seek, a `while` loop) | **Not done.** It is detected ("loop or search inside a Cell"). The loop form could carry such a Cell as an opaque per-month function when it reads only this and earlier months. The generator does not translate loops today, and on a GPU a per-policy iteration count diverges. |
| **Dynamic references between items** (one policy reading another's values, or a whole-book aggregate feeding back) | **Out of reach** of a per-policy kernel. It is detected where the policy index is used as a value. It needs a two-level schedule: all policies for one month, then the aggregate, then the next month. That is the array form (section 7) or a kernel launch per month. |
| **Nested valuations** (an inner projection at each outer month, e.g. stochastic-on-stochastic reserves) | **Out of reach** of this design as built. An inner valuation would be a schedule of its own, called per policy and month. The cost is multiplicative, and on a GPU the per-thread state and time grow with the inner horizon. |
| **Growing books** (new policies created during the projection) | **Not done.** The book is fixed at the start. New business, or policies spawned by the model, would need generated policies appended between months, which is a driver change rather than a scheduler one. |
| Reading a later month of a state chain (`x(t + 1)`) | It is rejected. It could be scheduled by lagging the reader one month; not done. |
| A cycle within one month (`p` needs `q`, `q` needs `p`) | It is rejected, naming the cycle. It is a modelling error or an equation to solve. |
| More than one Space, or Cells with several non-constant arguments | Not done. The tool handles one Space, one policy parameter, one time parameter, and arguments that fold to constants. |

## 4. Size of the tool and of the generated code

| part | lines |
|---|---|
| scheduler `looptool/` (parse, fold, types 415; reference analysis 286; schedule and diagnostics 292; C generator 664) | 1,657 |
| hand-written run time `runtime/` (Python semantics 102; drivers for loop CPU 38, recursive 38, GPU 94, GPU-on-CPU shim 100, head 14) | 386 |
| harness, GPU routes, orchestrator `pilot/` | 1,558 |
| **generated** loop kernel body (`kernel_body.h`): 147 Cell blocks, about half of the lines being the formulas as comments | 2,297 |
| **generated** memoised-recursion baseline (`recursive.h`) | 4,014 |
| assembled CUDA source (`loop_gpu.cu` = run time + kernel body + GPU driver) | 2,493 |

Generating takes about 0.12 s (schedule 0.06 s, emit 0.05 s). Compiling with gcc -O2 takes 0.34 s for the loop
library and 0.65–0.75 s for the recursive one. NVRTC takes 0.3 s (ptxas time for the kernel).

## 5. CPU results measured here: loop against recursive

RESULTS_PLACEHOLDER

## 6. Did the relationship style survive? A formula change, end to end

CHANGE_PLACEHOLDER

## 7. What was and was not verified

Tolerance is that of `check_myga.py`: `1e-6 + 1e-10 × |reference|`. Each back end's output was written in
`check_myga.py`'s format and checked by it (`results/cloud_cpu/check/`).

| back end (gcc 13.3 -O2; the same with clang 18.1) | 14 shipped policies, per policy: bit-equal of 110,880 | 11,200-policy totals: bit-equal of 7,920 | check_myga.py |
|---|---|---|---|
| recursive, 1 thread | 110,880 | 7,920 (summed in policy order, as the reference) | PASS, PASS |
| loop_cpu, 1 thread | 110,880 | 7,920 | PASS, PASS |
| recursive / loop_cpu, 4 threads | — | 2,966 (other summation order; max abs diff 5.6e-4) | PASS |
| loop_gpu_sim: the GPU driver logic on the CPU | 110,880 | 2,960 (block-tree summation order) | PASS, PASS |

- **Repeated books of 100,000 and 1,000,000 policies.** Every benchmark run's totals, on every back end and
  thread count, were checked against the exact totals of the references (`math.fsum` over the shipped values
  times their counts). All are within tolerance.
- **Perturbed book**, with the recursive form as reference. Per policy, on 2,000 policies of the perturbed book:
  loop_cpu and loop_gpu_sim give 19,680,000 of 19,680,000 values bit-equal (16 quantities × 615 months × 2,000).
  Totals on 100,000 policies: loop_cpu is bit-equal (9,840 of 9,840); loop_gpu_sim is within tolerance (max abs
  diff 4.6e-5). Error counts are equal (none).
- **The perturbed book found a real bug** in the inherited GPU kernel. A block wrote its partial sums only up to
  its own longest horizon, so later months summed stale partials from the previous chunk. The repeated book
  cannot show this, because every block contains a 495-month policy. It is fixed in the kernel and the shim.

**How the GPU kernel's logic was checked here:**
1. The identical kernel body is compiled as plain C into a shim (`runtime/drv_gpu_shim.c`). The shim exposes
   `shim_kernel` and `shim_reduce`, with the signatures and semantics of the two CUDA kernels: blocks of 128
   "threads" stepping together, the warp-shuffle reduction order, partials per block, the reduction over blocks,
   and error flags.
2. `pilot/gpu.py`'s real host code drives the shim through a CPU stand-in device (`SimDev`): Book image with
   device pointers, uploads, chunk calibration, launches, per-chunk reduction, and copies back. Only the two
   launches are replaced.
3. The CUDA source itself was compiled for sm_86 by NVRTC 13.5.79 through `cuda-bindings`, and through CuPy 14.2.0's
   compile path.

No CPU simulator exists for CUDA C kernels in these libraries. Numba's simulator runs Python kernels only.

**Portability checks for the Microsoft compiler:**
- The generated C passes `-std=c99 -pedantic-errors -Wall -Wextra -Wvla` with gcc 13.3 and with clang 18.1,
  with zero warnings.
- It uses no GNU extensions in model code, no variable-length arrays, and no constant division by zero (NaN and
  infinity come from `NAN`/`HUGE_VAL`).
- `static __inline` is used under MSVC.
- clang-built libraries give the same bit-equal results.
- `cl.exe` is invoked with `/std:c11 /O2 /fp:precise`; in VS 2022, `/fp:precise` does not contract to FMA.

**Not verified here:**
- **The real GPU run.** Loading the cubin, launching, results, speed and device memory on the RTX 3070 Laptop
  GPU; CuPy's and cuda-pathfinder's discovery of the NVRTC DLL on Windows; and the Windows display watchdog with
  the chosen chunk size. There is no GPU here. The GPU results are expected to be within tolerance but not all
  bit-equal: CUDA's `pow` may differ from glibc's in the last bit, and the summation order differs.
- **The Microsoft compiler.** `cl.exe` 19.44 was not available here. Its `pow` may also differ in the last bit
  from glibc's, which would make some values within tolerance rather than bit-equal.
- **`run_pilot.ps1` itself on Windows.** Only parsed here with PowerShell 7 on Linux (section 10). The NuGet
  Python, venv, pip with hashes, vswhere/vcvars and the DLL loading of the generated libraries are exercised only
  by the owner's run.

## 8. Technology choice and the GPU route

**Choice (confirmed from the previous worker's draft):** generated C for the CPU forms, compiled by the system
compiler (gcc or clang here, Microsoft `cl.exe` there). The *same* kernel body is compiled as CUDA C at run time
by NVRTC, the CUDA run-time compiler, which NVIDIA ships in pip wheels, so no CUDA Toolkit install is needed.
The reasons:
- one kernel body for all forms, so the GPU's results can be compared one-for-one with the CPU's;
- the C compiler is already on the owner's machine;
- NVRTC needs only wheels and the display driver.

**Not Numba:**
- CUDA support is now the separate `numba-cuda` package (0.30.4), which is in maintenance mode; NVIDIA points to
  `numba-cuda-mlir` (0.6.1).
- It would need a second generator, producing Python for Numba, so the CPU C and the GPU kernel would no longer
  be the same body.
- Its CUDA simulator runs only Python kernels.

The C route has its own CPU check of the GPU logic: the identical body through the C shim, below.

Documentation checked on 2026-12-09:
- PyPI metadata, and the wheels' own file lists, for every package named below.
- CuPy `v14.2.0` `docs/source/install.rst`, `cupy/cuda/compiler.py` and `cupy/_core/core.pyx`.
- NVIDIA cuda-python `cuda-core-v1.3.1` install and 1.0.0 release notes.
- numba-cuda `v0.30.4` installation and simulator docs.
- uv `0.13.13` installation docs and environment variables.
- The NuGet `python` package index.
- NVIDIA's CUDA 13 compatibility and release notes, through search excerpts only.

The documentation sites `docs.cupy.dev`, `docs.nvidia.com`, `nvidia.github.io`, `docs.astral.sh`, `astral.sh`
and `python.org` are refused by this environment's network policy, and so are GitHub release downloads (HTTP
403). The same documents were read at their release tags on `raw.githubusercontent.com`.

| item | finding | effect on the package |
|---|---|---|
| CuPy for CUDA 13 | `cupy-cuda13x` 14.2.0 (2026-08-20), wheel `cupy_cuda13x-14.2.0-cp313-cp313-win_amd64.whl`. With NVIDIA's pip wheels "only the CUDA driver is needed". `RawModule` always adds the cudart include directory and fails without it. Since CUDA 13, `crt/host_defines.h` is in a separate wheel, `nvidia-cuda-crt` | Route 1 pins `cupy-cuda13x==14.2.0`, `nvidia-cuda-nvrtc==13.5.79`, `nvidia-cuda-runtime==13.5.76`, `nvidia-cuda-crt==13.5.79` and `cuda-pathfinder==1.9.1`, not the 1 GB `[ctk]` extra (cuBLAS and other libraries are not needed). |
| NVIDIA cuda-python | `cuda-bindings` 13.5.1 (2026-12-08); `cuda-core` 1.3.1 is stable (the `experimental` namespace was removed in 1.0). The NVRTC wheel is `nvidia-cuda-nvrtc` 13.5.79; `nvidia-cuda-nvrtc-cu13` is an empty placeholder | Route 2 (fallback) pins `cuda-bindings==13.5.1` with `nvidia-cuda-nvrtc==13.5.79`: NVRTC and the driver API directly, with no CuPy. |
| Driver compatibility | Under CUDA 13 minor-version compatibility, a driver reporting 13.5 runs cubins from NVRTC 13.0–13.5. PTX from a newer NVRTC than the driver will not load. CUDA 13 dropped offline compilation only below compute capability 7.5, so sm_86 is supported. Windows needs driver 580.88 or later for CUDA 13 | NVRTC is pinned at 13.5, the driver's version, and the kernel is compiled to a cubin for the device's own architecture on both routes. **Risk:** CuPy 14.2.0 lists toolkits tested up to 13.2; if route 1 fails for that reason, route 2 has no such dependence. |
| Python | 3.12 is security-only; its last Windows binary is 3.12.10. The NuGet package `python` 3.13.17 (2026-10-21) is the official CPython build as a zip, with `venv`, `ctypes`, `ssl` and pip | Python 3.13, from NuGet (14.8 MB, SHA-256 pinned), unpacked into `.pilot_env\`. The fallback is an installed `py -3.13`/`3.12`/`3.11`. |
| uv | 0.13.13. Its installer and Python downloads come from `releases.astral.sh` by default | Not used: NuGet plus `venv` and pip need only `api.nuget.org` and PyPI. |

Every wheel is pinned with its SHA-256 (`windows/requirements-*.txt`), resolved for CPython 3.13 on Windows x64
from PyPI metadata. The resolved dependency closure equals the pinned set. With another Python version, the
same versions are installed without hashes, and the log says so. Downloads total about 120 MB.

**What was compiled here with the real tools:**
- NVRTC 13.5.79, through `cuda-bindings` 13.5.1, compiles the exact `loop_gpu.cu` for sm_86. ptxas reports
  166 registers and a 624-byte stack frame per thread, no spills, 544 bytes of shared memory per block.
- CuPy 14.2.0's own compile path also compiles it, with its option assembly and header discovery from the
  wheels. This needed CuPy's device query bypassed, since there is no GPU here.

**GPU kernel design.** One thread per policy, double precision, blocks of 128 threads (64 and 256 also measured).
1. A block's threads step through the months together, up to the block's longest horizon.
2. Each month, the 16 result quantities are summed over the block: a warp shuffle tree, then the warps in order.
   This gives one partial per block, month and quantity.
3. A second kernel adds a chunk's partials over the blocks, in block order, into the device totals.
4. Chunks are sized so that one launch takes about 0.25 s, well under the Windows display watchdog of about 2 s.

Nothing per policy and month is kept.

**Device memory** for N policies in chunks of C, block K, 16 quantities, T = 495 months:
`N × 320 B` (per-policy data: 40 fields of 8 bytes) + tables (5.2 kB) + `⌈C/K⌉ × 16 × T × 8 B` (one chunk's partials) +
`16 × T × 8 B` (totals) + driver-reserved local memory for the 624-byte per-thread stack. For 1,000,000 policies
with C = 262,144 and K = 128, that is 320 MB + 130 MB + 63 kB, plus local memory: well within 8 GB. Beyond about
20 million policies the policy data would be streamed by chunk too (not done).

**Which GPU form should win, kernel or array.** This is an expectation, not measured: the array form was not
built. In the array form, each Cell is computed for all policies at once per month. It would launch about 100
element-wise kernels per month, about 50,000 per run, and move every intermediate array through device memory.
For 1,000,000 policies that is of the order of 1 TB of memory traffic per run: 92 Cells × 495 months × about
three 8 MB arrays read or written. At the laptop GPU's specified 448 GB/s, that is seconds of traffic before any
arithmetic, and every branch would be computed on both sides under a mask. The kernel form keeps the state in
registers and local memory and writes only block partials, so it should win. Its limit is double-precision
arithmetic: the GA104 chip's FP64 rate is 1/64 of its FP32 rate, and the model calls `pow` several times per
policy-month.

## 9. What this pilot shows and does not show

- **It shows** that one model of this family can be scheduled automatically from its relationship form: a real
  model, with branches per policy, a 13-month policy-year look-back, data-dependent table months and per-policy
  horizons. The modeller keeps the relationship form; a change is one line of a formula, about 1.6 s from edit
  to new results here, and the change is visible in the generated code as the same line.
- **It shows** that on a CPU the fixed schedule removes most of memoised recursion's cost: 4.3–4.5 times faster
  on the same machine, compiler and code generator, with identical results.
- **It will show**, after the owner's run, whether the same kernel body runs correctly on one laptop GPU, how
  fast, and with how much device memory.
- **It does not show** that every model of the family converts. Section 3 lists what is out of reach or not
  done: dynamic references between policies, nested valuations, searches inside a month, and growing books are
  the important ones.
- **It does not show** behaviour on diverse real books. The repeated book has 14 distinct policies, and the
  perturbed book varies numeric attributes only.
- **It does not show** data-centre GPUs, multi-GPU, or the cost of moving larger inputs. One laptop GPU stands for
  one point in that space, and its double-precision rate is low by design.
- **The technology** (generated C and CUDA C through NVRTC, driven from Python) **is a vehicle for the experiment,
  not a platform recommendation.** The conversion is the portable result. The same schedule could be emitted as
  Julia, Rust, C# or Numba code.
