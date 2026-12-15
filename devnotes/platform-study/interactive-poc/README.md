# Interactive actuarial models in Julia and Codon

See [HANDOVER.md](HANDOVER.md) for the verification summary and retained Cloud outputs.

This proof of concept covers the 457 cells behind the GPU pilot outputs for MYGA, ULSG and VA. The model files under `julia/models/` and `codon/models/` are the editable sources. Each platform uses its own native syntax. The recursive and fixed-loop routes for a platform use those same files.

## Setup

Use the lifelib checkout based on `9786dece10b87b5c17a573eb98f1e4895248ac88`. Check out the companion benchmark toolkit at `cac62ffaca21f09b3815764fb4bd4c7c3d3231f7` beside lifelib or set `POC_TOOLKIT` to its location. The toolkit supplies the recursive memoization and reporting runtime. Install Python and NumPy for orchestration and the pilot checkers.

From this directory, the pilot setup installs Julia 1.13.4 and its pinned packages under the Julia backend. Use `POC_JULIA` and `JULIA_DEPOT_PATH` to select an existing compatible setup.

```sh
bash ../gpu-pilot/backends/julia/setup.sh
```

Set `POC_CODON` to a Codon 0.20.8 executable. Use the external toolkit and pilot toolchain revisions above when reproducing the report. The toolkit's `pilot-package/toolchains/codon/install-codon.sh PREFIX` installs the original CPU-only build. The official Linux x86-64 release can also compile native GPU kernels. The GPU build accepts `POC_LIBDEVICE` for the path to `libdevice.10.bc` and also checks the Julia pilot's CUDA artifacts. GPU execution requires the NVIDIA driver and device. For Codon's runtime, set `CODON_CUDA` to the driver library path if the system provides only `libcuda.so.1`.

## Development and CPU execution

```sh
python3 poc.py demo julia myga
python3 poc.py demo codon myga
python3 poc.py optimized-demo julia myga
python3 poc.py optimized-demo codon myga
python3 poc.py recursive julia va --book shipped
python3 poc.py loop-jit codon myga --book shipped
python3 poc.py check-cells julia myga
python3 poc.py loop julia ulsg --precision f32 --book timing
```

Use `myga`, `ulsg` or `va` as the model argument. `demo` runs the same sequence of cached cell queries, assumption changes, formula edits and restoration in one interactive process. `optimized-demo` checks the resulting arrays on the shipped book. It reuses the loaded Julia module or Codon executable for an unchanged or restored revision. A new revision runs analysis again and compiles a new optimized implementation.

For live edits, add `--interactive` to `demo`. Enter one JSON command per line. Use zero-based policy indices and monthly arguments. Edit the native cell file in a separate editor before issuing `reload`.

```json
{"command":"cell","policy":0,"cell":"net_cf","args":[0]}
{"command":"assumption","value":55.0}
{"command":"cell","policy":0,"cell":"net_cf","args":[0]}
{"command":"reload"}
{"command":"reset"}
```

Julia replaces only the changed body methods when the model declarations are unchanged. Codon keeps a compiled command dispatcher for each active revision. Its first invocation includes native compilation. Set `POC_CODON_DEBUG_JIT=0` to compare against the release JIT.

The prototype exposes `expense_maint` as a runtime assumption in both execution forms. Editing it clears policy results and preserves the compiled model. Julia compiles the requested specialization on first use.

## Production artifacts and GPU compilation

```sh
python3 poc.py build julia myga --precision f64
python3 poc.py artifact julia myga --book timing --workers 2
python3 poc.py build codon myga --precision f64
python3 poc.py artifact codon myga --book shipped
python3 poc.py artifact codon myga --book shipped --expense-maint 55
python3 poc.py gpu-build julia myga --precision f32
python3 poc.py gpu-build codon myga --precision f32
python3 poc.py gpu-check-cpu codon myga
python3 poc.py gpu julia myga --book shipped
python3 poc.py gpu codon myga --book shipped
```

`build` saves a Julia package image or Codon release executable and records the model-source hash and compiler details. `artifact` starts a fresh process. The Julia image uses the installed package cache and recorded source dependencies. The Codon executable needs its toolchain runtime libraries. The Julia GPU build checks PTX generation. The Codon GPU build creates an executable with embedded device code. On compatible GPU hardware it can be run directly with the prepared input directory, book, output directory and repeat count as arguments.

Kernel execution uses the pilot's policy/month loop and FP32 stability rewrites. The native Codon GPU proof of concept uses typed device buffers for policy state and a separate chunk reduction kernel. Its layout and reduction costs differ from the historical hosted CUDA performance reference.

## Benchmarks and checks

```sh
python3 benchmark.py --model myga --lifecycle
python3 benchmark.py --full --workers 8 --gpu --lifecycle
```

The runner records commands, wall time, results, errors and machine metadata. `--full` includes the pilot timing books and large CPU and GPU books. `loop` takes `shipped`, `timing` or a numeric size. FP64 shipped and timing-book results run through the original modelx checkers. The benchmark runner invokes the pilot's FP32 tests on paired results and discrete cells. Use separate `--out` roots for independent runs. The default output root is `build/`.

## Implementation boundaries

The shared scheduler receives an in-memory representation of each live formula. The Julia adapter translates the subset used by the pilot into the scheduler's syntax. Codon formulas parse directly. The pilot retains control of dependency analysis, retiming, history rings and stable forms. The compiler infers local and expression types. The memo caches and loop state use return annotations and the pinned fixture's storage schema.

The pilot's existing ULSG and VA adjustments are used when lowering the affected cells. The lowering checks their original bodies and reports an error if an edit needs the adjustment revisited. The recursive session always evaluates the original native model formulas. The PoC uses the prepared pilot input books and supports one policy space. See [REPORT.md](REPORT.md) for the measured results and remaining gaps.
