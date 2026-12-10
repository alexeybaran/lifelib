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
  - **Not done:** any GPU execution; a PTX/cubin for sm_86 (see "Verification without a GPU"); the exact decimal
    `round(x, n)` (by the owner's rule 1, XLA's round of x·10ⁿ is used); the block-partial reduction order (JAX's
    own sum, as the task allows for JAX); stage 2 (DV01) not started, as instructed.
- The three things a reader should know about JAX here:
  1. **Branch-free evaluation is the cost.** Every `if`, `select`, `and`/`or` computes both sides over all
     policies of the chunk and merges with `where`; flags are carried as masked events. That makes the month
     body of VA about 7,700 vector operations per month. On one CPU core JAX is MEASURE_RATIO slower than the
     generated C# loop.
  2. **Compile time is moderate, not prohibitive**, because the month body is compiled once inside `lax.scan`:
     MYGA and ULSG 4–9 s, VA 24–85 s of XLA CPU compilation, depending on the chunk size.
  3. **On the GPU each month is a sequence of XLA kernels** (one per fusion of the month body) inside a device
     while loop, not one kernel per policy with the month loop inside. No single kernel comes near the display
     watchdog; the per-launch overheads per month are the GPU risk, so chunks must be large (up to 262,144
     policies, capped by device memory).

## Tool chain

| item | value |
|---|---|
| language and version | Python 3.13 (cloud) / the laptop's Python 3.12, JAX 0.12.1, jaxlib 0.12.1, numpy 2.3.5 |
| CPU compiler / JIT and flags | XLA CPU backend (LLVM), JIT at first call, measured apart (`compile_s`). No fast-math flag is set; XLA's defaults are used (XLA CPU does not enable fast-math by default since 2022, and `xla_cpu_enable_fast_math` is false). **FMA contraction: XLA's default**, which may fuse a multiply and an add on CPU and GPU; no flag is set to forbid it (owner's rule 1) |
| parallel mechanism for W workers | W XLA CPU devices (`--xla_force_host_platform_device_count=W`), each running the same chunk program on its slice of the chunk through `jax.shard_map`; Eigen pool single-threaded (`--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1`); the process pinned to W cores with `sched_setaffinity`. Worker totals are added in worker order. There is no shared task counter: chunks are split statically between the devices |
| GPU route | **native**: the same JAX program compiled by XLA for the CUDA device. One source for CPU and GPU is JAX's point; there is no other JAX GPU route |
| GPU compiler and FMA setting | XLA GPU (LLVM NVPTX → PTX → ptxas from the `nvidia-cuda-nvcc` wheel), XLA's default FMA behaviour (not forbidden) |
| CUDA version needed | `jax[cuda13]==0.12.1`: CUDA 13.5 user-space libraries from pip wheels (cuDNN 9.29, cuBLAS 13.11, ptxas 13.5). Driver only, no CUDA Toolkit. A CUDA 13 driver (R580 or later) is needed; minor-version compatibility lets 13.5 wheels run on a 13.0 driver. If that fails on the laptop's driver, `PILOT_JAX_CUDA=cuda12 ./setup.sh` installs `jax[cuda12]==0.12.1` (CUDA 12.9 wheels), which a CUDA 13 driver also runs |
| `pow` used | XLA's `pow` (CPU: LLVM's expansion; GPU: libdevice), after CPython's `float_pow` special cases written out with `where`; float32 `pow` in the f32 build |
| how the code is produced | generator writing Python source (one function per body, SSA temporaries), then traced by JAX and compiled by XLA. Generated lines: MYGA 2,403, ULSG ~2,200, VA ~6,900 per precision |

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

MEASURED_SECTIONS
