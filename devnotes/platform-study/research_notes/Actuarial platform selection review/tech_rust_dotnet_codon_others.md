# Technical status (as of 11 December 2026) of Rust, .NET/C#, Codon, Mojo, JAX and Numba CUDA for an actuarial CPU/GPU calculation platform, with verification of handover claims

Method and conventions. Primary sources were opened directly: GitHub raw files, project docs, release pages, PyPI JSON, crates.io API, NuGet API and the .NET release metadata JSON. Tags used below:
- **[V]**: verified in the primary source.
- **[S]**: secondary source only, such as a search-engine summary or a news site.
- **[U]**: unverified.

Nothing was built or run. All sizes and speeds quoted are *published* figures, not reproduced results. GitHub release pages show day and month but no year; where a year is given it comes from PyPI, crates.io or NuGet timestamps, or from release ordering.

---

## Q1. Rust GPU routes: NVIDIA CUDA Rust, Rust-CUDA, the nvptx64 target, cudarc, CubeCL, wgpu and std::simd

### Takeaway
NVIDIA's CUDA Rust (github.com/NVIDIA/cuda-rust) is real and Apache-2.0 licensed. It was announced on 8 September 2026 and has two tracks:
- **cuda-oxide** (SIMT, AOT to PTX). The docs now pin stable Rust 1.99.1 with rustc-dev components; the September blog said a pinned nightly.
- **cutile-rs** (Tile model, JIT, stable Rust 1.89+).

NVIDIA calls both an "early-stage research project. Expect bugs, incomplete features, and API breakage". No GitHub release has been tagged, although crates are on crates.io at 0.5.1.

The most mature *stable-toolchain* routes for production remain:
- a Rust host (cudarc or the cuda-core crate) with CUDA C++ kernels compiled by nvcc or NVRTC;
- CubeCL's JIT `#[cube]` kernels.

The rustc `nvptx64-nvidia-cuda` target is Tier 2 but still needs nightly (`-Zbuild-std`). The community Rust-CUDA project is active again but needs nightly and LLVM 7 (with a new LLVM 21 option), and it has not published crates since 2022.

### Cited Findings
**NVIDIA CUDA Rust (handover A: "2026 announcement at github.com/NVIDIA/cuda-rust")**
- The repo exists. It describes itself as "NVIDIA's CUDA platform for Rust", with host runtime crates `cuda-bindings`, `cuda-core` (+`cuda-core-derive`), `cuda-async` and `cuda-repr`, and two kernel models, cuda-oxide (SIMT) and cutile-rs (Tile). It is Apache-2.0: "Every published crate declares license = Apache-2.0". [V] — [NVIDIA/cuda-rust README](https://raw.githubusercontent.com/NVIDIA/cuda-rust/main/README.md)
- Status, quoted from the README: "CUDA Rust is an early-stage research project. Expect bugs, incomplete features, and API breakage." [V] — [README](https://raw.githubusercontent.com/NVIDIA/cuda-rust/main/README.md)
- No GitHub releases or tags are shown on the repo page [V, page view] — [GitHub repo page](https://github.com/NVIDIA/cuda-rust). crates.io has `cutile` 0.5.1 and `cuda-core` 0.5.1, both published 2026-12-08, and `cuda-bindings` 0.5.1, first published 2026-03-13. [V] — [crates.io API cutile](https://crates.io/api/v1/crates/cutile), [cuda-core](https://crates.io/api/v1/crates/cuda-core), [cuda-bindings](https://crates.io/api/v1/crates/cuda-bindings)
- The announcement is the NVIDIA Technical Blog post "Introducing CUDA Rust: Two Tracks for Writing GPU Kernels", dated **Sep 08, 2026**, by Sri Koundinyan, Melih Elibol and Jonathan Bentz. It says "In September 2026, NVIDIA announced it is leaning into native GPU programming in Rust ... NVIDIA will be growing and maturing CUDA Rust into 2027 and beyond", and that NVIDIA "plan[s] to support inter-language interop" with CUDA C++ and CUDA Python. [V] — [NVIDIA blog](https://developer.nvidia.com/blog/introducing-cuda-rust-two-tracks-for-writing-gpu-kernels/)
- The NVIDIA product page says "Two experimental projects are public today." [V] — [developer.nvidia.com/cuda/rust](https://developer.nvidia.com/cuda/rust)
- An earlier standalone cuda-oxide release under NVlabs was reported in May 2026. [S] — [MarkTechPost 2026-05-09](https://www.marktechpost.com/2026/05/09/nvidia-ai-just-released-cuda-oxide-an-experimental-rust-to-cuda-compiler-backend-that-compiles-simt-gpu-kernels-directly-to-ptx/); repo [NVlabs/cuda-oxide](https://github.com/NVlabs/cuda-oxide) [U, not opened]

**cuda-oxide (SIMT)**
- Pipeline: a custom rustc codegen backend routes `#[kernel]` functions through MIR, then the community **Pliron** IR, then LLVM IR, then PTX. "cuda-oxide remains in early alpha". [V] — [NVIDIA blog](https://developer.nvidia.com/blog/introducing-cuda-rust-two-tracks-for-writing-gpu-kernels/)
- **Toolchain conflict between sources.**
  - The blog (Sep 2026) says "a GPU with compute capability 8.0 or later, a CUDA toolkit (12.x or newer), clang ... and the pinned nightly toolchain", with an install command using `cargo +nightly-2026-04-03`. [V] — [NVIDIA blog](https://developer.nvidia.com/blog/introducing-cuda-rust-two-tracks-for-writing-gpu-kernels/)
  - The current README and `cuda-oxide/rust-toolchain.toml` pin `channel = "1.99.1"` (stable) with components `rust-src, rustc-dev, rust-analyzer, clippy, rustfmt, llvm-tools`. [V] — [README](https://raw.githubusercontent.com/NVIDIA/cuda-rust/main/README.md), [cuda-oxide/rust-toolchain.toml](https://raw.githubusercontent.com/NVIDIA/cuda-rust/main/cuda-oxide/rust-toolchain.toml)
  - The codegen uses `rustc_public` (Stable MIR). [V] — [cuda-oxide compiler docs](https://nvidia.github.io/cuda-rust/cuda-oxide/compiler/rustc-codegen-cuda.html)
  - How a stable toolchain loads a custom codegen backend (normally a `rustc_private` and nightly feature) is not explained in what I read. **Treat the "stable" claim as needing a build test.** [U]
- Current install prerequisites, per the docs table:
  - Linux, Ubuntu 24.04 tested
  - NVIDIA Ampere or newer (sm_80+), driver 580+
  - CUDA Toolkit 13.0+ (nvcc, cuda.h, curand.h)
  - LLVM 21+ with the NVPTX backend; Clang 21+
  - Rust 1.99.1 (pinned)
  - A separate "Windows Setup" page exists for `x86_64-pc-windows-msvc`.

  This differs from the blog's "CUDA 12.x". [V] — [cuda-oxide installation](https://nvidia.github.io/cuda-rust/cuda-oxide/getting-started/installation.html)
- Supported features page, cuda-oxide [V] — [Supported features](https://nvidia.github.io/cuda-rust/cuda-oxide/appendix/supported-features.html):
  - Targets sm_80 to sm_100a. The output module is verified by libNVVM. Device LTO runs via libNVVM and nvJitLink.
  - **Float math (libdevice): "Full"**. Rust `f32`/`f64` methods (`sin, cos, exp, pow, sqrt`, …) and intercepted `libm::*` calls lower to libdevice `__nv_*`. The page warns that results "can differ by a few ULPs from host glibc or pure-Rust libm; do not rely on them when bit-for-bit host agreement is required."
  - F64 atomics exist (`DeviceAtomic…F64`, `BlockAtomic…F64`, `SystemAtomic…F64`).
  - Shared memory, including `DynamicSharedArray`, warp-level programming, TMA, clusters and tensor-core MMA are documented.
  - **Not available:**
    - `dyn Trait` ("Use generics with static dispatch").
    - Heap allocation (`Box`, `Vec`): "no device-side `#[global_allocator]` is wired up".
    - `std`: only `core` is fully functional.
    - Panics and unwinding: the GPU traps.
    - The Rust `asm!` macro (use `ptx_asm!`).
  - Recursion is not documented either way. [U]
- Safety model: `DisjointSlice<T>` gives per-thread exclusive output elements. `#[launch_contract]` and `prepare_*` validate the launch config. Optional Lean 4 `#[verify]` is in preview. [V] — [NVIDIA blog](https://developer.nvidia.com/blog/introducing-cuda-rust-two-tracks-for-writing-gpu-kernels/), [README](https://raw.githubusercontent.com/NVIDIA/cuda-rust/main/README.md)

**cutile-rs (Tile)**
- Requirements: "compute capability 8.0 or later, CUDA 13.3, stable Rust 1.89 or newer, and Linux, but no nightly toolchain and no LLVM of your own". Kernels are "JIT-compiled through CUDA Tile IR ... when the kernel is first needed". It is "published on crates.io and already used in HuggingFace's Grout inference engine and mistral.rs". [V] — [NVIDIA blog](https://developer.nvidia.com/blog/introducing-cuda-rust-two-tracks-for-writing-gpu-kernels/)
- The repo pins `cutile-rs/rust-toolchain.toml` to `1.98.0`. [V] — [toolchain file](https://raw.githubusercontent.com/NVIDIA/cuda-rust/main/cutile-rs/rust-toolchain.toml)
- The README recommends: "If your problem domain is sparse, involves pointer chasing, mapping traditional data structures ... then SIMT will give you more flexibility." It says Tile fits "math over densely packed numerical data". [V] — [README](https://raw.githubusercontent.com/NVIDIA/cuda-rust/main/README.md)

**Community Rust-CUDA (Rust-GPU/Rust-CUDA)**
- README: "This project is no longer dormant and is being rebooted ... still in early development ... Expect bugs, safety issues, and things that don't work." It is dual MIT/Apache-2.0. [V] — [Rust-CUDA README](https://raw.githubusercontent.com/Rust-GPU/rust-cuda/main/README.md)
- Toolchain pinned to `nightly-2026-04-02` with `rustc-dev` and `llvm-tools-preview`. [V] — [rust-toolchain.toml](https://raw.githubusercontent.com/Rust-GPU/rust-cuda/main/rust-toolchain.toml)
- Guide requirements:
  - CC 5.0+; CUDA 12.0+ (driver 525–579 for CUDA 12, 580+ for CUDA 13).
  - "LLVM 7.x (7.0 to 7.4). This is (unfortunately) a very old version of LLVM". An `llvm21` feature with prebuilt LLVM 21 archives now exists.
  - Docker images are provided.

  [V] — [Rust CUDA Guide, Getting Started](https://rust-gpu.github.io/rust-cuda/guide/getting_started.html)
- It works by generating NVVM IR, i.e. it depends on libNVVM. Its blog says it executes "directly on NVIDIA GPUs using NVVM IR". The last blog update was 11 Aug 2025. [V] — [Rust GPU blog](https://rust-gpu.github.io/blog/)
- Commit activity: commits on main dated to 30 Sep 2026, including "Upgrade modern backend to LLVM 21.1.8 and CUDA 13.3" on 22 Sep 2026. Several commits are co-authored by "claude", i.e. AI-assisted. [V, page view] — [commits](https://github.com/Rust-GPU/rust-cuda/commits/main)
- The crates.io crates are stale: `cust` 0.3.2 (2022-02-16) and `cuda_std` 0.2.2 (2022-02-07). Current use is from git. [V] — [crates.io cust](https://crates.io/api/v1/crates/cust), [cuda_std](https://crates.io/api/v1/crates/cuda_std)

**rustc `nvptx64-nvidia-cuda` target**
- **Tier 2**: "no_std, and uses the llvm-bitcode-linker by default". The documented workflow uses `rustup toolchain add nightly`, `llvm-tools`, `llvm-bitcode-linker` and `-Z build-std=core`, plus `extern "ptx-kernel"` functions built as `cdylib`. [V] — [rustc book nvptx64-nvidia-cuda](https://doc.rust-lang.org/nightly/rustc/platform-support/nvptx64-nvidia-cuda.html)
- Default target-cpu is sm_70. From Rust 1.97 the minimum is SM 7.0 (Volta+) and PTX ISA 7.0. Changing `-C target-cpu` requires rebuilding core with `-Z build-std` on nightly. Intrinsics live in `core::arch::nvptx`. [V] — [same page](https://doc.rust-lang.org/nightly/rustc/platform-support/nvptx64-nvidia-cuda.html)
- The target page does not mention libdevice linkage or f64 maths functions (`no_std`, so no `f64::sin`). [V, absence on page]

**cudarc, CubeCL, wgpu**
- **cudarc** 0.19.10 (2026-09-24), MIT OR Apache-2.0. [V] — [crates.io API](https://crates.io/api/v1/crates/cudarc)
  - Safe wrappers for the driver, NVRTC, cuBLAS/cuBLASLt, cuRAND, cuSOLVER, cuSPARSE, cuDNN, NCCL, CUPTI and others.
  - CUDA 11.4–11.8, 12.0–12.9 and 13.0–13.4 are selectable by feature. Dynamic loading is the default, so no CUDA libraries are needed at build time.
  - [V] — [cudarc README](https://raw.githubusercontent.com/chelsea0x3b/cudarc/main/README.md)
- **CubeCL** 0.11.4 stable, with 0.12.0-pre.3 on 2026-11-30. MIT/Apache-2.0. [V] — [crates.io API](https://crates.io/api/v1/crates/cubecl)
  - Requires Rust 1.95+.
  - "A single `#[cube]` Rust function is compiled on demand and runs on CUDA, HIP, Metal, Vulkan, WebGPU, or CPU".
  - Comptime specialisation and autotune at first run. The CPU runtime lets `cargo test` run kernels without a GPU.
  - [V] — [CubeCL README](https://raw.githubusercontent.com/tracel-ai/cubecl/main/README.md)
  - CubeCL is maintained by Tracel AI (Burn).
- **wgpu** 31.0.1 (2026-12-05). [V] — [crates.io API](https://crates.io/api/v1/crates/wgpu)
- **std::simd** is still "a nightly-only experimental API (portable_simd #86656)". [V] — [std::simd docs](https://doc.rust-lang.org/std/simd/index.html)

### Inferences
- **A stable-toolchain route to CUDA kernels exists in four forms:**
  1. cutile-rs: stable, but Tile model only, JIT at first launch and CUDA 13.3.
  2. CubeCL: stable 1.95+, JIT.
  3. cuda-oxide: pinned stable 1.99.1 per the current docs, but it relies on rustc-dev internals and a custom backend, and is "early alpha".
  4. cudarc plus CUDA C++ kernels, via NVRTC at runtime or nvcc AOT to PTX or cubin.

  For a code generator, option 4 is the lowest-risk production route today. Pure-Rust SIMT via cuda-oxide is the most natural fit for per-policy recursive SIMT kernels, but it is alpha.
- The actuarial use case (scalar per-thread projection, branchy, f64 maths, typed caches) maps to SIMT, not Tile. NVIDIA's own README says sparse or pointer-chasing work fits SIMT better.
- cuda-oxide's lack of a device heap, `dyn` and `std` is broadly comparable to CUDA C++ device code. A code generator emitting monomorphic, allocation-free Rust would fit.
- The libdevice ULP-difference warning matters for CPU/GPU reconciliation gates. The same applies to every libdevice-based stack (Codon, Numba, ILGPU with LibDevice, CUDA C++).
- FP64 and recursion on cutile-rs and CubeCL are not documented in what I read. Metal and WebGPU backends generally lack FP64 hardware support. This is from background knowledge, not verified here [U]. CubeCL's portability claim should therefore not be assumed for FP64 actuarial kernels.

### Gaps
- No tested evidence on recursion (self or mutual) in cuda-oxide or cutile-rs device code.
- Whether cutile-rs's first-launch JIT requires extra runtime components on deployment targets, which would affect compact deployment.
- No published FP64 throughput or benchmark comparisons for cuda-oxide or cutile-rs against CUDA C++. NVIDIA's demo page mentions a "Pure Rust GEMM on Blackwell" with "performance headroom remain[ing]", but gives no numbers in what I read. [V for wording] — [developer.nvidia.com/cuda/rust](https://developer.nvidia.com/cuda/rust)
- The exact mechanism by which cuda-oxide runs on a stable toolchain.

---

## Q2. Rust compiler, floating-point controls, deployment, embedding, REPL and data, solver and quant ecosystem

### Takeaway
- Rust stable is **1.100.1** (27 Nov 2026).
- There is no global fast-math. Since **Rust 1.98.0** (20 Aug 2026) there are per-operation `algebraic_add/sub/mul/div/rem` methods that are explicitly non-deterministic. FMA is explicit via `mul_add`.
- PGO is supported through llvm-profdata. LTO and profiles are standard Cargo features.
- PyO3 (0.30.1) and evcxr (0.23.0) are actively released.
- The data stack (Arrow 60, DataFusion 56, Polars 0.55) and solver bindings (HiGHS, good_lp, Clarabel) are mature or active.
- Quant libraries are weak: RustQuant's last release was Nov 2024.

### Cited Findings
- Rust release history from the Rust blog: 1.97.1 (16 Jul 2026), 1.98.0 (20 Aug 2026), 1.98.1 (3 Sep), 1.99.0 (1 Oct), 1.99.1 (15 Oct), 1.100.0 (12 Nov), **1.100.1 (27 Nov 2026)**. Also posted: "Demoting i686 Windows targets to std-only" (2 Oct 2026), and next-generation trait solver and borrow-checker work enabled on nightly. [V] — [Rust blog](https://blog.rust-lang.org/)
- Algebraic float operators were stabilised in **1.98.0**. They "allow the compiler to optimize floating point operations using all the usual algebraic properties of real numbers", may unlock vectorisation, and "Algebraic operations are non-deterministic ... two invocations ... may produce different results even within a single program run." Ordinary operators do not carry this licence. `mul_add` is the explicit fused multiply-add. [V] — [f32 docs](https://doc.rust-lang.org/std/primitive.f32.html), [f64 docs](https://doc.rust-lang.org/std/primitive.f64.html)
- PGO is documented in the rustc book using `-Cprofile-generate`/`-Cprofile-use` and `llvm-profdata merge`. The book refers to the `cargo-pgo` tool. [V] — [rustc book PGO](https://doc.rust-lang.org/rustc/profile-guided-optimization.html)
- Cargo profiles (`lto`, `codegen-units`, `opt-level`, `panic`) are the reference cited by handover B. [U, not re-opened] — [Cargo profiles](https://doc.rust-lang.org/cargo/reference/profiles.html)
- Crate versions from the crates.io API [V] — [crates.io API](https://crates.io/api/v1/crates/pyo3):

  | Crate | Version | Date | Licence |
  |---|---|---|---|
  | pyo3 | 0.30.1 | 2026-10-14 | MIT/Apache-2.0 |
  | evcxr_repl | 0.23.0 | 2026-11-19 | |
  | polars (Rust crate) | 0.55.2 | 2026-08-06 | MIT |
  | datafusion | 56.0.0 | 2026-11-24 | |
  | arrow | 60.2.0 | 2026-11-21 | |
  | faer | 0.24.4 | 2026-06-24 | |
  | highs | 2.4.0 | 2026-07-09 | MIT |
  | good_lp | 1.16.0 | 2026-12-08 | MIT |
  | clarabel | 0.11.1 | 2025-06-11 | Apache-2.0 |
  | **RustQuant** | **0.3.1** | **2024-11-19** | about 1.8k recent downloads |

### Inferences
- **Floating-point reproducibility.** Rust's defaults (no contraction, no reassociation) are well suited to CPU reference results. Generated code can opt into `algebraic_*` per operation where speed matters, but those results become non-deterministic. Target CPU (`-C target-cpu`) still changes which instructions are used. Its effect on results through libm or auto-vectorised reductions needs testing.
- RustQuant's 2-year release gap makes it unsuitable as a dependency for asset valuation. Calling QuantLib through C++ FFI, or porting needed functions, would be required.
- evcxr exists and is maintained, but it is a compile-per-cell REPL. Interactive formula development in Rust is better served by a Python front end via PyO3/maturin.

### Gaps
- No primary published Rust "hello world" or minimal binary sizes from the Rust project. Binary size is configuration-dependent (strip, panic=abort, opt-level=z) and should be measured.
- No primary source checked for evcxr's documented limitations.

---

## Q3. .NET runtime: current version, Native AOT, JIT and PGO, SIMD and why RyuJIT trails LLVM

### Takeaway
- **The current release is .NET 11** (STS, GA November 2026, 11.0.1 on 8 Dec 2026). .NET 10 is the LTS (10.0.16). .NET 8 and .NET 9 reached end of support on **10 Nov 2026**. The handover's ".NET 10 SDK" framing is one release behind.
- Native AOT is mature for x64 and Arm64 on Windows, Linux and macOS. It keeps the documented restrictions: no runtime code generation, no dynamic loading, trimming required. The handover's Hello World sizes are correct but are **.NET 8** figures.
- Microsoft's own performance posts confirm RyuJIT works under an inlining budget and a hard-coded tracked-locals cap (512). These limits matter for very large generated methods.

### Cited Findings
- .NET release metadata [V] — [releases-index.json](https://dotnetcli.blob.core.windows.net/dotnet/release-metadata/releases-index.json):

  | Channel | Latest | Date | Type | Phase | End of support |
  |---|---|---|---|---|---|
  | 11.0 | 11.0.1 | 2026-12-08 | STS | active | 2028-11-14 |
  | 10.0 | 10.0.16 | 2026-12-08 | LTS | active | 2028-11-14 |
  | 9.0 | | | | EOL | 2026-11-10 |
  | 8.0 | | | | EOL | 2026-11-10 |

  System.Numerics.Tensors 11.0.0 was published 2026-11-10, consistent with GA in November 2026. [V] — [NuGet flat index](https://api.nuget.org/v3-flatcontainer/system.numerics.tensors/index.json)
- .NET 11 highlights [V] — [What's new in .NET 11](https://learn.microsoft.com/en-us/dotnet/core/whats-new/dotnet-11/overview), [.NET 11 runtime](https://learn.microsoft.com/en-us/dotnet/core/whats-new/dotnet-11/runtime):
  - C# 15 with union types; Runtime Async.
  - JIT bounds-check elimination for `i + cns < len` and `values[^1]`; redundant checked-context removal.
  - Arm SVE2 intrinsics; AVX-VNNI-512.
  - Faster Native AOT interface dispatch.
  - New cross-lane SIMD APIs on `Vector128/256/512/64<T>` and `Vector<T>`.
  - File-based apps gain `#:include`.
  - The ReadyToRun x64 target moves to **x86-64-v3** (AVX2, FMA and others).
- Native AOT limitations, verbatim list:
  - "No dynamic loading, for example, Assembly.LoadFile."
  - "No runtime code generation, for example, System.Reflection.Emit."
  - "No C++/CLI."
  - "Windows: No built-in COM."
  - "Requires trimming, which has limitations."
  - "Implies compilation into a single file".

  Supported targets: Windows x64/Arm64, Linux x64/Arm64, macOS x64/Arm64. Some extra architectures (x86, Arm) are listed in a second table. Linux targets need the same dependencies as a self-contained app except libgcc/libstdc++; ICU is not needed in globalization-invariant mode. [V] — [Native AOT deployment overview](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/)
- Hello World sizes:

  | Platform | .NET 7 | .NET 8 |
  |---|---|---|
  | Linux x64 (`-p:StripSymbols=true`) | 3.76 MB | **1.84 MB** |
  | Windows x64 | 2.85 MB | **1.77 MB** |

  First published for .NET 8 Preview 1 and repeated in the .NET 8 what's-new page. [V] — [Announcing .NET 8 Preview 1](https://devblogs.microsoft.com/dotnet/announcing-dotnet-8-preview-1/), [What's new in .NET 8 runtime](https://learn.microsoft.com/en-us/dotnet/core/whats-new/dotnet-8/runtime)
- Dynamic PGO: "dynamic profile-guided optimization (PGO) has been improved and is now enabled by default" (.NET 8). It works with tiered compilation (Tier 0 instrumented, then Tier 1 optimised). [V] — [What's new in .NET 8 runtime](https://learn.microsoft.com/en-us/dotnet/core/whats-new/dotnet-8/runtime); [Performance Improvements in .NET 11 (Toub, 15 Sep 2026)](https://devblogs.microsoft.com/dotnet/performance-improvements-in-net-11/)
- **Why RyuJIT can trail LLVM on large numeric methods**, from Microsoft's own posts:
  - "the JIT also maintains a budget for how much it allows to be inlined into a method compilation… once it hits that budget, it might stop inlining anything ... it can run out of budget at very inopportune times". .NET 10 PRs "more than double the JIT's default inlining budget".
  - "the JIT would stop inlining once it was already tracking 512 [locals] ... (strangely hardcoded) limit".

  [V] — [Performance Improvements in .NET 10](https://devblogs.microsoft.com/dotnet/performance-improvements-in-net-10/)

  - .NET 11 "relaxes the inliner's budget heuristics for callees on [Intrinsic] types like Span and Vector".
  - "A 'just-in-time' compiler typically runs while the application is running, so the JIT itself must ... spend its limited budget only where there's a likely payoff."

  [V] — [Performance Improvements in .NET 11](https://devblogs.microsoft.com/dotnet/performance-improvements-in-net-11/)

### Inferences
- Generated actuarial models with hundreds of formulas folded into one large method risk hitting the inlining budget and the tracked-locals cap. They should be generated as many small static methods, struct-of-arrays state and `Span<T>` loops, and checked with disassembly (`DOTNET_JitDisasm`).
- Native AOT compiles with fixed (non-dynamic) PGO, so JIT Tier-1 profile-driven gains do not transfer automatically to AOT artefacts. This is inference [U]. Benchmarks must time both modes.
- The .NET 11 move of the R2R baseline to x86-64-v3 matters only for ReadyToRun images. Native AOT `-p:IlcInstructionSet` control should be checked separately. [U]

### Gaps
- No Microsoft-published Native AOT Hello World size for .NET 10 or 11 was found in the pages read.
- No primary Microsoft statement comparing RyuJIT directly with LLVM. The cited material describes JIT budgets, not a head-to-head comparison.

---

## Q4. .NET GPU routes: ILGPU (maintenance, v2.0, Native AOT, FP64 and maths) and alternatives

### Takeaway
- **ILGPU's last NuGet release is 1.5.3 (12 Jul 2025). There have been no releases in 2026.**
- A large **ILGPU v2.0** rewrite was merged to master on **8 Oct 2026**: new IR, AOT kernel compilation through a Roslyn source generator, retired PTX backend replaced by CUDA/Metal/OpenCL/ROCm/CPU backends. v2.0 work is still landing in December 2026 and is unreleased.
- ILGPU 1.x does **not** support Native AOT. v2.0 claims it.
- Development is concentrated in one author (m4rs-mt), so maintainer risk is high.
- Alternatives:
  - ComputeSharp: DirectX 12/HLSL only, last release Apr 2025.
  - managedCuda: CUDA 13 bindings, Nov 2025.
  - Silk.NET.OpenCL: Jan 2026.
  - Writing CUDA C++ and calling it via NVRTC or a native library from C#.

### Cited Findings
- NuGet versions: `ILGPU` 1.5.0 (2023-08-23), 1.5.1 (2023-09-13), 1.5.2 (2025-03-06), **1.5.3 (2025-07-12)**. No later version is listed. [V] — [NuGet ILGPU index](https://api.nuget.org/v3-flatcontainer/ilgpu/index.json)
- 1.5.3 notes: "Improved CUDA compatibility with future devices; fixed a structure alignment regression and a Cordic Pow/Exp issue on CUDA". 1.4.0 added "LibDevice for CUDA Release v12", generic math and CUDA ISA 8.0. [V, page view] — [ILGPU releases](https://github.com/m4rs-mt/ILGPU/releases)
- Repo state:
  - NCSA licence; about 1.8k stars.
  - **12 open issues and 89 open PRs.** The latest 15 master commits (14–18 Oct 2026) are all dependabot.
  - Open PRs #1698–#1738 (30 Oct to 10 Dec 2026) are "V2.0: …" PRs by m4rs-mt.

  [V, page view] — [ILGPU repo](https://github.com/m4rs-mt/ILGPU), [commits](https://github.com/m4rs-mt/ILGPU/commits/master), [pulls](https://github.com/m4rs-mt/ILGPU/pulls)
- PR #1577, "ILGPU v2.0: New AOT, new IR, new Backends, new Roslyn frontend":
  - Merged 8 Oct 2026 (255 commits). Opened 19 Apr 2026; approved by MoFtZ 23 Jul 2026.
  - "The PTX backend was retired"; new per-backend implementations for CPU, CUDA, Metal, OpenCL and ROCm.
  - A Roslyn source generator emits launchers.
  - It discloses AI pair-programming (Claude Code) for part of the Roslyn frontend.
  - No release date or .NET version requirement is stated.

  [V, page view] — [PR #1577](https://github.com/m4rs-mt/ILGPU/pull/1577)
- Native AOT, issue #847:
  - 2022 maintainer comment: ILGPU "uses runtime code generation for its kernel launcher" and reads MSIL by reflection, which blocks Native AOT.
  - 8 Oct 2026, m4rs-mt: "ILGPU v2.0 compiles kernels at build time ... Native AOT publishing is covered in v2.0". The issue was closed with the v2.0 merge.

  [V, page view] — [ILGPU issue #847](https://www.github.com/m4rs-mt/ILGPU/issues/847)
- A third-party fork, SpawnDev.ILGPU (5.4.69, 9 Dec 2026), states that "Desktop NativeAOT (PublishAot) is not supported, since ILGPU's Reflection.Emit launchers can't run under it". It adds WebGPU, WebGL and Wasm backends with emulated f64 there; f64 is native on CUDA, OpenCL and CPU. It is a single-developer project. [V] — [NuGet SpawnDev.ILGPU](https://www.nuget.org/packages/SpawnDev.ILGPU/5.3.7)
- Kernel limits: kernels using implicit grouping cannot use shared memory, group functions or warp intrinsics. `ArrayView` is passed, not `MemoryBuffer`. [S, search summary of ILGPU docs] — [ILGPU docs index (Algolia)](https://docsearch.algolia.com/mcp/docs/repo/m4rs-mt/ilgpu)
- Alternatives, NuGet versions [V] — [NuGet registration API](https://api.nuget.org/v3/registration5-gz-semver2/computesharp/index.json):
  - `ComputeSharp` 3.2.0 (2025-04-14).
  - `managedCuda-13` 13.0.64 (2025-11-04); `managedCuda-12` 12.8.60 (2025-03-03).
  - `Silk.NET.OpenCL` 2.23.0 (2026-01-23).

### Inferences
- For a 2027 platform decision, ILGPU 1.x is a frozen codebase that cannot be Native-AOT published with GPU kernels. ILGPU 2.0 is promising (AOT kernels, ROCm, Metal) but unreleased, unvalidated ("testing and validation infrastructure ... planned for follow-up PRs") and single-maintainer.
- The safest .NET GPU route is generated CUDA C++ kernels. Two options:
  - compile them AOT to cubin/PTX and launch through a thin native shim or the CUDA driver API (via managedCuda or direct P/Invoke);
  - compile them at runtime through NVRTC, which needs the NVRTC DLLs deployed.

  Either keeps C# as host and orchestration language.
- ILGPU's own maths (the "Cordic Pow/Exp" fix) versus libdevice: users must check which implementation a kernel uses, for CPU/GPU agreement.

### Gaps
- Whether ILGPU v2.0 keeps a libdevice path after retiring the PTX backend. The new CUDA backend's maths library is not documented in what I read.
- No timeline for a v2.0 NuGet release.
- The ILGPU MAINTAINERS file contents were not seen.

---

## Q5. .NET interactive tooling and application ecosystem (Polyglot Notebooks, .NET Interactive, alternatives, QLNet, Math.NET, Excel-DNA)

### Takeaway
The handover claim is **confirmed**. Polyglot Notebooks was deprecated 27 Mar 2026 and .NET Interactive on 24 Apr 2026. The repository was archived on **27 Apr 2026**, three days after the announced date. Microsoft points C# users to **file-based apps** (`dotnet run app.cs`), which gained `#:include` in .NET 11. For other languages it points to VS Code Jupyter with another kernel.

### Cited Findings
- README banner: "Polyglot Notebooks will be deprecated March 27th, 2026 / .NET Interactive will be deprecated April 24th, 2026 / This repository will be archived on April 24th, 2026". [V] — [dotnet/interactive README](https://raw.githubusercontent.com/dotnet/interactive/main/README.md)
- Announcement issue #4163 was opened 11 Feb 2026 by claudiaregio and title-edited 9 Mar 2026. It says: "we are stepping back from further investment ... both ... remain open-source". C# users are told to "Use our newly introduced file-based apps!" The page shows "archived by the owner on Apr 27, 2026". [V, page view] — [dotnet/interactive#4163](https://github.com/dotnet/interactive/issues/4163)
- The last `Microsoft.DotNet.Interactive` NuGet build is 1.0.0-beta.26120.1 (2026-02-23). [V] — [NuGet registration](https://api.nuget.org/v3/registration5-gz-semver2/microsoft.dotnet.interactive/index.json)
- .NET 11 file-based apps add `#:include` to split apps across files and reference DLLs, plus Native AOT build-output reuse. [V] — [What's new in .NET 11](https://learn.microsoft.com/en-us/dotnet/core/whats-new/dotnet-11/overview)
- Library versions on NuGet [V] — [NuGet API](https://api.nuget.org/v3-flatcontainer/exceldna.addin/index.json):
  - `ExcelDna.AddIn` stable 1.9.0; previews 1.10.0-preview1 to preview6 (2026-02-14 to 2026-09-25).
  - `MathNet.Numerics` stable 5.0.0 (2022-04-03); 6.0.0-beta2 (2025-03-02).
  - `QLNet` preview builds 1.13.3-preview.28 and .29 carry 2026-12-08 timestamps. A `17.0.0` entry shows a placeholder publish date of 1900-01-01, which NuGet uses for unlisted packages.

### Inferences
- The remaining options for an interactive C# workflow are:
  - file-based apps (script-like, but not a notebook);
  - F# Interactive (`dotnet fsi`);
  - Roslyn scripting (`Microsoft.CodeAnalysis.CSharp.Scripting`);
  - LINQPad (commercial);
  - Hot Reload.

  None gives a supported notebook kernel. Notebook-style exploration of a .NET engine would go through Python/Jupyter calling a Native-AOT C ABI library, or through a Blazor dashboard.
- Math.NET's stable line is four years old, which is weak for numerical dependencies. QLNet is active only via previews.

### Gaps
- F# Interactive, Roslyn scripting, LINQPad and Blazor pages were not re-opened. They are well-established products, but their current versions were not verified here.
- QLNet's current stable version is unclear from NuGet metadata.

---

## Q6. Codon: version, licence history, platforms, GPU, GC, linking, JIT, extensions and NumPy

### Takeaway
- **Codon v0.20.8** was released 23 Nov 2026. v0.20.0 came on 8 Sep 2026, followed by a rapid patch cadence.
- It has been Apache-2.0 since **v0.18.0 (30 Jan 2025)**; before that it was Business Source Licence 1.1.
- It now runs natively on **Linux, macOS and Windows x86-64**, but the **Windows SDK has no CUDA backend**.
- GPU support targets NVIDIA only, via `@gpu.kernel` or `@par(gpu=True)` with libdevice maths and no exceptions in kernels. Default target flags are very old (`sm_30`, `+ptx42`).
- Executables depend on the shared runtime `libcodonrt`, into which the Boehm GC (bdwgc) is statically linked. They are not self-contained.

### Cited Findings
- Release list:
  - v0.20.8 (23 Nov), v0.20.7 (18 Nov), v0.20.6 (1 Nov), v0.20.5 (28 Oct), v0.20.4 (17 Oct), v0.20.3 (28 Sep), v0.20.2 (16 Sep), v0.20.1 (10 Sep), v0.20.0 (8 Sep).
  - Earlier: v0.19.6 (4 Mar), v0.19.5 (8 Feb), v0.19.0 (26 Jun), v0.18.0 (30 Jan).
  - The page shows no years. The `codon-jit` PyPI uploads 0.5.4–0.5.8 are dated 2026-10-17 to 2026-11-23, which fixes the v0.20.x years as 2026.

  [V, page view] — [Codon releases](https://github.com/exaloop/codon/releases), [releases page 2](https://github.com/exaloop/codon/releases?page=2), [PyPI codon-jit](https://pypi.org/pypi/codon-jit/json)
- Licence:
  - The current LICENSE file is Apache License 2.0. [V] — [LICENSE](https://raw.githubusercontent.com/exaloop/codon/develop/LICENSE)
  - v0.18 changelog: "Codon is now truly open source under the Apache license. Exaloop continues to offer enterprise licenses". [V] — [Codon changelog](https://docs.exaloop.io/start/changelog/)
  - The earlier licence was BSL 1.1 with Apache-2.0 as the change licence. A repo commit lists change date 2025-11-01; a forum quote cites 2028-03-01. [S] — [search summary of codon commit](https://www.github.com/exaloop/codon/commit/5de233a64ea254d07e574de736a7f3fbf4f2e332), [Slashdot, Mar 2025](https://developers.slashdot.org/story/25/03/16/003225/codon-python-compiler-gets-faster---and-changes-to-apache-2-license)
- Changelog highlights [V] — [Codon changelog](https://docs.exaloop.io/start/changelog/):
  - v0.20: full Unicode; ordered dict; ILP64 BLAS; numeric types unified (`int` is `Int[64]`); GPU float16/bfloat16; more GPU maths; "Improved GPU optimization pipeline".
  - v0.19: new type checker; LLVM 20.
  - v0.18: native NumPy written in Codon; `-fast-math` flag that is opt-in ("changes floating-point semantics").
- Platforms: "Codon runs natively on Linux, macOS, and Windows x86-64". The Windows installer uses PowerShell, needs the VC++ redistributable, and installs an SDK with compiler, stdlib and runtime DLLs. [V] — [README](https://raw.githubusercontent.com/exaloop/codon/develop/README.md), [Install](https://docs.exaloop.io/start/install)
- GPU page [V] — [Codon GPU programming](https://docs.exaloop.io/parallel/gpu/):
  - "Codon's native GPU backend targets NVIDIA devices through CUDA ... does not provide execution on Apple, AMD or Intel GPUs. The native Windows SDK is currently built without the CUDA backend."
  - Kernels: "Exception handling is not supported inside the kernel"; no I/O; no `re` or `os`.
  - `@par(gpu=True)` "disallows shared variables ... as well as reductions".
  - `math` functions are replaced by libdevice (`/usr/local/cuda/nvvm/libdevice/libdevice.10.bc` by default).
  - Objects are copied via `__to_gpu__`/`__from_gpu__`.
  - `--gpu-name` defaults to `sm_30` and `--gpu-features` to `+ptx42`.
  - PTX is embedded in the binary and loaded through the CUDA Driver API.
  - Recursion is not mentioned.
- Language differences: `int` is 64-bit, not arbitrary precision. Tuples have fixed arity. `ndarray` is parameterised by dtype and ndim. Runtime class mutation is unsupported. `-numerics=c` is an opt-in for C semantics. [V] — [Language overview](https://docs.exaloop.io/language/overview)
- Linking and runtime:
  - The CMake build creates `codonrt` as a **SHARED** library depending on gc (bdwgc), zlib, bz2, lzma, re2, Highway and OpenBLAS. The comment reads "GC_NOT_DLL: bdwgc linked statically" (into the runtime). [V] — [CMakeLists.txt](https://raw.githubusercontent.com/exaloop/codon/develop/CMakeLists.txt)
  - Usage docs: on Windows "An executable alone is not a self-contained deployment of those libraries". Linux and macOS use rpath. Output types are executable, object, shared library (`-lib`), LLVM IR and Python extension (`-pyext`). [V] — [Codon usage](https://docs.exaloop.io/start/usage)
- Roadmap lists "Auto-tune GC", "Optional alternative memory management modes like reference counting", multiprocessing, race detection and incremental compilation as future work. [V] — [Roadmap](https://docs.exaloop.io/developers/roadmap/)
- The JIT decorator ships on PyPI as `codon-jit` 0.5.8 (Apache-2.0). [V] — [PyPI](https://pypi.org/pypi/codon-jit/json)

### Inferences
- Codon's GPU route is the least mature of the shortlisted stacks:
  - it is NVIDIA-only and Linux/macOS-only (and macOS has no NVIDIA);
  - defaults target Kepler-era PTX;
  - the docs say nothing on recursion, FP64 throughput or shared memory, and expose only thread, block and grid intrinsics.
- "Fully static linking" is not supported out of the box. Deployment ships `libcodonrt` plus OpenBLAS and friends, or relies on custom linker flags.
- The release cadence in late 2026 is high (nine releases from Sep to Nov) but release notes are sparse. This means instability risk for version pinning.

### Gaps
- Exaloop's company status (funding, headcount) was not found.
- No independent production users or benchmarks were found in this pass. Codon links to its own benchmark page at docs.exaloop.io/benchmarks, which was not opened.
- No documentation on GPU recursion or shared memory.

---

## Q7. Mojo: what 1.0 is, licence, platforms, GPU, telemetry and stability

### Takeaway
- **Mojo 1.0.0 was released on 11 Aug 2026.** Confirmed by the release notes and by PyPI `mojo==1.0.0` uploaded 2026-08-11.
- Current stable is **1.2.0** (22 Oct 2026). A six-week cadence is the target.
- The **Mojo compiler source has been public since August 2026** and the standard library since March 2024. Both are under **Apache 2.0 with LLVM Exceptions**, not plain Apache 2.0. The PyPI binary packages are still labelled `LicenseRef-MAX-Platform-Software-License`, and GPU programming "requires MAX", parts of which stay under the MAX licence.
- There is **no native Windows**; WSL only.
- Telemetry is on by default and is disabled with `MODULAR_TELEMETRY_ENABLED=false`.

### Cited Findings
- 1.0 release note (11 Aug 2026): "With Mojo 1.0 we're beginning to define the stability policies ... During the 1.x timeframe, changes should mostly be additive. We may still make breaking changes, but they'll be managed with care ... you'll find more breaking changes than usual in this release." [V] — [Mojo v1.0.0 release notes](https://mojolang.org/releases/v1.0.0/)
- Releases page:
  - Stable: 1.2.0 (Oct 22, 2026), 1.1.0 (Sep 17, 2026), 1.0.0.
  - Nightly: `mojo==1.3.0.dev2026120805` (Dec 8, 2026).

  [V] — [Mojo releases](https://mojolang.org/releases/). PyPI: mojo 1.0.0b1 (2026-05-07), 1.0.0b2 (2026-06-18), 1.0.0 (2026-08-11), 1.1.0 (2026-09-17), 1.2.0 (2026-10-22). License metadata: `LicenseRef-MAX-Platform-Software-License`. [V] — [PyPI mojo](https://pypi.org/pypi/mojo/json)
- Repo LICENSE: "Mojo and its contributions are licensed under the Apache License v2.0 with LLVM Exceptions ... Portions of the MAX source code and its binary distribution are licensed under the MAX License." The README lists "Mojo compiler: /Mojo (since August 2026)" and "Mojo standard library ... (since March 2024)". [V] — [modular/modular LICENSE](https://raw.githubusercontent.com/modular/modular/main/LICENSE), [README](https://raw.githubusercontent.com/modular/modular/main/README.md)
- The FAQ says "The Mojo SDK is licensed under the Apache License v2.0 with LLVM Exceptions". This conflicts with the PyPI licence metadata; the conflict is noted, not resolved. [V] — [Mojo FAQ](https://mojolang.org/docs/faq.md)
- Platforms [V] — [System requirements](https://mojolang.org/docs/requirements.md):
  - "Mojo doesn't natively support Windows. You can use Mojo on Windows with WSL".
  - Linux needs glibc 2.34+ (Ubuntu 22.04+). macOS needs version 15+ on Apple silicon.
  - CPU baseline x86-64-v3 or Neoverse N1+.
  - "GPU programming with Mojo requires MAX."
- GPU compatibility [V] — [MAX GPU compatibility](https://max.modular.com/gpu/hardware-compatibility/):
  - NVIDIA from Turing, driver 580+ (CUDA 13).
  - AMD Instinct CDNA2+ and some Radeon, driver 6.3.3+.
  - Apple M1–M5 GPUs.
- Telemetry: invocation events, crash reports and LSP latency metrics, plus a hashed machine ID and session ID. "Telemetry can be disabled by setting the environment variable MODULAR_TELEMETRY_ENABLED=false." [V] — [Mojo FAQ](https://mojolang.org/docs/faq.md). The 1.0 notes add that crash reporting now follows `telemetry.enabled` unless `MODULAR_CRASH_REPORTING_ENABLED` overrides it. [V] — [v1.0.0 notes](https://mojolang.org/releases/v1.0.0/)
- Versioning: "Starting with Mojo 1.0, Mojo follows semantic versioning for the core language and stable portions of the standard library ... standard library APIs [are] unstable unless we explicitly identify them as stable." [V] — [Mojo FAQ](https://mojolang.org/docs/faq.md)
- Executables: "The target environment must provide all runtime dependencies your program needs", including Python libraries, C libraries and Modular runtime libraries. [V] — [Compilation targets](https://mojolang.org/docs/tools/compilation.md)

### Inferences
- Handover B's statement is substantially right but imprecise. It should read: "Mojo 1.0 released 11 Aug 2026; compiler and stdlib source available under Apache-2.0 with LLVM Exceptions. Binary wheels are labelled under the MAX Platform licence, and GPU programming depends on MAX components, part of which remain under the MAX licence."
- Legal review is needed before commercial deployment of GPU code.
- The lack of native Windows remains a deployment gap for Windows-heavy actuarial estates.

### Gaps
- The exact boundary of which MAX GPU components (`max/mojo/max/gpu`, `/max/kernels`) are Apache versus MAX-licensed was not resolved file by file.
- No independent evidence on GPU recursion.

---

## Q8. JAX: version, x64, export, CUDA matrix and fit for branchy per-policy code

### Takeaway
- **JAX 0.12.1** was released 18 Nov 2026 and requires Python ≥3.12.
- CUDA 13 wheels are recommended (SM 7.5+); CUDA 12 support is still available but slated for removal.
- There is no native-Windows NVIDIA GPU support; WSL2 is experimental.
- 64-bit remains opt-in. `jax.enable_x64()` is now a non-experimental context manager.
- StableHLO export promises 6 months backward and 3 weeks forward compatibility.

### Cited Findings
- Recent releases: 0.9.0 (20 Jan 2026), 0.10.0 (16 Apr), 0.11.0 (16 Jul), 0.11.2 (17 Sep), 0.12.0 (19 Oct), 0.12.0.1 (23 Oct; PyPI shows 21 Oct), **0.12.1 (18 Nov 2026)**. [V] — [JAX changelog](https://docs.jax.dev/en/latest/changelog.html), [PyPI jax](https://pypi.org/pypi/jax/json)
- Platform matrix:

  | Accelerator | Linux x86_64 | Linux aarch64 | Mac aarch64 | Windows x86_64 | Windows WSL2 |
  |---|---|---|---|---|---|
  | NVIDIA GPU | yes | yes | n/a | **no** | experimental |
  | AMD GPU | yes | no | | | experimental |
  | Apple GPU | | | experimental | | |
  | Intel GPU | experimental | | | | |

  [V] — [JAX installation](https://docs.jax.dev/en/latest/installation.html)
- "On CUDA 13, JAX supports NVIDIA GPUs that have SM version 7.5 or newer". CUDA 12 supports SM 5.2+. Drivers must be ≥580 (CUDA 13) or ≥525 (CUDA 12). "We recommend migrating to the CUDA 13 wheels; at some point in the future we will drop CUDA 12 support." [V] — [JAX installation](https://docs.jax.dev/en/latest/installation.html)
- `jax.experimental.enable_x64()` and `disable_x64()` are deprecated in favour of `jax.enable_x64()`. The default-dtypes page is still titled "Default dtypes and the X64 flag". [V] — [changelog](https://docs.jax.dev/en/latest/changelog.html), [Default dtypes](https://docs.jax.dev/en/latest/101/default_dtypes.html)
- `jax.export` (StableHLO) guarantees "6 months backward compatibility" and "3 weeks forward compatibility". [V] — [Exporting and serialization](https://docs.jax.dev/en/latest/export/export.html)

### Inferences
- JAX remains a reasonable specialised tensor backend for vectorised, period-major projections. It is poorly suited to native recursive, branchy per-element code: data-dependent branches become `lax.cond`/`select`, and loops become `lax.scan`/`while_loop` with static shapes.
- Deployment of exported artefacts still needs an XLA/PJRT runtime, not a compact native binary.

### Gaps
- The `lax.scan`/`while_loop` compile-time and CPU-performance pages were not re-opened in this pass. Claims about compile latency for long scans and per-element CPU performance are not verified here.

---

## Q9. Numba and NVIDIA numba-cuda: transition, CUDA versions and recursion

### Takeaway
- **The transition has moved on since the handovers.**
  - Numba's built-in CUDA target is deprecated in favour of NVIDIA's `numba-cuda`.
  - `numba-cuda` itself is now in **maintenance mode**: "only security issues and critical bug fixes through the lifetime of CUDA 13". Its last release is 0.30.4 (3 Jul 2026).
  - New development is in **Numba-CUDA-MLIR** (Apache-2.0, 0.6.1 on 24 Nov 2026).
- Recursion limits are as handover B says: self-recursion only with identical argument types, and **no mutual recursion**.

### Cited Findings
- Numba 0.68.1 (2026-10-27), BSD. [V] — [PyPI numba](https://pypi.org/pypi/numba/json). Numba docs: "The CUDA target built-in to Numba is deprecated, with further development moved to the NVIDIA numba-cuda package." [V] — [Numba CUDA docs](https://numba.readthedocs.io/en/stable/cuda/index.html)
- numba-cuda README, "Maintenance notice": "Numba-CUDA is in maintenance mode. Moving forward, we intend to support only security issues and critical bug fixes through the lifetime of CUDA 13. New feature development is targeted towards Numba-CUDA-MLIR, and we recommend upgrading ... as soon as practical." [V] — [numba-cuda README](https://raw.githubusercontent.com/NVIDIA/numba-cuda/main/README.md)
- numba-cuda versions: 0.30.0 (2026-04-06) to **0.30.4 (2026-07-03)**. The v0.30.3 and v0.30.4 notes add the maintenance notice. [V] — [PyPI numba-cuda](https://pypi.org/pypi/numba-cuda/json), [releases](https://github.com/NVIDIA/numba-cuda/releases)
- numba-cuda support: "aims to support all minor versions of the two most recent CUDA Toolkit releases. Presently 12 and 13". CC 5.0–12.1 on CUDA 12 and 7.5–12.1 on CUDA 13. [V] — [numba-cuda installation](https://nvidia.github.io/numba-cuda/user/installation.html)
- Recursion: "Self-recursive device functions are supported, with the constraint that recursive calls must have the same argument types as the initial call ... Mutual recursion between functions ... is unsupported." The docs warn that the CUDA call stack is small and that overflow gives an Unspecified Launch Failure. [V] — [Supported Python features in CUDA Python](https://nvidia.github.io/numba-cuda/user/cudapysupported.html)
- Numba-CUDA-MLIR [V] — [numba-cuda-mlir README](https://raw.githubusercontent.com/NVIDIA/numba-cuda-mlir/main/README.md), [PyPI](https://pypi.org/pypi/numba-cuda-mlir/json):
  - "evolved from Numba-CUDA, and is intended to be compatible with Numba-CUDA kernels". Migration changes `from numba import cuda` to `from numba_cuda_mlir import cuda`; extension APIs need changes because it "uses MLIR ... instead of LLVM IR".
  - Python ≥3.11, CC 7.0+, `pip install numba-cuda-mlir[cu13]` or `[cu12]`. Apache-2.0.
  - Versions 0.3.0 (2026-05-12) to 0.6.1 (2026-11-24).

### Inferences
- Even as a reference baseline, the "Python + Numba CUDA" row should now name **Numba-CUDA-MLIR** (pre-1.0) or pin `numba-cuda` 0.30.x with a documented end-of-life.
- Mutual recursion remains unsupported in numba-cuda. Its status in Numba-CUDA-MLIR is unknown.

### Gaps
- Numba-CUDA-MLIR's recursion support, and whether it keeps the self-recursion constraint, were not checked.

---

## Q10. Cross-cutting: licensing, governance, non-NVIDIA GPUs, long-term risk and LLM-coding evidence pointers

### Takeaway
Every shortlisted language is permissively licensed for commercial use, with Mojo's MAX-licence caveat for binaries and GPU components. The governance contrast is sharp:

| Stack | Governance |
|---|---|
| Rust | Foundation, with corporate-backed NVIDIA CUDA Rust (experimental) |
| .NET | Microsoft (product-grade), but GPU via a single-maintainer ILGPU |
| Codon | Exaloop (single company) |
| Mojo | Modular (single company) |
| JAX | Google |
| numba-cuda | NVIDIA, now superseded by Numba-CUDA-MLIR |

Non-NVIDIA GPU support exists in:
- CubeCL (HIP, Metal, Vulkan, WebGPU);
- ILGPU v2.0, unreleased (ROCm, Metal, OpenCL);
- Mojo (AMD, Apple);
- JAX (AMD ROCm, plus experimental Apple and Intel).

It is absent in Codon, numba-cuda, cuda-oxide and cutile-rs.

### Cited Findings
- Licences [V], see links in Q1–Q9:
  - CUDA Rust: Apache-2.0.
  - Rust-CUDA, cudarc, CubeCL: MIT/Apache-2.0.
  - ILGPU: NCSA.
  - Codon: Apache-2.0 since v0.18.0 (Jan 2025).
  - Mojo: Apache-2.0 with LLVM Exceptions, with MAX licence portions.
  - JAX: Apache-2.0.
  - Numba and numba-cuda: BSD-2-Clause.
  - Numba-CUDA-MLIR: Apache-2.0.
- Rust governance: the Rust blog in 2026 shows a Maintainers-in-Residence programme (26 Aug and 22 Sep 2026), "How to fund Rust contributors" (26 Oct 2026), and security notices (a supply-chain attack on `arrayref`, 20 Aug 2026; targeted attacks on Rustaceans, 17 Sep 2026). [V] — [Rust blog](https://blog.rust-lang.org/)
- Other stacks named in handover B §14:
  - Zig is still pre-1.0: 0.17.1 (2026-11-02), 0.17.0 (2026-10-01), 0.16.0 (2026-04-13). [V] — [ziglang.org download index](https://ziglang.org/download/index.json)
  - PyPy currently supports Python 3.12 and 2.7. [V] — [pypy.org](https://www.pypy.org/), [download](https://pypy.org/download.html)
- Pointers on LLM code-generation and repair by language, for the separate researcher. All are search-summary level [S] and not opened:
  - Multi-LCB, an ICLR 2026 multilingual LiveCodeBench including Rust — [OpenReview PDF](https://openreview.net/pdf/67b541bebca14bdcd927bd8f32454d60ef0175b9.pdf)
  - PROBE, reported as Rust hardest with the highest non-compile share — [arXiv 2607.13820](https://arxiv.org/pdf/2607.13820)
  - CodeTransBenchmark, translation and repair across languages — [arXiv 2609.20257](https://arxiv.org/pdf/2609.20257)
  - ESEM 2026 multilingual study of eight languages including Rust and C# — [LIPIcs ESEM 2026](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.25/LIPIcs.ESEM.2026.25.pdf)
  - A C# LLM evaluation — [CEUR LLM4SE](https://ceur-ws.org/Vol-4338/LLM4SE-paper2.pdf)
  - RustAssistant, on fixing Rust compile errors with LLMs — [arXiv 2308.05177](https://arxiv.org/pdf/2308.05177)
  - Modular's agent skills repo, cited in handover B — [modular/skills](https://github.com/modular/skills)

  Direct observations of AI-assisted development of the tools themselves: Rust-CUDA commits co-authored by Claude [V, page view — [commits](https://github.com/Rust-GPU/rust-cuda/commits/main)], and ILGPU v2.0's disclosed Claude Code use [V — [PR #1577](https://github.com/m4rs-mt/ILGPU/pull/1577)].

### Inferences
- **Long-term risk, by stack:**
  - **Low** for Rust host and CPU code and for .NET runtime and AOT.
  - **Medium** for Rust GPU: corporate-backed, but experimental with declared API breakage.
  - **High** for .NET GPU via ILGPU (single maintainer, unreleased rewrite), Codon (single company, NVIDIA-only GPU) and Mojo (single company, licence split, no Windows).
  - **Medium** for JAX: Google-backed, but frequent deprecations and a short export window.
  - **High** for numba-cuda, which is in maintenance mode.
- For an agent-developed code generator, the strongest stability and toolchain evidence favours emitting Rust or C# host code plus CUDA C++ kernels. Pure-language GPU options (cuda-oxide, ILGPU 2.0, Mojo) can be benchmarked as experimental tracks.

### Gaps
- The LLM-coding studies were not opened or validated, and some arXiv IDs are future-numbered relative to my training. They need checking by the separate researcher.
- No source compared the stability of compile-error repair between languages for Mojo or Codon.

---

## Q11. Handover claim-by-claim verification

### Takeaway
Most handover statements hold. The material corrections are:
1. .NET 11, not .NET 10, is the current release, and .NET 8, whose sizes are quoted, is now out of support.
2. Mojo's licence is Apache-2.0 *with LLVM Exceptions*, binaries carry a MAX licence label, and GPU depends on MAX.
3. Codon now runs on Windows, but without GPU support there.
4. numba-cuda is in maintenance mode, superseded by Numba-CUDA-MLIR.
5. NVIDIA CUDA Rust exists, but no tagged release is shown on GitHub (crates are at 0.5.1). It is a research or experimental project whose cuda-oxide toolchain requirement changed from nightly to a pinned stable with rustc-dev.
6. ILGPU 1.x cannot be Native-AOT published, and v2.0 is unreleased.

### Cited Findings

| Handover claim | Verdict | Evidence |
|---|---|---|
| A §7: NVIDIA CUDA Rust was a 2026 announcement with maturation into 2027, at github.com/NVIDIA/cuda-rust | **Confirmed** | Blog of 8 Sep 2026, "into 2027 and beyond"; repo exists, Apache-2.0 [V] — [NVIDIA blog](https://developer.nvidia.com/blog/introducing-cuda-rust-two-tracks-for-writing-gpu-kernels/), [README](https://raw.githubusercontent.com/NVIDIA/cuda-rust/main/README.md) |
| A §7: verify "actual stable availability" | **Corrected/qualified** | "Early-stage research project"; no GitHub release tags; crates at 0.5.1 (Dec 2026); cuda-oxide "early alpha"; Linux plus a Windows setup page; sm_80+ [V] — sources in Q1 |
| B §8: Python integration through PyO3; references to evcxr, Rust-CUDA, CubeCL | **Confirmed** | PyO3 0.30.1, evcxr_repl 0.23.0, CubeCL 0.11.4 active; Rust-CUDA active but nightly plus LLVM 7/21, no crate releases since 2022 [V] |
| B §8: "Financial and actuarial libraries are less comprehensive" | **Confirmed** | RustQuant last released 0.3.1, Nov 2024 [V] — [crates.io](https://crates.io/api/v1/crates/RustQuant) |
| B §8: "GPU tooling requires specialized backends" | **Confirmed, with update** | NVIDIA now supplies first-party (experimental) backends [V] |
| B §9: Native AOT produces self-contained executables with no installed runtime | **Confirmed** | [Native AOT docs](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/) [V] |
| B §9: .NET 8 Hello World is about 1.77 MB on Windows x64 and 1.84 MB on Linux x64 | **Confirmed** | Linux figure is with `StripSymbols=true`; the figures are from .NET 8 Preview 1; .NET 8 has been EOL since 10 Nov 2026 [V] — [.NET 8 Preview 1](https://devblogs.microsoft.com/dotnet/announcing-dotnet-8-preview-1/) |
| B §9: AOT restricts runtime codegen, dynamic loading and reflection | **Confirmed** | [V] — [Native AOT limitations](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/) |
| B §9: Polyglot Notebooks deprecated 27 Mar 2026, .NET Interactive 24 Apr 2026, repo archived subsequently | **Confirmed** | Archived on 27 Apr 2026 [V] — [README](https://raw.githubusercontent.com/dotnet/interactive/main/README.md), [#4163](https://github.com/dotnet/interactive/issues/4163) |
| A §7 / B §9: ILGPU as the .NET GPU route | **Corrected/qualified** | Last release July 2025; v2.0 unreleased; 1.x not Native-AOT compatible [V] — Q4 |
| Implied .NET 10 SDK as current | **Corrected** | .NET 11.0.1 (8 Dec 2026) is current STS; .NET 10 is the LTS [V] — [releases-index](https://dotnetcli.blob.core.windows.net/dotnet/release-metadata/releases-index.json) |
| B §10: Codon is licensed under Apache 2.0 | **Confirmed** | Since v0.18.0 (30 Jan 2025); previously BSL 1.1 [V] |
| B §10: native NumPy, JIT decorator, Python extension generation, native executables, NVIDIA GPU compilation | **Confirmed** | [V] — [README](https://raw.githubusercontent.com/exaloop/codon/develop/README.md), [usage](https://docs.exaloop.io/start/usage), [GPU](https://docs.exaloop.io/parallel/gpu/) |
| B §10: Codon uses garbage collection | **Confirmed** | bdwgc statically linked into the shared `libcodonrt` [V] — [CMakeLists](https://raw.githubusercontent.com/exaloop/codon/develop/CMakeLists.txt) |
| B §10: Interactive REPL and Jupyter integration | **Partly confirmed** | The CMake builds a `codon_jupyter` shared library [V]; the REPL was not checked [U] |
| B §10: open question on "current operating system support" | **Answered** | Linux, macOS, Windows x86-64; no CUDA on Windows [V] |
| B §10: open question on "fully static linking" | **Answered (no)** | Executables need runtime libraries [V] |
| B §11: Mojo 1.0 released 11 Aug 2026 | **Confirmed** | [V] — [release notes](https://mojolang.org/releases/v1.0.0/), [PyPI](https://pypi.org/pypi/mojo/json) |
| B §11: language and compiler open source under Apache 2.0 | **Corrected** | Apache 2.0 *with LLVM Exceptions*; compiler source since Aug 2026; PyPI binaries labelled MAX Platform licence; GPU requires MAX, with portions under MAX licence [V] — [LICENSE](https://raw.githubusercontent.com/modular/modular/main/LICENSE), [README](https://raw.githubusercontent.com/modular/modular/main/README.md) |
| B §11: verify native Windows | **Answered (no)** | WSL only [V] — [requirements](https://mojolang.org/docs/requirements.md) |
| B §11: imported Python libraries are not bundled into Mojo executables | **Consistent** | The target must provide Python, C and Modular runtime libraries [V] — [compilation](https://mojolang.org/docs/tools/compilation.md) |
| B §11 reference URLs (mojolang.org/...) | **Confirmed** | They resolve [V] |
| B §13: JAX JIT, vmap, XLA, StableHLO export, x64 caveat | **Confirmed** | x64 still opt-in via `jax.enable_x64()`; export window 6 months back / 3 weeks forward [V] |
| B §13: "Standalone executable deployment is not straightforward" | **Consistent** | Needs a PJRT/XLA runtime [U on specifics] |
| B §14: Zig pre-1.0 | **Confirmed** | 0.17.1, Nov 2026 [V] |
| B §14: PyPy | **Not contradicted** | Supports Python 3.12 and 2.7 [V] |
| B §14: LLVM/MLIR statements | **Not verifiable as facts** | They are design opinions |
| B §18: "Numba CUDA supports some self-recursion but does not support mutual recursion" | **Confirmed** | [V] — [numba-cuda docs](https://nvidia.github.io/numba-cuda/user/cudapysupported.html) |
| B §18: Rust GPU references (Rust-CUDA, CubeCL) | **Incomplete** | Omits NVIDIA CUDA Rust (cuda-oxide, cutile-rs) and cudarc [V] |
| B §18: ComputeSharp listed | **Qualified** | DirectX 12 only; last release 3.2.0, Apr 2025 [V] |
| A §7: "current NVIDIA numba-cuda transition" | **Updated** | numba-cuda is in maintenance mode; successor is Numba-CUDA-MLIR [V] — [README](https://raw.githubusercontent.com/NVIDIA/numba-cuda/main/README.md) |
| B §18 / A: CUDA C++ supports device recursion with kernel-entry restrictions | **Not re-verified** | Out of scope for this note [U] |

### Inferences
- No future-dated handover claim was found to be fabricated. Every 2026 date checked (Polyglot/.NET Interactive deprecations, Mojo 1.0, NVIDIA CUDA Rust announcement) matches primary sources.
- The handovers are, however, stale on the Numba transition, the .NET version, ILGPU's state, Codon's Windows support and the exact Mojo licence wording.

### Gaps
- The handover claims "CUDA C++ supports recursion in device functions" and "Julia CUDA.jl ... require experimental verification" fall outside this note and were not checked.
