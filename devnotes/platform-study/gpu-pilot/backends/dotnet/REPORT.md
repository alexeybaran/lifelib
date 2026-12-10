# dotnet: back-end report

Numbers marked "cloud" were measured on the agent's machine (4 cores, shared, no GPU). Laptop numbers come from the
runner. Schedules, spec and checkers: lifelib `claude/loop-gpu-pilot` commit **`a01b7a0`** (its schedules equal
`8bd26eb`'s). Results of this round: `results-cloud/a01b7a0/`. Earlier rounds' files stay in `results-cloud/` as history.

## Summary

- **No GPU execution was done in the cloud.**
- **What is delivered:**
  - **Loop form:** MYGA, ULSG, VA and DV01 (`dv01`, 1 bp, scored; `dv01_25bp`, the optional extra) in **f64 and f32**.
    `mixed` runs the f32 build (every published double set is empty).
  - **GPU form:** native .NET with ILGPU 1.5.3, for the same models and variants.
    - Default route `ilgpu-libdevice`: NVIDIA libdevice maths through libNVVM.
    - Route `ilgpu-software`: ILGPU.Algorithms' software maths, kept for comparison.
    - DV01 follows the prescribed mapping: a policy kernel, then an item kernel item-major.
  - **Everything is C#:**
    - the generator from the schedule (`gen/Gen`);
    - the check orchestration (`Gen check-cpu`);
    - the native data preparation (`Gen data-prep`, the task P2 data layer).

    `setup.sh`, generate, build and run need no Python (`results-cloud/no-python.txt`). The only Python left is the evaluator's checkers and `precision_check.py`, which `gpu-check-cpu` calls.
  - **Data:** `./run.sh data-prep MODEL OUT` builds every input field the schedule names from lifelib's model folder and its CSVs. Rerun for this round: every prepared field equals the old one (maximum difference 0) for all five schedules.
- **This round (`8bd26eb` / `a01b7a0`):**
  1. **The stable forms:** `expm1` and `log1p` are native (libdevice `__nv_expm1`/`__nv_log1p`, `f` variants in f32). On domain error or overflow they give the native result and set no flag (`log1p(-1) = -inf`, `log1p(x < -1) = NaN`).
  2. **One-route CS01:** cs01 = Σⱼ cf[m][j] · (P_k − P_base). Each price is in the build's precision; the difference and the sum are in binary64. This is done on the CPU and in the GPU host report, from the reduced cash flows.
  3. **The f32 build has no float64 work in its month loop:**
     - **Reduction:** the per-thread value, the shuffle tree and the warp-order adds are float32. The block's sum is widened to float64 once, by the thread that writes the partial. Partials, the reduce kernel and the totals stay float64. DV01's liability_pv block sums and net_cf partials follow the same rule.
     - **Rounding** is in the build's own precision.
     - **The per-thread output buffer** is float32 too.

     Float64 instructions in the f32 month loop drop from 46 / 106 / 80 / 35 to **4 / 4 / 4 / 2** (MYGA / ULSG / VA / DV01 item kernel). What remains is the one widening and store of the block partial, plus the shipped book's per-policy write. The libdevice `powf`, `expm1f` and `log1pf` bodies hold no float64 instruction.
  4. **The per-call-site memo covers `expm1` and `log1p` too,** but since the alignment round it is **off by default** (rule R3) and runs only as the labelled extra `PILOT_HOIST=1`. With it on, MYGA f64 on 1 worker takes 0.70 s instead of 1.01–1.14 s, and DV01 3.19 s instead of 4.55 s, with bit-identical outputs.
- **Three things to know about .NET's GPU route:**
  1. **libdevice is the default.** The laptop investigation showed ILGPU.Algorithms' software `pow` is 90% of the float64 kernel time, and that libdevice brings ILGPU to CUDA's speed.
     - libNVVM and libdevice come from NVIDIA's `nvidia-nvvm` 13.5.79 wheel: the investigation's wheel, the laptop's CUDA 13. `setup.sh` fetches it with curl, checks its sha256 and unzips it; no Toolkit, no Python.
     - The host refuses to run the default route without libdevice, rather than falling back silently.
  2. **Optional, off by default (R3): `PILOT_HOIST=1` memoises `pow`, `expm1` and `log1p` per call site on their last arguments,** generated from the schedule.
     - A call on per-policy constants runs once per policy, and one on a yearly argument once a year.
     - It is exact: the same arguments give the same result and the same flags, merged at each use. A zero argument to `expm1`/`log1p` is always recomputed, so −0 and +0 keep their own results.
     - It reaches 11 / 7 / 5 / 27 call sites (MYGA / ULSG / VA / DV01 both levels). The default build calls them at every use, as the schedule says.
  3. **FMA contraction is left to ptxas,** the driver's default, which the native-maths rule allows. Kernels load through ILGPU's own API.

## Tool chain

| item | value |
|---|---|
| language and version | C# 14, .NET SDK 10.0.405 (runtime 10.0.16), pinned in `setup.sh` |
| CPU compiler / JIT and flags | Roslyn, Release; RyuJIT at run time (tiered compilation, dynamic PGO: defaults). RyuJIT does not contract multiply and add into an FMA; .NET has no fast-math. float runs in binary32 (SSE) |
| parallel mechanism for W workers | threads; tasks of clamp(ceil(N/(8W)), 64, 4096) consecutive policies from an `Interlocked.Add` counter; per-worker totals added in worker order; W = 1 runs on the calling thread. Each worker allocates its own state, rings and totals on its own thread |
| GPU route | **native ILGPU 1.5.3 + ILGPU.Algorithms 1.5.3** (NuGet, pinned). It is maintained, needs only the NVIDIA driver, supports float64, warp shuffles, shared and local memory, and has a CPU accelerator for checking without a GPU. Default `ilgpu-libdevice`: `ContextBuilder.LibDevice(libnvvm.so.4, libdevice.10.bc)` and a `PTXBackend` with `NvvmAPI`. `ilgpu-software`: `PILOT_GPU_ROUTE=ilgpu-software` |
| GPU compiler and FMA | ILGPU PTX back end (O2, `MathMode.Default`), loaded by ILGPU, assembled by the driver; FMA contraction: ptxas default |
| CUDA needed | driver only (CUDA 13 on the laptop). libNVVM and libdevice from the `nvidia-nvvm` 13.5.79 wheel (Linux x86_64, sha256 6344a46b…); ptxas, for `gpu-check-cpu` only, from the `nvidia-cuda-nvcc` 13.5.79 wheel (sha256 076e24ca…) |
| `pow`, `expm1`, `log1p` | CPU: `Math.Pow` / `MathF.Pow` after CPython's special cases; `expm1`/`log1p` by the accurate Kahan/Goldberg forms (within 2.3 ulp of glibc, `results-cloud/expm1-log1p-check.txt`). GPU: libdevice `__nv_pow(f)`, `__nv_expm1(f)`, `__nv_log1p(f)` (default) or ILGPU.Algorithms `XMath` and the same accurate forms (software). `src/R.cs` |
| round | native (owner's rule), **in the build's precision**: `Math.Round(x·10ⁿ)/10ⁿ` in f64, `MathF.Round(x·10ⁿ)/10ⁿ` with 10ⁿ formed in binary32 in f32; ties to even |
| code production | **`gen/Gen` (C#)**: the generator `Gen.cs` (559 lines), `CheckCpu.cs` (176) and `DataPrep.cs` (118). Generating one model takes 0.07–0.14 s. Hand-written, model-independent: `src/R.cs` (248), `Data.cs` (66), `Loop.cs` (201), `Gpu.cs` (363), `PtxCount.cs` (152, the float64 count), `Levels.cs` (153, DV01 CPU driver), `LevelsGpu.cs` (277, DV01 kernels and host), `run.sh` (122), `setup.sh` (37). The data layer (`data/`): the task P2 files, unchanged |

## Correctness (cloud, f64)

| model | check | result |
|---|---|---|
| MYGA | loop f64 shipped / timing | checker PASS on both: shipped 110,880 of 110,880 within tolerance (max abs 2.4e-8), timing 7,920 of 7,920 |
| ULSG | loop f64 shipped / timing | PASS on both: shipped 102,195 (max abs 6.0e-10), timing 11,355 |
| VA | loop f64 shipped / timing | PASS on both: shipped 338,100 (max abs 3.8e-8), timing 14,700 |
| dv01 (1 bp, scored) | loop f64 shipped / twins1050 | `reference/dv01_expected/check_outputs.py` PASS on both |
| dv01_25bp | loop f64 shipped / twins1050 | its checker PASS on both |
| MYGA, ULSG, VA | GPU kernels on ILGPU's CPU accelerator (shipped book and a 256-policy book), libdevice route | per-policy results and 256-policy totals within the checkers' tolerance of the CPU emulation of the kernels' order (decisive), and bit-identical on this machine (information). Discrete cells identical. The emulation passes the checkers, shipped and timing |
| dv01, dv01_25bp | GPU kernels on the CPU accelerator: shipped (`gpu-check-cpu`) and twins1050 (`gpu-run`, `PILOT_GPU_DEVICE=cpu`) | liability_pv and dv01 **bit-identical** to the loop form (shipped). cs01 within 5.7e-14 (dv01) and 1.8e-12 (25 bp) absolute of the loop: the cash flows are summed in block order. Checker PASS on both books. `dv01_device.bin` is written; the device-order dv01 against the checked one is within 5.4e-8 (dv01) and 1.5e-9 (25 bp) relative |

The bit-equality with modelx's references of earlier rounds ended with the stable forms: the references come from
`pow`, the schedules now use `expm1`/`log1p`. Everything stays within the checkers' tolerances, as the
spec's reference interpreter shows too. On the CPU accelerator the kernels run .NET's maths; on the GPU libdevice
runs, so the last bits will differ there.

## Precision test (f32 against this back end's f64; `precision_check.py`)

The f32 build has the two rules on (float32 block reduction, rounding in binary32). Each value is the test's worst
value over both books, and in brackets its ratio to the limit. The coordinator's reference figures (reference
interpreter, worst ratio) are MYGA 0.127, ULSG 0.129, VA 0.291 and dv01 0.368. The f32 reduction does not change
them (measured centrally), so it was not run off and on here.

| model | (i) monthly totals (1e-3) | (ii) cash-flow sums (1e-5) | (iii) state per policy (1e-3) | (iv) discrete | worst ratio | result |
|---|---|---|---|---|---|---|
| MYGA | 1.27e-4 (**0.127**), `mva_pp` month 478 | 7.71e-7 (0.077) | 1.37e-5 (0.014) | 0 | **0.127** | PASS |
| ULSG | 4.44e-5 (0.044) | 1.50e-7 (0.015) | 1.29e-4 (**0.129**), `sg_pp` policy 2 month 731 | 0 | **0.129** | PASS |
| VA | 9.47e-5 (0.095) | 2.91e-6 (**0.291**), `surr_benefit_pp` | 1.29e-5 (0.013) | 0 | **0.291** | PASS |

MYGA, ULSG and VA are from the GPU order on the CPU (`gpu-check-cpu`, emulation of the kernels with the float32 block
sums). The MYGA, ULSG and VA figures equal the reference figures.

**DV01** (owner's target: total DV01 and total CS01 at the first close, each within 0.5%):

| model | form, book | total DV01 at time 0 (5e-3) | total CS01 at time 0 (5e-3) | result |
|---|---|---|---|---|
| dv01 (1 bp) | loop, shipped | 1.48e-3 (**0.297**) | 5.35e-5 (0.011) | PASS |
| dv01 (1 bp) | loop, twins1050 | 1.48e-3 (**0.297**) | 2.63e-5 (0.005) | PASS |
| dv01 (1 bp) | GPU kernels on the CPU accelerator, shipped | 1.48e-3 (0.297) | 5.35e-5 (0.011) | PASS |
| dv01 (1 bp) | GPU kernels on the CPU accelerator, twins1050 | 1.48e-3 (0.297) | 2.63e-5 (0.005) | PASS |
| dv01_25bp | loop / GPU, shipped and twins1050 | at most 7.17e-5 (0.014) | at most 5.82e-6 (0.001) | PASS |

dv01's worst ratio is 0.297, against the reference interpreter's 0.368: .NET's binary32 maths differs from the
interpreter's. The checked dv01 comes from the per-policy liability_pv, so the GPU's f32 block sums leave it
unchanged; only cs01 (from the reduced cash flows) moves: the GPU's f32 cs01 is within 2.4e-8 relative of the loop's (twins1050).

The device-order dv01 (`dv01_device.bin`, totals of float32 block sums) has a total DV01 at time 0 within 1.39e-3
of the f64 reference (ratio 0.28). Per key it differs from the checked dv01 by up to 15% on the smallest key. There
the f32 host value is itself 17% off the reference (−46.9 against −56.4), because it subtracts per-policy float32
liability_pv. This is information; the key rates are not scored.

## Float64 instructions in the f32 kernels (PTX, libdevice route)

Counted by `src/PtxCount.cs` inside `gpu-check-cpu` (field `ptx_f64`):
- **How the month loop is found:** ILGPU places basic blocks out of source order, so the month loop is found on the control-flow graph (dominators, natural loops). It is the outermost loop holding at least 10% of the kernel's instructions.
- **What counts:** every instruction whose opcode carries `.f64`. Shown as total (arithmetic / conversions / loads, stores and moves).
- **Before:** generated with `PILOT_RED64=1 PILOT_ROUND64=1`, the earlier rules. **After:** the default.
- Files: `results-cloud/a01b7a0/ptx-f64/`.

| model, kernel | in the month loop, before | in the month loop, after | outside, before | outside, after |
|---|---|---|---|---|
| MYGA MainKernel | 46 (2 / 16 / 28) | **4 (0 / 2 / 2)** | 1 | 1 |
| ULSG MainKernel | 106 (20 / 18 / 68) | **4 (0 / 2 / 2)** | 1 | 1 |
| VA MainKernel | 80 (2 / 20 / 58) | **4 (0 / 2 / 2)** | 1 | 1 |
| DV01 PolicyKernel | 8 (0 / 3 / 5) | **2 (0 / 1 / 1)** | 1 | 1 |
| DV01 ItemKernel (2 month loops) | 35 (2 / 3 / 30) | **2 (0 / 1 / 1)** | 24 (3 / 3 / 18) | 13 (1 / 6 / 6) |
| DV01 PriceKernel (no loop) | – | – | 2 | 2 |

- **What is left in the loop.** MainKernel: the block partial's widening and store (`cvt.f64.f32` + `st.global.f64`, once per block, quantity and month, by the writing thread), and the shipped book's per-policy output write (`perpol`, float64 by the output format; off in timing runs). DV01: the imports captured as float64 (PolicyKernel) and the net_cf partial's widening and store (ItemKernel).
- **Where the "before" float64 came from:** the double output buffer (one `cvt` + `st.local.f64` per quantity per month), the float64 shuffle tree and warp adds, and in ULSG the binary64 rounding (18 of the 20 arithmetic).
- **Outside the loop** (after): liability_pv's sign and widening, the block-sum widening, the partials' zeroing.
- **The reduce kernels** are float64 by the rule: 7 instructions (MainKernel models), 14 (DV01).
- **libdevice in the f32 kernels:** `__nv_powf` (131 instructions), `__nv_expm1f` (43), `__nv_log1pf` (49), `__nv_expf`, `__nv_logf`, `__nv_floorf`, `__nv_fmodf` contain **0** float64 instructions.
- Switches (for comparison only; the defaults are the rule): `PILOT_RED64=1` (the float64 reduction and output buffer) and `PILOT_ROUND64=1` (binary64 rounding), both read at generation.

## Verification without a GPU (`gpu-check-cpu`)

For MYGA, ULSG, VA, dv01 and dv01_25bp, in f64 and f32:
1. The kernels are translated to PTX for sm_86 by ILGPU's back end with the route's libdevice settings.
2. ptxas 13.5 assembles them.
3. The kernels run on ILGPU's CPU accelerator.
4. The accelerator's results are compared with the emulation's (DV01: with the loop form's).
5. The checkers run.
6. In f32, the precision test runs against own f64, and the float64 count is taken.

All pass. Registers and stack (libdevice route, `a01b7a0` round, measured with the memo on; no spills anywhere):

| model | f64 | f32 |
|---|---|---|
| MYGA | 255 regs, 424 B | 174, 216 B |
| ULSG | 212, 840 B | 150, 440 B |
| VA | 242, 3,168 B | 211, 1,800 B |
| dv01 / dv01_25bp | ItemKernel 224, 112 B; PolicyKernel 156, 136 B; ReduceKernel 22; PriceKernel 37 | ItemKernel 141, 56 B; PolicyKernel 96, 72 B; ReduceKernel 22; PriceKernel 23 |

**Not verified before the laptop:**
- running on a CUDA device;
- GPU timings and chunk sizes;
- f64 bit-equality on the GPU;
- whether the optional memo (`PILOT_HOIST=1`; MYGA f64: 255 registers) pays on the GPU.

## Timings (cloud CPU, 4 cores, best of 3 after a warm-up; `a01b7a0`)

**Default build since the alignment round (memo off, R3):** MYGA timing book f64, 1.138 s (1 worker) and 0.313 s
(4 workers). The same run with `PILOT_HOIST=1` takes 0.705 s and 0.178 s. The table below was measured with the memo
on, before the alignment round; it is the `PILOT_HOIST=1` extra.

| model | book | f64: 1 worker / 4 workers s | f32: 1 worker / 4 workers s | policies/s, 4 workers (f64 / f32) |
|---|---|---|---|---|
| MYGA | timing (11,200) | 0.705 / 0.182 | 0.622 / 0.168 | 61,543 / 66,844 |
| ULSG | timing (9,000) | 0.508 / 0.167 | 0.512 / 0.141 | 53,999 / 63,677 |
| VA | timing (6,647) | 1.678 / 0.607 | 1.539 / 0.435 | 10,955 / 15,297 |
| dv01 (1 bp) | twins1050 | 3.190 / 0.930 | 2.592 / 0.846 | 1,130 / 1,240 (×39 valuation items) |

- **Against `64ffb1ac`** (MYGA f64 0.582 / 0.151, DV01 25 bp f64 2.633 / 0.702): the stable forms cost on the CPU. An `expm1(log1p(r)/12)` is three transcendental calls where a yearly `pow` was memoised.
  - Without the new `expm1`/`log1p` memo: MYGA 1.012 s, DV01 4.549 s on 1 worker (`results-cloud/a01b7a0/` holds the memo runs only; the earlier figures are from this session's first pass).
  - The 4-worker figures on this shared machine vary by about ±10% between passes.
- **On the CPU the single-precision gain is small:** the month body is scalar code, not vectorised.
- **DV01 laptop book:** about 330 policies/s per worker in f64 on the 4 cloud cores. For 10–20 s on the laptop's 8 threads, I keep the suggestion of **42,000 policies** (3,000 × 14). The runner can scale it from the laptop's twins1050 time.

## Device memory per policy

| | MYGA | ULSG | VA | DV01 |
|---|---|---|---|---|
| book data per policy (f64 / f32) | 320 / 248 B | 224 / 172 B | 432 / 316 B | 120 B (f64) + 39 liability_pv (312 B) |
| partials per block of 128 (float64 in both builds) | 61.9 KB | 88.7 KB | 114.8 KB | 4.8 KB per item block (600 months) + 8 B |
| local memory per thread (f64 / f32) | 424 / 216 B | 840 / 440 B | 3,168 / 1,800 B | item thread 112 / 56 B, policy thread 136 / 72 B |
| largest chunk | 262,144 policies | 262,144 | 262,144 | 65,536 policies = 2.56 M item threads (R5) |

- **DV01 per chunk:** 72 B of captured imports per policy. The book's `esg_P` (41 × 601 float64, 197 KB) is shared by every thread.

## Finding: a stale GPU build on another machine (fixed)

- **What happened.** The runner owner's gate at `2866f537`, on another cloud machine, found `gpu-check-cpu` not OK for MYGA, ULSG and VA: the accelerator was not bit-equal to the emulation.
- **The cause: a stale GPU build, not the host's instruction set.**
  - Their MYGA f64 MainKernel had 17 `__nv_pow` references and 238 registers. The `a01b7a0` schedule gives 12 and 255; 238 is the register count of an earlier round's pre-stable-form build.
  - `run.sh` reused `build/<model>/gpu-<prec>` whenever `Backend.dll` existed. The runner rebuilt the loop forms (`loop-build`) but not the GPU forms, so the kernels still computed the old `pow` forms.
  - Their output was bit-equal to modelx's references. The mismatch statistics (55,293 of 110,880 bit-equal, 2.352e-8) are exactly the checker's figures for the emulation against those references.
  - DV01 passed there because its GPU build was new.
- **It could have affected the real GPU run:** `gpu-run` used the same reuse rule.
- **Fix:**
  - Every build now writes a stamp: a hash of the schedule, every source it uses and the generation switches (`PILOT_HOIST`, `PILOT_RED64`, `PILOT_ROUND64`, the route).
  - A build whose stamp differs is rebuilt by `gpu-check-cpu`, `loop-run` and `gpu-run` before they run, never reused.
  - The accelerator against emulation comparison is now decisive within tolerance: the checkers' abs 1e-6 + rel 1e-10 in f64, abs 1e-6 + rel 1e-5 in f32. Bit-equality is reported as information.

## Alignment round (rules R1–R5)

- **R1** (replaced by the owner's decision: best settings per platform): see "Settings used for the benchmark" below. No setting changed. .NET has no contraction or LTO option to turn on, and its defaults already target the host.
- **R2, GPU kernels: contraction on, no fast-math.**
  - ILGPU emits plain `mul`/`add`/`sub` without `.rn` and no `fma` of its own; ptxas then fuses by its default (`--fmad=true`). So contraction is on, as the device compiler's default.
  - `MathMode.Default`: division is IEEE `div.rn`, and the kernels' own code has no `.approx` or `.ftz` (checked in the PTX).
  - The only approximate instructions are inside libdevice's function bodies, part of NVIDIA's documented algorithms for `powf`, `expf` and the like.
- **R3:** the memo is off by default in both forms; `PILOT_HOIST=1` turns it on, as a labelled extra.
- **R4, the GPU timing fields** (`gpu-run`):
  - `best_s`: the timed passes, as before. Every chunk's kernels, the reduce kernel (and DV01's price kernel), synchronised before the clock stops; no transfers, no host report.
  - `compile_s`: now the `Load*Kernel` calls only: ILGPU's translation to PTX (with libNVVM on the libdevice route), the driver's JIT and module load. It includes no launch. The first one-block launch is reported apart as `first_launch_s`.
  - `launches`: kernel launches in one timed pass. That is 2 per chunk for the single-level models (main and reduce), and 3 per chunk plus 1 price kernel for DV01.
  - `peak_device_mb`: the bytes allocated through ILGPU at peak, as before.
  - `transfer_s` (host to device plus device to host) and, for DV01, `report_s` (the host report) are added.
- **R5, DV01 chunks:**
  - A first chunk of 1,024 policies is timed, and C is scaled to about 0.25 s per launch.
  - C is a multiple of 128 in [128, 65,536], and never more than the book rounded up to 128.
  - The book is materialised on the device, one row per policy.
  - On ILGPU's CPU accelerator, a stand-in where one chunk takes minutes, C is fixed at 1,024 without the timing.
  - `chunk` and `launches` are reported.

## Settings used for the benchmark

CPU loop form (the generator, data preparation and checks use the same SDK):
- **Release build, `<Optimize>true</Optimize>`:** the highest standard optimisation level of the C# compiler (Roslyn). It has no other level.
- **Instruction set: the host's, automatically.** RyuJIT compiles at run time for the CPU it runs on and uses the instruction sets it detects (on the cloud machine AVX2, FMA, AVX-512); there is no `-march` to set.
- **JIT: tiered compilation with dynamic PGO** (`<TieredPGO>true</TieredPGO>`, the .NET 10 default; no training run).
  - **Speed round:** `<TieredCompilationQuickJitForLoops>false</TieredCompilationQuickJitForLoops>`. Methods with loops (the policy and worker loops) are compiled optimised at once, not through on-stack replacement: ULSG +5%, VA +1 to 7%.
  - The timed passes follow a warm-up pass, so the hot code is fully optimised.
  - `TieredCompilation=0` was measured and loses 22–26%: it also drops dynamic PGO.
- **FMA contraction: not available.** RyuJIT never fuses a multiply and an add, and has no option to do so. Only an explicit `Math.FusedMultiplyAdd` in the source fuses, which the settings-only rule excludes.
- **No fast-math:** .NET has none. Every float and double operation is IEEE, rounded as written, so `expm1` and `log1p` are evaluated as written.
- **Link-time optimisation: not applicable** to a JIT. ReadyToRun or Native AOT would compile ahead of time without dynamic PGO; neither is used, because the JIT's own tiers are .NET's normal route to peak speed.
- **Garbage collector: the default** (workstation, concurrent). The month loop allocates nothing.
- **`<InvariantGlobalization>true</InvariantGlobalization>`:** no ICU at start-up; no effect on arithmetic.
- **Memo off** (R3). It is an algorithm change, not a setting, so it stays the labelled extra `PILOT_HOIST=1`.
- **Speed round, maths:** on Linux the loop form calls glibc's `expm1`/`log1p` (`expm1f`/`log1pf` in f32), one call each, under 1 ulp. This is the C library .NET's own `Math.Exp`, `Math.Log` and `Math.Pow` call. Elsewhere the accurate two-call forms are used.
- **Speed round, bounds checks:** data tables and rings are read and written without the runtime's bounds check (`R.U`, `Unsafe.Add`). Every index is still checked by `R.Ix`/`R.Hist` as the schedule says, or masked to the ring.

GPU form:
- **ILGPU O2, `MathMode.Default`:** IEEE division and square root; no fast-math.
- **Contraction: ptxas's default.** ILGPU emits separate multiplies and adds, which ptxas may fuse (`--fmad=true`).
- **libdevice through libNVVM** for `pow`, `expm1` and `log1p` (the default route).

MYGA timing book f64 at the alignment round (before the speed round): 1.138 s on 1 worker, 0.313 s on 4 workers. After the speed round: see "Speed round" below.

## Speed round (lifelib `e4f91ce6` owner decision; the model and its caching extent fixed)

Method:
- Every change was measured A/B on the timing book (DV01: twins1050), with 1 worker unless noted. Runs were interleaved, 5 each, and the best of 5 was taken.
- A change was kept only if it gained at least 3% on some model and lost on none.
- After each kept change it was pushed, after a quick gate: the f64 checkers on shipped and the f32 precision tests on shipped. After the first change, `gpu-check-cpu` f64 and f32 also ran for all four models.
- The cloud machine's run-to-run spread is about ±10%, so doubtful results were repeated with the order reversed.
- Files: `results-cloud/speed/`.

**CPU loop f64, before (start of the round, `248863ec`, memo off) and after (s, best of 5):**

| model | 1 worker before → after | gain | 4 workers before → after | gain |
|---|---|---|---|---|
| MYGA | 1.100 → 0.878 | +20% | 0.297 → 0.247 | +17% |
| ULSG | 0.894 → 0.625 | +30% | 0.236 → 0.183 | +22% |
| VA | 1.830 → 1.245 | +32% | 0.498 → 0.415 | +17% |
| DV01 (twins1050) | 4.892 → 4.198 | +14% | 1.296 → 1.077 | +17% |

(VA's "after" comes from the last step's own interleaved pass, 1.591 → 1.245 and 0.502 → 0.415, because the month split came after the table's pass. MYGA, ULSG and DV01 binaries are identical before and after that step.)

**Changes kept** (gain at 1 worker, f64 unless noted):
1. **glibc `expm1`/`log1p`** in the loop form (Linux), one call each instead of the accurate forms' exp/log pairs: MYGA +21%, ULSG +22.5%, DV01 +15%, VA +1%. `gpu-check-cpu`'s emulation got its own build (`emu`) with the accurate forms the kernels use on ILGPU's CPU accelerator.
2. **Unchecked table and ring access** (`R.U`): VA +10%, ULSG +3%, DV01 +3%, MYGA neutral. The schedule's own index checks (`R.Ix`, `R.Hist`) stay.
3. **`TieredCompilationQuickJitForLoops=false`:** ULSG +5%, VA +1 to 7%, MYGA and DV01 neutral.
4. **f32: glibc `expm1f`/`log1pf`:** MYGA +7.6%, ULSG +5.6%, DV01 +9.1%, VA neutral. The dv01 f32 precision ratio moves from 0.297 to 0.374 (limit 1).
5. **A large month split into parts of 24 cells with the cell functions force-inlined** (more than 120 cells: VA only): VA +22% (1 worker), +17% (4 workers).

**Bulletin 3 changes kept** (after the table above; their own table is below):

6. **A guard-free month step** (bulletin item 1), together with **totals without the range test** (item 2).
   - The generator also writes `MonthFast`: the same cells in the same order, without the per-cell month-range tests.
   - It also writes `Full(s, t0)`: `t0 >= FMAX && t0 < L` (`t0 >= T0 + FMAX` on DV01's item level), where FMAX is the largest delay of any cell or output.
   - **Proof that every guard holds when `Full` is true.** Each cell is evaluated at t = t0 − delay with 0 ≤ delay ≤ FMAX, so t ≥ t0 − FMAX ≥ 0 (≥ T0), and t ≤ t0 < L. Each output's month tq = t0 − delay lies in the same range. So every guarded test is true in such a month, and the unguarded statements do exactly what the guarded ones do.
   - The schedule's own index and history checks (`R.Ix`, `R.Hist`), which set the spec's error flags, stay in both versions.
   - Outputs are bit-identical. 1 worker: MYGA +3.3%, ULSG +4.0%, VA +4.6%, DV01 +7.0%.
7. **Finer worker tasks** (item 3): ceil(N/(64W)) clamped to [1, 4096], against ceil(N/(8W)) in [64, 4096]. DV01 twins1050 now has 210 tasks, against 17. 4 workers: DV01 +4.3%, MYGA +7.8%, VA +5.4% on repeat; ULSG favoured it in 3 of 4 passes.
8. **Month-major worker totals** (item 4): `[month][quantity]`, the order the loop writes them, transposed at the end. Totals are bit-identical. ULSG +5.0%, MYGA +2.6%, VA +2% (on repeats).

**Bulletin 3, before (`dd590f6f`) and after (`d013923d`), f64, s, best of 5:**

| model | 1 worker | gain | 4 workers | gain |
|---|---|---|---|---|
| MYGA | 0.901 → 0.808 | +10% | 0.244 → 0.213 | +13% |
| ULSG | 0.618 → 0.578 | +6% | 0.202 → 0.167 | +17% |
| VA | 1.246 → 1.140 | +9% | 0.356 → 0.321 | +10% |
| DV01 | 4.054 → 4.132 | within noise (−1.9%, +6.3%, −1.3% over three passes) | 1.084 → 0.981 | +10% |

**Whole speed round, f64, from `248863ec` (memo off) to `d013923d`, about:** MYGA 1.10 → 0.81 s and 0.297 → 0.213 s; ULSG 0.89 → 0.58 s and 0.236 → 0.167 s; VA 1.83 → 1.14 s and 0.498 → 0.321 s; DV01 4.89 → 4.1 s and 1.296 → 0.981 s (1 and 4 workers). These are products of separate passes on a noisy machine.

**Bulletin 3 dropped:** glibc's `__pow_finite` through a function pointer (item 5): MYGA −0.8%, DV01 +2.0%. glibc 2.39's `pow` wrapper is already light.

**Bulletin 3 not done:**
- **The Mojo index-check form** (item 7): `R.Ix` is already a short inlined test.
- **Inlining DV01's keyed-function chain** (item 5, second part): it would be a generator change of the keyed-function calls; there was no time.
- **f32 float-only maths on the CPU:** .NET's float API (`MathF`) calls glibc's `powf`/`expf`/`logf`, which compute in double internally. .NET has no float-only implementation without leaving the platform, so this stays as it is; CPU f32 is information only. `expm1f` and `log1pf` are glibc's float implementations.

**Tried and dropped:**
- **`TieredCompilation=0`:** −22 to −26% on MYGA, ULSG and VA. It loses dynamic PGO.
- **Forced inlining of every cell function without a split:** MYGA −15%, VA −1%, ULSG +5%.
- **The split (24 or 48) with or without inlining on the smaller months:** MYGA −2 to −7%, DV01 −5%, ULSG −1%. So it is applied only above 120 cells.

**Not tried, with reasons:**
- **A reused thread pool:** starting 4 threads costs well under 1 ms, against runs of 0.2 to 1 s.
- **Pinning workers to physical cores:** .NET has no per-thread affinity API on Linux without P/Invoke; this is a candidate for the laptop.
- **Month-major tables:** only two VA tables are read with a month index, and both fit in cache.
- **Removing the schedule's index and history checks:** they set the spec's error flags, so that would change the specified outputs.
- **A faster `pow`:** glibc's `pow` is already what `Math.Pow` calls.

**GPU (no device here):** no GPU change was made in this round. Already in place: no memo (fewer registers, e.g. DV01 f64 ItemKernel 136 against 224), zeroing outside the kernel clock, ptxas contraction. Candidates after the laptop run:
- move small rings from local memory to registers (VA f64: 3,168 B of stack per thread);
- launch the reduce kernel once per pass instead of once per chunk;
- an occupancy-driven block size, if the spec allows.

## Order-free round (owner correction, `66aa99f7`: summation order is free, correctness by tolerance)

- **The GPU book is sorted by projection horizon, now the default.**
  - How: a small kernel (`HorizonKernel`) computes each policy's horizon (`M.Init`) once, outside the timer (`sort_s`). The host sorts the indices, longest horizon first and then by index, and `MainKernel` reads its policy through that permutation.
  - Per-policy outputs and the error record are written at the policy's own index, so the shipped per-policy results are unchanged. They are identical to the unsorted run on the CPU accelerator.
  - Totals are now summed in the sorted order, within tolerance.
  - `PILOT_GPU_SORT=0` gives the book order, for the laptop's labelled extra; `book_order` reports which order ran.
  - Why: a warp waits for its longest policy, and the timing books tile the shipped policies, whose horizons differ widely. The gain cannot be measured without a device.
- **Gate** (`results-cloud/speed/gate-sort/`): `gpu-check-cpu` f64 and f32 for MYGA, ULSG and VA all pass.
  - The shipped per-policy results are identical to the emulation's, and the checkers and precision tests pass.
  - The 256-policy totals are within tolerance in f64.
  - In f32 they are information only, because the float32 block sums are taken in another order: the largest gap from the book-order emulation is 4.7e-5 relative (VA), and the precision test decides there.
- **DV01 is not sorted yet.** Its item threads would need the item horizon (`proj_len`), which needs the captured imports. It is left as a candidate.
- **Not done:** one reduce launch per pass instead of one per chunk. That needs the partials of every chunk kept at once, or a different reduction, and its gain cannot be measured here.
- **The CPU loop is unchanged.** It runs one policy at a time in scalar code, so the order of policies does not change its work.

## Transferable ideas

- **Call the C library's `expm1`/`log1p` directly** instead of an exp/log pair: one call, under 1 ulp. This gave +15 to 22% on the maths-bound models. A platform needs only an FFI or `libm` binding; C/C++ and Rust already have them.
- **Split a very large month function into parts, each with its own inlining budget, and force-inline the cell functions into the parts.** In .NET this gave VA +22%. It applies to any JIT or compiler whose inliner has a per-method budget. On smaller months it lost here, so use a size threshold.
- **Compile loop-holding methods fully optimised at once** (.NET: `TieredCompilationQuickJitForLoops=false`) while keeping dynamic PGO. Turning tiering off entirely lost 22–26% here, against the +15 to 17% bulletin 1 reported for the asset step. Measure both.
- **Unchecked array access where the generator already checks or masks the index:** +3 to 10% here.
- **A build stamp** (a hash of the schedule, the sources and the generation switches) so that no runner ever reuses a stale build. Our stale-build finding came from exactly that.

## Differences from BACKEND-TASK.md and why

- **Timing-book outputs in `gpu-check-cpu`** come from a CPU emulation of the kernels' arithmetic and reduction order: on ILGPU's CPU accelerator a block takes seconds. The emulation follows the f32 build's float32 block sums. The kernels themselves run on the accelerator for the shipped and 256-policy books, and their files are compared with the emulation's within tolerance (bit-equality reported as information).
- **The f32 build's per-thread outputs are float32** (the output buffer between the model's month and the reduction), not only the reduction's value. This takes the per-quantity widening out of the month loop. The values are the same: the model's outputs are float32 values, and ULSG's two integer outputs are small.
- **DV01's report on the GPU** follows spec 10:
  - the checked dv01 comes from the per-policy liability_pv copied back, summed in index order;
  - cs01 is computed by the one route from the reduced cash flows and the tabulated `mkt_price` (a kernel);
  - `dv01_device.bin` and `dv01_device_order_max_rel_diff` report the device-order totals.
- **`mixed`** runs the f32 build (`run.sh`).
- **The report's names** `pv_acc`, `net_cf` and `mkt_price` are taken from spec section 10, where the report is defined in words. Everything else about DV01 comes from the schedule: items, imports, closes, curves, the loop start. The shock size is in the schedule (`mkt_price`'s literal); nothing in the code depends on it.

## Open points for the coordinator

- **Laptop runs:** the libdevice route against `ilgpu-software`, and the default build against the labelled extra `PILOT_HOIST=1`. The memo adds registers on the GPU, so measure it there.
- **VA f64 at 242 registers:** if it is slow, splitting the month body is the candidate (not done).
