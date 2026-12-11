# Mojo: back-end report

"cloud" means the agent's machine: 4 CPU cores and **no GPU**. "laptop" means the runner's results, filled in later.

## Summary

- **No GPU execution was done in the cloud.** Every GPU number in this report comes from the kernel's code run on
  the CPU, or from the compiler and `ptxas`. None comes from a device.
- **Latest:** the speed round, the alignment round (R1 to R5) and lifelib a01b7a0; see those sections below.
- **What is delivered.** All priority steps 1 to 7 are done for MYGA, ULSG and VA. Stage 2 (DV01) is done
  too: its own section at the end, "Stage 2: DV01".
  - **CPU loop form** (`loop-build`, `loop-run`), generated from `schedule/<model>.json`:
    - MYGA, ULSG and VA in f64, f32 and mixed;
    - f64 is **bit-equal** to the shipped references on every shipped book and on every one-worker timing book;
    - any N policies (100,000 and 1,000,000 were run).
  - **GPU form** (`gpu-build`, `gpu-run`, `gpu-check-cpu`):
    - route **native**: Mojo kernels from MAX 26.7.0's `max.gpu`, compiled by the same `mojo build` for
      `nvidia:sm_86`;
    - all three models in f64, f32 and mixed;
    - checked without a GPU: PTX for sm_86, assembled by `ptxas`, and the kernel's code run on the CPU through the
      same blocks, shuffle tree and block order.
  - **Precision test** against our own f64, both forms: the same PASS/FAIL as the reference interpreter in every case.
    - ULSG f32 fails (iii) at 4.82e-3, as the interpreter does.
    - ULSG mixed `{sg_rate_mth}` passes at 1.29e-4.
    - MYGA and VA pass in f32 and mixed.
  - **Missing:** every measurement on the GPU, which the laptop run will give.
- **Three things to know about Mojo's GPU route:**
  1. **The GPU library is the MAX package.** `max.gpu` lives in MAX (`max-core==26.7.0`, which requires exactly
     `mojo-compiler==1.2.0`), not in the `mojo` wheel. MAX ships its own, newer Mojo standard library, so the code
     is written for that library: `Array` in place of `InlineArray`, and pointer fields with an untracked origin.
  2. **There is no accurate pow on the GPU.**
     - Mojo's `**` is inaccurate. Measured on the CPU against glibc: worst relative error 2.8e-10 in f64 and 2.1e-5
       in f32. In f32 that alone could break MYGA's (ii) margin.
     - `libdevice` is not linked: an `external_call["__nv_pow"]` stays an unresolved `.extern` in the PTX.
     - The back end therefore uses its own pow, written in Mojo (`rt/rt.mojo`):
       - `pow_dd`: double-double log and exp, float64, 1.1e-15 relative to glibc's `pow` in the worst case;
       - `pow_r`: plain float64, then rounded once to float32; within 1 ulp of glibc's `powf`.
  3. **FMA contraction is controllable.** With `--fp-mode contract=off`, the PTX has 0 `fma.rn` instructions; all
     arithmetic is `mul.rn`/`add.rn`, which `ptxas` does not fuse. Mojo's default is `contract=fast`.
     Since the alignment round, both forms use the default `contract=fast` (owner's R1, and R2), so the PTX has
     `fma.rn`.

## Laptop investigation tools (ULSG and DV01 fail on the RTX 3070; MYGA passes)

Nothing here changes a default. The device runs of 6f81a68f stand as they are until these switches have been run.
- **`PILOT_GPU_CONTRACT=off`** (gpu-build, gpu-mathtest): the GPU form built with `--fp-mode contract=off`. The
  build result's `fp` field says which.
- **`PILOT_GPU_MATHGUARD=1`**: contraction stays on for the model code. The exact products of the double-double and
  float-float maths (`rt`: `_two_prod`, `_tp32`) become explicit `mul.rn.f64` / `mul.rn.f32` (inline PTX) on the
  device, which neither LLVM nor ptxas fuses into a later add (DV01 f64 PTX: 126 `mul.rn.f64` against 6).
  - Mojo has no per-function contraction control: `--fp-mode` applies to the whole build. So this is the
    per-function protection.
  - Only a multiply feeding an add can be fused. In the maths functions the one place where fusion breaks an
    assumption is the rounded product of an exact product being reused. Elsewhere (Horner steps, Cody-Waite with
    exact constants) fusion is harmless or more accurate, and at most one ulp is at stake there.
- **`./run.sh gpu-mathtest PREC [run|emu]`**: pow (through `py_pow`, the models' path), expm1 and log1p in the
  build's precision, one thread per argument, against the host C library in float64.
  - Arguments: every pow/expm1/log1p call traced in the reference interpreter on the four shipped books, up to
    1,000 per function and model (`tools/math_args.json`), plus a grid over each model's traced range (pow 25 x 60,
    expm1/log1p 2,000 points). In all: 10,000 pow, 12,001 expm1, 12,000 log1p.
  - Prints, per function: the worst relative error, the same in units of 2^-53 (f64) / 2^-24 (f32), the count above
    4 units, and the argument.
  - It runs in about 0.01 s after its build. On the CPU here (`emu`), with or without either switch: f64 pow 1.98,
    expm1 2.00, log1p 1.99 units; f32 pow 7.7 (at a subnormal float32 result), expm1 1.99, log1p 1.93.
- **Out-of-bounds write in DV01's item kernel: fixed, but latent for these schedules.**
  - For a base item, thread 0 wrote `cfb[t0]` for t0 up to Lmax + DMAX − 1, which could pass `V.T − 1`. The write
    (kernel and CPU execution) is now guarded by `t0 < V.T`.
  - The item level has DMAX = 0, and its L is clamped to V.T = 600 (HORIZON), so the loop never passed the slot.
    The CPU outputs are bit-identical before and after, and the CPU check passes in f64 and f32.
  - So this is not the cause of DV01's failure on the device.
- **Same pattern checked elsewhere:**
  - single-level kernel: the partials are written only for tq < T; per-policy outputs and discrete cells only for
    t < L, and L <= T (HORIZON clamp);
  - DV01 policy kernel: writes only its import block (NCL x TOPNQ per policy).
  - No other write past a slot.
- **`gpu-mathtest` also compares the device with the CPU execution** of the same functions (`device_vs_cpu`: how
  many results differ in any bit, and the largest relative difference). The CPU execution passes ULSG, so a device
  result differing in the last bit at ULSG's COI-rate sites would move a `round_n` tie that the CPU checks cannot
  see.
- **`tools/cmp_runs.py MODEL DIR_A DIR_B`**: where two runs part, per quantity (policies, first month), or for DV01
  per file and per (close, curve) item. Meant for the device output against `gpu-check-cpu`'s output
  (`build/check/MODEL/PREC`).

## Speed round (owner decision e4f91ce6: the execution as fast as the platform allows)

Evidence: `results/cloud/speed/`.
- Commits: step 1 ecf38ac2, step 2 493439bf, step 3 73b6c6f0 (reverted in the final commit).
- Method: profile with callgrind on an x86-64-v3 build (valgrind cannot decode AVX-512; `perf` is not installed).
  A/B on the timing book (twins1050 for DV01) against a frozen copy of the previous state, interleaved A B A B,
  best of 5 passes per run. W1 runs are pinned to one core.

**Profile, CPU loop f64 (share of instructions)**

| model | generated model code | rt helpers | glibc pow | glibc log1p + expm1 |
|---|---|---|---|---|
| MYGA | 41% | 21% | 18% (incl. wrapper) | 15% |
| DV01 | 36% (valuation level) | 24% | 24% | 12% |
| VA | 69% | 14% | 5% | 6% |

- The model code is spread thinly over many small cells, with no hot line above 1%.
- In the rt helpers the largest items are the Python index check (`ixc`, about 8% in DV01), pow's special cases,
  and Python integer `//` and `%`. The divisors are the literal 12, which LLVM already turns into multiplies.
- Own `pow_dd` with fma against glibc `pow` on this CPU: 39–42 ns against 17–18 ns per call. So the loop form keeps
  libm.

**Changes kept**
1. **GPU maths: exact products by `fma`** (`_two_prod`, `_tp32`: the error term from one fused multiply-add instead
   of Dekker's split; exact either way).
   - Accuracy is unchanged (`tools/acc_pow_dd.mojo`, `acc_expm1_log1p`, `acc_f32`): pow_dd 4.9e-15 worst (near
     the subnormal range), expm1/log1p_dd 2.2e-16, powf/expm1f/log1pf_ff 1.0 ulp.
   - Instructions per kernel (`tools/ptx_count.py`), before → after; arithmetic is f64 in the f64 build and f32 in
     the f32 build:

     | model | f64 build: all / f64 arithmetic | f32 build: all / f32 arithmetic |
     |---|---|---|
     | MYGA | 6880 / 1813 → 6493 / 1430 | 6502 / 1923 → 5960 / 1390 |
     | ULSG | 3269 / 685 → 3124 / 547 | 2831 / 667 → 2680 / 525 |
     | VA | 17095 / 1094 → 16969 / 982 | 16572 / 1107 → 16420 / 965 |
     | DV01 policy kernel | 2498 / 1081 → 2225 / 834 | 2596 / 1164 → 2224 / 814 |
     | DV01 item kernel | 7013 / 2886 → 6421 / 2310 | 7275 / 3160 → 6395 / 2275 |

   - So 20 to 33% less floating-point arithmetic in the kernels. Gate: `gpu-check-cpu` passes for the four models in
     f64 and f32. The f32 precision ratios are unchanged except DV01 shipped, 0.37 → 0.41 (still within the limit).
2. **Loop form without the standard library's bounds checks** (`-D ASSERT=none`). A/B W1: MYGA +2.7% / +3.4%,
   ULSG +13.2% / -1.2%, VA -8.2% / -1.0%, DV01 +0.2%. That is within the noise; kept because it can only remove
   work.
3. **`ixc` with one unsigned compare, and pow's common case first** (positive base other than 1, non-zero non-NaN
   exponent: straight to the core; the special cases unchanged in CPython's order). Same results.
   - A/B W1: DV01 +7.2% / +10.1%, MYGA -1.8%, ULSG 0.0%, VA -5.5% / +2.0%.

**Changes tried and dropped**
- **Persistent workers** (forked once, outside the timer), W4:
  - with 50 µs polling: -1.8 / -12.5 / -7.5 / -8.4% (MYGA / ULSG / VA / DV01);
  - with blocking pipes: -8.0 / -9.5 / -2.9 / +3.1%.
  - Forking inside the timer costs less than the noise here; fork-per-pass stays.
- **Smaller worker tasks** (N / (32 W), at least 16, instead of N / (8 W), at least 64), single-level models, W4.
  VA gained every time (+21.5 / +6.3 / +4.4 / +16.5%), MYGA was mixed (+10.0 / +5.8 / -10.8 / +3.0%), and ULSG
  lost in three of five runs (+6.2 / -3.2 / +1.5 / -6.6 / -5.2%). Reverted by the "loses on none" rule.
- **Own pow on the CPU**: slower than glibc (above); not used.

**Before / after, loop f64** (s per pass, best of 5 within each run; before = commit afdf9b32; W1 pinned; one machine)

| model | W1 before | W1 after | W4 before | W4 after |
|---|---|---|---|---|
| MYGA (timing, 11,200) | 0.709 | 0.725 | 0.191 | 0.202 |
| ULSG (timing, 9,000) | 0.527 | 0.527 | 0.146 | 0.142 |
| VA (timing, 6,647) | 0.995 | 0.993 | 0.264 | 0.261 |
| DV01 (twins1050) | 4.411 | 4.282 | 1.196 | 1.130 |

- Read honestly: on this shared 4-vCPU machine the run-to-run spread is about ±6% at W1 and ±10% at W4, so none of
  the CPU differences in this table is established. The same binary has measured 0.71 and 0.90 s on MYGA W1.
- DV01's gain from kept change 3 (`ixc` and pow's common case; +7 to +10% when measured alone) is the only CPU change that repeated.
- The laptop run will measure the GPU change.

**Shared ideas bulletins 1 and 2, as they apply to Mojo**
- **Forced inlining:** already the case. Every generated cell, keyed function and built-in is `@always_inline`
  (310 of VA's 319 functions; the other 9 are loaders and dump helpers outside the month loop).
- **Unchecked reads:** `-D ASSERT=none` (kept change 2). The model's own INDEX checks are the spec's and stay.
- **Host instruction set:** confirmed (`emeraldrapids` here, from LLVM's `target-cpu`).
- **LTO:** not offered; `mojo build` compiles the program as one unit.
- **Worker pool instead of fork per pass:** tried, slower here (dropped above).
- **DV01 task size:** already clamp(ceil(N / (8 W)), 64, 4096).
- **One worker per physical core: added.** `run.sh` takes the first logical CPU of each (package, core) from /sys
  topology. Each forked worker pins itself with `sched_setaffinity` when W <= cores; `loop-run` reports
  `placement`. Workers were checked with `taskset -p` during a run: CPUs 0, 1, 2, 3. It is neutral here (no SMT) and
  aimed at the laptop.
- **errno-free maths:** Mojo reaches glibc's `pow`, `expm1`, `log1p` through the public symbols (pow's wrapper is
  4% of MYGA's instructions). There is no flag to bypass it, so not done.
- **Data scalars as literals, month-major tables:** not tried. Policy-outer loops read one row per policy, and the
  tables are small and cache-resident.

**Inlining pass** (coordinator's follow-up: C/C++ gained most from forcing helpers inline)
- **Nothing left to inline.** The symbol tables of the loop binaries show one function for the whole policy
  (`loop_main::worker`, `dv01_loop::worker`): every cell, keyed function (DV01's item level included), rt helper
  and built-in is inlined into it.
  - The only generated function left out of line is `vmodel::mkt_price`, called only by the DV01 report.
  - The profile's "rt helpers" share is source lines inlined into `worker`, not calls.
- **Cheaper guards, measured by instruction count** (callgrind, one pass: MYGA and ULSG 400 policies, VA 200,
  DV01 20):
  - the history check as `m < 0 or unsigned(lat - m) > D`, and the month guard of a level starting at month 0 as
    `unsigned(t) < unsigned(L)`;
  - MYGA -0.0%, ULSG +0.5%, VA +1.2%, DV01 -1.1%. LLVM already folds these, so the change was reverted.
  - The history checks themselves stay: BACKEND-SPEC says "the history checks and every other rule stay as
    written".
- **pow without the errno wrapper:** glibc 2.39 exports `__pow_finite` only as a compat symbol (`GLIBC_2.15`,
  ifunc), so `external_call` cannot bind it. Calling it through `OwnedDLHandle.get_function` did not compile with
  this Mojo, and the pointer would have to travel through `Dat`, which the GPU kernels share. Not done; the
  wrapper is about 4% of MYGA's and DV01's instructions.
- **Remaining visible cost:** MYGA's integer floor division and modulo by `12 * k_guar_period` (a per-policy value,
  so a real hardware divide; about 5% of MYGA's instructions). A per-policy reciprocal would be hoisting, so it
  was not done.
- **Instruction counts per policy and pass** (x86-64-v3 build): MYGA 0.78 M, ULSG 0.69 M, VA 1.75 M, DV01 29 M.
  About a third of MYGA's and DV01's instructions are in glibc's pow, expm1 and log1p. A comparison with C/C++ at
  the instruction level would show whether the remaining gap is code or machine.

**Bulletin 3: guard-free month step (kept)**
- The generator writes `month_full` beside `month_step`: the same cells in the same order, the same ring writes and
  discrete outputs, without the per-cell month test and with the quantities unguarded.
- The loop drivers call it for months where every cell is in range, and month_step otherwise:
  - policy level: DMAX <= t0 < L;
  - DV01's item level: T0 + DMAX <= t0 < L.
- Proof: each cell's month is t = t0 - delay with 0 <= delay <= DMAX, so start <= t <= t0 < L. The history and index
  checks inside the cells stay (their ranges are not proven).
- In the same months the totals (and the shipped book's per-policy outputs) are written without the tq range test
  (item 2): tq = t0 - quantity delay lies in [0, L) by the same argument.
- Instruction counts (callgrind, one pass; `results/cloud/speed/ir_*_bulletin3.txt`):

  | model | before | after | change |
  |---|---|---|---|
  | MYGA (400 policies) | 310.8 M | 307.9 M | -0.9% |
  | ULSG (400) | 276.1 M | 261.0 M | -5.5% |
  | VA (200) | 349.4 M | 288.9 M | -17.3% |
  | DV01 (20) | 581.6 M | 533.1 M | -8.3% |

- Wall time A/B (timing book, interleaved, best of 5; `bulletin3_ab.txt`):
  - W1: MYGA +18.7%, ULSG +0.7%, VA +16.8%, DV01 +10.3%;
  - W4: MYGA +4.1%, ULSG +5.6%, VA +12.9%, DV01 -7.0%;
  - this machine's noise is ±6 to 10%.
- Outputs:
  - ULSG, VA and DV01 (liability_pv, dv01, cs01) are bit-identical to the previous commit.
  - MYGA's timing totals differ in 1 of 7,920 values by 1 ulp. That is FMA contraction choosing differently in the
    new function: built with `contract=off`, both versions are bit-identical.
  - Gate: loop f64 checkers on shipped (four models) and twins1050 PASS; f32 precision unchanged (0.13 / 0.13 /
    0.29 / 0.37). GPU builds compile; the GPU form does not use month_full.
- Other bulletin 3 items:
  - finer worker tasks: tried earlier, mixed;
  - Julia's transposed worker totals: our totals are already [quantity][month], which the inner quantity loop writes
    at stride T per month. Not tried in the time.
  - `__pow_finite`: not bindable (above).
  - .NET's split month function: a JIT effect that does not apply to an ahead-of-time build.
- **GPU candidate:** the same guard-free month on the device, taken when the whole warp is in its full window
  (warp vote), to avoid divergence.

**Book sorted by horizon on the device (owner's correction 66aa99f7: summation order is free)**
- `book_order` (in both GPU drivers) runs `init_policy` on the host for each shipped row, before the timer, and
  counting-sorts the book by projection horizon L, longest first (stable).
- The device book is materialised in that order (`materialise_*` takes the order), so neighbouring threads still
  read consecutive rows.
- A device buffer `orig` maps each device row back to its book policy. Per-policy outputs, discrete cells, error
  flags, and DV01's liability_pv and horizons are written at the book index, so the report and the files are in book
  order.
- `PILOT_GPU_SORT=0` turns it off (book order); the CPU execution (`emu`) follows the same order.
- Warp lane use of the month loop on the timing book (the sum of L over the sum of 32 x the longest L per warp of 32;
  `results/cloud/speed/gpu_sorted/lane_use.txt`):

  | model | book order | sorted |
  |---|---|---|
  | MYGA | 0.875 | 1.000 |
  | ULSG | 0.682 | 0.999 |
  | VA | 0.851 | 0.998 |

  So in book order 12.5% (MYGA), 32% (ULSG) and 15% (VA) of the lane-months were idle; sorting removes nearly all of
  that. DV01 sorts the same way; its lane use was not printed.
- Gate (`results/cloud/speed/gpu_sorted/`): `gpu-check-cpu` passes for the four models in f64 and f32, including
  the checkers on shipped and on the timing book or twins1050 (totals now differ from book order in the last bits,
  within tolerance). f32 precision on shipped: MYGA 0.13, ULSG 0.13, VA 0.29, DV01 0.41.
- The CPU loop form is unchanged: its workers already take consecutive tasks from a counter, and horizon order
  would only matter there through cache effects.

**Transferable ideas** (from this platform)
- **Exact products by `fma` in hand-written double-double or float-float maths** (GPU): 20 to 33% less
  floating-point arithmetic per kernel at identical accuracy. To copy: replace Dekker's split product
  (17 operations) by `p = a * b; e = fma(a, b, -p)`. This needs hardware FMA, which every GPU and current CPU has.
- **Python index check with one unsigned compare:** `k += s if k < 0 else 0; if unsigned(k) >= unsigned(s): INDEX`.
  Same semantics, fewer branches. Together with pow's common-case-first test, DV01 W1 gained 7 to 10%.
- **pow's common case first:** a positive base other than 1 with a finite non-zero exponent goes straight to the
  library; CPython's special cases only after.
- **Worker placement from /sys topology without a run time:** a shell function and one `sched_setaffinity` per
  forked worker.

**GPU candidates not done** (benefit needs a device to confirm)
- **Table-driven pow, log and exp for f64 and f32** (32 or 64 entry tables of 2^(j/N) and 1/c, log c in constant
  memory): polynomial degree 5–6 instead of 12–13 per series. That is roughly half of pow_dd's remaining work. It
  needs device constant tables and accuracy validation.
- **Per-thread state in local memory** (stack frames 432–928 bytes from the rings): register and local-memory
  traffic. Fit ring sizes or move rarely used state to shared memory after profiling with Nsight.
- **Policy-kernel occupancy**: 40–112 registers. Try `launch_bounds` or block-size variants only if the profile
  shows latency-bound kernels. The block size of 128 itself is fixed by the spec.
- **DV01 item kernel**: the 39 items per policy each re-run the valuation level's set-up. On the device, an
  item-major layout with the policy's imports in shared memory could cut global loads.

## Alignment round before the laptop benchmark (rules R1 to R5)

Specification unchanged (lifelib a01b7a0). Evidence: `results/cloud/align/`.

- **(a) R2, GPU contraction on: done.**
  - GPU builds no longer pass `--fp-mode contract=off`; they use Mojo's default `contract=fast`. Per
    `mojo build --help`, the only fp-mode feature is `contract`: FMA fusion only, no other fast-math, and Mojo has no
    fast-math switch.
  - The flag applies to the whole GPU binary, so the GPU form's host code is also built with contraction on. That
    covers the DV01 host report and the CPU execution (`emu`) of the kernel code.
  - The device maths functions are unchanged in source. Contraction can fuse their error-free products, so their
    accuracy was measured with contraction off and on, on the host CPU (`tools/acc_pow_dd.mojo`, `acc_expm1_log1p`,
    `acc_f32`). The worst cases are identical:
    - `pow_dd` 4.9e-15 relative over 2.56 M points (the grid includes exponents up to about 146);
    - `expm1_dd`/`log1p_dd` at most 2.22e-16;
    - `powf_ff`, `expm1f_ff`, `log1pf_ff` at most 1.0 ulp.
    Only the number of values that differ from glibc changes, by a few. Whether the device's FMA decisions behave the
    same can only be measured on a GPU.
  - PTX `fma.rn` counts: MYGA 793 (f64) / 830 (f32), ULSG 252 / 235, VA 318 / 317, DV01 1,820 / 1,959.
  - **Gate:** `gpu-check-cpu` passes for all four models in f64 and f32 (PTX, ptxas, CPU execution on the shipped
    and timing books, checkers). The loop form's f64 checker on MYGA's shipped book passes. The f32 precision tests
    on shipped (GPU form on the CPU) are unchanged: MYGA 0.13, ULSG 0.13, VA 0.29, DV01 0.37.
- **(b) R1 (replaced by the owner: each platform at its best settings): done.**
  - The loop form now also uses Mojo's default contraction (`contract=fast`, FMA fusion on); the earlier
    `contract=off` is reversed.
  - The target is the host CPU (mojo build's default; `loop-build` reports `cpu_target`, here `emeraldrapids`), at
    -O3.
  - There is no LTO option (one compilation unit already) and no PGO. See "Settings used for the benchmark" below.
- **(c) R5, DV01 chunk: done.**
  - `gpu-run dv01` times a first chunk of c0 = min(1,024, N rounded up to 128) policies: policy, item and reduce
    kernels, synchronised.
  - It then sets C = c0 x 0.25 s / t, rounded down to a multiple of 128, clamped to [128, 65,536] and to the book.
  - The result reports `chunk` (C), `launches`, `calib_chunk` and `calib_s`.
  - Device buffers are still sized for the largest chunk (min(book, 65,536)), and `peak_device_mb` counts them.
  - The book is materialised on the device, one row per policy (rule 5), as before.
- **(d) R4, timing fields: done.**
  - `best_s`: unchanged. The best timed pass, from the first launch to `synchronize()`: all chunks, the reduce
    kernel included. No compile, module load, allocation, transfer or host report.
  - `compile_s`: now `ctx.compile_function[...]()` for every kernel (PTX to loaded module, driver JIT included),
    with no launch. It used to include a one-block launch.
    - Mojo source to PTX happens inside `mojo build` and cannot be separated from the host code's compile there.
      It is part of `gpu-build`'s `build_s`.
  - `launches`: kernel launches in one timed pass.
  - `peak_device_mb`: the sum of the device buffers this process allocates (all live together, so it is the peak).
    It excludes the CUDA context's own memory.
  - New: `transfer_s` (h2d_s + d2h_s; both are also given). DV01 also gets `report_s`, the host report.
  - The single-level GPU form has no host report: its outputs are written straight from the copied-back buffers, so
    it has no `report_s`.
  - None of these could be run here (no GPU). The new device code builds for sm_86, and its CPU execution passes
    the gate.
- **(e) R3: confirmed.** The generated code calls every maths function where the schedule evaluates it. The only
  caches are the ones the schedule declares (`cached` pure functions, `month_cached` functions).
  - The generator adds no memoising or hoisting. `A + A*r` is written out, so A is evaluated twice. The DV01 report
    calls `mkt_price` per term.
  - LLVM at -O3 may still merge identical pure arithmetic inside one function; the back end does not control
    that.

**Settings used for the benchmark**

| setting | value | why |
|---|---|---|
| optimisation level | `-O3` | the highest `mojo build` offers (also its default) |
| instruction set | host CPU (`mojo build` default; `--target-cpu`/`--target-features` not given) | the tool targets the host by default and rejects `native`; here LLVM `target-cpu` = `emeraldrapids` with its AVX-512 features |
| FP contraction, CPU loop form | on (`contract=fast`, the default) | FMA fusion allowed by the owner's R1; the only fp-mode feature, no reordering or simplification |
| FP contraction, GPU kernels | on (`contract=fast`, the default) | R2: the device compiler's default |
| bounds checks (loop form) | off (`-D ASSERT=none`) | the standard library's debug bounds checks; the model's own INDEX/DIV0 checks are the spec's and stay |
| fast-math | none | Mojo has no fast-math switch; expm1/log1p and every expression are evaluated as written |
| link-time optimisation | not available | `mojo build` compiles the program and all imported modules as one unit; there is no LTO flag |
| PGO | none | not offered by `mojo build`; would need a training run |
| maths in the loop form | the C library's `pow`/`powf`, `expm1`/`expm1f`, `log1p`/`log1pf` (`-D POW_LIBM`) | the platform's native, correctly rounded or near-correctly rounded maths |
| GPU book order | sorted by projection horizon, longest first (default); `PILOT_GPU_SORT=0` keeps the book order | owner's correction 66aa99f7 (summation order free): lanes of a warp finish together; outputs mapped back to the book index |
| maths on the GPU | own Mojo functions (`rt/rt.mojo`), exact products by `fma` (speed round) | no libdevice linkage in MAX's `max.gpu` (`__nv_pow` stays an unresolved extern) |
| worker placement (loop form) | one worker per physical core when W <= cores (`run.sh` reads /sys topology into PILOT_CPUS; each forked worker calls `sched_setaffinity`); `PILOT_PIN=0` turns it off | bulletin idea 9: on an SMT machine (laptop: 8 cores, 16 logical) W workers must not share cores; neutral on this 4-core, no-SMT cloud machine (W4 A/B -0.4 to +1.4%) |
| workers (loop form) | forked processes, atomic task counter | Mojo's parallel runtime is not used; fork with shared memory scales cleanly (stage 1) |

**Gate with these settings** (`results/cloud/align/r1/`)
- Loop form, f64 checkers: MYGA, ULSG, VA (shipped and timing) and DV01 (shipped and twins1050) all PASS.
- Loop form, f32 precision tests: MYGA 0.13, ULSG 0.13, VA 0.29, DV01 0.37 (shipped) and 0.40 (twins1050); total
  CS01 0.01.
- GPU form: the gate above (contraction on since R2).

**MYGA timing book, loop form, f64** (best of 3 passes after a warm-up; cloud, 4 shared cores; noisy)

| build | W1 best s | W4 best s |
|---|---|---|
| contraction off (earlier R1), first run | 0.714 | 0.214 |
| contraction off, run before the switch | 0.898 | 0.243 |
| contraction on (final settings) | 0.754 | 0.199 |

The contraction-off build was measured twice with identical binaries: 0.71 and 0.90 s. The spread on this machine is
larger than any effect of the flag. The laptop run will settle it.

## Current state: lifelib a01b7a0 (stable forms, one-route CS01, float32-only f32 build)

This section supersedes the older sections where they differ: variants are f64 and f32 only, and every published
double set is empty. The scored DV01 is `MODEL=dv01` (1 bp); `dv01_25bp` is an optional extra and still builds and
passes. Evidence: `results/cloud/ra01b7a0/`, made by `round_a01b7a0.sh`.

**What changed in the back end**
- **New node kinds `expm1` and `log1p`.** The generator emits these from the schedules.
  - CPU loop form: the C library's `expm1`/`log1p`, and `expm1f`/`log1pf` in f32.
  - GPU form: own Mojo code with no externs and no FMA. f64 uses double-double (`expm1_dd`, `log1p_dd`), within
    2.2e-16 relative of glibc. f32 uses float32 only (`expm1f_ff`, `log1pf_ff`), within 1 ulp.
  - Domain error gives the native result and sets no flag (a01b7a0): log1p(-1) = -inf, log1p(x < -1) = NaN,
    expm1 overflow = +inf.
  - `A + A*r` is generated as written; its subtree is evaluated twice.
- **The f32 maths is float32-only.** `powf_ff` (float-float log/exp, 1.0 ulp over 5.2 M points) replaces the
  float64-then-round pow in the f32 GPU form.
- **Rounding is in the build's own precision** (BACKEND-SPEC 2a). In f32, `round_n` is `rint(x * 10^n) / 10^n` in
  float32, with 10^n formed in float32: exact to n = 10, then compile-time literals. `round_i` is `rint` of the
  float32 value. `-D ROUND64` restores binary64, for diagnosis only.
- **The f32 reduction is float32 within a block** (BACKEND-TASK section 3, rule 3). The per-thread value, the
  shuffle tree and the four warp-order adds are float32 (`RT` in the generated model). The thread that writes the
  partial converts the block's sum to float64 once. Partials, the block-order reduce kernel and the totals stay
  float64. The f64 build is unchanged. `-D RED64` restores float64, for diagnosis only.
  - In DV01, the same applies to the per-item liability_pv block sums and the net_cf partials.
  - DV01's captured imports (the device buffer `imp`) and the liability_pv negation are float32 in the f32 build.
  - The copied-back per-policy liability_pv is float64, converted from float32.
  - The CPU emulation (`emu`) follows the same types.
- **DV01 report: one-route CS01.** `cs01[m][k]` is the sum over j = 0 .. bpe-m-2, in order, of
  `cf[m][j] * (mkt_price(m+1, k, m+j+2) - mkt_price(m+1, -1, m+j+2))`.
  - The prices come from the valuation level's keyed function in the build's precision. The difference and the
    sum are in binary64.
  - The loop form uses its index-order cash flows; the GPU report uses the reduced cash flows.
  - The device-order DV01 is now written as `dv01_device.bin` (it was `dv01_gpu.bin`).

**Float64 instructions in each f32 kernel's PTX** (`tools/ptx_f64.py`; "loop" is the month loop; before = the
8bd26eb schedules with the float32-only maths but float64 reduction and rounding)

| model | kernel | before: in loop / outside | after: in loop / outside |
|---|---|---|---|
| MYGA | main | 113 / 0 | 17 / 0 |
| ULSG | main | 186 / 0 | 16 / 0 |
| VA | main | 160 / 0 | 21 / 0 |
| DV01 | policy | 6 / 0 | 0 / 0 |
| DV01 | item | 13 / 11 | 1 / 2 |
| all | reduce (block order, float64 by rule) | 1 / 1 (DV01: 1 / 3) | unchanged |

- Every float64 instruction left in an f32 month loop is a `cvt.f64.f32`. Each is either one of the allowed
  conversions (once per block, quantity and month, into the partial) or the shipped book's per-policy float64
  output store.
- ULSG's two `mul.rn.f64` from 10^n were removed by the float32 powers of ten.
- No `fma.rn`, no externs. `ptxas` reports no spills.

**Checkers in f64 (all PASS)**
- MYGA, ULSG, VA: the loop form and the GPU form on the CPU (`gpu-check-cpu`) pass on the shipped and timing
  books (`checker_loop_<model>_f64.txt`, `gpu-check-cpu_<model>_f64.json`).
  - The results are **no longer all bit-equal** to the shipped references. The stable forms change the formulas
    (expm1, log1p, folded literals), so this is expected.
  - Shipped book, bit-equal cells: MYGA 55,375 of 110,880; ULSG 90,570 of 102,195; VA 236,288 of 338,100.
  - Largest absolute difference: shipped 2.4e-8 / 5.8e-10 / 3.8e-8, timing totals 8.2e-4 / 7.6e-6 / 2.5e-5; all
    within the checkers' abs 1e-6 + rel 1e-10.
- DV01 (1 bp), with `reference/dv01_expected/check_outputs.py` (dv01/cs01 relative tolerance 1e-7):

  | book | form | liability_pv max rel | dv01 max rel | cs01 max rel |
  |---|---|---|---|---|
  | shipped | loop | 6.8e-14 | 6.1e-10 | 7.7e-11 |
  | twins1050 | loop | 6.8e-14 | 2.8e-8 | 9.6e-9 |

  The GPU form on the CPU passes both books too. `dv01_25bp` (optional) passes loop and GPU form on the CPU with its
  own checker.

**f32 precision tests** (`precision_check.py`, f32 against our own f64; worst value and ratio to the limit; the
reference interpreter's values in brackets)

| model | form | worst test | value | ratio | interpreter |
|---|---|---|---|---|---|
| MYGA | loop | (i) monthly totals | 1.27e-4 | 0.13 | 0.127 |
| MYGA | GPU (CPU) | (i) monthly totals | 1.27e-4 | 0.13 | 0.127 |
| ULSG | loop | (iii) state per policy | 1.29e-4 | 0.13 | 0.129 |
| ULSG | GPU (CPU) | (iii) state per policy | 1.29e-4 | 0.13 | 0.129 |
| VA | loop | (ii) cash-flow sums | 2.91e-6 | 0.29 | 0.291 |
| VA | GPU (CPU) | (ii) cash-flow sums | 2.91e-6 | 0.29 | 0.291 |
| DV01 shipped | loop and GPU | total DV01 at t = 0 | 1.87e-3 | 0.37 | 0.368 |
| DV01 twins1050 | loop and GPU | total DV01 at t = 0 | 2.03e-3 | 0.41 | |

- Total CS01 at t = 0: 5.4e-5 on shipped and 2.6e-5 on twins1050 (ratio 0.01). There are no discrete differences
  anywhere.
- The float32 block reduction shows where expected:
  - MYGA (ii): 9.08e-7 in the loop form, 5.98e-7 in the GPU form;
  - ULSG (i) timing: 3.48e-5 vs 3.59e-5;
  - no ratio changes.
- Per the coordinator, the precision tests with the f32 reduction on and off were not rerun (measured centrally:
  no ratio changes).
- **`dv01_device.bin`** (GPU form on the CPU, f32; `results/cloud/ra01b7a0/dv01_device_check.txt`), total DV01 at
  t = 0:
  - device order vs the index-order total: 2.8e-4 (shipped), 2.6e-5 (twins1050);
  - device order vs f64: 2.1e-3 and 2.05e-3 (ratios 0.43 and 0.41);
  - in f64, device and index order agree to 5e-13 and 2e-11.

**Loop times** (cloud, 4 cores; best of 3 runs after a warm-up; `results/cloud/ra01b7a0/loop_times.txt`)

| model | book (policies) | f64 W1 us/policy | f64 W4 | f32 W1 | f32 W4 |
|---|---|---|---|---|---|
| MYGA | timing (11,200) | 67.2 | 20.5 | 67.8 | 19.9 |
| ULSG | timing (9,000) | 63.8 | 19.1 | 62.5 | 18.4 |
| VA | timing (6,647) | 163.6 | 42.8 | 168.2 | 48.5 |
| DV01 1 bp | twins1050 (1,050; 39 items each) | 3793 | 1168 | 3431 | 949 |

The loop form keeps the C library's maths in f32 (`-D POW_LIBM`), so f32 and f64 cost about the same on this CPU.
`data-prep`, `loop-run` and `gpu-run` are unchanged and need no Python.

## Tool chain

| item | value |
|---|---|
| language and version | Mojo 1.2.0 (2016d0cd), with MAX 26.7.0's Mojo libraries (`max-mojo-libs`); the standard library is MAX's |
| CPU compiler and flags | `mojo build -O3 --fp-mode contract=off --disable-warnings`, plus `-D POW_LIBM` for the loop form. No fast-math (Mojo has none unless asked for). Contraction was off until the alignment round; it is now Mojo's default `contract=fast` (see "Settings used for the benchmark") |
| parallel mechanism for W workers | `fork`ed processes over `mmap(MAP_SHARED)`. Policies are handed out in tasks of `clamp(ceil(N/8W), 64, 4096)` from a shared counter (`Atomic[Int64].fetch_add`). Each worker keeps float64 totals `[Q][T]`, added in worker order. W = 1 is a plain loop: no fork, no counter |
| GPU route | **native**: Mojo kernels (`max.gpu`: `DeviceContext`, `enqueue_function`, `shuffle_down`, `barrier`, shared `stack_allocation`). MAX 26.7.0 is the only maintained Mojo GPU stack. `mojo build --print-supported-accelerators` lists `sm_86` (Ampere). f64 is supported; pow is our own (above) |
| GPU compiler | the same `mojo build`, with `--target-accelerator nvidia:sm_86`; the kernels are compiled to PTX inside the binary (`.version 8.1`, `.target sm_86`). Contraction is off: 0 `fma.rn` in the PTX of all 9 variants |
| CUDA needed | **Driver only** (`libcuda.so` and `libnvidia-ml.so.1`, which WSL provides in `/usr/lib/wsl/lib`; `run.sh` adds it to the library path). No CUDA Toolkit. The driver JIT-compiles PTX 8.1 to sm_86. Not verified on a device |
| `pow` used | CPU loop: glibc `pow`/`powf` (`external_call`), after CPython's `float_pow` special cases. GPU form (and its CPU execution): `pow_dd` for float64 and `pow_r` for float32 (Mojo, `rt/rt.mojo`), after the same special cases |
| `round_n` | native: `x * 10**n` (exact for n ≤ 22), half to even. A tie is decided by the product's exact residual (Dekker), which makes it equal to CPython's result in that range. No decimal emulation |
| floor division and `%` | i64: Mojo's `//` and `%`, which floor, as Python's do. f64: CPython's `float_floor_div` and `float_rem` over an exact `fmod` written in Mojo (no libm on the GPU) |
| Python at run time | **None.** `data-prep`, `loop-run` and `gpu-run` are handled by `run.sh` in shell, which runs the Mojo binaries (the native data layer, then the model). The build leaves a `run.env` (book sizes, output names) next to each binary; the binaries read the prepared data themselves (`load_fields`). The binaries need no Python interpreter: `ldd` shows only libc, libm, libstdc++ and Modular's runtime libraries (`libKGENCompilerRTShared`, `libAsyncRT*`, `libMSupportGlobals`). The binary finds them through its RUNPATH in the venv's `site-packages/modular/lib`, so the venv folder must exist, but nothing in it is executed as Python. The GPU runtime library (`libAsyncRTMojoBindings`) has no Python dependency |
| Python at build and check time | Yes. `gen.py` (the generator from the schedule) and `adapter.py` (builds, data packing, `gpu-check-cpu`, `gpu-routes`) are Python. The venv's `mojo` command is itself a Python launcher (`mojo._entrypoints`) around the native compiler `site-packages/modular/bin/mojo`, so Mojo 1.2.0 as installed by pip needs Python to build |
| how the code is produced | `gen.py` (Python, 536 lines) reads only `schedule/<model>.json` and writes one Mojo module per model and precision: MYGA 2,584 lines, ULSG 2,445, VA 5,406 (f32). Fixed parts: `rt/rt.mojo` (468), `drv/loop_main.mojo` (138), `drv/gpu_main.mojo` (368), `drv/io.mojo` (61); `adapter.py` (344) handles the commands and JSON |
| setup | `setup.sh`: a venv in `.toolchain/venv`, then `pip install -r requirements.txt`, every package pinned (mojo 1.2.0, max-core 26.7.0, numpy 2.2.6, …). Hosts: **pypi.org and files.pythonhosted.org only**. `apt-get` (python3, python3-venv) runs only if they are missing. Idempotent; it recreates a moved or broken venv. `--with-ptxas` adds `nvidia-cuda-nvcc-cu12==12.9.86` (ptxas only, for `gpu-check-cpu`). Tested from scratch in the cloud |

## Correctness (cloud)

All checker lines are from `<inputs>/check_<model>.py`.

| model | check | result |
|---|---|---|
| MYGA | loop f64 shipped / timing (W = 1) | 110880 of 110880 within tolerance, **110880 bit-equal**; 7920 of 7920, **7920 bit-equal**; PASS / PASS |
| MYGA | loop f64 timing, W = 4 | 7920 of 7920 within tolerance, 2965 bit-equal (summation order); PASS |
| MYGA | GPU f64, the kernel's code on the CPU (same blocks of 128, shuffle tree, warp and block order) | shipped 110880/110880 within tolerance, 110878 bit-equal (pow_dd against glibc); timing 7920/7920, 2961 bit-equal; PASS / PASS |
| MYGA | GPU f32 / mixed (= f32, empty double set), on the CPU | largest difference 2.14e-5 of the policy's largest value (shipped); timing totals 1.40e-4 relative |
| ULSG | loop f64 shipped / timing | 102195 **bit-equal**; 11355 **bit-equal**; PASS / PASS (W = 4: 6220 bit-equal, PASS) |
| ULSG | GPU f64 on the CPU | shipped 102195/102195 **bit-equal**; timing 11355 within tolerance, 6200 bit-equal; PASS / PASS |
| ULSG | GPU f32 / mixed on the CPU | 4.82e-3 / 1.29e-4 of the policy's largest value (`sg_pp`) |
| VA | loop f64 shipped / timing | 338100 **bit-equal**; 14700 **bit-equal**; PASS / PASS (W = 4: 3532 bit-equal, PASS) |
| VA | GPU f64 on the CPU | shipped 338100/338100 within tolerance, 333834 bit-equal, max abs diff 9.9e-12; timing 14700 within tolerance; PASS / PASS |
| VA | GPU f32 / mixed (= f32) on the CPU | 1.47e-4 of the policy's largest value (largest over all quantities, cash flows included) |

There are no error flags on any book. The JSON of every command is in `results/cloud/`. The official runner,
`runner/run_platforms.py --parts loop,check-cpu --sizes timing --workers 1,4`, ran against this back end in the cloud
end to end: `results/cloud/runner/`.

## Precision test (`backends/precision/precision_check.py`, f32 and mixed against our own f64)

Worst values. Both books agree for (i) and (ii). Text and JSON: `results/cloud/precision_{loop,gpu}_<model>_<prec>.*`.

| model | form | variant | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result | interpreter (PRECISION.md) |
|---|---|---|---|---|---|---|---|---|
| MYGA | loop | f32 | 1.40e-4 | 9.43e-6 | 2.14e-5 | 0 | PASS | PASS (8.18e-6, 2.16e-5) |
| MYGA | loop | mixed | 1.40e-4 | 9.43e-6 | 2.14e-5 | 0 | PASS | PASS |
| MYGA | GPU (on CPU) | f32 | 1.40e-4 | 9.43e-6 | 2.14e-5 | 0 | PASS | PASS |
| MYGA | GPU (on CPU) | mixed | 1.40e-4 | 9.43e-6 | 2.14e-5 | 0 | PASS | PASS |
| ULSG | loop | f32 | 4.95e-4 | 3.50e-6 | **4.82e-3** (`sg_pp`, policy 2, month 731) | 0 | **FAIL** | FAIL (iii) 4.82e-3 |
| ULSG | loop | mixed | 1.21e-4 | 3.50e-6 | 1.29e-4 | 0 | PASS | PASS 1.29e-4 |
| ULSG | GPU (on CPU) | f32 | 4.95e-4 | 3.50e-6 | **4.82e-3** | 0 | **FAIL** | FAIL (iii) 4.82e-3 |
| ULSG | GPU (on CPU) | mixed | 1.21e-4 | 3.50e-6 | 1.29e-4 | 0 | PASS | PASS 1.29e-4 |
| VA | loop | f32 | 1.35e-4 | 3.95e-6 | 1.79e-5 | 0 | PASS | PASS (4.39e-6, 1.79e-5) |
| VA | loop | mixed | 1.35e-4 | 3.95e-6 | 1.79e-5 | 0 | PASS | PASS |
| VA | GPU (on CPU) | f32 | 1.35e-4 | 3.95e-6 | 1.79e-5 | 0 | PASS | PASS |
| VA | GPU (on CPU) | mixed | 1.35e-4 | 3.95e-6 | 1.79e-5 | 0 | PASS | PASS |

**Where we differ from the interpreter, and why:**
- **MYGA (ii): 9.43e-6 against the interpreter's 8.18e-6 (limit 1e-5).**
  - The cause was traced cell by cell (`drv/dump_main.mojo`, `tools/cmp_cells.py`, policy 0). The first difference
    is `inflation_factor` at month 36:
    - glibc's `powf(1.025f, 3)` gives the correctly rounded 1.0768905878;
    - the interpreter's NumPy float32 power gives 1.0768904686, one ulp lower.
  - The largest differences are in `mort_rate_mth`, a monthly rate derived from an annual one (PRECISION.md's
    "rule 1" kind). There the 1-ulp pow difference is amplified about 100-fold by cancellation (1.4e-5 relative),
    and carries into deaths, claims and `mva_pp`.
  - So the (ii) margin depends on which float32 pow rounds which way. The GPU form's `pow_r` gives the same
    figures as glibc.
  - Our float32 is 84% bit-equal to the interpreter's on the shipped book: within PRECISION.md's 84–91% for route a.
- **VA (ii): 3.95e-6 against 4.39e-6.** Same kind of cause; both are well within the limit.

## Verification without a GPU (`gpu-check-cpu`)

Full `checks` lists: `results/cloud/gpu-check-cpu_<model>_<prec>.json`. All 9 are `ok: true`.

| model | prec | PTX for sm_86 | ptxas sm_86 main kernel: registers / stack frame / spills | CPU execution of the kernel's code |
|---|---|---|---|---|
| MYGA | f64 | 7255 lines, 2 entries, no externs, 0 fma | 80 / 1400 B / 0 | see Correctness |
| MYGA | f32, mixed | 8142 lines | 72 / 896 B / 0 | 2.14e-5 |
| ULSG | f64 | 3483 lines | 90 / 1800 B / 0 | bit-equal |
| ULSG | f32 | 3646 lines | 78 / 1032 B / 0 | 4.82e-3 |
| ULSG | mixed | 3649 lines | 76 / 1040 B / 0 | 1.29e-4 |
| VA | f64 | 17913 lines | 92 / 4728 B / 0 | within tolerance |
| VA | f32, mixed | 18179 lines | 90 / 2728 B / 0 | 1.47e-4 |

The reduce kernel uses 20 registers, no stack and no spills. Shared memory is 512–672 B per block.

**Exactly what ran on the CPU (`gpu_main emu`).** The generated `init_policy` and `month_step` are the very functions
the kernel calls. They ran for every policy of the shipped and timing books, with:
- the book materialised as on the device (row n = shipped row n mod P);
- the same blocks of 128 and the same chunking (8,192 policies, so 2 chunks for MYGA and ULSG);
- the warp tree emulated lane by lane, with `__shfl_down_sync` semantics (a lane past 31 reads its own value), then
  the 4 warp sums in warp order, then the blocks in order into the totals.

The CPU execution's f64 results equal what the device's float64 sums would be, provided the device's IEEE operations
are the same. They should be: there is no FMA, and pow is our own code.

**Not verified before the laptop:**
- the host side on a device: `DeviceContext`, buffer creation and copies, kernel launch, and the chunk calibration
  (time a chunk of 8,192, scale to about 0.25 s, clamp to [1,024, 262,144]). It compiles; it has never run;
- that the CUDA 13 driver JIT-loads Mojo's PTX 8.1;
- the per-thread stack: up to 4.7 KB for VA f64, against CUDA's default 1 KB limit per thread. The frame is static,
  so the driver should size local memory from it, but that is untested;
- all GPU timings and the device memory actually used.

`gpu-run` without a GPU returns `ok: false` with the driver error (`libnvidia-ml.so.1` not found), as the contract asks.

## Timings (cloud CPU only, 4 cores; the laptop table comes from the runner)

Loop form, best of 3 after a warm-up (runner run, `results/cloud/runner/results.md`):

| model | book | precision | loop 1 worker s | loop 4 workers s | policies/s (4 workers) | build s |
|---|---|---|---|---|---|---|
| MYGA | timing 11,200 | f64 | 0.589 | 0.154 | 72,700 | 1.7 (warm cache) |
| MYGA | timing | f32 | 0.455 | 0.113 | 99,100 | 5.1 |
| MYGA | timing | mixed | 0.442 | 0.112 | 100,000 | 5.5 |
| ULSG | timing 9,000 | f64 | 0.395 | 0.112 | 80,400 | 1.9 |
| ULSG | timing | f32 | 0.326 | 0.081 | 111,100 | 4.8 |
| ULSG | timing | mixed | 0.341 | 0.089 | 101,100 | 5.1 |
| VA | timing 6,647 | f64 | 0.667 | 0.168 | 39,600 | 3.1 |
| VA | timing | f32 | 0.608 | 0.154 | 43,200 | 13.6 |
| VA | timing | mixed | 0.629 | 0.160 | 41,500 | 11.3 |

Large books, f32, 4 workers, one timed run:

| model | 100,000 policies | 1,000,000 policies |
|---|---|---|
| MYGA | 1.04 s | 10.2 s |
| ULSG | 1.10 s | 9.04 s |
| VA | 2.70 s | 23.6 s |

The totals agree with the scaled shipped references to f32 accuracy (largest difference against the quantity's peak:
1.8e-5, 2.4e-4 and 1.7e-5).

**What single precision gains on the CPU:** 20–30% on MYGA and ULSG, and 5–10% on VA. The loop form is scalar per
policy, as BACKEND-TASK section 2 shapes it, so it gains no vector width. The gain comes from smaller state and
cheaper divisions. A SIMD-across-policies loop form was not attempted.

**False-sharing check (coordinator, after delivery).**
- Each worker is a forked process, so its state record and rings are in its own private memory, never next to
  another worker's.
- Only the per-worker totals, the error slots and the task counter are shared (mmap). Before, a worker's totals were
  Q·T doubles: a whole number of 64-byte lines for MYGA and VA, but not for ULSG. The error slots were 32 bytes per
  worker.
- Both are now padded to whole 64-byte lines.
- 1 to 4 workers, f64 timing book, cloud: MYGA 3.8x before, 3.7x after (0.587 to 0.157 s); ULSG 3.5x to 4.0x
  (0.403 to 0.101 s); VA 4.0x to 3.7x (0.659 to 0.177 s). The changes are within run-to-run noise: false sharing
  was not limiting. Results are unchanged (W = 1 byte-identical; W = 4 passes the checker).

GPU form build (`gpu-build`, cold, PTX inside the binary): MYGA 7.5 s, ULSG 7.8 s, VA 13.3 s (f32).

## Device memory per policy

- **Book data per policy:** MYGA 320 B (f64) / 248 B (f32); ULSG 224 / 172 B; VA 432 / 316 B. Shared tables are
  uploaded once: VA 2.0 MB (f64) / 1.0 MB (f32).
- **Partials per block of 128**, Q·T float64: MYGA 63 KB, ULSG 91 KB, VA 118 KB, which is 495, 709 and 918 B per
  policy.
- **Per-thread local memory** (the state record with its rings; the `ptxas` stack frame): f32 0.9 / 1.0 / 2.7 KB,
  f64 1.4 / 1.8 / 4.7 KB (MYGA / ULSG / VA).
- **Error flags:** 16 B per policy of the book (err, err_cell), on the device.
- **Largest chunk:** 262,144 policies, whose partials for VA are 230 MB. VA f32 with 1,000,000 policies should
  therefore need about 0.6 GB plus the driver's local-memory reservation. That is an estimate, not a measurement.

## Differences from BACKEND-TASK.md and why

- **pow.**
  - The owner's rule (1) asks for the platform's native pow, but Mojo's `**` is not accurate enough (figures
    above), and libdevice cannot be linked.
  - So the GPU form uses Mojo code of our own (`pow_dd`, `pow_r`). The loop form uses the C library's pow, as the
    reference does.
  - The GPU's pow and the CPU's pow therefore differ, by at most about 1 ulp.
- **round_n.** Native, by the rule above: no decimal emulation. The exact tie-break makes it equal to CPython's
  result for n ≤ 22.
- **Error flags.** The GPU kernel writes each policy's flags to a per-policy device buffer, and the host forms the
  count, OR, first policy and first cell after the run. The reference uses atomics. The result is the same, and
  deterministic.
- **Python only at build and check time** (the owner's rule).
  - `data-prep`, `loop-run` and `gpu-run` run no Python: `run.sh` (shell) runs the Mojo binaries and prints their
    JSON line. Shown with `env -i` and a PATH with no python3, for all four models.
  - Before the owner's rule, `adapter.py` also ran inside the run commands and packed the inputs; that part is now
    shell and Mojo.
- **Workers are processes**, not threads. MAX's `parallelize` did not accept a capturing closure in this version,
  and processes over `mmap` were already proven in the pilot. With W > 1, each timed run includes the forks.

## Native data layer (`run.sh data-prep MODEL OUT`)

The owner's addition: "Connect native data layers, leave ESG generation out."

- **What it is.** Task P2's data layer (Mojo), moved into `datalayer/`:
  - `dl.mojo` (CSV reader, value writer) and `pio.mojo`;
  - the per-model hand-written preparation, `hand/<model>/data_hand.mojo`;
  - `prep_gen.py`, the build-time translator (Python is allowed at build time). It reads the product's stored Data
    module, `lifelib/libraries/uslib/products/<product>/<MODEL>/Data/__init__.py`, and the schedule's input
    fields. It writes the Mojo preparation program, which `loop-build` and `gpu-build` compile.
  - The model folders and CSVs in lifelib are identical to the pilot package's (checked with `diff -r`; lifelib only
    has extra files).
- **What `data-prep` does.** Shell plus the native program, no Python. It writes every input field the schedule
  names, with the same names, types and shapes: `OUT/data/NAME.bin` (column-major), `OUT/data.kv` (scalars) and
  `OUT/data.json`.
- **How the runs use it.** `loop-run` and `gpu-run` read the prepared folder: `PILOT_DATA`, or else
  `build/data/<model>`, which is prepared on first use. They no longer read the old `round2/*-inputs` folders.
  - The generated `load_fields` reads each field file straight into the three buffers, rounding once to the
    buffer's precision. Scalars now come from the prepared data as well: a buffer read in place of a literal from
    the schedule.
- **Equality with the old prepared folders** (`tools/cmp_data.py`, a check-time script; results in
  `results/cloud/data/`):

| model | fields | identical (bit for bit) | max abs difference | prepare time (cloud) | data-prep build |
|---|---|---|---|---|---|
| MYGA | 56 | 56 | 0 | 0.011 s | 6.1 s (cold) |
| ULSG | 43 | 43 | 0 | 0.012 s | 5.3 s |
| VA | 70 | 70 | 0 | 0.020 s | 6.4 s |
| DV01 | 27 | 27 | 0 | 0.071 s | (MYGA's program) |

- **DV01.**
  - 25 fields come from MYGA's data layer: the per-policy fields, the mortality, surrender-charge and withdrawal
    tables, and the three scalars. Each was checked bit-equal to DV01's shipped file at build time
    (`build/prep/dv01/sources.txt`).
  - **Two remain shipped files**, copied from `round2/pilot-inputs/dv01`: **`esg_P`** (the ESG price table; no ESG
    is generated) and **`shock_key_months`** (DV01's key-rate months, not a field of the MYGA product).
  - The item parameters and imports are not input files; they are set per item.
- **Checks after connecting:**
  - all four models' loop runs from the prepared data pass their checkers, bit-equal as before (MYGA shipped
    110880/110880);
  - the runner and `gpu-check-cpu` were rerun for all four models: `results/cloud/runner/`.

## Published double sets (lifelib b1cb970): precision tests and costs

Every model was regenerated from the schedules with the published `precision.double`:
- MYGA `{credit_rate, credit_rate_mth}`;
- ULSG `{sg_rate_mth}`;
- VA `{}`;
- dv01_25bp, 9 names in both levels: `av_pp`, `claim_pp_LAPSE`, `claims_LAPSE`, `credit_rate`, `credit_rate_mth`,
  `mkt_base_price`, `mkt_price`, `pols_if_at_BEF_NB`, `pv_acc`.

All 12 variants (4 models × 3 precisions) were built in loop and GPU forms; all 12 `gpu-check-cpu` runs are ok. The
precision test is the updated `precision_check.py`, with the owner's key-rate rule for DV01. Files are in
`results/cloud/published/` (`precision_summary.txt` was produced by `tools/summarise_precision.py`).

**Every published set passes on this platform, in both forms.** The loop and GPU (on the CPU) forms give identical
worst values.

| model | variant | result | worst test, its value and ratio to the limit | interpreter's mixed (coordinator) |
|---|---|---|---|---|
| MYGA | f32 | PASS | (ii) cash-flow sums 9.43e-6: **0.94** | |
| MYGA | mixed | PASS | (ii) cash-flow sums 3.02e-6: **0.30** | 0.30 |
| ULSG | f32 | **FAIL** | (iii) state per policy 4.82e-3 (`sg_pp`, policy 2, month 731): 4.82 | |
| ULSG | mixed | PASS | (ii) 3.50e-6: **0.35**; (iii) 1.29e-4: 0.13 | 0.30 |
| VA | f32 = mixed | PASS | (ii) 3.95e-6: **0.40** | 0.44 (f32) |
| dv01_25bp | f32, shipped | **FAIL** | (c) per-policy key-rate dv01 7.75e-2: 77.5; (d) cs01 1.26e-2: 12.6; liability_pv per policy 3.25e-5: 3.25 | |
| dv01_25bp | f32, twins1050 | **FAIL** | (d) cs01 3.53e-2: 35.3; liability_pv per policy 3.25e-5: 3.25; book totals 2.48e-5: 2.48 | |
| dv01_25bp | mixed, shipped | PASS | (c) per-policy key-rate dv01 3.18e-4: **0.32**; all others ≤ 0.11 | 0.30 |
| dv01_25bp | mixed, twins1050 | PASS | liability_pv per policy 1.07e-6: **0.11**; all others ≤ 0.09 | |

<details><summary>Every test's worst value and ratio (loop form; the GPU form is identical)</summary>

```
## gpu_dv01_25bp_f32_shipped: FAIL, worst ratio to limit 77.54
    liability_pv per policy (relative): 3.25e-05 (3.25 of limit) FAIL
    liability_pv book totals (relative): 2.62e-06 (0.26 of limit)
    (a) key-rate dv01, error / |close total DV01|: 7.77e-05 (0.08 of limit)
    (b) close total DV01 (relative): 2.07e-04 (0.21 of limit)
    (c) per policy key-rate dv01, error / its total DV01 (floored): 7.75e-02 (77.54 of limit) FAIL
    (d) cs01 per close and key (relative): 1.26e-02 (12.64 of limit) FAIL
```
</details>

**Loop times (cloud, 4 cores; best of 3).** MYGA uses the timing book of 11,200 policies, dv01_25bp twins1050.

| model | f64, 1 worker / 4 workers | f32, 1 / 4 | mixed, 1 / 4 |
|---|---|---|---|
| MYGA | 0.594 / 0.152 s | 0.458 / 0.158 s | 0.500 / 0.125 s |
| dv01_25bp | 3.36 / 0.89 s | 2.38 / 0.64 s | 3.23 / 0.85 s |
| ULSG | 0.406 / 0.102 s | 0.335 / 0.084 s | 0.342 / 0.088 s |
| VA | 0.691 / 0.175 s | 0.637 / 0.161 s | 0.658 / 0.159 s |

- **MYGA mixed** costs 9% over f32 on 1 worker and is 16% faster than f64. Its 4-worker times are within run noise
  of each other (0.12–0.16 s).
- **dv01_25bp mixed** with 9 doubles costs 36% over f32 and is 4% faster than f64. The 1 bp search's 21 doubles
  made mixed slower than f64.

## Stage 2: DV01 (nested level)

Same headings as stage 1. "cloud" means 4 cores and no GPU.

### Summary

- **No GPU execution was done in the cloud.**
- **Delivered.** DV01 is generated from `schedule/dv01.json` (BACKEND-SPEC section 10) and is behind the same
  commands, with `BOOK` = `shipped`, `twins1050` or N (policy n uses shipped row n mod 14).
  - **CPU loop form:** f64, f32 and mixed.
    - f64 is **bit-equal** to the references for `liability_pv` (546 values shipped, 40,950 twins1050) and for
      `dv01` (36 values). `cs01` is within tolerance (the model sums it with BLAS).
    - `check_outputs.py` passes with 1 worker and with 4.
  - **GPU form:** the prescribed mapping, in f64, f32 and mixed, checked without a GPU (PTX for sm_86, `ptxas`, the
    three kernels' code run on the CPU).
    - A policy kernel: one thread per policy, the policy's 25 months, captured imports to device memory.
    - An item kernel: one thread per (item, policy), item-major.
    - A reduce kernel: block-partial float64 reductions of `liability_pv` per item, and of the base items' `net_cf`
      per close and month.
    - The report on the host.
  - **Double set, found here:** 21 variables, listed below with why each is needed. Mixed passes the precision test
    on both books; all-single fails badly.
- **Python at run time:** none. Since the owner's rule, `loop-run` and `gpu-run` are shell plus the Mojo binaries,
  for all four models. Python remains only in the generator, the builds and `gpu-check-cpu`.

### Tool chain

As stage 1. Additions:
- **Generator:** `gen.py` writes `model.mojo` (the policy level) and `vmodel.mojo` (the valuation level, imported as
  `V`) from the one schedule. They share one data layout over both levels' fields.
  - Item parameters (`role: item_param`) and imports (`role: import`) become fields of the item's state record, set
    per item (`V.set_item`). An import is rounded once to its field's precision.
  - The level's `month.start` is honoured: its loop runs from `loop_start`; ring slots and `hist` count from the start.
  - Market is keyed functions evaluated where called, as the schedule exports it.
  - Generated: 1,251 + 2,069 lines (f64).
- **Drivers:** `drv/dv01_loop.mojo` (183 lines) and `drv/dv01_gpu.mojo` (515).
- **Inputs:** DV01's prepared inputs (`models/dv01/inputs`, not in git) are made by the repository's own
  `models/dv01/make_inputs.py`. `loop-build` and `gpu-build` run it if the folder is missing.
- **Mixed build:** uses the schedule's published `precision.double` only, as the coordinator's later rule requires.
  For the 1 bp schedule that set is empty, so mixed = f32 there. The 21-variable set below came from a search made
  before the rule; it is kept as information (`results/cloud/dv01/double_dv01_search_1bp.txt`). `gen.py --double`
  (or `PILOT_DOUBLE`) re-annotates both levels with the exporter's own `reference/precision.py` rules, for
  experiments only.
- **DV01 mixed as delivered (1 bp schedule):** the published set is empty, so mixed equals f32 and **fails** the
  precision test as f32 does (runner, `results/cloud/runner/`). The 25 bp schedule with its published set needs only
  a rebuild.
- **Shock size:** taken from the schedule. `shock_bp` is a literal inside the schedule's Market formulas, and the
  back end has no DV01 constant, so the 25 bp schedule needs no code change.

### Correctness (cloud)

| check | result (`round2/pilot-inputs/check_outputs.py`) |
|---|---|
| loop f64 shipped | liability_pv 546/546 **bit-equal**; dv01 36/36 **bit-equal**; cs01 36/36 within tolerance (4 bit-equal, max rel 3.3e-10); PASS |
| loop f64 twins1050, W = 1 and W = 4 | liability_pv 40950/40950 **bit-equal**; dv01 36/36 **bit-equal** (the sums run over the per-policy values in index order whatever W); cs01 within tolerance (max rel 6.2e-10 for W = 1, 3.9e-9 for W = 4); PASS |
| GPU f64, the three kernels' code on the CPU, shipped / twins1050 | liability_pv all within tolerance (533/546 and 39,600/40,950 bit-equal; the rest are `pow_dd` against glibc, max rel 2.3e-16); dv01 36/36 bit-equal (from the per-policy values in index order); cs01 within tolerance; PASS / PASS |
| GPU's own dv01 (device block-order sums, `dv01_gpu.bin`) | against the index-order dv01: max rel 3.0e-10 (shipped), 5.3e-8 (twins1050). This is information, as the spec prescribes; it is outside the checker's 1e-9 relative tolerance, so `dv01.bin` carries the index-order sums |
| larger book, N = 14,000, f64, 4 workers | 10.4 s; liability_pv per row bit-equal to shipped; dv01 within 2.5e-7 and cs01 within 2.5e-8 of 1000 × shipped (summation order) |

There are no error flags on any book. The official runner (`--models myga,ulsg,va,dv01 --parts loop,check-cpu`) ran
end to end in the cloud: `results/cloud/runner/`.

### Precision test (`precision_check.py dv01`, f32 and mixed against our own f64)

Our f64 equals the reference f64 bit for bit in liability_pv and dv01, so the test against the reference is the same
for those. Worst values; loop and GPU (on the CPU) forms give identical figures.

| variant | book | liability_pv per policy | liability_pv totals | dv01 per close and key | cs01 per close and key | dv01 per policy | result |
|---|---|---|---|---|---|---|---|
| f32 | shipped | 3.12e-5 | 2.17e-6 | **6.60e-2** | **3.14e-1** | **1.02e-1** | **FAIL** |
| f32 | twins1050 | 3.12e-5 | 2.34e-5 | **1.19e-1** | **8.76e-1** | **1.02e-1** | **FAIL** |
| mixed (21) | shipped | 2.15e-7 | 4.67e-8 | 7.77e-5 | 1.25e-6 | 2.98e-4 | PASS |
| mixed (21) | twins1050 | 2.15e-7 | 1.71e-7 | 1.69e-4 | 4.71e-6 | 1.16e-4 | PASS |
| limits | | 1e-5 | 1e-5 | 1e-3 | 1e-3 | 1e-3 | |

**How f32 alone fails.** The figures match PRECISION.md's for the interpreter (3.10e-5, 2.09e-6, 7.33e-2, 3.05e-1,
1.03e-1). A one-basis-point sensitivity is the difference of two present values that agree to 4–6 digits, which is
all binary32 holds.

**The double set (21 variables). This was searched before the coordinator's rule** that double sets are found
centrally and published in the schedule. It is information only; the delivered mixed build uses the published set.

`av_pp,claim_pp_LAPSE,claims_ALL,claims_LAPSE,credit_rate,credit_rate_mth,lapse_rate,lapse_rate_mth,pols_decr_LAPSE,pols_if,pols_if_at_BEF_DECR,pols_if_at_BEF_LAPSE,pols_if_at_BEF_NB,pols_lapse,surr_benefit_pp,surr_value_pp,withdrawals,pv_acc,mkt_price,mkt_base_price,net_cf`

**How it was found** (`tools/dv01_prune.py`, `find_double_set.py`'s method, CPU loop form):
1. f32 fails.
2. Doubling all floating variables of both levels passes bit-equal to f64. Doubling the valuation level's 86 names
   passes. The policy level's 49 names alone fail, so the error enters in the valuation items.
3. From the 86, members were dropped in groups of 16, 8, 4, 2, then one at a time, while the shipped book still
   passed: 22 members were left. A final drop-one check found one more removable (`claim_pp_MATURITY`), leaving 21.
4. Every one of the 21 drop-one tests fails (`results/cloud/dv01/drop_one_21.txt`), and the set passes on twins1050.

It is minimal with respect to removing any single member. It is not proven to be the smallest set overall: no other
combination was searched.

**Why each member is needed:** the test's worst values on the shipped book with that one member returned to single
(limits 1e-5, 1e-3, 1e-3, 1e-3):

| variable | kind | liability_pv per policy | dv01 per close and key | cs01 per close and key | dv01 per policy |
|---|---|---|---|---|---|
| `pv_acc` | present value and discounting (rule 4: an accumulator over up to 480 months; the discount factors that the shock changes) | 4.85e-06 | 1.42e-01 | 3.28e-01 | 5.39e-02 |
| `mkt_price` | 〃 | 1.16e-06 | 4.40e-02 | 1.22e-03 | 1.04e-02 |
| `mkt_base_price` | 〃 | 7.55e-07 | 4.78e-02 | 1.25e-06 | 5.46e-03 |
| `net_cf` | 〃 | 8.50e-07 | 8.55e-04 | 1.25e-06 | 4.33e-03 |
| `credit_rate` | monthly rates from annual ones, `(1 + r) ** (1/12) - 1` and `1 - (1 - q) ** (1/12)` (rule 1: cancellation), and the rates they come from; the shock reaches the cash flows through the market rate, the credited rate and dynamic lapse | 2.82e-05 | 7.89e-02 | 4.08e-06 | 1.10e-01 |
| `credit_rate_mth` | 〃 | 2.82e-05 | 8.41e-02 | 4.08e-06 | 1.10e-01 |
| `lapse_rate` | 〃 | 3.57e-07 | 6.20e-04 | 1.38e-06 | 5.67e-03 |
| `lapse_rate_mth` | 〃 | 3.17e-06 | 1.50e-02 | 8.78e-07 | 5.44e-02 |
| `av_pp` | compounding balances (rule 2): the account and the in-force chain | 2.52e-06 | 4.81e-03 | 1.31e-06 | 9.23e-03 |
| `pols_if_at_BEF_NB` | 〃 | 4.99e-06 | 3.57e-02 | 2.01e-06 | 6.05e-02 |
| `pols_if_at_BEF_DECR` | 〃 | 3.02e-07 | 8.60e-04 | 1.25e-06 | 1.99e-03 |
| `pols_if_at_BEF_LAPSE` | 〃 | 3.99e-07 | 9.00e-04 | 1.25e-06 | 3.01e-03 |
| `pols_if` | 〃 | 2.50e-07 | 1.83e-04 | 1.25e-06 | 1.54e-03 |
| `pols_lapse` | 〃 | 2.03e-07 | 2.06e-03 | 1.25e-06 | 1.78e-03 |
| `pols_decr_LAPSE` | 〃 | 2.03e-07 | 2.06e-03 | 1.25e-06 | 1.78e-03 |
| `surr_value_pp` | cash flows that are differences of large values or that the lapse change drives (rule 3) | 2.43e-07 | 1.76e-03 | 1.25e-06 | 1.95e-03 |
| `surr_benefit_pp` | 〃 | 2.43e-07 | 1.76e-03 | 1.25e-06 | 1.95e-03 |
| `claim_pp_LAPSE` | 〃 | 2.43e-07 | 1.76e-03 | 1.25e-06 | 1.95e-03 |
| `claims_LAPSE` | 〃 | 4.81e-07 | 1.25e-03 | 1.25e-06 | 2.97e-03 |
| `claims_ALL` | 〃 | 3.35e-07 | 6.10e-04 | 1.25e-06 | 1.80e-03 |
| `withdrawals` | 〃 | 2.22e-07 | 1.16e-04 | 1.25e-06 | 1.12e-03 |

PRECISION.md's first candidates (`pv_acc`, `mkt_price`, `mkt_rate`) do not suffice alone.
- `pv_acc` with `mkt_price` fixes cs01 (4.3e-6) but leaves dv01 at 8.0e-2.
- `mkt_rate` is not needed: the market rate's shock is a whole basis point, which binary32 resolves.
- What it changes downstream is needed: the credited and lapse rates, by cancellation, and the balances they
  compound into.

**What mixed costs** (CPU loop, twins1050, cloud):

| | f64 | f32 | mixed |
|---|---|---|---|
| 1 worker | 3.38 s | 2.39 s | 3.98 s |
| 4 workers | 0.91 s | 0.64 s | 1.08 s |

Mixed costs 1.67x against all-single, and is 18% slower than f64. Its float32 ↔ float64 conversions cost more than
single precision saves on this CPU. That is a CPU result: on the GPU the trade is different (float64 at 1/64 rate on
a GeForce), and the laptop run will measure it.

### Verification without a GPU (`gpu-check-cpu dv01`)

All three variants are `ok`. JSON: `results/cloud/dv01/gpu-check-cpu_<prec>.json`.

| prec | PTX for sm_86 | policy kernel (regs / stack / spills) | item kernel | reduce kernel |
|---|---|---|---|---|
| f64 | 10,296 lines, 3 entries, no externs, 0 fma | 56 / 632 B / 0 | 112 / 928 B / 0 | 20 / 0 / 0 |
| f32 | 12,780 lines | 58 / 440 B / 0 | 112 / 592 B / 0 | 20 / 0 / 0 |
| mixed | 11,126 lines | 56 / 512 B / 0 | 114 / 720 B / 0 | 20 / 0 / 0 |

What ran on the CPU (`dv01_gpu emu`):
- the policy and item threads' own code;
- items in item-major blocks of 128;
- the shuffle tree and warp order for the per-month `net_cf` and the per-item `liability_pv` partials;
- the block-order reduce;
- the same host report.

Not verified before the laptop: as stage 1 (the device host side, the PTX JIT, timings). Also untested: the item
kernel's chunk of up to 65,536 policies (2.6 M threads).

### Timings (cloud CPU only, 4 cores)

| book | precision | loop 1 worker | loop 4 workers | build s |
|---|---|---|---|---|
| shipped (14) | f64 / f32 / mixed | 0.041 / 0.030 / 0.048 s | | 5.2 / 5.7 / 6.1 |
| twins1050 | f64 | 3.38 s | 0.91 s | |
| twins1050 | f32 | 2.39 s | 0.64 s | |
| twins1050 | mixed | 3.98 s | 1.08 s | |
| 14,000 (rows mod 14) | f64 | 40.7 s (344 policies/s) | 10.4 s (1,343 policies/s, 3.9x) | |

GPU builds: 7.3 s (f64), 8.0 s (f32), 10.1 s (mixed).

**The larger laptop book: N = 35,000** (2,500 copies of the 14 shipped policies).
- In the cloud one worker does 344 policies/s in f64. On 8 workers at about 7x that, 35,000 policies take about
  15 s.
- With per-core speed between 0.75x and 1.5x the cloud's, the run stays within 10–20 s.
- This is an estimate from cloud measurements, not a laptop measurement.

### Device memory per policy (with its 39 items)

- Book data: 120 B (f64; less in f32).
- Captured imports: 72 B.
- Per-policy liability_pv: 312 B.
- Item horizons: 312 B (for book_projection_end).
- Error flags: 640 B (16 B for the policy, 16 B per item).
- **Total: about 1.46 KB per policy.** Shared tables are 0.2 MB.
- **Per chunk of C policies:**
  - partials: 8 B × 39 items × C/128;
  - base cash flows: 3 × C/128 × 600 × 8 B (7 MB at C = 65,536).
- **Per resident item thread:** a 0.6–0.9 KB local-memory stack frame (ptxas), against 39 item threads per policy.
- **N = 35,000:** about 51 MB of book-proportional buffers. 1,000,000 policies: about 1.5 GB. These are estimates
  from the allocations, not measurements.

### Differences from BACKEND-TASK.md and why

- **dv01.bin** holds the index-order sums of the per-policy liability_pv copied back from the device (the spec's
  "CPU dv01", bit-equal). `dv01_gpu.bin` holds the device's block-order sums, which are outside the checker's
  1e-9 relative tolerance (5.3e-8 on twins1050).
- **Book projection end** is taken, as the interpreter does, from each policy's last item's horizon, maximised over
  the book.
- **The item kernel's chunk** is all policies up to 65,536. No 0.25 s calibration is made for DV01: each chunk is
  three launches, and the item launch holds 39 × C threads.

### DV01 at 25 bp (`MODEL=dv01_25bp`, the scored DV01; schedule commit 1773674)

Built from `schedule/dv01_25bp.json` with no code change: the bump is a literal of the schedule. The generalisation
from `dv01` to any nested model was in paths only. Checker: `reference/dv01_25bp_expected/check_outputs.py`. JSON in
`results/cloud/dv01_25bp/`.

| check (f64) | result |
|---|---|
| loop shipped | liability_pv 546/546, dv01 36/36, cs01 36/36, all **bit-equal**; PASS |
| loop twins1050, W = 1 | liability_pv 40950/40950, dv01 36/36, cs01 36/36, all **bit-equal**; PASS (3.36 s) |
| loop twins1050, W = 4 | PASS (0.90 s) |
| GPU form on the CPU, shipped / twins1050 | checker PASS / PASS; liability_pv within 2.9e-16 relative (543/546 and 40650/40950 bit-equal: pow_dd against glibc); dv01.bin (index-order sums of the copied-back per-policy liability_pv) bit-equal |
| GPU device-order dv01 (`dv01_gpu.bin`) against index-order | max relative 1.2e-11 (shipped) and 1.7e-9 (twins1050); at most 2.6e-12 of the close's total. Within the precision thresholds (1e-3) by far |
| PTX / ptxas (f64) | 3 entries, no externs, 0 fma; item kernel 112 registers, 928 B stack, 0 spills |
| data-prep | 27 fields, 25 from the data layer, shipped: esg_P, shock_key_months; 0.055 s |

The mixed build and the precision test use the published set (b1cb970): see "Published double sets" above.

### DV01 at 25 bp, the owner's new precision target (lifelib 45dcb40)

Scored: total DV01 and total CS01 at the first close (time 0), each the sum of that close's 12 key-rate values,
within 0.5%. Everything else is information. The published set is now empty, so mixed is the same build as f32.
f64 still passes the checker on both books. Files are in `results/cloud/published45/`. The loop and GPU forms (on
the CPU) give identical figures.

| book | total DV01 at time 0 | total CS01 at time 0 | result | interpreter (coordinator) |
|---|---|---|---|---|
| shipped | 6.04e-5 (ratio **0.012**) | 6.58e-4 (ratio **0.132**) | PASS | 0.007 / 0.137 |
| twins1050 | 6.63e-5 (ratio **0.013**) | 9.16e-5 (ratio **0.018**) | PASS | 0.012 / 0.024 |

Information lines, unchanged from the f32 figures above: liability_pv per policy 3.25e-5; key-rate dv01 per close
≤ 9.5e-5 of the close total; per-policy key rates 7.75e-2 (shipped); cs01 per key 1.26e-2 / 3.53e-2; total CS01 over
all closes 2.0e-3 / 1.8e-3.

### Open points for the coordinator

1. **The GPU's own dv01 cannot meet the checker's 1e-9.** dv01 is a difference of sums whose order differs
   (5.3e-8 relative on twins1050). The checker's tolerance assumes index-order sums.
2. **Mixed is slower than f64 on the CPU** (3.98 s against 3.38 s). Its value is on the GPU, if anywhere: to be
   seen on the laptop.
3. **Only removal of single members was tested.** A smaller set (for example one that replaces several cash-flow
   members by one variable they feed into) may exist.

## Open points for the coordinator (stage 1)

1. **Untested on a device:** the GPU host side, the PTX 8.1 JIT under the CUDA 13 driver, and the per-thread stack
   (up to 4.7 KB). If `gpu-run` fails on the laptop, its JSON carries the driver error.
2. **MYGA (ii):** the f32 margin is small (9.43e-6 against 1e-5) and depends on float32 pow rounding.
   `mort_rate_mth` is the cancellation point; declaring it double would follow PRECISION.md's rule 1. We did not
   change the double set.
3. **Mojo's own `**` should not be used by any Mojo route** without an accuracy check (2.8e-10 in f64, 2e-5 in f32).
4. **Use an absolute `--out` with the runner.** It runs `run.sh` from the platform folder, so a relative `--out`
   lands in the wrong place. Its default is absolute.
