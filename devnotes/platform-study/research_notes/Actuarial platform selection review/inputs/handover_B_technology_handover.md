# Actuarial and Financial Modelling Platform — Technology Selection and Research Handover

## 1. Objective

Evaluate and select a technology platform for developing a next-generation, high-performance actuarial and financial modelling framework.

The platform should support:

- Life insurance and annuity liability modelling.
- Recursive, dependency-based calculations.
- Asset pricing and cash flow projections.
- Multi-currency asset-liability management (ALM).
- Stochastic economic scenarios.
- Nested projections and sensitivity calculations.
- Regulatory capital, solvency and best estimate liability calculations.
- Portfolio optimization and dynamic rebalancing.
- Interactive model development, debugging and analysis.
- Interactive dashboards and production applications.
- High-performance CPU and GPU execution.
- Compact standalone deployment of compiled models.

The objective is to optimize the entire model lifecycle, including development, validation, modification, execution, integration, maintenance and deployment.

Do not presuppose a preferred programming language, compiler, execution architecture or existing implementation.

## 2. Existing context

Existing research and development have involved modelx, lifelib and modelx-cython.

References:

- modelx: https://github.com/fumitoh/modelx
- lifelib: https://github.com/lifelib-dev/lifelib
- modelx-cython: https://github.com/fumitoh/modelx-cython
- lifelib documentation: https://lifelib.io/
- modelx documentation: https://docs.modelx.io/

The existing modelling architecture uses:

- Recursive cell definitions.
- Lazy evaluation and memoization.
- Cells with arguments.
- Space inheritance.
- Configurable references between spaces.
- Dynamic model construction.
- Nested projection contexts.
- Compilation of formulas into native code.
- Mixed Python and native execution.
- Explicit disposal of temporary calculation contexts through a `collect()`-style mechanism.

Existing work has investigated the performance gap between generated native code and handwritten C/C++ implementations, particularly for recursive, cache-intensive liability models.

Potential performance bottlenecks include:

- Function dispatch and small-function call overhead.
- Cache lookup and storage.
- Memory layout.
- Function inlining.
- Compiler optimization settings.
- Dynamic context resolution.
- Allocation and disposal of nested projection contexts.
- Python/native language boundaries.
- Excessive caching.

Existing modelx semantics and implementations are useful references and benchmarks, but are not mandatory architectural constraints.

Consider both greenfield development and incremental migration.

## 3. AI-driven development

The platform will be developed extensively using AI coding agents.

**Availability of human programming talent is not an important platform selection criterion and should receive zero or negligible weight.**

Instead, evaluate:

- AI agents' ability to understand the technology.
- Reliability of generated code.
- Ability to implement complex architectures.
- Ability to diagnose compilation and runtime errors.
- Ability to optimize performance.
- Ability to identify numerical and architectural errors.
- Effectiveness of automated testing.
- Ability to maintain and extend existing implementations.
- Frequency of obsolete API usage.
- Agent execution time, token consumption and required human intervention.

Static typing, compiler diagnostics and memory-safety guarantees may be particularly valuable because they provide automated feedback to AI agents.

Do not assume that AI coding capability is equivalent across languages. Test it experimentally using comparable agent configurations and development budgets.

## 4. Candidate platforms

Primary candidates currently under consideration:

1. Julia
2. Rust
3. C# / F# / .NET
4. Codon
5. Mojo
6. C / C++
7. JAX / Python

Additional candidates and reference technologies:

- CPython
- Cython
- PyPy
- Numba
- Zig
- Java / JVM
- Go
- Fortran
- Pythran
- mypyc
- Nuitka
- Direct LLVM code generation
- MLIR-based compilation
- Custom domain-specific languages
- Hybrid architectures

Do not restrict the investigation to a single-language architecture.

The modelling language, compiler, execution engine, data-processing layer and application frontend may use different technologies.

## 5. Selection criteria

### 5.1 Execution performance

Evaluate:

- Single-threaded execution speed.
- Time per policy and policy-month.
- Small-function call overhead.
- Recursive and mutually recursive function performance.
- Memoization overhead.
- Array and dictionary access.
- Function specialization and inlining.
- Compiler optimization quality.
- SIMD utilization.
- CPU multithreading.
- Multi-machine scalability.
- GPU execution.
- End-to-end model execution, including input and output processing.

Distinguish theoretical peak computational throughput from actual actuarial workload performance.

### 5.2 Memory efficiency

Evaluate:

- Peak RAM and VRAM.
- Per-policy and per-context memory consumption.
- Cache storage overhead.
- Temporary allocations.
- Allocation and deallocation latency.
- Memory fragmentation.
- Garbage collection overhead.
- Deterministic memory reclamation.
- Arena and pool allocation.
- Explicit disposal of nested projections.
- Memory retained after repeated projections.
- Shared immutable assumptions and scenario data.

### 5.3 Modelling flexibility

Evaluate support for:

- Recursive and mutually recursive formulas.
- Forward and backward time dependencies.
- Lazy evaluation.
- Memoization.
- Cells with multiple arguments.
- Typed cell return values.
- Configurable model references.
- Formula inheritance and overrides.
- Product composition.
- Metaprogramming.
- Domain-specific language construction.
- Runtime model construction.
- Dynamic model configuration.
- Dependency tracking.
- Automatic cache invalidation.
- Nested models and projections.
- Non-cached calculations.
- Mixed compiled and dynamic execution.

Investigate whether effective formulas and references can be resolved when constructing or compiling a model context, eliminating unnecessary runtime lookup.

Do not assume conventional object-oriented inheritance is required if equivalent modelling functionality can be achieved through composition, multiple dispatch or other mechanisms.

### 5.4 Interactive prototyping

Interactive development is a major criterion.

Evaluate:

- REPL capabilities.
- Notebook integration.
- Reactive notebooks.
- Live modification of formulas.
- Incremental compilation.
- Time from formula modification to updated results.
- Automatic invalidation of affected cached values.
- Interactive inspection of intermediate calculations.
- Runtime creation and modification of model structures.
- Debugging and calculation tracing.
- Interactive charts and editable tables.
- Switching between debugging and optimized execution.
- Exporting an interactively developed model as a production executable.

Ideally, the same actuarial formulas should support interactive development, optimized CPU execution, GPU execution and production deployment.

### 5.5 Compilation

Measure:

- Cold compilation time.
- Warm compilation time.
- Incremental compilation time.
- JIT compilation latency.
- Time to first calculation.
- Recompilation following formula changes.
- Compilation scalability across large model libraries.
- Excessive specialization and generated-code growth.
- Ability to compile models independently.
- Persistent compiler and binary caching.
- Ahead-of-time compilation.
- Cross-compilation.
- Ability to export native shared libraries.

### 5.6 Correctness and auditability

Evaluate:

- Static type safety.
- Memory safety.
- Concurrency safety.
- Numerical accuracy.
- FP64 support.
- Floating-point optimization semantics.
- Reproducibility.
- Error handling.
- Automated testing.
- Property-based testing.
- Calculation lineage.
- Formula transparency.
- Dependency visualization.
- Profiling and debugging.
- Regulatory auditability.

Explicitly test differences arising from floating-point reassociation, fused multiply-add, fast-math settings, reduction ordering and CPU/GPU execution.

### 5.7 Ecosystem and interoperability

Evaluate availability and quality of:

- Financial instrument libraries.
- Actuarial libraries.
- Yield curve construction.
- Economic scenario generation.
- Statistical and probability libraries.
- Numerical linear algebra.
- Optimization solvers.
- Automatic differentiation.
- Root-finding algorithms.
- Monte Carlo simulation.
- DataFrame libraries.
- CSV, Excel, Arrow and Parquet support.
- Database connectivity.
- Distributed computing.
- Visualization.
- Web and desktop application frameworks.
- Interoperability with Python, C, C++ and other languages.

Distinguish native libraries from libraries accessed through another language runtime.

Evaluate language-boundary overhead and whether external runtime dependencies compromise standalone deployment.

### 5.8 Deployment

Compact standalone deployment is an important requirement.

Evaluate:

- Genuine native executables.
- Single-file deployment.
- Total deployment size, including all dependencies.
- Native shared library export.
- Deployment without a separately installed programming language.
- Deployment without a compiler.
- Deployment without runtime compilation.
- Deployment without archive extraction at startup.
- Cold process startup latency.
- Time to first result.
- Windows, Linux and macOS support.
- x86-64 and ARM support.
- CPU and GPU deployment.
- Cross-compilation.
- Container and cloud deployment.
- WebAssembly.
- Shared runtime deployment across multiple models.

Distinguish between:

1. A genuinely native executable.
2. A native executable with accompanying shared libraries.
3. A fully statically linked executable.
4. An application bundle.
5. A self-extracting archive containing an interpreter and packages.

Avoid the Python PyInstaller one-file experience, where files are extracted into a temporary directory whenever the executable starts.

A native executable with shared libraries that are installed or unpacked only once is acceptable for evaluation.

### 5.9 Technology sustainability

Evaluate:

- Technology maturity.
- Stability of language and APIs.
- Backward compatibility.
- Licensing and commercial use.
- Governance.
- Open-source availability.
- Dependency risks.
- Vendor lock-in.
- Hardware portability.
- Long-term maintenance requirements.
- Compatibility with AI-assisted development.

Do not use human developer availability as a proxy for sustainability.

## 6. Learnings about Julia

Julia is a particularly interesting candidate because it combines dynamic, interactive mathematical programming with automatic native compilation through LLVM.

Important characteristics:

- Dynamic typing with type inference and specialization.
- Native performance for type-stable numerical code.
- Multiple dispatch.
- Parametric types.
- Metaprogramming and macros.
- Native multithreading.
- Garbage collection.
- Strong scientific and mathematical libraries.
- Interactive REPL and notebooks.

Ordinary numerical loops can execute efficiently without manually vectorizing formulas.

Julia does not support traditional inheritance of concrete classes. Equivalent modelling functionality may be implemented using abstract types, composition, multiple dispatch and macros.

A possible modelling framework could introduce a custom `@cell` macro that automatically generates cache lookup, memoization, dependency handling and specialized execution code.

This is a proposed architecture, not an existing built-in Julia capability.

Potential advantages:

- Reduced custom compiler infrastructure.
- Unified modelling and execution language.
- Strong interactive development.
- Native numerical performance.
- Integrated actuarial and optimization ecosystem.

Potential disadvantages:

- JIT latency.
- Excessive specialization.
- Garbage collection.
- Type instability.
- Compact deployment restrictions.
- Compatibility of third-party packages with static compilation.

References:

- https://julialang.org/
- https://docs.julialang.org/en/v1/
- https://docs.julialang.org/en/v1/manual/performance-tips/
- https://docs.julialang.org/en/v1/manual/methods/
- https://docs.julialang.org/en/v1/manual/metaprogramming/
- https://docs.julialang.org/en/v1/manual/multi-threading/
- https://julialang.org/downloads/support/

### Julia interactive development

Important tools:

- Pluto: reactive notebooks — https://plutojl.org/
- PlutoUI — https://github.com/JuliaPluto/PlutoUI.jl
- Revise: modifying running code — https://github.com/timholy/Revise.jl
- IJulia — https://github.com/JuliaLang/IJulia.jl
- Makie — https://docs.makie.org/
- Genie — https://genieframework.com/
- Stipple — https://github.com/GenieFramework/Stipple.jl
- Debugger — https://github.com/JuliaDebug/Debugger.jl
- Infiltrator — https://github.com/JuliaDebug/Infiltrator.jl
- BenchmarkTools — https://github.com/JuliaCI/BenchmarkTools.jl

Pluto's reactive dependency model is particularly relevant to interactive actuarial model development.

However, reactive notebook dependencies are not equivalent to modelx's argument-level cell dependency and memoization semantics.

## 7. Julia compact deployment

Three principal deployment technologies have been identified.

### 7.1 PackageCompiler.jl

Produces native applications, libraries and custom system images with accompanying Julia runtime components.

Advantages:

- Relatively broad Julia compatibility.
- No separate Julia installation required for bundled applications.
- Retains many normal Julia capabilities.

Disadvantages:

- Potentially hundreds of megabytes of dependencies.
- Runtime initialization overhead.
- Additional compilation may occur at runtime.

Reference:

https://julialang.github.io/PackageCompiler.jl/stable/

### 7.2 JuliaC.jl

Julia 1.12 introduced experimental code trimming. Julia 1.13 expanded its capabilities and reliability.

JuliaC supports:

- Native executables.
- Native shared libraries.
- Bundled runtime dependencies.
- Removal of unreachable code.
- Removal of unnecessary metadata and intermediate representations.

Safe trimming requires statically resolvable execution paths. Unresolved dynamic dispatch and runtime code generation can prevent successful compilation.

Published results:

- Julia 1.12 release announcement: approximately 1.1 MB Hello World executable, excluding accompanying runtime libraries.
- Krylov.jl compiled numerical library using Julia 1.13: approximately 269 MB without trimming and 19 MB with safe trimming, including runtime dependencies, on Linux x86-64.

These are published examples, not independently reproduced results.

References:

- https://github.com/JuliaLang/JuliaC.jl
- https://julialang.org/blog/2025/10/julia-1.12-highlights/
- https://julialang.org/blog/2026/09/julia-1.13-highlights/
- https://docs.julialang.org/en/v1.13/devdocs/sysimg/
- https://jso.dev/Krylov.jl/dev/interfaces/building/

### 7.3 StaticCompiler.jl

An experimental Julia package capable of generating native executables and shared libraries without depending on `libjulia`.

Uses Julia compiler infrastructure, GPUCompiler.jl and LLVM.

Despite using GPUCompiler infrastructure, StaticCompiler primarily targets CPU executables and does not automatically provide GPU deployment.

The resulting native code does not require Julia's normal JIT compiler, garbage collector or system image.

Important restrictions:

- No general garbage-collected allocations.
- No unresolved dynamic dispatch.
- Restricted exception handling.
- Restricted standard dynamic arrays, strings and dictionaries.
- Limited third-party package compatibility.
- Explicit memory management may be necessary.
- Windows and some cross-compilation targets remain experimental.

StaticTools.jl provides runtime-independent data structures and allocation mechanisms.

Potentially relevant packages:

- StaticArrays.jl
- StaticTools.jl
- StaticRuntime.jl
- Bumper.jl
- GPUCompiler.jl

A possible application is using standard Julia for interactive modelling and StaticCompiler for finalized calculation kernels.

Whether the same realistic actuarial formulas and framework can support both modes without duplication remains unverified.

Published Hello World executable size: approximately 8.4 KB.

References:

- https://github.com/tshort/StaticCompiler.jl
- https://github.com/brenhinkeller/StaticTools.jl
- https://github.com/MasonProtter/Bumper.jl
- https://github.com/JuliaArrays/StaticArrays.jl
- https://github.com/JuliaGPU/GPUCompiler.jl

### 7.4 Genuine executable versus self-extracting archive

JuliaC and StaticCompiler produce genuine native binaries.

JuliaC generally loads accompanying runtime libraries. StaticCompiler can eliminate the Julia runtime entirely.

Neither inherently requires repeated archive extraction like PyInstaller's one-file mode.

Nevertheless, native executable format alone does not guarantee fast startup. Runtime initialization, dynamic linking, filesystem access and residual compilation must be measured.

PyInstaller reference:

https://pyinstaller.org/en/stable/operating-mode.html

### 7.5 Hello World experiment

A previous session attempted to prepare Julia compilation experiments, but Julia was not installed in the available execution environment and downloading it was unsuccessful.

No executable was produced or independently measured.

Reproduce the following experiments in an environment with Julia and the relevant compilers installed.

JuliaC:

- Create a small Julia package containing an `@main` function.
- Install JuliaC.
- Compile using `--output-exe`, `--bundle` and `--trim=safe`.
- Use version-appropriate experimental flags where required.

StaticCompiler:

```julia
using StaticCompiler, StaticTools

hello() = println(c"Hello, world!")

compile_executable(hello, (), "./")
```

Verify with:

```bash
file ./hello
ldd ./hello
ls -lh ./hello
du -sh ./build
hyperfine --warmup 10 --runs 100 './hello'
```

Use `strace` or equivalent tools to check for archive extraction, unexpected file creation and runtime compiler invocation.

Test execution on a clean machine without Julia installed.

### 7.6 Progressive static compilation experiments

Test:

1. Hello World.
2. Recursive numerical function.
3. Mutually recursive functions.
4. Memoized recursive functions.
5. Typed array-based caches.
6. Dictionary-based caches.
7. Explicitly allocated contexts.
8. Disposable nested projections.
9. BasicTerm SC.
10. Cash Value ME.
11. MYGA.
12. Models using financial and data libraries.
13. GPU-enabled standalone deployment.

Measure actual deployment sizes, compilation times, startup times, execution times and memory usage.

Previous discussions suggested provisional targets of under 1–5 MB for runtime-independent liability executables and approximately 25–50 MB for more complete trimmed applications.

These are illustrative engineering targets, not established requirements or demonstrated capabilities.

## 8. Learnings about Rust

Rust provides native compilation, explicit ownership, borrowing and strong compile-time memory and concurrency safety for safe code.

Potential advantages:

- C/C++-class performance.
- Efficient data structures.
- Predictable memory reclamation.
- Strong parallel execution.
- Compact native executables.
- Excellent native data-processing libraries.
- Strong web and desktop application infrastructure.
- Python integration through PyO3.

Potential disadvantages:

- Dynamic modelling requires additional infrastructure.
- Recursive model ownership structures can be challenging.
- Interactive formula development is less natural.
- Financial and actuarial libraries are less comprehensive than QuantLib and JuliaActuary.
- GPU tooling requires specialized backends.

A possible role is a native execution engine supporting typed caches, independent projection contexts and parallel policy projections.

References:

- https://www.rust-lang.org/
- https://doc.rust-lang.org/book/
- https://doc.rust-lang.org/cargo/reference/profiles.html
- https://pyo3.rs/
- https://www.maturin.rs/
- https://github.com/rayon-rs/rayon
- https://github.com/evcxr/evcxr
- https://github.com/Rust-GPU/Rust-CUDA
- https://github.com/tracel-ai/cubecl

## 9. Learnings about .NET

.NET is a potentially strong complete application platform rather than merely a calculation backend.

Relevant features:

- C# and F#.
- JIT compilation.
- Native AOT compilation.
- Roslyn runtime compilation.
- Reflection and dynamic model construction.
- F# Interactive.
- Hot Reload.
- Strong IDE and debugging tools.
- Native multithreading.
- Enterprise integration.
- Financial libraries.
- Excel integration.
- Web and desktop application frameworks.

Native AOT can produce genuine self-contained native executables without requiring a separately installed .NET runtime.

Microsoft published .NET 8 Hello World sizes of approximately:

- Windows x64: 1.77 MB.
- Linux x64: 1.84 MB.

These are published measurements for simple applications, not actuarial engines.

Native AOT restricts runtime code generation, dynamic assembly loading and some reflection operations.

A possible architecture is interactive modelling using ordinary .NET and exporting finalized model structures using Native AOT.

Important development: Polyglot Notebooks was deprecated on March 27, 2026, and .NET Interactive on April 24, 2026. The repository was archived subsequently.

Alternative interactive tools include F# Interactive, Roslyn scripting and LINQPad.

References:

- https://dotnet.microsoft.com/
- https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/
- https://learn.microsoft.com/en-us/dotnet/core/whats-new/dotnet-8/runtime
- https://devblogs.microsoft.com/dotnet/announcing-dotnet-8-preview-1/
- https://github.com/dotnet/roslyn
- https://github.com/dotnet/interactive
- https://github.com/dotnet/interactive/issues/4163
- https://learn.microsoft.com/en-us/dotnet/fsharp/tools/fsharp-interactive/
- https://www.linqpad.net/
- https://dotnet.microsoft.com/en-us/apps/aspnet/web-apps/blazor

## 10. Learnings about Codon

Codon is a native compiler for Python-like code based on LLVM.

Relevant capabilities:

- Automatic static type inference.
- Native compilation.
- Python-like syntax.
- Native classes and inheritance.
- Native data structures.
- Native NumPy implementation.
- Native multithreading.
- NVIDIA GPU compilation.
- JIT decorator for integration with Python.
- Python extension module generation.
- Native executable generation.
- Interactive REPL and Jupyter integration.

Codon is not a completely compatible CPython replacement.

Some Python semantics differ, and dynamic Python libraries may execute through an embedded CPython interpreter.

Codon uses garbage collection for managed native allocations.

Potential advantages:

- Retaining Python-like actuarial formulas.
- Reducing custom type inference and compilation infrastructure.
- Supporting CPU and GPU compilation within one compiler.
- Potentially easier migration from exported modelx models.

Unresolved questions:

- Performance of complex recursive and mutually recursive cells.
- Compatibility with modelx-style semantics.
- Typed memoization performance.
- Memory disposal.
- GPU recursion and nested projections.
- Standalone executable dependencies.
- Fully static linking.
- Current operating system support.

Codon is licensed under Apache 2.0.

References:

- https://github.com/exaloop/codon
- https://docs.exaloop.io/
- https://docs.exaloop.io/codon/general/differences/
- https://docs.exaloop.io/developers/compilation/
- https://docs.exaloop.io/developers/roadmap/
- https://docs.exaloop.io/codon/advanced/gpu/
- https://docs.exaloop.io/codon/interoperability/python/
- https://docs.exaloop.io/codon/interoperability/decorator/
- https://docs.exaloop.io/codon/interoperability/pyext/

## 11. Learnings about Mojo

Mojo combines Python-like syntax with native compilation, systems programming and heterogeneous hardware support.

Relevant capabilities:

- Static-oriented typing.
- Ownership and lifetime management.
- Explicit memory control.
- Compile-time specialization.
- Native SIMD.
- CPU and GPU compilation.
- Python interoperability.
- MLIR-based compiler infrastructure.

Mojo is not a drop-in Python replacement.

Imported Python libraries continue to depend on Python and are not automatically bundled into native Mojo executables.

Mojo 1.0 was released on August 11, 2026. The language and compiler are now open source under Apache 2.0 according to the official project.

Mojo's native CPU/GPU capabilities and explicit memory management make it relevant to recursive modelling and nested projection contexts.

However, verify:

- General recursion and mutual recursion on GPUs.
- Financial and numerical library coverage.
- Native data-processing libraries.
- Standalone executable dependencies.
- Native Windows availability.
- Stability of language and APIs.
- AI agents' effectiveness with current versions.

References:

- https://mojolang.org/
- https://mojolang.org/docs/
- https://mojolang.org/releases/v1.0.0/
- https://mojolang.org/releases/
- https://mojolang.org/docs/tools/compilation/
- https://mojolang.org/docs/manual/python/python-from-mojo/
- https://github.com/modular/modular
- https://github.com/modular/skills

## 12. Learnings about C and C++

C and C++ provide mature native execution, excellent control over memory and well-established GPU toolchains.

Advantages:

- Native performance.
- Compact executables.
- Explicit memory layouts.
- Mature compiler optimization.
- SIMD.
- Mature financial libraries.
- Native shared libraries.
- CUDA, HIP, SYCL and other accelerator technologies.

Disadvantages:

- More custom modelling infrastructure.
- Less natural interactive prototyping.
- Memory safety and undefined behaviour risks.
- Potentially complex compilation and build systems.

C++ has a particularly strong financial modelling ecosystem through QuantLib and ORE.

Interactive tools include Cling, cppyy and Jupyter C++ kernels.

C/C++ should serve as a performance reference, but should not automatically be selected as the production platform.

References:

- https://gcc.gnu.org/
- https://clang.llvm.org/
- https://www.quantlib.org/
- https://www.opensourcerisk.org/
- https://github.com/OpenSourceRisk/Engine
- https://cppyy.readthedocs.io/
- https://github.com/root-project/cling
- https://github.com/jupyter-xeus/xeus-cpp
- https://docs.nvidia.com/cuda/

## 13. Learnings about JAX

JAX provides high-performance numerical compilation and composable transformations within Python.

Relevant capabilities:

- JIT compilation.
- CPU and GPU execution.
- Automatic differentiation.
- Automatic batching through `vmap`.
- Parallel execution and sharding.
- XLA compilation.
- Structured control-flow operations.
- Export through StableHLO.

Potential advantages:

- Excellent numerical and Python ecosystem.
- Interactive notebooks.
- Differentiable financial calculations.
- Large-scale stochastic projections.
- GPU execution.

Potential disadvantages:

- JIT compilation restrictions on arbitrary Python control flow.
- Difficulty with mutable memoization.
- Restricted dynamic model construction inside compiled code.
- General recursion does not map naturally onto its execution model.
- Standalone executable deployment is not straightforward.

A compiler could potentially transform recursive actuarial formulas into JAX-compatible execution schedules without requiring actuaries to manually rewrite formulas.

This is a hypothesis requiring experimentation.

References:

- https://docs.jax.dev/
- https://docs.jax.dev/en/latest/201/jit.html
- https://docs.jax.dev/en/latest/control-flow.html
- https://docs.jax.dev/en/latest/export/export.html
- https://docs.jax.dev/en/latest/default_dtypes.html
- https://openxla.org/
- https://github.com/openxla/stablehlo

## 14. Other candidate technologies

### PyPy

A Python implementation using tracing JIT compilation.

Could accelerate existing modelx or exported Python models without developing a separate compiler.

Potential issues include JIT warm-up, dynamic execution paths, garbage collection and compatibility or overhead with CPython extension modules.

Test original modelx and exported pure Python models independently.

References:

- https://pypy.org/
- https://doc.pypy.org/en/latest/

### Zig

A native systems programming language with explicit allocators and compile-time programming.

Potentially suitable for arena-based nested projection contexts, native caches and compact executables.

Its C/C++ compilation and cross-compilation toolchain is also interesting independently of adopting the language.

Potential issues include pre-1.0 stability, manual memory management and limited native scientific libraries.

References:

- https://ziglang.org/
- https://ziglang.org/documentation/

### LLVM and MLIR

LLVM provides low-level optimization and machine-code generation.

MLIR allows domain-specific, higher-level representations and transformations.

A custom actuarial compiler could represent:

- Cells and recursive dependencies.
- Typed memoization.
- Projection contexts.
- Cache specialization.
- Memory layouts.
- Batched calculation.
- Parallel execution.
- Automatic recursion transformations.

These could subsequently be lowered to LLVM or another execution backend.

Direct LLVM or MLIR development offers more compiler control but requires maintaining more compiler infrastructure.

Do not assume direct LLVM generation produces faster code than Cython, C++ or Julia using equivalent compiler optimizations.

References:

- https://llvm.org/
- https://llvm.org/docs/LangRef.html
- https://mlir.llvm.org/
- https://llvmlite.readthedocs.io/

Other acceleration references:

- https://cython.org/
- https://numba.readthedocs.io/
- https://github.com/serge-sans-paille/pythran
- https://mypyc.readthedocs.io/
- https://nuitka.net/

## 15. Financial and actuarial libraries

Evaluate actual instrument coverage, numerical methods, extensibility, performance and deployment compatibility.

### Julia

JuliaActuary ecosystem:

- FinanceModels.jl
- FinanceCore.jl
- ActuaryUtilities.jl
- MortalityTables.jl
- LifeContingencies.jl
- EconomicScenarioGenerators.jl
- ExperienceAnalysis.jl

References:

- https://juliaactuary.org/
- https://juliaactuary.org/packages
- https://juliaactuary.org/benchmarks
- https://docs.juliaactuary.org/
- https://github.com/JuliaActuary

### C++

- QuantLib.
- Open Source Risk Engine.

References:

- https://www.quantlib.org/
- https://www.quantlib.org/extensions.shtml
- https://www.opensourcerisk.org/
- https://github.com/OpenSourceRisk/Engine

### .NET

- QLNet, a C# QuantLib port.
- QuantLib language bindings.
- Math.NET Numerics.

References:

- https://github.com/amaggiulli/QLNet
- https://github.com/lballabio/QuantLib-SWIG
- https://numerics.mathdotnet.com/

### Rust

- RustQuant.
- Emerging QuantLib ports and native bindings.
- Potential integration with established C++ libraries.

References:

- https://github.com/avhz/RustQuant
- https://github.com/piquette/quantlib
- https://www.quantlib.org/extensions.shtml

### Codon, Mojo and JAX

Potentially reuse Python financial libraries, including QuantLib, through interoperability.

Evaluate whether this requires retaining CPython, introduces conversion overhead or prevents compact standalone deployment.

JAX-specific differentiable financial libraries may also be relevant.

Reference:

- https://github.com/lu-research/finax

### Required asset modelling coverage

Investigate:

- Fixed-rate bonds.
- Floating-rate bonds.
- Multi-currency instruments.
- Yield curves and discounting.
- Credit spreads.
- Interest rate swaps.
- FX forwards.
- FX swaps.
- Cross-currency swaps.
- Mortgage-backed securities.
- ABS tranches.
- Scheduled principal repayments.
- Prepayments.
- Senior and junior principal allocation.
- Cash flow waterfalls.
- Market valuation.
- Duration and convexity.
- DV01, KRD and CS01.
- Portfolio optimization.

Do not confuse an asset-pricing library with a complete ALM projection framework.

Multi-period ALM additionally requires evolving portfolio state, future cash flows, future market valuation, reinvestment, rebalancing and interactions with liabilities.

Complex ABS and structured credit projections may require custom implementation regardless of platform.

## 16. Data-processing and numerical ecosystems

### Julia

- DataFrames: https://dataframes.juliadata.org/
- CSV: https://csv.juliadata.org/
- Arrow: https://arrow.apache.org/julia/
- DuckDB: https://duckdb.org/docs/stable/clients/julia.html
- Distributions: https://juliastats.org/Distributions.jl/stable/
- SciML: https://sciml.ai/
- JuMP: https://jump.dev/
- ForwardDiff: https://juliadiff.org/ForwardDiff.jl/
- XLSX: https://felipenoris.github.io/XLSX.jl/
- PythonCall: https://github.com/JuliaPy/PythonCall.jl

### Rust

- Polars: https://pola.rs/
- DataFusion: https://datafusion.apache.org/
- Arrow Rust: https://github.com/apache/arrow-rs
- ndarray: https://github.com/rust-ndarray/ndarray
- nalgebra: https://nalgebra.rs/
- faer: https://github.com/sarah-ek/faer-rs
- good_lp: https://github.com/rust-or/good_lp
- Clarabel: https://github.com/oxfordcontrol/Clarabel.rs
- Calamine: https://github.com/tafia/calamine
- rust_xlsxwriter: https://github.com/jmcnamara/rust_xlsxwriter
- SQLx: https://github.com/launchbadge/sqlx

### .NET

- Microsoft.Data.Analysis: https://learn.microsoft.com/en-us/dotnet/api/microsoft.data.analysis
- Deedle: https://github.com/fslaborg/Deedle
- Math.NET Numerics: https://numerics.mathdotnet.com/
- ML.NET: https://dotnet.microsoft.com/en-us/apps/ai/ml-dotnet
- Excel-DNA: https://excel-dna.net/
- ClosedXML: https://github.com/ClosedXML/ClosedXML
- Entity Framework: https://learn.microsoft.com/en-us/ef/
- Orleans: https://learn.microsoft.com/en-us/dotnet/orleans/

### C++

- Eigen: https://eigen.tuxfamily.org/
- Boost: https://www.boost.org/
- Apache Arrow: https://arrow.apache.org/docs/cpp/
- DuckDB: https://duckdb.org/
- OpenBLAS: https://www.openblas.net/
- LAPACK: https://www.netlib.org/lapack/

### JAX and Python

- NumPy: https://numpy.org/
- pandas: https://pandas.pydata.org/
- SciPy: https://scipy.org/
- Polars: https://pola.rs/
- PyArrow: https://arrow.apache.org/docs/python/
- Diffrax: https://docs.kidger.site/diffrax/
- Optimistix: https://docs.kidger.site/optimistix/
- Optax: https://optax.readthedocs.io/

### Optimization solvers

Investigate native interfaces and interoperability for:

- HiGHS: https://highs.dev/
- Ipopt: https://coin-or.github.io/Ipopt/
- OR-Tools: https://developers.google.com/optimization
- Gurobi: https://www.gurobi.com/
- CPLEX: https://www.ibm.com/products/ilog-cplex-optimization-studio
- Clarabel: https://clarabel.org/

Apache Arrow and the Arrow C Data Interface may provide language-independent exchange of large columnar datasets.

Reference:

https://arrow.apache.org/docs/format/CDataInterface.html

## 17. Interactive dashboards and application development

Distinguish analytical dashboards from complete enterprise applications.

Analytical requirements:

- Interactive assumptions.
- Editable tables.
- Charts.
- Sensitivity analysis.
- Scenario comparisons.
- Formula exploration.
- Reactive recalculation.

Enterprise requirements:

- Authentication.
- Model and assumption management.
- Run scheduling.
- Version control.
- Approval workflows.
- Audit trails.
- Database integration.
- Distributed execution.

### Julia

- Genie.
- Stipple.
- Pluto.
- Makie/WGLMakie.

### .NET

- Blazor: https://dotnet.microsoft.com/en-us/apps/aspnet/web-apps/blazor
- MudBlazor: https://mudblazor.com/
- Radzen: https://www.radzen.com/
- ScottPlot: https://scottplot.net/
- Avalonia: https://avaloniaui.net/

### Rust

- Leptos: https://leptos.dev/
- Axum: https://github.com/tokio-rs/axum
- Tauri: https://tauri.app/
- Dioxus: https://dioxuslabs.com/
- egui: https://github.com/emilk/egui

### C++

- Qt: https://www.qt.io/
- Wt: https://www.webtoolkit.eu/wt
- Dear ImGui: https://github.com/ocornut/imgui

### Python/JAX/Codon/Mojo

- Streamlit: https://streamlit.io/
- Dash: https://dash.plotly.com/
- Panel: https://panel.holoviz.org/
- Shiny for Python: https://shiny.posit.co/py/
- marimo: https://marimo.io/
- Jupyter: https://jupyter.org/

Codon and Mojo can potentially use Python dashboards, but this introduces a separate Python application layer.

Julia and Python appear particularly strong for interactive mathematical experimentation. .NET appears strong for enterprise application development. Rust is attractive for native application infrastructure and compact deployment.

These are qualitative assessments requiring end-to-end testing.

## 18. GPU computing and recursive models

GPU support is a significant platform selection criterion.

Distinguish:

- Calling external GPU libraries.
- Writing GPU kernels in the same language.
- Compiling existing numerical functions for GPUs.
- Automatically transforming recursive model definitions for GPU execution.
- Ahead-of-time GPU kernel deployment.

### Native recursive execution

CUDA C++ supports recursion in device functions, although global kernel entry functions have restrictions.

Numba CUDA supports some self-recursion but does not support mutual recursion between different functions.

Julia CUDA.jl, Codon, Mojo and Rust GPU backends require experimental verification for complex mutually recursive actuarial models.

JAX may require transformations into structured control flow or an explicit execution schedule.

Do not assume that recursive actuarial formulas must be manually rewritten into iterative or vectorized formulas.

### Possible GPU architectures

Evaluate independently:

1. Native recursive function calls with typed memoization.
2. Compiler-generated explicit evaluation stacks.
3. Compiler-generated dependency schedules.
4. Batched or vectorized recursive evaluation.
5. Hybrid CPU/GPU execution.

A GPU thread could potentially execute an entire independent policy-scenario projection using recursive functions.

Parallelism can be obtained across:

- Policies.
- Scenarios.
- Shocks.
- Instruments.
- Independent nested projections.

Time-step dependencies can remain sequential within a policy.

### GPU memory considerations

Potential challenges:

- Recursion depth.
- Call stack memory.
- Register pressure.
- GPU occupancy.
- Branch divergence.
- Dynamic allocation.
- Large memoization caches.
- Irregular memory accesses.
- Nested projections.
- Data transfer overhead.
- GPU memory bandwidth.

For example:

100 cached cells × 360 periods × 9 bytes per cached value = approximately 324 KB per projection.

100,000 independent policy-scenario projections would require approximately 32.4 GB of cache memory alone.

This excludes inputs, outputs, stacks and temporary allocations.

Consider:

- Selective caching.
- Typed array-based caches.
- Compact validity bitmaps.
- Preallocated contexts.
- Memory arenas.
- Cache reuse.
- Batching.
- Period-major versus policy-major layouts.
- Coalesced global memory access.
- Grouping similar policies to reduce divergence.

The modelling language and formula definitions may remain unchanged while the compiler generates different CPU and GPU cache layouts.

### FP64 performance

Double precision is important for financial modelling.

Do not use FP16, FP32 or AI tensor throughput as a proxy for actuarial performance.

Compare:

- Consumer GPUs.
- Scientific GPUs.
- CPU execution.
- FP64 throughput.
- Memory bandwidth.
- VRAM capacity.
- Numerical reproducibility.
- Hardware and cloud cost.
- Cost per billion policy-months.

Test whether realistic models are compute-bound, memory-bound or latency-bound.

### GPU references

- CUDA programming guide: https://docs.nvidia.com/cuda/cuda-programming-guide/
- CUDA recursion restrictions: https://docs.nvidia.com/cuda/cuda-programming-guide/05-appendices/cpp-language-support.html
- CUDA best practices: https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/
- CUDA driver API: https://docs.nvidia.com/cuda/cuda-driver-api/
- CUDA Julia: https://cuda.juliagpu.org/
- Julia GPU kernel restrictions: https://cuda.juliagpu.org/stable/development/kernel/
- Julia GPU ecosystem: https://juliagpu.org/
- KernelAbstractions: https://github.com/JuliaGPU/KernelAbstractions.jl
- AMDGPU.jl: https://github.com/JuliaGPU/AMDGPU.jl
- Metal.jl: https://github.com/JuliaGPU/Metal.jl
- oneAPI.jl: https://github.com/JuliaGPU/oneAPI.jl
- Numba CUDA recursion: https://nvidia.github.io/numba-cuda/user/cudapysupported.html
- Numba CUDA: https://nvidia.github.io/numba-cuda/
- Rust CUDA: https://github.com/Rust-GPU/Rust-CUDA
- CubeCL: https://github.com/tracel-ai/cubecl
- ILGPU: https://ilgpu.net/
- ComputeSharp: https://github.com/Sergio0694/ComputeSharp
- Triton: https://triton-lang.org/
- NVIDIA Warp: https://github.com/NVIDIA/warp
- SYCL: https://www.khronos.org/sycl/
- HIP: https://rocm.docs.amd.com/projects/HIP/en/latest/

## 19. Julia standalone GPU deployment

A genuine GPU-enabled executable normally consists of a CPU launcher and GPU kernels.

A possible Julia architecture:

- Compile CPU orchestration code ahead of time.
- Compile GPU kernels into PTX or CUBIN.
- Bundle or embed the GPU binaries.
- Load GPU kernels through the driver API.
- Execute without a separately installed Julia compiler.

PTX can require driver-level compilation. CUBIN contains GPU-specific machine code.

This architecture is technically plausible but should not be treated as an established turnkey Julia capability.

### CUDA.jl binary caching

CUDA.jl 6.4, released September 14, 2026, introduced persistent caching of compiled GPU binaries.

The developers published a benchmark using Julia 1.13, CUDA 13.4 and an RTX 5080:

- Without caching: approximately 1.3 seconds.
- CUDA.jl 6.3 inference caching: approximately 130 ms.
- CUDA.jl 6.4 binary caching: approximately 4.7 ms.

This measured the first call to a specific GPU image-processing function in a fresh Julia session after initial setup. It did not measure complete process startup, and some compilation remained.

The developers explicitly identified static CUDA.jl compilation through JuliaC as an area requiring further work.

Reference:

https://juliagpu.org/post/2026-09-14-cuda_6.4/

Do not equate persistent GPU binary caching with fully standalone ahead-of-time GPU deployment.

Test the current state of this capability.

## 20. Preliminary ecosystem observations

The following are qualitative observations, not measured rankings.

| Platform | Distinctive potential | Important uncertainties |
|---|---|---|
| Julia | Unified scientific modelling, actuarial libraries, interactivity | Static deployment, GC, specialization, GPU export |
| Rust | Native performance, memory safety, data processing, small binaries | Financial libraries, interactive modelling |
| .NET | Enterprise applications, financial libraries, Excel, AOT | GPU ecosystem, dynamic model compatibility with AOT |
| Codon | Python-like formulas, native compilation, CPU/GPU | Python compatibility, GC, deployment |
| Mojo | Hardware portability, SIMD, ownership, native CPU/GPU | Ecosystem maturity, recursive GPU models |
| C/C++ | Financial libraries, native performance, CUDA, deployment | Modelling infrastructure and interactive development |
| JAX | Differentiation, numerical transformations, GPU ecosystem | Dynamic recursion, memoization, standalone deployment |

Each platform should be evaluated both as a complete platform and as one component of a hybrid architecture.

## 21. Benchmark methodology

Use two distinct performance comparisons.

### Equivalent architecture comparison

Implement equivalent:

- Algorithms.
- Formula definitions.
- Numerical precision.
- Cache layouts.
- Data structures.
- Output requirements.
- Parallelism.
- Optimization settings.

This helps isolate technology-specific overhead.

### Best achievable architecture comparison

Allow each platform to exploit its distinctive capabilities.

For example:

- Julia specialization.
- Rust ownership and memory layout.
- C++ template specialization.
- .NET JIT and Native AOT.
- Codon native type inference.
- Mojo SIMD and GPU support.
- JAX compilation and batching.

Document architectural differences explicitly.

Do not unfairly force every platform to reproduce the existing modelx implementation.

## 22. Proposed benchmark suite

### Minimal technical benchmarks

- Recursive function calls.
- Mutual recursion.
- Small-function dispatch.
- Typed memoization.
- Cache lookup and insertion.
- Array versus dictionary caches.
- Dynamic context resolution.
- Formula inheritance.
- Nested contexts.
- Arena allocation.
- Explicit cache disposal.

### Liability models

Use existing lifelib models where available:

- BasicTerm SC.
- Cash Value ME.
- MYGA.
- US Variable Annuity.
- SEC model variants.
- DV01.
- KRD.
- CS01.

Include existing optimized modelx-cython and handwritten C implementations as control groups.

### Asset and ALM models

- Fixed and floating-rate bond valuation.
- Interest rate swaps.
- FX forwards and swaps.
- Multi-currency discounting.
- ABS tranche projections.
- Economic scenario generation.
- Portfolio optimization.
- Dynamic asset portfolio composition.
- Annual portfolio rebalancing.
- Integrated asset and liability projections.

### Nested regulatory projections

- Bermuda EBS BEL.
- Repeated nested liability and asset projections.
- Solver-driven projections.
- Capital shocks.
- Disposal of intermediate calculation contexts.

Use the applicable regulatory specifications rather than assuming any particular scenario count or valuation methodology.

### Large-scale execution

- Increasing policy counts.
- Increasing scenario counts.
- Increasing projection horizons.
- CPU scaling across multiple cores.
- GPU batch scaling.
- Multi-GPU execution.
- Cloud execution.

### Application benchmark

Construct a small but complete modelling application with:

- Editable assumptions.
- Interactive formula development.
- Cell inspection.
- Liability and asset projections.
- Sensitivity analysis.
- DataFrame results.
- Interactive dashboard.
- Parquet and Excel integration.
- Standalone executable or shared library export.

## 23. Metrics

Collect:

- Cold and warm execution time.
- Time per policy.
- Time per policy-month.
- Throughput.
- CPU scalability.
- GPU scalability.
- Peak RAM.
- Peak VRAM.
- Retained memory.
- Cache sizes.
- Allocation count.
- Compilation time.
- Incremental compilation time.
- Time to first result.
- Process startup latency.
- Total deployment size.
- Executable size.
- Runtime dependencies.
- Numerical errors.
- Handwritten and generated code size.
- Development effort.
- Agent tokens and execution time.
- Failed attempts.
- Human intervention.
- Maintenance effort.
- Interoperability overhead.
- Hardware cost per unit of computation.

Record exact hardware, operating system, compiler versions, dependency versions and optimization flags.

Ensure GPU execution is synchronized before measuring elapsed time.

Separate compilation, initialization, calculation, data transfer and output materialization.

## 24. Interactive development benchmark

Ask independent implementation agents to:

1. Create a recursive liability model.
2. Modify assumptions.
3. Modify an existing formula.
4. Add a new cell.
5. Override formulas for a different product.
6. Add a reference to another model.
7. Inspect an intermediate calculation.
8. Introduce a nested projection.
9. Change cache behaviour.
10. Add a dashboard.
11. Export the finalized model.

Measure both AI implementation effort and interactive feedback latency.

The existence of a notebook kernel alone is not sufficient evidence of excellent interactive modelling capabilities.

## 25. AI-driven maintainability benchmark

Have independent agents implement the same specification for different platforms using comparable models, thinking budgets and tools.

Then introduce a substantial new requirement that was not disclosed during the original implementation.

Examples:

- Additional product inheritance.
- New calculation dimension.
- Additional nested projection.
- New asset type.
- Non-integer cell arguments.
- Dynamic portfolio composition.
- Alternative cache strategy.
- GPU execution.
- New production deployment target.

Measure the ability to extend the implementation without breaking existing functionality or introducing unnecessary complexity.

Use independent verification and architecture review agents.

Do not allow the implementing agent to be solely responsible for validating its own results.

## 26. Research stages

### Stage 1 — Requirements and feasibility

- Formalize requirements.
- Separate mandatory requirements from preferences.
- Verify current platform capabilities.
- Review primary documentation and licensing.
- Identify blockers and uncertainties.

### Stage 2 — Minimal prototypes

Implement small recursive calculation engines on feasible platforms.

Verify:

- Recursive and mutually recursive execution.
- Typed memoization.
- Model composition.
- Nested contexts.
- Memory management.
- Native compilation.

### Stage 3 — Representative model benchmarks

Implement realistic lifelib liability models and compare correctness, runtime and memory.

### Stage 4 — Architecture optimization

Allow each platform to exploit its strengths.

Investigate CPU optimization, GPU execution, memory layouts and compiler transformations.

### Stage 5 — Ecosystem and deployment

Test financial libraries, optimization, data handling, dashboards, interactive modelling and compact deployment.

### Stage 6 — Maintainability

Introduce new requirements and measure implementation and modification effort.

### Stage 7 — Independent verification

Reproduce benchmarks, review source code and challenge assumptions.

### Stage 8 — Platform decision

Identify Pareto-optimal architectures.

Apply transparent scoring and sensitivity analysis only after collecting meaningful evidence.

Avoid selecting a platform based purely on theoretical capabilities.

## 27. Decision principles

- No predetermined winning platform.
- No requirement to retain Python.
- No requirement to retain modelx.
- No assumption that a custom compiler is necessary.
- No assumption that a single-language architecture is preferable.
- No assumption that recursion must be manually eliminated for GPU execution.
- No weighting for human talent availability.
- No unverified numerical performance claims.
- No elimination solely on theoretical grounds where a small experiment can resolve uncertainty.
- No requirement to reproduce existing implementation weaknesses.
- No assumption that maximum raw execution speed is equivalent to maximum overall platform value.

Evaluate complete architectures, not isolated programming languages.

A hybrid architecture may be preferable, but its interoperability, deployment and maintenance costs must be included.

Use mandatory feasibility requirements to eliminate unsuitable architectures before weighted scoring.

Do not assign arbitrary precise scores to untested capabilities.

## 28. Outstanding research questions

The following remain particularly important:

1. Can Julia match optimized handwritten C on complex recursive actuarial models?
2. Can JuliaC compile realistic liability models into compact bundles?
3. Can StaticCompiler compile realistic recursive memoized models without duplicating formulas?
4. Can Julia support compact, fully precompiled CPU/GPU deployment?
5. Can Codon significantly reduce custom compiler infrastructure while retaining modelling flexibility?
6. Can Mojo efficiently execute mutually recursive liability models on GPUs?
7. Can Rust provide dynamic modelling flexibility without excessive custom infrastructure?
8. Can .NET combine interactive formula development with compact Native AOT deployment?
9. Can JAX automatically transform recursive modelling semantics into efficient execution schedules?
10. Which asset modelling libraries can be reused without introducing excessive runtime dependencies?
11. Which platform provides the lowest total development and maintenance effort under AI-driven development?
12. Which architecture offers the best combination of performance, interactive flexibility, deployment and long-term sustainability?

## 29. Instructions for the receiving session

Treat this document as a research handover, not as an established technical specification.

The findings reflect discussions and documentation available through December 11, 2026.

Recheck current versions, compatibility and published capabilities, particularly for rapidly evolving technologies such as JuliaC, StaticCompiler, Mojo, Codon and GPU compiler backends.

Distinguish:

- Verified documentation.
- Published third-party benchmarks.
- Independently reproduced results.
- Qualitative assessments.
- Architectural hypotheses.
- Proposed engineering targets.
- Unresolved questions.

Where possible, run actual experiments rather than merely describing how they could be performed.

If the environment prevents an experiment, report the exact blocker and do not present published results as independently measured findings.

Maintain reproducible source code, benchmark scripts, raw results, documentation, dependency versions and architectural decision records.

Allow independent agents to challenge conclusions and revisit earlier decisions when new evidence becomes available.

The final deliverable should provide an evidence-based comparison of viable architectures, their trade-offs, limitations, risks and experimental results, leading to a defensible platform selection without prescribing the outcome in advance.
