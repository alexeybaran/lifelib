# Why route b (ILGPU) float64 is about 10 times slower than route a (CUDA C++)

Laptop: RTX 3070 Laptop GPU (sm_86, 40 SMs, float64 at 1/64 of the float32 rate), on mains, Best performance overlay.
Software: ILGPU and ILGPU.Algorithms 1.5.3, .NET 10, CuPy with NVRTC 13.5.

Unless a row says otherwise, every time is:
- kernel time for MYGA, 100,000 policies, best of 3 after a warm-up;
- at route b's fixed chunk of 65536 policies, so 2 launches of the main kernel and 2 of the reduction.

Raw outputs, scripts and one diff per experiment are in `results-windows/ilgpu-f64/`:
- `experiments.jsonl` has every route b run;
- `route_a/*.json` has the route a runs;
- `patches/*.diff` has every change to the generated or host C#.

## Conclusion

1. **Cause.** In float64, `Math.Pow`, `Math.Exp` and `Math.Log` compile to ILGPU.Algorithms' software routines, which are iterative hyperbolic-rotation loops. One `pow` costs 18.6 ns of whole-GPU time, against 0.67 ns for CUDA's libdevice `pow`, 28 times as much. MYGA makes 6.1 pow calls per policy-month.
2. **Size of each contribution** (MYGA f64, 4.43 s):
   - software pow: about 3.98 s, or 90%;
   - on-device reduction: 0.23 s, or 5%, and route a has the same reduction;
   - exact rounding: 0 s (ULSG);
   - harness and chunking: none at equal chunk size;
   - ILGPU optimisation settings: none.
3. **Best route b float64 time against route a**, with ILGPU linked to libdevice from NVIDIA's `nvidia-nvvm` pip wheel (no CUDA Toolkit) and pow hoisting. All results pass the checker.

   | model | route b best | route a | difference |
   |---|---|---|---|
   | MYGA | 0.405 s | 0.394 s | +3% |
   | ULSG | 0.358 s | 0.440 s | −19% |
   | VA (libdevice only) | 1.106 s | 0.935 s | +18%, cause not found |

## 1. Baseline (reproduced)

`results-windows/ilgpu-f64/baseline/`, the runner as shipped, MYGA, 100,000 policies:

| route | float64 | float32 |
|---|---|---|
| a (CUDA C++, NVRTC), calibrated chunk 43776 | 0.433 s, pass | 0.075 s |
| b (ILGPU), chunk 65536 | 4.531 s, pass (max rel 1.7e-13) | 0.126 s |
| b / a | 10.5× | 1.7× |

The gap appears almost entirely in float64.

## 2. Harness check

- **Code reading** (`gpu/ilgpu/Program.cs`, `gpu/runtime/kernel.cuh`, `gpu/gpu_routes.py`):
  - Both routes load the kernel once, outside the timed loop.
  - Both allocate device buffers once.
  - Both launch one main kernel and one reduction kernel per chunk, with 128 threads per block, one thread per policy, and the month loop inside the kernel.
  - Both synchronise before the clock stops.
  - Neither recompiles or reallocates per launch.
- **Measured at the same chunk size**:

  | chunk | launches | route a f64 | route b f64 | b / a | route a f32 |
  |---|---|---|---|---|---|
  | 65536 | 2 | 0.394 s | 4.435 s | 11.3× | 0.075 s |
  | 43776 | 3 | 0.429 s | 4.767 s | 11.1× | 0.079 s |
  | 11136 | 9 | 0.646 s | 6.696 s | 10.4× | 0.101 s |

- **Verdict:** the harness is not the cause. The ratio holds at every chunk size, and both routes slow down the same way as chunks get smaller. Route b's fixed chunk of 65536 is, if anything, the better one.

## 3. Ablations (route b, MYGA, chunk 65536)

These are experiments: each breaks the model on purpose, so the "check" column only says whether totals still match.

| variant | what it changes | f64 | f32 | check |
|---|---|---|---|---|
| copy | unchanged copy of the generated sources | 4.435 s | 0.126 s | pass |
| nopow | `Powc(a, b)` → `a * b` (a cheap expression) | 0.217 s | 0.116 s | fail; error flags differ, so control flow changes |
| noround | `RoundN` → plain cast (ULSG; MYGA has no RoundN) | 3.423 s vs 3.412 s (ULSG copy) | – | fail |
| noreduce | warp shuffle, shared memory and barriers removed | 4.209 s | 0.103 s | fail |
| nopow + noreduce | both | 0.172 s | 0.093 s | fail |
| exp, log | no direct calls in any model; they appear only inside the software pow | – | – | – |
| other ILGPU.Algorithms calls | the PTX shows only the pow, exp and log family (section 5) | – | – | – |

Removing pow takes float64 from 4.435 s to 0.217 s. Route a with the same change goes from 0.394 s to 0.153 s, so pow costs route a 0.24 s and route b 4.2 s.

Confirmation on the other models (chunk 65536, f64):

| model | route b copy | route b nopow | route b noreduce | route a as run | route a nopow |
|---|---|---|---|---|---|
| MYGA | 4.435 | 0.217 | 4.209 | 0.394 | 0.153 |
| ULSG | 3.412 | 0.242 | 3.149 | 0.440 | 0.223 |
| VA | 4.029 | 0.963 | 3.949 | 0.935 | 0.785 |

## 4. Call counts per policy-month

These come from route a instrumented with atomic counters (`scripts/count_calls.py`, `call_counts.json`), on the timing books in float64. `Powc` is a library `pow` call after Python's special cases.

| model | Pow | of which library pow | RoundN | DivF | FloorDivF | exp, log (direct) |
|---|---|---|---|---|---|---|
| MYGA | 6.14 | 6.11 | 0 | 1.14 | 0 | 0 |
| ULSG | 4.01 | 3.98 | 0.34 | 3.06 | 0 | 0 |
| VA | 2.95 | 2.31 | 0 | 4.08 | 0.10 | 0 |

Consistency check for MYGA:
- about 433 months per policy × 100,000 policies × 6.1 library pow ≈ 264 million pow calls;
- at the measured 18.6 ns of GPU time each, that is ≈ 4.9 s, the same size as the 4.4 s kernel;
- at libdevice's 0.67 ns it is ≈ 0.18 s.

## 5. Micro-benchmarks

Each test runs 4,194,304 threads, each doing N iterations of one operation, best of 5 after a warm-up. The figure is GPU time divided by (threads × iterations), in ns per operation. The test files are `scripts/micro/Micro.cs` and `scripts/micro_cuda.py`; the outputs are in `micro/`.

| operation | route a f64 | route b f64 | route b f64 + libdevice | route a f32 | route b f32 |
|---|---|---|---|---|---|
| pow(x, 1/12) | 0.675 | **18.61** | 0.666 | 0.0088 | 0.0149 |
| exp | 0.146 | **6.24** | 0.146 | 0.0022 | 0.0018 |
| log | 0.257 | **6.19** | 0.248 | 0.0039 | 0.0017 |
| division | 0.0874 | 0.0879 | 0.0874 | 0.0021 | 0.0022 |
| multiply-add | 0.0153 | 0.0077 | 0.0077 | 0.00026 | 0.00052 |
| ring of 16 in thread-local memory, load and store | 0.0205 | 0.0228 | 0.0228 | 0.0044 | 0.0061 |

- In float64, route b's pow is 28× route a's, exp 43× and log 24×.
- Division, multiply-add and thread-local ring traffic are at parity. Route b's `LocalMemory` ring costs the same as route a's local array.
- With libdevice, route b matches route a for every operation.
- In float32, route b maps `MathF.Pow` to the hardware `ex2`/`lg2` approximations (section 6), which is why the float32 gap is small.
- Inputs are random in both routes but come from different generators, so the sample outputs are not comparable between routes.

## 6. PTX comparison (MYGA)

Files:
- route b: `route_b_ptx/` (the main kernel);
- route a: `route_a/route_a_*.ptx` (NVRTC, the runner's options, compute_86);
- statistics: `ptx_stats*.txt` (`scripts/ptx_stats.py`; static counts, not executed counts).

| | route a f64 | route b f64 | route b f64 + libdevice | route a f32 | route b f32 |
|---|---|---|---|---|---|
| PTX functions | 3 | 7 | 5 | 2 | 1 |
| instructions | 6,160 | 12,411 | 7,828 | 5,875 | 9,186 |
| `call` | 10 | **863** | 54 | 0 | 0 |
| f64 fma | 39 | **0** | 42 | – | – |
| 64-bit integer arithmetic | 954 | 1,189 | 955 | 798 | 903 |
| `trap` (bounds or assertion checks) | 0 | 0 | 0 | 0 | 0 |
| pow implementation | `__nv_pow` (libdevice) | `RotateHyperbolicIterations`, `VectorHyperbolicIterations`, `Next…HyperbolicIteration`, `MatrixMultiplyHyperbolic`, `Exp`: 141 references | `__nv_pow` (26 references) | `powf` inlined (no `ex2`/`lg2`) | hardware approximations: 21 `ex2`, 20 `lg2` |

- **Software maths:** route b's float64 kernel calls ILGPU.Algorithms' iterative hyperbolic routines. There are 863 calls in the PTX, each iteration step being a separate function with parameters passed through `.param` space. The routines contain no fma. This is the software math the brief asked about.
- **64-bit integer arithmetic:** comparable between routes (954 against 1,189; 955 with libdevice).
- **Spills and bounds checks:** no `trap`, so there are no bounds checks or assertions in the release build. Static counts of local loads cannot be compared directly: route a's NVRTC PTX keeps the state in local arrays and leaves promotion to ptxas. Route a's kernel uses 220 registers and 752 bytes of local memory in f64.
- **Optimisation level:** route b uses `OptimizationLevel.O2` (ILGPU's highest) with `MathMode.Default`. `--ptx` mode in `Program.cs` (and so `check_ilgpu_ptx.py`) builds a standalone `PTXBackend` with no libdevice. Its output equals the accelerator's own PTX without libdevice (byte-identical for MYGA), but it does not show the effect of libdevice. The libdevice PTX above was taken from the accelerator's backend (experiment `*_ptxacc`).

## 7. Fixes

A fix counts only if float64 passes the model's checker. Float32 "fail" in these tables is the known float32 tolerance result that route a shares (REPORT-WINDOWS.md, "float32 materiality"). It is not caused by the fixes.

### a. ILGPU settings (experiments; not proposed)

| variant | MYGA f64 | check | MYGA f32 | VA f64 |
|---|---|---|---|---|
| as shipped (O2, MathMode.Default) | 4.435 s | pass | 0.126 s | 4.029 s |
| `Inlining(InliningMode.Aggressive)` | 4.355 s | pass | 0.125 s | 4.004 s |
| `MathMode.Fast` | 4.363 s | **fail** (max rel 1.2e-4) | 0.123 s | – |
| libdevice + aggressive inlining | 0.463 s | pass | 0.127 s | 1.104 s |

- O2 is already ILGPU's highest optimisation level.
- The release build is already used (`Optimize=true`, no `trap` in the PTX).
- None of these settings moves the time beyond noise.
- `MathMode.Fast` fails the checker.

### b. Library pow: libdevice (proposed fix)

- **Can ILGPU 1.5.3 link libdevice?** Yes: `ContextBuilder.LibDevice(nvvmDllPath, libDeviceBcPath)`. ILGPU then compiles `Math.Pow`, `Exp`, `Log` and the rest through libdevice with NVVM.
- **What it needs:** NVVM (`nvvm64_40_0.dll`) and `libdevice.10.bc`. NVIDIA's pip wheel `nvidia-nvvm==13.5.79`, the same CUDA version as the NVRTC already used by route a, provides both. No CUDA Toolkit install and no administrator rights were needed.
- **The change:** two lines in `Program.cs`. They are in `patches/*_libdevice.diff`; the paths come from `PILOT_NVVM` and `PILOT_LIBDEVICE`.

| model | f64 before | f64 with libdevice | check (max rel) | f32 before / after | route a f64 |
|---|---|---|---|---|---|
| MYGA | 4.435 s | **0.459 s** | pass (9.1e-15, was 1.7e-13) | 0.126 / 0.126 s | 0.394 s |
| ULSG | 3.412 s | **0.413 s** | pass (1.4e-14, was 4.8e-14) | 0.128 / 0.128 s | 0.440 s |
| VA | 4.029 s | **1.106 s** | pass (8.6e-15, was 6.7e-14) | 0.673 / 0.671 s | 0.935 s |

- Float64 accuracy also improves. The relative errors are now the same as route a's (MYGA 9.1e-15 on both routes), because both use the same libdevice pow.
- Kernel load time does not grow (MYGA 2.4 s, against 3.5–3.8 s without libdevice).

### c. Pow not repeated where its arguments do not change (proposed generator change)

Two kinds of pow call are recomputed every month although their arguments do not change:
- `(1 + gmir) ** (1/12)` in MYGA's `prem_accum_gmir_pp`, where `gmir` is a schedule constant (`s.k_gmir`, set once per policy);
- `inflation_factor(t) = 1.025 ** (t // 12)` in MYGA and ULSG, which changes once a year.

The patch caches them in the state, with the same `Py.Pow` and the same arguments, so the results are bit-identical: the max rel is unchanged. There are no formula changes. The diffs are in `patches/*hoist*.diff`.

| model | software pow | + hoist | libdevice | libdevice + hoist | check |
|---|---|---|---|---|---|
| MYGA | 4.435 s | 3.048 s | 0.459 s | **0.405 s** | pass |
| ULSG | 3.412 s | 2.441 s | 0.413 s | **0.358 s** | pass |

### d. Native rounding (allowed by the person; timed, not needed for speed)

This replaces Python's exact `round(x, n)` with ILGPU's `Math.Round(x * 10^n) / 10^n` (round half to even).

| model | as shipped | native round | libdevice | libdevice + native round | check |
|---|---|---|---|---|---|
| ULSG f64 | 3.412 s | 3.519 s | 0.413 s | 0.413 s | pass, max rel unchanged |

It passes, but it buys nothing measurable: ULSG makes 0.34 RoundN calls per policy-month, and the `noround` ablation shows rounding costs nothing either. Keep the exact round.

### Which changes are which

- **Proposed fixes:** libdevice (`*_libdevice.diff`) and pow hoisting (`*hoist*.diff`; the generator should emit this).
- **Allowed but not proposed:** native round (`*native_round.diff`).
- **Experiments only:** nopow, noround, noreduce, nopow_noreduce, inline_aggressive, math_fast, ptxacc.

All changes were made to copies under `gpu/build-run/exp/`. The shipped generator, runtime, checker and expected results are untouched.

## 8. What remains (VA)

With libdevice, VA's route b float64 is 1.106 s against route a's 0.935 s.

VA's gap is not about pow:
- in float32 route b takes 0.673 s against 0.336 s, twice as long;
- with pow removed, 0.963 s against 0.785 s.

The static PTX for VA float32 shows route b with:
- 28.5k instructions against 21.8k;
- 4,798 compare (`setp`) instructions against 2,715;
- 903 selects against 186.

So the ILGPU code for VA's 43 division sites and its branchy month functions (`Month`, `Month0`, `Month1`) is larger. Aggressive inlining did not change it (1.104 s). This was not isolated within the time limit. A per-function ablation of VA's `Month0` and `Month1`, or reading the SASS (`cuobjdump`, which needs the CUDA Toolkit), would be the next step.

## 9. What a .NET back end should do differently

1. **Link libdevice whenever float64 maths is used.** Without it, ILGPU.Algorithms' float64 `Pow`, `Exp` and `Log` are 25–45 times slower than CUDA's. With it, they match CUDA exactly, in time and in result.
   - The `nvidia-nvvm` pip wheel is enough.
   - The host should find NVVM and libdevice at start-up, and refuse float64 runs, or warn loudly, if they are missing, rather than silently falling back to the software routines.
2. **Dump PTX from the accelerator's own backend** (with the context's libdevice settings), not from a standalone `PTXBackend`. Otherwise the PTX check does not show the code that actually runs.
3. **In the generator, do not recompute pure functions of schedule constants inside the month loop.** Compute them once per policy, or once per change of an integer argument such as `t // 12`. This saves 12–15% even with libdevice, and helps any back end.
4. **Keep `MathMode.Default` and the exact rounding.** The fast math mode fails the checker and gives no speed. Exact rounding costs nothing measurable.
5. **Keep the fixed chunk of 65536 and the on-device reduction.** Neither is a route b problem.
