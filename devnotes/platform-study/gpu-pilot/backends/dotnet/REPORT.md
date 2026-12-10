# dotnet: back-end report

Numbers marked "cloud" were measured on the agent's machine (4 cores, shared, no GPU). Laptop numbers come from the
runner.

## Summary

- **No GPU execution was done in the cloud.**
- **What is delivered:**
  - **Loop form:**
    - MYGA, ULSG and VA in f64, f32 and mixed;
    - DV01 at 25 bp (`dv01_25bp`, scored) and at 1 bp (`dv01`), with its nested valuation level, in all three variants.
    - f64 is bit-equal to the shipped references on all three single-level models. DV01's dv01 is bit-equal too; its cs01 and the timing books are within tolerance.
  - **GPU form:** native .NET with ILGPU 1.5.3, for the same models and variants.
    - Default route `ilgpu-libdevice`: NVIDIA libdevice maths through libNVVM.
    - Route `ilgpu-software`: ILGPU.Algorithms' software maths, kept for comparison.
    - DV01 follows the prescribed mapping: a policy kernel, then an item kernel item-major.
  - **Everything is C#:**
    - the generator from the schedule (`gen/Gen`);
    - the check orchestration (`Gen check-cpu`);
    - the native data preparation (`Gen data-prep`, the task P2 data layer).

    `setup.sh`, generate, build and run need no Python (`results-cloud/no-python.txt`). The only Python left is the evaluator's checkers and `precision_check.py`, which `gpu-check-cpu` calls.
  - **Data:** `./run.sh data-prep MODEL OUT` builds every input field the schedule names from lifelib's model folder and its CSVs. Every prepared field equals the old one: MYGA 56 of 56, ULSG 43 of 43, VA 70 of 70, maximum difference 0. Runs then read the prepared folder.
- **Three things to know about .NET's GPU route:**
  1. **libdevice is the default.** The laptop investigation showed ILGPU.Algorithms' software `pow` is 90% of the float64 kernel time, and that libdevice brings ILGPU to CUDA's speed.
     - libNVVM and libdevice come from NVIDIA's `nvidia-nvvm` 13.5.79 wheel: the investigation's wheel, the laptop's CUDA 13. `setup.sh` fetches it with curl, checks its sha256 and unzips it; no Toolkit, no Python.
     - The host refuses to run the default route without libdevice, rather than falling back silently.
  2. **`pow` is memoised per call site on its last arguments,** generated from the schedule.
     - A `pow` of per-policy constants runs once per policy, and one of a yearly argument once a year.
     - It is exact: the same arguments give the same result and the same flags, merged at each use.
     - It reaches 8 / 4 / 3 / 21 call sites (MYGA / ULSG / VA / DV01). `PILOT_HOIST=0` turns it off for comparison.
  3. **FMA contraction is left to ptxas,** the driver's default, which the native-maths rule allows. Kernels load through ILGPU's own API; the earlier reflection-based `.rn` reload is gone. VA f64 uses 236 registers and a 3,168 B stack, with no spills.

## Tool chain

| item | value |
|---|---|
| language and version | C# 14, .NET SDK 10.0.405 (runtime 10.0.16), pinned in `setup.sh` |
| CPU compiler / JIT and flags | Roslyn, Release; RyuJIT at run time (tiered compilation, dynamic PGO: defaults). RyuJIT does not contract multiply and add into an FMA; .NET has no fast-math. float runs in binary32 (SSE) |
| parallel mechanism for W workers | threads; tasks of clamp(ceil(N/(8W)), 64, 4096) consecutive policies from an `Interlocked.Add` counter; per-worker totals added in worker order; W = 1 runs on the calling thread. Each worker allocates its own state, rings and totals on its own thread: 1-to-4-worker speed-up 3.2–4.1× on 4 cloud cores, so no false sharing to fix |
| GPU route | **native ILGPU 1.5.3 + ILGPU.Algorithms 1.5.3** (NuGet, pinned). It is maintained, needs only the NVIDIA driver, supports float64, warp shuffles, shared and local memory, and has a CPU accelerator for checking without a GPU. Default `ilgpu-libdevice`: `ContextBuilder.LibDevice(libnvvm.so.4, libdevice.10.bc)` and a `PTXBackend` with `NvvmAPI`. `ilgpu-software`: `PILOT_GPU_ROUTE=ilgpu-software` |
| GPU compiler and FMA | ILGPU PTX back end (O2, `MathMode.Default`), loaded by ILGPU, assembled by the driver; FMA contraction: ptxas default |
| CUDA needed | driver only (CUDA 13 on the laptop). libNVVM and libdevice from the `nvidia-nvvm` 13.5.79 wheel (Linux x86_64, sha256 6344a46b…); ptxas, for `gpu-check-cpu` only, from the `nvidia-cuda-nvcc` 13.5.79 wheel (sha256 076e24ca…) |
| `pow` | CPU: `Math.Pow` / `MathF.Pow`. GPU: libdevice `__nv_pow` / `__nv_powf` (default) or ILGPU.Algorithms `XMath` (software). CPython's special cases first (`src/R.cs`) |
| round | native (owner's rule): `Math.Round(x·10ⁿ)/10ⁿ`, ties to even |
| code production | **`gen/Gen` (C#)**: the generator `Gen.cs` (537 lines), `CheckCpu.cs` (174) and `DataPrep.cs` (118). The generator project builds in 2.5 s (once). Generating one model takes 0.07–0.14 s and writes a C# file of 2,431 / 2,082 / 5,209 / 2,751 lines (MYGA / ULSG / VA / DV01). The C# generator replaced a Python one; with the memo off (`PILOT_HOIST=0`) its output was byte-identical for all 18 model × precision × form cases (`results-cloud/generator-port-diff.txt`), and the Python generator was then deleted. Hand-written, model-independent: `src/R.cs` (167), `Data.cs` (66), `Loop.cs` (187), `Gpu.cs` (337), `Levels.cs` (152, DV01 CPU driver), `LevelsGpu.cs` (256, DV01 kernels and host), `run.sh` (116), `setup.sh` (37). The data layer (`data/`): the task P2 files, unchanged (`DataLayer.cs` 410, `DataLayerModels.cs` 45, recipes and literal References per model). |

## Correctness (cloud)

| model | check | result |
|---|---|---|
| MYGA | loop f64 shipped / timing | shipped 110,880 of 110,880, **bit-equal**; timing PASS |
| ULSG | loop f64 | shipped 102,195, **bit-equal**; timing PASS |
| VA | loop f64 | shipped 338,100, **bit-equal**; timing PASS |
| dv01_25bp | loop f64 shipped / twins1050 | shipped: liability_pv, dv01, cs01 **bit-equal**; twins1050: liability_pv and dv01 **bit-equal**, cs01 within tolerance (8.4e-7 abs; the workers' cash-flow sums) |
| dv01 (1 bp) | loop f64 | shipped and twins1050 PASS against modelx's references (liability_pv and dv01 bit-equal) |
| MYGA, ULSG, VA | GPU kernels on ILGPU's CPU accelerator (shipped book and a 256-policy book), libdevice route | per-policy results, discrete cells and 256-policy totals **bit-identical** to the CPU emulation of the kernels' order. The emulation passes the checkers (f64 shipped bit-equal; timing PASS) |
| dv01_25bp | GPU kernels on the CPU accelerator, shipped book | liability_pv and dv01 **bit-identical** to the loop form; cs01 within 4.7e-10 (cash flows summed in block order); checker PASS. Device-order dv01 against the checked one: 1.2e-11 relative |
| all | with the inputs from `data-prep` instead of the old folders | the same checker results (MYGA, ULSG, VA shipped bit-equal, timing PASS; DV01 shipped and twins1050 PASS) |

On the CPU accelerator the kernels run .NET's `Math.Pow`. On the GPU libdevice runs (or `XMath` on the software route), so the last bits will differ there.

## Precision test (f32 and mixed against own f64)

The GPU rows are the GPU order computed on the CPU, and give the same worst values as the loop. Worst value over both books:

| model | variant | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result | reference interpreter |
|---|---|---|---|---|---|---|---|
| MYGA | f32 = mixed | 1.40e-4 | 9.43e-6 | 2.14e-5 | 0 | PASS | PASS (ii 8.18e-6) |
| ULSG | f32 | 4.95e-4 | 3.50e-6 | **4.82e-3** (`sg_pp`) | 0 | **FAIL** | FAIL (iii) 4.82e-3 |
| ULSG | mixed `{sg_rate_mth}` | 1.21e-4 | 3.50e-6 | 1.29e-4 | 0 | PASS | PASS 1.29e-4 |
| VA | f32 = mixed | 1.35e-4 | 3.95e-6 | 1.79e-5 | 0 | PASS | PASS |

**DV01, all single** (`precision.double` is still empty in the published schedules, so mixed = f32). It fails, as expected; per the coordinator, no double set was searched. Loop, twins1050 book:

| model | liability_pv per policy (limit 1e-5) | liability_pv totals | dv01 / book total (limit 1e-3) | cs01 / book total | dv01 per policy |
|---|---|---|---|---|---|
| dv01_25bp | 3.25e-5 | 2.48e-5 | 3.05e-2 | 3.53e-2 | 1.20 |
| dv01 (1 bp) | 3.12e-5 | 2.34e-5 | 1.19e-1 | 8.76e-1 | 7.67 |

Mixed's cost against all-single on the CPU loop cannot be measured until a set is published.

## Verification without a GPU (`gpu-check-cpu`)

For each of the 9 single-level cases, and DV01 at 25 bp in f64:
1. The kernels are translated to PTX for sm_86 by ILGPU's back end with the route's libdevice settings.
2. ptxas 13.5 assembles them.
3. The kernels run on ILGPU's CPU accelerator.
4. The accelerator's results are compared with the emulation's (DV01: with the loop form's).
5. The checkers run.
6. The precision test runs against own f64.

All pass (ULSG f32's precision FAIL is the expected result). Registers, stack and spills (libdevice route, with the `pow` memo):

| model | f64 | f32 | mixed |
|---|---|---|---|
| MYGA | 238 regs, 424 B, no spill | 172, 280 B, none | 172, 280 B, none |
| ULSG | 210, 840 B, none | 150, 496 B, none | 151, 496 B, none |
| VA | 236, 3,168 B, none | 211, 1,880 B, none | 211, 1,880 B, none |
| dv01_25bp (f64) | PolicyKernel 135, 136 B; ItemKernel 208, 112 B; ReduceKernel 22; PriceKernel 37; no spills | | |

**Not verified before the laptop:**
- running on a CUDA device;
- GPU timings and chunk sizes;
- f64 bit-equality on the GPU;
- DV01's twins1050 book on the CPU accelerator (too slow there; its loop form passes);
- whether the memo's extra registers (MYGA f64: 238 against 178) cost more on the GPU than the `pow`s they save. `PILOT_HOIST=0` gives the comparison.

## Timings (cloud CPU, 4 cores, best of 3 after a warm-up)

| model | book | precision | loop 1 worker s | loop 4 workers s | policies/s (4 workers) |
|---|---|---|---|---|---|
| MYGA | timing (11,200) | f64 / f32 / mixed | 0.675 / 0.564 / 0.547 | 0.199 / 0.138 / 0.139 | 56,317 / 80,883 / 80,837 |
| ULSG | timing (9,000) | f64 / f32 / mixed | 0.483 / 0.473 / 0.476 | 0.133 / 0.134 / 0.148 | 67,585 / 67,027 / 60,876 |
| VA | timing (6,647) | f64 / f32 / mixed | 1.518 / 1.458 / 1.436 | 0.416 / 0.384 / 0.383 | 15,967 / 17,323 / 17,355 |
| dv01_25bp | twins1050 | f64 | 2.596 | 0.698 | 1,504 (×39 valuation items) |

**Data preparation** (`data-prep`, the C# data layer): 0.043 s (MYGA), 0.036 s (ULSG), 0.095 s (VA), 0.041 s (DV01's 25 fields).

**DV01 laptop book:** on the 4 cloud cores the f64 loop does about 375 policies/s per worker. For 10–20 s on the laptop's 8 threads I suggest **42,000 policies** (3,000 × 14). The runner can scale it from the laptop's twins1050 time.

## Device memory per policy

| | MYGA | ULSG | VA | DV01 |
|---|---|---|---|---|
| book data per policy (f64 / f32) | 320 / 248 B | 224 / 172 B | 432 / 316 B | 120 B (f64) + 39 liability_pv (312 B) |
| partials per block of 128 | 61.9 KB | 88.7 KB | 114.8 KB | 4.8 KB per item block (600 months) + 8 B |
| local memory per thread (f64 / f32) | 424 / 280 B | 840 / 496 B | 3,168 / 1,880 B | item thread 112 B, policy thread 136 B |
| largest chunk | 262,144 policies | 262,144 | 262,144 | 32,768 policies = 1.28 M item threads |

- **DV01 per chunk:** 72 B of captured imports per policy. The book's `esg_P` (41 × 601 float64, 197 KB) is shared by every thread.

## Differences from BACKEND-TASK.md and why

- **Timing-book outputs in `gpu-check-cpu`** come from a CPU emulation of the kernels' arithmetic and reduction order: on ILGPU's CPU accelerator a block takes seconds. The kernels themselves run on the accelerator for the shipped and 256-policy books, and their files are bit-identical to the emulation's.
- **DV01's report on the GPU** follows spec 10:
  - the checked dv01 comes from the per-policy liability_pv copied back, summed in index order;
  - `dv01_device.bin` and `dv01_device_order_max_rel_diff` report the device-order totals;
  - `mkt_price` for cs01 is tabulated by a kernel.
- **The report's names** `pv_acc`, `net_cf` and `mkt_price` are taken from spec section 10, where the report is defined in words. Everything else about DV01 comes from the schedule: items, imports, closes, curves, the loop start. The shock size is in the schedule (`mkt_price`'s literal); nothing in the code depends on it.

## Open points for the coordinator

- **Laptop runs:** the libdevice route against `ilgpu-software`, and the `pow` memo against `PILOT_HOIST=0`. The memo adds registers on the GPU, so measure it there.
- **DV01 mixed:** waiting for the published double set (25 bp schedule).
- **VA f64 at 236 registers:** if it is slow, splitting the month body is the candidate (not done).
