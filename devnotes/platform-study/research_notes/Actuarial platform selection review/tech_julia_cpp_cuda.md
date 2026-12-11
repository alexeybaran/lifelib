# Julia + CUDA.jl versus C/C++ + CUDA: technical status as of 11 December 2026

Research note for the actuarial platform selection review. It covers each stack's compiler and runtime, GPU route, deployment (with sizes and start-up times where published), interactive development, stability and licensing. It then checks the claims in handover A (section 7, Julia and C++ parts) and handover B (sections 6, 7, 12, 18 and 19) one by one.

**Evidence tags used on every finding**
- **[verified]**: read in the primary source, either by a live fetch in this session or in the local copy of the primary page supplied by the coordinator (`scratchpad/webcache/text/<file>`; the file is named in each citation).
- **[secondary]**: known only from a web-search summary or a secondary write-up; the primary page was not read.
- **[unverified]**: background knowledge, or a point not found in any source read. It is stated only so that it can be checked.

Nothing was built or run. Every size and timing below is a published figure, not an independently reproduced result. Live fetches from juliagpu.org, cuda.juliagpu.org, docs.nvidia.com, developer.nvidia.com, gcc.gnu.org, jso.dev and julialang.github.io failed in this session. Those pages were verified from the coordinator's local copies instead.

---

## Q1. Julia compiler and runtime: current versions, latency, threading, GC

### Takeaway
The current stable release is Julia 1.13.5 (10 December 2026). The LTS is still 1.10.x (1.10.14), and 1.14 is in beta.

Julia 1.13 (highlights post dated 10 September 2026) has large measured gains:
- precompilation roughly 30% faster than 1.12;
- start-up 69.1 ms falling to 56.7 ms;
- a full garbage collection (GC) in a bare session falling from 35 ms to 2 ms.

Julia 1.12 (8 October 2025) changed the threading defaults and made structs and constants redefinable.

### Cited Findings
- **Current releases.** "The current stable release is Julia 1.13.5 (December 10, 2026)." "The long-term support (LTS) release is Julia 1.10.14." — [Julia downloads](https://julialang.org/downloads/) [verified]
- **Release sequence on GitHub.** v1.13.5 on 10 Dec, v1.14.0-beta2 on 30 Nov, v1.10.14 on 21 Nov, v1.13.4 on 13 Nov, v1.14.0-beta1 on 13 Nov, v1.13.3 on 26 Oct, v1.14.0-alpha1 on 21 Oct, v1.13.2 on 15 Oct. — [JuliaLang/julia releases](https://github.com/JuliaLang/julia/releases) [verified]
- **1.13 announcement.** The highlights post is dated 10 September 2026. — [Julia 1.13 highlights](https://julialang.org/blog/2026/09/julia-1.13-highlights/) [verified]. The Discourse announcement says v1.13.0 "contains no breaking changes". — [Discourse](https://discourse.julialang.org/t/julia-v1-13-0-has-been-released/139326) [secondary]
- **1.13 latency.** Precompilation takes "roughly 30% less time … than 1.12, and roughly 10-20% less time than 1.10 (LTS)". Start-up measured with hyperfine is 69.1 ms on 1.12 and 56.7 ms on 1.13. Time-to-first-execution (TTFX) tracking started on 7 September 2026. — [Julia 1.13 highlights](https://julialang.org/blog/2026/09/julia-1.13-highlights/) [verified]
- **1.13 garbage collection.** Sysimage and package-image objects "are loaded as permanently marked and the mark phase never enters them". Measured effects:
  - full GC in a bare session: 35 ms → 2 ms;
  - full GC after `using GLMakie`: 187 ms → 68 ms;
  - a Dict benchmark: 1.699 s → 0.566 s, with the GC share falling from 79.80% to 44.32%.

  — [Julia 1.13 highlights](https://julialang.org/blog/2026/09/julia-1.13-highlights/) [verified]
- **1.13 threading.** Idle threads now park, and `@spawn` wakes one thread instead of all of them. Reported gains: none on macOS, 1.1–1.6x on 16-core Linux, 10–300x on Windows and on oversubscribed machines. — [Julia 1.13 highlights](https://julialang.org/blog/2026/09/julia-1.13-highlights/) [verified]
- **1.13 NEWS: new items.** A `JULIA_CPU_TARGET` `sysimage` keyword, `PaddedSpinLock` and `Base.active_manifest()`. — [Julia v1.13.0 NEWS.md](https://raw.githubusercontent.com/JuliaLang/julia/v1.13.0/NEWS.md) [verified]
- **1.13 NEWS: behaviour changes.** These come despite the "no breaking changes" message:
  - the `hash` values changed for some types;
  - the `@doc` return value changed;
  - `--sysimage-native-code=no` is deprecated.

  — [Julia v1.13.0 NEWS.md](https://raw.githubusercontent.com/JuliaLang/julia/v1.13.0/NEWS.md) [verified]
- **1.12 changes.**
  - Julia starts with one interactive thread by default (`-t1,1`).
  - `--threads=auto` respects CPU limits: in Docker with 4 CPUs it reports 4 threads, where 1.11 reported 22.
  - Structs and constants can now be redefined; Revise integration is in progress.
  - BOLT builds speed compilation by up to about 23% when combined with PGO and LTO (Linux only).
  - Pkg gains workspaces and apps.

  — [Julia 1.12 highlights](https://julialang.org/blog/2025/10/julia-1.12-highlights/) [verified]
- **Deployment-related core work.** The May 2026 "This Month in Julia World":
  - Serialization was made more trim-compatible.
  - System and package images were split so the serialised heap lives in `.ji` files, which lowers peak memory when building images.
  - Work is under way to port C++/LLVM parts out of `libjulia-internal` to C, "for smaller embedded deployments and for JuliaC-generated binaries".

  — [This Month in Julia World, Mar–Apr 2026](https://julialang.org/blog/2026/05/this-month-in-julia-world/index.html) (cached 0522.txt) [verified]

### Inferences
- The 1.13 gains reduce time to first result and GC pauses. They do not remove type inference and LLVM compilation for newly generated model code, so measure that latency on real generated models.
- The LTS (1.10) has neither trimming nor the 1.13 GC work. A production platform built on these features has to track current minor releases.

### Gaps
- I found no statement on when the LTS designation moves off 1.10. [unverified]
- I found no independent memory-footprint measurement for 1.13. [unverified]

---

## Q2. Julia static deployment: JuliaC and `--trim`, PackageCompiler, StaticCompiler and StaticTools

### Takeaway
JuliaC.jl (Julia 1.12 or later) builds three things on Linux, macOS and Windows:
- executables;
- shared libraries that export C-callable entry points;
- relocatable bundles.

`--trim=safe` keeps only code reachable from the entry points. Trimming is still not declared stable in 1.13:
- the entry-point marker is `Base.Experimental.entrypoint`;
- some builds need `--experimental`;
- the devdocs warn that a program trimmable in one version may not be trimmable in later versions.

The published Krylov.jl library bundle is about 269 MB untrimmed and about 19 MB with `--trim=safe` (Linux x86-64, embedded runtime). PackageCompiler apps bundle the whole runtime and still compile missed methods at run time. StaticCompiler.jl remains explicitly experimental.

### Cited Findings
- **1.12 trimming.** `--trim` is a "new experimental feature", and building a system image with it requires `--experimental`. Dynamic dispatch reachable from the entry points is an error. The hello-world `@main` example produces a binary listed at **1.1M**. — [Julia 1.12 highlights](https://julialang.org/blog/2025/10/julia-1.12-highlights/) [verified]
- **1.13 trimming.** "The juliac.jl script is now the JuliaC.jl package/application." More constructs can be trimmed (finalizers, `@cfunction`, `mapreduce`), and several trimming bugs were fixed. — [Julia 1.13 highlights](https://julialang.org/blog/2026/09/julia-1.13-highlights/) [verified]
- **Trimming devdocs** (generated 10 Dec 2026 with Julia 1.13.5):
  - Tracing starts from methods marked with `Base.Experimental.entrypoint`.
  - A call that is "too dynamic to reasonably narrow down" gives a compile-time error naming the call site.
  - `--trim=unsafe` and `--trim=unsafe-warn` skip those errors, but the result "may crash at run time".
  - Reflection (for example `getglobal(Base, Symbol(readchomp(stdin)))`) and type instability defeat trimming.
  - `stdin`, `stdout` and `stderr` are non-constant, so code should use `print(Core.stdout, x)`.
  - Use `--strip-ir` with `--trim`; `--strip-metadata` and `strip` shrink the binary further but remove debug info.
  - "Most users should build trimmed binaries with JuliaC.jl."
  - Some Base changes that enable trimming "would be considered breaking", so they apply only when trimming is requested (an opt-in to new variants of Base and some standard libraries).
  - Projects should run a CI job that performs a trimmed build and tests the result.
  - Trimming is only expected to work from concrete entry points. `@inferred` and `JET.@report_call` are the closest checks available to package authors.
  - Trimming "introduces new compatibility issues between minor versions … we are not able to guarantee that a program that can be trimmed in one version of Julia can also be trimmed in all future versions".

  — [Julia devdocs: System image building, Trimming](https://docs.julialang.org/en/v1.13/devdocs/sysimg/) (cached 9009.txt) [verified]
- **JuliaC.jl README.**
  - Requires Julia 1.12 or later.
  - Output flags: `--output-exe`, `--output-lib`, `--output-sysimage`, `--output-o`, `--output-bc`.
  - `--bundle <dir>` copies the needed libraries and artefacts and sets a relative rpath. `--bundle-lazy-artifacts` also bundles lazily downloaded artefacts.
  - `--privatize` renames the bundled libjulia (Unix only).
  - Other flags: `--trim[=mode]`, `--compile-ccallable`, and `--experimental` ("required for `--trim` on some builds").
  - Toolchain: gcc or clang on Linux and macOS, MSYS2 mingw on Windows.

  — [JuliaC.jl](https://github.com/JuliaLang/JuliaC.jl) [verified]
- **Krylov.jl published example.**
  - Requirements: Julia ≥ 1.13 and JuliaC.jl ≥ 0.3.10. `--bundle` "produces a self-contained library that embeds the Julia runtime".
  - Build command: `juliac --project . --compile-ccallable --trim=safe --bundle interfaces/build --output-lib .../libkrylov.so interfaces/src/LibKrylov.jl`.
  - Bundle layout: `lib/libkrylov.so`, `lib/julia/` (the runtime) and `include/` (generated `krylov.h` and `krylov.f90`).
  - Size on Linux x86-64, all solvers in 4 precisions: **about 269 MB untrimmed, about 19 MB with `--trim=safe`**.
  - Pre-built bundles are published from v0.10.7 for Linux (x86-64, aarch64), macOS (arm64, x86-64) and Windows x86-64.

  — [Krylov.jl docs source](https://github.com/JuliaSmoothOptimizers/Krylov.jl/blob/main/docs/src/interfaces/building.md) [verified]; [rendered page](https://jso.dev/Krylov.jl/dev/interfaces/building/) (cached 0112.txt) [verified]
- **PackageCompiler: three workflows.**
  - Sysimages, which "in general … are not relocatable to other machines".
  - Relocatable apps, which bundle "all dependencies … and Julia itself".
  - C libraries.

  It relies on "tracing" an example session, and "Any methods that were missed will still be compiled as they are needed (by default)". Version 2.0 excludes lazy artefacts from apps by default. — [PackageCompiler docs home](https://julialang.github.io/PackageCompiler.jl/stable/) (cached 0045.txt) [verified]
- **PackageCompiler apps.**
  - Apps run "on another machine where the same Julia that created the app can run".
  - Apps default to `incremental=false`; "With the example app, a non-incremental sysimage is about 70MB smaller than the default sysimage."
  - `filter_stdlibs=true` makes the image smaller and "possibly load faster", but it is not the default because of hidden standard-library dependencies.
  - "The Julia package ecosystem has rarely given much thought to relocatability."
  - No absolute app size or start-up time is given.

  — [PackageCompiler: Apps](https://julialang.github.io/PackageCompiler.jl/stable/apps.html) (cached 9005.txt) [verified]
- **PackageCompiler size estimate.** A Discourse reply puts the minimum for a trivial app at about 300 MB. This is old and anecdotal. — [Discourse](https://discourse.julialang.org/t/how-fast-ist-a-binary-file-from-packagecomplier-jl-and-what-is-its-file-size/51415) [secondary]
- **StaticCompiler.jl.**
  - It describes itself as "an experimental package to compile Julia code to standalone libraries". Windows is "Extra experimental" and WebAssembly "more experimental".
  - No GC-tracked allocations or globals.
  - Errors can be thrown only through an explicit `@override`.
  - Type-unstable code generally cannot be compiled.
  - Arrays, Strings and Dicts should be avoided in favour of StaticTools types.
  - The hello-world example is **8.4K**.
  - At fetch time the repository had 258 commits and 12 open issues, with no visible release or last-commit date.

  — [StaticCompiler.jl](https://github.com/tshort/StaticCompiler.jl) [verified]

### Inferences
- **What JuliaC trimming actually gives.** The output is genuine native code, but the bundled libjulia runtime still ships with it. StaticCompiler is the only route to a runtime-free binary, and only for a C-like subset of Julia.
- **Fit with code generation.** A code generator can emit the trimmable subset by construction: concrete types, no reflection, typed IO.
- **Likely size.** Krylov's 19 MB covers a whole library in 4 precisions. That suggests a trimmed actuarial engine of similar scope would land in the tens of MB. This is an inference, not a measurement.

### Gaps
- Whether the 1.1M hello-world figure excludes the bundled runtime libraries is not stated in the post. [unverified]
- I found no published start-up time for any JuliaC, PackageCompiler or StaticCompiler binary. [unverified]
- JuliaC release history beyond Krylov's "v0.3.10" could not be read. [unverified]
- StaticCompiler's current maintenance, supported Julia versions and use of GPUCompiler are not established. [unverified]

---

## Q3. CUDA.jl: version, binary caching, toolkits, kernel restrictions, ahead-of-time compilation and JuliaC

### Takeaway
CUDA.jl 6.4 (14 September 2026) added persistent caching of compiled GPU binaries (CUBINs), on top of the 6.3 cache of inferred code. In the developers' benchmark, the first call fell from 1.3 s (no caching) to 0.13 s (6.3) to **0.004722 s** (6.4). The benchmark used Float32, an RTX 5080, Julia 1.13 and CUDA 13.4, and 80.82% of the 4.7 ms was still compilation. The developers say this is "a major step towards supporting static compilation of CUDA.jl with JuliaC.jl, though there is still lots of work to be done".

The current CUDA.jl version is 6.6.0 (5 December 2026). Kernels must:
- return nothing;
- avoid run-time dispatch;
- use only isbits, Symbol or type constants;
- use device-accessible bits-type memory.

Recursion is not documented. No turnkey workflow exists for shipping GPU kernels without the Julia compiler.

### Cited Findings
- **CUDA.jl 6.4 post** ("NVIDIA Jetson support, and compiled code caching", September 14, 2026, Tim Besard):
  - "CUDA.jl v6.3 introduced the ability to cache inferred GPU code … With CUDA.jl v6.4 we take this further by actually caching compiled GPU code (CUBINs) as well. This relies on work in GPUCompiler.jl to make compiled code relocatable across sessions, and as such is available to any GPU back-end that opts in."
  - Benchmark: a `Blur` module with a one-dimensional blur kernel (`blur_kernel!`, Float32, `@compile_workload` via PrecompileTools). The first call in a fresh session, "on an RTX 5080 with Julia 1.13 and CUDA 13.4", took `0.004722 seconds (255 allocations: 1.052 MiB, 80.82% compilation time)`. That is "a significant improvement over the 0.13s it took on CUDA.jl v6.3, and the 1.3s it took without any caching at all".
  - "It is also a major step towards supporting static compilation of CUDA.jl with JuliaC.jl, though there is still lots of work to be done in that area."
  - Toolkits: CUDA 12 "is still the minimum for full support", with best-effort support for CUDA 10 and 11 (older Jetsons).
  - Other changes: CUDA 13.4 support, and "The compiler has been upgraded to LLVM 23."

  — [JuliaGPU: CUDA.jl 6.4](https://juliagpu.org/post/2026-09-14-cuda_6.4/) (cached 9001.txt) [verified]
- **Releases.** v6.6.0 on 05 Dec, v6.5.1 on 03 Nov, v6.5.0 on 26 Oct, v6.4.2 on 03 Oct, v6.4.1 on 30 Sep, v6.4.0 on 14 Sep, v6.3.0 on 18 Aug. — [CUDA.jl releases](https://github.com/JuliaGPU/CUDA.jl/releases) [verified]
- **Toolkit support per release.**
  - v6.6.0 makes CUDA 13.5 "the default toolkit on CUDA 13 drivers", with cuDNN 9.28.
  - v6.5.0 supports CUDA 13.4 Update 2.
  - v6.4.0 moves to CUDA 13.4 GA and restores best-effort CUDA 10.2 and 11.

  — [CUDA.jl releases](https://github.com/JuliaGPU/CUDA.jl/releases) [verified]
- **JuliaGPU blog list.**
  - "CUDA.jl 6.5 and 6.6: Kernel profiling, fused FFTs, and faster sorting" (Dec 5, 2026).
  - "AMDGPU.jl 2.8–2.12: ROCm as artifacts…" (Nov 16).
  - "oneAPI.jl 2.11" and "Metal.jl 1.11 to 1.13" (Dec 5).
  - "cuTile.jl 1.0" (Aug 19).

  — [JuliaGPU blog](https://juliagpu.org/post/) (cached 9008.txt) [verified]
- **Which release shipped the binary cache.** The 6.4 post says 6.4 caches CUBINs. [verified] Issue #56 ("Caching compiled kernels across sessions") was closed on 19 Oct 2026 via CUDA.jl PR #3200 and GPUCompiler.jl PR #878. On Julia 1.12 or later, kernels compiled in a package's precompile workload are stored in its package image. — [CUDA.jl issue #56](https://github.com/JuliaGPU/CUDA.jl/issues/56) [verified]. The issue appears among the closed issues of v6.5.0, and the v6.4.0 release page names no caching pull request. — [v6.4.0](https://github.com/JuliaGPU/CUDA.jl/releases/tag/v6.4.0), [v6.5.0](https://github.com/JuliaGPU/CUDA.jl/releases/tag/v6.5.0) [verified]
- **What 6.5.0 adds.**
  - In-session caching: kernel lookup and launch configuration.
  - Usable CUDA graphs.
  - `CUDA.@metrics` and `CUDA.@sample`, plus profiling output that is "usable by scripts and coding agents" (#3467).
  - A requirement that kernel constants be isbits, Symbols or types (#3427).
  - KernelAbstractions 0.10 support.
  - No Visual C++ redistributable needed on Windows.

  — [CUDA.jl v6.5.0](https://github.com/JuliaGPU/CUDA.jl/releases/tag/v6.5.0) [verified]
- **Installation.** "The Julia CUDA stack only requires users to have a functional NVIDIA driver." CUDA.jl downloads CUDA_Runtime_jll and CUDA_Compiler_jll artefacts. `CUDA.set_runtime_version!` pins a version, and `local_toolkit=true` uses a local toolkit and prevents downloads. Packages can be precompiled without a GPU. — [CUDA.jl docs source: installation/overview.md](https://github.com/JuliaGPU/CUDA.jl/blob/master/docs/src/installation/overview.md) [verified]
- **Kernel compilation requirements.**
  - "First, the memory must be accessible on the GPU … CuArray's data with bits type."
  - "Second, we are not allowed to have runtime dispatches. All function calls need to be determined at compile time." Functions that are not fully specialised can introduce dispatch, and the result is an `InvalidIRError` ("unsupported dynamic function invocation").
  - "Third, global constants used by a kernel must be isbits values … or Symbols and types."
  - Kernels return `nothing`, and indexing is bounds-checked unless `@inbounds`.
  - `@cuprintf` and `@cuprintln` support only limited formats and types.
  - Available features: shared memory (`CuStaticSharedArray`, `CuDynamicSharedArray`), atomics (8- and 16-bit emulated through 32-bit CAS), warp intrinsics, cooperative groups, WMMA, and device-side `malloc` (mentioned only for padding).
  - Dynamic parallelism is "useful for recursive algorithms".
  - The page does not say whether ordinary function recursion is supported.

  — [CUDA.jl: Kernel programming](https://cuda.juliagpu.org/stable/development/kernel/) (cached 9006.txt) [verified]
- **Historical recursion reports.** Users hit `KernelError: recursion is currently not supported` in the CUDAnative and early CUDA.jl era. — [Discourse 2020](https://discourse.julialang.org/t/kernelerror-recursion-is-currently-not-supported/33233) [secondary]
- **Ecosystem overview.** The JuliaGPU "State of Julia's GPU ecosystem in 2026" (August 3, 2026, Guillaume Dalle) is noted as "written by Claude Sonnet 4.6, then reviewed and edited". It calls CUDA "the most mature part of Julia's GPU stack". — [JuliaGPU 2026 ecosystem](https://juliagpu.org/post/2026-08-03-gpu_ecosystem/index.html) (cached 0520.txt) [verified]

### Inferences
- **The binary cache is not standalone deployment.** It makes first calls fast inside a Julia process that loads a precompiled package image. It still needs the Julia runtime and compiler, and 80% of the remaining 4.7 ms was compilation. It is not ahead-of-time GPU deployment.
- **The benchmark is Float32.** FP64 actuarial kernels would need their own measurement.
- **A possible hand-built route.** Emit PTX or cubin through GPUCompiler and load it from a small JuliaC or C launcher through the CUDA driver API. I found no documented, supported workflow for this.
- **Kernel subset matches the trimming subset.** Generated kernels must be isbits-only, dispatch-free and allocation-free, which is the same subset trimming favours. A code generator can guarantee that subset by construction.

### Gaps
- Minimum NVIDIA driver per CUDA.jl release is not stated. [unverified]
- Device maths (libdevice) and Float64: I could not open CUDA.jl's device maths source. Background knowledge says Base maths functions map to NVIDIA libdevice `__nv_*` functions and Float64 is fully supported at the hardware's FP64 rate. [unverified]
- Current support for ordinary recursion in kernels (self and mutual) is undocumented. [unverified; test directly]

---

## Q4. Julia non-NVIDIA backends and portability (KernelAbstractions, AMDGPU, Metal, oneAPI, OpenCL)

### Takeaway
KernelAbstractions' `@kernel` compiles one Julia kernel to CUDA, ROCm, oneAPI, Metal, OpenCL and CPU. All vendor backends released new versions in November and December 2026. CUDA remains the most mature backend, and Metal is described as having "known limitations".

### Cited Findings
- **KernelAbstractions.** It "provides a unified, minimal @kernel macro that compiles to NVIDIA CUDA, AMD ROCm, Intel oneAPI, Apple Metal, OpenCL and the CPU without any backend-specific rewrites". — [JuliaGPU 2026 ecosystem](https://juliagpu.org/post/2026-08-03-gpu_ecosystem/index.html) (cached 0520.txt) [verified]
- **OpenCL.jl.** It compiles native Julia functions to SPIR-V, and "Through PoCL, it also provides a way of running GPU kernels on the CPU". — same source [verified]
- **Metal.jl.** It is "still under active development with some known limitations". — same source [verified]
- **Portable libraries.** JACC.jl offers a Kokkos-like `parallel_for` and `parallel_reduce` across NVIDIA, AMD, Apple and Intel GPUs and CPU threads. AcceleratedKernels.jl covers sorting, reductions and similar operations across CPU, CUDA, ROCm, oneAPI and Metal. — same source [verified]
- **Recent backend releases.** AMDGPU.jl 2.8–2.12 ("ROCm as artifacts", 16 Nov 2026), oneAPI.jl 2.11 and Metal.jl 1.11–1.13 (5 Dec 2026). — [JuliaGPU blog](https://juliagpu.org/post/) (cached 9008.txt) [verified, titles only]
- **KernelAbstractions in CUDA.jl.** CUDA.jl 6.5.0 supports KernelAbstractions 0.10. — [v6.5.0](https://github.com/JuliaGPU/CUDA.jl/releases/tag/v6.5.0) [verified]
- **How the project positions it.** KernelAbstractions is "fairly low-level, but … a good 'lowest common denominator' implementation, with backend-specific kernels reserved for cases where performance or vendor features justify them". — [This Month in Julia World](https://julialang.org/blog/2026/05/this-month-in-julia-world/index.html) (cached 0522.txt) [verified]
- **oneAPI on Windows.** A oneAPI.jl README calls Windows experimental and verified only with Intel's Linux Compute Runtime. It may be out of date. — [oneAPI.jl fork README](https://github.com/tam724/oneAPI.jl) [secondary]

### Inferences
- One compiler stack (GPUCompiler and LLVM) serves every vendor. A single generated Julia kernel can therefore target NVIDIA, AMD, Intel, Apple and CPU without separate vendor toolchains. That is a structural advantage over C++.

### Gaps
- No FP64 benchmark of AMDGPU against CUDA.jl was found. Supported ROCm versions and GPUs were not read. [unverified]

---

## Q5. Julia interactive tooling, reproducibility, insurance adoption, weaknesses and licence

### Takeaway
Julia's interactive tooling is strong, and 1.12 removed a major restart cause by making struct redefinition possible. Project.toml and Manifest.toml give exact environments, and workspaces arrived in 1.12.

Insurance evidence is mostly from consulting and vendor sources: Milliman (2024 and 2026), JuliaHub and the SOA. There is also an older NVIDIA blog on an actuarial domain-specific language (Actulus). I found no named large insurer publicly documented as running Julia in production.

The main practitioner criticism is correctness and composability of generic code, together with latency.

### Cited Findings
- **Redefinition and Pkg.** Struct and constant redefinition arrived in 1.12, with Revise work in progress. Pkg workspaces also arrived in 1.12. — [Julia 1.12 highlights](https://julialang.org/blog/2025/10/julia-1.12-highlights/) [verified]. 1.13 adds `Base.active_manifest()`. — [1.13 NEWS](https://raw.githubusercontent.com/JuliaLang/julia/v1.13.0/NEWS.md) [verified]
- **Milliman white paper (3 March 2026).** It argues that (re)insurers and pension funds should consider Julia for reserving and ALM models. It credits Julia's package management and environment isolation with supporting "strong model governance and reproducibility". The authors are a consultancy that also markets Milliman Mind in the same paper. — [Milliman](https://www.milliman.com/en/insight/actuarial-use-cases-model-governance-julia) (local copy inputs/milliman_julia_whitepaper_2026-03.txt) [verified]
- **Memory-safety positioning.** The Milliman paper cites a JuliaHub blog post on "US national security standards and Julia's memory-safe capabilities". This is vendor positioning, not an official classification. — local copy, reference list [verified that the citation exists; JuliaHub post not read]
- **Earlier actuarial DSL on GPUs.** An NVIDIA blog describes the Actulus Modeling Language (AML), which generates reserve and cash-flow kernels from declarative product descriptions. Its GPU implementation (Alea GPU and F#, Tesla K40) reached a "30-65x speedup over single-threaded CPU code". The blog dates from the Solvency II start (2016 era) and is a design precedent, not a current product. — [NVIDIA: GPUs and DSLs for Life Insurance Modeling](https://developer.nvidia.com/blog/gpus-dsls-life-insurance-modeling/) (cached 0027.txt) [verified]
- **Correctness criticism.** Vishnevsky (2022) describes correctness and composability bugs, for example OffsetArrays combined with `@inbounds`. — [Discourse discussion](https://discourse.julialang.org/t/discussion-on-why-i-no-longer-recommend-julia-by-yuri-vishnevsky/81151) [secondary]
- **Vendor and advocacy material.** JuliaHub's "Julia for Actuaries" and the SOA's "Julia for Actuaries" are advocacy pieces. The SOA article cites an unspecified Solvency II workload "about 1000x faster". — [JuliaHub](https://juliahub.com/blog/julia-for-actuaries), [SOA](https://www.soa.org/digital-publishing-platform/emerging-topics/julia-for-actuaries/) [secondary]

### Inferences
- **Agent-friendly tooling.** CUDA.jl 6.5's agent-readable profiling output and trimming's compile-time error locations shorten feedback loops for AI coding agents.
- **Containing the correctness risk.** Julia's correctness risk sits mainly in generic composition, not in unsafe memory. Generated code that is concrete, 1-based and verified avoids most of it.

### Gaps
- Licences: Julia (MIT) and CUDA.jl and JuliaGPU packages (MIT) are background knowledge only. CUDA.jl's downloaded NVIDIA binaries fall under NVIDIA's EULA (see Q6). [unverified for Julia and CUDA.jl]
- JuliaHub's commercial offerings were not researched. [unverified]
- I found no regulator or auditor acceptance statement specific to Julia. [unverified]
- Current versions of Revise, Pluto and the debugger were not checked. [unverified]

---

## Q6. CUDA Toolkit status, driver versioning, NVRTC, nvJitLink, redistribution, AOT and WSL2

### Takeaway
The current toolkit is **CUDA 13.5**, announced on 4 November 2026; the documentation set is now at 13.5 Update 1. Its driver branch is R620.

What "CUDA 13.x" on a driver means: each 13.x minor release has its own driver branch, from R580 (13.0) to R620 (13.5). Under minor-version compatibility, any 13.x application runs on a driver ≥ 580, but features new in 13.5 need R620.

Other key points:
- CUDA 13.0 removed offline compilation for compute capability below 7.5.
- NVRTC (CUDA C++ source to PTX, cubin or LTO-IR at run time) needs no other toolkit files and no GPU.
- Since 13.3, NVRTC bundles the CUDA headers inside nvrtc-builtins.
- The EULA's Attachment A lets you redistribute cudart (including static), NVRTC and nvrtc-builtins, libnvvm, nvJitLink and libdevice, among others. Each must be incorporated in your application, and some conditions apply.

### Cited Findings
- **CUDA 13.5 announcement.** NVIDIA blog "NVIDIA CUDA 13.5 Brings NVIDIA Vera Rubin GA Support", Nov 04, 2026, by Jonathan Bentz:
  - Vera Rubin support reaches general availability (GA).
  - Windows on Arm extends to DGX Station.
  - MPS v3; CUDA Tile multi-GPU communication.
  - CCCL 3.5 with "reproducible floating-point scans".
  - cuBLAS Ozaki-II emulation extended to FP64 symmetric rank-k updates.
  - TCC driver mode is not supported on Rubin and later GPUs.

  — [NVIDIA blog](https://developer.nvidia.com/blog/nvidia-cuda-13-5-brings-nvidia-vera-rubin-ga-support/) (cached 0527.txt) [verified]
- **Release notes (13.5 Update 1).**
  - Driver branch per toolkit: 13.5 → R620, 13.4 → R615, 13.3 → R610, 13.2 → R595, 13.1 → R590, 13.0 → R580.
  - "Existing CUDA 13.x applications run on drivers >=580 under CUDA minor version compatibility. CUDA 13.5 new features and newly enabled platforms require an R620 or later driver."
  - Minor-version compatibility ranges: 13.x ≥ 580; 12.x ≥ 525 and < 580; 11.x ≥ 450 and < 525.
  - "The NVIDIA driver is no longer bundled with the CUDA Toolkit – on Windows starting with CUDA 13.1, and on Linux starting with CUDA 13.4."
  - The compiler supports PTX ISA 9.5.
  - Deprecated or dropped features: "None".
  - No release date is printed.

  — [CUDA Toolkit release notes](https://docs.nvidia.com/cuda/cuda-toolkit-release-notes/index.html) (cached 9004.txt) [verified]
- **Compatibility guide.** "From CUDA 11 onwards, applications compiled with a CUDA Toolkit release from within a CUDA major release family can run, with limited feature-set, on systems having at least the minimum required driver version." CUDA 13.x needs ≥ 580. — [CUDA Compatibility: minor version](https://docs.nvidia.com/deploy/cuda-compatibility/latest/minor-version-compatibility.html) (cached 0531.txt) [verified]
- **Architecture support.** CUDA 13.0 removed offline compilation for GPUs below compute capability 7.5 (Maxwell, Pascal, Volta). "The NVIDIA driver branch 580 … is an LTS branch that will support pre-CC 7.5 GPUs through mid-year 2028." Applications built with 12.9 or earlier keep running. — [NVIDIA: Navigating GPU architecture support](https://developer.nvidia.com/blog/navigating-gpu-architecture-support-a-guide-for-nvidia-cuda-developers) (cached 0532.txt) [verified]
- **NVRTC 13.5 documentation.**
  - What it is: "NVRTC is a runtime compilation library for CUDA C++." The PTX, cubin or cuda_tile IR it produces is loaded with `cuModuleLoadData` or `cuModuleLoadDataEx`, and can be linked with nvJitLink.
  - Platforms: Linux x86_64, Linux aarch64 and Windows x86_64.
  - Dependencies: "NVRTC does not depend on any other libraries or headers from the CUDA toolkit, and can be run on a system without a GPU."
  - Outputs: PTX, cubin (only for a real architecture), and LTO-IR (with `-dlto`).
  - C++ dialect: C++17 by default, with `-std` up to C++23.
  - Builtins: each NVRTC library works only with the NVRTC-builtins library from the same toolkit.
  - Cache: from 12.9, NVRTC uses a cache implemented in the driver library.
  - Threads: concurrent calls are safe except on the same `nvrtcProgram`.
  - Bundled headers (13.3 and later): NVRTC "bundles a set of CUDA C++ headers within the libnvrtc-builtins library", including `cooperative_groups.h`. They are extracted with `nvrtcInstallBundledHeaders()`.
  - Static library: the NVRTC static library also needs the builtins and PTX-compiler static libraries.

  — [NVRTC docs](https://docs.nvidia.com/cuda/nvrtc/index.html) (cached 9002.txt) [verified]
- **EULA, Attachment A** ("Last updated: January 26, 2026"). It lists files that "may be distributed with applications developed by you":
  - CUDA Runtime (`libcudart.so`, `libcudart_static.a`, `libcudadevrt.a`; the Windows equivalents);
  - cuFFT, cuBLAS and cuBLASLt, cuSPARSE, cuSOLVER, cuRAND, NPP and nvJPEG;
  - NVRTC (`nvrtc.h`; `libnvrtc.so`, `libnvrtc-builtins.so`, `libnvrtc_static.a`, `libnvrtc-builtins_static.a`; Windows DLLs);
  - libnvvm;
  - nvJitLink (`libnvJitLink.so`, `libnvJitLink_static.a`; Windows DLL and lib);
  - `libdevice.10.bc`;
  - floating-point type headers;
  - "CUDA Headers for Runtime Compilation" (`cuda_runtime_api.h`, `cuda.h`, `cuComplex.h`, `vector_types.h`, `cuda/std/…` and others);
  - CUPTI and NVTX;
  - driver libraries (`libcuda.so`, `libnvidia-ptxjitcompiler.so`, `libnvptxcompiler_static.a`).

  — [CUDA EULA](https://docs.nvidia.com/cuda/eula/index.html) (cached 9003.txt) [verified]
- **EULA conditions.**
  - Distributable files may be shipped only "as incorporated in object code format into a software application", and "shall only be accessed by your application".
  - Your application's terms must be consistent with the EULA.
  - No stand-alone redistribution of the SDK.
  - "You may not reverse engineer … the output generated using SDK elements for the purpose of translating such output artifacts to target a non-NVIDIA platform."
  - The SDK is not certified for "Critical Applications".

  — [CUDA EULA](https://docs.nvidia.com/cuda/eula/index.html) (cached 9003.txt) [verified]
- **Fat binaries and JIT.**
  - nvcc compiles in two stages (source → PTX → binary).
  - "If binary code is not found but PTX is available, then the driver compiles the PTX code", which can delay "CUDA context creation".
  - The fix is to embed binaries for the target architectures and use the JIT cache (`CUDA_CACHE_MAXSIZE`, `CUDA_CACHE_PATH`).

  — [NVIDIA: Understand fat binaries and JIT caching](https://developer.nvidia.com/blog/parallelforall/cuda-pro-tip-understand-fat-binaries-jit-caching/) (cached 0539.txt) [verified]. nvFatbin builds fatbins at run time from cubin, PTX or LTO-IR. — [nvFatbin docs](https://docs.nvidia.com/cuda/archive/13.4.1/nvfatbin/index.html) (cached 0540.txt, not read in detail) [secondary]
- **WSL2 (guide v13.5).**
  - Requirements: WSL 2 or later; "CUDA Toolkit 13.x supports Turing and later GPU architectures"; Windows 11, or Windows 10 21H2 or later.
  - Limitations:
    - full managed (unified) memory is unavailable;
    - "Concurrent CPU/GPU access is not supported";
    - pinned memory is limited;
    - Docker supports only `--gpus all`;
    - NVML is partial (no GPU utilisation or process queries; no ECC, compute or persistence modes).
  - The WSL-Ubuntu repository is deprecated from 13.4.

  — [CUDA on WSL User Guide](https://docs.nvidia.com/cuda/wsl-user-guide/index.html) (cached 0541.txt) [verified]
- **NVRTC pip wheel sizes.** `nvidia-cuda-nvrtc` 13.2.51 is about 47.0 MB (manylinux x86_64), 44.8 MB (aarch64) and 40.8 MB (Windows), licensed "NVIDIA Proprietary Software". — [PyPI nvidia-cuda-nvrtc](https://pypi.org/project/nvidia-cuda-nvrtc/) [secondary]

### Inferences
- **Minimum footprint for AOT kernels.** A C++ host linked to `libcudart_static.a`, with an embedded fatbin of cubins for the target architectures plus PTX, needs only the driver (`libcuda`) on a clean machine. Both static cudart and libcuda appear in the EULA's redistributable list. The artefact is then host code plus cubins, from KB to a few MB. This is the established route; I took no size measurement.
- **Run-time generated kernels (formula changes without a rebuild).** Ship NVRTC plus builtins, about 47 MB as a wheel. Since 13.3 the CUDA headers are bundled inside builtins, which removes the earlier worry about which headers may be shipped. Add nvJitLink if LTO linking is needed. All of these are redistributable inside your application.
- **The EULA's non-NVIDIA clause.** It forbids reverse-engineering NVIDIA tool output to retarget non-NVIDIA hardware. Portable kernels should therefore be generated from the platform's own IR or source, not translated from PTX or cubin.
- **WSL2 for development.** Workable, but designs that depend on unified memory or concurrent CPU/GPU access would fail on WSL2.

### Gaps
- The CUDA 13.5 Update 1 release date is not printed. GA is taken from the 4 Nov 2026 blog. [verified for blog date only]
- nvcc's 13.5 host compiler support matrix (supported GCC and Clang versions) was not read. [unverified]
- Wheel sizes for `nvidia-nvvm` and `nvidia-cuda-nvcc` 13.x are not known. [unverified]

---

## Q7. C/C++ compilers, flags and vectorised maths

### Takeaway
GCC 16.1 was released on 30 April 2026 and GCC 16.2 on 7 August 2026. GCC 16 defaults to `-std=gnu++20`, implements C++26 reflection, contracts and erroneous behaviour, and adds experimental `std::simd` in libstdc++. LLVM/Clang 23.1.0 came out in July 2026 (secondary sources only). For vectorised pow, exp and log within 1 ulp, SLEEF's `_u10` functions are the documented option; libmvec is reported at 4 ulp.

### Cited Findings
- **GCC release dates.** GCC 13.5 on September 11, 2026; GCC 16.2 on August 7, 2026; GCC 14.4 on June 26, 2026; GCC 15.3 on June 12, 2026; GCC 16.1 on April 30, 2026. — [GCC Releases](https://gcc.gnu.org/releases.html) (cached 0542.txt) [verified]
- **GCC 16 changes.**
  - "C++20 by default: GCC 16 changes the default language version … from -std=gnu++17 to -std=gnu++20" (modules still need `-fmodules`).
  - C++26 features: P2996R13 Reflection (`-std=c++26 -freflection`), P2900R14 Contracts, P2795R5 Erroneous behaviour, P1306R5 expansion statements.
  - libstdc++: "Improved experimental support for C++26, including: std::simd, std::inplace_vector …".
  - Vectoriser: support for uncounted loops and better handling of early-break loops.
  - OpenMP 5.x and 6.0 additions, and AMD GPU (AMDGCN) and NVPTX offload changes.

  — [GCC 16 changes](https://gcc.gnu.org/gcc-16/changes.html) (cached 9007.txt) [verified]
- **LLVM releases.** LLVM 22.1.0 came out on 24 Feb 2026. — [Phoronix](https://www.phoronix.com/news/LLVM-Clang-22.1-Released) [secondary]. LLVM 23.1.0 is dated 25 July 2026, with point releases to 23.1.4 (20 Oct) or 23.1.6 (17 Nov); the two sources conflict. — [LLVM releases](https://releases.llvm.org/) [secondary]. CUDA.jl 6.4 says "The compiler has been upgraded to LLVM 23", which is consistent with this. — [CUDA.jl 6.4 post](https://juliagpu.org/post/2026-09-14-cuda_6.4/) (cached 9001.txt) [verified]
- **SLEEF and libmvec accuracy.** SLEEF provides 1.0-ulp (`_u10`) and 3.5-ulp (`_u35`) variants and a libmvec-compatible ABI. The SLEEF paper says libmvec has a 4-ulp bound. — [SLEEF paper](https://arxiv.org/pdf/2001.09258) [secondary]
- **Floating-point behaviour on NVIDIA GPUs.** GPUs implement IEEE 754 double precision with FMA. Contracting into FMA, or not, legitimately changes results between CPU and GPU. Flags such as `-ftz`, `-prec-div` and `-prec-sqrt` control single-precision behaviour. — [NVIDIA Floating Point and IEEE 754 (12.9)](https://docs.nvidia.com/cuda/archive/12.9.2/floating-point/index.html) (cached 0493.txt) [verified]

### Inferences
- **Flags for reproducibility.** Avoid `-ffast-math`; use `-fno-math-errno`. Control FMA contraction explicitly on both sides (`-ffp-contract=off` or deliberate `fma`, and nvcc `--fmad`) so CPU and GPU results agree to a defined tolerance. The nvcc `--fmad` default was not confirmed in the pages read. [unverified]
- **libmvec fails a 1-ulp gate.** At 4 ulp, libmvec would not meet a "within 1 ulp" gate for vectorised pow, exp and log. Use SLEEF u10 or a correctly rounded library, and measure.

### Gaps
- Release notes for Clang 23 were not read. [unverified]
- Intel SVML accuracy and licence were not checked. [unverified]
- glibc's own libmvec ULP table was not read. [unverified]

---

## Q8. C++ portability layers: Kokkos, SYCL (AdaptiveCpp, DPC++), HIP, OpenMP offload and stdpar

### Takeaway
Kokkos (currently 5.1.0, needs C++20) is the most mature way to map one C++ kernel to CUDA, HIP, SYCL and CPU (OpenMP or threads), but each backend needs its own vendor compiler build. AdaptiveCpp's generic single-pass JIT targets all GPU vendors and the host CPU from one compile. NVIDIA's nvc++ standard parallelism (`-stdpar=gpu`, C++26 `std::execution`) runs on NVIDIA only. GCC 16 continues OpenMP offload work for AMD and NVIDIA.

### Cited Findings
- **NVIDIA HPC SDK 26.11** (Nov 17, 2026). It supports CUDA 13.x and 12.x, and its packages include CUDA 13.4U1 and 12.9U1. — [HPC SDK 26.11 release notes](https://docs.nvidia.com/hpc-sdk/archive/26.11/pdf/hpc-sdk2611rn.pdf) (cached 0557.txt) [verified]
- **NVIDIA HPC SDK 26.3.** It adds `-std=c++26` and "an implementation of C++26 std::execution". "To execute any std::execution or stdexec code on a GPU, you must include the -stdpar=gpu flag." The API is "not fully guaranteed" while C++26 is not final. — [HPC SDK 26.3 release notes](https://docs.nvidia.com/hpc-sdk/archive/26.3/release-notes/index.html) (cached 0556.txt) [verified]
- **GCC 16 OpenMP.** OpenMP 5.x and 6.0 features and AMD and NVPTX offloading changes. — [GCC 16 changes](https://gcc.gnu.org/gcc-16/changes.html) (cached 9007.txt) [verified]
- **Kokkos.** Version 5.1.0 is current on GitHub (Debian ships 5.0.2). It needs C++20 and has CUDA, HIP, SYCL, HPX, OpenMP and threads backends. — [Kokkos GitHub](https://github.com/kokkos/kokkos/) [secondary]
- **SYCL implementations.** Kokkos' SYCL backend uses DPC++. — [OSTI 3016989](https://www.osti.gov/biblio/3016989) [secondary]. AdaptiveCpp 25.10 adds stdpar multi-device scheduling, and its generic JIT also targets the host CPU, with an on-disk kernel cache. — [AdaptiveCpp releases](https://api.github.com/repos/AdaptiveCpp/AdaptiveCpp/releases), [compilation flows](https://github.com/AdaptiveCpp/AdaptiveCpp/blob/develop/doc/compilation.md) [secondary]

### Inferences
- **Cost of C++ portability.** In C++, "one generated kernel on NVIDIA, AMD, Intel and CPU SIMD" means one source compiled by several vendor toolchains (nvcc or clang-CUDA, hipcc, icpx). That multiplies CI and deployment artefacts. Only AdaptiveCpp approaches Julia's single-compiler model, and it is a small, academically led project.

### Gaps
- Release dates and notes for Kokkos 5.x were not read. [unverified]
- I found no FP64 actuarial-style benchmark across Kokkos backends. [unverified]

---

## Q9. Interactive C++, build reproducibility, memory safety and bindings

### Takeaway
Interactive C++ now centres on clang-repl, CppInterOp and xeus-cpp. cppyy is in transition: its upstream has been frozen since June 2026 and development is moving to "cppjit".

C++26 brings reflection, contracts and erroneous behaviour; GCC 16 implements them, which makes those parts verified. Safety Profiles are not confirmed for C++26.

For Python embedding, nanobind or a plain C ABI are the realistic options.

### Cited Findings
- **C++26 features in GCC 16.** P2795R5 "Erroneous behaviour" and P2900R14 "Contracts" are implemented in GCC 16. — [GCC 16 changes](https://gcc.gnu.org/gcc-16/changes.html) (cached 9007.txt) [verified]
- **Interactive C++ tools.** xeus-cpp is a Jupyter kernel built on clang-repl; a FOSDEM 2026 talk covers debugging JIT-compiled code with LLDB-DAP. — [FOSDEM 2026](https://fosdem.org/2026/schedule/event/building_interactive_cc_workflows_in_jupyter_through_clang-repl) [secondary]. CppInterOp was presented at EuroLLVM 2026. — [slides](https://www.llvm.org/devmtg/2026-04/slides/technical_talk/technical_talk_jomy.pdf) [secondary]
- **cppyy transition.** According to a CERN slide deck dated 4 Aug 2026, the compiler-research forks of cppyy are archived, development moves to compiler-research/cppjit, and upstream wlav/cppyy has been frozen since June 2026. — [CERN Indico](https://indico.cern.ch/event/1687111/contributions/7217071/attachments/3324299/5952774/CppJIT%20transition%20plan.pdf) [secondary]
- **Safety standardisation.** At Hagenberg (February 2025), SG23 polled 19 for Profiles, 9 for Safe C++ and 11 for both. Safe C++ was not pursued. 2026 papers include P3970R0 (timeline) and P4415R0 (implementation status), and there is no confirmation that Profiles are in C++26. — [P3081R2](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2025/p3081r2.pdf), [WG21 2026 papers](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2026/) [secondary]
- **nanobind.** It has supported free-threaded Python since 2.2.0 and claims about 10x lower overhead than pybind11 (its own claim). — [nanobind docs](https://nanobind.readthedocs.io/en/latest/free_threaded.html) [secondary]

### Inferences
- **Memory safety for generated C/C++.** Rely on a generator-controlled subset:
  - arenas instead of `new` and `delete`;
  - bounds-checked accessors in debug builds;
  - CI under ASan, UBSan and compute-sanitizer;
  - optionally, compiling with C++26 erroneous-behaviour semantics.

  Language-level Profiles are not available for this.
- **Bridge choice.** Prefer nanobind or a C ABI over cppyy for the production bridge, given cppyy's transition.

### Gaps
- CMake presets, Conan 2, vcpkg and Nix were not researched in this session. [unverified]
- The final C++26 ballot outcome is not confirmed. [unverified]

---

## Q10. Handover claim verification (A §7 Julia and C++; B §§6, 7, 12, 18, 19)

### Takeaway
After checking the primary pages, nearly all Julia, CUDA.jl and CUDA claims are confirmed, including the 6.4 timings (1.3 s, 0.13 s, 4.7 ms) and the JuliaC caveat. Four corrections:
1. CUDA.jl's current version is 6.6.0, not 6.4.
2. Trimming is still not stable.
3. The 6.4 benchmark is a Float32 blur kernel in which 80.82% of the 4.7 ms was still compilation.
4. cppyy is no longer a stable interactive route.

### Cited Findings (verdicts)
- **B §6, Julia language characteristics:** **confirmed**. The 1.12 and 1.13 threading and GC changes improve them further. — [1.12](https://julialang.org/blog/2025/10/julia-1.12-highlights/), [1.13](https://julialang.org/blog/2026/09/julia-1.13-highlights/) [verified]. The `@cell` macro is correctly labelled as a proposal.
- **B §7.1, PackageCompiler ("hundreds of MB", run-time initialisation, run-time compilation possible):** **confirmed**. The docs say missed methods "will still be compiled as they are needed (by default)", the bundle includes "Julia itself", and a non-incremental image is "about 70MB smaller". No absolute size is published; the forum estimate is about 300 MB. — [PackageCompiler](https://julialang.github.io/PackageCompiler.jl/stable/), [Apps](https://julialang.github.io/PackageCompiler.jl/stable/apps.html) [verified]; forum [secondary]
- **B §7.2, "1.12 introduced experimental code trimming":** **confirmed** [verified].
- **B §7.2, "1.13 expanded its capabilities and reliability":** **confirmed** [verified]. **Add:** trimming remains non-guaranteed across minor versions and needs opt-in Base variants. — [devdocs](https://docs.julialang.org/en/v1.13/devdocs/sysimg/) [verified]
- **B §7.2, JuliaC features (executables, shared libraries, bundles, unreachable-code removal, metadata and IR removal):** **confirmed**. — [JuliaC](https://github.com/JuliaLang/JuliaC.jl), [devdocs](https://docs.julialang.org/en/v1.13/devdocs/sysimg/) [verified]
- **B §7.2, static resolvability required; dynamic dispatch and run-time codegen block compilation:** **confirmed**. **Add:** reflection and non-constant `stdout` also block it. [verified]
- **B §7.2, about 1.1 MB hello world "excluding accompanying runtime libraries":** 1.1M is **confirmed** [verified]. The exclusion qualifier is **not verifiable** from the post [unverified].
- **B §7.2, Krylov 269 MB to 19 MB, Julia 1.13, Linux x86-64, including runtime:** **confirmed** (Julia ≥ 1.13, JuliaC ≥ 0.3.10, all solvers in 4 precisions, runtime embedded). [verified]
- **B §7.2, the 1.13 sysimg devdocs URL:** **exists**, generated with Julia 1.13.5 on 10 Dec 2026. [verified]
- **B §7.3, StaticCompiler restrictions and 8.4 KB hello world; Windows experimental:** **confirmed** [verified]. "Uses GPUCompiler.jl and LLVM" and current maintenance status are **not verifiable** [unverified].
- **B §7.4, JuliaC binaries load the runtime libraries while StaticCompiler can eliminate them:** **confirmed** by Krylov's `lib/julia/` and the StaticCompiler README. [verified]
- **B §12, "Interactive tools include Cling, cppyy and Jupyter C++ kernels":** **corrected**. xeus-cpp is now based on clang-repl, and cppyy's upstream is frozen, with forks moving to cppjit. [secondary]
- **B §12, C++ advantages (native performance, SIMD, compact executables, CUDA, HIP, SYCL) and UB risks:** **confirmed in general**. GCC 16 adds C++26 contracts and erroneous behaviour; Profiles are not standardised. [verified for GCC 16; secondary for Profiles]
- **B §18, "CUDA C++ supports recursion in device functions, global kernel entry functions have restrictions":** **confirmed**. The current Programming Guide (§5.3.10.5.1) says "__global__, __tile_global__ and __tile__ functions do not support recursion, while __device__ and __host__ __device__ functions do not have such restriction." The handover's reference URL is the correct page. — [CUDA Programming Guide: C++ language support](https://docs.nvidia.com/cuda/cuda-programming-guide/05-appendices/cpp-language-support.html) (cached 0235.txt) [verified]
- **B §18, Numba CUDA supports self-recursion but not mutual recursion:** **confirmed**. — [Numba CUDA docs](https://numba.readthedocs.io/en/stable/cuda/cudapysupported.html) [secondary]
- **B §18, "CUDA.jl needs experimental verification for mutually recursive models":** **agreed**. The current kernel docs say nothing about ordinary recursion; older reports show "recursion not supported" errors. — [CUDA.jl kernel docs](https://cuda.juliagpu.org/stable/development/kernel/) (cached 9006.txt) [verified that it is undocumented]
- **B §18, memory example:** 100 × 360 × 9 B = 324,000 B ≈ 324 KB, and × 100,000 = 32.4 GB. **Confirmed arithmetically.**
- **B §19, "CUDA.jl 6.4, released September 14, 2026":** **confirmed** [verified]. It is **no longer current**: CUDA.jl 6.6.0 was released on 5 Dec 2026. [verified]
- **B §19, "introduced persistent caching of compiled GPU binaries":** **confirmed**. The post says 6.4 caches CUBINs, relocatable across sessions, built on 6.3's cache of inferred code. [verified]. Bookkeeping caveat: issue #56 closed on 19 Oct and is listed under v6.5.0, but the maintainer's post attributes the feature to 6.4.
- **B §19, benchmark (Julia 1.13, CUDA 13.4, RTX 5080; about 1.3 s, about 130 ms, about 4.7 ms):** **confirmed exactly**: 0.004722 s, 0.13 s and 1.3 s. [verified]. "First call … in a fresh Julia session" is **confirmed**. "Some compilation remained" is **confirmed** as "80.82% compilation time" of the 4.7 ms. **Corrections:**
  - The workload is a Float32 one-dimensional blur kernel compiled in a PrecompileTools workload. It is a toy kernel, not FP64.
  - The handover's "image-processing function" is a fair description.
- **B §19, "static CUDA.jl compilation through JuliaC requires further work":** **confirmed verbatim** ("there is still lots of work to be done in that area"). [verified]
- **B §19, "do not equate binary caching with standalone AOT GPU deployment":** **confirmed**. The cache lives in package images loaded by a Julia process. [verified via issue #56 and the post]
- **A §7, JuliaC executables, shared libraries and trimming on 1.12+:** **confirmed** [verified].
- **A §7, "dynamic dispatch and ordinary CPU packages are not automatically GPU-compatible":** **confirmed** (no run-time dispatch; isbits constants; `InvalidIRError`). [verified]
- **A §7, "standard CPU library calls generally cannot run in device kernels" (C++):** **consistent**. Kernel code is restricted to device-annotated functions. [verified in principle via the Programming Guide's execution-space rules; no explicit quote extracted]

### Inferences
- The handovers are accurate on facts but dated on versions. The 6.4 benchmark is weaker evidence than it looks for actuarial work: it is a single Float32 toy kernel, measured inside a Julia session.

### Gaps
- **Still unverified after the local copies:**
  - LLVM 23 point-release dates;
  - Kokkos and AdaptiveCpp versions;
  - cppyy/cppjit status;
  - C++26 Profiles and final ballot;
  - nanobind and pybind11 versions;
  - SLEEF, libmvec and SVML accuracy;
  - NVIDIA pip wheel sizes and licence metadata;
  - nvcc host-compiler matrix and `--fmad` default;
  - CUDA.jl minimum driver and libdevice/Float64 mapping;
  - CUDA.jl kernel recursion;
  - StaticCompiler maintenance;
  - whether the 1.1 MB hello world excludes runtime libraries;
  - Julia and CUDA.jl licence texts;
  - JuliaHub offerings;
  - CMake presets, Conan, vcpkg and Nix.
