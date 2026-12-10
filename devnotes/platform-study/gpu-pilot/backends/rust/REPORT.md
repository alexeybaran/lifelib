# rust: back-end report

"cloud" = the agent's machine (4 vCPU Intel Xeon @ 2.10 GHz, no GPU). "laptop" = the runner's results, to be filled in
later.

## Summary

- **No GPU execution was done in the cloud.** The GPU form was compiled for the device (PTX for sm_86, assembled by
  `ptxas` 13.0), and its driver and kernel body were run on the CPU. It has not run on a GPU.
- What is delivered:
  - **loop form:** MYGA, ULSG and VA, in f64, f32 and mixed, on 1 or W workers. Checked on the shipped and timing
    books, with the precision tests.
  - **GPU form:** one route, **native Rust**, in f64, f32 and mixed for all three models. Checked without a GPU on the
    shipped and timing books, with the precision tests.
  - **Commands:** all six commands of BACKEND-TASK section 4, plus `setup.sh` (tested from scratch in the cloud).
  - **Stage 2, DV01** (nested level; section "Stage 2: DV01" below): loop and GPU form, all three precisions, checked
    in the cloud without a GPU; the double set found (21 variables).
  - **Missing:** any run on a GPU.
- **Three things to know about this platform's GPU route:**
  1. The kernel is Rust: the **same generated `model.rs`** that the CPU loop form uses, compiled by rustc's own NVPTX
     back end. This needs a **pinned nightly** (`nightly-2026-11-20`) because `extern "gpu-kernel"` and inline PTX
     (`shfl.sync`) are unstable. The host is stable Rust 1.97.0 with `cudarc` 0.19.10 (driver API, `libcuda` loaded
     at run time).
  2. **No CUDA Toolkit is needed on the laptop.** rustc writes the PTX, and the driver JIT-compiles it at load time
     (`compile_s`). The kernel's maths is `no_std` Rust: `pow`/`powf` from the `libm` crate (a port of musl), and
     floor, fmod, rint and copysign from the same crate. The CPU loop form uses glibc's `pow`/`powf`.
  3. **float64 is fully supported** (PTX `.f64` instructions). Contraction is on in the kernels (rule R2): a multiply
     feeding an add or subtract becomes `fma.rn`. In the f32 build the month loop has no float64 arithmetic (one
     conversion per block, quantity and month).
     1.0–4.9 kB, 78–112 registers, no spills).

## Tool chain

| item | value |
|---|---|
| language and version | Rust 1.97.0 (host and CPU loop); Rust `nightly-2026-11-20` (rustc 1.102.0-nightly 6905905bb) for the kernel; Python 3 for the generator and the command layer only |
| CPU compiler and flags | rustc/LLVM 1.97.0, `--release`: `opt-level=3`, `lto="fat"`, `codegen-units=1`, `-C target-cpu=native`, **contraction ON** (`-C llvm-args=-fp-contract=fast`: LLVM may fuse a*b+c into an FMA; no reassociation), no fast-math. See "Settings used for the benchmark" |
| parallel mechanism for W workers | `std::thread::scope`: W OS threads. Tasks of `clamp(ceil(N/(8W)), 64, 4096)` consecutive policies are taken from a shared `AtomicUsize` counter (fetch-add). Each worker keeps its own state (allocated once) and its own totals `[Q][T]`, added in worker order at the end. W = 1 runs inline, with no threads |
| GPU route | **native**: a Rust kernel crate (`kernel/`, `#![no_std]`, `extern "gpu-kernel"`), compiled to PTX by rustc's NVPTX back end. Host: `cudarc` 0.19.10 (`driver`, `dynamic-loading`, `cuda-13000`). **Why:** maintained (rustc tier-2 target nvptx64-nvidia-cuda; cudarc releases in 2026, with CUDA 13 features); it targets sm_86 directly; float64 works; and it is one source for CPU and GPU. Rust-CUDA (`rustc_codegen_nvvm`) needs its own old LLVM 7 and a CUDA Toolkit. `rust-gpu` targets SPIR-V/Vulkan, where float64 support varies and there is no CUDA. Not chosen: hosted CUDA C++ through NVRTC (not built; not needed) |
| GPU compiler and FMA setting | rustc `--target nvptx64-nvidia-cuda -Z build-std=core`, `RUSTFLAGS="-C target-cpu=sm_86 -C llvm-args=-nvptx-fma-level=2"`. PTX ISA 7.1, `.target sm_86`. **Contraction ON** (rule R2, alignment round), see the alignment section below. No fast-math |
| CUDA version needed | **driver only** (CUDA 13 driver; PTX 7.1 is JIT-compiled by any CUDA ≥ 11.1 driver). No Toolkit. `ptxas` (the pip wheel `nvidia-cuda-nvcc` 13.0.88, `setup.sh --ptxas`) is used only by `gpu-check-cpu` |
| `pow` used | CPU loop: glibc `pow` / `powf` (through `f64::powf` / `f32::powf`), after CPython's `float_pow` special cases. GPU: `libm` crate 0.2.15 `pow` / `powf` (musl's algorithm, pure Rust), after the same special cases. The CPU run of the GPU form uses the GPU's `libm` pow |
| how the code is produced | **generator** `gen.py` (401 lines, Python) reads only `schedule/<model>.json` and writes one Rust module `model.rs`: 2,148 lines (MYGA), 1,886 (ULSG), 4,566 (VA). That module is compiled three times: into the host binary twice (module `m` with glibc pow, the CPU loop form; module `e` with libm pow, the CPU run of the kernel), and into the PTX kernel. Hand-written: `rt/` (built-ins, 219 lines), `host/` (data, loop driver, kernel driver on the CPU, cudarc host; 719 lines), `kernel/` (153 lines), `rb.py` (commands, 254 lines) |

**Shape of the generated code** (BACKEND-TASK section 2):
- `St`: the per-policy state. Constants, this month's value of every cell, rings as `[T; ring_size]`, the month
  caches of cached pure functions, the flags and `err_cell`. It is allocated once per worker (and once per GPU
  thread), with no allocation in the policy or month loop.
- `init()`: the constants in order, then the horizon with the HORIZON rule.
- `step(t0)`: every month cell once, in file order. The ring write follows the cell. A delayed cell runs at
  t0 − delay inside [0, L).
- One function per constant, month cell, pure function and keyed function.
- Locals are typed per body precision; in `mixed` every node follows its `"p"`, with conversions only where a node's
  precision differs from its operand's.
- Data: `D` holds raw addresses and scalar bits (`#[repr(C)]`, the same layout on host and device) and the row
  stride: P on the CPU (row n mod P), N for the materialised GPU book.

## Correctness (cloud)

The checkers are `python3 <inputs>/<check.script> shipped|timing OUT <inputs>` (tolerance 1e-6 + 1e-10·|ref|). The
files are in `results-cloud/`.

| model | check | result |
|---|---|---|
| MYGA | loop f64, shipped (W = 1 and 4) | PASS, 110,880 of 110,880 within tolerance, **110,880 bit-equal** |
| MYGA | loop f64, timing (W = 1 / 4) | PASS, 7,920 of 7,920; 2,965 bit-equal at W = 4 (sum order) |
| MYGA | loop f64, 100,000-policy book (W = 4) against the scaled shipped references | max rel diff 4.2e-13 |
| MYGA | GPU f64 checked without a GPU: kernel driver and body run on the CPU (blocks of 128, warp tree, warps in order, blocks in order, chunks of 8,192; libm pow) | shipped: 110,880 within tolerance, 102,188 bit-equal, max rel 1.0e-14, checker PASS. Timing: 7,920 within, max rel 1.7e-13, checker PASS. 100,000 book: max rel 5.5e-15 |
| MYGA | GPU f32 / mixed: largest relative difference against the f64 references | 1.40e-4 (shipped and timing) |
| ULSG | loop f64, shipped / timing | PASS / PASS (shipped bit-equal, `round(x, n)` included) |
| ULSG | GPU f64 checked without a GPU | shipped: 102,195 within tolerance, 102,049 bit-equal, max rel 1.2e-15, PASS. Timing: 11,355 within tolerance, max rel 1.2e-13, PASS |
| ULSG | GPU f32 / mixed: largest relative difference | f32 3.97e-2 (`sg_pp`, see the precision test); mixed 1.30e-2 per value, 6.3e-4 on the timing totals |
| VA | loop f64, shipped / timing | PASS / PASS (shipped bit-equal) |
| VA | GPU f64 checked without a GPU | shipped: 338,100 within tolerance, 309,718 bit-equal, max rel 6.5e-13, PASS. Timing: 14,700 within tolerance, max rel 8.0e-14, PASS |
| VA | GPU f32 / mixed: largest relative difference | 2.58e-2 per value, 2.40e-2 on the timing totals (largest where a value is small; the precision test passes) |

The f32 and mixed builds fail the checkers' float64 tolerance, as expected. Their acceptance is the precision test.
No error flag fires on any book, as the spec says. The flag paths (raise, DIV0, INDEX, HIST, ROUND, POW, HORIZON) are
implemented as in spec section 7 but not exercised by these books.

## Precision test (`backends/precision/precision_check.py`, f32 and mixed against our own f64)

Worst value of each test. For (i) and (ii) the timing book is shown; the shipped book's figures are the same or
smaller. Loop: `results-cloud/precision-loop-*.txt`. GPU: the `precision-test` check of
`results-cloud/gpu-check-cpu-*.json`.

| model | form | variant | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result | reference interpreter |
|---|---|---|---|---|---|---|---|---|
| MYGA | loop | f32 | 1.40e-4 (`mva_pp`) | 9.43e-6 (`claims_maturity`) | 2.14e-5 (`mva_pp`) | 0 differ | PASS | PASS |
| MYGA | GPU (run on CPU) | f32 | 1.40e-4 | 9.43e-6 | 2.14e-5 | 0 | PASS | PASS |
| MYGA | loop / GPU | mixed (= f32) | 1.40e-4 | 9.43e-6 | 2.14e-5 | 0 | PASS | PASS |
| ULSG | loop | f32 | 4.95e-4 (`sg_pp`) | 3.50e-6 (`claims_lapse`) | **4.82e-3** (`sg_pp`, policy 2, month 731) | 0 | **FAIL (iii)** | FAIL (iii) 4.82e-3 |
| ULSG | GPU (run on CPU) | f32 | 4.95e-4 | 3.50e-6 | **4.82e-3** | 0 | **FAIL (iii)** | FAIL (iii) 4.82e-3 |
| ULSG | loop / GPU | mixed `{sg_rate_mth}` | 1.21e-4 (`av_pp`) | 3.50e-6 | 1.29e-4 (`sg_pp`) | 0 | PASS | PASS (1.29e-4) |
| VA | loop / GPU | f32 | 1.35e-4 (`withdrawals`) | 3.95e-6 (`net_cf`) | 1.79e-5 (`sa_pp_1`) | 0 | PASS | PASS |
| VA | loop / GPU | mixed (= f32) | 1.35e-4 | 3.95e-6 | 1.79e-5 | 0 | PASS | PASS |

**Where we differ from the reference interpreter, and why:**
- **MYGA (ii):** our `claims_maturity` worst is 9.43e-6 against the interpreter's 8.18e-6 (limit 1e-5). This is the
  thin margin PRECISION.md warns of.
- **Cause: `powf`.** The interpreter's float32 power is NumPy's `np.power(float32, float32)`. In the cloud it
  differs from glibc's `powf` in 1,483 of 20,000 random arguments `(1 − q)^(1/12)`. Our CPU form uses glibc `powf`
  and our GPU form uses the `libm` crate's `powf`; these two agree with each other.
- **The effect on the shipped book.** Comparing our f32 with `interp.py --prec f32` per policy
  (`results-cloud/interp-compare.txt`): 84–90% of values are bit-equal. The largest difference is 5.2e-6 (MYGA),
  9.0e-6 (ULSG) and 1.3e-5 (VA) of each quantity's peak, always in `claims_death`. There `mort_rate_mth =
  1 − (1 − q)^(1/12)` cancels, and one last-bit `powf` difference becomes a 1e-4 relative difference of the monthly
  rate.
- **Everything else matches the interpreter's table digit for digit:** ULSG f32 fails (iii) at 4.82e-3, ULSG mixed
  passes at 1.29e-4, VA passes at 1.79e-5.

## Verification without a GPU (`gpu-check-cpu`)

`./run.sh gpu-check-cpu MODEL PREC` runs these checks:
1. Builds the PTX.
2. Assembles it with `ptxas -arch=sm_86 -v`.
3. Runs the GPU form's driver and kernel body on the CPU, on the shipped book and the timing book. This is the
   generated `model.rs` compiled with the GPU's `libm` pow, driven exactly as `rb_main`/`rb_reduce` are: blocks of
   128 stepping through the months together; the warp tree `v += shfl_down(v, 16, 8, 4, 2, 1)`, emulated lane by
   lane (a lane past 31 reads its own value, as `shfl.sync.down` with clamp 31 does); the 4 warp sums added in warp
   order from 0.0; partials per block; reduce in block order; chunks of 8,192 on the materialised book.
4. Compares the results per policy with the references.
5. Runs the checkers (f64) or the precision test against the f64 run (f32, mixed).

| model | prec | PTX → ptxas sm_86 (`rb_main`) | host / kernel build s | CPU run of the kernel, shipped vs references | timing vs expected |
|---|---|---|---|---|---|
| MYGA | f64 | 96 registers, 1,528 B stack, 0 spills, 0 fma | 3.6 / 2.6 | 110,880/110,880 within, 102,188 bit-equal | 7,920/7,920 within |
| MYGA | f32 | 78 registers, 1,024 B stack, 0 spills | 3.7 / 2.5 | max rel 1.40e-4 | max rel 1.40e-4 |
| MYGA | mixed | 78 registers, 1,024 B stack, 0 spills | 3.6 / 2.3 | = f32 (empty double set) | = f32 |
| ULSG | f64 | 112 registers, 1,920 B stack, 0 spills | 2.9 / 2.1 | 102,195/102,195 within, 102,049 bit-equal | 11,355/11,355 within |
| ULSG | f32 | 96 registers, 1,152 B stack, 0 spills | 3.0 / 1.9 | max rel 3.97e-2 | max rel 5.30e-3 |
| ULSG | mixed | 96 registers, 1,160 B stack, 0 spills | 3.1 / 1.8 | max rel 1.30e-2 | max rel 6.27e-4 |
| VA | f64 | 96 registers, 4,888 B stack, 0 spills | 10.8 / 4.9 | 338,100/338,100 within, 309,718 bit-equal | 14,700/14,700 within |
| VA | f32 | 78 registers, 2,888 B stack, 0 spills | 9.1 / 4.6 | max rel 2.58e-2 | max rel 2.40e-2 |
| VA | mixed | 78 registers, 2,888 B stack, 0 spills | 8.9 / 4.2 | = f32 (empty double set) | = f32 |

The stack frame is the per-thread state, which sits in local memory. Its rings are indexed at run time, and LLVM
keeps the whole state in local memory. It is not spilling. Forcing every generated function `#[inline(always)]` did
not change this (MYGA f32: 1,024 B, 80 registers).

**Not verified before the laptop:**
- that the driver loads and JIT-compiles the PTX (`compile_s`);
- the launch itself (kernel parameters through cudarc, grid and block sizes);
- the shuffles, barriers and atomics on a device;
- the chunk calibration;
- every GPU timing and `peak_device_mb`.

`gpu-run` was built and runs up to opening the driver. In the cloud it returns `ok: false`: "Unable to dynamically
load the cuda shared library".

## Timings (cloud CPU only; the laptop table comes from the runner)

Loop form, timing book, best of 3 after one warm-up (`results-cloud/loop-run-*.json`); 4 vCPUs.

| model | book | precision | loop 1 worker s | loop 4 workers s | policies/s (4 workers) | loop-build s (generate + cargo) |
|---|---|---|---|---|---|---|
| MYGA | timing (11,200) | f64 | 0.827 | 0.221 | 50,667 | 0.03 + 3.1 |
| MYGA | timing | f32 | 0.716 | 0.214 | 52,377 | 0.04 + 3.6 |
| MYGA | timing | mixed | 0.656 | 0.191 | 58,767 | 0.03 + 3.3 |
| ULSG | timing (9,000) | f64 | 0.582 | 0.158 | 56,930 | 0.03 + 2.9 |
| ULSG | timing | f32 | 0.456 | 0.130 | 69,356 | 0.03 + 3.0 |
| ULSG | timing | mixed | 0.461 | 0.120 | 75,085 | 0.03 + 2.8 |
| VA | timing (6,647) | f64 | 1.180 | 0.443 | 15,018 | 0.06 + 8.7 |
| VA | timing | f32 | 1.141 | 0.329 | 20,222 | 0.09 + 11.3 |
| VA | timing | mixed | 1.130 | 0.279 | 23,797 | 0.05 + 11.3 |

- **Builds.** The build times are cargo builds of the binary with dependencies already compiled; the first build on
  a machine also compiles cudarc and serde_json (about 15 s).
- **Single precision on the CPU.** It gains 1.0–1.3× on one worker and up to 1.6× on four (VA). The loop form
  evaluates one policy at a time in scalar code, so float32 gains no vector width. The gain is from smaller state
  and cheaper `powf`.
- **mixed vs f32.** mixed and f32 generate the same code for MYGA and VA, so their differences are run-to-run noise
  on a shared cloud machine.

## Device memory per policy

- **Book data (materialised, one row per policy):**
  - MYGA 320 B per policy in f64; ULSG 224 B; VA 432 B.
  - f32 halves the floating fields; i64 fields stay 8 B.
  - Shared tables are uploaded once: MYGA 5.2 kB, ULSG 4.7 kB, VA 2.0 MB.
  - The 1,000,000-policy book therefore needs 0.22–0.43 GB of data.
- **Partials per block of 128:** NQ·T·8 B = 63 kB (MYGA), 91 kB (ULSG), 118 kB (VA). There is also a scratch area of
  (4·NQ + 128)·8 B per block, for the warp sums and the block's horizons.
- **Local memory per thread (state and rings):** the ptxas stack frame, 1.0–1.9 kB for MYGA/ULSG and 2.9 kB (f32) to
  4.9 kB (f64) for VA.
- **Largest chunk:** 262,144 policies = 2,048 blocks, so partials are 130 MB (MYGA) to 241 MB (VA). The chunk is
  calibrated to about 0.25 s per launch from a first chunk of 8,192, clamped to [1,024, 262,144]. The shipped book
  runs in one chunk.
- **Shipped book only:** a per-policy results buffer `[n][Q][T]` and a discrete-cell buffer `[n][K][T]` on the device.

## Differences from BACKEND-TASK.md and why

- **`round(x, n)`** is the owner's rule (1): `rint(x · 10ⁿ) / 10ⁿ` in binary64, not Python's exact decimal rounding.
  ULSG's two `round_n` calls still give bit-equal shipped results.
- **Shared memory.** Rust on nvptx has no `__shared__` variables, so the warp sums and the block's horizons pass
  through a per-block scratch area in global memory between `bar.sync` barriers. The order of the additions is the
  prescribed one: the warp tree, warps in order from 0.0, blocks in order.
- **The block's longest horizon** is taken from the 128 horizons in the scratch area, not from a warp-shuffle max.
  The value is the same.
- **`errinfo` on the GPU:** the count and the OR of the flags are atomic, and the first policy is an atomic min of
  `n << 24 | err_cell`. So `first_cell_id` belongs to the lowest flagged policy, which is exact; the reference kernel
  writes it racily.
- **`peak_device_mb`** is the sum of the buffers this run allocates (book, D, partials, scratch, totals, per-policy
  buffers). It is not a driver query.
- **Generator language.** The generator is Python, emitting Rust. The task allows a generator in any language; the
  timed code is Rust.

## Open points for the coordinator

1. **Nightly Rust for the kernel.** The native route needs `extern "gpu-kernel"` (feature `abi_gpu_kernel`) and
   `asm!` on nvptx (`asm_experimental_arch`). Both are unstable, so the kernel is pinned to `nightly-2026-11-20` while
   the host and the CPU loop are stable 1.97.0. An earlier attempt using `link_llvm_intrinsics` for the shuffle
   crashed this nightly (ICE in the ABI check). Inline PTX works.
2. **Untested on a device.** Load, launch, shuffles, atomics, the chunk calibration and the timings: see
   "Not verified".
3. **The kernel's state is in local memory** (1–4.9 kB per thread). If the laptop shows the GPU form
   memory-bound, a register-friendlier state layout is the first thing to try. Candidates: cells as locals in
   `step`, and rings split per cell.
4. **Stage 2 (DV01)** is done; see its section.
5. **Flag paths are unexercised.** As BACKENDS-NOTES says, no flag fires on these books, so the error paths are
   checked only by reading.

## Files

| file | what |
|---|---|
| `run.sh` | the commands (JSON on the last line). `loop-run` and `gpu-run` are shell plus the Rust binary only (no Python at run time); the other commands go to `rb.py` |
| `prep/` | the native data layer (task P2's Rust crate, copied from the toolkit's `pilot/rust/prep`, plus a `dv01` mode): `run.sh data-prep MODEL OUT` |
| `rb.py` | the build and check commands: generator, cargo, ptxas, checkers, precision tests (Python at build and check time only) |
| `find_double_set_rust.py`, `results-cloud/double_search_dv01.json` | stage 2's search for DV01's double set (historical: double sets are now published centrally; the mixed build uses only the schedule's `precision.double`) |
| `setup.sh` | the tool chain: pinned rustup 1.28.2 (sha256), Rust 1.97.0, `nightly-2026-11-20` + nvptx64; `--ptxas` adds the `nvidia-cuda-nvcc` 13.0.88 wheel in `.venv` |
| `gen.py` | schedule → `model.rs` |
| `rt/` | built-ins (`no_std`) |
| `host/` | CPU loop form; GPU driver on the CPU (`emu`); cudarc host (`gpu`) |
| `kernel/` | the PTX kernel crate |
| `cloud_runs.sh`, `results-cloud/` | the cloud runs behind this report |

## Run time without Python

`loop-run` and `gpu-run` run only shell and the Rust binary:
- `run.sh` handles them in bash. It reads `build/MODEL/PREC/run.env` (the inputs folder and the tool chain line,
  written by the build), runs `rbk`, and wraps its JSON with `platform`, `command`, `model`, `ok`, `error` and
  `toolchain`.
- **Checked** with `env -i PATH=<a folder holding only bash, sh, grep, tail, sed, mktemp, rm, dirname, printf, cat,
  head>`, where `command -v python3` finds nothing:
  - `loop-run dv01 twins1050 4 f64` returns `ok: true`;
  - `gpu-run dv01 shipped f64` returns `ok: false` with the driver message "Unable to dynamically load the cuda
    shared library", as expected without a GPU.
- **Python remains only at build and check time**, as the owner's rule allows:
  - `gen.py`, the generator, in `loop-build`/`gpu-build`;
  - `rb.py`, which drives the builds and the checks;
  - the pilot's checkers and `precision_check.py` in `gpu-check-cpu`.

## Native data layer (`./run.sh data-prep MODEL OUT`)

The owner's addition: "Connect native data layers, leave ESG generation out."

**What it is.** `prep/` is the task-P2 Rust data layer, copied unchanged from the toolkit's `pilot/rust/prep`, plus a
`dv01` mode.
- It reads lifelib's model folder and its CSVs: `lifelib/libraries/uslib/products/<product>/<MODEL>/`, identical to
  `pilot-package/models/`. `PILOT_MODEL_DIR` overrides it.
- It writes `OUT/data.json` and `OUT/data/*.bin`, in the layout of the old prepared folders.
- `run.sh data-prep` is shell plus that binary. The binary is built by cargo on first use, and `setup.sh` fetches
  its one crate (serde_json 1.0.145).

**What reads it.**
- `loop-build`/`gpu-build` run `data-prep` once into `build/data/MODEL/` and write that folder into `run.env`.
- `loop-run`, `gpu-run` and the CPU runs of the kernels (`gpu-check-cpu`) then read it.
- The old `round2/*-inputs` folders are used only for the references and by the checkers.

**No Python.** `data-prep` for all four models runs under `env -i PATH=<bash and coreutils only>` with no `python3`.
The binary is built beforehand; compiling needs a C linker on any machine.

**Equal to the old data.** Comparing every input field each schedule names (name, dtype, shape, values):

| model | fields the schedule names | produced by the data layer | equal (max abs difference) |
|---|---|---|---|
| MYGA | 56 | 56 | 56 (0.0) |
| ULSG | 43 | 43 | 43 (0.0) |
| VA | 70 | 70 | 70 (0.0) |
| DV01 (both levels) | 32 | 25, from MYGA's data layer | 25 (0.0) |

**DV01: what stays shipped.** DV01's model points and tables are MYGA's, so `data-prep dv01` runs the MYGA data
layer. It copies from the shipped `round2/pilot-inputs/dv01` exactly the fields the data layer does not produce:
- `esg_P`: the ESG prices, `esg_P.bin`, float64 [41, 601];
- `shock_key_months`: the key-rate months, int64 [12].

No ESG scenario is generated. The other five DV01 input fields are not files in this back end:
- the item parameters `valuation_month` and `shock`;
- the imports `imp_av_pp_open`, `imp_credit_rate_open` and `imp_pols_if_open`.

These are state of the valuation item, set per item by `set_item()`.

**Prepare time** (cloud, warm file cache, `prepare_s` of `data-prep`, whole command): MYGA 0.006 s, ULSG 0.005 s, VA
0.010 s, DV01 0.006 s. The data layer's own time is 1.4–7 ms. The first run after the build reads cold files: MYGA
0.29 s.

**Checks rerun on the native data** (`cloud_runs.sh`, all four models × three precisions; files in `results-cloud/`):
- **f64:** every checker PASSES (loop at 1 and 4 workers; the GPU form run on the CPU), with the same bit-equal
  counts as on the old folders. Examples: MYGA shipped 110,880 of 110,880 bit-equal; VA GPU-on-CPU 309,718 of
  338,100; DV01 liability_pv and dv01 bit-equal in the loop.
- **Precision tests:** unchanged for MYGA, ULSG and VA (ULSG f32 fails (iii) at 4.82e-3, as expected).
- **DV01 mixed** now FAILS. It is built with the schedule's published set, which is empty in the current 1 bp
  schedule, so it equals f32. The 25 bp schedule with its published set is awaited.

## Precision with the published double sets (lifelib b1cb9702)

The sets are published in the schedules and are not searched here.

| model | published `precision.double` |
|---|---|
| MYGA | `credit_rate`, `credit_rate_mth` |
| ULSG | `sg_rate_mth` |
| VA | none |
| dv01_25bp, both levels | `mkt_price`, `mkt_base_price`, `pv_acc`, `credit_rate`, `credit_rate_mth`, `av_pp`, `pols_if_at_BEF_NB`, `claim_pp_LAPSE`, `claims_LAPSE` |

**How it was run.** Everything was regenerated from the schedules and rebuilt. The updated `precision_check.py`
(with the owner's key-rate rule for DV01) compares f32 and mixed against our own f64, on the shipped and timing (or
twins1050) books, for the loop form and for the GPU form run on the CPU.
- Every test's worst value and its ratio to the limit are in `results-cloud/precision-summary-published-sets.txt`,
  made by `precision_summary.py`.
- **The loop form and the GPU form give identical worst values in every test.**

**The worst ratio to the limit, per model and variant:**

| model | variant | result | worst test (value, ratio to limit) |
|---|---|---|---|
| MYGA | f32 | PASS | (ii) cash-flow sums 9.43e-6 (`claims_maturity`), **0.94** |
| MYGA | mixed | PASS | (ii) 3.02e-6 (`claims_death`), **0.30**; (i) 0.13, (iii) 0.02, (iv) 0 differ |
| ULSG | f32 | FAIL | (iii) state per policy 4.82e-3 (`sg_pp`, policy 2, month 731), **4.82** |
| ULSG | mixed | PASS | (ii) 3.50e-6 (`claims_lapse`), **0.35**; (iii) 0.13, (i) 0.12 |
| VA | f32 = mixed | PASS | (ii) 3.95e-6 (`net_cf`), **0.40**; (i) 0.14, (iii) 0.02 |
| dv01_25bp | f32 | FAIL | shipped: (c) per-policy key-rate dv01 7.75e-2, **77.5**; (d) cs01 1.26e-2, 12.6; liability_pv per policy 3.25e-5, 3.25. twins1050: (d) cs01 3.53e-2, **35.3**; liability_pv per policy 3.25; book totals 2.48 |
| dv01_25bp | mixed | PASS | shipped: (c) 3.18e-4, **0.32**; liability_pv per policy 0.11; others ≤ 0.01. twins1050: worst 0.11 |

**Against the reference interpreter's mixed** (worst ratio 0.30 for dv01_25bp, MYGA and ULSG; VA f32 0.44):
- MYGA mixed 0.30, the same;
- ULSG mixed 0.35, against 0.30;
- VA 0.40, against 0.44;
- dv01_25bp mixed 0.32 on shipped, against 0.30.

The small differences come from `powf` (glibc and the libm crate against NumPy's float32 power), as explained in the
stage-1 precision section.

**Loop times, cloud, best of 5** (MYGA: timing book of 11,200; dv01_25bp: twins1050, 1,050 policies × 39 items):

| model | precision | 1 worker s | 4 workers s |
|---|---|---|---|
| MYGA | f64 | 0.843 | 0.216 |
| MYGA | f32 | 0.619 | 0.163 |
| MYGA | mixed | 0.703 | 0.197 |
| dv01_25bp | f64 | 4.149 | 1.205 |
| dv01_25bp | f32 | 3.189 | 0.846 |
| dv01_25bp | mixed | 4.149 | 1.090 |

- One best-of-3 run (`cloud_runs.sh`) gave MYGA f32 at 1.06 s on 1 worker. A rerun with 5 repetitions gave 0.62 s,
  so that figure was noise on the shared cloud machine.
- **Mixed costs on the CPU:** 1.14× f32 for MYGA, and 1.30× (1 worker) to 1.29× (4 workers) f32 for dv01_25bp, which
  is about f64's time.

## After the precision study (lifelib 8bd26eb2 + a01b7a08): stable forms, one-route CS01, f64 and f32 only

**What changed in this back end:**
1. **Regenerated from the new schedules,** whose trees hold the converter's stable forms (BACKEND-SPEC 6b).
   - New node kinds `expm1` and `log1p` (field `x`).
   - CPU: glibc `expm1`/`log1p`/`expm1f`/`log1pf`.
   - GPU: the libm crate's fdlibm ports (`s_expm1f`, `s_log1pf`, and the double ones), inlined into the PTX, float32
     only in f32.
   - Native result on a domain error, no flag.
   - Within 1 ulp of glibc on 2,000,000 arguments: `results-cloud/expm1_log1p.txt`.
2. **DV01 report, CS01 by one route:** cs01[m][k] = Σⱼ cf[m][j] · (P_k − P_base). Prices are in the build's
   precision; the difference and the sum are in binary64. This applies to the CPU loop and to both GPU reports.
3. **Scored DV01 = `dv01` (1 bp)**, with `reference/dv01_expected/check_outputs.py` (rel 1e-7). `dv01_25bp` still
   runs.
4. **Variants f64 and f32.** `mixed` builds the f32 code. `results-cloud/*-mixed-*` are from the earlier
   published-set run (b1cb9702).
5. **f32 kernel without float64 in the month loop** (BACKEND-TASK section 3, rules 3 and 7; spec 2a). These are the
   defaults; `RB_RED_F64=1` and `RB_ROUND_F64=1` restore the old behaviour, for comparison only.
   - Quantity values leave `step()` as float32. The warp shuffle tree and the four warp-order adds are float32, with
     one float64 conversion per block, quantity and month.
   - Partials, the reduce kernel and the totals stay float64. The same holds for DV01's liability_pv and net_cf
     block sums.
   - `round(x, n)` and `round(x)` compute in the build's precision.

**Float64 instructions in the f32 kernels' PTX**, inside / outside the month loop (`tests/ptx_f64_count.py`;
`results-cloud/f32_kernel_f64_counts_before_after.txt`):

| model | kernel | before | after |
|---|---|---|---|
| MYGA | rb_main | 25 / 0 (cvt 16, add 9) | **2** / 0 (the partial's conversion; the shipped book's per-policy output) |
| ULSG | rb_main | 70 / 0 (incl. mul 20, div 2 from binary64 round) | **2** / 0 |
| VA | rb_main | 29 / 0 | **2** / 0 |
| DV01 | rb_item | 12 / 14 | **1** / 5 (inside: the net_cf partial; outside: 3 imports in, 2 liability_pv out) |
| DV01 | rb_top | 3 / 0 (imports captured at the three close months) | 3 / 0 |
| all | rb_reduce, rb_reduce_dv | float64 by rule; their loop runs over blocks, not months | same |

**Results (before the alignment round):**
- **f64 checkers:** all PASS (loop at 1 and 4 workers; GPU form run on the CPU).
  - myga shipped 110,880 within (55,375 bit-equal); ulsg 102,195; va 338,100.
  - dv01 shipped: dv01 max rel 6.1e-12. twins1050: dv01 2.8e-8, cs01 9.6e-9 (copy's limit 1e-7).
  - dv01_25bp: PASS.
  - `dv01_device.bin` and `cs01_device.bin` are written.
- **f32 precision** (`results-cloud/precision-summary-stable-forms.txt`): MYGA 0.13 (interpreter 0.127); ULSG 0.13
  (0.129); VA 0.29 (0.291); dv01 total DV01 at time 0 0.37 shipped / 0.41 twins1050 (0.368); dv01_25bp 0.02.
- **Loop times,** best of 5, 1 / 4 workers, f64 then f32 (`results-cloud/loop_times_f64_f32.txt`):
  - MYGA 0.574 / 0.147 s, then 0.609 / 0.154 s;
  - ULSG 0.408 / 0.106, then 0.466 / 0.123;
  - VA 0.788 / 0.208, then 0.799 / 0.199;
  - dv01 twins1050 2.850 / 0.772, then 2.860 / 0.743.
  - The stable forms made f64 faster: MYGA 0.84 → 0.57 s, dv01 4.15 → 2.85 s on 1 worker.
  - On the CPU, f32 is not faster than f64 (scalar loop; glibc's float maths cost about the same).

## Alignment round before the laptop benchmark (frozen list; spec unchanged, lifelib a01b7a0)

| item | done | how |
|---|---|---|
| (a) R1, as first given (host instruction set, contraction off) | yes, then replaced | `-C target-cpu=native` kept. The contraction-off part was reversed by the owner's decision; see "Settings used for the benchmark" |
| (b) R2: contraction ON in the GPU kernels, no fast-math | yes | see below |
| (c) R4: GPU timing fields | yes | see below |
| (d) R5: DV01 on the GPU | yes | book materialised on the device, one row per policy (already so). Chunks of C, a multiple of 128: a timed first chunk of 1,024 scaled to about 0.25 s per launch, clamped to [128, 65,536] (was 8,192 and [1,024, 262,144]). Books of at most 1,024 (shipped) run in one chunk. `chunk` and `launches` are reported |
| (e) REPORT.md for the precision round | yes | the section "After the precision study" above. An earlier edit had dropped the "Stage 2" heading, so it never landed; restored here |

**(b) How contraction is turned on.** LLVM's NVPTX back end fuses `a*b+c` only for instructions marked
contractable.
- **rustc marks none.** Unmarked arithmetic is emitted as `.rn`, which ptxas never fuses. So `-nvptx-fma-level=2`
  (now set) and `-fp-contract=fast` alone change nothing (measured: 0 `fma` in the PTX).
- **The generator emits the contraction.** Every add or subtract whose operand is a multiply in the schedule tree
  becomes `cfma(x, y, c)`.
  - In the kernel crate, `cfma` is Rust's `mul_add_relaxed`: LLVM `fmuladd`, "fuse when profitable", which NVPTX
    emits as `fma.rn`. MYGA has 18 `fma` in each of f64 and f32.
  - In the CPU run of the kernel, `cfma` is `mul_add` (one rounding), which reproduces the device's fused result.
  - In the CPU loop form, `cfma` is the unfused `x * y + c` (R1).
- **Limit:** a multiply reached through a local variable (`let p = a * b; return p + c`) is not fused. nvcc working on
  SSA would fuse those too, so our kernels fuse fewer pairs than a device compiler's default.

**(c) R4 timing fields of `gpu-run`** (MYGA, ULSG, VA, DV01):
- **`best_s`:** kernel execution only, over all chunks including the reduce kernel(s), with the stream synchronised
  before the clock stops. The totals are zeroed before the clock starts.
- **`compile_s`:** `kernel_build_s` (the rustc nvptx build of the generated kernel source into PTX, measured by
  `gpu-build`, stored beside the PTX) plus `jit_load_s` (the driver's JIT of the PTX, module load, function lookup).
  No launch.
- **`launches`:** launches in one timed pass. That is 2 per chunk (main + reduce), or 3 for DV01 (rb_top, rb_item,
  rb_reduce_dv).
- **`peak_device_mb`:** the drop in the device's free memory (`cuMemGetInfo`) from just after context creation to
  just after all allocations. `allocated_mb` is the sum of our own allocations.
- **`transfer_s`:** h2d_s + d2h_s.
- **`report_s`:** DV01's host report (projection end, index-order and device-order reports). Null for the
  single-level models, which have no host report.

**Gate** (cloud, no GPU):
- **f64 checker on the shipped book:** loop form PASS for myga, ulsg, va and dv01.
- **The GPU form run on the CPU** (`gpu-check-cpu`, now with fused multiply-adds): f64 checkers PASS for all four.
- **f32 precision test, GPU form with contraction:**
  - MYGA 0.13; ULSG 0.13; VA 0.30 (cash-flow sums 2.95e-6);
  - dv01 total DV01 at time 0: 0.384 (shipped), 0.405 (twins1050); total CS01 0.011 / 0.005.
- The MYGA timing book (f64, loop) passes its checker after the change.

**MYGA timing book (loop form), best of 5, 1 / 4 workers:**

| build | f64 | f32 |
|---|---|---|
| before: x86-64 baseline | 0.711 / 0.179 s | 0.692 / 0.221 s |
| after: target-cpu=native | 0.542 / 0.183 s | 0.623 / 0.185 s |

This is a shared cloud machine: the baseline build measured 0.574 / 0.147 s in f64 a few hours earlier. So the
4-worker figures are within noise, and the 1-worker f64 gain is the clearer signal.

**Ideas not done (frozen list):**
- fusing through local variables, to match nvcc's contraction coverage;
- kernel state in registers rather than local memory (stage-1 open point 3).

## Settings used for the benchmark (owner's decision: each platform at its optimal settings)

**CPU loop form** (`rb.py` `HOST_RUSTFLAGS`, `host/Cargo.toml` `[profile.release]`), plus the speed round's
generator and driver changes (rows marked *speed round*; details in the next section).

| setting | why |
|---|---|
| Rust 1.97.0 stable, `cargo build --release` | the tool chain's release build |
| `opt-level = 3` | the highest standard optimisation level |
| `lto = "fat"`, `codegen-units = 1` | whole-program link-time optimisation, the normal Cargo option for maximum speed |
| `-C target-cpu=native` | the host's instruction set (AVX2/AVX-512, FMA where the CPU has it) |
| `-C llvm-args=-fp-contract=fast` | floating-point contraction ON: LLVM may fuse a*b+c into one FMA. It reorders and simplifies nothing, so expm1/log1p and every other expression are evaluated as written. rustc has no other switch for it |
| no fast-math | not allowed; Rust's default |
| PGO: an option, **off** (`RB_PGO=1` turns it on) | measured once (owner's correction: allowed for the candidates). An instrumented build (`-C profile-generate`), a training run of the CPU loop on the shipped book only (1 worker, one pass), `llvm-profdata merge` (rustup component llvm-tools), then the optimised build (`-C profile-use`). f64, 1 worker, best of 5: MYGA timing book 0.677 s without, 0.729 s with (slower); DV01 twins1050 3.012 s without, 2.987 s with (0.8% faster). Below the 5% bar, so off. loop-build time: MYGA 8.1 s without, 35.9 s with PGO (training 0.007 s); DV01 8.2 s and 38.8 s (training 0.11 s). `loop-build` reports `pgo`, `pgo_train_s` and `wall_s` |
| `panic = "unwind"` | kept, so that a failure prints JSON rather than aborting. *Speed round:* `panic = "abort"` measured 2 to 12% slower on all four models |
| *speed round:* guard-free `step_full` | the generator also writes `step_full`, the same cells in the same order without the per-cell month-range test. The driver runs it for the months where every cell is in range (t0s + DMAX <= t0 < L); the months before and after run the guarded `step`. CPU loop, DV01 top level and item level |
| *speed round:* `#[inline(always)]` on the generated bodies on the CPU | constants, cells, pure and keyed functions; the kernel (nvptx) keeps `#[inline]` (`RB_INLINE=hint` restores the hint on the CPU) |
| *speed round:* totals-only month loop for the timing run | when no per-policy output is written, the full months add to the totals only, with an unchecked index (in range by construction); totals bit-identical |
| W workers: OS threads, task counter; task = ceil(N / 64W) policies, clamped to [1, 4096] | *speed round:* was ceil(N / 8W) in [64, 4096]: DV01 twins1050 had 17 tasks of 64 for 4 workers |
| `RB_HOST_RUSTFLAGS` | optional override of the CPU flags, for profiling only (valgrind needs `-C target-cpu=x86-64-v3`) |

**GPU kernels** (`rb.py` `PTX_RUSTFLAGS`, `kernel/Cargo.toml`):

| setting | why |
|---|---|
| Rust `nightly-2026-11-20`, `--target nvptx64-nvidia-cuda -Z build-std=core`, `opt-level = 3`, `lto = "fat"`, `codegen-units = 1`, `panic = "abort"` | the only Rust route to PTX (unstable features: gpu-kernel ABI, inline PTX) |
| `-C target-cpu=sm_86` | the owner's RTX 3070 |
| contraction ON (rule R2): `-C llvm-args=-nvptx-fma-level=2`, plus the generator's `mul_add_relaxed` (LLVM fmuladd) at each multiply feeding an add or subtract | NVPTX fuses only contractable instructions and rustc marks none; this is the device compilers' default behaviour |
| no fast-math; maths from **libdevice** (`__nv_pow`, `__nv_expm1`, `__nv_log1p`; `__nv_powf`, `__nv_expm1f`, `__nv_log1pf` in f32), after the same CPython special cases of `**` | the coordinator's decision after the speed round (libdevice is the device maths of five of the seven platforms). The bitcode `libdevice.10.bc` comes from the `nvidia-nvvm` 13.5.79 wheel (no CUDA Toolkit; `setup.sh`, sha256 checked) and is linked with `-C link-arg=...` through the nightly's llvm-bitcode-linker. **Switch:** `RB_GPU_MATHS=libm` builds the earlier route, the libm crate's fdlibm ports (kernel feature `libm_maths`). `gpu-routes`, `gpu-build` and `gpu-run` report `maths` |
| driver JIT of the PTX at load (no CUDA Toolkit) | part of compile_s |

**Effect, MYGA timing book, f64 loop, best of 5, 1 / 4 workers:**
- before: native, contraction off, no LTO: 0.635 / 0.172 s;
- after: these settings: 0.687 / 0.187 s;
- earlier the same day, x86-64 baseline: 0.711 / 0.179 s and 0.574 / 0.147 s.

On this shared 4-vCPU cloud machine the differences are inside the run-to-run noise: no measurable gain or loss. The
laptop will tell.

**Gate with these settings:**
- f64 checkers PASS: loop form, shipped and timing/twins1050, all four models; the GPU form run on the CPU, all four.
- f32 precision test, loop form: MYGA 0.13, ULSG 0.13, VA 0.30, dv01 total DV01 0.372 (shipped) / 0.402
  (twins1050), total CS01 0.011 / 0.005.
- The CPU run of the GPU kernel is now compiled with contraction too. It may fuse pairs the device does not fuse
  (the device fuses only the generator's marked pairs), so it matches the device to rounding rather than bit for
  bit. The f64 checkers still pass.
## Speed round (owner's decision, lifelib e4f91ce6): execution made as fast as the platform allows

The model, the arithmetic, the caching extent and the outputs are unchanged. Only the loop structure, inlining and
scheduling changed. Method: profile first (callgrind on MYGA and VA, and DV01 on the shipped book), then A/B per
change on the timing book (twins1050 for DV01), interleaved runs, best of 5. A change was kept if it gained at least
3% on some model and lost on none. After each kept change: quick gate (f64 checkers on shipped at 1 and 4 workers,
f32 precision test on shipped), commit and push.

**Profile.** The month code is flat: about one instruction per source line per policy-month, spread over hundreds
of cells. The visible overheads were the per-cell month-range tests, call boundaries of the pure and keyed functions,
and the driver's per-month output checks. The maths calls take about 12% of VA and MYGA. In DV01 they take about
45%: glibc pow alone is about 31%, then log1p and expm1.

**Before and after, f64 loop, timing book (twins1050 for DV01), seconds:**
- before: the commit before the round (PGO option);
- after: HEAD;
- interleaved: two runs of 3 and 5 rounds, each round best of 5, best over all rounds per side.

| model | 1 worker before | 1 worker after | change | 4 workers before | 4 workers after | change |
|---|---|---|---|---|---|---|
| MYGA | 0.557 | 0.484 | -13.0% | 0.157 | 0.145 | -7.6% |
| ULSG | 0.411 | 0.352 | -14.2% | 0.114 | 0.092 | -19.4% |
| VA | 0.761 | 0.572 | -24.9% | 0.210 | 0.166 | -21.1% |
| DV01 | 2.948 | 2.767 | -6.1% | 0.780 | 0.758 | -2.8% |

This shared cloud host drifts by up to about 10% between minutes, so single A/B readings vary. The 3-round run alone
read VA -36% and DV01 4 workers -8.8%. The gains measured for each change on its own (below) were each confirmed
with extra rounds whenever a first reading was mixed.

**Changes kept** (A/B against the previous state; 1 worker unless stated):

| # | change | gain |
|---|---|---|
| 1 | guard-free `step_full` for full months (CPU loop, DV01 top and item loops) | MYGA -20.3%, ULSG -7.0%, VA -15.0%, DV01 -6.2% |
| 2 | `#[inline(always)]` on the generated bodies, CPU only | MYGA -1.3%, ULSG -6.5%, VA -25.3%, DV01 -6.6% (4 rounds; a 2-round reading of +9% was noise) |
| 3 | worker task ceil(N/64W) in [1, 4096] | 4 workers: MYGA +0.5% (noise), ULSG -13.4%, VA -10.0%, DV01 -6.0%; 1 worker unchanged |
| 4 | totals-only full-month loop for the timing run | MYGA -7.2%, ULSG -5.8%, VA -11.7%; 4 workers MYGA -4.6%, ULSG -7.2%, VA -2.4%; DV01 not affected |

**Tried and dropped:**
- `panic = "abort"`: +4.9%, +1.8%, +5.8%, +12.5% (slower on all four).
- DV01 three separate month loops instead of a per-month branch between `step` and `step_full`: -0.1%.
- The libm crate's pow (the GPU's fdlibm port) in place of glibc's on the CPU: +64% MYGA, +48% DV01.
- PGO, from the earlier round: below 5%.

**Not done on the CPU** (no measurable route in the budget):
- vectorising across policies: a new state layout and branch-free cells; the largest remaining lever;
- a faster pow within the accuracy rule for DV01 (glibc's is already the fast modern one);
- 32-bit division for the Python floor division and modulo.

**GPU: no change made** (no GPU here; none of the candidates is clearly faster without measuring). Candidates for
after the laptop run:
1. **libdevice maths in place of the libm crate** (assessment capped at 30 minutes).
   - Feasibility: done. `extern "C" { fn __nv_pow(..) }` plus `-C link-arg=<libdevice.10.bc>` (from the
     `nvidia-cuda-nvcc` wheel that `setup.sh --ptxas` installs) links through the nightly's llvm-bitcode-linker.
     ptxas accepts the PTX for sm_86: 30 registers against 31 for the libm crate's pow, no spills.
   - Expected gain: large in DV01 (pow is about 31% on the CPU, and the fdlibm port is 1.5 to 1.6 times slower than
     glibc's there).
   - Before adopting: check `__nv_pow`, `__nv_expm1` and `__nv_log1p` (and the f32 forms) against spec 2a's
     accuracy rule, and that the setup gains a libdevice source with no CUDA Toolkit.
2. **Guard-free `step_full` in the kernels.** It applies directly, but the threads of a warp reach their policy's
   first and last full month at different times, so the gain under divergence needs measuring.
3. **Forced inlining on nvptx.** It may raise register pressure. Measure registers and occupancy with ptxas first.
4. **Kernel state in registers / fusing through locals.** Today each thread keeps one `St` struct; the rings, indexed by
   month, need local memory, and how many scalar cells LLVM promotes to registers was not checked here. Moving rings of depth 2 into rotating
   scalars would keep them in registers; it is a generator change to measure on the device.

**Shared-ideas bulletins 1 and 2 (coordinator), tried within the extra 30 minutes:**

| lead | result for rust |
|---|---|
| B1-1: month-contiguous table layout | tried. The CPU forms stored the shared tables in C order (VA `return_array` [18,10,1142] had a month stride of 180 doubles), the kernel kept the file order. Two runs disagreed: VA -5.4% / +6.5%, MYGA +2% / +19%, ULSG +2.8%, DV01 +4.9%. Not a clear gain, so not kept. VA's tables (about 1.6 MB) fit in this host's 8 MB L2 |
| B2-1: force-inline the built-ins as well | tried. `#[inline(always)]` on the `rt` built-ins (pow wrapper, floor division, rounding) on the CPU: MYGA +12.2%, ULSG +11.8%, VA -0.7%, DV01 -0.3%. Dropped. The generated bodies were already forced (kept change 2) |
| B1-2: unchecked reads | already covered. Rings are masked, data reads are raw pointers, and `ix` is the spec's INDEX check |
| B1-3, B1-5: host instruction set, LTO | already in place (native, fat LTO, one codegen unit) |
| B2-3: no errno path in maths calls | not applicable. Rust's `powf`, `exp_m1` and `ln_1p` lower to LLVM calls with no errno handling. glibc's own `pow` entry point is about 5% of DV01's instructions, and it can only be bypassed by another pow |
| B1-7: threads outside the timer | not done: scoped threads start in microseconds against runs of 0.1 s or more |
| B1-8: DV01 task size | the opposite measured better here: ceil(N/64W) in [1, 4096] (kept change 3) |
| B1-9: one worker per physical core | candidate for the laptop: this host has 1 thread per core, so it cannot be tested here |
| B1-10: GPU resets outside the clock | already so. Totals, cash flows and error words are zeroed with a synchronize before the timer, in both GPU paths |

**Transferable ideas** (kept here; what another platform needs to copy them):
1. **Guard-free month step for the full months** (-6 to -20%, 1 worker). Generate a second month function without the
   per-cell month-range tests. Call it for the months t0s + DMAX <= t0 < L, where every cell (delay <= DMAX) is in
   range. The months before and after keep the guarded step, in month order. No arithmetic changes. It applies to
   any platform whose generated cells test their month range every month.
2. **Forced inlining of the generated bodies into the month function** (VA -25%, ULSG -7%, DV01 -7%). The same
   finding as C/C++. Copy it by marking every generated constant, cell, pure and keyed function always-inline on the
   CPU target. Forcing the built-ins too lost 12% here: try them separately.
3. **Small dynamic tasks for the workers** (4 workers: ULSG -13%, VA -10%, DV01 -6%). An atomic counter with
   ceil(N/64W) policies per task, minimum 1. Policies differ in length, so the tail imbalance is what costs; the
   per-task overhead is one atomic add.
4. **Totals-only path for the timing run** (-6 to -12%). When no per-policy outputs are written, a separate
   full-month loop adds the outputs to the totals with no per-output range or output-pointer checks. The totals are
   bit-identical.

**GPU maths through libdevice (after the round, coordinator's request).** Now the default device route; the libm
crate's ports stay as the switch `RB_GPU_MATHS=libm`, so the laptop can run the old route as a labelled extra.
- **Build:** ptxas (sm_86) accepts every kernel with no spills. Registers, libdevice:
  - f64: MYGA 100, ULSG 104, VA 114;
  - f32: 80, 80, 106;
  - DV01: rb_top 64 (f64) and 56 (f32).
- **The f32 kernels still do no float64 work in the month loop** (`tests/ptx_f64_count.py`): only the two output
  conversions per month (three for DV01's rb_top) and the f64 block reductions, as before.
- **Gate** (`gpu-check-cpu`, all four models, f64 and f32): PASS.
  - The CPU run of the kernel cannot call libdevice, so it still uses the libm crate's maths. The gate therefore
    checks the kernels' logic.
  - On the device the maths are libdevice's: the results differ from that CPU run by the functions' last-bit
    differences only.
- **Accuracy, off the device** (`tests/libdevice_acc/run.sh`, `results-cloud/libdevice_accuracy.txt`):
  - Method: the six functions are taken from libdevice.10.bc, retargeted to x86-64 with LLVM 18, and the NVVM
    intrinsics replaced by exact C stand-ins.
  - Caveat: two approximate-reciprocal seeds (`rcp.approx.ftz.f64`, and one `rcp.approx.ftz.f32` in powf) became
    exact reciprocals, so the device may differ from this run in the last bits. Only the laptop can confirm the
    device's own bits.
  - Measured: ulp error against mpmath (200 bits), 60,000 arguments per function over three ranges (rates and
    discount factors, wide ranges, small magnitudes), results in the format's normal range:

| function | libdevice max ulp | mean | glibc max ulp | mean |
|---|---|---|---|---|
| pow | 1.24 | 0.33 | 0.50 | 0.25 |
| powf | 0.85 | 0.26 | 0.51 | 0.25 |
| expm1 | 1.12 | 0.26 | 0.81 | 0.26 |
| expm1f | 1.18 | 0.24 | 0.75 | 0.22 |
| log1p | 1.40 | 0.27 | 0.74 | 0.25 |
| log1pf | 0.85 | 0.20 | 0.74 | 0.20 |

  Spec 2a and section 6 ask for the platform's native maths, report which `pow` is used, and leave last-bit
  differences to the tolerance check; they set no ulp bound. libdevice is within about 1.5 ulp here, so it is
  inside that rule.

**Range proof for the paths without guards** (the coordinator's ruling: checks that can set an error flag stay
wherever they could fire). Neither change removes such a check; the per-cell month test sets no flag.
1. `step_full` runs only for months t0 with t0s + DMAX <= t0 < L. For a cell of delay d, its month is
   t = t0 - d. Since 0 <= d <= DMAX, t >= t0 - DMAX >= t0s, and t <= t0 < L. So the guard `t >= t0s && t < L`
   holds for every cell, and dropping it changes no value.
2. The totals-only loop runs for the same months. An output's month is tq = t0 - QDELAY[q], with
   0 <= QDELAY[q] <= DMAX, so t0s <= tq < l <= T. The index q * T + tq is therefore inside the totals (NQ * T).
3. `gen.py` asserts at build time that every cell, output and discrete delay is in [0, DMAX] (the schedule's
   `max_delay`).
4. Untouched: the INDEX check (`ix`) of every data and history lookup, the other error flags, and the masked ring
   slots.

**Bulletin 3** (30 more minutes, the two cheapest ideas, same keep rule):
1. **Kept: worker totals month-major** ([month][quantity], the order the month loop writes them), transposed to the
   outputs' quantity-major order at the end.
   - It is a permutation only, so each element's additions are unchanged. The gate outputs are bit-identical
     (shipped and timing totals, 1 and 4 workers, f64 and f32).
   - A/B, 4 rounds:
     - 1 worker: MYGA -7.3%, ULSG -2.5%, VA -9.0%;
     - 4 workers: MYGA -3.8% (6 rounds; 4 rounds read +5.4%), ULSG -4.7%, VA -8.4%.
   - DV01's totals are per item and not affected.
2. **Dropped: glibc's pow core without the errno wrapper** (`__pow_finite@GLIBC_2.15` through `dlvsym`, called
   through a function pointer; `pow` as the fallback).
   - Expected cost: the wrapper (`w_pow_template`) was about 5% of DV01's instructions.
   - Measured: MYGA +13.7%, DV01 +1.0%. The indirect call costs more than the wrapper it skips.

Not tried: the .NET split of large month functions; Mojo's index check and pow fast path.

**Owner's correction (lifelib 66aa99f7): summation order and device order are free; correctness is by tolerance.**
1. **Kept (GPU form, the default): the book is ordered by projection horizon on the device.**
   - Policies are sorted by their horizon, longest first (stable). The horizons come from `init()` on the book's
     rows, before any timer. The data is materialised in that order. Per-policy outputs, discrete outcomes, DV01's
     per-item `liability_pv` and the first-error policy are mapped back to book order.
   - Switch: `RB_GPU_SORT=0` keeps the book's order, for the laptop's labelled extra run. `gpu-run` and the CPU run
     of the kernel report `device_order` (`horizon` or `book`).
   - Why it is clear without a device: a warp runs as long as its longest policy. The CPU run of the kernel reports
     `warp_lane_use`, the months the policies need over the months their warps run (shipped books are below one
     warp, so no change there):

     | timing book | book order | horizon order |
     |---|---|---|
     | MYGA | 0.875 | 1.000 |
     | ULSG | 0.682 | 0.999 |
     | VA | 0.853 | 0.998 |

     For DV01 twins1050 (7 rows tiled), each warp of the book order held all 7 horizons; sorted, the equal
     policies share warps.
   - Gate (`gpu-check-cpu`, all four models, f64 and f32): PASS.
     - f64 checkers on shipped and timing / twins1050.
     - Device-order DV01 totals within the precision thresholds.
     - f32 precision tests.
     - The totals now differ from the book order in the last bits, within tolerance; no check requires bit-equality.
2. **Dropped (CPU loop): policies run longest horizon first** (per-worker order; outputs stay at their book index).
   - 1 worker: MYGA +3.2%, ULSG +4.5%, VA +5.8%.
   - 4 workers: MYGA +10.4%, ULSG +1.2%, VA -0.2%.
   - The dynamic small tasks already balance the tail.
3. **Not changed: the GPU block size and reduction tree.** Rust's warp sums go through global memory between
   barriers (no shared memory). Two things could help, but neither is clear without a device:
   - `.shared` scratch through inline PTX;
   - one atomic add per block instead of the reduce kernel.
   They are candidates for the laptop.

**Gate after the last change:**
- f64 checkers PASS for MYGA, ULSG, VA and DV01: shipped book, 1 and 4 workers.
- f32 precision tests PASS:
  - MYGA, ULSG and VA, shipped and timing totals: MYGA 0.13, ULSG 0.13 (state 1.29e-4), VA 0.30 (cash-flow sums
    2.95e-6);
  - DV01, shipped.
- The kernels build. Their PTX is byte-identical to the build before the round (MYGA and DV01 f64 compared), since
  forced inlining is off on nvptx and `step_full` is unused there.
- Raw A/B output: `results-cloud/speed_round_ab.txt`.

# Stage 2: DV01 (nested level)

## DV01 precision, owner's final target (lifelib 45dcb40d)

**The target.** Total DV01 and total CS01 at the first close (time 0), each the sum of that close's 12 key-rate
values, within 0.5%. Everything else is information. `dv01_25bp` publishes `precision.double = []`, so mixed is the
f32 build.

**f32 against our f64** (`precision_check.py dv01_25bp`; the loop form and the GPU form run on the CPU agree):

| book | total DV01 at time 0 | total CS01 at time 0 | result |
|---|---|---|---|
| shipped | 6.04e-5 (ratio **0.012**); GPU form 5.90e-5 (0.012) | 6.58e-4 (ratio **0.132**) | PASS |
| twins1050 | 6.63e-5 (ratio **0.013**); GPU form 6.66e-5 (0.013) | 9.16e-5 (ratio **0.018**) | PASS |

**Information lines** (f32; limits shown are the earlier ones):
- liability_pv per policy: 3.25e-5 (ratio 3.2).
- liability_pv book totals: 2.6e-6 (shipped) and 2.5e-5 (twins1050).
- Per key and per policy, f32 is loose:
  - per-policy key-rate dv01 up to 7.75e-2 (shipped; 1.45e-4 on twins1050);
  - cs01 per close and key up to 3.5e-2 (twins1050);
  - total CS01 over all closes 2.0e-3 (shipped) and 1.8e-3 (twins1050).
- **Why the totals are tight while single keys are loose.** Each key's error is a share of the close total; summed
  over 12 keys the errors largely cancel.
- **Why (c) is large on shipped but small on twins1050.** twins1050 uses only the first 7 model points (n mod 7), so
  the shipped policy that drives (c) is not in it.

**Device order.** The device-order DV01/CS01 against the index-order outputs give 0.00 on both books in f32 (and
≤ 1.7e-9 in f64).

## DV01 at 25 bp (`MODEL = dv01_25bp`; scored at the time, now optional: the scored DV01 is `dv01` at 1 bp; lifelib 1773674e)

**Build.** `schedule/dv01_25bp.json` differs from `dv01.json` only in the bump literal (0.0025), and the generated
`level.rs` carries it from the schedule. No change in the back end was needed, except that `data-prep` accepts the
model name. The check is `reference/dv01_25bp_expected/check_outputs.py`, against the interpreter's float64
references.

**f64, loop form** (`results-cloud/check-loop-dv01_25bp-*`): PASS on both books, at 1 and 4 workers.
- liability_pv, dv01 and cs01 are all **bit-equal**: 546 / 36 / 36 on shipped, 40,950 / 36 / 36 on twins1050.
- The one exception is cs01 on twins1050 at 4 workers: 0 of 36 bit-equal, max rel 1.4e-10, because the cash flows
  are summed per worker.

**f64, GPU form checked on the CPU** (`results-cloud/gpu-check-cpu-dv01_25bp-f64.json`): PASS on both books.
- shipped: liability_pv 524 of 546 bit-equal, max rel 4.4e-16; dv01 34 of 36, 1.1e-12; cs01 1.8e-12.
- twins1050: liability_pv 39,300 of 40,950 bit-equal; dv01 36 of 36 bit-equal; cs01 1.5e-10.
- PTX: rb_item 88 registers / 928 B, rb_top 56 / 608, no spills, no fma.

**Device-order totals against the precision thresholds.** dv01_device/cs01_device against the index-order outputs,
`precision_check.py dv01_25bp`: PASS on both books.
- dv01 per close and key: 2.4e-11 (shipped), 1.7e-9 (twins1050); limit 1e-3.
- cs01: 9.0e-13 and 3.0e-10.
- At 25 bp the device order moves dv01 far less than at 1 bp (5.3e-8), because the shocked-minus-base difference
  is 25 times larger. It still exceeds the f64 checker's 1e-9 on twins1050, so the checked dv01 stays the
  index-order sum.

**mixed and the precision test:** held, as the coordinator asked. The published set (11 names) and the thresholds
are provisional, and the final commit is awaited.

## Summary

- **No GPU execution was done in the cloud.**
- **Delivered:** DV01 in the loop form and the GPU form, in f64, f32 and mixed, with the same commands
  (`MODEL = dv01`, `BOOK = shipped | twins1050 | N`). Outputs: `liability_pv.bin`, `dv01.bin`, `cs01.bin`.
  - **loop form:** checked on shipped and twins1050, at 1 and 4 workers.
  - **GPU form:** the mapping of SPEC section 10, checked without a GPU (PTX for sm_86 assembled by ptxas; the two
    kernels' driver and bodies run on the CPU).
  - **double set:** found for mixed: 21 variables (below).
- **The same generator, extended:** `gen.py` writes `model.rs` (the policy level) and `level.rs` (the valuation
  level) from `schedule/dv01.json`:
  - item parameters and imports become state fields, set by a generated `set_item()`;
  - the month loop's `start` is a state field `t0s`: cells run for `t0s ≤ t < L`, ring slots are `(t − t0s)`, and
    history reads are taken relative to `t0s`;
  - Market is the level's keyed functions, as in the schedule.
  - The three single-level models give the same results as before; all their checks were re-run.

## Correctness (cloud; `check_outputs.py`)

| form | book | liability_pv (rel 1e-12) | dv01 (rel 1e-9) | cs01 (rel 1e-9) |
|---|---|---|---|---|
| loop f64, 1 and 4 workers | shipped | 546/546, all bit-equal | 36/36 bit-equal | 36 within (max rel 3.3e-10) — PASS |
| loop f64, 1 worker | twins1050 | 40,950 bit-equal | 36/36 bit-equal | max rel 6.2e-10 — PASS |
| loop f64, 4 workers | twins1050 | 40,950 bit-equal | 36/36 bit-equal | max rel 3.9e-9 — PASS |
| GPU f64, run on the CPU (GPU pow) | shipped | 546 within, 502 bit-equal, max rel 6.9e-15 | 35 of 36 bit-equal, max rel 1.2e-12 | max rel 2.9e-10 — PASS |
| GPU f64, run on the CPU | twins1050 | 40,950 within, 36,150 bit-equal | 34 of 36 bit-equal, max rel 1.4e-12 | max rel 3.7e-9 — PASS |

The loop's `cs01` at 4 workers (3.9e-9) is close to the checker's 1e-9 · |ref| + 1e-6 limit, as the reference C# loop
was. The cash flows are summed per worker, then in worker order.

**The GPU form's `dv01.bin`** follows SPEC section 10: the per-policy liability_pv is copied back and summed on the
host in index order (the "CPU dv01"). The GPU result from the device reductions (block-partial order) is written
beside it as `dv01_device.bin` and `cs01_device.bin`. Against index order, its max relative difference is
3.0e-10 on shipped and **5.3e-8 on twins1050**. That is above the checker's 1e-9: dv01 is a difference of two sums of
about 1,000 large PVs, and the order of the additions moves it by about 1 ulp of the sums. So the device-order dv01
passes the precision test's limit (1e-3), but **not** the f64 checker's 1e-9.

## GPU mapping (SPEC section 10)

Per chunk of C policies, three kernels:
- **`rb_top`:** one thread per policy runs the policy level (25 months). It writes the three imports at months 0, 12
  and 24: `cap[i][close][3]`.
- **`rb_item`:** one thread per (item, policy), item-major: block b = item · ⌈C/128⌉ + pb runs one item for 128
  consecutive policies.
  - The block steps through the months together, from its earliest start to its latest horizon.
  - Each thread writes its liability_pv to `lp[n][item]`, which stays on the device for the whole book.
  - For the base items, each month's net_cf goes through the warp tree, then the warps in order, into
    `part_cf[close][pb][t]`.
  - Each block's liability_pv sum goes into `part_lp[item][pb]`.
- **`rb_reduce_dv`:** blocks in order, into `tot_lp[item]` and `cf[close][t]`.

The report is computed on the host. `mkt_price` is the generated keyed function, and the book's projection end is
taken from the distinct rows.

ptxas, sm_86:

| precision | `rb_item` | `rb_top` |
|---|---|---|
| f64 | 88 registers, 928 B stack | 56 registers, 608 B |
| f32 | 72 registers, 592 B | 46 registers, 416 B |
| mixed | 92 registers, 720 B | 62 registers, 488 B |

There are no spills and no fma in any of them.

## Precision and the double set (`results-cloud/double_search_dv01.json`)

**Rule change after stage 2 (coordinator, 02:20):**
- Double sets are now a property of the model, published centrally in the schedule's `precision.double`.
- This back end's mixed build uses only that set, and no longer searches for one. `double_sets.json` was removed.
- The search below is kept as the record of stage 2. Its 21 names matched the C/C++ agent's independent result.
- The DV01 shock size is the literal in the schedule's `mkt_price` (`0.0001` now). The generated code takes it from
  the schedule; nothing in the host or the kernel crate fixes it.

**f32 alone fails badly.** Our loop form, against our f64:

| book | liability_pv per policy | dv01 per close and key | cs01 per close and key | dv01 per policy |
|---|---|---|---|---|
| shipped | 3.12e-5 | 6.6e-2 | 3.1e-1 | 1.0e-1 |
| twins1050 | 3.12e-5 | 1.2e-1 | 8.8e-1 | 1.0e-1 |

The book totals of liability_pv also fail on twins1050 (2.3e-5). The GPU form run on the CPU gives the same figures,
with dv01 8.9e-2 / 1.3e-1. The interpreter's f32 gave dv01 7.3e-2 and cs01 3.05e-1.

**The search** (`find_double_set_rust.py`, by `find_double_set.py`'s method, on our CPU loop; each trial is a mixed
build tested on both books):

| trial | dv01 per close (shipped / twins1050) | cs01 | result |
|---|---|---|---|
| {mkt_price} | 1.2e-1 / 1.1e-1 | 3.2e-1 / 8.8e-1 | fail |
| {mkt_price, pv_acc} | 8.0e-2 / 2.0e-1 | 4.3e-6 / 1.0e-5 | fail: the PV chain fixes cs01 only |
| + mkt_rate | 8.0e-2 / 2.0e-1 | 4.3e-6 / 1.0e-5 | fail |
| + mkt_base_price, mkt_esg, esg_P | 7.2e-2 / 1.5e-1 | same | fail |
| every floating variable of the valuation level (86) | — | — | PASS |
| pruned one at a time (86 trials, 13.6 min) | 7.8e-5 / 1.7e-4 | 1.2e-6 / 4.7e-6 | **PASS with 21** |

**The set (21):**
- the discounting: `mkt_price`, `mkt_base_price`, `pv_acc`;
- the account and its credited rate: `credit_rate`, `credit_rate_mth`, `av_pp`;
- the lapse path: `surr_value_pp`, `surr_benefit_pp`, `lapse_rate`, `lapse_rate_mth`, `pols_if_at_BEF_NB`,
  `pols_if_at_BEF_DECR`, `pols_if`, `pols_if_at_BEF_LAPSE`, `pols_lapse`, `pols_decr_LAPSE`, `claim_pp_LAPSE`,
  `claims_LAPSE`, `claims_ALL`;
- the cash flow: `withdrawals`, `net_cf`.

The set is locally minimal: dropping any one member fails. It is not proven globally smallest.

**Why each group is needed:**
- **Discounting.**
  - In `mkt_price`, `(base^(−12/tenor) + bump)^(−tenor/12)` adds a 1-basis-point bump (1e-4) to a number near 1.
    In binary32 the shock keeps about 3 significant digits (method note rule 1).
  - `pv_acc` sums about 480 discounted cash flows (rule 4).
  - These alone bring cs01 from 3e-1 to 1e-5, but dv01 stays at 8e-2.
- **The cash flows.** The shock also changes them: through `market_rate`, then the dynamic lapse rate, the policy
  counts, lapse claims and net_cf. In binary32 each of the 13 curves' projections then rounds differently, so the
  base−shock difference (about 1e-4 of the PV) carries independent errors of about 3e-5 of the PV. Every variable on
  that path, from the lapse rate to `net_cf`, must be double so that the base and shocked projections differ only by
  the shock (rule 3).
- **The account** (`av_pp`, its credited rate, the surrender value) feeds the lapse claims and the withdrawals. It
  compounds over up to 480 months (rule 2).
- `market_rate`, `mkt_rate` and `mkt_esg` themselves could be dropped. So could the top level, the imports and
  every data field.

**Result with the set (mixed):** PASS on both books, loop and GPU form alike:
- liability_pv per policy 2.15e-7;
- book totals 1.7e-7;
- dv01 per close and key 7.8e-5 / 1.7e-4;
- cs01 1.25e-6 / 4.7e-6;
- dv01 per policy 3.0e-4 / 1.2e-4.

**What mixed costs** (CPU loop, cloud, twins1050, best of 3):

| precision | 1 worker s | 4 workers s |
|---|---|---|
| f64 | 4.39 | 1.15 |
| f32 | 3.26 | 0.84 |
| mixed (21 double) | 4.45 | 1.22 |

- **On the CPU, mixed costs as much as f64.** It is 1.37× (1 worker) and 1.46× (4 workers) the time of f32. Most
  of the month loop is double, and the conversions where precisions meet cost the rest.
- **On the GPU, the same set puts most of the item kernel's arithmetic in float64.** In the mixed PTX, 2,433 of
  the f64 build's 4,069 f64 instructions remain. On the RTX 3070 (FP64 at 1/64 rate), expect mixed DV01 to run close
  to the f64 kernel, not to f32. The laptop will tell.

## Books

- **Laptop book.** Proposed: **N = 25,000** (policy n = shipped policy n mod 14; `./run.sh loop-run dv01 25000 8
  f64 OUT`). The cloud loop runs a 30,000 book at 1,003 policies/s on 4 workers (4 cores, 2.1 GHz, no SMT;
  29.9 s). So 25,000 on 8 workers should take about 12.5 s on 8 equal cores, or about 19 s on 4 cores with SMT. If
  the laptop's twins1050 rate is r policies/s on 8 workers, N = 15 · r gives 15 s.
- **Device memory per policy, with its 39 items** (f64; f32 halves the floating data):
  - book data materialised: 112 B (policy level) + 104 B (valuation level);
  - captured imports: 72 B;
  - per-policy liability_pv: 39 · 8 = 312 B, kept for the whole book;
  - **600 B per policy for the whole book**, plus per policy of a chunk about 750 B (`part_lp`, `part_cf` 3 × 600
    months and the item blocks' scratch);
  - shared tables: 202 kB (esg_P and the others), uploaded once for each level;
  - local memory per resident thread: `rb_item` 928 B (f64) / 592 B (f32).
  - So 1,000,000 policies need about 0.6 GB plus a chunk of up to 262,144 policies at about 196 MB.

## Timings (cloud CPU; build)

- **Generate:** 0.04–0.06 s.
- **Host build:** 3.7–4.0 s, dependencies compiled; first build about 15 s more.
- **Kernel build** (both levels and both kernels): 3.2 s.
- **Loop, twins1050:** see the precision costs above. Shipped: 0.05 s (f64).
