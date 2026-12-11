# .NET loop form: where the time goes, and the native maths calls (diagnostic, CPU only)

Laptop, WSL2 Ubuntu 24.04, Ryzen 7 5800H; .NET 10.0.16 (RyuJIT), glibc 2.39, g++ 13.3.0. On mains, Windows power
mode Best performance (read from Windows before step 3). Machine not otherwise cleared: other programs may have been
open.

**Nothing in the main back end or the main results was changed.**
- All work was done in a copy, `backends/dotnet-diag/`. It is local only, kept out of git by `.git/info/exclude`.
- Its changes against `backends/dotnet/` are in `dotnet-diag.diff`. Each variant sits behind a compile symbol
  (`PILOT_DEFS`), and with no symbol the copy's code is the main back end's.
- Profiler: Ubuntu's `perf` 6.8.12 (`linux-tools-generic`, installed with the owner's approval), sampling cpu-clock
  at 1999 Hz with `DOTNET_PerfMapEnabled=1`.
- `DOTNET_EnableWriteXorExecute=0` was also set while profiling. Without it, the JIT code sits in a
  `memfd:doublemapper` mapping that perf cannot name.

## 1. Time split: MYGA and VA, loop f64, 1 worker, timing book

Shares are of the main thread's samples in the 5 timed runs (start-up, JIT and the warm-up run excluded); script
`cat.py`, data `profile-split.json`. Best timed run under perf: MYGA 1.128 s, VA 1.688 s.

| share of time | MYGA | VA |
|---|---|---|
| generated month code (`Backend.M::*`, inlined helpers included) | 56.1% | 75.2% |
| driver (`LoopMain.Policy`: month loop, totals) | 2.8% | 7.2% |
| run-time helpers out of line | 0.0% | 1.5% (`R.U`, where the JIT declined to inline it) |
| maths in glibc, core: `__expm1_fma` / `__log1p_fma` / `__ieee754_pow_fma` | 35.9% (15.5 / 12.9 / 7.6) | 14.0% (4.5 / 4.2 / 5.2; `fmod` 0.1) |
| maths in glibc, entry wrappers: `pow@GLIBC_2.2.5`, `__w_log1p`, plt | 3.3% (2.05 / 1.02 / 0.15) | 0.9% (0.48 / 0.40) |
| managed-to-native transition: `Math.Pow`'s FCall thunk in libcoreclr | 0.32% | 0.02% |
| managed-to-native transition: IL stubs, `JIT_PInvokeBegin/End` | none | none |
| runtime (libcoreclr, other), kernel, JIT | 1.4% | 1.0% |

**Run-time helpers** (index `Ix`/`U`, history `Hist`, checked division `DivF`/`FloorDivI`/`ModI`/`ModF`/`FloorDivF`,
rounding `RoundN`/`RoundI`):
- They are `AggressiveInlining`, so in the build as it is their time is part of the generated code's share. A
  sampling profiler cannot separate it.
- To see them, a variant marks them `NoInlining` (`DIAG_NOINL`). MYGA then takes 1.733 s (+54%) and VA 3.089 s
  (+83%), and the helpers' own time is:
  - MYGA: 28.0%. `U` 9.7, `Hist` 6.8, `FloorDivI` 5.8, `Ix` 4.3, `ModI` 1.1, `DivF` 0.3.
  - VA: 43.4%. `U` 16.5, `Hist` 12.5, `Ix` 10.1, `FloorDivI` 2.1, `DivF` 1.0, `ModI` 1.0, `FloorDivF` 0.1.
  - Rounding: under 0.1% in both.
- These are shares of a slower build and include the calls' own cost. They rank the helpers but are not their share
  of the real build.
- The difference method also fails here: the generated code without its helpers takes longer in the variant
  (0.667 s for MYGA) than the real build's generated code with them inlined (0.633 s). So inlining changes the code
  around the helpers too.

Calls per timing run (`DIAG_COUNT`; memoisation is off in the main build, 0 memoised sites):

| model | policies | pow | expm1 | log1p |
|---|---|---|---|---|
| MYGA timing | 11,200 | 15,098,400 | 14,562,400 | 14,562,400 |
| ULSG timing | 9,000 | 4,559,000 | 13,968,000 | 13,968,000 |
| VA timing | 6,647 | 4,156,687 | 8,322,044 | 8,322,044 |
| DV01 shipped | 14 | 973,253 | 692,091 | 692,091 |

## 2. How the maths is called, and 100 million calls of each

- **expm1, log1p** (`src/R.cs`, LOOPFORM): `[DllImport("libm.so.6")]` with `[SuppressGCTransition]`, blittable
  `double -> double`.
  - The JIT inlines the P/Invoke: a direct call through the import cell, with no IL stub and no GC transition frame.
    The profile shows no stub at all.
  - glibc's `expm1` goes straight to `__expm1_fma`. `log1p` passes its errno wrapper `__w_log1p` first.
- **Math.Pow** reaches glibc as follows:
  1. It is a JIT intrinsic and an FCall into libcoreclr, which needs no GC transition.
  2. The FCall is a 4-instruction thunk (`push rbp; mov rbp,rsp; pop rbp; jmp pow@plt`).
  3. libcoreclr imports `pow` at version GLIBC_2.2.5, the old compatibility entry with the SVID/errno wrapper.
  4. That wrapper calls `__ieee754_pow_fma`.
- **The C/C++ back end** (`backends/cpp/pyrt.h`):
  - pow goes through a pointer to `__pow_finite@GLIBC_2.15`, resolved once with `dlvsym`. That is glibc's pow core
    with no wrapper.
  - expm1 and log1p are called directly; its binary imports `expm1@GLIBC_2.2.5` and `log1p@GLIBC_2.2.5`.

The micro-benchmark (`microbench/`):
- 100,000,000 calls per form, on 4,096 arguments sampled from the MYGA run (every 97th call, `args-myga/`);
  throughput (independent calls, summed); best of 5.
- .NET with the loop form's project settings; C++ with the C/C++ back end's `CXXFLAGS`
  (`-O3 -march=native -flto=auto -fno-fast-math -fno-math-errno -fopenmp`).
- .NET ran twice, before and after C++. ns/call includes the loop: the loop alone takes 0.75 ns.
- Every form of one function gave the same sum.

| function | form | .NET ns/call (run 1 / run 2) | C++ ns/call |
|---|---|---|---|
| pow | `Math.Pow` (current: FCall -> `pow@GLIBC_2.2.5`) | 10.76 / 10.56 | |
| pow | DllImport `pow` (`pow@@GLIBC_2.29`) + SuppressGCTransition | 10.99 / 10.74 | 10.13 (plain `pow`) |
| pow | unmanaged function pointer `pow` + SuppressGCTransition | 10.92 / 10.82 | |
| pow | unmanaged function pointer `__pow_finite@GLIBC_2.15` + SuppressGCTransition | 8.09 / 8.02 | 7.34 (the back end's route) |
| pow | DllImport / function pointer, with GC transition | 11.57 / 11.62, 11.40 / 11.50 | |
| expm1 | DllImport + SuppressGCTransition (current) | 3.92 / 3.78 | 3.96 |
| expm1 | function pointer + SuppressGCTransition | 3.82 / 3.86 | |
| expm1 | DllImport / function pointer, with GC transition | 4.51 / 4.55, 4.29 / 4.29 | |
| log1p | DllImport + SuppressGCTransition (current) | 4.88 / 4.94 | 4.48 |
| log1p | function pointer + SuppressGCTransition | 4.86 / 4.91 | |
| log1p | DllImport / function pointer, with GC transition | 5.61 / 5.63, 5.56 / 5.52 | |

Reading:
- A GC transition costs 0.6 to 0.8 ns per call. The back end already avoids it: SuppressGCTransition for expm1 and
  log1p, and an FCall for pow.
- DllImport and function pointers cost the same.
- expm1 costs the same as from C++; log1p is 0.4 ns slower.
- The real difference from C++ is pow's glibc entry point, not the transition:
  - `__pow_finite` saves about 2.7 ns per call against `pow` (either version).
  - The C++ back end already uses it. .NET through the same pointer is within 0.7 ns of C++.
- Against MYGA's 15.1 M pow calls, 2.7 ns per call is 0.041 s of 1.128 s, so about 3.6% expected.

## 3. The low-overhead call forms in the full model: MYGA, ULSG, VA, DV01, loop f64, 1 worker

The transition itself is not a measurable share (0.3% at most; no stubs). Step 3 was run anyway, because step 2
showed a pow entry point worth about 3% on MYGA. Variants of the copy (`dotnet-diag.diff`):
- `base`: the current code.
- `powdirect`: R.Pow calls DllImport `pow` + SuppressGCTransition.
- `fnptr`: pow, expm1 and log1p through `delegate* unmanaged[SuppressGCTransition]`.
- `powfinite`: R.Pow calls `__pow_finite@GLIBC_2.15` through such a pointer (the C++ back end's route); expm1 and
  log1p as now.

**Outputs:** every variant's output files are byte-identical to base's on:
- shipped and timing (MYGA, ULSG, VA);
- shipped and twins1050 (DV01).

The runner's f64 checks (`verify`, `verify_dv01`) pass for all, and no error flags were raised.

**Timing:** 5 rounds, each round every variant once per model, the order rotated per round; one timed run after a
warm-up per process (`step3.py`, data `step3.json`). The table gives best of 5 (median in brackets):

| model | book | base s | powdirect s | fnptr s | powfinite s | powdirect | fnptr | powfinite |
|---|---|---|---|---|---|---|---|---|
| MYGA | timing | 1.1129 (1.127) | 1.1197 (1.142) | 1.1261 (1.142) | 1.0888 (1.097) | +0.6% | +1.2% | **-2.2%** (median -2.7%) |
| ULSG | timing | 0.9158 (1.016) | 0.9143 (0.951) | 0.9178 (0.943) | 0.9110 (0.999) | -0.2% | +0.2% | -0.5% |
| VA | timing | 1.6275 (1.657) | 1.6273 (1.669) | 1.6016 (1.659) | 1.6127 (1.641) | -0.0% | -1.6% | -0.9% |
| DV01 | twins1050 | 4.6067 (4.783) | 4.8126 (4.912) | 4.9165 (5.046) | 4.7163 (4.782) | +4.5% | +6.7% | +2.4% (median 0.0%) |

- ULSG's rounds spread by 10%, and DV01's by 5%. Below those spreads the differences are noise.
- The one consistent result is `powfinite` on MYGA: all 5 of its rounds are below base's median. It gains -2.2%
  (best) or -2.7% (median), short of the 3.6% the micro-benchmark predicts.

## 4. Result

- **Time split:**
  - MYGA spends 56% of its time in the generated month code and 39% in glibc's maths (expm1 15.5, log1p 12.9, pow
    7.6, entry wrappers 3.3).
  - VA spends 75% in the generated month code and 15% in the maths.
  - The run-time helpers are inlined and cannot be separated; out of line, the index and history reads (`U`, `Hist`,
    `Ix`) lead.
  - The managed-to-native transition is 0.3% (MYGA) and 0.02% (VA).
- **Calls:**
  - expm1 and log1p are already DllImport + SuppressGCTransition, inlined by the JIT.
  - `Math.Pow` is an FCall thunk to glibc's old `pow@GLIBC_2.2.5` wrapper.
  - Per call, .NET equals C++ on expm1 and is 0.4 ns slower on log1p.
  - On pow it is 3.4 ns slower, almost all from the entry point: the C++ back end calls `__pow_finite`.
- **Low-overhead forms:** outputs are bit-identical. No variant gains 3% or more on any model. The best is pow through
  `__pow_finite` on MYGA (-2.2% best, -2.7% median); elsewhere the differences are within noise.
- So by the instruction's rule there is nothing to propose for the main back end, and it is unchanged. If a 2% to 3%
  gain on MYGA alone is wanted, `powfinite` is the change (`dotnet-diag.diff`, `DIAG_POWFINITE`). That is the
  coordinator's call.

## Files

- `SUMMARY.md`: this file.
- `dotnet-diag.diff`: the copy's changes (R.cs, run.sh) against `backends/dotnet/`.
- `profile-split.json`, `cat.py`: step 1.
- `counts/`: calls per model.
- `args-myga/`: the sampled arguments.
- `microbench/`: Bench.cs, Bench.csproj, bench.cpp, run_bench.sh, results/: step 2.
- `step3.json`, `step3.log`, `step3.py`: step 3.
