# GPU form: like-for-like review of the seven back ends (before the laptop run)

Scope: the GPU form only (`gpu-build`, `gpu-run`, `gpu-check-cpu`, `gpu-routes` and the times they report). The CPU
loop form is reviewed elsewhere. Read-only review: no back-end file was changed, nothing was run on a GPU, no timing
was repeated. No GPU was available.

**References.** Paths are relative to `devnotes/platform-study/gpu-pilot/backends/`. For .NET, `dotnet/...` means the
reviewed copy one commit ahead (`dotnet@2866f537`), not the assembled `backends/dotnet/` folder. `TASK` is
`BACKEND-TASK.md`, `SPEC` is `BACKEND-SPEC.md`. The rules checked against are TASK section 3 (lines 107-157) and SPEC
sections 2a, 6a, 6b and 10 (GPU mapping at SPEC:439-457).

**Classes used below.**
- (i) platform property: legitimate, belongs in the comparison.
- (ii) implementer's choice that another platform could equally make: not like-for-like.
- (iii) deviation from SPEC / TASK.
- (iv) measurement difference: the reported number does not mean the same thing.

---

## 1. Summary

1. The seven "GPU kernel" times (`best_s`) do **not** all mean the same thing. Six back ends time the chunk launches
   and a final synchronisation with a host clock. JAX's DV01 time also contains the per-chunk copy-back and the whole
   host report, and JAX computes padded policies on every book (section 3.2).
2. **FMA contraction is split 4 to 3.** On: Julia, .NET, cpp, JAX. Off: Rust, Codon, Mojo. Codon and cpp compile
   nearly the same CUDA C++ kernel and differ only in `--fmad`. The reference route a of the earlier laptop run had it
   off.
3. **The device maths differ.** libdevice: Julia, .NET, Codon, cpp, JAX. Software written for the platform: Rust (the
   `libm` crate, a musl/fdlibm port), Mojo (double-double in f64, float-float in f32). Mojo's choice is the most
   expensive by design.
4. **.NET alone memoises `pow`, `expm1` and `log1p` per call site** at run time. The earlier ILGPU investigation
   measured 12-15% from this on MYGA f64. No other back end does it.
5. **DV01 chunking deviates on four back ends.** cpp and Mojo use a fixed chunk of 65,536 policies (no calibration).
   .NET caps at 32,768 and calibrates from 4,096. JAX uses powers of two up to 16,384, calibrated from 1,024.
6. **`compile_s` has seven meanings.** .NET reports none of its ILGPU translation; cpp includes NVRTC; Julia includes
   the whole Julia-to-cubin compile and a first launch; JAX includes two XLA compiles.
7. **Route labels.** Codon (`cuda-cpp-hosted`) and cpp (`cuda-cpp-native`) use the same route: CUDA C++ generated
   from the schedule, compiled by NVRTC, loaded through the CUDA driver API. Only the host language differs.
8. The preliminary discordances (.NET's minutes-long `gpu-check-cpu`, DV01 device-order ratios from 0.24 to 0.43,
   f64 counts from 1 to 46) are explained by **check method and counting method**, not by different GPU kernels
   (section 4).
9. Nothing has run on a GPU. Every `gpu-run` host path is untested on a device (section 6).

---

## 2. Per platform

### 2.1 Julia

- **A. Route.** Native. The kernel and the per-thread model code are Julia, generated from the schedule
  (`julia/src/gen.jl`), compiled by CUDA.jl 6.6.0 / GPUCompiler (LLVM NVPTX) to PTX, then by ptxas (CUDA 13.0
  artifact, pinned in `julia/LocalPreferences.toml`) to a cubin at the first launch. Maths: libdevice through CUDA.jl.
  `gpu-routes`: `["native"]` (`julia/src/cli.jl:320`).
- **B. Time.** `best_s` = `@elapsed run_device!`: a device memset of the totals, a small synchronous upload of the
  error slots, every chunk's two launches, `CUDA.synchronize()` (`julia/src/gpu.jl:151-169`, `julia/src/cli.jl:243-258`).
  Minimum of `PILOT_REPS` after one warm-up. `compile_s` = the first run of 128 policies, including the
  Julia-to-PTX-to-cubin compile and module load (`cli.jl:231-233`). `h2d_s` includes allocating and zeroing the
  chunk's scratch and partials (`gpu.jl:131-149`, `cli.jl:236-241`).
- **C. Structure.** One thread per policy, blocks of 128, month loop in the kernel to the block's largest L + DMAX
  (`gpu.jl:26-91`). Shuffle tree 16..1, warp-order adds, `Float64(acc)` once per block, quantity, month
  (`gpu.jl:68-88`). Reduce kernel in block order (`gpu.jl:103-112`). **Rings, pure-function caches and error flags
  are in a thread-strided global buffer** (`slot × C + thread`, `julia/src/runtime.jl:33`), not thread-local arrays;
  the cells are locals. Reported in `julia/REPORT.md:180-182`. Chunk: calibrated from 8,192, clamped to [1,024,
  262,144] (`gpu.jl:171-177`); the shipped book is one chunk. The shipped-book kernel is a separate compile-time
  specialisation (`Val(SHIP)`), so the timing kernel has no per-policy write path.
  DV01: policy kernel, item kernel item-major (`g ÷ C` = item, one item per block), reduce kernel: 3 launches per
  chunk (`julia/src/gpu_nested.jl:20-207`). The block of an item steps from its earliest start to its latest L.
  Imports captured as float64. Calibrated from 8,192 when N > 8,192 (`cli_nested_gpu.jl:80-88`).
- **D. Optimisations.** None beyond the schedule. Every cell function forced `@inline` (PTX 1.3-5 MB).
  `A + A*r` evaluated twice.
- **E. Arithmetic.** libdevice `__nv_pow(f)`, `__nv_expm1(f)`, `__nv_log1p(f)`. FMA contraction **on** (CUDA.jl
  default; probe `a*b+c` gives `fma`). f32 build: f32 reduction within a block; rounding in f32. f64 instructions in
  the f32 month loop: MYGA/ULSG/VA 1 (`julia/REPORT.md:697-704`), counted on the timing specialisation. Flags:
  atomics on Int64.
- **F. Outputs and check.** Totals Q·T; shipped: per-policy results and discrete cells. DV01: per-policy
  liability_pv (N × 39), item totals, net_cf totals; checked dv01 = host index-order sum; `dv01_device.bin`,
  `cs01_device.bin`. `gpu-check-cpu`: PTX + ptxas cubin for sm_86; the same Julia per-thread functions run on the CPU
  by a separate emulator of the driver (`gpu.jl:182-277`), with Julia's CPU maths, not libdevice, and without FMA.
- **G. Risks.** `gpu-run` never executed (Adapt rule for the context struct, Int64 atomics). VA f64 255 registers
  with 104/112 B spills (`julia/REPORT.md:114`). Memory: VA f64 at C = 262,144 needs about 0.85 GB scratch + 0.24 GB
  partials + 0.43 GB book (1 M): fits in 8 GiB, the largest CUDA-style footprint. CUDA 13.0 artifacts on a 13.5
  driver: fine in principle.

### 2.2 Rust

- **A. Route.** Native. The model is generated Rust (`rust/gen.py` writes `model.rs`); the kernel crate is Rust
  (`rust/kernel/src/lib.rs`, `#![no_std]`, `extern "gpu-kernel"`), compiled by rustc `nightly-2026-11-20` NVPTX to
  PTX 7.1. Only the shuffle is inline PTX (`lib.rs:31-36`). The driver JIT-compiles the PTX. Host: cudarc 0.19.10.
  Maths: the `libm` crate compiled into the kernel, not libdevice. `gpu-routes`: `["native"]`.
- **B. Time.** `best_s` = host clock around the chunk launches and `stream.synchronize()`; totals and error slots
  are zeroed before the clock starts (`rust/host/src/gpu.rs:121-136`). Min of reps after one warm-up (`gpu.rs:158-160`).
  `compile_s` = `load_module` (driver PTX JIT) only, no launch (`gpu.rs:37-44`).
- **C. Structure.** One thread per policy, blocks of 128, month loop in the kernel (`lib.rs:76-165`). **No
  `__shared__`**: the warp sums and the block's 128 horizons go through a per-block scratch area in global memory
  between barriers (`lib.rs:97-113`, `:143`). **The whole state record** (constants, every cell's current value,
  rings) is in local memory: 78-112 registers, stack 1.0-4.9 KB (`rust/REPORT.md:124-138`). Chunk calibrated from
  8,192 after one untimed launch (`gpu.rs:98-113`). DV01: `rb_top`, `rb_item` (block = item·nbp + pb), `rb_reduce_dv`:
  3 launches (`lib.rs:198-393`, `gpu.rs:239-296`); imports float64.
- **D. Optimisations.** None.
- **E. Arithmetic.** f64/f32 `pow`, `expm1`, `log1p` from `libm` 0.2.15 (`rust/rt/src/lib.rs:180-191`); f32 versions
  are fdlibm single-precision ports, float-only. FMA **off**: `-C llvm-args=-nvptx-fma-level=0`, all arithmetic
  `.rn` (`rust/rb.py:21`); this equals rustc's own default (no contract flags), made explicit. f64 instructions in
  the f32 month loop: 2 `cvt.f64.f32` (partial and per-policy write) for every model
  (`rust/results-cloud/f32_kernel_f64_counts_before_after.txt`). Flags: atomics.
- **F. Outputs and check.** As Julia. Note: `dv01_device` is compared with the run's own index-order dv01
  (`results-cloud/gpu-check-cpu-dv01-f32.json`), not with f64. `gpu-check-cpu`: PTX + ptxas; the same `model.rs`
  compiled for x86 **with the GPU's libm maths**, driven by a separate emulator (`host/`). `REPORT.md` was not updated
  for the precision-study round; the evidence is only in `results-cloud/`.
- **G. Risks.** Pinned nightly with unstable features. Never launched. Heavy local-memory state (the report itself
  names it as the first suspect if memory-bound, `REPORT.md:215-217`).

### 2.3 .NET (ILGPU)

- **A. Route.** Native. Kernels in C# (`dotnet/src/Gpu.cs`, `dotnet/src/LevelsGpu.cs`); model C# generated by
  `dotnet/gen/Gen/Gen.cs`; compiled by ILGPU 1.5.3's PTX back end at run time; the maths bodies are libdevice bitcode
  through libNVVM (nvidia-nvvm 13.5.79 wheel, `Gpu.cs:137-152`). `gpu-routes`: `ilgpu-libdevice` (default) and
  `ilgpu-software` (`dotnet/run.sh:118-120`).
- **B. Time.** `best_s` = Stopwatch around the chunk launches and `acc.Synchronize()`; zeroing outside
  (`Gpu.cs:232-246`). **`compile_s` = the first launch of one block only** (`Gpu.cs:211-217`). The ILGPU translation,
  libNVVM and module load happen in `LoadStreamKernel` (`Gpu.cs:189-190`, `LevelsGpu.cs:185-188`) inside a stopwatch
  interval that is reset before anything is recorded (`Gpu.cs:188-193`), so they are reported nowhere. (ILGPU loads
  eagerly; not verified on a device.) `launches` counts chunks, not kernel launches (`Gpu.cs:231`).
- **C. Structure.** One thread per policy, blocks of 128, shared memory, shuffle tree, warp-order adds, one float64
  partial per block (`Gpu.cs:22-95`). Rings and the output buffer in `LocalMemory`. Partials allocated for 262,144
  always. Calibration from 8,192 after the compile launch. DV01: `PolicyKernel`, `ItemKernel`, `ReduceKernel`, plus a
  `PriceKernel` that tabulates `mkt_price` for cs01, launched inside the timed run (`LevelsGpu.cs:204-235`). Base
  items step in lockstep; non-base items run their own month loop without barriers (`LevelsGpu.cs:76-116`). **DV01
  chunk capped at 32,768 and calibrated from 4,096** (`LevelsGpu.cs:196`, `:220-224`).
- **D. Optimisations.** **Per-call-site memo of `pow`, `expm1`, `log1p`** on their last arguments, generated
  (`Gen.cs:272-298`; 11/7/5/27 sites MYGA/ULSG/VA/DV01). `PILOT_HOIST=0` turns it off. The f32 per-thread output
  buffer is float32.
- **E. Arithmetic.** libdevice in both precisions; FMA "left to ptxas" (on, `Gpu.cs:273-280`). f64 instructions in
  the f32 month loop: 4 = 2 cvt + 2 stores (`dotnet/REPORT.md:118-127`; counts loads/stores too). Flags: atomics.
- **F. Outputs and check.** As Julia; `dv01_device.bin` only (no `cs01_device.bin`). `gpu-check-cpu`: PTX through
  the same libNVVM settings, ptxas 13.5; **the actual kernels on ILGPU's CPU accelerator** (shipped and 256-policy
  books; DV01 shipped), with .NET maths (not libdevice); the timing book by a separate CPU emulation
  (`Gpu.cs:308-362`, `REPORT.md:187`).
- **G. Risks.** MYGA f64 at 255 registers with the memo (`REPORT.md:148`); VA f64 242. ILGPU under WSL never run.

### 2.4 Codon

- **A. Route.** **Hosted CUDA C++.** The Codon generator (`codon/gen.codon`) writes CUDA C++ (`model.cuh`) plus the
  driver `codon/gpu/kernel.cuh` (adapted from the reference); NVRTC 13.0.88 compiles to PTX at `gpu-build`; a Codon
  program loads it through the driver API. Codon's own `@gpu` is unavailable (toolchain without NVPTX,
  `codon/REPORT.md:20-24`). `gpu-routes`: `cuda-cpp-hosted` (+ `codon-native` listed as not available,
  `codon/run.sh:371-373`).
- **B. Time.** `best_s` = host clock around `run_book`: a device memset of the totals and a synchronous 32-byte
  upload, the launches, `cuCtxSynchronize` (`codon/gpu.codon:307-326`, `:375-383`). `compile_s` = `cuModuleLoadData`
  (driver JIT of the PTX) (`gpu.codon:241-255`); NVRTC time is reported apart as `nvrtc_s`. DV01's timed run also
  holds an 8-byte copy-back and the `dv01_price` kernel (`codon/gpu_dv01.codon:100-105`).
- **C. Structure.** As the reference: one thread per policy, `__launch_bounds__(128)`, `State` struct with ring
  arrays (local memory), shared-memory warp sums, one partial per block (`gpu/kernel.cuh:18-73`). Calibration from
  8,192 after an untimed launch (`gpu.codon:360-373`). DV01: `dv01_policy`, `dv01_items`, `dv01_reduce` per chunk,
  then `dv01_price`; calibrated from 8,192 (`gpu_dv01.codon:163-176`). Book materialised.
- **D. Optimisations.** None.
- **E. Arithmetic.** CUDA `pow/powf/expm1/log1p` (libdevice via NVRTC). **FMA off** (`--fmad=false`,
  `gpu.codon:64`). f64 instructions in the f32 month loop: 46 = 23 convert+store pairs, mostly the shipped book's
  per-quantity write, compiled in but not executed on timing books (`codon/REPORT.md:705-722`).
- **F. Outputs and check.** As Julia. `gpu-check-cpu`: NVRTC PTX + CUBIN; `model.cuh` compiled by g++
  (`-ffp-contract=off`, glibc maths) driven by `gpu/shim.cpp` in GPU order; the Codon host path exercised against a
  mock `libcuda.so.1` that runs the shim per launch.
- **G. Risks.** VA spills (f32 196 B at 72 registers after 5a; f64 250 B). The toolchain comes from a private
  repository. The real driver path is untested.

### 2.5 Mojo

- **A. Route.** Native. Kernels in Mojo (`mojo/drv/gpu_main.mojo`, `mojo/drv/dv01_gpu.mojo`), model generated in
  Mojo (`mojo/gen.py`), compiled by `mojo build --target-accelerator nvidia:sm_86` (MAX 26.7.0) to PTX 8.1 embedded
  in the binary; the driver JITs it. libdevice cannot be linked, so the maths is Mojo code (`mojo/rt/rt.mojo`).
  `gpu-routes`: `native` (`mojo/adapter.py:430-432`).
- **B. Time.** `best_s` = host clock around the launches and `ctx.synchronize()`; totals zeroed before
  (`gpu_main.mojo:307-322`); best of runs after the warm-up (`drv/io.mojo:68-75`). `compile_s` = first launch of one
  empty block (driver JIT) (`gpu_main.mojo:287-293`).
- **C. Structure.** One thread per policy, blocks of 128, shared warp sums, partial per block
  (`gpu_main.mojo:68-96`); state record with rings in local memory (stack 0.9-4.7 KB, 72-92 registers,
  `mojo/REPORT.md:227-235`). Calibration from 8,192 (`gpu_main.mojo:295-304`). Error flags: a per-policy buffer
  (16 B/policy) read by the host after the run, not atomics. DV01: policy, item, reduce kernels; **fixed chunk
  min(N, 65,536)**, no calibration (`dv01_gpu.mojo:420-448`); imports float32 in the f32 build.
- **D. Optimisations.** None beyond the schedule.
- **E. Arithmetic.** **f64: double-double `pow_dd`, `expm1_dd`, `log1p_dd`; f32: float-float `powf_ff`, `expm1f_ff`,
  `log1pf_ff`** (`rt.mojo:223`, `:611`, `:632`, `:830`). f64 `round_n` decides ties with an exact Dekker product
  (`rt.mojo:408-439`), which SPEC 6a says is not needed ("no Dekker split", SPEC:235-237). FMA **off**
  (`--fp-mode contract=off`, `mojo/adapter.py:27`; Mojo's default is `contract=fast`). f64 instructions in the f32
  loop: 17 cvt (16 unrolled per-quantity writes + 1 partial).
- **F. Outputs and check.** As Julia. `gpu-check-cpu`: PTX + ptxas (cu12 12.9 wheel); the same Mojo per-thread
  functions with **the same own maths** on the CPU through a separate emulator. Numerically the closest stand-in of
  all seven.
- **G. Risks.** MAX runtime never ran on a device (needs `libnvidia-ml.so.1`). VA f64 stack 4.7 KB. DV01 single
  launch of 35,000 × 39 item threads in f64 may approach the Windows display watchdog (WSL2 runs on the Windows
  driver).

### 2.6 cpp

- **A. Route.** CUDA C++ generated by `cpp/gen.py` (`model.h`, the common C/C++ subset) plus
  `cpp/kernel_driver.cuh` (adapted from the reference), compiled **by NVRTC at `gpu-run`** for the device's `sm_XX`;
  the C++ host loads it through the driver API. `gpu-routes`: `cuda-cpp-native` (`cpp/run.sh:90`). The kernel is in
  the platform's language (C++), but the route is the same as Codon's `cuda-cpp-hosted`.
- **B. Time.** `best_s` = host clock around the launches and `cu.sync()`; zeroing outside (`cpp/host/pilot.cpp:511-523`).
  `compile_s` = NVRTC compile + `cuModuleLoadData` (`pilot.cpp:458-468`): seconds (VA about 6 s). `launches`
  counts chunks (`pilot.cpp:517`). Calibration times the **first-ever launch** with no untimed warm-up
  (`pilot.cpp:496-506`), so one-time first-launch costs can shrink C.
- **C. Structure.** As Codon (`kernel_driver.cuh:10-66`). DV01: `dv01_policy`, `dv01_item`, `dv01_reduce`;
  **fixed chunk `PILOT_DV01_CHUNK`, default 65,536**, no calibration (`cpp/host/nested.h:386-389`); **the book is not
  materialised**: data row = n mod 14 (mod 7 for twins1050) (`cpp/kernel_dv01.cuh:4`, `:38`, `:72`; `cpp/REPORT.md:497-498`).
- **D. Optimisations.** None beyond the schedule.
- **E. Arithmetic.** CUDA maths (libdevice). **FMA on** (NVRTC default `--fmad=true`, `pilot.cpp:238-241`). f64
  instructions in the f32 loop: 34 = 17 convert+store pairs (16 per-quantity shipped writes + partial), counted as the
  kernel minus the kernel without its month loop (`cpp/REPORT.md:756-770`).
- **F. Outputs and check.** As Julia. `gpu-check-cpu`: NVRTC PTX + nvJitLink cubin; `model.h` in a host shim in GPU
  order (host compiled with GCC's default contraction and glibc maths).
- **G. Risks.** MYGA f64 255 registers with 96 B spill (`cpp/REPORT.md:83`). DV01 one launch for 35,000 policies
  (watchdog risk in f64). Never executed.

### 2.7 JAX

- **A. Route.** Native: generated Python/JAX (`jax/gen.py`), traced and compiled by XLA for the CUDA device
  (LLVM NVPTX, ptxas 13.5 wheel; libdevice for `pow`, `expm1`, `log1p`). `gpu-routes`: `["native"]`
  (`jax/jaxrun.py:678`).
- **B. Time.** Single level: `best_s` = host clock around `prog.run`: allocation of the accumulators, one jitted call
  per chunk, `block_until_ready` (`jaxrun.py:321-332`, `:444-447`, `:461`). **The book is padded to a multiple of a
  power-of-two chunk and the padded policies are computed** (`jaxrun.py:411`, `:437-438`). DV01: `best_s` **also
  contains the per-chunk copy-back of liability_pv (`nested.py:227`) and the whole host report, including eager JAX
  evaluation of `mkt_price`** (`nested.py:336-340`; stated at `nested.py:359`). `compile_s` = trace + XLA compile of
  the 8,192 calibration program + compile of the chosen chunk (`jaxrun.py:397-442`).
- **C. Structure.** Not one thread per policy: per month a sequence of fused XLA kernels over the chunk inside a
  device while loop (27-121 kernels per month, grouped in command buffers, `jax/REPORT.md:43-46`, `:275-279`). Rings
  are carried arrays in device memory. Reduction: XLA's sum over the whole chunk (in f32 in the f32 build), then
  float64 across chunks; the block-of-128 order is not imposed (allowed for JAX, TASK:179-188). Single level scans a
  static T + DMAX months (no effect here: every block of every book holds all shipped rows). Calibration: from 8,192,
  power of two in [1,024, 262,144], capped by memory (`jaxrun.py:400-427`). DV01: one jitted program per chunk:
  policy level, then `lax.map` over the 3 closes with 13 curves × C lanes (curve-major); calibrated from 1,024,
  **power of two in [128, 16,384]** (`nested.py:296-320`).
- **D. Optimisations.** Trace-time memo of identical calls within a month (CSE); `A + A*r` as written.
- **E. Arithmetic.** XLA's maths; FMA on (XLA default, measured on CPU; expected on GPU). f32: 0 f64 vector ops per
  policy-month. **DV01 device-order sums of liability_pv are float64** (`nested.py:106`, `:137`), not float32 per
  block as SPEC 10 step 3 asks. Flags: carried, masked.
- **F. Outputs and check.** Totals; shipped per-policy; DV01 per-policy liability_pv, `dv01_device.bin`.
  `gpu-check-cpu`: the same JAX program on XLA's CPU device, plus a deviceless sm_86 XLA compile and ptxas.
- **G. Risks.** `jax[cuda13]` 0.12.1 wheels on the WSL driver; XLA compiles every call (VA 17-85 s on CPU); per-month
  launch cost; padding.

---

## 3. Comparison matrix

S = same as TASK/SPEC and the majority; D = different (stated in a few words). Columns: Julia | Rust | .NET | Codon |
Mojo | cpp | JAX.

### 3.1 A. Route

| item | Julia | Rust | .NET | Codon | Mojo | cpp | JAX |
|---|---|---|---|---|---|---|---|
| kernel source language | S Julia | S Rust | S C# | **D CUDA C++** | S Mojo | **D CUDA C++** (= C++ platform) | S JAX/XLA |
| GPU compiler | CUDA.jl/LLVM + ptxas | rustc NVPTX + driver JIT | ILGPU + libNVVM | NVRTC (build) + driver JIT | mojo/MAX + driver JIT | NVRTC (run) | XLA + ptxas |
| maths library on device | libdevice | **D libm crate** | libdevice | libdevice | **D own dd/ff** | libdevice | libdevice/XLA |
| `gpu-routes` | native | native | ilgpu-libdevice, ilgpu-software | cuda-cpp-hosted | native | **cuda-cpp-native** | native |

### 3.2 B. What the reported time contains

| item | Julia | Rust | .NET | Codon | Mojo | cpp | JAX |
|---|---|---|---|---|---|---|---|
| clock | host, synchronised | same | same | same | same | same | same (`block_until_ready`) |
| `best_s` = launches + sync | S + memset + 24 B H2D | S | S (+ PriceKernel in DV01) | S + memset + 32 B H2D (+ price kernel, 8 B D2H in DV01) | S | S | **D + dispatch, padding; DV01 + D2H + host report** |
| reduce kernel inside | yes | yes | yes | yes | yes | yes | n/a (XLA) |
| warm-up / reps / statistic | 1 / 3 / min | same | same | same | same | same | same |
| `compile_s` | **Julia→cubin + 128-policy run** | driver JIT | **1-block launch only; translation not reported** | driver JIT | driver JIT (1 empty block) | **NVRTC + load** | **trace + 2 XLA compiles** |
| `h2d_s` | **+ scratch/partials alloc & zero** | book | book | book | book | book | book (padded) |
| `launches` | kernel launches | kernel launches | **chunks** | kernel launches | kernel launches | **chunks** | **chunks** |
| `peak_device_mb` | own buffers | own buffers | tracked allocs | host allocs | computed sum | tracked allocs | **XLA analysis / allocator** |

### 3.3 C. Kernel structure

| item | Julia | Rust | .NET | Codon | Mojo | cpp | JAX |
|---|---|---|---|---|---|---|---|
| thread per policy, block 128 | S | S | S | S | S | S | **D vectorised over chunk** |
| month loop inside kernel | S | S | S | S | S | S | **D device while loop of fused kernels** |
| ring storage | **D global thread-strided buffer** | local (whole state) | local | local | local (whole state) | local | **D carried arrays** |
| registers MYGA f32 / VA f64 | 202 / 255 (spills) | 78 / 96 | 174 / 242 | 159 / 168 (spills) | 72 / 92 | 250 / 152 | 186 / 130 |
| warp sums | shared | **D global scratch** | shared | shared | shared | shared | n/a |
| reduction order | S | S | S | S | S | S | **D XLA tree over chunk** |
| kernels per chunk (single) | 2 | 2 | 2 | 2 | 2 | 2 | 1 program |
| chunk rule (single) | S 8,192 → [1,024, 262,144] | S (warm first) | S | S (warm first) | S | S (no warm-up) | **D power of two, memory cap** |
| DV01 kernels per chunk | 3 | 3 | 3 + PriceKernel per run | 3 + price per run | 3 | 3 | 1 program |
| DV01 chunk | S calibrated, ≤262,144 | S | **D ≤32,768, from 4,096** | S | **D fixed 65,536** | **D fixed 65,536** | **D ≤16,384, from 1,024, power of two** |
| DV01 book materialised | S | S | S | S | S | **D shipped rows, n mod 14** | S |
| DV01 items lockstep | all items | all items | base items only | all items | all items | all items | n/a |

### 3.4 D. Optimisations

| item | Julia | Rust | .NET | Codon | Mojo | cpp | JAX |
|---|---|---|---|---|---|---|---|
| memo / hoist of pow, expm1, log1p | no | no | **D yes (per call site)** | no | no | no | trace-time CSE only |
| other | forced inlining; timing kernel without per-policy path | none | f32 output buffer | none | comptime-unrolled q loop | none | static scan length |

### 3.5 E. Arithmetic

| item | Julia | Rust | .NET | Codon | Mojo | cpp | JAX |
|---|---|---|---|---|---|---|---|
| f64 pow/expm1/log1p | libdevice | **D libm (software)** | libdevice | libdevice | **D double-double** | libdevice | libdevice/XLA |
| f32 functions | libdevice f | libm f (fdlibm) | libdevice f | libdevice f | **D float-float** | libdevice f | XLA f32 |
| FMA contraction | **on** | off | **on** (ptxas) | off | off | **on** | **on** |
| fast-math | no | no | no | no | no | no | no |
| f64 instr. in f32 MYGA loop (as reported) | 1 | 2 | 4 | 46 | 17 | 34 | 0 (vector ops) |
| f64 arithmetic in f32 loop | none | none | none | none | none | none | none |
| rounding | native, own precision | same | same | same | **f64 Dekker tie** | same | same |
| error flags | atomics | atomics | atomics | atomics | **per-policy buffer** | atomics | carried |
| DV01 f32 block sums | f32 | f32 | f32 | f32 | f32 | f32 | **D f64** |

### 3.6 F. Outputs and checks

| item | Julia | Rust | .NET | Codon | Mojo | cpp | JAX |
|---|---|---|---|---|---|---|---|
| copied back | S totals; shipped per-policy; DV01 per-policy lpv | S | S | S | S | S | S (DV01 per chunk, inside timing) |
| checked DV01 | S host index order | S | S | S | S | S | S |
| device-order files | dv01 + cs01 | dv01 + cs01 | dv01 only | dv01 + cs01 | dv01 | dv01 | dv01 |
| sm_86 code built and assembled | yes | yes | yes | yes | yes | yes | yes (deviceless XLA) |
| kernel driver code run on CPU | no (emulator) | no (emulator) | **yes (CPU accelerator)** | no (shim; host path via mock libcuda) | no (emulator) | no (shim) | yes (same program, CPU backend) |
| device maths in the CPU check | no (Julia Base) | **yes** (same libm) | no (.NET) | no (glibc) | **yes** (same code) | no (glibc) | no (XLA CPU) |
| FMA in the CPU check = device | no | yes (off/off) | no | yes (off/off) | yes (off/off) | partly (GCC) | yes (XLA CPU on) |

### 3.7 G. Risks (all: never executed on a GPU)

| item | Julia | Rust | .NET | Codon | Mojo | cpp | JAX |
|---|---|---|---|---|---|---|---|
| register pressure / spills (VA) | f64 255 + spills | low, big stack | f64 242 | spills both | low, big stack | none | 4 B (f32) |
| 1 M VA f64 in 8 GiB | yes (~1.5 GB) | yes | yes | yes | yes | yes | yes (≤1 GB temps) |
| compile time on laptop | seconds | seconds | ~8 s VA, unreported | seconds | seconds | NVRTC ~6 s VA | 20-85 s per call |
| tool-chain pinning | CUDA 13.0 artifacts | nightly rustc | ILGPU 1.5.3 + NVVM 13.5.79 | private Codon 0.20.8, NVRTC 13.0 | MAX 26.7.0 | NVRTC 13.0 | jax[cuda13] 13.5 |
| watchdog (DV01 f64) | calibrated | calibrated | calibrated | calibrated | **fixed chunk** | **fixed chunk** | calibrated |

---

## 4. Discordances in the preliminary numbers, and what explains them

### 4.1 .NET `gpu-check-cpu` takes minutes, the others seconds

Dry run (`results/backends/dry-run-quick/*/journal.jsonl`), wall time per `gpu-check-cpu`: .NET 111-243 s (MYGA to
VA) and 22 s for DV01; Julia 38-74 s; JAX 21-138 s; Mojo 12-22 s; Codon 7-27 s; Rust 4-10 s; cpp 2-10 s.

- **Explained by the check method, not by the kernel.** .NET runs the real kernels on ILGPU's CPU accelerator, where
  every barrier and shuffle is emulated with thread synchronisation (2 barriers and Q × 5 shuffles per month per
  block). `CheckCpu` calls the full `Run` for the shipped and a 256-policy book (`Gpu.cs:344-358`), so each book runs a
  compile launch, a warm-up and 3 reps. It also translates every kernel through libNVVM. The report says a block
  takes seconds on the accelerator (`dotnet/REPORT.md:187`). DV01 is faster because only the shipped book runs there.
- Julia's 40-70 s are its JIT compiles plus an allocating emulator (21.5 s for the ULSG timing book in its JSON).
  JAX's are XLA CPU and deviceless GPU compiles.
- **Caveat:** the dry run predates the stable forms (`README-LAPTOP-WSL.md:12`); the code timed there is older.
- **Not comparable** with GPU speed in any way (class iv for any table that shows it).

### 4.2 DV01 device-order total DV01 ratios (f32, about 0.24 to 0.43 of the 5e-3 limit)

| back end | index order (checked) shipped / twins | device order shipped / twins | compared with |
|---|---|---|---|
| Julia | 0.374 / 0.406 | 0.429 / 0.411 | f64 |
| Rust | 0.376 / 0.408 | 0.053 / 0.006 (vs own index order); 0.429 / 0.414 vs f64, derived from its JSON | own index order |
| Codon | 0.374 / 0.406 | 0.429 / 0.411 | f64 |
| Mojo | 0.37 / 0.41 | 0.43 / 0.41 | f64 |
| cpp | 0.372 / 0.402 (GPU order); 0.266 / 0.274 loop | 0.429 / 0.419 | f64 |
| .NET | 0.297 / 0.297 | 0.28 | f64 |
| JAX | 0.241 / 0.237 | = index order | f64 |
| interpreter | 0.368 | – | f64 |

What explains it:
- The five CUDA-style back ends whose CPU check used FMA-free, correctly rounded f32 maths agree at 0.37-0.41
  (index) and 0.41-0.43 (device). The step from index to device order is the float32 block sums of rule 3 (5a); it is
  the same on all five. **Rust's 0.053 is the same effect measured against a different reference** (its own index
  order), not a different result.
- **.NET (0.28-0.30):** its CPU-accelerator run uses .NET's maths, including its own f32 `expm1`/`log1p` forms
  (`dotnet/REPORT.md:54`), not libdevice. Its per-policy f32 values differ, and DV01 is a small difference of large
  sums, so the ratio moves.
- **JAX (0.24):** XLA CPU maths and FMA move the per-policy f32 values (as GCC's FMA moves cpp's loop to 0.27). Its
  device-order sum is float64, not float32 per block (iii), so device = index.
- **Conclusion:** the spread comes from the CPU stand-in's maths and FMA and from the comparison reference, not from
  the kernels. On the GPU, .NET, Julia, Codon, cpp and JAX will all use libdevice and the ratios will move again.
  The cloud ratios do not predict the laptop's.

### 4.3 f64 instructions in the f32 month loop (MYGA: Julia 1, Rust 2, .NET 4, Mojo 17, cpp 34, Codon 46)

None of these is float64 arithmetic. All are the conversion (and on some, the store) of a result to float64:
- the block partial, once per block, quantity and month (all);
- the shipped book's per-policy float64 write, present in the code of the timing kernel but never executed there
  (pointer null / flag off).

| back end | what the number counts | why |
|---|---|---|
| Julia 1 | the partial's `cvt` | the timing kernel is a separate specialisation with no per-policy path |
| Rust 2 | 2 `cvt` | the per-quantity loop is not unrolled: 1 per-policy cvt + 1 partial cvt |
| .NET 4 | 2 cvt + 2 stores | not unrolled; its counter includes loads, stores, moves |
| Mojo 17 | 16 + 1 `cvt` | `comptime for q` unrolls the 16 per-quantity writes |
| cpp 34 | 17 cvt + 17 stores | unrolled, stores counted; method: kernel minus kernel without loop |
| Codon 46 | 23 cvt + store pairs | as cpp, plus 6 pairs not identified (probably loop versioning by NVRTC; the PTX was not kept) |

So the counts differ by **counting method and unrolling** (iv). Executed float64 work per month is the same: one
conversion by the thread writing each partial. The spread says nothing about speed.

### 4.4 Other preliminary figures

- **Build times** split compile work differently: Codon does NVRTC at `gpu-build` (8-23 s), cpp at `gpu-run` (in
  `compile_s`), Julia at both, .NET at `gpu-run` but unreported, JAX at `gpu-run` (twice). Only `build_s + compile_s`
  is comparable, and .NET's sum lacks the translation (iv).
- **Register counts** (Rust 78-112, Mojo 72-92 against 128-255 elsewhere): Rust and Mojo keep the whole state record
  in local memory (stack 1-4.9 KB); Julia keeps cells in registers and rings in global memory; the CUDA C++ ones keep
  the state struct local with high register use. This is a code-shape choice (ii) with an unknown effect on occupancy
  and memory traffic.
- **Stand-in run times** (Codon shim 0.52 s MYGA f32, .NET accelerator, etc.) measure CPU code, not GPU code.
- **Single-level precision ratios** agree (MYGA 0.127, ULSG 0.129, VA 0.291) except VA 0.295 for cpp and JAX: FMA in
  the CPU stand-in.

---

## 5. Classification of every difference, with the common rule proposed

| # | difference | platforms | class | common rule | cost to align |
|---|---|---|---|---|---|
| 1 | FMA contraction on vs off | on: Julia, .NET, cpp, JAX; off: Rust, Codon, Mojo | (ii) (allowed by SPEC:241, but a flag, not a platform property, for Rust, Codon, Mojo, cpp) | one setting for all; "on" is cheaper (JAX and ILGPU cannot easily turn it off) | Rust: drop `-nvptx-fma-level=0`, set contraction; Codon: `--fmad=true`; Mojo: `contract=fast`. Minutes each, then re-check |
| 2 | device maths | Rust libm, Mojo double-double / float-float | Rust (i); Mojo (i) for no libdevice, (ii) for double-double accuracy | platform maths at about 1 ulp, no extended precision | Mojo: single-double f64 pow/expm1/log1p (fdlibm-style); hours. Or report Mojo with a "own maths" note |
| 3 | per-call-site memo | .NET | (ii) | no run-time memo of maths calls in the scored run (or memo for all) | .NET: `PILOT_HOIST=0` at generation (zero cost); memo for others: a generator change each |
| 4 | DV01 `best_s` includes copy-back and host report | JAX | (iv) | time launches + sync only; report outside | move `report()` and the lpv copy out of the timed loop (`nested.py:336-340`, `:227`); small |
| 5 | padded policies computed | JAX | (ii)/(iv) | time N policies, not N rounded up to C | compile a remainder chunk, or report `policies_per_s` on Npad; small |
| 6 | DV01 chunk rule | cpp, Mojo fixed 65,536; .NET ≤32,768 from 4,096; JAX ≤16,384 from 1,024 | (iii) (TASK:136-141); JAX partly (i) | calibrate from 8,192 to 0.25 s, [1,024, 262,144] | cpp, Mojo: add calibration (an hour); .NET: two constants |
| 7 | `compile_s` meaning | all | (iv) | first-use cost from source to loaded module, plus first launch | .NET: start the stopwatch before `LoadStreamKernel`; others: state what is in it |
| 8 | DV01 book not materialised | cpp | (iii) (TASK:134, SPEC:40) | materialise | `dv_book` row = n; small |
| 9 | ring and state storage | Julia global scratch (iii, reported); Rust, Mojo whole state local (ii) | (ii)/(iii) | thread-local rings, cells as locals | Julia: no fixed-size local arrays (largely i); Rust: cells as locals in `step` (hours) |
| 10 | warp sums in global memory | Rust | (i) | – | – |
| 11 | DV01 device sums in f64 | JAX | (iii) (SPEC:445-449) | f32 within the group in the f32 build | small |
| 12 | price kernel / small copies inside timing | .NET, Codon (DV01); Julia, Codon memset + H2D | (iv), negligible | zeroing outside the clock | trivial |
| 13 | f64 `round_n` with Dekker tie | Mojo | (iii) minor (SPEC:235-237) | plain rint(x·10ⁿ)/10ⁿ | trivial; affects ULSG f64 only |
| 14 | error flags per-policy buffer | Mojo | (ii), negligible | – | – |
| 15 | calibration without warm-up | cpp | (ii) | one untimed launch first | trivial |
| 16 | `launches` field counts chunks | .NET, cpp | (iv) | kernel launches | trivial |
| 17 | `peak_device_mb` meaning | all | (iv) | own buffer sum (state it) | – |
| 18 | route label "native" for NVRTC CUDA C++ | cpp vs Codon | scoring | decide once: kernel language = platform language (cpp native, Codon hosted) or route = NVRTC (both hosted) | owner's decision |
| 19 | execution model (per-month fused kernels, chunk-wide reduction, carried flags) | JAX | (i) | – (TASK:179-188) | – |
| 20 | f64 instruction counting method | all | (iv) | count executed f64 arithmetic separately from cvt/ld/st | reporting only |
| 21 | CPU check fidelity (driver, maths, FMA) | all | information | – | – |
| 22 | non-base DV01 items run without block lockstep | .NET | (ii), likely small | – | – |

---

## 6. What could not be determined without a GPU

1. Whether any `gpu-run` works at all: Julia (Adapt rule, Int64 atomics), Rust (cudarc load, PTX 7.1 JIT), .NET
   (ILGPU and libNVVM under WSL), Codon (real driver path, only a mock ran), Mojo (MAX runtime, `libnvidia-ml`),
   cpp (NVRTC for the device), JAX (`jax[cuda13]` wheels on the WSL driver).
2. The size of the FMA effect on sm_86, in f64 (1/64 rate) and f32.
3. The cost of Mojo's double-double and float-float maths and Rust's `libm` against libdevice.
4. Whether .NET's memo gains on the GPU or loses to its extra registers (MYGA f64 at 255).
5. Occupancy and memory traffic of the three state layouts (Julia global scratch; Rust and Mojo local state of 1-4.9
   KB; CUDA C++ local struct), and the effect of the VA spills (Julia, Codon).
6. The chunk sizes the calibrations pick, the number of launches, and whether the fixed DV01 chunk of cpp and Mojo
   (one launch of 35,000 × 39 item threads) stays under the Windows display watchdog in f64.
7. That ILGPU translates at `LoadStreamKernel` (the reading of the API says so; so .NET's `compile_s` omits it).
8. JAX: the per-month command-buffer launch cost, XLA's GPU fusions, and the actual work spent on padded policies.
9. f64 bit-equality and f32 precision ratios on the GPU (libdevice and FMA differ from every CPU stand-in except
   Rust's and Mojo's maths).
10. The 6 unexplained convert+store pairs in Codon's count (its PTX was not kept).
11. First-launch effects under lazy module loading, and clocks or throttling on the laptop.
