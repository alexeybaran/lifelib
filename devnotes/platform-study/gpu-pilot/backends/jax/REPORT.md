# JAX: back-end report

All numbers are measured on the cloud machine ("cloud": Intel Xeon @ 2.30 GHz, 4 logical CPUs, Linux, no GPU),
the same machine type as the pilot's C# loop timings in `results/pilot_table.md`. The laptop numbers come later
from the runner.

## Summary

- **No GPU execution was done in the cloud.** Every check, every precision and the precision test ran on JAX's CPU
  device. The GPU form is the same JAX program; on the laptop it runs on the CUDA device from the same source.
- Delivered:
  - **Generator** `gen.py`: `schedule/<model>.json` → a Python module of JAX code, one function per body (constant,
    month cell, pure function, keyed function), for `f64`, `f32` or `mixed`. Nothing but the schedule is read; no
    model knowledge, no formula parsing.
  - **One program for CPU and GPU** (`jaxrun.py`, `rt.py`): constants vectorised over a chunk of policies, then
    `lax.scan` over the months with the rings, flags and error cell in the carry, the month body traced and
    compiled **once** (not unrolled), each quantity summed over the chunk in float64 every month.
  - **All three models, all three precisions, both forms**, behind the common `run.sh` commands; `setup.sh` with
    pinned versions (CPU, CUDA 13, CUDA 12 fallback).
  - **Checks:** loop f64 passes both checkers for MYGA, ULSG and VA; the GPU program run on the CPU device passes
    them too; the precision test (f32, mixed against our own f64) gives the reference interpreter's verdicts on
    every model: MYGA and VA pass in f32 and mixed; ULSG f32 fails (iii) at 4.82e-3 exactly as the interpreter
    does, and ULSG mixed `{sg_rate_mth}` passes at 1.29e-4.
  - **Compiled for the GPU without a GPU:** every model and precision compiles for sm_86 (an RTX 3070 Laptop
    GPU described to XLA's CUDA plugin, no driver); `ptxas` assembles every kernel; at most 186 registers, no spills
    except 4 bytes in VA's f32 build.
  - **Stage 2 (DV01, nested levels):** `dv01_25bp` (scored) and `dv01` (1 bp) in f64, f32 and mixed; f64 passes
    both books' checkers; mixed with the published 11 doubles passes on twins1050 and fails one value on the
    shipped book (dv01 per policy 1.22e-3, policy 7, close 11, key 0); details in "Stage 2" below.
  - **Data layer:** `run.sh data-prep MODEL OUT` runs the stored models' `Data` formulas under a memoising
    evaluator (no modelx); every run reads the prepared data; all checkers pass on it.
  - **Not done:** any GPU execution; the exact decimal
    `round(x, n)` (by the owner's rule 1, XLA's round of x·10ⁿ is used); the block-partial reduction order (JAX's
    own sum, as the task allows for JAX).
- The three things a reader should know about JAX here:
  1. **Branch-free evaluation is the cost.** Every `if`, `select`, `and`/`or` computes both sides over all
     policies of the chunk and merges with `where`; flags are carried as masked events. That makes the month
     body of VA about 7,700 vector operations per month. On one CPU core JAX is 2.2–3.6 times slower than the
     pilot's generated C# loop on MYGA and ULSG, and 4.2–7.4 times on VA (same machine type).
  2. **Compile time is moderate, not prohibitive**, because the month body is compiled once inside `lax.scan`:
     MYGA and ULSG 4–9 s of XLA CPU compilation, VA 17–85 s (it depends on the chunk size: 17–24 s at 3,328–4,096
     policies, 31–81 s at 128). For the GPU (sm_86, compiled without a device) MYGA and ULSG take 6–9 s, VA 21–23 s.
  3. **On the GPU each month is a sequence of XLA kernels** (one per fusion of the month body) inside a device
     while loop, not one kernel per policy with the month loop inside. No single kernel should come near the display
     watchdog (each is one month's fusion over the chunk); the per-launch overheads per month are the GPU risk, so chunks must be large (up to 262,144
     policies, capped by device memory).

## Tool chain

| item | value |
|---|---|
| language and version | Python 3.13 (cloud) / the laptop's Python 3.12, JAX 0.12.1, jaxlib 0.12.1, numpy 2.3.5 |
| CPU compiler / JIT and flags | XLA CPU backend (LLVM), JIT at first call, measured apart (`compile_s`). No flag set beyond the thread control below: **XLA's defaults**. **FMA contraction: XLA's CPU backend contracts** a multiply and an add into an FMA by default, measured here: `a*b + c` with a = 1 + 2⁻²⁷, c = −(1 + 2⁻²⁶) gives 2⁻⁵⁴ (the FMA result) and not 0, in f64; the f32 analogue gives 2⁻²⁴. The owner's rule 1 accepts XLA's default, so it is left on. **No fast-math**: NaN tests (`isnan`, `x != x`, comparisons) behave as IEEE says under `jit` (measured); `pow`'s special cases rely on them |
| parallel mechanism for W workers | W XLA CPU devices (`--xla_force_host_platform_device_count=W`), each running the same chunk program on its own chunk through `jax.shard_map`; Eigen pool single-threaded (`--xla_cpu_multi_thread_eigen=false`); the process confined to W logical CPUs on distinct physical cores (see "Alignment round"). Worker totals are added in worker order. There is no shared task counter: chunks are split statically between the devices |
| GPU route | **native**: the same JAX program compiled by XLA for the CUDA device. One source for CPU and GPU is JAX's point; there is no other JAX GPU route |
| GPU compiler and FMA setting | XLA GPU (LLVM NVPTX → PTX → ptxas 13.5 from the `nvidia-cuda-nvcc` wheel). XLA's default FMA behaviour, not forbidden; LLVM's NVPTX back end contracts by default, so FMAs are expected on the GPU too (not measured: no GPU) |
| CUDA version needed | `jax[cuda13]==0.12.1`: CUDA 13.5 user-space libraries from pip wheels (cuDNN 9.29, cuBLAS 13.11, ptxas 13.5). Driver only, no CUDA Toolkit. A CUDA 13 driver (R580 or later) is needed; minor-version compatibility lets 13.5 wheels run on a 13.0 driver. If that fails on the laptop's driver, `PILOT_JAX_CUDA=cuda12 ./setup.sh` installs `jax[cuda12]==0.12.1` (CUDA 12.9 wheels), which a CUDA 13 driver also runs |
| `pow` used | XLA's `pow` (CPU: LLVM's expansion; GPU: libdevice), after CPython's `float_pow` special cases written out with `where`; float32 `pow` in the f32 build |
| how the code is produced | generator writing Python source (one function per body, SSA temporaries), then traced by JAX and compiled by XLA. Generated lines per precision: MYGA 2,403, ULSG 2,146–2,158, VA 6,612; the generator, run-time helpers and driver are 1,240 lines |

## How the schedule maps to JAX

- **Values** are scalars when uniform over the chunk (months, literals, data scalars) and arrays `[B]` over the
  chunk's policies otherwise; shapes are resolved at trace time, so month arithmetic stays scalar.
- **Bodies** become functions `(X, t, *params) -> (value, events)`. Locals and parameters are in SSA form: a `let`
  binds a fresh value; after an `if` whose two branches fall through, values that differ are merged with
  `where(c, then, else)`; a branch that returns or raises does not flow on. The body's value is merged across
  returning paths with `where(path, value, ret)`.
- **Laziness and flags.** `select`, `if`, `and`, `or`: both sides computed. Every node that can set a flag records an
  event (condition, bit, cell id) under its path mask, so an untaken branch sets no flag. A callee's events are
  merged per bit at the call site and masked by the call's path; at the cell level they are masked by the cell's
  validity (0 ≤ t < L) once per delay group. `raise` keeps its order: the first raising cell per policy is chosen by
  a select chain, flushed whenever the delay group changes, so `err_cell` is the first raising cell in evaluation
  order.
- **Calls** are memoised at trace time by (function, month, arguments): a cached pure function is traced once per
  month, and a keyed function called with the same argument in nine cells is traced once.
- **Months.** `lax.scan` over t0 = 0 .. T + DMAX − 1 (static length; a policy past its horizon is masked, never
  branched on). Delayed cells use t = t0 − delay and their own validity; quantity totals are shifted by their delay
  after the scan.
- **Rings** are carried arrays `[ring_size, B]`, written with `dynamic_update_index` at slot t & (size − 1) when the
  cell is valid; a `hist` read with a uniform month is a dynamic slice, with a per-policy month a gather.
- **Data:** the book is materialised one row per policy (row n mod P) and uploaded once; per-policy tables as
  `[rest, N]`; shared tables flat, uploaded once; indices checked as the spec says. In f32 the f64 data are rounded
  to binary32 once, on loading.
- **Integers** are int64 throughout (`jax_enable_x64` set explicitly before any array is created); floor division
  and remainder use `jnp.floor_divide` / `jnp.remainder` (Python semantics, exact for integers), guarded for zero.
- **Precision:** each floating node is emitted in the build's precision (`f64`, `f32`, or the node's `"p"` in
  `mixed`), with explicit conversions where precisions meet and literals as typed constants, so JAX never promotes
  silently. `gpu-check-cpu` counts the float64 operations left in the month body (below).
- **Reduction:** each month, each quantity summed over the chunk's policies with `jnp.sum` in float64 (XLA's own
  order, not the block-partial order of BACKEND-TASK rule 3, which JAX cannot impose); chunk totals added in chunk
  order on the device.

## Correctness (cloud, CPU device)

The model's checker (`python3 <inputs>/<check.script> shipped|timing OUT <inputs>`), f64:

| model | form | shipped book: within tolerance / bit-equal | timing book: within tolerance / bit-equal (max abs diff) |
|---|---|---|---|
| MYGA | loop, 1 worker | PASS 110,880 / 109,624 of 110,880 | PASS 7,920 / 2,958 (5.7e-4) |
| MYGA | loop, 4 workers | | PASS 7,920 / 2,960 (5.7e-4) |
| MYGA | GPU program on the CPU device | PASS 110,880 / 109,624 | PASS 7,920 / 2,960 (5.7e-4) |
| ULSG | loop, 1 worker | PASS 102,195 / 96,586 of 102,195 (max abs 5.3e-8) | PASS 11,355 / 6,200 (1.9e-3) |
| ULSG | loop, 4 workers | | PASS 11,355 / 6,199 (1.9e-3) |
| ULSG | GPU program on the CPU device | PASS 102,195 / 96,586 | PASS 11,355 / 6,198 (1.9e-3) |
| VA | loop, 1 worker | PASS 338,100 / 334,924 of 338,100 (max abs 1.5e-11) | PASS 14,700 / 3,480 (6.5e-5) |
| VA | loop, 4 workers | | PASS 14,700 / 3,478 (6.5e-5) |
| VA | GPU program on the CPU device | PASS 338,100 / 334,924 | PASS 14,700 / 3,509 (6.5e-5) |

- The timing-book differences are summation order (JAX's reduction tree over a chunk, chunks in order); the
  reference adds policy by policy. The shipped-book values that are not bit-equal come from XLA's `pow`, `exp`/`log`
  expansions and FMA contraction (XLA's default, measured to be on). ULSG's 5.3e-8 is its two `round(x, n)` of rates: XLA's
  round of x·10ⁿ instead of Python's exact decimal rounding (owner's rule 1); it stays within the checker's
  tolerance.
- **Larger books:** 1,000,000-policy MYGA f64 (loop, 2 workers): totals checked against the runner's scaled
  references (`run_platforms.Refs.totals`), PASS, max relative difference 6.0e-15, 3,236 of 7,920 bit-equal; 178 s,
  peak host memory 1.06 GB. 100,000-policy MYGA f32 through the GPU path (chunk calibration, 98 launches of 1,024):
  max relative difference to the f64 references 1.4e-4, as on the timing book.
- f32 and mixed: largest relative difference to the f64 references on the shipped book, from `gpu-check-cpu`:
  MYGA 1.4e-4 (f32 and mixed); ULSG 4.1e-2 (f32) and 1.2e-2 (mixed); VA 2.6e-2 (f32 and mixed). These are per
  value, relative to that value, so they are largest where a value is close to zero; the precision test below,
  which measures against each quantity's scale, is the acceptance criterion.
- **No error flag** is set on any book (`errors.policies` = 0 everywhere), as the spec says for these models.

## Precision test (`backends/precision/precision_check.py`, f32 and mixed against our own f64)

Both forms are the same program, so the loop form (1 worker) and the GPU program on the CPU device give the same
values; both were tested. Worst value of each test over both books:

| model | form | variant | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result | reference interpreter (PRECISION.md) |
|---|---|---|---|---|---|---|---|---|
| MYGA | loop (1 worker) | f32 | 1.40e-04 (mva_pp) | 9.43e-06 (claims_maturity) | 2.14e-05 (mva_pp) | 0 differ | PASS | PASS |
| MYGA | loop (1 worker) | mixed | 1.40e-04 (mva_pp) | 9.43e-06 (claims_maturity) | 2.14e-05 (mva_pp) | 0 differ | PASS | PASS |
| MYGA | GPU program on CPU | f32 | 1.40e-04 (mva_pp) | 9.43e-06 (claims_maturity) | 2.14e-05 (mva_pp) | 0 differ | PASS | PASS |
| MYGA | GPU program on CPU | mixed | 1.40e-04 (mva_pp) | 9.43e-06 (claims_maturity) | 2.14e-05 (mva_pp) | 0 differ | PASS | PASS |
| ULSG | loop (1 worker) | f32 | 4.96e-04 (sg_pp) | 3.48e-06 (claims_lapse) | 4.82e-03 (sg_pp) **FAIL** | 0 differ | **FAIL** | FAIL (iii) 4.82e-3 |
| ULSG | loop (1 worker) | mixed | 1.15e-04 (av_pp) | 3.48e-06 (claims_lapse) | 1.29e-04 (sg_pp) | 0 differ | PASS | PASS (iii) 1.29e-4 |
| ULSG | GPU program on CPU | f32 | 4.96e-04 (sg_pp) | 3.48e-06 (claims_lapse) | 4.82e-03 (sg_pp) **FAIL** | 0 differ | **FAIL** | FAIL (iii) 4.82e-3 |
| ULSG | GPU program on CPU | mixed | 1.15e-04 (av_pp) | 3.48e-06 (claims_lapse) | 1.29e-04 (sg_pp) | 0 differ | PASS | PASS (iii) 1.29e-4 |
| VA | loop (1 worker) | f32 | 1.35e-04 (withdrawals) | 3.95e-06 (net_cf) | 1.79e-05 (sa_pp_1) | 0 differ | PASS | PASS |
| VA | loop (1 worker) | mixed | 1.35e-04 (withdrawals) | 3.95e-06 (net_cf) | 1.79e-05 (sa_pp_1) | 0 differ | PASS | PASS |
| VA | GPU program on CPU | f32 | 1.35e-04 (withdrawals) | 3.95e-06 (net_cf) | 1.79e-05 (sa_pp_1) | 0 differ | PASS | PASS |
| VA | GPU program on CPU | mixed | 1.35e-04 (withdrawals) | 3.95e-06 (net_cf) | 1.79e-05 (sa_pp_1) | 0 differ | PASS | PASS |

**Where we differ from the reference interpreter:** every verdict is the interpreter's, including ULSG f32's
failure of (iii) at 4.82e-3 (`sg_pp`, policy 2, month 731) and its pass in mixed at 1.29e-4. Worst values differ
slightly: MYGA (ii) `claims_maturity` 9.43e-6 against the interpreter's 8.18e-6 (limit 1e-5: PRECISION.md warned
that this margin is small; it still passes), (iii) 2.14e-5 against 2.16e-5; ULSG f32 (ii) 3.48e-6 against 2.98e-6,
ULSG mixed (i) 1.15e-4 against 1.21e-4; VA's are equal to three digits. The causes are XLA's float32 `pow`, `exp` and
`log` (not the C library's `powf`), FMA contraction (XLA's default), and XLA's summation order of the
per-month totals.

## Verification without a GPU (`gpu-check-cpu`)

For each model and precision, `gpu-check-cpu` runs:
1. **the GPU program on the CPU device**: the same `Program` with the GPU chunk calibration (a first chunk of
   8,192, scaled to 0.25 s per launch, a power of two in [1,024, 262,144], capped by device memory), on the shipped
   book (per policy against `results_shipped.bin`) and on the timing book;
2. **the error flags** of both books;
3. **the float64 operations left in the month body** (from the traced program): in f32 only the conversions of
   the quantities to float64 for the totals; in mixed also the declared double set and `round_n`;
4. **the XLA GPU compilation for sm_86 without a device** (`aot_sm86.py`): JAX's CUDA plugin creates a compile-only
   device from a target description of the RTX 3070 Laptop GPU (`rtx3070_laptop.txtpb`: compute capability 8.6,
   40 SMs, 8 GiB), XLA compiles the launch exactly as `gpu-run` would, dumps the PTX, and the wheel's `ptxas`
   (13.5) assembles it for sm_86 and reports registers, stack and spills. This needs the CUDA plugin installed
   (`PILOT_JAX_AOT_PYTHON` may point to a Python that has it); it needs no driver;
5. "no GPU execution was done in the cloud".

| model | precision | GPU program on CPU, shipped book (within f64 tolerance / bit-equal / max rel diff) | float64 vector ops in the month body (of all, counted inside `where` calls too) | sm_86 compile without a device: XLA s | kernel launches per month, approx. (command buffers in the program) | PTX kernels: max registers, stack, spill stores | temporaries per policy (chunk 8,192) |
|---|---|---|---|---|---|---|---|
| MYGA | f64 | 110,880 / 109,624 of 110,880 / 3.30e-16 | 1171 of 2,734 (f64 build) | 8.2 | 27 (3) | 27: 164, 0 B, 0 B | 604 B |
| MYGA | f32 | 81,099 / 54,971 of 110,880 / 1.40e-04 | 18 of 2,750 (totals only) | 8.2 | 27 (3) | 28: 186, 0 B, 0 B | 365 B |
| MYGA | mixed | 81,099 / 54,971 of 110,880 / 1.40e-04 | 18 of 2,750 (totals only) | 9.0 | 27 (3) | 28: 186, 0 B, 0 B | 365 B |
| ULSG | f64 | 102,195 / 96,586 of 102,195 / 1.16e-12 | 1091 of 2,044 (f64 build) | 6.5 | 45 (5) | 44: 139, 0 B, 0 B | 1134 B |
| ULSG | f32 | 85,348 / 81,834 of 102,195 / 4.12e-02 | 33 of 2,060 (totals, coi_rate, sg_coi_rate) | 6.4 | 35 (4) | 41: 90, 0 B, 0 B | 621 B |
| ULSG | mixed | 85,348 / 81,834 of 102,195 / 1.24e-02 | 39 of 2,065 (totals, sg_pp_at_BEF_PREM, coi_rate, sg_coi_rate, sg_inv_income_pp) | 6.3 | 35 (4) | 40: 91, 0 B, 0 B | 624 B |
| VA | f64 | 338,100 / 334,924 of 338,100 / 7.22e-14 | 3934 of 11,696 (f64 build) | 22.9 | 113 (3) | 76: 130, 0 B, 0 B | 3788 B |
| VA | f32 | 258,238 / 225,952 of 338,100 / 2.58e-02 | 22 of 11,716 (totals only) | 23.3 | 121 (3) | 82: 96, 8 B, 4 B | 2304 B |
| VA | mixed | 258,238 / 225,952 of 338,100 / 2.58e-02 | 22 of 11,716 (totals only) | 20.9 | 121 (3) | 82: 96, 8 B, 4 B | 2304 B |

**Not verified before the laptop:** anything that needs the device: run times, the chunk the calibration picks, the
real device memory peak, whether the CUDA 13.5 wheels load on the laptop's CUDA 13 driver under WSL2, cuDNN/cuBLAS
initialisation, and the float64 bit-equal count on the GPU (the GPU's `pow`/`exp`/`log` come from libdevice, and XLA
may contract FMAs there).

## Timings (cloud CPU only, timing books; the laptop table comes from the runner)

Loop form = the JAX program on the CPU device. Best of 3 runs after one warm-up (`PILOT_REPS=3`), run one after the
other on an otherwise idle machine. "JAX / C#" divides by the pilot's C# loop timings on the same machine type
(`results/pilot_table.md`, PGO on: MYGA 0.775 / 0.221 s, ULSG 0.671 / 0.191 s, VA 1.292 / 0.422 s for 1 / 4
threads); the C# was not re-run in this session (.NET is not installed here).

| model | precision | policies | 1 worker best s | pol/s | 4 workers best s | pol/s | speed-up | JAX / C# loop, 1 thread | JAX / C# loop, 4 threads | compile s (1 w / 4 w) | trace s | peak host MB (1 w) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MYGA | f64 | 11,200 | 2.596 | 4,314 | 0.742 | 15,095 | 3.50 | 3.4 | 3.4 | 4.9 / 2.3 | 0.28 | 451 |
| MYGA | f32 | 11,200 | 1.960 | 5,715 | 0.499 | 22,461 | 3.93 | 2.5 | 2.3 | 5.2 / 2.2 | 0.29 | 447 |
| MYGA | mixed | 11,200 | 1.730 | 6,474 | 0.566 | 19,776 | 3.05 | 2.2 | 2.6 | 5.4 / 2.3 | 0.29 | 446 |
| ULSG | f64 | 9,000 | 2.382 | 3,778 | 0.671 | 13,414 | 3.55 | 3.6 | 3.5 | 4.7 / 2.3 | 0.29 | 393 |
| ULSG | f32 | 9,000 | 1.941 | 4,636 | 0.589 | 15,274 | 3.29 | 2.9 | 3.1 | 3.8 / 2.0 | 0.24 | 389 |
| ULSG | mixed | 9,000 | 1.737 | 5,182 | 0.640 | 14,073 | 2.72 | 2.6 | 3.3 | 4.7 / 1.8 | 0.37 | 390 |
| VA | f64 | 6,647 | 9.522 | 698 | 2.105 | 3,158 | 4.52 | 7.4 | 5.0 | 16.8 / 7.0 | 1.01 | 901 |
| VA | f32 | 6,647 | 5.387 | 1,234 | 1.505 | 4,417 | 3.58 | 4.2 | 3.6 | 24.2 / 7.4 | 1.47 | 884 |
| VA | mixed | 6,647 | 5.589 | 1,189 | 1.289 | 5,158 | 4.34 | 4.3 | 3.1 | 18.7 / 7.3 | 0.84 | 875 |

Build (`loop-build`: generate, trace, XLA CPU compile for a chunk of 4,096):

| model | precision | loop-build s (generate + trace + XLA CPU compile, chunk) | trace s | XLA compile s | peak host MB | XLA temp bytes per policy |
|---|---|---|---|---|---|---|
| MYGA | f64 | 7.6 (4096) | 0.51 | 7.1 | 432 | 1432 |
| MYGA | f32 | 4.2 (4096) | 0.25 | 4.0 | 431 | 940 |
| MYGA | mixed | 5.0 (4096) | 0.26 | 4.8 | 432 | 940 |
| ULSG | f64 | 4.1 (4096) | 0.24 | 3.8 | 373 | 1711 |
| ULSG | f32 | 5.7 (4096) | 0.25 | 5.4 | 371 | 1013 |
| ULSG | mixed | 4.2 (4096) | 0.28 | 3.9 | 372 | 1013 |
| VA | f64 | 18.3 (4096) | 0.89 | 17.4 | 873 | 6006 |
| VA | f32 | 20.1 (4096) | 0.98 | 19.2 | 881 | 3582 |
| VA | mixed | 20.5 (4096) | 1.04 | 19.4 | 886 | 3582 |

Run-to-run variation on this VM is about 20%: a later repeat of VA f32 on one worker took 6.71 s against the
sweep's 5.39 s. Chunk size on the CPU (VA f32, one worker): 256 policies 9.70 s, 1,024 6.50 s, 3,328 6.71 s in one
series; MYGA f32: 1.90, 2.05, 1.67 s. Between 1,024 and 4,096 the effect is within the noise, so the default
stays at up to 4,096 policies per worker (`PILOT_JAX_CPU_CHUNK`).

What the numbers say:
- **Single precision on the CPU** gains 1.2–1.5× on MYGA and ULSG and 1.8× on VA at one worker (vector width: XLA
  vectorises the elementwise loops over the policies, and a SIMD register holds twice as many floats as doubles;
  the CPU has AVX-512). Mixed costs nothing
  measurable against f32 (ULSG's double set is one constant; MYGA's and VA's are empty).
- **Workers:** 2.7–4.5× on 4 workers (4 logical CPUs).
- **Error flags** (measured by dropping them, `PILOT_JAX_NOFLAGS=1`, never used for results): MYGA f32 1.960 →
  1.889 s (4%), VA f32 5.387 → 4.255 s (21%).
- **Compile time** is paid per process (each `run.sh` call compiles again; `PILOT_JAX_CACHE=1` enables XLA's
  persistent compilation cache, off by default so that `compile_s` is honest).

## What branch-free evaluation costs, against the generated loop code

JAX has no per-policy control flow: an `if` in a cell is evaluated on both sides for every policy of the chunk and
merged with `where`; untaken branches still cost their arithmetic, gathers and flag bookkeeping. The size of that
cost is measured two ways:

| model | expression nodes evaluated per policy-month by the reference interpreter (taken branches only, leaves included) | vector operations per month in the JAX month body, f64 (top-level operations on arrays over the policies: all branches, masks, flags; after trace-time memoisation) | ratio | JAX / C# loop time, 1 thread (f64 / f32) |
|---|---|---|---|---|
| MYGA | 1,108 | 1,715 | 1.5 | 3.4 / 2.5 |
| ULSG | 815 | 1,185 | 1.5 | 3.6 / 2.9 |
| VA | 1,838 | 7,749 | 4.2 | 7.4 / 4.2 |

- The interpreter count is from a scratch subclass of `reference/interp.py` counting expression evaluations in the
  month loop of the shipped book; it is an indication, not an exact operation count (it includes leaves; JAX's
  includes masks).
- MYGA and ULSG do about 1.5 times the interpreter's work; VA 4.2 times. VA is the expensive case because of its loops over the nine subaccount positions: a policy with two funds runs two
  positions in C#, all nine in JAX, each with its keyed-function calls (allocation, fund expense, returns) and their
  index checks.
- What was done to keep the month body small, measured on VA's body (vector operations per month): first version
  16,779; flags merged per bit before masking 15,406; merged per delay group, one `where` per single-assignment
  local 11,748; `raise` by a select chain 9,962; SSA locals with merges only at joins 7,749. VA's timing book went
  from 24.1 s to 9.5 s (f64, one worker) through these changes.
- The C# loop timings are from the pilot on the same machine type, not re-run here; the reference interpreter is not
  a fair speed comparison (it is a tree-walking Python interpreter) and is used only for the operation counts above.

## Device memory per policy and chunking

| model | book data, bytes per policy (f64 build; f32 build less) | XLA temporaries per policy, CPU compile at 4,096 (f64 / f32) | XLA temporaries per policy, sm_86 compile at 8,192 (f64 / f32 / mixed) |
|---|---|---|---|
| MYGA | 320 | 1,432 / 940 | 604 / 365 / 365 |
| ULSG | 224 | 1,711 / 1,013 | 1134 / 621 / 624 |
| VA | 432 (+ 2.2 MB shared tables) | 6,006 / 3,582 | 3788 / 2304 / 2304 |

- The rings and the state are part of the temporaries (they are the scan carry, `[ring_size, B]` per ring); there
  are no per-block partials: the reduction is XLA's.
- **1,000,000 policies on 8 GiB:** the whole book stays on the device (VA: 432 MB in f64, less in f32); a chunk of
  262,144 policies needs about 0.6 GB (f32) or 1.0 GB (f64) of temporaries for VA by the sm_86 compile's memory analysis, so the largest chunk fits. The calibration caps the chunk
  at half of the memory left after the book, from the per-policy temporaries of XLA's memory analysis of the
  8,192-policy compile; `XLA_PYTHON_CLIENT_PREALLOCATE=false` so that the allocator's peak is the real use, reported
  as `peak_device_mb`.
- **Launch length:** a launch is one call of the compiled chunk program (constants, then the device while loop over
  the months, then the reduction). Its length is set by the calibration to about 0.25 s. The individual kernels are
  one month's fusions (27–45 kernel launches per month for MYGA and ULSG, 113–121 for VA, from the sm_86 compile), each far shorter than the display
  watchdog; XLA groups the month body's kernels into command buffers (CUDA graphs; 3–5 in the whole program), so a month
  costs a few graph launches rather than a hundred kernel launches. That per-month launch cost is the GPU's fixed cost, so large chunks are better; the calibration's 0.25 s target gives the chunk.
- **Host memory:** the book is materialised on the host (one row per policy) before upload; peak host memory is
  0.4–0.9 GB for the timing books (most of it JAX and the XLA compiler), 1.06 GB for 1,000,000 MYGA policies on 2
  CPU devices, and up to 1.5 GB while XLA compiles VA at a chunk of 128.

## CPU thread control

- 1 worker: one XLA CPU device, Eigen's intra-op pool single-threaded (`--xla_cpu_multi_thread_eigen=false`), the process pinned to one core (`sched_setaffinity`).
- W workers: W XLA CPU devices (`--xla_force_host_platform_device_count=W`), the chunk split between them by
  `jax.shard_map`, the book replicated once on the devices, the worker totals added in worker order; the process
  pinned to W cores. (A first version left the book on device 0; XLA then copied the whole book to the devices at
  every launch, and with asynchronous dispatch a 1,000,000-policy run reached 14 GB and was killed. Fixed.)

## Differences from BACKEND-TASK.md and why

- **One program, not a CPU loop form plus a GPU kernel.** As the task's JAX section asks: the loop form is the JAX
  program on the CPU device. There is no per-policy state record and no per-policy loop; state is an array over the
  chunk's policies (struct of arrays), allocated by XLA once per launch.
- **Workers:** static split of each chunk between W CPU devices instead of a shared task counter (JAX has no
  dynamic work distribution inside a compiled program).
- **Reduction order:** JAX's own sum over the policy axis per month (float64), chunk totals added in chunk order.
  The block-partial order of BACKEND-TASK section 3 rule 3 cannot be imposed.
- **Chunk sizes are powers of two** (and the calibration recompiles once for the chosen chunk), because XLA
  compiles for a static shape; the first compile (8,192) and the second are both in `compile_s`.
- **FMA:** XLA's default (owner's rule 1), which contracts on the CPU (measured) and is expected to on the GPU; BACKEND-TASK asked for no contraction. No fast-math.
- **`round(x, n)`:** XLA's round-half-even of x·10ⁿ (n from a table of exact powers of ten), not the exact decimal
  rounding (owner's rule 1). ULSG's shipped book stays within tolerance (max abs 5.3e-8).
- **`gpu-build`** generates, traces and lowers to StableHLO (written to `build/hlo/`); XLA compiles for the device in
  `gpu-run` (`compile_s`). The deviceless sm_86 compile is in `gpu-check-cpu`.
- **`peak_device_mb` on the CPU** is XLA's memory analysis of the launch (arguments including the whole book,
  temporaries, outputs); on the GPU it is the allocator's `peak_bytes_in_use`.
- Extra JSON keys: `trace_s`, `xla_compile_s`, `peak_host_mb`, `xla_memory`, `book_bytes_per_policy`,
  `calibration`, `thread_control`.

## Stage 2: DV01 (nested levels)

**Delivered:** `MODEL=dv01_25bp` (scored) and `MODEL=dv01` (1 bp) behind the same commands, in f64, f32 and mixed;
`gpu-check-cpu` and the sm_86 compile for both. Books `shipped`, `twins1050` and N (policy n = shipped policy
n mod 14). Outputs `liability_pv.bin`, `dv01.bin`, `cs01.bin`, and `dv01_device_order.bin` (dv01 from the device's
own sums, reported, not checked). The shock is the schedule's (a literal in its `mkt_price` and `mkt_affected`);
nothing in this back end knows it.

**Mapping (`nested.py`).** One compiled launch per chunk of C policies:
1. the policy level (25 months), with per-policy results: its three quantities at month m + 1 are the imports;
2. `lax.map` over the three closes; in each, the valuation level runs over **13 curves × C policies at once**,
   curve-major (lane = curve × C + policy), which is the spec's item-major mapping; in JAX it is a second batch axis
   over the items. The close's valuation month and loop start are uniform scalars, so ring slots
   ((t − start) & (size − 1)) and history months stay uniform: no gathers. The month loop runs from the start to the
   chunk's largest horizon (`fori_loop` with traced bounds), so a close that starts at month 24 does not pay for
   months 0–23;
3. per lane, liability_pv = −pv_acc at the item's last month (−0.0 with no month); per month, the base curve's
   net_cf summed over the chunk in float64; per (close, curve), the device-order sum of liability_pv.

**The checked report is computed on the host**, as SPEC section 10 decides: the per-policy liability_pv copied back,
`base` and each curve's sum in policy index order (one accumulator, `cumsum`), dv01 = base − sum, cs01 = base +
Σ_j cf[m][m+1+j] · mkt_price(m+1, k, m+j+2) in order, `mkt_price` being the level's generated keyed function (run
eagerly, in the build's precision, then float64 as the reference does).

**Generator changes for levels** (small): a level's schedule is generated as its own module; an `item_param` field
is a data read set per item, an `import` field a data read filled from the policy level; with `month.start`, `hist`
months are relative to the start. Nothing else changed: no new node kinds, as the spec says.

### Correctness (cloud, CPU device, f64)

| model | book | form | liability_pv | dv01 | cs01 |
|---|---|---|---|---|---|
| dv01_25bp | shipped | loop, 1 worker | PASS 546 / 258 bit-equal, max rel 2.5e-15 | PASS 36 / 27 bit-equal, max rel 2.2e-12 | PASS 36 / 35 bit-equal |
| dv01_25bp | twins1050 | loop, 1 and 4 workers | PASS 40,950 / 12,000 bit-equal | PASS max rel 4.1e-11 | PASS max rel 1.4e-10 |
| dv01_25bp | shipped, twins1050 | GPU program on the CPU device | PASS (as above) | PASS | PASS |
| dv01 (1 bp) | shipped | loop | PASS 546 / 257 bit-equal | PASS max rel 1.7e-10 | PASS max rel 3.3e-10 |
| dv01 (1 bp) | twins1050 | loop | PASS 40,950 / 13,950 bit-equal | PASS max rel 2.8e-10 | PASS max rel 3.5e-9 |

No flag on any book. dv01 from the device-order sums against the checked index-order dv01: 1.2e-10 relative on
twins1050 (f64). A 7,000-policy book (4 workers): every per-policy liability_pv equals its shipped row exactly; dv01
and cs01 are within 1e-8 and 2e-10 of 500 × the shipped values.

### Precision (precision_check.py, candidate against our own f64, CPU)

| model | variant | book | liability_pv per policy | liability_pv total | dv01 per close/key | cs01 per close/key | dv01 per policy | result | interpreter |
|---|---|---|---|---|---|---|---|---|---|
| dv01 (1 bp) | f32 | twins1050 | 3.12e-5 | 2.27e-5 | 1.19e-1 | 8.82e-1 | 7.67 | FAIL | FAIL (dv01 7.3e-2, cs01 3.1e-1) |
| dv01_25bp | f32 | shipped | 3.13e-5 | 2.61e-6 | 7.35e-3 | 1.26e-2 | 6.52e-1 | FAIL | FAIL (3.16e-5, 2.58e-6, 8.35e-3, 1.23e-2, 6.52e-1) |
| dv01_25bp | f32 | twins1050 | 3.13e-5 | 2.47e-5 | 3.05e-2 | 3.55e-2 | 1.20 | FAIL | FAIL (3.16e-5, 2.45e-5, 3.05e-2, 3.47e-2, 1.20) |
| dv01_25bp | mixed, published 11 doubles | shipped | 5.43e-7 | 5.56e-8 | 1.00e-4 | 1.37e-6 | **1.22e-3** | **FAIL** (one value) | PASS (9.22e-4) |
| dv01_25bp | mixed, published 11 doubles | twins1050 | 5.43e-7 | 3.30e-7 | 4.10e-4 | 8.60e-6 | 9.16e-4 | PASS | PASS (9.22e-4) |

Limits: liability_pv 1e-5; dv01 and cs01 1e-3; dv01 per policy 1e-3 (floored).

**The published set fails on our build in one value**, by the rule "report, don't search": the dv01-per-policy test
on the shipped book, **policy 7, close 11, key 0**: dv01_i = 4.70206 in f64 against 4.70780 in mixed, 1.22e-3 of
its own value (the floor there is 0.17, so the value is judged on itself). It is the only one of 504 over the
limit; every other test passes with margin. twins1050 (rows n mod 7) does not contain row 7, so it passes. The
interpreter itself is at 9.22e-4 on this test; our float32 differs from the interpreter's by XLA's `pow`, `exp`
and `log` and FMA contraction (XLA's defaults, allowed by the owner's rule 1).

Mixed builds take each node's precision from the reference annotator (`reference/precision.py`), as the
interpreter does; MYGA, ULSG and VA's generated mixed code is unchanged by that (checked).

### Timings (cloud CPU, twins1050: 1,050 policies = 40,950 valuation items; sequential, idle machine)

| variant | 1 worker best s | 4 workers best s | speed-up | JAX / C# loop (3.22 s / 0.81 s, results/dv01, 1 bp) | XLA CPU compile, 1 / 4 workers | loop-build (chunk 512) | peak host MB |
|---|---|---|---|---|---|---|---|
| f64 | 16.53 | 4.62 | 3.6 | 5.1 / 5.7 | 12.0 / 9.1 s | 11.4 s | 795 |
| f32 | 13.09 | 3.70 | 3.5 | 4.1 / 4.6 | 12.4 / 8.9 s | 12.3 s | 791 |
| mixed (11 doubles) | 15.89 | 4.40 | 3.6 | 4.9 / 5.4 | 12.5 / 9.2 s | 13.2 s | 806 |

**What mixed costs:** 21% over all-single at one worker (19% at four), and it saves only 4–5% against f64: the
11 double variables are on the hot path of every month (the account value, the decrements, the cash flows and the
PV accumulator), so most of the month body runs in double. The JSON's `best_s` covers the launches over the book
and the host report.

**Laptop book:** **N = 7,000** (policy n mod 14). Here, f64 on 4 workers took 47.2 s; at about 1.5 times the
per-core speed and 8 workers it should take 10–20 s on the laptop.

### Device memory per policy (with its 39 valuation items)

From the sm_86 compiles without a device, chunk 1,024 policies (39,936 items):

| variant | temporaries per policy (per item) | max registers | spill | kernel launches per month | XLA GPU compile |
|---|---|---|---|---|---|
| f64 | 8,649 B (222 B) | 127 | 0 | 64 | 13.6 s |
| f32 | 6,145 B (158 B) | 124 | 4 B | 64 | 12.1 s |
| mixed | 6,977 B (179 B) | 124 | 0 | 68 | 13.9 s |

Book data: 216 B per policy (both levels' per-policy fields, f64); copied back: 312 B per policy (liability_pv,
39 values). 1,000,000 policies: book 216 MB; the largest chunk the calibration allows, 16,384 policies (639,000
items), needs about 140 MB of temporaries (f64): it fits 8 GiB many times over. The GPU calibration times a first
chunk of 1,024 policies and scales to about 0.25 s per launch (powers of two, 128 to 16,384 policies), capped by
memory.

## Data layer (`data_layer.py`, `run.sh data-prep MODEL OUT`)

**The way taken:** the stored models' own `Data` formulas, **run as written under a small memoising evaluator**
(no modelx import; modelx is not installed in the environment, checked). It reads the toolkit repository's
`pilot-package/models/<product>/<MODEL>/Data/__init__.py` (branch `pilot/base`, cloned read-only beside this
repository; `PILOT_JAX_TOOLKIT` overrides) and the CSVs beside the model folder:
- the file is parsed with `ast`; the `from modelx.serialize.jsonvalues import *` line is dropped;
- top-level `def`s are the Cells, top-level assignments the References; a Reference `("Module", "pandas")` is the
  module;
- the formulas run in one namespace where each Cells name is a memoised wrapper (modelx's cache), and
  `_model.path` is the model folder, so `input_dir()` gives the CSVs' folder;
- each schedule field is the `Data` Cells (called) or Reference of the same name, as the Projection reads it
  (`data.NAME()`), converted to the schedule's dtype and checked against its shape, then written as before:
  `data/NAME.bin` column-major, `data.json`, `results.json`.

The formulas' own input checks (the raises that refuse bad files) run as written: all are kept.

**Lines of code:** 159 non-blank, non-comment lines in all. The evaluator and field writer are general (about 90
lines); per model there is one line, its folder in `MODELS`. The DV01 overlay is 33 lines. No model needed hand
work.

**Prepared fields against the old folders:**

| model | fields | identical | largest difference | differing fields | prepare time |
|---|---|---|---|---|---|
| MYGA | 56 | 52 | 1.5e-11 (absolute, on values near 1e5: the last bit of a CSV parse) | av_pp_init, interest_credited_pp_init, mgsv_pp_init, prem_accum_gmir_pp_init | 0.2–0.8 s |
| ULSG | 43 | 43 | 0 | none | 0.2 s |
| VA | 70 | 67 | 1.5e-11 | rb_pp_init, sa_pp_init_array, stepup_base_pp_ytd_init | 0.2–0.3 s |

**Runs read the prepared data:** `loop-run`, `gpu-run` and `gpu-check-cpu` read `PILOT_JAX_DATA` (default
`build/data/<model>`, prepared on first use). Scalars come from it too, embedded in the generated code. The JSON
says which data a run read (`data_source`). Without the toolkit checkout, a run falls back to the old folder and
says so. With the prepared data, all checkers pass again (f64, 1 worker):
- MYGA shipped 110,880 / 107,236 bit-equal (was 109,624 on the old data: the four last-bit fields), timing 2,958 bit-equal;
- ULSG shipped and timing PASS;
- VA shipped 338,100 / 333,622 bit-equal, timing 3,481;
- dv01_25bp shipped PASS (as on the old data).

**DV01:** 25 fields come from the MYGA data layer: age_at_entry, av_pp_init, credit_rate_init,
declared_rate_initial, duration_mth, gmir, guar_period, is_annual_redeclare, is_rollover, mort_age_firsts,
mort_age_lasts, mort_schedule, mort_table_array, point_id, policy_count, premium, premium_tax_rate,
surr_charge_age_cap_array, surr_charge_age_cap_first, surr_charge_age_cap_last, surr_charge_array,
surr_charge_last_years, wd_amount_array, wd_last_mth, wd_schedule_number. Only `av_pp_init` differs from the
shipped file (1.5e-11, the last bit of a CSV parse). Shipped files remain only for `esg_P` (the ESG price table;
ESG scenarios are not generated) and `shock_key_months`; the item parameters (`valuation_month`, `shock`) and the
imports are set at run time. On that data, dv01_25bp f64 passes its checker on both books (shipped: liability_pv
216 of 546 bit-equal, was 258; dv01 max rel 3.0e-12; cs01 3.3e-14; twins1050: liability_pv max rel 2.5e-15, dv01
4.1e-11, cs01 1.4e-10), and mixed's precision test is unchanged (worst ratio 0.32 shipped, 0.11 twins1050).

## Final published double sets (commit b1cb970): precision test, all models, both books

The sets are published, not searched: MYGA `{credit_rate, credit_rate_mth}`, ULSG `{sg_rate_mth}`, VA none,
dv01_25bp 9 names in both levels (mkt_price, mkt_base_price, pv_acc, credit_rate, credit_rate_mth, av_pp,
pols_if_at_BEF_NB, claim_pp_LAPSE, claims_LAPSE). DV01 uses the owner's key-rate rule (thresholds.json `dv01`).
Loop form, 1 worker, data from this back end's data layer; candidate against our own f64. Worst value (ratio to
the limit):

| model | variant | result | worst ratio | tests |
|---|---|---|---|---|
| MYGA | f32 | PASS | 0.94 | (i) 1.40e-4 (0.14); (ii) 9.43e-6 (0.94); (iii) 2.14e-5 (0.02); (iv) 0 differ |
| MYGA | mixed | PASS | 0.30 | (i) 1.27e-4 (0.13); (ii) 3.02e-6 (0.30); (iii) 2.12e-5 (0.02); (iv) 0 differ |
| ULSG | f32 | FAIL | 4.82 | (i) 4.96e-4 (0.50); (ii) 3.48e-6 (0.35); **(iii) 4.82e-3 (4.82), sg_pp policy 2 month 731**; (iv) 0 |
| ULSG | mixed | PASS | 0.35 | (i) 1.15e-4 (0.12); (ii) 3.48e-6 (0.35); (iii) 1.29e-4 (0.13); (iv) 0 |
| VA | f32 | PASS | 0.40 | (i) 1.35e-4 (0.14); (ii) 3.95e-6 (0.40); (iii) 1.79e-5 (0.02); (iv) 0 |
| VA | mixed (= f32) | PASS | 0.40 | as f32 |
| dv01_25bp | f32, shipped | FAIL | 77.5 | liability_pv per policy 3.13e-5 (3.13) FAIL; totals 2.61e-6 (0.26); (a) 7.55e-5 (0.08); (b) 2.03e-4 (0.20); **(c) 7.75e-2 (77.5) FAIL**; **(d) cs01 1.26e-2 (12.6) FAIL** |
| dv01_25bp | f32, twins1050 | FAIL | 35.5 | liability_pv per policy 3.13e-5 (3.13) FAIL; totals 2.47e-5 (2.47) FAIL; (a) 9.20e-5 (0.09); (b) 3.21e-4 (0.32); (c) 1.36e-4 (0.14); **(d) cs01 3.55e-2 (35.5) FAIL** |
| dv01_25bp | mixed, shipped | PASS | 0.32 | liability_pv 1.07e-6 (0.11); totals 5.97e-8 (0.01); (a) 4.55e-6 (0.00); (b) 9.16e-6 (0.01); (c) 3.18e-4 (0.32); (d) 1.38e-6 (0.00) |
| dv01_25bp | mixed, twins1050 | PASS | 0.11 | liability_pv 1.07e-6 (0.11); totals 8.70e-7 (0.09); (a) 6.36e-6 (0.01); (b) 1.26e-5 (0.01); (c) 7.14e-6 (0.01); (d) 8.59e-6 (0.01) |

MYGA, ULSG and VA tests run on both books together (shipped and timing); DV01's on each book. The f64 runs pass
every checker (MYGA, ULSG, VA shipped and timing; dv01_25bp shipped and twins1050).

Times, timing books (twins1050 for DV01), 1 worker, best of 3 (the four models ran at once, one per core, so
memory bandwidth was shared; the clean single-model sweeps above agree within the noise):

| model | f64 s | f32 s | mixed s | mixed over f32 |
|---|---|---|---|---|
| MYGA | 2.63 | 1.74 | 1.97 | +13% (now 2 doubles) |
| ULSG | 2.67 | 1.69 | 1.81 | +7% |
| VA | 8.46 | 5.23 | 6.21 | (= f32 build; noise) |
| dv01_25bp | 17.63 | 13.64 | 15.94 | +17% (9 doubles) |

## DV01 under the owner's final target (commit 45dcb40)

Owner: "Only target 0.5% DV01 and CS01 precision at t=0, ignore KRDs." Scored: total DV01 and total CS01 at the
first close (time 0), each the sum of that close's 12 key-rate values, within 0.5%; everything else is
information. `dv01_25bp`'s published double set is now empty, so mixed is the same build as f32. f32 against our
own f64, loop form, 1 worker, data from the data layer:

| book | total DV01 at t0 (ratio to 0.5%) | total CS01 at t0 (ratio) | result |
|---|---|---|---|
| shipped | 4.17e-5 (0.008) | 6.81e-4 (0.136) | PASS |
| twins1050 | 3.56e-5 (0.007) | 1.35e-4 (0.027) | PASS |

Information lines (earlier limits), shipped / twins1050: liability_pv per policy 3.13e-5 / 3.13e-5; liability_pv
book totals 2.61e-6 / 2.47e-5 (the twins book repeats 7 rows 150 times, so their same-signed errors add);
key-rate dv01 against the close total 7.55e-5 / 9.20e-5; close totals, all closes 2.03e-4 / 3.21e-4; per-policy
key-rate dv01 7.75e-2 / 1.36e-4; cs01 per close and key 1.26e-2 / 3.55e-2 (single cs01 key values are
differences of large present values); total CS01 at the later closes 2.01e-3 / 1.86e-3. f64 passes its checker
on both books. Times, twins1050, 1 worker: f64 18.7 s, f32 12.8 s (runs in parallel, one per core).

## After the precision study (commit 8bd26eb): stable forms, f64 and f32 only, scored DV01 at 1 bp

What changed here:
- **`expm1`, `log1p`** in the generator (`jnp.expm1`, `jnp.log1p` in the node's precision; on a domain error or an
  overflow the native result, and no flag, per spec a01b7a0). Measured on XLA's CPU, float32, 200,000 arguments in ±[1e-6, 0.1]: expm1 within
  0.53 ulp, log1p within 0.60 ulp (numpy's float32 expm1: 2.2 ulp). On the GPU, XLA calls CUDA's libdevice
  `__nv_expm1f`/`__nv_log1pf` (seen in a deviceless sm_86 compile), documented at 1 ulp; not measured.
- **DV01 CS01 by one route**: cs01 = Σ_j cf · (P_k − P_base), the prices from the level's generated `mkt_price` in the
  build's precision, the difference and the sum in float64, in order. Scored DV01 is `dv01` (1 bp); `dv01_25bp` still
  runs. The device-order totals are written as `dv01_device.bin`.
- **Variants f64 and f32**; all double sets are empty, so `mixed` runs the f32 build.
- **5a: per-month sums in single precision**, now the rule (spec a01b7a0, BACKEND-TASK section 3 rule 3). **The
  group is the chunk** (the whole launch's policies, on the CPU and the GPU): one float32 sum per quantity and month
  over the chunk (XLA's reduction tree), one conversion to float64 per chunk, quantity and month, and the chunk sums
  accumulated in float64 in chunk order. `PILOT_JAX_F32_SUMS=0` keeps the old way for comparison only. **Before**:
  every month, every result quantity of every policy was converted to float64 (`astype(float64)` on the [Q, B]
  stack) and summed over the chunk in float64, so the f32 program did Q conversions and Q float64 additions per
  policy-month inside the month loop (DV01: also the PV capture and the base net_cf in float64). **Now**: each
  quantity is summed over the chunk in its own precision (JAX's reduction; integers exactly in int64), and only the
  chunk sum is converted to float64 and accumulated across chunks in float64; DV01's liability_pv is captured in the
  build's precision and converted once after the month loop.
- **5b: `round_n` and `round_i` in the build's precision**, now the rule (spec 2a). `PILOT_JAX_ROUND_F64=1` keeps
  binary64 for comparison only (the generated module's name records it).

**Float64 vector operations per policy-month in the f32 month body** (counted in the traced program, operations
whose result is a float64 array over the chunk's policies):

| model | before (5a off, round in float64) | after (5a and 5b on, the defaults) |
|---|---|---|
| MYGA | 17 (16 conversions, 1 stack; then the float64 reduction) | 0 |
| ULSG | 32 (17 conversions, 14 from round_n's two sites in binary64, 1 stack) | 0 |
| VA | 21 (20 conversions, 1 stack) | 0 |
| dv01 (valuation level, per lane) | 6 (2 conversions, 3 selects/updates of the float64 PV and cash-flow carries) | 0 per policy (2 remain on the per-month cash-flow accumulator, one per chunk-month) |

**Checkers, f64, 1 worker, data from the data layer** (the stable forms move float64 results by a few units in the
last place; bit-equal counts are information):
- MYGA shipped PASS (55,410 of 110,880 bit-equal), timing PASS (max abs 6.8e-4);
- ULSG shipped PASS (86,083 of 102,195), timing PASS;
- VA shipped PASS (235,893 of 338,100), timing PASS;
- dv01 (`reference/dv01_expected/check_outputs.py`): shipped PASS (dv01 max rel 6.1e-10, cs01 7.7e-11), twins1050
  PASS (dv01 2.8e-8, cs01 9.6e-9).

**Precision test, f32 against our own f64, 1 worker** (worst value and ratio to the limit; 5a on / off):

| model | result | worst ratio, 5a on | 5a off | worst test | reference interpreter (before 5a) |
|---|---|---|---|---|---|
| MYGA | PASS | 0.127 | 0.127 | (i) mva_pp 1.27e-4 | 0.127 |
| ULSG | PASS | 0.129 | 0.129 | (iii) sg_pp 1.29e-4 | 0.129 |
| VA | PASS | 0.295 | 0.295 | (ii) surr_benefit_pp 2.95e-6 | 0.291 |
| dv01, shipped | PASS | 0.241 | 0.241 | total DV01 at t0 1.21e-3; total CS01 5.36e-5 (0.011) | 0.368 |
| dv01, twins1050 | PASS | 0.237 | 0.237 | total DV01 at t0 1.19e-3; total CS01 2.63e-5 (0.005) | |

All other values of the tests: MYGA (ii) 5.6e-7, (iii) 1.4e-5, (iv) 0; ULSG (i) 4.3e-5, (ii) 2.1e-7, (iv) 0; VA (i)
1.0e-4, (iii) 1.4e-5, (iv) 0. With 5a, the timing book's (i) and (ii) move in the third digit only. DV01
information lines (shipped / twins1050): liability_pv per policy 9.4e-6 / 9.4e-6; key rate against the close total
9.2e-4 / 1.3e-3; close totals, all closes 3.2e-3 / 3.8e-3; per policy 1.15 / 2.6e-3 (on shipped, a policy whose own
total DV01 is small); cs01 per key 1.2e-3 / 1.1e-3; total CS01, all closes 3.1e-4 / 3.9e-4.

**DV01 device-order totals** (`dv01_device.bin`: dv01 from the device's own sums of liability_pv against the checked
index-order dv01): total DV01 at time 0, f64 7.3e-13 (shipped) and 1.5e-11 (twins1050), limit 5e-3. In f32 they are
identical: the per-policy values are float32 numbers, and their float64 sum is exact in any order.

**CPU times** (timing books, twins1050 for dv01; best of 3; the 1-worker runs ran four models at once, one per core;
the 4-worker runs one after another):

| model | f64, 1 worker | f32, 1 worker (5a on) | f32, 5a off | f64, 4 workers | f32, 4 workers |
|---|---|---|---|---|---|
| MYGA | 1.68 s | 1.07 s | 2.00 s | 0.39 s | 0.27 s |
| ULSG | 1.45 s | 1.04 s | 1.82 s | 0.33 s | 0.26 s |
| VA | 6.26 s | 3.98 s | 7.47 s | 1.06 s | 0.89 s |
| dv01 | 18.66 s | 13.35 s | 13.16 s | 4.99 s | 3.73 s |

On the CPU, 5a halves the f32 time of MYGA, ULSG and VA: the per-policy float64 conversions and sums were about half
of the month body's cost there. DV01's valuation level has two quantities only, so it barely moves. MYGA and ULSG
f64 are also faster than before (1.7 s against 2.6 s for MYGA): the stable forms replace float `pow` with
`expm1`/`log1p`.

## Alignment round before the laptop benchmark (frozen list)

| item | done | what |
|---|---|---|
| (a) CPU chunk independent of W | yes | `PILOT_JAX_CPU_CHUNK` policies per device (default 4,096; DV01 `PILOT_JAX_DV01_CHUNK`, 512) whatever the worker count; each of the W devices runs one such chunk per launch |
| (b) no pinning to the first W logical CPUs | **partly** | the pin to CPUs 0..W−1 is gone. But XLA's CPU runtime sizes its intra-op pool from the CPUs the process may run on, and no XLA flag, `OMP_NUM_THREADS`, the legacy runtime or synchronous dispatch caps it (measured: unconfined, one worker keeps 1.74–1.86 threads busy and runs slower). So the process is confined to **W logical CPUs on distinct physical cores** (from `/sys/.../topology`: one per core before any SMT sibling); the operating system places the threads within that set. `PILOT_JAX_CPU_PIN=none` removes the mask (XLA then uses more than W threads). Each run reports `threads_busy_best_run` (CPU time ÷ wall time): 1.00 with one worker, about 3.5 with four |
| (c) R4 for DV01 | yes | `best_s` = the launches over the book, synchronised; the copy-back of the per-policy liability_pv is `transfer_s`, the host report (index-order sums, dv01, one-route cs01 with `mkt_price`) is `report_s`. The other models: `transfer_s` = the copy-back of totals or per-policy results, outside the timer as before; `report_s` null (no report) |
| (d) padding | yes | chunks a multiple of 128; full chunks of C, then one remainder chunk padded only to a multiple of 128, each size compiled once (`programs_compiled`); `policies_computed` against `policies` in the JSON (MYGA timing: 11,264 for 11,200; DV01 twins1050 at 512: 1,152 for 1,050). The GPU calibration's C is now a multiple of 128 in [1,024, 262,144] (DV01: first chunk 1,024, C in [128, 65,536]), not a power of two |
| (e) single-precision sums | yes | **GPU form** (`gpu-run`, `gpu-check-cpu`): every per-month sum over policies (quantities, DV01's base net_cf) and DV01's device-order liability_pv sums are taken in **blocks of 128 policies** in the build's precision, one float64 conversion per block, the block sums added in float64. **CPU loop form** (`loop-run`): each policy's value is added in float64 (BACKEND-TASK section 2) |
| (f) R1 contraction off (since replaced by the owner's rule: contraction on, see "Settings used for the benchmark") | **not possible with the host ISA**; now not wanted | XLA has no CPU contraction flag (`xla_cpu_enable_fast_math` is already off; LLVM's `fp-contract` is not accepted through `xla_backend_extra_options`). Only `--xla_cpu_max_isa=AVX` removes the FMA (verified with the a·b + c probe), at the cost of AVX2 / AVX-512: available as `PILOT_JAX_CPU_NO_FMA=1`, off by default. MYGA f64 timing book, 1 worker: 2.84 s with it (checker PASS) against 1.4–1.8 s without |
| R5 DV01 GPU chunking | yes, within static shapes | first chunk 1,024 timed, C scaled to 0.25 s per launch, a multiple of 128 clamped to [128, 65,536], capped by device memory; the remainder compiled separately; C and launches reported |
| R3 no memo beyond the schedule | yes | the trace-time memo now covers only the schedule's month-cached pure functions; `PILOT_JAX_MEMO_ALL=1` restores the memo of every call (an option, off). Its cost on MYGA f64, 1 worker: 1.78 s without against 1.41 s with, compile 10.8 s against 6.6 s |

The algorithm itself (vectorised chunks, both sides of every branch, every month to the chunk's longest horizon)
is unchanged, as agreed.

**Gate (cloud CPU):** f64 checkers on the shipped book PASS for MYGA, ULSG, VA and dv01 in the loop form, and in the
GPU form run on the CPU device (one pass, shipped book); dv01 twins1050 with a remainder chunk PASS; f32 precision
test on the shipped books: MYGA (i) 1.27e-4, (ii) 5.6e-7, (iii) 1.4e-5, (iv) 0; ULSG (i) 4.3e-5, (ii) 1.8e-7, (iii)
1.29e-4, (iv) 0; VA (i) 1.0e-4, (ii) 2.95e-6, (iii) 1.4e-5, (iv) 0; dv01 total DV01 at t0 1.21e-3 (ratio 0.241), total
CS01 5.4e-5 (0.011): all pass, unchanged.

**MYGA timing book before / after** (best of 3; this VM's run-to-run noise is about ±30%: the same after-setting
measured 2.62 s and 1.78 s for f64 on one worker):

| | f64, 1 worker | f64, 4 workers | f32, 1 worker | f32, 4 workers |
|---|---|---|---|---|
| before (pinned to CPUs 0..W−1, W-dependent chunks, memo of every call, f32 chunk sums in the loop form) | 1.340 s | 0.501 s | 0.907 s | 0.284 s |
| after (distinct-core mask, 4,096 per device + remainder, memo only where the schedule caches, float64 per policy in the loop form) | 1.78–2.62 s | 0.387 s | 1.680 s | 0.483 s |

After, one worker runs on one thread (`threads_busy` 1.00) and four on about 3.5. The f32 loop form is slower than
before because each policy's value is again converted and added in float64 every month (the CPU loop rule), and the
memo is off (R3).

## Settings used for the benchmark

Owner's rule (replacing R1): each platform at the settings a competent user would choose; contraction on where the
compiler does it; no fast-math; no PGO; settings only. For JAX nothing had to change: these are the defaults of
`run.sh`.

| setting | value | why |
|---|---|---|
| compiler | XLA (jaxlib 0.12.1), JIT at the first launch, measured apart as `compile_s` | JAX's only compiler |
| target ISA (CPU) | XLA's default: the host CPU's features (AVX-512 here); `xla_cpu_max_isa` not set | the host instruction set |
| optimisation level | XLA's default backend optimisation (no flag changed) | XLA's standard, highest supported pipeline; no tuning |
| FMA contraction | on (XLA's default on CPU and GPU; measured on the CPU with an a·b + c probe) | the owner's rule; `PILOT_JAX_CPU_NO_FMA=1` (off) would cap the ISA at AVX to remove it |
| fast-math | off (`xla_cpu_enable_fast_math` false, XLA's default); NaN semantics verified | forbidden; `expm1`/`log1p` evaluated as written |
| float64 / int64 | `jax_enable_x64` on; the f32 build's floating types written explicitly | int64 months and indices, float64 totals |
| CPU workers | W XLA CPU devices (`--xla_force_host_platform_device_count=W`), one chunk each per launch via `shard_map` | JAX's way to run W independent workers in one process |
| CPU threads | Eigen pool single-threaded (`--xla_cpu_multi_thread_eigen=false`); process confined to W logical CPUs on distinct physical cores | XLA otherwise sizes its pool to the machine; one thread per worker, no SMT sharing |
| CPU chunk | 512 policies per device (DV01: 128), remainder padded to 128 (`PILOT_JAX_CPU_CHUNK`, `PILOT_JAX_DV01_CHUNK`) | independent of W; speed round: chosen by interleaved A/B on the timing books (was 4,096 and 512) |
| book order (both forms) | policies run in order of decreasing horizon (stable sort; outputs mapped back to book order; `PILOT_JAX_SORT=0` turns it off) | speed round: chunks of similar horizon, so the month loop below wastes few months; layout only, every policy's arithmetic unchanged; the policies' order of addition into the totals changes (float64, within tolerance, as with W > 1). GPU form too since the owner's correction (66aa99f7: summation order free); the laptop runs `PILOT_JAX_SORT=0` once as a labelled extra |
| month loop (CPU loop form, totals) | runs each chunk to its own longest horizon (`fori_loop` to max L + DMAX, not to T + DMAX; `PILOT_JAX_DYN_MONTHS=0` restores the full scan) | speed round: the months past every policy's horizon were all masked; same values, same summation order |
| GPU chunk | calibrated: first chunk 8,192 (DV01 1,024) timed, scaled to about 0.25 s per launch, multiple of 128, capped by device memory | BACKEND-TASK section 3 rule 6, R5 |
| GPU memory | `XLA_PYTHON_CLIENT_PREALLOCATE=false` | so that `peak_device_mb` is the real use |
| GPU kernels | XLA's defaults (command buffers / CUDA graphs for the month body, libdevice maths, contraction on) | R2 |
| memoisation | only the schedule's month-cached pure functions (`PILOT_JAX_MEMO_ALL` off) | R3 |
| compilation cache | off (`PILOT_JAX_CACHE` unset) | so that `compile_s` is the real compile per process |
| async dispatch | JAX's default (on); every timed pass ends with `block_until_ready` | standard; the timer covers completed work |
| PGO, tuning | none | not available in XLA's CPU JIT; no tuning search |

For the owner's rule (contraction on, no fast-math, no PGO) nothing had to change. The speed round (next section)
changed three rows: CPU chunk, book order and month loop. The book order applies to both forms (after the owner's
correction that summation order is free); the chunk sizes and the month loop stop are CPU loop form only.

## Speed round (owner decision, PILOT-EVALUATION.md at e4f91ce6)

Fixed and unchanged: the arithmetic as written (stable forms included, no fast-math), caching only where the schedule
declares it (`PILOT_JAX_MEMO_ALL` off), the outputs, the GPU form's blocks of 128 and its reduction order, and the
R4/R5 fields. Method: profile first, then A/B on the timing book (twins1050 for DV01): 1 worker, f64, interleaved,
best of 5. A change is kept if it gains at least 3% on some model and loses on none.

**Profile.** The CPU loop form ran every chunk for all T + DMAX months. Policies past their horizon are masked but
still computed. The mean share of useful months, L / (T + DMAX), over the timing book: MYGA 0.87, ULSG 0.68,
VA 0.84. With a book in its own order, a chunk of 4,096 nearly always holds one long-horizon policy, so masking
saved nothing.

**Before / after** (f64, best of 5, one interleaved round per cell; "before" is the same commit with
`PILOT_JAX_SORT=0 PILOT_JAX_DYN_MONTHS=0 PILOT_JAX_CPU_CHUNK=4096 PILOT_JAX_DV01_CHUNK=512`, which is the code path
of b34b754; this VM's noise is about ±10–30% between runs):

| model (book) | 1 worker before | 1 worker after | gain | 4 workers before | 4 workers after | gain |
|---|---|---|---|---|---|---|
| MYGA (timing) | 2.457 s | 1.459 s | 41% | 0.470 s | 0.295 s | 37% |
| ULSG (timing) | 2.063 s | 0.788 s | 62% | 0.451 s | 0.298 s | 34% |
| VA (timing) | 6.958 s | 4.110 s | 41% | 1.754 s | 0.874 s | 50% |
| DV01 (twins1050) | 15.92 s | 15.05 s (13.67 in the chunk A/B) | 5–14% | 5.467 s | 5.481 s | 0% |

CPU f32, 1 worker (same method, one interleaved round; VA twice):

| model | before | after | gain |
|---|---|---|---|
| MYGA | 1.874 s | 1.503 s | 20% |
| ULSG | 1.396 s | 0.875 s | 37% |
| VA | 6.248 / 6.576 s | 6.067 / 6.419 s | 2–3% |
| DV01 | 12.352 s | 10.918 s | 12% |

VA f32 is the exception. The month-loop stop does not help it (sorted, chunk 512: 5.99 s with it, 5.58 s with
the full scan; one run each), and VA f32 is slower than VA f64 (about 6 s against 4 s). The f32 VA program spends
its time elsewhere: each quantity's value is converted to float64 and added per policy every month (the CPU loop
rule); its compile takes 38 s. Not investigated further within the budget.

**Kept** (each pushed after the f64 shipped checkers and the f32 precision test on the shipped books passed):

| change | commit | gain in its A/B (f64, 1 worker, best) |
|---|---|---|
| book ordered by horizon, longest first (stable `argsort` of −L, computed once outside the timer; outputs and the first flagged policy mapped back) **and** the month loop of a chunk runs to that chunk's longest horizon + DMAX (`fori_loop` instead of a full-length `scan`), CPU loop form only | c0877dc | MYGA 1.943 → 1.639 s (16%), ULSG 1.947 → 1.367 s (30%), at chunk 4,096; VA together with the chunk below |
| CPU chunk 4,096 → 512 policies per device (sweep 256 / 512 / 1,024 / 4,096 with the change above) | c0877dc | VA 7.70 → 3.82–4.27 s; MYGA 1.48 → 1.23–1.26 s; ULSG 1.15 → 0.82 s |
| DV01 CPU chunk 512 → 128 policies per device (its level loop already stopped at the chunk's longest horizon) | b0c6e46 | 15.92 → 13.67 s (14%); compile 25 → 14 s |

Both are layout and loop-structure changes. Each policy's arithmetic is unchanged; the totals add the same values
in float64, in another policy order (as with W > 1). The timing checkers pass (MYGA, ULSG and VA timing totals within
tolerance).

**Tried and dropped:**

| change | result |
|---|---|
| CPU chunk 256 | ULSG 0.83 s (as 512), MYGA 1.255 s (as 512), VA 4.91 s (worse than 512) |
| CPU chunk 1,024 | MYGA 1.33 vs 1.23 s, ULSG 1.15 vs 0.82 s against 512 (interleaved) |
| DV01 chunk 256 | 16.40 s against 15.60 s at 128 |
| gather index mode `promise_in_bounds` instead of `clip` (offsets are in range by construction: `ix()`-clamped indices, masked ring slots); bulletins 1 and 2 | MYGA 1.261 → 1.241 s (2%), ULSG 0.799 → 0.819 s (−2.5%), VA 3.545 → 3.510 s (1%), DV01 13.83 → 14.16 s (−2%): no gain; kept as the option `PILOT_JAX_GATHER_MODE`, default `clip` |
| guard-free month step (bulletin 3, lead 1): for months DMAX ≤ t0 < min L of the chunk, every lane's every cell is in range (td = t0 − d ∈ [0, L) for all d ≤ DMAX), so the cells' `where(valid, v, 0)` and the masked ring write are dropped; the error-flag events keep their masks. Three `fori_loop`s per chunk (guarded, free, guarded) | MYGA 1.227 → 1.117 s (9%), ULSG 0.791 → 0.774 s (2%), VA 3.702 → 3.978 s (−7%); compile about 3 times longer (VA 62 s). Loses on VA: dropped. Kept as the option `PILOT_JAX_GUARD_FREE=1`, default off; timing checkers PASS with it |
| month loop to the chunk's horizon **without** the sort (VA) | 7.23 s against 7.70 s; with chunk 1,024 5.93 s: most of the gain needs the sort |

**Checked, nothing to change:** the host ISA is used (XLA targets the host CPU's features, AVX-512 here); the timed
passes run fully compiled code (XLA compiles once, before the timer); the thread pool is reused (one process, no
threads started in the timer); data scalars are literals in the generated code; one fused program per chunk, with
no host round trip inside the month loop. **Maths calls** (bulletin 2): in the compiled CPU code `exp`, `log`,
`expm1` and `log1p` are XLA's inline vectorised polynomials, while f64 `pow` is a call to the C library's scalar
`pow`, once per element (`nm -u` on XLA's object files). pow is the largest open cost (DV01 especially). A
vectorised pow within last-bit accuracy would need a custom call. Not done.

**GPU candidates not done** (no device here; only clear-benefit changes were allowed, and none of these is clear
without a measurement):
- (done after the owner's correction, 66aa99f7) the horizon sort for the GPU form: now on by default,
  `PILOT_JAX_SORT=0` turns it off. Gate (GPU form on the CPU device): f64 checkers PASS on shipped and timing for
  MYGA, ULSG and VA, f32 precision PASS for all three. **On its own it does not reduce the GPU form's work**: the
  month loop is still the fixed-length scan, and branch-free lanes compute every month either way. It pays only
  with the next item;
- the month loop to each chunk's horizon on the GPU: **still a fixed-length scan.** A data-dependent trip count
  makes the month loop an XLA while loop. I cannot show from the compiled program that this adds no
  device-to-host sync of the loop predicate per month, so it stays a candidate. A sync-free alternative for the
  laptop: the host knows each sorted chunk's longest horizon before the launch (`row_horizons`), so the scan length
  can be static per chunk, with lengths rounded up to a few buckets (for example multiples of 60 months) and one
  program compiled per bucket;
- `promise_in_bounds` gathers on the GPU (fewer clamps; no gain on the CPU);
- the GPU chunk calibration after the sort (smaller chunks of similar horizon), and DV01's first GPU chunk (1,024)
  against the CPU optimum of 128;
- f32 `pow` / int64 index arithmetic on the RTX 3070 (int64 is emulated): 32-bit indices where the converter proves
  the range.

### Transferable ideas

- **Order the book by horizon and stop each chunk at its own longest horizon** (kept; 16–30% at chunk 4,096, more
  with smaller chunks). Any vectorised or SIMT platform that runs a chunk of policies in step to the chunk's longest
  horizon gains from it. Sort policy indices by −L (stable) once, outside the timer. Run chunks in that order.
  Map per-policy outputs and the first flagged policy back to book order. The totals are then added in another policy
  order (float64, within tolerance; the owner made summation order free). Scalar
  per-policy loops (C/C++, Rust, .NET loop form) already stop at each policy's own L and gain nothing.
- **Smaller chunks once the loop stops early** (kept; 512 for the three models, 128 for DV01). The best chunk size
  moves down when chunks end at their own horizon, so retune it after the sort.
- **Gather index modes** gave nothing on XLA's CPU backend (the clamp is cheap next to the gather itself).
- **Bulletin 3, checked:** totals-only timing runs (lead 2) are already the JAX path (per-policy outputs only for the
  shipped book). The worker totals (lead 4) are one `[NT, Q]` float64 accumulator per device, written once per
  month. Finer tasks at 4 workers (lead 3) come with the 512 (DV01 128) chunk. pow (leads 4, 5, 7) is the C
  library's `pow`, called per element by XLA; it cannot be swapped without a custom call.

## Open points for the coordinator

- **GPU performance is unknown until the laptop run.** Risks: the per-month command-buffer launch (a fixed cost
  per month per chunk), float64 work in the f32 build limited to the totals (each quantity's value converted and
  summed in float64 every month, at 1/64 rate on the RTX 3070), and int64 month and index arithmetic (emulated on
  the GPU).
- **CUDA 13 wheels on the laptop's driver:** `jax[cuda13]==0.12.1` brings CUDA 13.5 user-space libraries. If the
  WSL2 driver reports CUDA 13.0, minor-version compatibility should apply; if the plugin refuses, run
  `PILOT_JAX_CUDA=cuda12 ./setup.sh` (CUDA 12.9 wheels, which a CUDA 13 driver runs). If neither loads, the JAX GPU
  form cannot run on that driver and only the CPU results stand.
- **MYGA (ii) margin**: 9.43e-6 against 1e-5 in f32 on the CPU; the GPU's `powf` may move it either way.
- **DV01 precision:** under the owner's final target (total DV01 and CS01 at time 0 within 0.5%), all-single
  passes on both books (worst ratio 0.136); the published set is empty, so mixed = f32. The earlier key-rate
  results (provisional 11-name and 9-name sets) are kept above as the record.
- **The data layer on the laptop** needs the toolkit repository (modelx-benchmark-toolkit, branch `pilot/base`)
  checked out beside `lifelib`, or `PILOT_JAX_TOOLKIT` set; otherwise runs fall back to the old folders and say
  so in `data_source`.
- **Compile time per call:** the runner calls `run.sh` once per book, so XLA compiles VA again for every book and
  precision (17–85 s on the CPU). `PILOT_JAX_CACHE=1` would remove most of it after the first call.

