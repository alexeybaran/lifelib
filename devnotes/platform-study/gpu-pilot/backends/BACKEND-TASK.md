# Back-end task: CPU loop form and GPU form from the neutral schedule

One task text for every platform agent: Julia, Rust, .NET, Codon, Mojo, the Python/Cython stack and JAX. Do exactly
this, in this order, so that the seven results can be compared without alignment afterwards. Where a rule cannot be
met on your platform, say so in your report and do the nearest thing; do not silently change the rule.

**Your folder:** `devnotes/platform-study/gpu-pilot/backends/<platform>/`, where `<platform>` is one of `julia`,
`rust`, `dotnet`, `codon`, `mojo`, `python`, `jax`. Change nothing outside it. Commit and push to the branch you are
given. Push work in progress at least every 45 minutes.

**Time allowance: 3 hours.** The owner's focus is **single precision**, with a few variables declared double where the
precision test needs them (`backends/PRECISION.md`). Priority order; stop at the time limit and report what is
done:
1. CPU loop form, `f64`, MYGA, checked: shipped and timing book.
2. GPU form, `f32`, MYGA, checked without a GPU (section 5), and its precision test.
3. GPU form, `mixed` (MYGA's double set is empty, so it equals f32; ULSG's is `sg_rate_mth`).
4. ULSG, then VA: loop f64, then GPU f32 and mixed, with precision tests.
5. CPU loop form `f32` and `mixed`: what single precision gains on the CPU, through vector width.
6. GPU form `f64`, last.
7. The 100,000 and 1,000,000-policy books (the runner makes them; your code must only accept N).

**Stage 2: the DV01 model. Scored: `MODEL=dv01_25bp` (`schedule/dv01_25bp.json`)**, the owner's 25 bp variant. The
1 bp model (`MODEL=dv01`) is an optional extra. It has one nested item level: 39 valuation items per policy,
BACKEND-SPEC section 10. DV01 is stage 2 of every back end, after MYGA, ULSG and VA:
- **Same commands and variants,** with `MODEL` = `dv01_25bp` (or `dv01`) and `BOOK` = `shipped`, `twins1050` or N
  (policy n = shipped policy n mod 14). The outputs are the report's `liability_pv.bin`, `dv01.bin` and `cs01.bin` in OUT (spec section
  10).
- **Checker:**
  - 25 bp: `python3 backends/reference/dv01_25bp_expected/check_outputs.py shipped|twins1050 OUT
    backends/reference/dv01_25bp_expected` (the interpreter's float64 references);
  - 1 bp: `python3 round2/pilot-inputs/check_outputs.py ... round2/pilot-inputs`.
- **GPU check:** the checked dv01 is computed from the per-policy liability_pv copied back, summed in index order.
  The device-order totals are reported too, and judged by the precision thresholds (spec section 10).
- **GPU:** the mapping of spec section 10 (one thread per valuation item and policy, item-major).
- **Precision:**
  - The test runs on its outputs (`precision_check.py dv01_25bp REF CAND`, thresholds in
    `precision/thresholds.json`, `dv01`). Owner: "Only target 0.5% DV01 and CS01 precision at t=0, ignore KRDs."
    Scored: total DV01 and total CS01 at the first close (time 0), each the sum of its 12 key values, within 5e-3
    relative. The key-rate values, later closes, per-policy values and liability_pv are printed as information.
  - **The double set is published, not searched:** `schedule/dv01_25bp.json`'s `precision.double` is empty (all
    single passes with a factor 7.3 in the reference interpreter), so mixed is the f32 build. The 1 bp model's set
    is `pv_acc` (all single fails total CS01 there).
  - Run f32 (and mixed, which equals it at 25 bp) and report the two scored values and their ratios to the limit.
- **Laptop books:** twins1050 and a larger book of your choice, sized so that your f64 loop on 8 workers takes 10
  to 20 seconds. State device memory per policy, with its 39 items.

## 1. What you are given (read these first)

| file | what |
|---|---|
| `backends/BACKEND-SPEC.md` | **the** definition: inputs, types, the policy algorithm, statements, every node kind, errors, outputs |
| `backends/schedule/{myga,ulsg,va}.json` | the three models' schedules. Your code reads these (or code generated from them); nothing else about the models |
| `backends/reference/interp.py` | the executable reference: plain Python, reproduces every shipped value (bit for bit, as information). When in doubt, run it and compare; `--native-math` shows native rounding and pow |
| `backends/reference/run.sh`, `adapter.py` | a complete entry implementing the commands below (C# loop, CUDA through CuPy, ILGPU): a worked example of the contract |
| `gpu/runtime/kernel.cuh`, `gpu/runtime/py.cuh` | the reference GPU driver (reduction, chunking) and built-ins, in CUDA C++ |
| `backends/runner/run_platforms.py` | the runner that will call your `run.sh` on the laptop |
| the inputs folders the schedules name (`round2/*-inputs/`) | data, references and the existing checkers `check_*.py` |

Do not parse Python formulas and do not read `formulas.json`. Everything is in the schedule.

## 2. CPU loop form

Generate, from `schedule/<model>.json`, code in **your platform's own language** that evaluates one policy exactly as
BACKEND-SPEC section 4 says. Either:
- a **generator** that writes source text, then builds it; or
- a **specialiser** that turns the JSON into your platform's executable form at build time (macros, staged
  functions, tracing).

A generic tree-walking interpreter is not acceptable as the timed form. The generated code must have the shape of
the C# loop form (`reference/build/cpu/<model>/loop/Model.g.cs` after `./run.sh loop-build myga`):
- **State:** per policy, one state record per worker holding the constants, the rings (fixed-size arrays of
  `ring_size`) and the error flags. It is allocated once per worker and reused, with **no allocation inside the
  policy or month loop**.
- **Constants:** run once per policy, in the file's order.
- **Months:** one function or block per month that assigns every month cell once, in the file's order, to a local
  or register. A ring write follows its cell; delayed cells follow section 4 of the spec.
- **Functions:** pure and keyed functions as ordinary functions. Cached pure functions get a per-month cache in the
  state.
- **Totals:** for each month, each quantity's value is added to the worker's totals `[Q][T]` in float64.
- **Workers:** `W` workers (threads, tasks, processes: your choice; say which), scheduled as the reference driver
  (`dotnet/Driver/Program.cs`) does:
  - policies are handed out in tasks of `task = clamp(ceil(N / (8·W)), 64, 4096)` consecutive policies, from a
    shared counter (an atomic fetch-add), so a slow policy does not stall a worker;
  - each worker keeps its own totals `[Q][T]`, and the worker totals are added in worker order at the end;
  - one worker = no parallel machinery at all.

  With W > 1 the order of the additions varies from run to run. The check is to tolerance.
- **Floating point:** the three variants of BACKEND-SPEC section 2a (`f64`, `f32`, `mixed`). Native rounding, `pow` and
  min/max, and the platform's default FMA contraction, are allowed (spec section 6a); state what you use. **No
  fast-math**, and no reordering of floating-point sums by the compiler; name your flags in the report. Integer
  `//` and `%` must give Python's results. In `mixed`, follow each node's
  `"p"`; never decide precisions yourself. Totals are float64 in every variant.
- **Errors:** flags as in spec section 7. Report count, OR of flags, first policy, its cell id.

## 3. GPU form

**One GPU thread per policy, with the whole month loop inside the kernel.** The rules, all taken from the reference
routes (`gpu/runtime/kernel.cuh`):

1. **Kernel per thread:** policy n = n0 + global thread index. If n is in the chunk: run the constants, the horizon
   L (with the HORIZON rule), then the month loop. History rings are **thread-local arrays** (registers or local
   memory) sized by `ring_size`; the state is a thread-local record.
2. **Block = 128 threads (4 warps of 32).** The threads of a block step through the months together:
   - for t0 = 0 .. (the block's largest L) + DMAX − 1;
   - a thread past its own L + DMAX contributes zeros.
3. **Reduction on the device, in float64, in this order.** For each month t0 and quantity q, with
   tq = t0 − quantity delay:
   - each thread's value is v = f64(result) if 0 ≤ tq < L, else 0;
   - within a warp: `v += shuffle_down(v, 16)`, then 8, 4, 2, 1, so that lane 0 holds the warp's sum;
   - then thread q adds the 4 warp sums in warp order, `((w0 + w1) + w2) + w3`, and writes
     `partials[block][q][tq]` (if 0 ≤ tq < T).
4. **Second kernel:** for each (q, t), `totals[q][t] += Σ over blocks b = 0, 1, …` of `partials[b][q][t]`, added in
   block order, in float64.
   - Partials and totals are float64 in **both** precisions.
   - Only the totals, Q·T doubles, are copied back.
   - For the **shipped** book, the per-policy results `[n][q][t]` are also written on the device and copied back,
     for the per-policy check.
5. **Book materialised on the device.** Upload one data row per policy of the book: row n = shipped row n mod P, and
   per-policy tables likewise (spec section 1). Shared tables and scalars are uploaded once.
6. **Chunking for the Windows display watchdog:**
   - run the book in chunks of C policies (a multiple of 128), each chunk = one main-kernel launch plus one reduce
     launch;
   - choose C so that one launch takes **about 0.25 s**: time a first chunk of 8,192 and scale, clamped to
     [1,024, 262,144];
   - report C and the number of launches.
7. **Three variants**, `PREC` = `f64` / `f32` / `mixed`, as spec section 2a. Results enter the reduction as float64.
   In `mixed`, the declared double variables (and their rings) are float64 in the thread's state.
8. **FMA contraction:** the tool chain's default is allowed; state it (e.g. CUDA `--fmad=true` is NVCC/NVRTC's
   default). No fast-math. Native rounding and maths functions are allowed (spec section 6a). Correctness is by the
   checker's tolerance; the bit-equal count is information.
9. **Timing:**
   - `compile_s` is the kernel's compilation or JIT: the first-launch cost, measured apart.
   - `h2d_s` is the upload of the book.
   - `best_s` is the **kernel time over the whole book** (every chunk, both kernels, synchronised): the best of
     PILOT_REPS (default 3) runs after one warm-up run.
   - `d2h_s` is the copy-back of the totals (and the per-policy results for the shipped book).
   - `peak_device_mb` is the peak device memory the run allocated.

### What "GPU in the platform's own language" means

- **Native route (preferred).** The kernel is generated or written **in your platform's language** and compiled by
  **that platform's GPU tool chain**. Examples, not prescriptions:
  - Julia: CUDA.jl kernels;
  - Rust: a Rust GPU kernel crate;
  - .NET: ILGPU or another .NET GPU compiler;
  - Mojo: its GPU kernels;
  - Python/Cython: Numba CUDA or similar;
  - Codon: its GPU support.

  Pick one, and justify it in the report: maintained, works with CUDA 13 on sm_86, float64 support.
- **Hosted CUDA C++ route (allowed, reported as such).** If no maintained native route exists, or it cannot express
  the month loop:
  - generate CUDA C++ from the schedule (BACKEND-SPEC's semantics; `gpu/runtime/py.cuh` shows the built-ins);
  - compile it at run time (NVRTC) or ahead of time;
  - launch it from your platform's host code, as route a is hosted from Python.

  Report it as `"route": "cuda-cpp-hosted"`. You may deliver both routes; `run.sh gpu-routes` then lists them, and
  `PILOT_GPU_ROUTE` selects one.
- **JAX.**
  - One source for CPU and GPU: `lax.scan` over the months, and `vmap` over policies, or the equivalent.
  - `jax.config.update("jax_enable_x64", True)` set **explicitly** for float64.
  - The months of a policy past its horizon are masked, not branched on.
  - The reduction is JAX's own sum over the policy axis, in float64. The block-partial order of rule 3 cannot be
    imposed, so state that.
  - The loop form (section 2) is the same JAX program on the CPU device with W = 1 and all cores. Say how you set
    the CPU thread count.
  - Rings become carried arrays in the scan state.
  - Errors are carried flags.
- **Python/Cython stack.** The loop form is Cython, or the stack's compiled path; the GPU form is native, or hosted
  CUDA C++. Whichever you use, say so.

## 4. Commands (identical on every platform)

`backends/<platform>/run.sh` runs on Linux (the laptop runs everything under WSL2 Ubuntu). It prints **one JSON object
on the last line of stdout**; everything else goes to stderr. `MODEL` is `myga|ulsg|va`. `BOOK` is
`shipped|timing|<N>`. `PREC` is `f64|f32|mixed`. `OUT` is a folder; the output file names are spec section 8 (the
schedule's `check` names, or `totals_N.bin`). **A shipped-book run (loop or GPU) also writes `discrete_shipped.bin`**
(spec section 8), for the precision test. A variant your platform cannot build returns `ok: false` with the
reason.

| command | does | extra JSON keys |
|---|---|---|
| `./run.sh loop-build MODEL PREC` | generate and build the CPU loop form | `precision`, `generate_s`, `build_s`, `toolchain` |
| `./run.sh loop-run MODEL BOOK WORKERS PREC OUT` | run the book on WORKERS workers; write the output file(s) | `book`, `policies`, `workers`, `precision`, `warmup_s`, `runs_s` (list), `best_s`, `policies_per_s`, `errors`, `out`, `toolchain` |
| `./run.sh gpu-build MODEL PREC` | generate and build the GPU form (what can be done before the device is touched) | `route`, `generate_s`, `build_s`, `toolchain` |
| `./run.sh gpu-run MODEL BOOK PREC OUT` | compile or load, upload, run, copy back; write the output file | `route`, `book`, `policies`, `precision`, `device`, `compile_s`, `h2d_s`, `warmup_s`, `runs_s`, `best_s`, `d2h_s`, `peak_device_mb`, `chunk`, `launches`, `policies_per_s`, `errors`, `out`, `toolchain` |
| `./run.sh gpu-check-cpu MODEL PREC` | everything verifiable **without a GPU** (section 5) | `precision`, `checks`: a list of `{"what", "ok" (true/false/null = not checked), "detail"}` |
| `./run.sh gpu-routes` | list your GPU routes | `routes` |
| `./run.sh data-prep MODEL OUT` | the native data layer: every input field the schedule names, from the stored model folder (DV01's `esg_P` and `shock_key_months` stay shipped files); the runner calls it once per model before the loop and GPU commands, and the run commands then read OUT | `out`, `prepare_s` |

**Every object has:**
- `platform`, `command`, `model`, `ok` (bool) and `error` (null or text);
- on failure, `ok: false` with the error text, never a crash without JSON.

**Other fields:**
- `errors` is `{"policies", "flags", "first_policy", "first_cell_id"}`.
- Times are in seconds, wall clock, from a monotonic clock.
- A timed run covers the computation of the whole book, including the totals. It excludes reading the input files.
- `PILOT_REPS` (default 3) timed runs follow one warm-up run.
- `PILOT_BUILD_DIR` may redirect build output; default `backends/<platform>/build/` (git-ignored).

**`backends/<platform>/setup.sh`** installs your tool chain on the laptop's WSL2 Ubuntu 24.04:
- idempotent, non-interactive;
- user-space installs (into `~/.local`, `~/.juliaup`, `~/.cargo`, … or `backends/<platform>/.toolchain`), with
  `sudo apt-get` only for system packages;
- pinned versions;
- it must not install an NVIDIA driver.

`backends/setup_wsl.sh` calls it. Python packages go into a venv of your own under your folder, not into
`backends/.venv`. If your GPU route needs the CUDA Toolkit (nvcc, libdevice), say so: `setup_wsl.sh --cuda-toolkit`
installs it from NVIDIA's WSL repository.

**Precision test.** For each model, form and variant `f32` and `mixed`, compare against your own `f64` outputs:

```
python3 backends/precision/precision_check.py MODEL OUT_f64 OUT_f32
```

Each folder holds the shipped-book outputs (results and `discrete_shipped.bin`) and the timing-book totals. Report
every test's worst value. **The double sets in the schedules are authoritative**: use them as published, do not
search your own. If your build fails with a published set, report it, with the test output. The runner runs the
test twice:
- against your own f64, so that a native-rounding or libm difference is not counted as a single-precision error;
- against the reference f64 (the reference interpreter's outputs, equal to the shipped references). A failure is a result, not an error: report it with the test's output. Do not change the
double sets or the thresholds; if you think one is wrong, say why in the report.

Run the existing checker yourself before you report:
- `python3 <inputs>/<check.script> shipped OUT <inputs>`
- `python3 <inputs>/<check.script> timing OUT <inputs>`

The runner calls exactly these commands, re-checks every output, and builds the tables.

## 5. Verify in the cloud, without a GPU, and say so

Cloud sessions have no GPU. Before you report, `gpu-check-cpu` must do whatever your platform allows:
- **Compile the kernel for the device without a device:** PTX for sm_86, or SPIR-V. Assemble it if a tool is
  available: `nvidia-nvjitlink` and NVRTC come as pip wheels, and `gpu/check_ilgpu_ptx.py` shows nvJitLink
  use. Record registers, stack and spills if you get them.
- **Run the same kernel source on the CPU:**
  - the platform's CPU emulation (e.g. `CUDA.jl`'s CPU fallback, an ILGPU CPU accelerator, Numba's CUDA simulator);
  - or the kernel body compiled for the CPU, driven with the same blocks of 128, the same reduction order and the
    same host code (as `gpu/runtime/shim.cpp` does for route a).

  Check the shipped book per policy against the references: float64 within tolerance (bit-equal count as information);
  report float32's largest relative difference.
- JAX: run the same program on the CPU backend, in all three variants.
- **Precision:** run the precision test on the CPU execution's f32 and mixed outputs against its f64. Compare with
  the reference interpreter's results in `PRECISION.md`: ULSG f32 fails test (iii) at 4.82e-3; everything else
  passes. `reference/interp.py --prec f32|mixed` gives per-policy values to compare with.

**Write plainly in your report: "No GPU execution was done in the cloud"**, and list what was and was not verified.

## 6. Book sizes

- `timing` (the schedule's `inputs.timing_policies`), `100000` and `1000000`.
- Policy n uses data row n mod P.
- Nothing large goes into the repository: books are made in memory.
- Expected totals are computed by the runner from the shipped references, scaled by repetition.
- State your device memory per policy (book data, partials per block, local memory) and the largest chunk.

## 7. Report

Write `backends/<platform>/REPORT.md` from `backends/REPORT-TEMPLATE.md`. Include:
- tool chain and versions;
- the GPU route and why;
- FMA and fast-math settings;
- the commands' JSON for the cloud runs (CPU loop; GPU checked without a GPU);
- anything that differs from this task, and why.

Only write numbers you measured. Timings from the cloud machine are labelled as such; the laptop numbers come from the
runner.
