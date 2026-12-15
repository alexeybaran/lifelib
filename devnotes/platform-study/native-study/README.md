# Native actuarial modelling in Julia and C#

The study implements MYGA, ULSG and VA as native recursive Cells. Each product has one formula file per language. The same definitions drive interactive evaluation, CPU replay and device code generation. The runtime uses the published pilot books and adds the model-point fields needed for the statutory, tax and reconciliation Cells. See [the assessment](REPORT.md) for the architectural decisions, measurements and open items.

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
python study.py session --platform cs --model va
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

For Julia, use `{"command":"inspect","cell":"net_cf","args":[24]}` to inspect specialised typed IR. `reload` reads the working model file, or accepts native text in the `source` field. `series` queries any month-indexed Cell with fixed extra keys. `project` runs the same policy through a cached or newly recorded replay plan and returns one element of the pilot output series. A dependency or interface edit invalidates the plan. The replay guard also checks the actual ordered reads and re-records if a value change takes a different path. The Julia session recompiles edited method bodies with stable Cell signatures. The C# session compiles assembly revisions in memory and keeps the original and two recent revisions loaded for reuse.

```julia
include("julia/run.jl")
include("julia/models/myga.jl")
b = book("../round2/myga-inputs", "fixtures/myga.json")
p = NativeCells.Policy(typed_data(MYGA, b), typed_assumptions(MYGA, b), 0)
MYGA.av_pp(p, 24)
MYGA.check_av_roll_fwd(p)
```

## Verify and benchmark

```sh
python study.py benchmark --out build/shipped
python study.py audit --out build/audit
python study.py demo --out build/edits
python study.py benchmark --book 256 --workers 2 --reps 3 --out build/paired
python study.py benchmark --full --workers 2 --reps 3 --out build/timing
python study.py pilot --book 256 --workers 1 --reps 3 --out build/pilot
python study.py pilot --book 256 --workers 2 --reps 3 --out build/pilot
python study.py pilot --platform cs --model va --book 256 --pilot-hoist --out build/pilot
```

`benchmark` compares recursive and replay evaluation. The fixed-count book repeats the same shipped rows in order. The timing book uses the original repeat counts. `--dictionary-cache` selects the initial recursive lookup implementation for an ablation. The default uses epoch-tagged arrays for simple keys and a dictionary for the remaining keys. The `demo` validates the live result and replay output across an assumption edit, an arithmetic edit, a dependency edit and a source restore. `audit` checks the original contract balance, in-force, guarantee or charge identities across the shipped rows.

## Production and GPU routes

```sh
python study.py build --out build/production
python study.py artifact --out build/production

for precision in f32 f64; do
  python study.py gpu-build --precision "$precision" --out "build/ptx-$precision"
  python study.py gpu-check-cpu --precision "$precision" --out "build/check-device-$precision"
  # On a CUDA-equipped system
  python study.py gpu --precision "$precision" --book timing --out "build/gpu-$precision"
done
```

Julia builds a workload-precompiled package snapshot with a private depot under its image directory. Keep the image directory in place for reuse with the matching Julia version and CPU target. C# saves a managed assembly loaded by the pinned host. The assembly skips Roslyn in subsequent processes and the runtime JITs its methods. Both routes consume fresh assumptions and regenerate the data-dependent replay plans. Each GPU build writes sm_86 PTX. Runtime GPU execution loads a native kernel through CUDA.jl or ILGPU, including accelerator compilation and data transfers. The host device check exercises the generated arithmetic and replay guard using normal memory for Julia and ILGPU's CPU accelerator for C#.

PTX compilation, CPU execution of device formulas and NVIDIA hardware execution have separate results. FP32 device plans are currently recorded using FP64 host formulas. The device guard rejects a change in dependency order. Use the pilot precision metrics to qualify numerical output for each input and target.

To compare FP32 shipped outputs with the checked FP64 device route, run `../gpu-pilot/backends/precision/precision_check.py` with the matching product and result directories. The precision tool identifies missing timing and discrete-cell files independently of its continuous tests. Set `STUDY_JULIA_OPT=1` to repeat the compiler-level ablation, with `3` as the default.
