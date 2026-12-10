# julia: back-end report

"cloud" = the agent's machine (4 cores, no GPU). Laptop numbers come from the runner later.

## Summary

- **No GPU execution was done in the cloud.**
- What is delivered:
  - **loop form:** MYGA, ULSG, VA in `f64`, `f32` and `mixed`, from `schedule/<model>.json` only;
  - **GPU form:** the native route, CUDA.jl kernels written in Julia, generated from the same schedule, in `f64`,
    `f32` and `mixed`. It was compiled to PTX and assembled to a cubin for sm_86 here, and its per-thread code was
    run on the CPU with the kernel's blocks, lanes and addition order;
  - **missing:** any execution on a GPU (`gpu-run` is written but has never run).
  - **stage 2 (DV01, nested valuation level):** done; see "Stage 2" at the end.
  - **FMA:** contraction is CUDA.jl's default (on) in the GPU kernels and Julia's default (none) in the CPU
    loop, as spec section 6a allows. See the change note below.
- Three things to know about Julia's GPU route:
  1. **One source for CPU and GPU.** The generator writes one Julia module per model and precision. Its functions
     (`constants`, `month`, one function per cell) are the CPU loop form, the per-thread code of the CUDA.jl
     kernel, and the kernel's CPU emulation. No CUDA C++ is involved.
  2. **FMA contraction is the platforms' default.** CUDA.jl contracts multiply-adds into FMAs in the kernels
     (its NVPTX back end does, as nvcc does). Julia's CPU code has none. So the GPU form's f64 differs from
     the CPU loop in more last bits than libdevice's maths alone would cause (to be seen on the laptop).
  3. **Compile time is the cost.** The kernels are large (PTX of several MB: every cell function is inlined into
     the month loop). CUDA.jl compiles them in each process at the first launch (`compile_s`), measured apart.

## Tool chain

| item | value |
|---|---|
| language and version | Julia 1.13.4 (official archive, sha256 pinned in `setup.sh`), LLVM 20.1.8 |
| CPU compiler / JIT and flags (FMA contraction, fast-math) | Julia JIT, `-O3`. No FMA contraction: Julia emits none without `muladd`/`@fastmath`, and the generated code uses neither. No fast-math |
| parallel mechanism for W workers | Julia threads (`julia -t W`): W tasks take tasks of `clamp(ceil(N/(8W)), 64, 4096)` consecutive policies from a `Threads.Atomic` counter. Each worker has its own scratch state and totals; worker totals are added in worker order. W = 1: a plain loop, no tasks |
| GPU route | **native**: CUDA.jl 6.6.0 (GPUCompiler, LLVM NVPTX back end). Chosen because it is maintained, it is Julia's standard GPU stack, it needs only the driver (no Toolkit: CUDA 13.0 runtime and compiler come as artifacts), and it supports sm_86 and float64 |
| GPU compiler (to PTX / cubin) and FMA setting | GPUCompiler to PTX 9.0 for sm_86; ptxas (CUDA 13.0 artifact) to the cubin. FMA contraction **as CUDA.jl ships it: on** (spec 6a). A probe kernel `a*b + c` compiles to `fma`. No fast-math |
| CUDA version needed; driver-only or Toolkit | driver only (CUDA 13 driver). CUDA 13.0 runtime/compiler artifacts are pinned in `LocalPreferences.toml`. They are pinned rather than chosen by driver detection, so the same artifacts are used here (no driver) and on the laptop |
| `pow` used (CPU, GPU) | CPU: Julia's own `^` (Base.Math, not the C library), after CPython's special cases. GPU: libdevice `__nv_pow` / `__nv_powf` through CUDA.jl, after the same special cases. `round_n`: native, x·10ⁿ rounded to nearest even, then divided by 10ⁿ in binary64 (owner's rule 1: no exact decimal emulation) |
| how the code is produced and its size | `src/gen.jl` (generator, about 430 lines) writes Julia source text: one `@inline` function per constant, month cell, pure and keyed function; a constants record (`struct K`, immutable, rebuilt as each constant is computed); `constants` (per policy) and `month` (per month). Generated source: MYGA about 2,050 lines, ULSG about 1,900, VA about 4,700 per precision (`build/<model>/model_<prec>.jl`). Runtime built-ins `src/runtime.jl` (about 180 lines) |

## Correctness (cloud)

The checker's line is `within tolerance / values`, with the bit-equal count. "GPU (CPU execution)" means the
kernel's per-thread code (the generated `constants`/`month` functions, the same methods the CUDA.jl kernel
calls) run on the CPU. It ran with blocks of 128, lanes, the 16-8-4-2-1 shuffle tree, warps in order, blocks in
order, the reduce step, and a book materialised one row per policy (`gpu-check-cpu`).

| model | check | result |
|---|---|---|
| MYGA | loop f64 shipped / timing 1w / timing 4w | PASS / PASS / PASS (shipped: 110880/110880 within tolerance, 84698 bit-equal) |
| MYGA | GPU f64 (CPU execution), shipped / timing | 110880/110880 (84698 bit-equal), 7920/7920 (2958 bit-equal); max rel 9.8e-14 / 1.7e-13 |
| MYGA | GPU f32 and mixed (CPU execution), largest relative difference to the shipped f64 reference | 1.4e-4 (shipped and timing) |
| ULSG | loop f64 shipped / timing 1w / timing 4w | PASS / PASS / PASS (shipped: 102195/102195, 96168 bit-equal) |
| ULSG | GPU f64 (CPU execution), shipped / timing | 102195/102195 (96168 bit-equal), 11355/11355 (6199); max rel 1.1e-13 / 1.2e-13 |
| ULSG | GPU f32 / mixed (CPU execution), largest relative difference | f32 4.0e-2 shipped, 5.3e-3 timing; mixed 1.3e-2 shipped, 6.3e-4 timing (per value; the precision test below is the measure) |
| VA | loop f64 shipped / timing 1w / timing 4w | PASS / PASS / PASS (shipped: 338100/338100, 289835 bit-equal) |
| VA | GPU f64 (CPU execution), shipped / timing | 338100/338100 (289835 bit-equal), 14700/14700 (3505); max rel 1.2e-12 / 2.2e-13 |
| VA | GPU f32 and mixed (CPU execution), largest relative difference | 2.6e-2 shipped, 2.4e-2 timing (per value) |
| MYGA | loop, book of 100,000 policies, 4 workers | totals within 4.2e-13 (relative) of the shipped results scaled by repetition |

No error flag was set on any book. Not bit-equal in f64: Julia's `pow` (Base.Math) and the native `round_n`
differ from CPython's in the last bit on some values; everything is within the checker's tolerance.

**Against the reference interpreter's own f32 / mixed** (`interp.py --prec`, shipped book). The loop and the
kernel's CPU execution give identical per-policy values:

| model | bit-equal | largest difference / quantity's peak |
|---|---|---|
| MYGA f32, mixed | 84.0% | 5.2e-6 |
| ULSG f32, mixed | 90.5% | 9.0e-6 |
| VA f32, mixed | 83.8% | 1.3e-5 |

This is wider than the interpreter's 7e-8 against route a's float32 kernel. The likely cause is `pow` in
binary32: Julia's `Float32 ^ Float32` is computed through binary64 and rounded, while NumPy uses `powf`; on the
GPU, libdevice's `powf` is used. A smaller cause is the native `round_n`. The precision test's worst values are
the same as the interpreter's (table below), except test (ii), where the summation and `pow` differences show.

## Precision test (`backends/precision/precision_check.py`, f32 and mixed against our own f64)

"GPU" = the GPU form executed on the CPU (no GPU here). Both books, worst value of each test.

| model | form | variant | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result | interpreter (PRECISION.md) |
|---|---|---|---|---|---|---|---|---|
| MYGA | loop | f32 | 1.40e-4 (`mva_pp`) | 9.43e-6 (`claims_maturity`) | 2.14e-5 (`mva_pp`) | 0 | PASS | PASS (8.18e-6 on (ii)) |
| MYGA | loop | mixed (= f32) | 1.40e-4 | 9.43e-6 | 2.14e-5 | 0 | PASS | PASS |
| MYGA | GPU | f32 | 1.40e-4 | 9.43e-6 | 2.14e-5 | 0 | PASS | PASS |
| MYGA | GPU | mixed | 1.40e-4 | 9.43e-6 | 2.14e-5 | 0 | PASS | PASS |
| ULSG | loop | f32 | 4.95e-4 (`sg_pp`) | 3.50e-6 (`claims_lapse`) | **4.82e-3** (`sg_pp`, policy 2, month 731) | 0 | **FAIL** | FAIL (iii) 4.82e-3 |
| ULSG | loop | mixed `{sg_rate_mth}` | 1.21e-4 (`av_pp`) | 3.50e-6 | 1.29e-4 (`sg_pp`) | 0 | PASS | PASS (1.29e-4) |
| ULSG | GPU | f32 | 4.95e-4 | 3.50e-6 | **4.82e-3** | 0 | **FAIL** | FAIL (iii) 4.82e-3 |
| ULSG | GPU | mixed | 1.21e-4 | 3.50e-6 | 1.29e-4 | 0 | PASS | PASS |
| VA | loop | f32 | 1.35e-4 (`withdrawals`) | 3.95e-6 (`net_cf`) | 1.79e-5 (`sa_pp_1`) | 0 | PASS | PASS (4.39e-6 on (ii)) |
| VA | loop | mixed (= f32) | 1.35e-4 | 3.95e-6 | 1.79e-5 | 0 | PASS | PASS |
| VA | GPU | f32 | 1.35e-4 | 3.95e-6 | 1.79e-5 | 0 | PASS | PASS |
| VA | GPU | mixed | 1.35e-4 | 3.95e-6 | 1.79e-5 | 0 | PASS | PASS |

**MYGA test (ii) is close to its limit:** `claims_maturity` 9.43e-6 against 1e-5 (the interpreter: 8.18e-6).
PRECISION.md predicted this ("a platform whose float32 pow or summation differs could cross it"). It passes
here; on the GPU, libdevice's `powf` replaces Julia's, so the laptop run may move it either way. The double sets
and thresholds are unchanged.

## Verification without a GPU (`gpu-check-cpu`)

For every model and precision (9 runs), all checks `ok`:
- **PTX for sm_86 and a cubin.** GPUCompiler compiled both kernels to PTX 9.0 for sm_86. CUDA.jl's compiler
  configuration was given `arch = sm_86`, so no driver is queried. CUDA 13.0's ptxas (artifact) assembled them
  (`--verbose`):

  | model | precision | policy kernel: registers | stack frame | spills (store/load) | PTX size |
  |---|---|---|---|---|---|
  | MYGA | f64 | 225 | 624 B | 0 / 0 | 4.7 MB |
  | MYGA | f32, mixed | 202 | 624 B | 0 / 0 | 4.7 MB |
  | ULSG | f64 | 226 | 648 B | 0 / 0 | 2.3 MB |
  | ULSG | f32, mixed | 178 | 648 B | 0 / 0 | 2.3 MB |
  | VA | f64 | 255 | 1000 B | 104 / 112 B | 1.4 MB |
  | VA | f32, mixed | 254 | 896 B | 0 / 0 | 1.3 MB |

  The reduce kernel uses 38 registers and has no stack.
- **FMA contraction as shipped (information).** A probe kernel `a*b + c` compiles to `fma` in both precisions.
  The policy kernels' PTX holds, for example, 229 `fma.rn` for MYGA f32. ptxas may fuse the remaining
  `mul`/`add` too.
- **CPU execution of the kernel's per-thread code**, shipped and timing books: results above. The f64 output
  passes the checkers; f32 and mixed went into the precision test.
- **Not verified before the laptop:**
  - the host path of `gpu-run`: upload, `@cuda` launches, the `Adapt` rule turning the context of `CuArray`s
    into device arrays, atomics, chunk calibration, timings, copy-back;
  - libdevice's results: `__nv_pow`/`__nv_powf` against Julia's `^` (expected last-bit differences in f64,
    within tolerance);
  - the warp shuffles on real hardware (the CPU execution imitates them);
  - kernel compile time on the laptop (`compile_s`).

## Timings (cloud CPU only; the laptop table comes from the runner)

Loop form, timing book, best of 3 after one warm-up run. Julia threads on 4 cores. `warm` = the first run,
including Julia's JIT compile of the generated code.

| model | book | precision | loop 1 worker s | loop 4 workers s | policies/s (4w) | first run s (1w) |
|---|---|---|---|---|---|---|
| MYGA | timing (11,200) | f64 | 0.696 | 0.180 | 62,283 | 2.25 |
| MYGA | timing | f32 | 0.668 | 0.192 | 58,304 | 2.11 |
| MYGA | timing | mixed | 0.658 | 0.168 | 66,484 | 2.27 |
| ULSG | timing (9,000) | f64 | 0.545 | 0.160 | 56,250 | 1.38 |
| ULSG | timing | f32 | 0.510 | 0.137 | 65,698 | 1.32 |
| ULSG | timing | mixed | 0.527 | 0.133 | 67,592 | 1.28 |
| VA | timing (6,647) | f64 | 0.701 | 0.190 | 35,024 | 7.00 |
| VA | timing | f32 | 0.719 | 0.193 | 34,479 | 6.92 |
| VA | timing | mixed | 0.708 | 0.197 | 33,801 | 7.06 |

**Single precision gains nothing on the CPU** (within ±5%). The loop form is scalar code per policy. Its month
step is a long chain of dependent scalar operations, so there is nothing for wider vectors to work on. Single
precision could help on the CPU only with several policies per vector lane (a different loop shape), which the
task's C#-shaped loop form does not have.

Generation (`generate_s`) is about 4 s per model and precision (the schedule JSON parse dominates). `loop-build`
compiles one policy in about 2 s (MYGA); `gpu-build` (generate + PTX) about 3–7 s.

## Device memory per policy

| model | precision | book data per policy | scratch per thread (rings, caches, flags) | partials per block of 128 | shared tables |
|---|---|---|---|---|---|
| MYGA | f64 | 320 B | 472 B | 63,360 B (495 B/policy) | 5 KB |
| MYGA | f32, mixed | 248 B | 284 B | 63,360 B | 2.6 KB |
| ULSG | f64 | 224 B | 752 B | 90,840 B (710 B/policy) | 4.7 KB |
| ULSG | f32, mixed | 172 B | 408 B | 90,840 B | 2.5 KB |
| VA | f64 | 432 B | 3,232 B | 117,600 B (919 B/policy) | 2.0 MB |
| VA | f32, mixed | 316 B | 1,928 B | 117,600 B | 1.0 MB |

- The rings, the caches of cached pure functions and the error flags are kept in a thread-strided device
  buffer (`slot × C + thread`), allocated once per chunk capacity C. This is not stack local memory.
- The constants record and the month cells' current values are locals (registers or the stack frame above).
- Largest chunk: 262,144 policies. That is about 1.3 GB for VA f64 with partials and scratch, about 0.6 GB for
  VA f32; the book data scale with N.

## Differences from BACKEND-TASK.md and why

- **`pow` and `round_n` are native** (owner's rule 1). `round_n` is x·10ⁿ rounded to nearest even, then divided
  by 10ⁿ; it is used twice, both in MYGA. CPython's `float_pow` special cases (0 to a negative power, negative
  base) are kept because they set the POW flag. Julia's `^` would throw on a negative base, which a kernel
  cannot do. Floor division and modulo of i64 are exact; f64 ones follow CPython's algorithm with the native
  `rem`/`floor`.
- **GPU state.** Rings and caches are in a thread-strided global buffer, not a thread-local array. Julia has no
  fixed-size mutable local array that is guaranteed to stay off the heap in a kernel; this layout has the same
  coalesced access pattern as CUDA local memory. `MVector` was not used for that reason.
- **Delivery folder.** The coordinator assembles it into lifelib. In the toolkit repository it is at
  `pilot/julia/gpu-backend/julia/`, because this pilot may write only under `pilot/julia/`.
- **`loop-build` / `gpu-build` do not leave a compiled artifact.** Julia compiles in each process. `build_s` is
  the JIT compile of one policy (loop) or the PTX compile (GPU), and the run's `warmup_s` / `compile_s` include
  the process's own compile.
- **Chunking.** For the shipped book the chunk is the whole book (as the reference does). For other books it
  follows the 8,192-policy calibration rule.

## Open points for the coordinator

1. **`gpu-run` has never executed.** The first laptop run is its first test. If it fails, the most likely
   places are the `Adapt` rule for the context struct (`src/gpu.jl`) and the atomics on `Int64`.
2. **FMA.** CUDA.jl's default contraction is used (an earlier version of this back end redefined a GPUCompiler
   function to turn it off; removed on the coordinator's instruction).
3. **Compile time.** The MYGA kernel's PTX is 4.7 MB because every cell function is inlined into the month
   loop. The first launch (`compile_s`) will take tens of seconds on the laptop. It is measured apart, as
   specified.
4. **Stage 2 (DV01 levels).** Done (section "Stage 2" below).
5. **Pinned CUDA 13.0 artifacts.** CUDA.jl would otherwise pick the toolkit from the driver. Pinning makes the
   cloud check and the laptop use the same compiler. A CUDA 13 driver runs 13.0 code.

## Commands' JSON (cloud)

Representative lines; `results/` holds every command's JSON from the cloud runs.

```
{"best_s":0.177319513,"book":"timing","command":"loop-run","error":null,"errors":{"first_cell_id":null,"first_policy":null,"flags":0,"policies":0},"model":"va","ok":true,"out":"/tmp/claude-0/s/746397928509/scratchpad/g/loop_va_f64_timing_4/va_totals.bin","platform":"julia","policies":6647,"policies_per_s":37486.004148906046,"precision":"f64","runs_s":[0.180126096,0.180277306,0.177319513],"toolchain":"Julia 1.13.4 (LLVM 20.1.8), JIT; no FMA contraction (Julia emits none without muladd/@fastmath), no fast-math; workers = Julia threads (-t W), tasks from an atomic counter","warmup_s":6.141907201,"workers":4}

{"checks": [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (2346823 bytes) and assembled by ptxas to a cubin: policy_kernel: 648 bytes sta ...", "ok": true, "what": "ptx-sm_86"}, {"detail": "probe kernel a*b+c: Float32: mul.rn+add.rn, Float64: mul.rn+add.rn; policy kernel PTX: 0 mul/add/sub without a rounding modifier (fusable by ptxas), 166 fma.rn  ...", "ok": true, "what": "fma-contraction"}, {"detail": "kernel per-thread code on the CPU (blocks of 128, warp-shuffle tree, warps and blocks in order), shipped book (9 policies, 0.9 s): 85336/102195 within the check ...", "ok": null, "what": "cpu-execution-shipped"}, {"detail": "kernel per-thread code on the CPU (blocks of 128, warp-shuffle tree, warps and blocks in order), timing book (9000 policies, 21.5 s): 6448/11355 within the chec ...", "ok": null, "what": "cpu-execution-timing"}], "command": "gpu-check-cpu", "error": null, "model": "ulsg", "note": "No GPU execution was done in the cloud", "ok": true, "platform": "julia", "precision": "mixed"}
{"command": "gpu-run", "error": "no usable CUDA device (CUDA.functional() == false)", "model": "myga", "ok": false, "platform": "julia"}
```

`run.sh` commands, `setup.sh` and the folder layout: `src/gen.jl` (generator), `src/runtime.jl` (built-ins),
`src/loop.jl` (CPU loop driver), `src/gpu.jl` (kernels, device driver, CPU execution of the kernel), `src/ptx.jl`
(device-free PTX/cubin), `src/host.jl` (data layout, outputs), `src/cli.jl`.

---

# Stage 2: DV01 (nested valuation level)

## Summary

- **No GPU execution was done in the cloud.**
- **Delivered:**
  - **CPU loop form:** f64, f32, mixed. f64 passes `check_outputs.py` on shipped and twins1050, 1 and 4 workers.
  - **GPU form, native CUDA.jl, the prescribed mapping:**
    - a policy kernel captures the imports;
    - an item kernel runs one thread per (valuation item, policy), item-major, with block-partial float64
      reductions of liability_pv and of the base items' net_cf;
    - a reduce kernel adds the blocks;
    - the report is made on the host.

    Compiled to PTX and a cubin for sm_86 here. The per-thread code of both kernels was executed on the CPU in
    the kernels' order, and its f64 output passes the checker on both books.
  - **DV01's double set:** 21 variables, found with this back end (below).
- **Generator changes:**
  - the level's `month.start` (the loop, the ring slots and the `hist` checks count from it);
  - item parameters and imports as ordinary fields, held in the thread's scratch and set through generated
    setters;
  - a Julia port of `reference/precision.py`'s annotation, so that a double set can be chosen
    (`PILOT_DOUBLE`, or `double.json`);
  - nothing model-specific.
- **Inputs:** `models/dv01/inputs/` must exist. It is made by the package's own `python3
  models/dv01/make_inputs.py`, which is not kept in the repository. On the laptop the runner, or a manual run,
  must make it first.

## Correctness (cloud)

| check | result |
|---|---|
| loop f64 shipped, 1w / 4w | PASS / PASS: liability_pv 546/546 within tolerance (142 bit-equal), dv01 36/36, cs01 36/36 |
| loop f64 twins1050, 1w / 4w | PASS / PASS: liability_pv 40,950/40,950, dv01 36/36, cs01 36/36 |
| GPU f64 (CPU execution of both kernels) shipped / twins1050 | PASS / PASS |
| book of 28,000 policies (n mod 14), 4 workers | liability_pv identical to the shipped rows repeated |

- **Not bit-equal:** native `pow` and the native rounding (spec 6a) move some values in the last bit. dv01 on
  twins1050 is within the checker's tolerance (max abs 2.7e-7).
- **dv01 and cs01 written by the GPU form** follow spec section 10, step 4. dv01 and cs01's base come from the
  copied-back per-policy liability_pv, summed on the host in index order. cs01's cash flows come from the device
  reduction.
- **The device-reduced dv01** (blocks of 128, warp tree) differs from the index-order dv01 by up to 3.4e-6
  absolute on twins1050. That is above the checker's 1e-6 + 1e-9·|dv01|, because dv01 is a small difference of
  two large sums. It is reported in the JSON (`dv01_device_reduction_max_diff`), not written to the output files.

## Double set (mixed): 21 variables

The schedule's `precision.double` is empty for DV01. This back end reads `double.json` for its mixed build.

**Method:** `find_double_set.py`'s `--prune` method, run with this back end's own CPU loop in mixed precision and
`precision_check.py dv01` on the shipped book.
- Start from every floating variable of both levels: 92 names, including the data fields. That build equals f64
  exactly.
- Drop groups: the data fields, the policy level's outputs, the constants. All three were droppable.
- Then drop single variables greedily, with a second pass. The second pass dropped one more,
  `pols_decr_MATURITY`.
- The result was confirmed on twins1050.
- Logs: `results/dv01/prune_*`. About 160 trials.

**f32 alone fails badly**, in both forms:

| book | liability_pv per policy | liability_pv totals | dv01 per close and key | cs01 per close and key | dv01 per policy |
|---|---|---|---|---|---|
| shipped | 3.12e-5 | 2.17e-6 | 6.60e-2 | 3.14e-1 | 1.02e-1 |
| twins1050 | 3.12e-5 | 2.34e-5 | 1.19e-1 | 8.76e-1 | 1.02e-1 |

The limits are 1e-5, 1e-5, 1e-3, 1e-3, 1e-3. The reference interpreter's f32 on shipped gave 3.10e-5, 2.09e-6,
7.33e-2, 3.05e-1, 1.03e-1.

**Mixed with the set passes**, in both forms:

| book | liability_pv per policy | liability_pv totals | dv01 per close and key | cs01 per close and key | dv01 per policy |
|---|---|---|---|---|---|
| shipped | 2.19e-7 | 4.69e-8 | 1.30e-4 | 1.25e-6 | 9.09e-4 |
| twins1050 | 2.19e-7 | 1.77e-7 | 4.52e-4 | 4.71e-6 | 9.09e-4 |

**The tight test is dv01 per policy:** 9.09e-4 against 1e-3.

**The set:** `av_pp, claim_pp_LAPSE, claims_ALL, claims_LAPSE, credit_rate, credit_rate_mth, lapse_rate,
lapse_rate_mth, mkt_base_price, mkt_price, net_cf, pols_decr_LAPSE, pols_if_at_BEF_DECR, pols_if_at_BEF_LAPSE,
pols_if_at_BEF_NB, pols_lapse, pv_acc, surr_benefit_pp, surr_value_pp, wd_payment_pp, withdrawals`.

**Why.**
- dv01 is PV(base curve) − PV(shocked curve) per policy, a difference of about 1e-5 to 1e-4 of the PV. Anything
  that has the same value in the base and shocked items cancels exactly in single precision. That covers data,
  constants, imports, mortality and the policy level, which is why all of them were dropped.
- Anything whose value depends on the curve must be double. Otherwise the two items round independently, and
  binary32's 6e-8 relative error, compounded over up to 495 months, is the size of the difference itself.
- The shocked market rate reaches the cash flows through the credited rate (account value, surrender values,
  withdrawals) and the dynamic lapse (the in-force chain). Hence the four groups:
  1. **Discounting:** `pv_acc` (an accumulator over the projection; PRECISION.md rule 4); `mkt_price` and
     `mkt_base_price` (the shocked price `(base^(−12/tenor) + bump)^(−tenor/12)` adds a basis point to an annual
     factor near 1; rule 1).
  2. **Credited rate and account:** `credit_rate`, `credit_rate_mth` (a monthly rate from an annual one, near
     1; rule 1); `av_pp` (a compounding balance; rule 2).
  3. **Lapse and in-force:** `lapse_rate`, `lapse_rate_mth` (rule 1); `pols_if_at_BEF_NB`,
     `pols_if_at_BEF_DECR`, `pols_if_at_BEF_LAPSE`, `pols_lapse`, `pols_decr_LAPSE` (the in-force chain that the
     shocked lapse drives).
  4. **Cash flows into the PV:** `surr_value_pp`, `surr_benefit_pp`, `claim_pp_LAPSE`, `claims_LAPSE`,
     `wd_payment_pp`, `withdrawals`, `claims_ALL`, `net_cf`.

**Evidence per member.** The worst failing test when that member alone is dropped from the final set (second
pass, shipped book):

| member dropped | worst failing test |
|---|---|
| `av_pp` | dv01 per policy 9.23e-03 |
| `claim_pp_LAPSE` | dv01 per policy 2.28e-03 |
| `claims_ALL` | dv01 per policy 1.80e-03 |
| `claims_LAPSE` | dv01 per policy 2.97e-03 |
| `credit_rate` | dv01 per policy 1.10e-01 |
| `credit_rate_mth` | dv01 per policy 1.10e-01 |
| `lapse_rate` | dv01 per policy 5.62e-03 |
| `lapse_rate_mth` | dv01 per policy 5.43e-02 |
| `mkt_base_price` | dv01 per close and key 4.78e-02 |
| `mkt_price` | dv01 per close and key 4.40e-02 |
| `net_cf` | dv01 per policy 4.33e-03 |
| `pols_decr_LAPSE` | dv01 per policy 2.68e-03 |
| `pols_if_at_BEF_DECR` | dv01 per policy 1.99e-03 |
| `pols_if_at_BEF_LAPSE` | dv01 per policy 3.18e-03 |
| `pols_if_at_BEF_NB` | dv01 per policy 6.05e-02 |
| `pols_lapse` | dv01 per policy 2.68e-03 |
| `pv_acc` | cs01 per close and key 3.28e-01 |
| `surr_benefit_pp` | dv01 per policy 2.28e-03 |
| `surr_value_pp` | dv01 per policy 2.28e-03 |
| `wd_payment_pp` | dv01 per policy 1.54e-03 |
| `withdrawals` | dv01 per policy 1.54e-03 |

The set is minimal for this greedy order: no single member can be dropped. It is not proven to be the smallest
possible set; another drop order could find a different minimal set.

## Cost of mixed against all-single (cloud CPU loop, twins1050, best of 3)

| precision | 1 worker s | 4 workers s |
|---|---|---|
| f64 | 3.348 | 0.934 |
| f32 | 3.092 | 0.804 |
| mixed (21 doubles) | 3.604 | 0.957 |

- **On the CPU, mixed is about 17% slower than f32** (1 worker; 19% on 4 workers) **and no faster than f64.** The
  conversions between the two precisions cost more than single precision saves in this scalar loop.
- **On the GPU the cost shows in registers.** Item kernel: f32 144, mixed 222, f64 230 registers, all with a
  416-byte stack and no spills. Mixed occupancy will be close to f64's. The laptop timings will tell.

## GPU form (checked without a GPU)

| precision | policy kernel: registers / stack / spills | item kernel: registers / stack / spills | PTX |
|---|---|---|---|
| f64 | 174 / 200 B / 0 | 230 / 416 B / 0 | 4.9 MB |
| f32 | 128 / 200 B / 0 | 144 / 416 B / 0 | 5.0 MB |
| mixed | 164 / 200 B / 0 | 222 / 416 B / 0 | 5.0 MB |

- **FMA contraction**: CUDA.jl's default (on): 91 `fma.rn` in the f64 kernels.
- **Chunk:** 4,096 policies for the first calibration. For books above 8,192 policies, 8,192 are timed and the
  chunk is scaled to about 0.25 s per launch, within [1,024, 262,144].
- **Launches:** 3 per chunk (policy, item, reduce).

## Laptop book and device memory

- **Larger book: 70,000 policies** (`./run.sh loop-run dv01 70000 8 f64 OUT`; policy n = shipped n mod 14).
- **Basis:** this cloud machine runs f64 on 4 workers at **1,313 policies/s** (28,000 policies in 21.3 s, Xeon
  2.3 GHz, 4 cores). That is 21 s at 4 workers here. The laptop's 8 threads should be 2.5 to 5 times this
  machine's 4 workers, which gives 11 to 21 s.
- **If the laptop is outside 10–20 s**, scale N by (15 s ÷ the measured time), keeping N a multiple of 14.

**Device memory per policy, with its 39 items:**

| precision | per policy of the book (both levels' data rows, 39 liability_pv) | per policy of a chunk (policy scratch, 39 item scratches, imports, partials) | shared tables |
|---|---|---|---|
| f64 | 528 B (112 + 104 + 312) | 8,217 B (128 + 39 × 168 + 72 + 1,465) | 395 KB |
| f32 | 484 B (88 + 84 + 312) | 5,509 B (72 + 39 × 100 + 72 + 1,465) | 198 KB |
| mixed | 484 B | 6,789 B (104 + 39 × 132 + 72 + 1,465) | 198 KB |

- 70,000 policies in one chunk (f64): about 37 MB of book and 575 MB of chunk memory.
- The largest chunk (262,144) would need 2.1 GB in f64.

---

# Changes after the coordinator's notes (02:22 UTC)

## 1. FMA patch removed

- `src/nofma.jl` is deleted: CUDA.jl is used as shipped. Contraction is on in the GPU kernels (a probe kernel
  `a*b + c` compiles to `fma`) and absent in the CPU loop (Julia's default).
- After the change, `gpu-check-cpu` passes for all 9 single-level runs and for DV01 f64.
- The precision tests are **unchanged**, including MYGA's test (ii) at 9.43e-6. The reason: the GPU form's
  precision tests here run on the kernels' **CPU execution**, which does not go through the GPU compiler.
  Contraction's effect on the GPU results can only be measured on the laptop.

## 2. Kernel size and compile time

Compile times were already small. Before (every generated body `@inline`) against after trying Julia's own
inlining decisions (`PILOT_GEN_INLINE=auto`), f32, cloud:

| model | inlining | policy kernel PTX | GPUCompiler (Julia → PTX) | ptxas | registers | stack |
|---|---|---|---|---|---|---|
| MYGA | forced (default) | 4.6 MB | 2.4 s | 0.7 s | 198 | 624 B |
| MYGA | Julia decides | 3.2 MB | 2.1 s | 0.5 s | 168 | 1,248 B |
| VA | forced (default) | 1.3 MB | 6.1 s | 1.6 s | 254 | 896 B |
| VA | Julia decides | 9.2 MB | 3.7 s | 2.1 s | 127 | 2,008 B |

- Leaving inlining to Julia saves about 0.5 to 2 s of compile.
- It doubles the stack (cell functions become real calls passing the context and constants through local
  memory). For VA the PTX grows to 9.2 MB.
- **Kept the forced inlining.** It is the faster kernel, and its compile is a few seconds.
- The switch stays available (`PILOT_GEN_INLINE=auto`) for the laptop to compare.
- The large PTX of MYGA is mostly the many small inlined cells.

## 3. False sharing (CPU loop)

- **Not present.** Each worker's scratch state (rings, caches, flags) is allocated by the worker task itself,
  from Julia's per-thread allocation pools. Its totals are its own array of at least 23 KB. The shared
  per-worker result record is written only on an error.
- **1-to-4-worker speed-ups (cloud, 4 cores, timing book):**
  - MYGA: 3.87× (f64), 3.48× (f32), 3.92× (mixed)
  - ULSG: 3.41×, 3.72×, 3.96×
  - VA: 3.69×, 3.73×, 3.59×
  - DV01 twins1050: 3.58× (f64)
- No change was needed.

## 4. Double sets

- **Rule change:** sets are published in the schedule; back ends do not search.
- `double.json` is removed, so DV01's mixed build now uses the schedule's set: empty on the 1 bp schedule, so
  mixed = f32 there.
- The 21-variable 1 bp search above was finished before the rule arrived. It is kept as a record only.
- All-single on the 1 bp schedule fails as reported (dv01 6.6e-2, cs01 3.1e-1 of the book total).
- **Shock size:** the generator takes it from the schedule, as a literal in the formulas' nodes. Nothing in
  this back end's code depends on it.
- **DV01 on the GPU:** the checked dv01 is computed from the copied-back per-policy values in index order. The
  device block-order totals differ by up to 3.4e-6 absolute (about 5e-8 of the book totals), far inside the
  precision threshold of 1e-3.

---

# Native data layer connected (owner: "Connect native data layers, leave ESG generation out")

## The command

`./run.sh data-prep MODEL OUT`, with MODEL = myga | ulsg | va | dv01.
- **What it runs:** the Julia data layer of task P2, copied into this folder as `src/data/datalib.jl` plus one
  builder per model (`src/data/{myga,ulsg,va}.jl`).
- **What it reads:** the stored model folder `lifelib/libraries/uslib/products/<product>/<MODEL>/` and its CSVs
  (or `PILOT_MODEL_DIR`). These are identical to the pilot-package copies.
- **What it writes:** `OUT/data.json` and `OUT/data/NAME.bin` (float64/int64, column-major), with every input
  field the schedule names, under the schedule's names, types and shapes. It checks each field against the
  schedule: present, dtype, shape, and scalars equal to the schedule's values.
- **No Python** at prepare or run time: shown by running `data-prep` and `loop-run` with a PATH that has no
  Python.

`loop-run`, `gpu-run` and `gpu-check-cpu` now read the prepared folder:
- the one `data-prep` recorded in `build/data_<model>.path`, or `PILOT_DATA=<folder>`;
- `PILOT_DATA=legacy` selects the old prepared folder, for comparison only;
- without prepared data a run fails with a message to run `data-prep` first. **The runner must call
  `data-prep` before the loop and GPU commands.**

## Equal to the old data (`results/data_prep/dataprep_compare.txt`)

| model | schedule fields | equal to the old folder | max \|difference\| |
|---|---|---|---|
| MYGA | 56 | 56 | 0 |
| ULSG | 43 | 43 | 0 |
| VA | 70 | 70 | 0 |

- Arrays are byte- or value-identical, including the NaN padding of ragged tables; scalars equal the schedule's.
- The MYGA shipped results on the prepared data are byte-identical to those on the old folder.

## Checks on the prepared data

- **Loop f64**, shipped and timing book, 1 and 4 workers, MYGA, ULSG, VA: all **PASS**.
- **GPU f64**, CPU execution of the kernels, shipped and timing book, MYGA, ULSG, VA: all **PASS**.
- **DV01 loop f64**, shipped and twins1050, 1 and 4 workers, no Python on PATH: all **PASS**.
- **DV01 GPU f64** (CPU execution): **PASS**.

## Prepare time (cloud)

| model | in-process | whole command (including Julia start and JSON) |
|---|---|---|
| MYGA | 2.65 s | 5.6 s |
| ULSG | 2.49 s | 5.4 s |
| VA | 3.38 s | 6.3 s |
| DV01 | 2.57 s | 5.5 s |

## DV01: which fields come from where

- **From the data layer (25):** the MYGA builder produces them, and they are byte-identical to the DV01 inputs:
  `age_at_entry, av_pp_init, credit_rate_init, declared_rate_initial, duration_mth, gmir, guar_period,
  is_annual_redeclare, is_rollover, mort_age_firsts, mort_age_lasts, mort_schedule, mort_table_array, point_id,
  policy_count, premium, premium_tax_rate, surr_charge_age_cap_array, surr_charge_age_cap_first,
  surr_charge_age_cap_last, surr_charge_array, surr_charge_last_years, wd_amount_array, wd_last_mth,
  wd_schedule_number`.
- **Shipped files (2):** copied from the pilot's original `round2/pilot-inputs/dv01`:
  - `esg_P`: the ESG price table. No ESG scenarios are generated.
  - `shock_key_months`: the key-rate shock months.

  So DV01 no longer needs `models/dv01/make_inputs.py` (Python) either.
- **Set at run time, no file (5):** the item parameters `valuation_month`, `shock` and the imports
  `imp_av_pp_open`, `imp_credit_rate_open`, `imp_pols_if_open`.

---

# DV01 at 25 bp (`MODEL=dv01_25bp`, the scored DV01; lifelib 1773674)

- **No code change** was needed for the shock: the generator takes the bump literal from the schedule. The
  command entry now treats any schedule with `levels` as a nested model, so `dv01` and `dv01_25bp` share every
  path.
- **`data-prep dv01_25bp`:** the same 25 fields from the data layer as `dv01`. `esg_P` and `shock_key_months` stay
  shipped (`round2/pilot-inputs/dv01`); 2.85 s in process.
- **Checker:** `reference/dv01_25bp_expected/check_outputs.py`.

| check | result |
|---|---|
| loop f64 shipped, 1w / 4w | PASS / PASS |
| loop f64 twins1050, 1w / 4w | PASS / PASS (liability_pv 40,950/40,950, dv01 36/36 with max abs 2.5e-7, cs01 36/36) |
| GPU f64, CPU execution of the policy, item and reduce kernels, shipped / twins1050 | PASS / PASS |
| GPU kernels for sm_86 | PTX + cubin; item kernel 230 registers, 416-byte stack, no spills |

- **The checked dv01 on the GPU** is the index-order sum of the copied-back per-policy liability_pv.
- **The device-order totals** (blocks of 128, warp tree) differ from it by at most 3.2e-6 absolute on twins1050.
  That is at most 9.6e-9 relative to the smallest |dv01| value (331), and 3.0e-10 for cs01: far inside the
  precision threshold of 1e-3.
- **Timings** (cloud, f64, twins1050): 3.40 s on 1 worker, 0.90 s on 4. The same as at 1 bp, since only a literal
  changes.
- **Mixed and the precision test: held.** The double set published in 1773674 (11 names) and the thresholds are
  provisional. When the final commit arrives, mixed will be built with the published set, without any search.

---

# Published double sets (lifelib b1cb970): mixed builds and precision tests

- **Rebuilt from the schedules.** Mixed uses each schedule's `precision.double`:
  - MYGA: {credit_rate, credit_rate_mth};
  - ULSG: {sg_rate_mth};
  - VA: none;
  - dv01_25bp: 9 names in both levels.
- **No search.** The updated `precision_check.py` and `thresholds.json` were used, with the owner's key-rate rule
  for DV01.
- **"GPU (CPU exec)"** = the GPU form's per-thread code executed on the CPU in the kernels' order. Its values
  equal the loop form's in every case.
- **Every published set passes.**

Each test is given as its worst value and, in brackets, the ratio of that value to its limit. MYGA, ULSG and VA:
shipped and timing books. For tests (i) and (ii), which run on both books, the larger value of the two is shown:

| model | variant | result | worst ratio | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete |
|---|---|---|---|---|---|---|---|
| MYGA | f32 | PASS | 0.94 | 1.40e-4 (0.14) | 9.43e-6 (0.94) | 2.14e-5 (0.02) | 0 |
| MYGA | mixed | PASS | **0.30** | 1.27e-4 (0.13) | 3.02e-6 (0.30) | 2.12e-5 (0.02) | 0 |
| ULSG | f32 | FAIL | 4.82 | 4.95e-4 (0.49) | 3.50e-6 (0.35) | **4.82e-3 (4.82)** | 0 |
| ULSG | mixed | PASS | **0.35** | 1.21e-4 (0.12) | 3.50e-6 (0.35) | 1.29e-4 (0.13) | 0 |
| VA | f32 = mixed | PASS | **0.40** | 1.35e-4 (0.14) | 3.95e-6 (0.40) | 1.79e-5 (0.02) | 0 |

dv01_25bp, shipped / twins1050:

| variant | book | result | worst ratio | liability_pv per policy | liability_pv totals | (a) key-rate dv01 | (b) close total | (c) per-policy key-rate | (d) cs01 |
|---|---|---|---|---|---|---|---|---|---|
| f32 | shipped | FAIL | 77.5 | 3.25e-5 (3.25) | 2.62e-6 (0.26) | 7.67e-5 (0.08) | 2.06e-4 (0.21) | **7.75e-2 (77.5)** | **1.26e-2 (12.6)** |
| f32 | twins1050 | FAIL | 35.3 | 3.25e-5 (3.25) | 2.48e-5 (2.48) | 9.48e-5 (0.09) | 3.41e-4 (0.34) | 1.45e-4 (0.15) | **3.53e-2 (35.3)** |
| mixed | shipped | PASS | **0.32** | 1.07e-6 (0.11) | 5.97e-8 (0.01) | 4.55e-6 (0.00) | 9.15e-6 (0.01) | 3.18e-4 (0.32) | 1.38e-6 (0.00) |
| mixed | twins1050 | PASS | **0.11** | 1.07e-6 (0.11) | 8.70e-7 (0.09) | 6.36e-6 (0.01) | 1.26e-5 (0.01) | 7.14e-6 (0.01) | 8.59e-6 (0.01) |

The reference interpreter's worst ratios (mixed; VA f32) were MYGA 0.30, ULSG 0.30, VA 0.44, dv01_25bp 0.30.
This back end gives 0.30, 0.35, 0.40, 0.32: the same margins within the `pow` and summation differences.

## Loop times (cloud, best of 3 after a warm-up; MYGA timing book of 11,200, dv01_25bp twins1050)

| model | precision | 1 worker | 4 workers |
|---|---|---|---|
| MYGA | f64 | 0.682 s | 0.178 s |
| MYGA | f32 | 0.631 s | 0.183 s |
| MYGA | mixed | 0.711 s | 0.178–0.257 s |
| dv01_25bp | f64 | 3.402 s | 0.905 s |
| dv01_25bp | f32 | 3.028 s | 0.816 s |
| dv01_25bp | mixed | 3.427 s | 0.947 s |

- **4-worker variation:** this shared cloud machine varies by up to 40% between processes on 4 workers. Three
  processes of MYGA mixed gave best 0.257, 0.223 and 0.178 s; f64 0.178 and 0.197 s.
- **On the CPU:** f32 gains about 7–11% over f64 on 1 worker. Mixed costs about as much as f64, or a few
  percent more: the conversions cancel what single precision saves in a scalar loop.
- **The GPU figures come from the laptop.**

---

# DV01 precision target changed (lifelib 45dcb40): totals at time 0 within 0.5%

- **dv01_25bp:** `precision.double` is empty in both levels, so mixed = f32. Rebuilt; f64 and f32 checks and
  `gpu-check-cpu` pass.
- **Scored values, f32 against f64** (loop form and GPU form on the CPU give identical values):

| book | total DV01 at time 0 | total CS01 at time 0 | result |
|---|---|---|---|
| shipped | 6.04e-5 (ratio 0.012) | 6.58e-4 (ratio 0.132) | PASS |
| twins1050 | 6.63e-5 (ratio 0.013) | 9.16e-5 (ratio 0.018) | PASS |

- The reference interpreter gave DV01 0.007 / 0.012 and CS01 0.137 / 0.024 (shipped / twins1050).
- **Information lines** (earlier limits; `results/dv01_25bp_target/prec.txt`): liability_pv per policy 3.25×,
  per-policy key-rate dv01 77.5× (shipped) / 0.15× (twins1050), cs01 per key 12.6× / 35.3×, total CS01 over all
  closes 2.0× / 1.8×.
  - The per-policy figure is large only on shipped, whose rows 7 to 13 (absent from twins1050, which repeats
    rows 0 to 6) include small total DV01s.
  - The per-key cs01 relative errors are large where single cs01 values are small.
  - Neither looks like an error in this back end.

---

# Runner dry-run fix (05:22 UTC)

- **Fixed:** `./run.sh loop-build dv01_25bp|dv01 f64|f32` failed ("internal: a nested model goes through
  nested_model"). loop_build had no nested branch. It now generates and loads both levels and JIT-compiles one
  policy with its 39 items (about 1.8 s).
- **Added:** the device block-order DV01 and CS01 totals are written as files too, `dv01_device.bin` and
  `cs01_device.bin`, in the same layout as `dv01.bin` and `cs01.bin`. Both `gpu-run` and `gpu-check-cpu` (its
  CPU execution) write them. The checked `dv01.bin` remains the index-order sum of the copied-back per-policy
  liability_pv.
- **Runner** (`backends/runner/run_platforms.py --stage quick --cpu-only --platforms julia`, lifelib 50d5dc6,
  cloud, system python3 with numpy 2.5.3): all pass. The output is in `results/runner_quick/`.

| part | result |
|---|---|
| data-prep | 4/4 ok |
| loop f64 (timing books, twins1050) | 4/4 pass |
| gpu-check-cpu | 8/8 ok |
| precision, mixed (main variant) | 4/4 pass |
| precision, f32 | 6/6 pass |
| total | 10.9 min |

---

# Prepared: `expm1` and `log1p` node kinds (coordinator's heads-up, 10:49 UTC)

- **Generator:** `{"op": "expm1"|"log1p", "x": ...}` → `pyexpm1(x)` / `pylog1p(x)` at the node's precision. They
  are added to the annotation's arithmetic operations, so precision is taken from the operand. The report is not
  changed yet.
- **CPU:** Julia's own `Base.expm1` / `Base.log1p`, stable near 0. Checked against BigFloat
  (`tools/check_expm1_log1p.jl`): at 247 points from ±1e-30 to 30, both are correctly rounded in Float64 and
  Float32.
- **GPU:** CUDA.jl overrides them with libdevice's `__nv_expm1` / `__nv_expm1f` and `__nv_log1p` / `__nv_log1pf`.
  NVIDIA documents these as accurate to 1 ulp (an expm1 and log1p, not exp − 1). A kernel using both compiles to
  PTX and assembles with ptxas for sm_86, in both precisions. Accuracy on the device is not measured: no GPU.
- **Domain:** `log1p(x)` for x < −1 returns NaN instead of throwing (a kernel cannot throw). The spec text will
  say whether a flag is wanted.

---

# After the precision study (lifelib 8bd26eb)

**1. Regenerated** from the new schedules: the converter's stable forms (`expm1`, `log1p`, `A + A*r`, `A - A*q`).
- `expm1` and `log1p` give the native result and set no flag (a01b7a0): `log1p(−1)` = −infinity,
  `log1p(x < −1)` = NaN, `expm1` overflow = +infinity.
- The subtree `A` of `A + A*r` is evaluated twice, as the schedule writes it. This was not optimised: the old
  and new MYGA schedules take the same time side by side (0.95–0.99 s, 1 worker).

**2. CS01 by one route** in both the loop report and the device-totals report:
`cs01 = Σ_j cf[m][j] · (P_k − P_base)`, with the prices in the build's precision and the difference and the sum in
binary64.

**3. Scored DV01 = `dv01` (1 bp)**, checked with `reference/dv01_expected/check_outputs.py`. `dv01_25bp` keeps
working.

**4. f64 and f32 only.** Every published set is empty, so a `mixed` command builds the f32 code.

**5. Float64 work out of the f32 kernels.** Both are the rule since a01b7a0. The switches remain only for comparison (`PILOT_F32_REDUCE=0`, `PILOT_ROUND_F64=1` restore the earlier behaviour).
- **(a) `PILOT_F32_REDUCE=1`:** in the f32 build, the month step returns its quantities in binary32. Integer
  quantities are exact up to 2^24; the models' are small statuses and flags. The per-thread value, the warp tree
  and the four warp-order adds are float32. The block sum becomes float64 once per block, quantity and month,
  when its partial is written. Partials, the reduce kernel and the totals stay float64. The same applies to
  DV01's per-item liability_pv block sums and net_cf partials. The CPU loop widens each value to float64 when it
  adds it to the totals.
- **(b) `PILOT_ROUND_F64=0`:** `round(x, n)` and `round(x)` compute in the build's precision. In f32 that is
  `rint(x·10ⁿ)/10ⁿ` in binary32, with 10ⁿ exact up to n = 10.

Float64 instructions in the f32 kernels' PTX (`src/ptx.jl` `PTXCount`). "Month body" is a probe kernel holding
exactly one iteration of the month loop: the month step, the warp tree and the partial write. "Outside" is the
whole kernel minus the body:

| model | before (5a off, 5b off): whole / month body / outside | after (defaults): whole / month body / outside |
|---|---|---|
| MYGA policy kernel | 40 / 40 / 0 | **1 / 1 / 0** (the one `cvt.f64.f32` of the partial) |
| ULSG policy kernel | 71 / 71 / 0 | **1 / 1 / 0** |
| VA policy kernel | 43 / 43 / 0 | **1 / 1 / 0** |
| DV01 item kernel | 26 | 9 (imports set from float64 once per thread, the item's liability_pv written as float64, the two partial conversions) |
| DV01 policy kernel | 5 | 9 (the captured imports widened from binary32 once per close) |

- The reduce kernels are float64 by design (10 instructions).
- **The f32 maths functions** (`powf`, `expm1f`, `log1pf`, from libdevice) use no float64 instruction (probe
  kernel: 0).
- Before the change, the remaining float64 in the month body was each quantity's float64 widening and its
  masking select (MYGA: 17 `cvt.f64.f32` and 15 `selp.f64`).

**6. Results** (`results/precision_study/`):
- **f64 checkers:** all **PASS**, loop and GPU form (CPU execution), for MYGA, ULSG and VA (shipped and timing)
  and for dv01 (shipped and twins1050).
- **f32 precision tests:** all **PASS**. The worst scored ratio is identical for the loop and for the GPU form
  with 5a on or off; the reference interpreter's is in brackets:
  - MYGA **0.127** (0.127);
  - ULSG **0.129** (0.129);
  - VA **0.291** (0.291);
  - dv01 total DV01 at time 0: **0.374** shipped (0.368), **0.406** twins1050;
  - dv01 total CS01 at time 0: 0.011 / 0.005.
- **5a's effect:** within the scored tests it is visible only in the timing-book totals.
  - MYGA (ii): 5.98e-7 → 5.83e-7.
  - ULSG (i): 3.48e-5 → 3.59e-5.
  - DV01's checked values come from the per-policy liability_pv summed on the host, which 5a does not touch.
- **DV01's device-order totals** (`dv01_device.bin`, `cs01_device.bin`, written by `gpu-check-cpu` and
  `gpu-run`), f32 against the f64 index-order reference:
  - total DV01 at time 0: 0.429 (shipped) and 0.411 (twins1050) of the 0.5% limit with 5a on; 0.374 and 0.406
    with 5a off;
  - total CS01: 0.011 and 0.005.
  - With 5a off the f32 device order equals the index order exactly, because float32 values summed in float64
    are exact here. With 5a on the device total moves by 2.8e-4 (shipped) and 2.6e-5 (twins1050) relative to
    the index order.
- **Information line (c), per-policy key-rate dv01,** is 1152× its earlier limit on shipped at 1 bp: a policy
  with a tiny total DV01. Information only.

**Loop times** (cloud, best of 3; timing books, dv01 twins1050):

| model | f64 1w | f64 4w | f32 1w | f32 4w |
|---|---|---|---|---|
| MYGA | 0.937 | 0.252 | 0.849 | 0.237 |
| ULSG | 0.769 | 0.194 | 0.708 | 0.194 |
| VA | 1.122 | 0.260 | 1.072 | 0.279 |
| dv01 | 4.454 | 1.217 | 4.056 | 1.100 |

This session's machine (restarted at 11:03) runs about 35% slower than this morning's: the same old MYGA
schedule took 0.95–0.99 s now against 0.68–0.70 s then. Compare times within this table only.
