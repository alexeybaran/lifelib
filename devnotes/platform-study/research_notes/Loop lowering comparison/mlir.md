# MLIR as infrastructure for loop transformation and GPU lowering

Research notes, compiled 2026-12-11. Question: should a small converter (about 2,800 lines of Python) that lowers recursive, memoised actuarial formulas to a per-policy month loop, and then emits C/C++, Rust, Julia, C# and CUDA C++ source text, be rebuilt on MLIR?

## How to read these notes

- **[V]** verified today against the cited primary source (page or source file fetched and read).
- **[S]** seen only in a search-result summary or a project's own description; not read in full.
- **[B]** my background knowledge; not checked today.
- **[I]** my inference from verified facts; not a statement in any source.
- The mlir.llvm.org pages are generated from LLVM `main` (currently the LLVM 24 development branch), not from the 23.1 release. Pass names and options quoted here may differ slightly in a release build.
- Source files were read from `https://raw.githubusercontent.com/llvm/llvm-project/main/mlir/...` at today's `main`.

## Short answer

- MLIR's reusable value is concentrated in: IR data structures, verifier, pass manager, pattern rewriting, structured loops (`scf`), the `affine` loop passes, and ready-made lowerings to LLVM IR, NVPTX (PTX/cubin), AMDGPU and SPIR-V.
- For this workload (scalar, branchy, one GPU thread per policy, a single time loop with short ring buffers) few of the loop transformations apply. The schedule the converter already computes (topological order of cells, ring-buffer depth) is the domain-specific part that MLIR does not supply.
- MLIR would replace five text generators with one path to machine code, but it does not emit Rust, Julia or C#. Only C/C++ has an upstream source emitter (`emitc`).
- Costs are real: no C++ API stability, C API "no stability guarantees", Python bindings "under development and not enabled by default", and the `gpu` dialect carries a "more likely to change" warning.
- A cheap way to test the idea without adopting LLVM as a build dependency is xDSL (pure Python, `pip install xdsl`, MLIR-compatible text format).

---

## 1. The core idea: dialects, operations, regions, progressive lowering

### What MLIR is

- **[V]** Structure: "MLIR is fundamentally based on a graph-like data structure of nodes, called Operations, and edges, called Values. ... Operations are contained in Blocks and Blocks are contained in Regions. ... Operations may also contain regions, enabling hierarchical structures to be represented." https://mlir.llvm.org/docs/LangRef/
- **[V]** The operation set is open: "the set of operations usable in MLIR can be arbitrarily extended." https://mlir.llvm.org/docs/LangRef/
- **[V]** Loop concepts are built in: MLIR "introduces notions from polyhedral loop optimization as first-class concepts." https://mlir.llvm.org/docs/LangRef/
- **[V]** Progressive lowering, from the paper: "The system should support progressive lowering, i.e. from the higher-level representation down to the lowest-level, with the lowering being performed in small steps along multiple abstraction levels." Lattner et al., "MLIR: A Compiler Infrastructure for the End of Moore's Law", https://arxiv.org/abs/2002.11054 (section 2)
- **[V]** Dialects mix freely: "MLIR explicitly supports a mix of dialects to enable progressive lowering. Ops from different dialects can coexist at any level of the IR at any time." https://arxiv.org/abs/2002.11054 (section 3)
- **[V]** Stated aim: to "significantly reduce the cost of building domain specific compilers". https://arxiv.org/abs/2002.11054 (abstract)
- **[V]** Generic passes work on unknown ops through Traits and Interfaces: "allowing operation semantics to be described abstractly using Traits and Interfaces, enabling transformations to operate on operations more generically." https://mlir.llvm.org/docs/LangRef/

### What a "recurrence cells" dialect would involve

A plausible design **[I]**: a `cells.model` op holding one region; `cells.cell @av` ops whose body region computes the value at `t`; `cells.ref @av[t-1]` for a lagged reference; a lowering pass that topologically orders cells, picks ring-buffer depths and rewrites to `scf.for` + `memref` (or SSA loop-carried values via `iter_args`). That lowering pass is the same logic the Python converter has now. MLIR supplies the container, not the algorithm.

Four ways to define the dialect:

| Route | Language needed | Evidence |
|---|---|---|
| ODS (TableGen) + C++ | TableGen, C++, CMake | **[V]** "MLIR uses TableGen-based specification for Operation Descriptions (ODS), defining the structure of an Op and components of its verifier declaratively." https://arxiv.org/abs/2002.11054 ; guide: https://mlir.llvm.org/docs/DefiningDialects/Operations/ ; out-of-tree walkthrough: https://mlir.llvm.org/docs/Tutorials/CreatingADialect/ |
| Upstream Python bindings, Python-defined dialect | Python (plus a built MLIR) | **[V]** "The `mlir.dialects.ext` module provides support for defining Python-defined dialects. Users can define a new dialect ... by subclassing the `Dialect` class, and define operations in that dialect by subclassing `MyDialect.Operation`." Passes and rewrite patterns can also be Python callables (`PassManager.add`, `RewritePatternSet.add`). https://mlir.llvm.org/docs/Bindings/Python/ (section "Extending MLIR in Python") |
| IRDL | MLIR text | **[V]** "The IRDL (Intermediate Representation Definition Language) dialect allows defining MLIR dialects as MLIR programs." https://mlir.llvm.org/docs/Dialects/IRDL/ . The Python bindings can load it: "The IRDL bindings offer a `load_dialects` function that converts an MLIR module containing `irdl.dialect` ops into MLIR dialects." https://mlir.llvm.org/docs/Bindings/Python/ |
| xDSL | Pure Python | **[V]** "xDSL is a Python-native framework for building compiler infrastructure ... with seamless compatibility with MLIR"; "prototype compilers entirely in Python, while still accessing MLIR's powerful optimization and code generation pipeline"; `pip install xdsl`. https://github.com/xdslproject/xdsl (README). Latest on PyPI today: xdsl 0.79.0, released 8 Dec 2026, https://pypi.org/project/xdsl/ |

- **[V]** xDSL's interop model: it "interoperates with MLIR through a shared textual IR and the exchange of IRs through an IR Definition Language", positioned as "a sidekick for MLIR focused on prototyping and teaching". Fehr et al., "Sidekick compilation with xDSL", https://arxiv.org/abs/2311.07422
- **[V]** xDSL's documentation index lists a `gpu` dialect, a "Gpu map parallel loops" pass, an "Mlir opt" pass wrapper and a page "Generating executables through MLIR". https://xdsl.readthedocs.io/ (index only; pages not read)
- **[I]** With xDSL the heavy steps (LLVM lowering, PTX generation) still run in `mlir-opt` / `mlir-translate` from an LLVM install; xDSL only removes the need to build or bind MLIR for the front half.
- **[B]** The Python-defined dialect support (`mlir.dialects.ext`) is recent (2025-2026). I could not tie it to a specific release from a primary source.

---

## 2. Loop-related dialects and what they provide out of the box

All pass descriptions below are from https://mlir.llvm.org/docs/Passes/ **[V]** unless marked.

### `affine`

- **[V]** "This dialect provides a powerful abstraction for affine operations and analyses." "MLIR uses techniques from polyhedral compilation to make dependence analysis and loop transformations efficient and reliable." https://mlir.llvm.org/docs/Dialects/Affine/
- **[V]** Paper: "The affine dialect is a simplified polyhedral representation that was designed to enable progressive lowering." https://arxiv.org/abs/2002.11054 (section 5.2)
- **[V]** Ops: `affine.for`, `affine.if`, `affine.parallel`, `affine.load`, `affine.store`, `affine.apply`, `affine.min/max`. https://mlir.llvm.org/docs/Dialects/Affine/
- **[V]** Restrictions: loop bounds and subscripts must be affine in dimensions and symbols, and symbols are limited to function arguments, top-level values, constants and similar. https://mlir.llvm.org/docs/Dialects/Affine/ ("Restrictions on Dimensions and Symbols")

Passes registered upstream **[V]**:

| Transformation asked about | Pass | Doc summary |
|---|---|---|
| Loop fusion | `-affine-loop-fusion` | "performs fusion of loop nests using a slicing-based approach ... producer-consumer fusion and sibling fusion" |
| Tiling | `-affine-loop-tile` | "Tile affine loop nests" (options `tile-size`, `cache-size`) |
| Unroll | `-affine-loop-unroll` | "Unroll affine loops" |
| Unroll-and-jam | `-affine-loop-unroll-jam` | "Unroll and jam affine loops" (default factor 4) |
| Scalar replacement | `-affine-scalrep` | "performs store to load forwarding and redundant load elimination for affine memref accesses and potentially eliminates the entire memref if all its accesses are forwarded" |
| LICM | `-affine-loop-invariant-code-motion` | "Hoist loop invariant instructions outside of affine loops" |
| Parallelisation detection | `-affine-parallelize` | "Convert affine.for ops into 1-D affine.parallel" |
| Vectorisation | `-affine-super-vectorize` | "Vectorize to a target independent n-D vector abstraction" |
| Coalescing, normalisation | `-affine-loop-coalescing`, `-affine-loop-normalize` | |
| Raise / lower | `-raise-scf-to-affine`, `-affine-raise-from-memref`, `-lower-affine` | |

- **Interchange**: there is no `-affine-loop-interchange` pass in the pass list **[V]** (https://mlir.llvm.org/docs/Passes/). It exists as a C++ utility, `mlir::affine::interchangeLoops(AffineForOp, AffineForOp)`, in `mlir/lib/Dialect/Affine/Utils/LoopUtils.cpp` **[V]** (https://github.com/llvm/llvm-project/blob/main/mlir/lib/Dialect/Affine/Utils/LoopUtils.cpp). Interchange for `linalg` ops is exposed as `transform.structured.interchange` **[V]** (https://mlir.llvm.org/docs/Dialects/Transform/).
- **[B]** The affine passes have no cost model driving them as a pipeline; the caller chooses which to run and with what parameters. There is no upstream Pluto-style scheduler.

Relevance to the recurrence workload **[I]**:

- `av(t) = av(t-1) + ...` has a loop-carried dependence on `t`, so the time loop cannot be parallelised, interchanged or tiled usefully. The only parallel dimension is the policy index, and that is already one GPU thread each.
- `affine-scalrep` and `affine-loop-fusion` map onto two things the converter does by hand: turning a full `av[t]` array into a few scalars, and merging per-cell loops into one month loop. The fusion doc example shows a `memref<10xf32>` shrinking to `memref<1xf32>` after producer-consumer fusion **[V]**. So a naive "one array and one loop per cell" lowering followed by these two passes could in principle reproduce the ring-buffer schedule. I have not tested whether it does so for lag depths greater than one or with data-dependent branches in the body.
- Data-dependent branches (`if av > 0`) are not `affine.if` (its condition must be an integer set over loop indices); they become `scf.if` or `arith.select` inside the affine loop body, which is allowed but opaque to the polyhedral analysis.

### `scf`

- **[V]** Ops: `scf.for`, `scf.while`, `scf.if`, `scf.parallel`, `scf.forall`, `scf.reduce`, `scf.index_switch`, `scf.execute_region`. https://mlir.llvm.org/docs/Dialects/SCFDialect/
- **[V]** Passes: `-scf-for-loop-peeling`, `-scf-for-loop-canonicalization`, `-scf-for-loop-range-folding`, `-scf-for-to-while`, `-scf-parallel-loop-fusion`, `-scf-parallel-loop-tiling`, `-scf-forall-to-parallel`, `-convert-scf-to-cf`, `-convert-scf-to-openmp`, `-convert-scf-to-emitc`, `-lift-cf-to-scf`. https://mlir.llvm.org/docs/Passes/
- **[I]** `scf.for` with `iter_args` (loop-carried SSA values) is the natural target for a lag-1 recurrence: no memory at all, state lives in SSA values. Ring buffers of depth k become k `iter_args`.

### `linalg`

- **[V]** Passes: `-linalg-fuse-elementwise-ops`, `-convert-linalg-to-loops`, `-convert-linalg-to-affine-loops`, `-convert-linalg-to-parallel-loops`, `-linalg-generalize-named-ops`; Transform-dialect ops `transform.structured.tile_using_for`, `tile_using_forall`, `fuse`, `interchange`, `vectorize`. https://mlir.llvm.org/docs/Passes/ , https://mlir.llvm.org/docs/Dialects/Transform/
- **[B]** `linalg` describes dense tensor/array computations with perfectly nested loops and no loop-carried state (apart from reductions). A time recurrence does not fit `linalg.generic`. It would fit only the outer "map over policies" level.

### `memref`

- **[V]** Buffer types and ops (alloc, load, store, subview). Passes include `-fold-memref-alias-ops`, `-expand-strided-metadata`, `-normalize-memrefs`. https://mlir.llvm.org/docs/Dialects/MemRef/ , https://mlir.llvm.org/docs/Passes/
- **[V]** Governance note on the page: "Please post an RFC on the forum before adding or changing any operation in this dialect." https://mlir.llvm.org/docs/Dialects/MemRef/
- **[V]** Generic `-mem2reg` and `-sroa` passes exist for promoting memory slots to SSA values. https://mlir.llvm.org/docs/Passes/

### `vector`

- **[V]** Target-independent "virtual vector" ops lowered to hardware vector dialects or LLVM. Passes: `-convert-vector-to-scf`, `-convert-vector-to-llvm`. https://mlir.llvm.org/docs/Dialects/Vector/ , https://mlir.llvm.org/docs/Passes/
- **[I]** Little use on the GPU path (one scalar thread per policy). On CPU it would matter only if the policy loop were vectorised across policies, which branchy bodies and `pow`/`exp` calls make hard.

### Transform dialect

- **[V]** "Fine-grain transformation control dialect." A transformation script is itself MLIR; ops take handles to payload ops. https://mlir.llvm.org/docs/Dialects/Transform/ , tutorial https://mlir.llvm.org/docs/Tutorials/transform/
- **[V]** Loop ops available: `transform.loop.unroll`, `unroll_and_jam`, `unroll_full`, `peel`, `coalesce`, `fuse_sibling`, `outline`, `pipeline`, `promote_if_one_iteration`, `hoist_loop_invariant_subsets`; `transform.affine.super_vectorize`; `transform.apply_registered_pass`, `apply_licm`, `apply_cse`. https://mlir.llvm.org/docs/Dialects/Transform/
- **[I]** Useful when transformation choices must differ per loop and be scripted from outside. This workload has one loop shape, so a fixed pass pipeline is enough.

### Summary for this workload

| Dialect | Would be used | Why |
|---|---|---|
| `scf` | Yes | Month loop, branches |
| `arith`, `math` | Yes | Scalar body |
| `memref` | Yes | Inputs, outputs, ring buffers |
| `affine` | Maybe | Scalar replacement and fusion, if the lowering is written naively and left to passes |
| `linalg`, `vector`, Transform | No | No dense tensor algebra, no per-loop tuning |

---

## 3. GPU lowering path

### The `gpu` dialect

- **[V]** Stability warning at the top of the page: "Note: this dialect is more likely to change than others in the near future; use with caution." https://mlir.llvm.org/docs/Dialects/GPU/
- **[V]** Purpose: "middle-level abstractions for launching GPU kernels following a programming model similar to that of CUDA or OpenCL ... It may be targeted, for example, by DSLs using MLIR." https://mlir.llvm.org/docs/Dialects/GPU/
- **[V]** `gpu.launch`: "Launch a kernel on the specified grid of thread blocks. The body of the kernel is defined by the single region that this operation contains." Region arguments are block ids, thread ids, grid and block sizes. https://mlir.llvm.org/docs/Dialects/GPU/
- **[V]** `gpu.module` holds `gpu.func` kernels; `gpu.launch_func` calls one. Also `gpu.thread_id`, `gpu.block_id`, `gpu.block_dim`, `gpu.grid_dim`, `gpu.global_id`, `gpu.alloc`, `gpu.memcpy`, `gpu.printf`. https://mlir.llvm.org/docs/Dialects/GPU/
- **[I]** "One thread per policy" is direct: policy index = `block_id * block_dim + thread_id`, body = the month loop.

### Pipeline to NVIDIA

Documented pipeline **[V]** (https://mlir.llvm.org/docs/Dialects/GPU/, "Compilation overview"):

```
mlir-opt example.mlir --pass-pipeline="builtin.module(
    gpu-kernel-outlining,               # Outline gpu.launch body to a kernel.
    nvvm-attach-target{chip=sm_90 O=3}, # Attach an NVVM target to a gpu.module op.
    gpu.module(convert-gpu-to-nvvm),    # Convert GPU to NVVM.
    gpu-to-llvm,                        # Convert GPU to LLVM.
    gpu-module-to-binary                # Serialize GPU modules to binaries.
)" -o example-nvvm.mlir
mlir-translate example-nvvm.mlir --mlir-to-llvmir -o example.ll
```

- **[V]** One-shot alternative: "The `gpu-lower-to-nvvm-pipeline` compilation pipeline serves as the default way for NVVM target compilation within MLIR ... lowering primary dialects (arith, memref, scf, vector, gpu, and nvgpu) to NVVM target." Example: `-gpu-lower-to-nvvm-pipeline="cubin-chip=sm_90a cubin-features=+ptx80 opt-level=3"`. https://mlir.llvm.org/docs/Dialects/GPU/
- **[V]** It does not find parallelism for you: "This pipeline specifically requires explicitly parallel IR and doesn't do GPU parallelization." https://mlir.llvm.org/docs/Dialects/GPU/
- **[V]** Loop-to-GPU mapping passes exist separately: `-gpu-map-parallel-loops` ("Greedily maps loops to GPU hardware dimensions"), `-convert-parallel-loops-to-gpu`, `-convert-affine-for-to-gpu`. https://mlir.llvm.org/docs/Passes/
- **[V]** `-convert-gpu-to-nvvm` has an option `use-bare-ptr-memref-call-conv`: "Replace memref arguments in GPU functions with bare pointers. All memrefs must have static shape." https://mlir.llvm.org/docs/Passes/

### Serialisation to PTX / cubin: `gpu-module-to-binary`

- **[V]** "This pass searches for all nested GPU modules and serializes the module using the target attributes attached to the module, producing a GPU binary with an object for every target." Formats: `offloading`/`llvm`, `assembly`/`isa`, `binary`/`bin`, `fatbinary`/`fatbin`. Options: `-toolkit` (toolkit path), `-l` (extra files to link), `-opts`, `-format`. https://mlir.llvm.org/docs/Passes/
- **[V]** A module can carry several targets: `gpu.module @kernels [#nvvm.target<chip = "sm_90">, #nvvm.target<chip = "sm_60">]` becomes a `gpu.binary` with one `#gpu.object` each. https://mlir.llvm.org/docs/Dialects/GPU/ ("Module serialization")
- **[V]** PTX to cubin needs NVIDIA's tools: "One key difference is the usage of `ptxas` or the `nvptxcompiler` library for compiling PTX to binary; hence the CUDATollkit is required for generating binaries." https://mlir.llvm.org/deprecation/
- **[V]** In source: the serializer locates `ptxas` and `fatbinary` and runs them as subprocesses, or uses `nvPTXCompilerCreate`/`nvPTXCompilerCompile` when built with `MLIR_ENABLE_NVPTXCOMPILER`. https://github.com/llvm/llvm-project/blob/main/mlir/lib/Target/LLVM/NVVM/Target.cpp ; CMake option text: "Statically link the nvptxlibrary instead of calling ptxas as a subprocess for compiling PTX to cubin", https://github.com/llvm/llvm-project/blob/main/mlir/CMakeLists.txt
- **[V]** libdevice is linked at this stage: the serializer appends `<toolkit>/nvvm/libdevice/libdevice.10.bc`, or uses a copy embedded in the binary when built with `MLIR_NVVM_EMBED_LIBDEVICE`. Same `Target.cpp`.
- **[V]** LLVM must be built with the NVPTX backend: the getting-started cmake line uses `-DLLVM_TARGETS_TO_BUILD="Native;NVPTX;AMDGPU"`. https://mlir.llvm.org/getting_started/
- **[I]** Stopping at `format=assembly` gives PTX text with no CUDA toolkit needed at compile time; the CUDA driver can JIT PTX at load time (`mgpuModuleLoadJIT` exists in the wrapper library for this, see below).

### Runtime wrappers

- **[V]** `-gpu-to-llvm`: "This pass does not generate code to call GPU runtime APIs directly but instead uses a small wrapper library that exports a stable and conveniently typed ABI on top of GPU runtimes such as CUDA or ROCm (HIP)." https://mlir.llvm.org/docs/Passes/
- **[V]** After translation the host code contains calls such as `@mgpuModuleLoad`, `@mgpuModuleGetFunction`, `@mgpuLaunchKernel`, `@mgpuModuleUnload`, with the binary embedded as a global constant and loaded from a global constructor. https://mlir.llvm.org/docs/Dialects/GPU/ ("Offloading LLVM translation")
- **[V]** The CUDA implementation is `mlir/lib/ExecutionEngine/CudaRuntimeWrappers.cpp`: `mgpuModuleLoad` (calls `cuModuleLoadData`), `mgpuModuleLoadJIT` (`cuModuleLoadDataEx`), `mgpuLaunchKernel` (`cuLaunchKernel`), `mgpuMemAlloc`, `mgpuMemcpy`, `mgpuStreamCreate`, `mgpuSetDefaultDevice`, and others. https://github.com/llvm/llvm-project/blob/main/mlir/lib/ExecutionEngine/CudaRuntimeWrappers.cpp
- **[V]** It is built only when `MLIR_ENABLE_CUDA_RUNNER` is on; default is 0. https://github.com/llvm/llvm-project/blob/main/mlir/CMakeLists.txt
- **[I]** The wrapper library lives under `ExecutionEngine` and is built as a test/runner support library. A product would either ship its own equivalent (about a dozen C functions over the CUDA driver API) or skip the host side entirely: take the PTX/cubin bytes and load them from the existing host program (CuPy `RawModule`, Numba, or the driver API). The second option fits a converter that already has host code in several languages.

### Other GPU targets

- **[V]** AMD: `-convert-gpu-to-rocdl`, `-rocdl-attach-target`, `gpu-lower-to-rocdl-pipeline`, `-convert-math-to-rocdl` ("Convert Math dialect to ROCDL library calls"); `MLIR_ENABLE_ROCM_RUNNER`. https://mlir.llvm.org/docs/Passes/ , https://mlir.llvm.org/docs/ReleaseNotes/
- **[V]** SPIR-V: `-convert-gpu-to-spirv`, `-spirv-attach-target`, `-convert-math-to-spirv`, `-convert-gpu-to-llvm-spv` ("Generate LLVM operations to be ingested by a SPIR-V backend"); `MLIR_ENABLE_VULKAN_RUNNER`, `MLIR_ENABLE_SYCL_RUNNER`. https://mlir.llvm.org/docs/Passes/ , https://mlir.llvm.org/docs/Dialects/SPIR-V/
- **[V]** Intel: `-xevm-attach-target`, `-convert-math-to-xevm`, `MLIR_ENABLE_LEVELZERO_RUNNER`. https://mlir.llvm.org/docs/Passes/

### Maths functions

`math` dialect ops include `math.powf`, `math.exp`, `math.log`, `math.expm1`, `math.log1p`, `math.fpowi`, `math.sqrt`. https://mlir.llvm.org/docs/Dialects/MathOps/ **[V]**

On NVPTX **[V]** (`-convert-math-to-nvvm`, "Convert Math dialect to CUDA libdevice calls", https://mlir.llvm.org/docs/Passes/ ; names from https://github.com/llvm/llvm-project/blob/main/mlir/lib/Conversion/MathToNVVM/MathToNVVM.cpp):

| `math` op | f32 | f64 | fast-math f32 variant |
|---|---|---|---|
| `powf` | `__nv_powf` | `__nv_pow` | `__nv_fast_powf` |
| `fpowi` | `__nv_powif` | `__nv_powi` | |
| `exp` | `__nv_expf` | `__nv_exp` | `__nv_fast_expf` |
| `log` | `__nv_logf` | `__nv_log` | `__nv_fast_logf` |
| `expm1` | `__nv_expm1f` | `__nv_expm1` | |
| `log1p` | `__nv_log1pf` | `__nv_log1p` | |
| `sqrt` | `__nv_sqrtf` | `__nv_sqrt` | |

- **[I]** These are the same libdevice routines `nvcc`-compiled CUDA C++ ends up calling, so numerical results for `pow`/`exp`/`log` should match the current CUDA C++ output for the same operation order. Not tested.

On CPU there are three lowerings, and the order in which they run changes the result **[V]**:

- `-convert-math-to-llvm` maps `math.exp`, `math.log`, `math.powf` to LLVM intrinsics (`LLVM::ExpOp`, `LLVM::LogOp`, `LLVM::PowOp`). https://github.com/llvm/llvm-project/blob/main/mlir/lib/Conversion/MathToLLVM/MathToLLVM.cpp
- **Precision trap**: the same pass lowers `math.expm1` as `exp(x) - 1` (pattern `ExpM1OpLowering` builds an `LLVM::ExpOp` then an `LLVM::FSubOp`). With option `approximate-log1p` it lowers `math.log1p` as `log(1 + x)`. Both lose the accuracy near zero that `expm1`/`log1p` exist to give. Same source file.
- `-convert-math-to-libm` ("Convert Math dialect to libm calls") emits calls to `expm1`/`expm1f`, `log1p`/`log1pf`, `pow`/`powf`, `exp`, `log`. https://github.com/llvm/llvm-project/blob/main/mlir/lib/Conversion/MathToLibm/MathToLibm.cpp
- **[I]** For actuarial work (small monthly rates, `expm1`/`log1p` on values near zero) run `convert-math-to-libm` before `convert-math-to-llvm`, and add a regression test on `expm1(1e-10)`.
- **[V]** `-math-expand-ops` rewrites some ops into simpler ones; `-math-uplift-to-fma` fuses `a*b+c` only "if fastmath flags allows it". https://mlir.llvm.org/docs/Passes/
- **[B]** LLVM's `llvm.pow`/`llvm.exp`/`llvm.log` intrinsics become libm calls at code generation on x86-64 unless a vector library is configured.
- **[I]** Bit-for-bit agreement across the five current back ends already depends on each language's libm. An MLIR path would add another variant (LLVM intrinsics + system libm on CPU, libdevice on GPU), not remove one, unless MLIR replaced all of them.

### Maturity of each step

| Step | Status | Evidence |
|---|---|---|
| `gpu` dialect ops | In tree since 2019-2020, still flagged unstable | **[V]** "more likely to change than others" https://mlir.llvm.org/docs/Dialects/GPU/ |
| `gpu-kernel-outlining`, `convert-gpu-to-nvvm` | Long-standing, used by integration tests | **[B]** |
| `gpu-module-to-binary` + target attributes | Introduced in LLVM 17 to replace `gpu-to-cubin` | **[V]** "Deprecation of gpu-to-(cubin\|hsaco) in favor of GPU compilation attributes ... The passes gpu-to-(cubin\|hsaco) will be removed in a future release." listed under LLVM 17, https://mlir.llvm.org/deprecation/ |
| Defaults | Changed in LLVM 21 | **[V]** "The default NVVM target architecture has been changed from sm_50 to sm_75." https://mlir.llvm.org/docs/ReleaseNotes/ |
| Library layout, C API names, Python module paths | Changing on `main` (LLVM 24) | **[V]** "MLIRGPUTransforms no longer links any target dialect or target library ... The C API functions for these passes are renamed ... e.g. `mlirCreateGPUGpuNVVMAttachTarget` is now `mlirCreateGPUNVVMGpuNVVMAttachTarget`." https://mlir.llvm.org/docs/ReleaseNotes/ |
| CUDA runtime wrappers | Off by default, lives in ExecutionEngine | **[V]** `MLIR_ENABLE_CUDA_RUNNER 0`, https://github.com/llvm/llvm-project/blob/main/mlir/CMakeLists.txt |
| Whole release | Not separately qualified | **[V]** "At the moment the MLIR community does not qualify the LLVM release branch specifically, it is a snapshot of the MLIR development at the time of the release." https://mlir.llvm.org/docs/ReleaseNotes/ |

- **[B]** The NVPTX backend in LLVM itself is mature; it is what Numba-CUDA, Julia's CUDA.jl, Rust's nvptx target and Clang's CUDA support use.

---

## 4. CPU path

- **[V]** Two stages: "conversion of the IR to a set of dialects translatable to LLVM IR, for example LLVM Dialect ... ; translation of MLIR dialects to LLVM IR." https://mlir.llvm.org/docs/TargetLLVMIR/
- **[V]** Conversion passes: `-convert-scf-to-cf`, `-convert-arith-to-llvm`, `-convert-math-to-llvm`, `-convert-func-to-llvm`, `-finalize-memref-to-llvm`, `-reconcile-unrealized-casts`, or the umbrella `-convert-to-llvm`; then `mlir-translate --mlir-to-llvmir`. https://mlir.llvm.org/docs/Passes/
- **[V]** A warning in the same document: individual passes are "primarily useful for testing and prototyping, and using the collection of patterns together is highly recommended." https://mlir.llvm.org/docs/TargetLLVMIR/
- **[V]** Calling convention: memrefs become descriptor structs; "it even provides a minimalist support for passing memrefs as bare pointers provided their sizes are known statically and their layout is trivially identity." https://mlir.llvm.org/getting_started/Faq/
- **[V]** JIT: `mlir-runner` ("All the MLIR runners other than `mlir-cpu-runner` have been removed ... it has been renamed to `mlir-runner`", LLVM 20) and the ExecutionEngine, which is also exposed in the C API and Python. https://mlir.llvm.org/docs/ReleaseNotes/
- **Vectorisation**:
  - **[V]** In MLIR: `-affine-super-vectorize`, `transform.structured.vectorize` (linalg only), `-scf-for-loop-specialization` ("Specialize for loops for vectorization"). https://mlir.llvm.org/docs/Passes/ , https://mlir.llvm.org/docs/Dialects/Transform/
  - **[B]** After translation, LLVM's own loop and SLP vectorisers run under `opt -O2/-O3` exactly as for Clang output.
  - **[I]** For this workload the inner (month) loop is a recurrence and cannot be vectorised; vectorising across policies needs if-conversion of the branches and a vector maths library. `affine-super-vectorize` on the policy loop is the only upstream MLIR tool aimed at that, and I have not checked how it copes with `scf.if` and `math` calls in the body.
- **OpenMP**:
  - **[V]** "The `omp` dialect is for representing directives, clauses and other definitions of the OpenMP programming model." Loop wrappers `omp.wsloop`, `omp.simd`, `omp.distribute`, `omp.parallel`, `omp.target`. https://mlir.llvm.org/docs/Dialects/OpenMPDialect/
  - **[V]** `-convert-scf-to-openmp`: "Convert SCF parallel loop to OpenMP parallel + workshare constructs." `-convert-openmp-to-llvm`. https://mlir.llvm.org/docs/Passes/
  - **[V]** Shared with Flang by design: "a language-independent OpenMP dialect could be shared between Fortran and C language frontends." https://arxiv.org/abs/2002.11054 (section 5.3)
  - **[B]** The generated code calls the LLVM OpenMP runtime (`libomp`), which must be shipped.
  - **[V]** An alternative is the `async` dialect (`-async-parallel-for`). https://mlir.llvm.org/docs/Passes/
- **Source output**:
  - **[V]** `emitc`: "Dialect to generate C/C++ from MLIR. ... Those can be translated to C/C++ via the Cpp emitter." Passes `-convert-scf-to-emitc`, `-convert-arith-to-emitc`, `-convert-math-to-emitc`, `-convert-memref-to-emitc`, `-convert-func-to-emitc`, `-convert-to-emitc`. https://mlir.llvm.org/docs/Dialects/EmitC/ , https://mlir.llvm.org/docs/Passes/
  - **[V]** No Rust, Julia or C# emitter appears in the upstream pass list. https://mlir.llvm.org/docs/Passes/
  - **[I]** So MLIR does not replace the Rust/Julia/C# text generators. Those languages would call an MLIR-compiled native library through their C FFI, which changes the product from "generated source you can read and audit" to "a shared library".

---

## 5. Real projects using MLIR for comparable jobs

| Project | What it shows | Source |
|---|---|---|
| Polygeist | A C/C++ front end that emits `scf` and "a set of compilation passes to raise SCF constructs to the Affine dialect". Shows that affine passes are usable on code not written for them, and that raising is a separate research-grade step. Its GPU work fed back upstream: `-gpu-eliminate-barriers` is "Adapted from 'High-Performance GPU-to-CPU Transpilation and Optimization via High-Level Parallel Constructs' ... PPoPP 2023 and implementation in Polygeist". | **[V]** https://polygeist.llvm.org/ ; https://mlir.llvm.org/docs/Passes/ |
| Flang (FIR/HLFIR) | Production Fortran compiler in the LLVM tree. "Its FIR and HLFIR dialects use MLIR to represent, analyze, optimize, and lower Fortran programs before LLVM code generation." Shows MLIR can carry a full language with OpenMP, at the cost of living in the LLVM monorepo so API churn is absorbed in-tree. | **[V]** https://mlir.llvm.org/users/ ; https://flang.llvm.org/docs/HighLevelFIR.html |
| CIRCT | "an (experimental!) effort looking to apply MLIR and the LLVM development methodology to the domain of hardware design tools". Shows MLIR used far from loops and LLVM IR: many custom dialects, Verilog text as output. | **[V]** https://circt.llvm.org/ |
| Mojo | "Its compiler is built with MLIR"; "Mojo leverages LLVM-level dialects for the hardware targets it supports, and it uses other MLIR-based code-generation backends where applicable." A company-scale language built on MLIR by its original authors. | **[V]** https://mlir.llvm.org/users/ ; https://docs.modular.com/mojo/faq/ |
| IREE | "an MLIR-based end-to-end compiler and runtime that lowers Machine Learning (ML) models to a unified IR"; has CUDA and Vulkan back ends. Shows the tensor/`linalg` route, with its own runtime instead of upstream wrappers. | **[V]** https://iree.dev/ |
| Triton | Python DSL for GPU kernels; "Its MLIR-based compiler targets NVIDIA and AMD GPUs". Closest in shape to "Python in, PTX out". Its README shows the maintenance cost: "LLVM does not have a stable API, so the Triton build will not work at an arbitrary LLVM version"; it pins an exact `llvm_hash` and downloads a prebuilt LLVM. | **[V]** https://mlir.llvm.org/users/ ; https://github.com/triton-lang/triton (README) |
| Numba-CUDA-MLIR (NVIDIA) | "Numba-CUDA-MLIR provides a programming model similar to CUDA C++ in Python. It is evolved from Numba-CUDA"; "uses MLIR in its code generation process instead of LLVM IR." Version 0.6.1 on PyPI, 24 Nov 2026, wheels of about 60-65 MB for Linux. Shows NVIDIA itself moving a scalar, one-thread-per-element Python kernel compiler to MLIR, and that MLIR can be shipped inside a pip wheel. Also a practical alternative: emit Python kernels and let it compile them. | **[V]** https://pypi.org/project/numba-cuda-mlir/ ; https://nvidia.github.io/numba-cuda-mlir/latest/ . The numbast docs call its MLIR back end experimental **[S]** https://nvidia.github.io/numbast/latest/numba_cuda_mlir.html |
| Numba-MLIR (Intel) | "a proof-of-concept Numba backend that uses MLIR for CPU and GPU code generation." | **[V]** https://mlir.llvm.org/users/ |
| Open Earth Compiler / stencil dialects | "we develop a prototype compiler and design stencil- and GPU-specific dialects ... two domain-specific optimizations (500 lines of code) realized on top of LLVM's extensible MLIR compiler infrastructure suffice to outperform state-of-the-art solutions." The best published case for a small domain dialect plus the upstream GPU path. | **[V]** Gysi et al., https://arxiv.org/abs/2005.13014 |
| xDSL-based Devito and PSyclone | "We demonstrate the sharing of common components across three distinct HPC stencil-DSL compilers: Devito, PSyclone, and the Open Earth Compiler". Both are Python-hosted DSL compilers that kept their front ends and swapped the back end for xDSL + MLIR. ASPLOS '24. Follow-up: "An MLIR Lowering Pipeline for Stencils at Wafer-Scale", ASPLOS '26. | **[V]** https://arxiv.org/abs/2404.02218 ; https://arxiv.org/abs/2601.17754 |
| Enzyme-MLIR | "EnzymeMLIR exposes first-class forward- and reverse-mode differentiation in MLIR. Projects such as Enzyme-JAX use it." Relevant if sensitivities (Greeks, derivative of reserves to assumptions) are ever wanted from the same IR. | **[V]** https://mlir.llvm.org/users/ ; https://github.com/EnzymeAD/Enzyme-JAX (README) |
| Accera (Microsoft Research) | "a research compiler and Python library ... for scheduling compute-intensive loop nests. It translates programs through MLIR pipelines". | **[V]** https://mlir.llvm.org/users/ |
| ClangIR | "introduces a high-level MLIR representation between Clang's AST and LLVM IR". | **[V]** https://mlir.llvm.org/users/ |

Work on recurrences and dynamic programming, 2024-2026:

- **[V]** ScanWeaver (arXiv, 30 May 2026): "transforms recurrence-based computations into associative scan representations and lowers them end-to-end to executable GPU programs ... elevates this recurrence structure to a first-class compiler abstraction, enabling systematic MLIR-based lowering to compiler-generated Blelloch scan execution on GPUs." Targets *affine* recurrences (`x_t = a_t * x_{t-1} + b_t`). https://arxiv.org/abs/2606.00601 . **[I]** Applicable only where an actuarial cell is affine in its own lag with no branch on the state, e.g. a plain fund roll-forward; floors, caps and lapse logic that depend on `av` break associativity. And with one thread per policy over a few hundred months, parallelising time is not the bottleneck.
- **[V]** GenMLIR (arXiv, 6 Oct 2026): "an MLIR compiler that ... encodes the semi-ring generalized grid update, the algebraic form shared by all-pairs shortest path (APSP) and sequence alignment, as a first-class IR abstraction ... We also characterize precisely which DP recurrences the abstraction admits and which it does not." Targets processing-in-memory hardware. https://arxiv.org/abs/2610.09156
- **[S]** Sundaram, Tariq, Kjolstad, "Compiling Recurrences over Dense and Sparse Arrays" (OOPSLA 2024, DOI 10.1145/3649820): takes recurrence equations plus scheduling commands and generates imperative code; not built on MLIR. Seen only via a search summary. https://par.nsf.gov/servlets/purl/10638158
- **[I]** I found no MLIR dialect, upstream or published, for memoised scalar recurrences of the spreadsheet/actuarial kind. The closest structural matches are the stencil dialects (cells referencing neighbours at fixed offsets) with time as the stencil dimension.

---

## 6. Costs and risks

### API and dialect stability

- **[V]** C++: "MLIR (like LLVM) does not provide any C++ compatibility guarantee, and favor refactoring API liberally to enable upstream development. Downstream users are expected to manage API updates when they pull a new version of MLIR." https://mlir.llvm.org/getting_started/DeveloperGuide/
- **[V]** C API: "Current status: Under development, API unstable, built by default." and "while the C API is expected to be more stable than C++ API, it currently offers no stability guarantees." https://mlir.llvm.org/docs/CAPI/
- **[V]** Releases: "the MLIR community does not qualify the LLVM release branch specifically, it is a snapshot". Release notes are "updated on a best effort basis". https://mlir.llvm.org/docs/ReleaseNotes/
- **[V]** Examples of recent churn a downstream project has had to absorb (https://mlir.llvm.org/deprecation/ , https://mlir.llvm.org/docs/ReleaseNotes/):
  - `builder.create<OpTy>(loc, ...)` deprecated in favour of `OpTy::create(builder, loc, ...)` (touches every line that builds IR in C++).
  - `match`/`rewrite` deprecated in favour of `matchAndRewrite`.
  - `vector.splat` deprecated in favour of `vector.broadcast`.
  - `gpu-to-cubin` replaced by target attributes + `gpu-module-to-binary`.
  - `mlir-cpu-runner` renamed `mlir-runner` (LLVM 20).
  - Default NVVM chip `sm_50` to `sm_75` (LLVM 21).
  - On `main`: GPU pass libraries, C API function names and Python module paths split per target; CMake helper dependencies changed ("This breaks downstream builds that relied on either implicit dependency").
- **[V]** Triton's response is to pin one LLVM commit. https://github.com/triton-lang/triton (README)
- **[V]** The textual format has a versioned bytecode with compatibility support since LLVM 17 ("bytecode serialization with versionning compatibility"). https://mlir.llvm.org/docs/ReleaseNotes/ . **[B]** The compatibility promise applies per dialect and only where a dialect opts in; upstream dialect text syntax does change between releases.
- **[I]** Driving MLIR through text (`mlir-opt` pipelines over generated `.mlir`) decouples from the C++ API but not from op syntax or pass names.

### Build size and build time

- **[V]** Required build: `-DLLVM_ENABLE_PROJECTS=mlir -DLLVM_TARGETS_TO_BUILD="Native;NVPTX;AMDGPU"`, CMake >= 3.31, a C++ toolchain, ninja. https://mlir.llvm.org/getting_started/ ; https://llvm.org/docs/GettingStarted.html ; `cmake_minimum_required(VERSION 3.31.0)` in https://github.com/llvm/llvm-project/blob/main/mlir/CMakeLists.txt
- **[V]** LLVM's own figures (for Debug builds): "An LLVM-only build will need about 1-3 GB of space. A full build of LLVM and Clang will need around 15-20 GB of disk space." Linking "can use lots of memory". https://llvm.org/docs/GettingStarted.html
- **[B]** A Release build of LLVM + MLIR with two or three targets takes roughly 20-60 minutes on a modern 8-16 core machine and several GB of disk. Not measured.
- **[V]** Prebuilt alternatives: apt.llvm.org ships `libmlir-23-dev mlir-23-tools` (and 22, 24 snapshot) for Debian/Ubuntu. https://apt.llvm.org/ . **[B]** I did not check whether those packages enable the Python bindings or the CUDA pieces; `MLIR_ENABLE_BINDINGS_PYTHON` and `MLIR_ENABLE_CUDA_RUNNER` both default to 0 **[V]** (CMakeLists.txt above).
- **[V]** Size when bundled: numba-cuda-mlir wheels are 60-65 MB (Linux), 25-38 MB (Windows). https://pypi.org/project/numba-cuda-mlir/
- **[B]** No official upstream `mlir` wheel on PyPI that I could confirm today; community wheels exist. Unverified.
- Users of the converter would need either that native dependency or a hosted compile step. Today the converter needs only Python.

### C++ requirement

- **[V]** ODS route needs TableGen + C++ + CMake. https://mlir.llvm.org/docs/Tutorials/CreatingADialect/
- **[V]** Python-only routes now exist for dialects, passes and rewrite patterns (section 1), but all upstream transformations and lowerings are C++ and any bug in them is debugged in C++.
- **[I]** A realistic minimum without writing C++: generate `.mlir` text from Python (or use xDSL), run stock `mlir-opt` pipelines. Custom ops would be lowered to upstream dialects in Python before `mlir-opt` sees them, so no dialect needs registering in C++.

### Python bindings

- **[V]** "Current status: Under development and not enabled by default". https://mlir.llvm.org/docs/Bindings/Python/
- **[V]** Build deps: `nanobind>=2.9, <3.0`, `PyYAML`, `typing_extensions`; run deps `numpy>=2.1.0`, `ml_dtypes`. https://github.com/llvm/llvm-project/blob/main/mlir/python/requirements.txt
- **[V]** They layer on the C API ("The Python APIs should seek to layer on top of the C-API to the degree possible"), so they inherit its "no stability guarantees". https://mlir.llvm.org/docs/Bindings/Python/ ; https://mlir.llvm.org/docs/CAPI/
- **[V]** Coverage is broad: IR construction, pass manager with pipeline strings, generated per-dialect op wrappers, execution engine, Python-defined dialects/passes/patterns, free-threading support. Same page.
- **[V]** On `main` the GPU target passes moved: "The passes of a target are registered by importing `mlir.dialects.gpu.passes.<target>` (nvvm, rocdl, spirv or xevm)." https://mlir.llvm.org/docs/ReleaseNotes/

### Documentation quality

- **[V]** Reference docs for dialects and passes are generated from ODS and are complete for op syntax. Tutorials exist: Toy (https://mlir.llvm.org/docs/Tutorials/Toy/), Creating a Dialect, Transform dialect, mlir-opt (https://mlir.llvm.org/docs/Tutorials/MlirOpt/).
- **[V]** Gaps seen today: the release notes page has entries for LLVM 17, 18, 20, 21 and 24 but none for 19, 22 or 23. LLVM's own 22.1.0 and 23.1.0 release notes contain no MLIR section (grep for "mlir" returns nothing). https://mlir.llvm.org/docs/ReleaseNotes/ ; https://releases.llvm.org/22.1.0/docs/ReleaseNotes.html ; https://releases.llvm.org/23.1.0/docs/ReleaseNotes.html
- **[V]** The website tracks `main` only; there are no per-release doc snapshots on mlir.llvm.org (the release-notes page already describes LLVM 24).
- **[B]** End-to-end recipes ("scalar kernel in, cubin out, called from my host program") are thin; most people learn from the integration tests under `mlir/test/Integration/GPU/CUDA`. The pass that fails a pipeline is often found by trial.

### Debugging

- **[V]** "There's no silver bullet for debugging the compilation process." Tools: `-mlir-print-ir-before-all`, `-mlir-print-ir-after-failure`, `-mlir-print-op-generic`, `-debug-only=dialect-conversion` ("prints an exceedingly useful trace"), `-mlir-print-stacktrace-on-diagnostic`, crash reproducers, `--verify-each=0`. https://mlir.llvm.org/getting_started/Debugging/
- **[V]** The verifier runs between passes and catches malformed IR early; Actions (LLVM 17) allow tracing or skipping individual transformations. https://mlir.llvm.org/docs/ReleaseNotes/
- **[B]** `-debug-only` needs an assertions-enabled build of LLVM, which distro packages usually are not.
- **[I]** Compared with emitted source text: today a wrong result can be found by reading the generated C or CUDA file and stepping through it in a normal debugger. With MLIR the artefact is IR, then PTX; source-level debugging of the generated kernel needs debug-info plumbing through every lowering. For an actuarial tool where auditors may want to read the generated code, readable source is a feature that MLIR removes (except through `emitc`).

### Fit, summarised

| | Emit source text (now) | MLIR |
|---|---|---|
| Targets | C/C++, Rust, Julia, C#, CUDA C++ | Native object code, PTX/cubin, AMDGPU, SPIR-V; C/C++ text via `emitc`. No Rust/Julia/C# text |
| Optimiser | Each target's compiler (`gcc`/`clang`, `rustc`, Julia, .NET JIT, `nvcc`) | LLVM `-O3`, plus MLIR passes that mostly do not apply here |
| Install footprint | Python only; user brings a compiler | LLVM/MLIR build or about 60 MB bundled; CUDA toolkit for cubin |
| Upkeep | Five small generators | One lowering, re-validated at each LLVM upgrade |
| Audit / debugging | Read the generated file | Read IR; PTX on GPU |
| New GPU vendors | Write another generator (HIP, SYCL) | Mostly switch target attribute |

- **[I]** The strongest argument for MLIR here is the last row plus removing `nvcc` from the user's toolchain. The strongest argument against is that the workload's hard part (the schedule) is already solved in 2,800 lines, and the downstream compilers already do the scalar optimisation.

---

## 7. Current status

- **[V]** Latest LLVM release: **23.1.7**, announced 2 Dec 2026. LLVM 23.1.0 was announced 26 Aug 2026 (branch 14 Jul 2026; rc1 23 Jul). https://discourse.llvm.org/tag/release (topics "LLVM 23.1.7 Released!", "LLVM 23.1.0 Released!", "LLVM 23.x has branched")
- **[V]** Previous series: 22.1.0 on 24 Feb 2026; last seen point release 22.1.8 on 16 Jun 2026. Same listing.
- **[V]** `main` is LLVM 24 development; apt.llvm.org already offers `libmlir-24-dev`. https://apt.llvm.org/
- **[B]** By the usual six-month cadence LLVM 24.1.0 would be due around February-March 2027.

Notable MLIR changes in the last two releases (22 and 23):

- **Not verifiable from primary sources.** The MLIR release-notes page has no LLVM 22 or LLVM 23 section, and the LLVM 22.1.0 / 23.1.0 release notes do not mention MLIR **[V]**. LLVM 23's notes do have a "Changes to the NVPTX Backend" section, which I did not read in detail. https://releases.llvm.org/23.1.0/docs/ReleaseNotes.html
- What the primary sources do record around those releases:
  - **[V]** LLVM 21: default NVVM chip `sm_50` to `sm_75` ("the oldest GPU variant compatible with the widest range of recent major CUDA Toolkit versions (11/12/13)"). https://mlir.llvm.org/docs/ReleaseNotes/
  - **[V]** Currently deprecated (release of introduction not stated on the page): `builder.create<OpTy>` in favour of `OpTy::create`; `match`/`rewrite` in favour of `matchAndRewrite`; `vector.splat` in favour of `vector.broadcast`. https://mlir.llvm.org/deprecation/
  - **[V]** Present on `main` today, so in 23 or 24: Python-defined dialects/passes/patterns (`mlir.dialects.ext`), free-threaded Python support, nanobind-based bindings, XeVM (Intel GPU) target and `convert-math-to-xevm`, `-convert-math-to-nvvm` as a standalone pass, cluster-launch ops in `gpu` (`gpu.cluster_id`, `mgpuLaunchClusterKernel`), `-raise-scf-to-affine`, `-convert-arith-to-apfloat`, a WebAssembly raising pass (`-raise-wasm-mlir`). https://mlir.llvm.org/docs/Passes/ ; https://mlir.llvm.org/docs/Bindings/Python/ ; https://mlir.llvm.org/docs/Dialects/GPU/ . Which of 22, 23 or 24 each landed in: **not verified**.
  - **[V]** Coming in LLVM 24: GPU transform libraries split per target with renamed C API and Python modules; AMDGPU `chipset` option replaced by `arch`; strict property assembly formats by default; CMake generated-header dependency changes that "break downstream builds"; context locking without parallel execution; ExecutionEngine C API no longer registers the OpenMP translation. https://mlir.llvm.org/docs/ReleaseNotes/

---

## Things I could not verify

- Whether `affine-loop-fusion` + `affine-scalrep` actually reduce a naive per-cell array lowering to the ring-buffer schedule for lags greater than one and branchy bodies. Needs an experiment with `mlir-opt`.
- Numerical agreement of libdevice `__nv_pow`/`__nv_exp`/`__nv_log` results between MLIR-generated PTX and `nvcc`-compiled CUDA C++.
- Build time and disk size of a Release LLVM+MLIR+NVPTX build (figures above are background estimates).
- Whether distro/apt MLIR packages include Python bindings or CUDA support.
- Existence of an official upstream MLIR wheel on PyPI.
- Which LLVM release (22, 23 or 24) introduced each recent feature listed in section 7.
- Enzyme's own site (enzyme.mit.edu) failed to download; Enzyme-MLIR facts come from the MLIR users page and the Enzyme-JAX README.
- Flang's HLFIR page was fetched but only skimmed; the one-line description is from the MLIR users page.
- The Sundaram et al. recurrences paper and the numbast "experimental" remark were seen only in search summaries.

## Downloads

Fetched pages and source files are in `/tmp/claude-0/-home-user/687cf214-ce05-5b50-a39b-63c0d5b33c69/scratchpad/loopres/mlir/` (HTML, text conversions under `txt/`, LLVM source excerpts under `src/`). Treated as untrusted data; nothing was executed from them.
