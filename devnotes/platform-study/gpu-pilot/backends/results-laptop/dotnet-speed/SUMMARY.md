# .NET loop form, speed experiment (CPU, f64 first)

The owner lifted one rule for this experiment: the extent of caching no longer has to match the other platforms.
Still fixed:
- the per-policy arithmetic: the schedule's operations as written, with no fast-math or reordering;
- the outputs;
- every f64 checker and f32 precision test;
- the schedule's index and history checks that set error flags, which stay wherever they could fire.

The work was done in a local copy, `backends/dotnet-speed` (not committed). Every change sits behind a switch.
`dotnet-speed.diff` here is the full source change against `backends/dotnet`. The main back end is unchanged.

## Method

- **Machine:** laptop on mains, Windows power mode Best performance, idle. WSL2 Ubuntu 24.04, 16 logical CPUs, .NET 10.0.
- **Comparison** (`scripts/compare.py`):
  - MYGA, ULSG and VA on the timing book; DV01 on twins1050. Loop form, f64, 1 worker.
  - The two states are interleaved: per round, one process for each state (warm-up plus 1 timed run), with the order alternating between rounds.
  - 5 rounds, then 5 more, up to 15, while a model's two sides are not separated.
  - **Separated** means best and median both move more than 1% in the same direction; **equal** means both are within 1%.
  - Some comparisons were repeated, and every repeat is shown.
- **Rule:** keep a change if it gains at least 3% on some model and loses on none. Each change is measured on top of the changes already kept.
- **Checks after each change** (`scripts/checks.py`): the runner's f64 checks (`run_platforms.verify` / `verify_dv01`) on shipped and timing (DV01: shipped and twins1050). Byte identity with the main back end's outputs is recorded as information.

## Results per change

Cells: best seconds (median); change best (median); rounds; verdict.

### 1. `PILOT_HOIST=1` as the baseline (run-time memo of every pow, expm1 and log1p site): kept

| model | book | main | PILOT_HOIST=1 | change | rounds | verdict |
|---|---|---|---|---|---|---|
| MYGA | timing | 1.0998 (1.1330) | 0.7415 (0.7463) | −32.6% (−34.1%) | 5 | faster |
| ULSG | timing | 0.9155 (0.9832) | 0.7143 (0.7240) | −22.0% (−26.4%) | 5 | faster |
| VA | timing | 1.5856 (1.6443) | 1.5147 (1.5618) | −4.5% (−5.0%) | 5 | faster |
| DV01 | twins1050 | 4.6211 (4.6348) | 3.6146 (3.7050) | −21.8% (−20.1%) | 5 | faster |

The earlier measurement is confirmed on all four models. The f64 checks pass, with outputs byte-identical to main.

### 2. Caching decided at generation time (`PILOT_SPEED=cache`): kept

Each pow, expm1 and log1p site is classified when the code is generated:
- **(a)** another site in the same month step has an identical argument expression: compute it once.
- **(b)** the arguments depend only on policy data and constants: compute once per policy in `Init`.
- **(c)** the arguments change only with one `floordiv(t, 12)` step (t, t + a policy constant, or a same-delay cell whose body is just that): recompute only when that key changes.

All other sites keep the run-time memo.

A cached site stores the error flags its computation raised and merges them into the policy's flags at every use. A flag therefore fires in the same policies as before.

| model | book | change 1 | + caching | change | rounds | verdict |
|---|---|---|---|---|---|---|
| MYGA | timing | 0.7383 (0.7572) | 0.7230 (0.7438) | −2.1% (−1.8%) | 10 | faster (< 3%) |
| ULSG | timing | 0.6868 (0.7162) | 0.6731 (0.6873) | −2.0% (−4.0%) | 5 | faster |
| VA | timing | 1.5538 (1.5854) | 1.4953 (1.5532) | −3.8% (−2.0%) | 5 | faster |
| DV01 | twins1050 | 3.6312 (3.6924) | 3.6313 (3.6934) | +0.0% (+0.0%) | 5 | equal |
| *repeat* VA | timing | 1.5403 (1.5583) | 1.5472 (1.5737) | +0.4% (+1.0%) | 5 | equal |
| *repeat* ULSG | timing | 0.7029 (0.7196) | 0.6441 (0.6607) | −8.4% (−8.2%) | 5 | faster |

The change is kept on ULSG, which beats 3% in the repeat. No model loses. The gain is modest, as the diagnostic predicted: a memo hit is already cheap, so moving a site out of the memo saves only the comparison and the load.

The f64 checks pass, with outputs byte-identical to main.

**Sites per model:**

| model | sites | (a) same argument in the month step | (b) once per policy | (c) on the `t//12` step | run-time memo | in constants (already once per policy) |
|---|---|---|---|---|---|---|
| MYGA | 13 | 0 | 1 `pow(1+gmir, 1/12)` | 1 `pow(1.025, t//12)` | 9 | 2 |
| ULSG | 7 | 0 | 0 | 3: `pow(1.025, t//12)`; `log1p(crediting_rate_ann)` and `expm1(log1p(..)/12)` with a constant key (once per policy, at first use)\* | 4 | 0 |
| VA | 5 | 0 | 0 | 1 `pow(1.025, 11 + t//12)` | 4 | 0 |
| DV01 (M 13, V 14) | 27 | 0 | 0 | 1 (V: `pow(1.025, t//12)`) | 26 | 0 |

\* These two ULSG arguments are policy constants, but they pass through a month cell (`crediting_rate_ann`), whose value `Init` does not yet have. They are therefore cached at the site with a constant key: computed at the first month that uses them, then reused for the rest of the policy. In effect they are class (b).

**Why class (a) is empty in every model:** DV01's 13 repeated expressions are between the policy level (M) and the item level (V), which never share a month step.

**Why the memo sites stay monthly:** mortality, lapse and crediting depend on the month through `is_active`, month comparisons of `duration_mth`, or market parameters. DV01's keyed `mkt_rate` and `mkt_price` pows depend on run-time parameters.

### 3. History of depth 1 or 2 as scalar fields (`PILOT_SPEED=cache,hist`): kept

**Design.** For every ring of depth ≤ 2, the state also keeps fields `h0…h{depth}`. They are rotated where the ring is written (`h2=h1; h1=h0; h0=c`), and the ring writes stay.

A read of `X[t − k]` qualifies when:
- k is a constant;
- the reader has the same delay as X;
- the read is inside the ring's depth.

The age is k, minus 1 when X comes after the reader in the month. A qualifying read becomes `(m >= 0) ? s.h{age}_X : <the original ring read with its R.Hist check>`.

**Why the error flags are unchanged.** `R.Hist` flags three conditions: m < 0, m > latest, and latest − m > depth. For these reads the last two are decided by constants, and the generator admits a read only when they cannot fire. The run-time test sends m < 0 to the original ring read, which raises the HIST flag and returns the same stale slot as before. So the check still sits wherever it could fire.

| model | book | change 2 | + history scalars | change | rounds | verdict |
|---|---|---|---|---|---|---|
| MYGA | timing | 0.7277 (0.7487) | 0.6832 (0.7074) | −6.1% (−5.5%) | 5 | faster |
| ULSG | timing | 0.6432 (0.6670) | 0.5564 (0.5990) | −13.5% (−10.2%) | 5 | faster |
| VA | timing | 1.5074 (1.5470) | 1.5022 (1.5368) | −0.3% (−0.7%) | 10 | equal |
| DV01 | twins1050 | 3.6702 (3.7057) | 3.4521 (3.5712) | −5.9% (−3.6%) | 5 | faster |

The f64 checks pass, with outputs byte-identical to main.

**Histories per model:**

| model | rings | rings of depth ≤ 2 (qualify) | history reads | reads served by a scalar |
|---|---|---|---|---|
| MYGA | 12 | 11 | 33 | 29 |
| ULSG | 24 | 22 | 30 | 25 |
| VA | 57 | 37 | 139 | 77 |
| DV01 M | 7 | 7 | 26 | 26 |
| DV01 V | 7 | 7 | 26 | 26 |

The reads not served are deeper rings, reads from a cell of another delay, and reads with a non-constant month.

### 4. Hot state in locals (`PILOT_SPEED=cache,hist,locals`, VA only): dropped

This change applies only to VA's split month (175 cells in parts of 24); the other models' generated code is identical to change 3. In each part:
- the cells' bodies are written into the part;
- a cell computed in the part is a C# local;
- a cell from an earlier part is loaded once at the part's start (109 loads across the 8 parts);
- every cell of the part is written back to the state once at its end.

The arithmetic and its order are the cells' own.

| model | book | change 3 | + locals | change | rounds | verdict |
|---|---|---|---|---|---|---|
| VA | timing | 1.5452 (1.5612) | 1.4713 (1.5234) | −4.8% (−2.4%) | 5 | faster |
| *repeat* VA | timing | 1.5575 (1.5854) | 1.5506 (1.5709) | −0.4% (−0.9%) | 5 | equal |
| *repeat* VA | timing | 1.5294 (1.5777) | 1.5122 (1.5821) | −1.1% (+0.3%) | 15 | not separated |

The first gain did not reproduce, so the change is dropped. The checks passed, with outputs identical to main.

The likely reason: RyuJIT already keeps the cells it reads within a part in registers or the cache. VA's time is spread over 175 short cells, not concentrated in repeated loads.

### 5. Ahead-of-time compilation (PublishAot) of the change-3 code: dropped

**How it was built.**
- Same generated code as change 3, built by `dotnet publish -p:PublishAot=true -p:IlcInstructionSet=native`.
- Linker: gcc via `CppCompilerAndLinker=gcc`, so clang was not needed and not installed.
- Packages: the NativeAOT compiler packages, Microsoft.DotNet.ILCompiler and its linux-x64 runtime package 10.0.16, downloaded from nuget.org into the toolchain's NuGet folder in the WSL home.
- One source change, compiled only into the AOT build (`#if AOT` in `src/Data.cs`): the result line's JSON goes through a source-generated serializer context. NativeAOT cannot create System.Text.Json's reflection converters, and the first AOT binary failed on its result line.

| model | book | JIT (change 3) | AOT | change | rounds | verdict |
|---|---|---|---|---|---|---|
| MYGA | timing | 0.7209 (0.7250) | 0.9643 (0.9725) | +33.8% (+34.1%) | 5 | slower |
| ULSG | timing | 0.5935 (0.6136) | 0.6517 (0.6555) | +9.8% (+6.8%) | 5 | slower |
| VA | timing | 1.5213 (1.5592) | 2.1219 (2.1680) | +39.5% (+39.0%) | 5 | slower |
| DV01 | twins1050 | 3.5685 (3.6326) | 3.9084 (3.9376) | +9.5% (+8.4%) | 5 | slower |

Start-up: whole process, shipped book, no timed run, best (median) of 5, interleaved.

| model | main (JIT) | change 3 (JIT) | AOT |
|---|---|---|---|
| MYGA | 0.127 (0.129) s | 0.128 (0.128) s | 0.009 (0.009) s |
| ULSG | 0.121 (0.122) s | 0.120 (0.122) s | 0.009 (0.009) s |
| VA | 0.191 (0.193) s | 0.186 (0.189) s | 0.026 (0.026) s |
| DV01 | 0.325 (0.330) s | 0.342 (0.353) s | 0.053 (0.054) s |

**Build cost.** An AOT publish takes 7–8 s per model, against 3.2–3.7 s for a JIT build. The binary is 2.6–2.9 MB and needs no .NET runtime.

**Why it was dropped.** AOT cuts start-up by 100–290 ms per process, but runs 10–40% slower. The f64 checks pass, with outputs byte-identical to main.

**Likely reasons (not profiled).**
- The JIT compiles the hot loop at tier 1 with dynamic PGO.
- The JIT treats `static readonly` values set at start-up as constants. These include the model's constants and the book's arrays.
- NativeAOT has neither.

## Best state: changes 1, 2 and 3 (`PILOT_HOIST=1 PILOT_SPEED=cache,hist`), JIT

### Against the main back end, loop f64, 1 worker (the final before/after table)

| model | book | main | best state | change | rounds | verdict |
|---|---|---|---|---|---|---|
| MYGA | timing | 1.1197 (1.1256) | 0.7116 (0.7390) | **−36.4%** (−34.3%) | 5 | faster |
| ULSG | timing | 0.9474 (0.9574) | 0.5975 (0.6002) | **−36.9%** (−37.3%) | 5 | faster |
| VA | timing | 1.6506 (1.6584) | 1.5554 (1.5702) | **−5.8%** (−5.3%) | 5 | faster |
| DV01 | twins1050 | 4.7558 (4.7844) | 3.4904 (3.6181) | **−26.6%** (−24.4%) | 5 | faster |

### Other workers and f32 (100,000 policies; DV01 twins1050; 5 interleaved rounds)

| model | book | workers | prec | main | best state | change |
|---|---|---|---|---|---|---|
| MYGA | 100000 | 8 | f64 | 1.6218 (1.6553) | 1.0379 (1.0686) | −36.0% (−35.4%) |
| ULSG | 100000 | 8 | f64 | 1.6898 (1.7719) | 1.1576 (1.1803) | −31.5% (−33.4%) |
| VA | 100000 | 8 | f64 | 4.3391 (4.3832) | 4.0249 (4.0903) | −7.2% (−6.7%) |
| DV01 | twins1050 | 8 | f64 | 0.7432 (0.7637) | 0.5710 (0.5892) | −23.2% (−22.9%) |
| MYGA | 100000 | 16 | f64 | 1.1092 (1.1217) | 0.7631 (0.7790) | −31.2% (−30.6%) |
| ULSG | 100000 | 16 | f64 | 1.1642 (1.1760) | 0.8516 (0.8671) | −26.8% (−26.3%) |
| VA | 100000 | 16 | f64 | 3.2203 (3.2725) | 3.0778 (3.0821) | −4.4% (−5.8%) |
| DV01 | twins1050 | 16 | f64 | 0.4913 (0.5044) | 0.4011 (0.4037) | −18.4% (−20.0%) |
| MYGA | 100000 | 8 | f32 | 1.7190 (1.7339) | 1.0952 (1.1306) | −36.3% (−34.8%) |
| ULSG | 100000 | 8 | f32 | 1.8027 (1.8134) | 1.2285 (1.2402) | −31.9% (−31.6%) |
| VA | 100000 | 8 | f32 | 4.4037 (4.4932) | 4.2043 (4.2521) | −4.5% (−5.4%) |
| DV01 | twins1050 | 8 | f32 | 0.6958 (0.7178) | 0.5200 (0.5365) | −25.3% (−25.3%) |

### Correctness of the best state

- **f64 checks:** pass on all four models, shipped and timing (DV01: shipped and twins1050). Outputs are byte-identical to the main back end's.
- **f32:** outputs are byte-identical to the main back end's f32 outputs. The runner's precision test (`precision/precision_check.py`, run as `run_platforms.precision_tests` runs it) passes on every model, against the build's own f64 and against the reference f64. The figures are the same as main's:
  - MYGA: worst monthly total 1.27e-4 (limit 1e-3); cash-flow sums 9.1e-7 (limit 1e-5); state 1.4e-5 (limit 1e-3); discrete identical.
  - ULSG: 3.5e-5, 1.4e-7, 1.3e-4; discrete identical.
  - VA: 9.5e-5, 2.9e-6, 1.3e-5.
  - DV01: total DV01 / CS01 at time 0 at 0.37 (shipped) and 0.41 (twins1050) of the 0.5% limit.

### Elsewhere: did anything get worse?

- **Build time (f64, fresh build folder, 2 interleaved rounds):** main 2.8–3.7 s, best state 2.8–3.7 s per model; the difference is within ±0.1 s, apart from single noisy builds.
- **Generated code size:** +5% (MYGA) to +8% (ULSG) bytes. See `gen-counts/sizes.txt`.
- **Start-up:**
  - MYGA, ULSG and VA: unchanged.
  - DV01: the shipped-book process is 17 ms slower (0.325 → 0.342 s best, 0.330 → 0.353 s median). This is likely the extra generated code being JIT-compiled.
  - That is the only measured loss. It is per process, not per policy.

## Which kept changes are .NET-specific

All three kept changes are generator decisions on the schedule, so **any back end's generator could make them**. How much they gain depends on the compiler:

1. **Run-time memo of pow/expm1/log1p (`PILOT_HOIST`): generic.** Its gain is larger in .NET than it would be in C++, because .NET's `Math.Pow` costs 10.7 ns per call against 7.3 ns for glibc called directly from C++ (the diagnostic's micro-benchmark). A C compiler cannot make this transformation itself: these calls are not pure for it while errno is live.
2. **Caching decided at generation time: generic.** It needs only the schedule's dependency information. No compiler does it, because it relies on knowing that a value changes only on the `t//12` step.
3. **History scalars: generic as a transformation.** Part of its gain is .NET-specific. In .NET every ring read is an array load with a bounds check plus the `R.Hist` test and mask, and RyuJIT does not remove them. A C++ compiler pays no bounds check, so the gain there would likely be smaller, but not zero, since the ring is still memory.

Both dropped changes were aimed at .NET:
- change 4 at RyuJIT's handling of struct fields;
- change 5 (AOT) at its start-up and code generation.

## Files

- `dotnet-speed.diff`: the source change against `backends/dotnet`. It covers:
  - `gen/Gen/Gen.cs`: the switches `cache`, `hist` and `locals` in `PILOT_SPEED`;
  - `src/R.cs`: `R.Use`;
  - `src/Data.cs`: the AOT JSON context under `#if AOT`;
  - `run.sh`: build stamp.
- `scripts/`:
  - `patch23.py`, `patch4.py`, `patch5.py`: the generator and source changes, as applied to the copy;
  - `compare.py`: interleaved A/B;
  - `checks.py`: f64 checks and identity;
  - `prec.py`: f32 precision test;
  - `finalt.py`: workers, f32 and start-up;
  - `aot1.sh`: AOT publish;
  - `bld.sh`, `cmp.sh`, `chk.sh`, `st2.sh`, `st4.sh`, `aot2.sh`, `final.sh`, `keys.sh`: the driver scripts.
- `json/`:
  - every comparison (`A--B.json`). For a repeated comparison only the last run's file was kept; the tables above give every run.
  - the checks per state (`checks-<state>-f64.json`);
  - the f32 precision results (`precision-f32.json`);
  - the workers, f32 and start-up measurements (`final.json`).
- `gen-counts/`: the generator's site, ring and read counts per state, and the generated-code and AOT binary sizes.
