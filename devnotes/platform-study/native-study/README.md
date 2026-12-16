# Native actuarial modelling in Julia and C#

The handover reproduction executes the published MYGA, ULSG and VA schedules through the original C# and Julia loop drivers, with Roslyn and Julia in-memory compilation routes. The separate native Cell study has one editable formula file per product and language for interactive evaluation, ordered CPU month loops and GPU kernels. Both use the published pilot books. See the [performance and compiler assessment](FAST-LOOP-REPORT.md).

## Set up

Use Julia 1.13.4, the .NET 10 SDK, and Python 3 with NumPy. The Python driver coordinates processes and runs the existing reference checkers. The Julia and C# compilers run inside their respective model processes. Build from this directory.

```sh
# The pilot project pins JSON and CUDA.jl for this study as well.
export STUDY_JULIA=/path/to/julia
export JULIA_DEPOT_PATH=/path/to/julia-depot
"$STUDY_JULIA" --project=../gpu-pilot/backends/julia -e 'using Pkg; Pkg.instantiate()'

export STUDY_DOTNET=/path/to/dotnet
"$STUDY_DOTNET" build cs/NativeStudy.csproj -c Release
"$STUDY_DOTNET" build cs/gpu/GpuStudy.csproj -c Release
python -m pip install numpy
```

The driver discovers `julia` and `dotnet` on `PATH` if the corresponding variables are unset. It can also use the Julia installation and depot created by the pilot's [setup script](../gpu-pilot/backends/julia/setup.sh). The C# CPU project references the Roslyn assemblies in the SDK. The GPU project uses ILGPU 1.5.3.

## Run a live model

Use the standalone JSON-lines session, or call the model methods directly in a Julia REPL. Cell keys use book row and projection month numbering from the pilot, starting at zero. Additional Cell keys identify a stage, decrement kind or subaccount as specified in the product source.

```sh
python study.py session --platform cs --model va --mode fast
```

```json
{"command":"cell","policy":0,"cell":"av_pp","args":[24]}
{"command":"assumption","name":"expense_maint","value":75.0}
{"command":"project","policy":0,"cell":"net_cf","month":24}
{"command":"metadata","policy":0}
{"command":"series","policy":0,"cell":"net_cf_ga","start":0,"count":12,"args":[]}
{"command":"inspect","cell":"NetCf"}
{"command":"reload"}
```

For Julia, use `{"command":"inspect","cell":"net_cf","args":[24]}` to inspect specialised typed IR. `reload` reads the working model file or accepts native text in the `source` field. `series` queries any month-indexed Cell with fixed extra keys. In `fast` mode, `project` invokes the compiled month program. In `native-recursive` mode, `project` requests each output from the typed, memoised native Cell methods. In either mode, `cell` and `series` use the independently editable interactive Cells. The Julia session recompiles edited method bodies with stable Cell signatures and regenerates the ordered month program after formula edits. The C# session compiles assembly revisions in memory and keeps the original and two recent revisions loaded for reuse.

```julia
include("julia/run.jl")
include("julia/models/myga.jl")
b = book("../round2/myga-inputs", "fixtures/myga.json")
p = NativeCells.Policy(typed_data(MYGA, b), typed_assumptions(MYGA, b), 0)
MYGA.av_pp(p, 24)
MYGA.check_av_roll_fwd(p)
```

## Verify and benchmark

Run the published handover loops through both compilation routes on the same book. The C# route calls the original `Gen.Emit`, parses its unchanged source with Roslyn, and writes a managed assembly that runs in a fresh process. Julia loads the original emitted program with `include_string` and runs it through the handover’s existing native loop driver.

```sh
python bench_loops.py --book 256 --workers 1 --reps 3 \
  --pilot cs --pilot cs-roslyn --pilot julia --pilot julia-memory \
  --out build/handover-reproduction
```

The ordered native Cell prototypes have separate correctness and performance checks.

```sh
python study.py run --mode fast --out build/fast-check
python study.py demo --mode fast --out build/fast-edits
python check_native_loop.py --points 128 --out build/loop-regressions
python bench_loops.py --book 256 --workers 1 --workers 2 --reps 3 \
  --mode fast --mode native-recursive \
  --pilot julia --pilot cs \
  --platform julia --platform cs --out build/loop-comparison
python study.py audit --out build/audit
```

`bench_loops.py` compares the native execution modes with the pinned pilot backends one process at a time. The fixed-count book repeats shipped rows in order. The timing book uses the original repeat counts. `distinct_book.py` creates distinct rows for scaling tests, and `check_native_loop.py` compares compiled and recursive results on those rows and after temporal and signature edits. `demo` validates live and compiled outputs across assumption, arithmetic and dependency edits and a source restore. `audit` checks the original contract balance, in-force, guarantee or charge identities across the shipped rows.

For a same-machine recursive comparison, check out `modelx-benchmark-toolkit` at `cac62ffaca21f09b3815764fb4bd4c7c3d3231f7`. Build its original C# driver for `myga`, `va` and `unseen` with `pilot/dotnet/run.sh build MODEL` and instantiate its `pilot/julia` project. Use `--pilot-dotnet-dir` if you built the original driver in a separate directory. `--require-recursive-parity` makes the benchmark command fail if any selected pair is missing or slower than the original driver.

```sh
python bench_loops.py --book timing --workers 1 --mode native-recursive \
  --platform cs --platform julia --pilot-recursive cs --pilot-recursive julia \
  --pilot-toolkit /path/to/modelx-benchmark-toolkit --require-recursive-parity \
  --out build/recursive-comparison
```

## Production and GPU routes

```sh
python study.py build --mode fast --out build/fast-production
python study.py artifact --mode fast --out build/fast-production

for precision in f32 f64; do
  python study.py gpu-build --mode static --precision "$precision" --out "build/ptx-$precision"
  python study.py gpu-check-cpu --mode static --precision "$precision" --out "build/check-device-$precision"
  # On a CUDA-equipped system
  python study.py gpu --mode static --precision "$precision" --book timing --gpu-chunk 4096 --out "build/gpu-$precision"
done
python study.py precision --mode static --out build/check-precision
# Use --cuda on a CUDA-equipped system to apply the checks to hardware results.
```

Julia builds a workload-precompiled package snapshot with a private depot under its image directory. Keep the image directory in place for reuse with the matching Julia version and CPU target. C# saves a managed assembly loaded by the pinned host. The assembly skips Roslyn in subsequent processes and the runtime JITs its methods. Both static CPU artefacts contain a generated month program and accept fresh assumptions. Each GPU build writes sm_86 PTX. Runtime GPU execution loads a native kernel through CUDA.jl or ILGPU, including accelerator compilation and data transfers. The host device check exercises the scheduled formulas using normal memory for Julia and ILGPU's CPU accelerator for C#.

PTX compilation, CPU execution of device formulas and NVIDIA hardware execution have separate results. Device schedules are calibrated with FP64 host formulas. In static mode, an active dependency missing from the compiled schedule raises a diagnostic. The precision action adds the original discrete Cell set to the output, checks it against the original loop at FP64, and delegates the FP32 comparisons to the pilot precision checker. `--gpu-chunk` controls how many policies share device buffers per launch. The GPU runner reports initial allocation and transfer time separately from the warm kernel and warm end-to-end passes.

To check the timing-book results on a CUDA machine, place `precision --cuda` and the two `gpu --book timing` runs in the same precision directories, then pass the model directories to the pilot checker.

```sh
python study.py precision --mode static --cuda --out build/gpu-precision
for precision in f32 f64; do
  python study.py gpu --mode static --precision "$precision" --book timing \
    --gpu-chunk 4096 --out "build/gpu-precision/$precision"
done
python ../gpu-pilot/backends/precision/precision_check.py va \
  build/gpu-precision/f64/cs/va/static build/gpu-precision/f32/cs/va/static
```

To compare FP32 shipped outputs with the checked FP64 device route, run `../gpu-pilot/backends/precision/precision_check.py` with the matching product and result directories. The precision tool identifies missing timing and discrete-cell files independently of its continuous tests. Set `STUDY_JULIA_OPT=1` to repeat the compiler-level ablation, with `3` as the default.
