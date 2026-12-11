# Prompt: actuarial platform architecture and technology selection

## 1. Your assignment

Act as a senior actuarial systems architect, numerical computing specialist, compiler engineer and independent technical reviewer. Help me select the architecture, programming technologies and deployment model for a general-purpose life insurance and reinsurance actuarial platform. Treat this document as a handover of the investigation already performed, not as a specification of decisions already made.

Your task is to challenge the findings, close the material evidence gaps, compare credible alternatives on a consistent basis and develop a decision process backed by reproducible prototypes and benchmarks. Do not simply endorse the preliminary preferences below. Separate established evidence, vendor claims, engineering hypotheses, measured results and recommendations. Use primary sources, inspect source code where available, and give exact references. Verify dates, current versions, licensing, hardware support and deployment capabilities before relying on them. If a source cannot be obtained, state the limitation rather than filling gaps with conjecture.

**Do not optimise for availability of human developers or size of the programming-language talent pool.** Assume AI-assisted development is the normal development process. Still evaluate intrinsic complexity, documentation quality, AI/toolchain support, maintainability, testing, debugging, security, licensing, ecosystem completeness and long-term operational risks. Do not prescribe one language for the entire platform. Consider combinations of technologies and compare them against the simplest viable single-language approach.

The immediate objective is an informed platform choice, not a commercial vendor purchase recommendation. Commercial systems are important architectural references and possible alternatives, but the main interest is in designing or extending a reusable, programmable platform with efficient native computation.

## 2. Intended scope and background

The platform should be suitable for:

- Seriatim and aggregated life insurance, annuity and reinsurance cash-flow projections; deterministic and stochastic valuation, pricing, planning, capital and financial reporting.
- Flexible product formulas, reusable components, model composition and inheritance, product variations, dynamic configuration and policy-level assumptions.
- Fixed and floating bonds in multiple currencies, interest-rate swaps, FX forwards and swaps, ABS tranches with amortisation/prepayment, and other assets and derivatives over time.
- Asset-liability management (ALM): typically monthly projections with portfolio-level interactions, cash management, management actions, dynamic holdings, rebalancing and reinvestment; potentially annual rebalancing.
- Economic scenarios with a consistent representation of interest-rate curves by currency, FX spot, cross-currency basis and credit spreads; ability to apply market and actuarial shocks.
- Market value, cash flows, DV01, KRD, CS01 and other sensitivities; multiple requested outputs sharing intermediate computations where feasible.
- Bermuda EBS BEL and capital calculations, including nested projections, scenario-dependent opening states, disposable inner projection contexts and predefined management strategies; verify applicable regulatory requirements separately and do not assume a fixed number of scenarios for every use case.
- Portfolio optimisation with configurable objectives and constraints, an extensible mandate layer, warm starts, turnover/carry objectives, bucketed cash flows and solver integration. Evaluate when optimisation belongs outside rather than inside the projection loop; distinguish predefined strategy execution from dynamic optimisation.
- Interactive model development, formula-level inspection, rapid prototyping and debugging, as well as production-scale runs, automation, reproducibility, governance, data handling and interactive dashboards.
- CPU and GPU execution where appropriate, from a single policy valuation to very large nested stochastic workloads. Strong CPU efficiency remains mandatory; GPU execution should be workload-dependent.
- Deployable native executables or libraries, with particular attention to distribution size, startup latency, portability, dependencies and actual standalone/offline operation. Packaging that merely bundles and extracts an interpreter at startup is not equivalent to a genuinely compact native executable.

### Existing work to build on, not assume as a constraint

Previous work has focused on modelx, modelx-cython and lifelib, including a generic recursive compiler, native performance, Python fallback, reusable formula spaces and an asset/ALM library. The existing approach defines parameterised cells and spaces with dependencies and caching. Relevant design preferences and experiments include:

- One cell should have one effective return type; resolve effective formulas, links and configuration when compiling or creating a context where practical.
- Preserve useful space references, inheritance and model composition without requiring repeated textual domain lookup in hot paths.
- Prefer a single coherent cache, avoid unexpected internal state mutation, and support selective release of intermediate values (`collect()` or equivalent). Do not make unbounded memoisation mandatory in production.
- Python-only functions should be supported through an explicit fallback/interface where necessary, with overhead measured; previous concepts used compiled cache wrappers around Python calls on misses.
- Bulk export of results should avoid scalar crossings of the Python/native boundary. Benchmark end-to-end DataFrame creation separately from kernel performance.
- Reuse independent assumptions and projection states across policies, scenarios and shocks when valid. Test nested `BEL(s,t)` / `Portfolio(s1,t1)` style calculations, including extraction of the closing state from an inner context and immediate reclamation of that context.
- A prior handwritten C comparison on Cash Value ME suggested a roughly 3x speed gap against generated code in a particular experiment. Prior MYGA/DV01 experiments showed significant nested-versus-standalone overhead. These are **historical project observations, not verified current benchmarks**. Recover the actual code, revisions, settings and logs before drawing quantitative conclusions. Optimise both handwritten and generated implementations fairly (including inlining flags such as `--param=inline-unit-growth=200` where applicable).
- Existing candidate benchmark models include BasicTerm SC, Cash Value ME, MYGA, US VA, other lifelib SEC models, DV01/KRD/CS01 and nested valuation/ALM workloads.
- Investigate whether the existing modelx-based approach can be improved or whether a native-language framework or another modelling abstraction substantially reduces the need for a bespoke compiler. Existing work is useful evidence, not a sunk-cost argument for retention.

Public starting points: [modelx](https://github.com/fumitoh/modelx), [modelx-cython](https://github.com/fumitoh/modelx-cython), [lifelib](https://github.com/lifelib-dev/lifelib), [lifelib documentation](https://lifelib.io/). The prior benchmark toolkit and local prototypes may be private or unavailable in a new session; do not claim access without checking.

## 3. Separate the actual platform decisions

Do not equate a platform with a programming language. Evaluate each of these logical responsibilities and decide which should share a technology, process or deployment unit:

| Component | Scope |
|---|---|
| Data management | Ingestion, model-point preparation, validation, schemas, transformations, data lineage |
| Assumptions | Tables, calibration, basis selection, overrides, versioning and effective dates |
| Scenarios | Generation, import, storage, shocks, curve construction, random numbers, path reuse |
| Model authoring/framework | Formulas, dependencies, types, dimensions, composition, inheritance and introspection |
| Liability library | Policy/product cash flows, reserves, reinsurance and valuation |
| Asset library | Securities, derivatives, market data, cash flows, prices, risks |
| Portfolio/ALM | Portfolio state, management actions, reinvestment, hedging, rebalancing, optimisation |
| Calculation engine | Scheduling/evaluation, caching, memory, compilation, numerical methods, solvers |
| Execution runtime | CPU/GPU backends, batching, parallelism, device transfers, distributed workers |
| Run orchestration | Run configurations, job DAGs, scheduling, dependencies, failures, retries and resource controls |
| Results management | Selection, aggregation, export, storage, comparison, reconciliation and audit |
| Application/governance | APIs, model editor, notebooks, dashboards, validation, approval, versioning and access control |

These are logical modules, not a requirement to build microservices. Compare a modular monolith, library-oriented architecture, hybrid compiled worker model and distributed production architecture. Avoid premature infrastructure or compiler complexity. Treat model semantics, model authoring syntax, numerical representation, compiler/backend, data storage and UI as separable decisions where this helps.

A possible reference architecture (hypothesis, not an approved design):

```text
Interactive development / notebooks / dashboards / API
                       |
Run definitions, orchestration, governance and reproducibility
                       |
Liabilities | Assets | Portfolio/ALM | Valuation/Capital
                       |
Common model framework: types, context, formulas, state, composition
                       |
Planning / specialisation / compilation / output and memory selection
                       |
Interactive evaluation | Native CPU/SIMD | GPU kernels
                       |
Runtime: batching, memory, parallel execution, distribution

Shared typed data interfaces: policies, assumptions, scenarios, assets, results
```

## 4. Commercial architecture evidence and lessons

The following findings were collected in previous research, primarily from vendor documents, presentations and public case studies. They are useful architectural precedents, **not independently validated vendor benchmarks or proof of undocumented internals**. Reopen the original sources before quoting numbers or asserting contemporary capabilities. Historic architecture descriptions may not describe the latest product.

### Aon PathWise

- GPU-first life actuarial modelling platform, supporting liabilities, assets, nested stochastic simulations, economic scenarios, ALM, dynamic hedging, automation and analytics. Publicly reported clients include large life insurers.
- Historical 2013 presentation describes Modeling Studio, generation/compilation of C++ GPU code, compiled model libraries, GPU Coordinator/grid, Python scripting and Analytics Studio. This is evidence for a domain-oriented modelling front end, native computational backend and separate scripting/analytics layer.
- July 2025 presentation identifies optimisations involving inforce variation (reported 3–20x), enhanced Monte Carlo (3–80x), projection/results redesign (2–5x) and multi-session execution (up to 5x). These are workload-specific reported ranges, not additive or independently benchmarked. Verify baseline and definitions.
- Parallel dimensions can include scenarios, policies and shocks; requesting multiple results in one session and using saved outer projection states may avoid redundant work.
- Unknown: exact current IR/compiler, how arbitrary recursion is handled, FP32/FP64 policies, cache/memory planning, support for custom GPU functions and solvers, compiled-model portability.

### FIS Prophet / Insurance Risk Suite

- Public case study documents CPU/AVX and GPU execution via looped modules, vectorisation, batches and memory management. The key lesson is that an existing scalar model may need restructuring rather than simply being recompiled for GPU.
- Critical illness case (60 products, 900k model points): reported 85% runtime and 95% compute-cost reduction from CPU/AVX optimisation; GPU preparation overhead made hybrid execution slower overall in that case. This illustrates the importance of end-to-end cost and strong CPU baselines.
- Annuity Solvency II case (232k model points, 2,500 scenarios): reported roughly 60–75% improvements in runtime/compute cost with GPU testing; check exact metric definitions.
- Unit-linked guarantees case: previous review described a target workload of 140k model points and 32k simulations, with reduced test of 10k points and 16k simulations reporting around 97% improvement in runtime and cost. GPU capacity constrained T4 scaling relative to A100. Recheck workload, configuration, precision and baselines in the original case study.
- Separate data preparation, scenario/table access, projection kernels, data transfer, memory allocation, output aggregation and run management. Identify where the same work can be vectorised on CPU and GPU.
- Commercial components include Model Developer, actuarial libraries, Enterprise Manager, assumptions/results/data infrastructure. Verify exact current names and relationships.

### WTW RiskAgility Financial Modeller (RiskAgility FM)

- Public technical documentation describes Code Manager, Input Manager, Run Manager and Output Manager. It supports actuarial model objects, native C++ code, reusable components, embedded projections and external libraries.
- WTW announced GPU support for its Gen-2 engine on June 30, 2026 in prior research; vGrid provides scalable execution. Verify current release details and restrictions. CPU and GPU should be treated as complementary execution choices.
- Prior research cited up to 100x compute-cost saving in some initial tests and a November 2025 analysis in which GPU costs ranged from roughly 0.1x to 10x CPU grid costs depending on workload. These are conditional vendor figures, not general speedup guarantees; locate and check the exact publications before relying on them.
- Design lesson: keep code, inputs, run configuration and output selection independently reusable; support external native libraries without binding all workflows to a single hardware backend.

### StrinGaze

- CPU-focused actuarial compiler vendor describing Dynamic Compilation, OmniGraph dependency analysis and Core Affinity architecture. Claims up to 21x performance versus incumbent systems; baseline and methodology need verification.
- Public architecture separates modelling/computation from storage and describes projection versus upper-level accounting aggregation (e.g. IFRS 17 contract-group/CSM calculations).
- Hypotheses inspired by this architecture: eliminate repeated scenario-independent or policy-independent work; share formula implementations; plan caches and memory lifetimes; exploit CPU locality and dependency-aware scheduling. These are proposed techniques, not established implementation details of StrinGaze.

### Green13 Solutions Iris

- Vendor describes a low-code actuarial platform with CPU AVX, GPU and distributed/grid execution, common seriatim and ALM modelling, web-based workflow and integration. Investigate whether the same model actually runs unchanged across devices and what code/precision restrictions apply. Previous vendor claims included 70+ clients across 26 countries; client count is not a material selection criterion and should be rechecked if used.

### Milliman Booster-FMS

- A separate product from Integrate/MG-ALFA. Launched in South Korea in 2017 with reported GPU acceleration. Current documentation reviewed previously describes VBA/SQL modelling, proprietary transpilation into optimised C++, and parallel execution across model points and scenarios.
- Historical GPU support is not sufficient to establish current GPU capability; verify directly. Useful precedent for source-to-source compilation, common modelling for pricing/valuation/ALM and database integration.

### KIDI ARK

- Korea Insurance Development Institute actuarial platform; public reporting describes CPU/GPU parallel computation, ARK Package for projection/modelling and ARK Portal for assumptions, pricing and accounting analysis. Nine Korean insurers reportedly used it as of January 2024. Verify original report and current status; implementation detail is limited.

### Other vendors and architecture references

| Vendor/platform | Key lesson / investigation angle | GPU projection status from prior research |
|---|---|---|
| Moody's AXIS / AXIS Cloud | Product-specific modules, FormulaLink, DataLink, EnterpriseLink, GridLink; separation of modelling, data and enterprise execution | Unverified |
| Milliman Integrate (MG-ALFA lineage) | Base calculation engine plus cloud, governance and automation layers; staged platform development | Unverified |
| RNA Analytics R3S (Algo Financial Modeler lineage) | Modeler, reusable calculations, central execution, toolkit, dashboards, workflow and risk infrastructure | Unverified |
| Akur8 Life / Slope | Cloud-native model authoring, ALM, integrated data, reporting and workflow; acquisition of Slope reported March 2026, verify | Unverified |
| Montoux | Cloud actuarial modelling/automation, ingestion, transformation and reporting | Unverified |
| Actura | Formula-based modelling plus external computational modules (Python, R, C++, JS reportedly supported), dependency visualisation and versioned execution | Unverified |
| Milliman Opensource Platform System | Production infrastructure for existing Python models, deployment, execution, workflows and governance without requiring proprietary modelling language | Unverified |
| Data Symphony | Shared projection platform exposed through Excel, web and API interfaces | Unverified |
| Addactis | Modular actuarial applications and orchestration | Unverified |

Cloud execution, fast computation or use of GPU for ML/scenario generation does not by itself establish GPU execution of actuarial cash-flow projections. Seek further vendors, especially those exposing concrete information on GPU kernels, formula compilation or general-purpose extensibility. Distinguish commercial availability, historical prototypes, current production products and announced future features.

## 5. Open-source and research architecture evidence

### modelx/lifelib, Cashflower, JuliaActuary and Actulus

- **modelx/lifelib:** parameterised cells and spaces; demand-driven recursive evaluation, dependency tracking, caching, interactive exploration and reuse; an attractive starting point for formula-driven models. Examine native compiler and runtime performance, semantics and limitations directly.
- **Cashflower:** time-indexed calculation variables with dependency analysis and scheduled evaluation, including groups of time-dependent variables. A useful contrast with demand-driven evaluation. Inspect implementation to understand dependency extraction, time loops and multiprocessing.
- **JuliaActuary:** composable financial/actuarial mathematics and typed functions, rather than a complete formula-engine/enterprise platform. Useful candidate ecosystem for liabilities, curves, scenarios, assets and numerical methods.
- **Actulus / QuantAlea:** historical research involving a declarative Actulus Modeling Language, continuous-time Markov models, F# and Alea GPU. Product definitions separated from numerical algorithms and generated GPU kernels; reported 30–65x acceleration on the tested workloads against a single-threaded CPU baseline. Current commercial availability unknown. A state/transition DSL can be elegant for standard products but may be too restrictive for arbitrary reinsurance, portfolio interactions and management actions.
- Other small open-source GPU projects previously identified: fastcashflow (Python/Numba/NumPy, projections and optional GPU, streaming large portfolios), Proteus Actuarial Library (CuPy, stochastic financial/capital modelling), ULP Model Torch (PyTorch, vectorised universal life). Verify repository maturity, licensing, backend claims, tests, scope and maintenance; do not treat them as enterprise-equivalent.

### JuliaActuary nested stochastic VA study (July 31, 2026, per prior research)

A particularly important reported benchmark reproduces a Society of Actuaries 2021 nested stochastic modelling problem. It uses approximately 190,000 policies, 1,000 outer scenarios, 500 inner scenarios and 120 quarterly valuation points: 11.4 trillion potential policy-path valuation combinations before shortened maturities/horizons.

| Implementation | Reported full workload runtime |
|---|---:|
| Original SOA estimate | ~560 days |
| NumPy | ~10 months |
| CuPy on H100 | ~17 days |
| Fused Julia on laptop CPU | ~3 days |
| Fused Julia on H100 | 24.8 minutes |

The previous review reported that the final H100 full-workload figure was directly measured while the others were extrapolated/estimated. Verify source and methodology; these are not equivalent measured head-to-head timings. The full H100 run reportedly uses FP32 and a smaller-block FP64 validation found a discrepancy around 7.2e-7 under the author's metric. Check the exact error metric, precision of intermediates and outputs, and whether the model's semantics are appropriate for production. Do not infer FP32 is acceptable for sensitive liability or risk calculations.

The important performance mechanisms are compact persistent state, fused loops within kernels, restarting inner valuations from outer state snapshots, grouping by maturity to reduce divergent work, and GPU-side reductions before host transfer. The kernel reportedly also supports KernelAbstractions' CPU backend. Reproduce this benchmark and compare against equivalent fused C++/CUDA, Julia, Numba, Mojo and other viable implementations—not against only unfused NumPy/CuPy arrays. Investigate whether the same state-based optimisations can be generated from a flexible actuarial model framework.

### Milliman GPU and Julia research (February/March 2026)

Prior review recorded the following reported GPU runtimes on RTX 5090 (March 3, 2026 paper, Figure 4):

| Technology | 100k policies | 250k policies | 1m policies |
|---|---:|---:|---:|
| Mojo | 0.221 s | 1.103 s | 2.207 s |
| Julia | 0.429 s | 2.074 s | 4.127 s |
| Python / Numba CUDA | 0.783 s | 3.915 s | 7.825 s |

At 1m policies, these imply Mojo ~1.87x faster than Julia and ~3.55x faster than Numba, for that specific workload. The Mojo implementation reportedly needed more adaptation. **Recheck the original figure, policy counts, units, hardware, precision, outputs, implementation differences and timing boundaries**; unusual scaling and different implementations should not be interpreted as intrinsic language differences. Include compilation, transfers and aggregation as separate measurements. The same paper reportedly illustrates ALM modelling via Julia multiple dispatch; investigate the actual code and maintainability implications.

## 6. Competing calculation and modelling architectures

Evaluate these independently from programming-language choice. Consider hybrids and identify the cost of providing the same semantics in each.

| Approach | Advantages | Difficulties / limitations |
|---|---|---|
| A. Demand-driven recursive formulas (modelx style) | Natural actuarial definitions, arbitrary requested cells, interactive introspection, dynamic composition, caching | Cache lookup overhead, memory blowup, runtime dependency resolution, recursion depth, harder GPU mapping |
| B. Statically/partially scheduled formula graph | Preserve formula authoring; specialise dependencies; eliminate dead calculations; plan memory; SIMD/GPU execution | Dynamic indices, branch-dependent references, nested contexts, mutually dependent time variables and solvers complicate analysis; compiler complexity |
| C. Explicit state-transition kernels | Compact rolling state, loop fusion, high CPU/GPU throughput, easy outer-state snapshots, predictable memory | Requires explicit state and ordering; arbitrary retrospective/future queries may need additional passes, checkpoints, or retained results |
| D. Tensor/array computation (JAX, PyTorch etc.) | Vectorisation, batching, automatic differentiation, graph transforms, accelerator ecosystem | Irregular control flow, heterogeneous products/assets, changing portfolio sizes, dynamic dependencies and large intermediates |
| E. Declarative domain-specific contracts (Actulus style) | Clear semantics, specialised algorithm generation, independent hardware backends | Risk of restricting non-standard actuarial logic; complex DSL/compiler maintenance |
| F. Direct general-purpose typed code | Use existing language compiler, optimise manually, integrate mature libraries, avoid building custom compiler | May sacrifice spreadsheet-like formula semantics, automatic inspection and reusable output selection; performance depends on coding patterns |

Example formula authoring to preserve if practical:

```python
def account_value(t):
    if t == 0:
        return initial_account_value()
    return account_value(t-1) + premium(t) + investment_income(t) - withdrawal(t)

def present_value(t):
    if t == maturity():
        return 0
    return (cashflow(t+1) + present_value(t+1)) * discount_factor(t)
```

This illustrates both forward and backward time dependencies. A simple rolling state is not always sufficient for a model with mixed-direction dependencies, arbitrary time references, policy/portfolio interactions, global constraints and iterative solvers. Explicitly test these cases, rather than assuming all recursion can be mechanically converted into one loop. Investigate staged computations, partial static scheduling, checkpointing, dependency/liveness analysis, typed contexts, separate forward/backward passes, and escape hatches for unsupported functions.

A promising hypothesis is common authoring semantics with interactive demand-driven evaluation and an optional production execution plan that specialises suitable subgraphs into native CPU or fused GPU kernels. Compare this with the simpler alternative of using ordinary typed Julia/C++/C#/Rust functions and explicit state transitions, with only thin framework abstractions. Do not assume a compiler/IR must be built if existing compiler capabilities suffice.

## 7. Candidate programming platforms and relevant ecosystems

Retain all candidates below, then eliminate only with evidence or mandatory gate failures. Compare current stable releases and near-term experimental options separately. Verify capabilities from official documentation and small actual builds.

| Candidate | Main strengths to investigate | Main concerns to investigate |
|---|---|---|
| Julia | Multiple dispatch, JIT/native numerical code, metaprogramming, interactive REPL/notebooks, GPU kernels, scientific libraries | Cold start and compile latency, type stability, GPU restrictions, executable size/dependencies, debugging and native deployment |
| C/C++ + CUDA | Native performance ceiling, fine-grained hardware/memory control, mature financial libraries, portable ABI options | Generic framework/DSL complexity, memory safety, interactive development, build complexity |
| Rust | Memory safety, typed native execution, compact binaries, strong data/infrastructure ecosystem, FFI | Actuarial/quant ecosystem gaps, maturity of native GPU compiler tooling, dynamic model authoring and interactive experience |
| .NET / C# | Mature typed runtime, Native AOT, application/web ecosystem, ILGPU, debugging and tooling | GPU feature parity, AOT restrictions, performance of framework abstractions, deployment dependencies |
| Python / Cython | Existing modelx ecosystem, rapid development, mature finance/data libraries, native C/C++ integration | Generic compiler overhead, GPU backend required separately, Python boundary overhead, packaging/startup |
| Python / Numba | JIT native numerical code and CUDA kernels, familiar Python syntax | Subset restrictions, compilation latency, object/recursion limits, current NVIDIA numba-cuda transition and support |
| JAX | JIT, vmap, scan, autodiff, XLA and GPU acceleration | Tracing/static shapes, dynamic heterogeneous structures, default 32-bit mode, compile latency and deployment |
| Mojo | CPU/GPU programming, explicit memory and compile-time specialisation, published actuarial benchmark | Rapidly evolving language/toolchain, compatibility, ecosystem/interoperability, licensing, deployment and long-term stability |
| Codon | Python-like ahead-of-time native compilation, CUDA support | Python subset and library compatibility, licensing, supported environments, GPU constraints and maintainability |
| Zig | Native build/deployment control, C ABI interoperability, compact executables | Native GPU and actuarial ecosystem, interactive development, implementation burden |
| PyPy | Potential acceleration of pure-Python interactive/recursive code, existing Python ecosystem | Native-extension compatibility, GPU suitability and AOT/deployment; compare with CPython/Numba/Cython on actual models |

Also consider whether emerging technologies such as OpenXLA/MLIR, LLVM, Enzyme or existing C++ portability frameworks (Kokkos, SYCL, HIP) could reduce custom backend work. These are possible infrastructure components, not complete actuarial platforms.

### Julia ecosystem to assess

- Actuarial/financial: LifeContingencies, MortalityTables, FinanceCore, FinanceModels, ActuaryUtilities, EconomicScenarioGenerators; identify current maturity, supported asset types, curve building, pricing conventions, derivatives, stochastic simulation and regulatory suitability.
- Optimisation: JuMP, HiGHS, Ipopt, potentially OSQP and other solvers.
- Numerical computing: DifferentialEquations, ForwardDiff, Enzyme; check GPU compatibility by workload.
- GPU: CUDA.jl, KernelAbstractions.jl, AMDGPU.jl; statically resolvable calls, GPU-compatible types, allocation/control-flow limits and CPU/GPU portability.
- Data: DataFrames, Arrow, CSV, DuckDB, Parquet integrations.
- Interactive/application: REPL, Pluto, IJulia, Genie, Makie, PlotlyJS; interoperability with Python web/UI tools if useful.
- Deployment: PackageCompiler creates relocatable application bundles; JuliaC was reported to support native executable/shared-library creation and trimming on Julia 1.12+ (verify current status and restrictions). StaticCompiler is an additional experimental option to evaluate for constrained pure code. Distinguish native machine code from standalone runtime-free binaries. Measure real applications, not only hello-world. Dynamic dispatch and ordinary CPU packages are not automatically GPU-compatible.

### C++ / CUDA ecosystem to assess

QuantLib for asset valuation and curves; Eigen, BLAS, Boost.Math for numerical work; HiGHS, OSQP, Ipopt for optimisation; OpenMP, oneTBB and SIMD for CPU; CUDA/HIP/SYCL/Kokkos for GPU; Arrow/DuckDB/Parquet for data; pybind11/nanobind for Python integration; native executables/shared libraries. Test QuantLib interoperability at realistic batch sizes, and recognise that standard CPU library calls generally cannot execute directly in GPU device kernels.

### Rust ecosystem to assess

Typed runtimes, concurrency, data/Arrow/Polars, FFI with native financial and solver libraries, deployment. NVIDIA's CUDA Rust development was identified in previous research as a 2026 announcement with continued maturation into 2027; verify actual stable availability, hardware targets, toolchain restrictions and support. Compare Rust host/runtime plus C++/CUDA kernels with a pure-Rust route. Evaluate FP64, device code features and build reproducibility.

### .NET ecosystem to assess

C# / .NET JIT and Native AOT, ILGPU and external CUDA libraries, QLNet/QuantLib interoperability, .NET Interactive, ASP.NET Core/Blazor, worker services, Arrow/data access and solver bindings. Test whether common model code is compatible with GPU kernels and AOT rather than assuming all .NET features work.

### Python, Mojo, Codon and JAX ecosystems to assess

Python has extensive data, finance, QuantLib, scipy, optimisation and dashboard ecosystems (e.g. NumPy, pandas, Polars, Arrow, DuckDB, SciPy, CVXPY, Dash, Streamlit, Panel), and provides a strong interactive/control-plane option independent of backend. Compare Python-based model authoring with native typed authoring. JAX `lax.scan` enables structured sequential loops; enable x64 explicitly for FP64 comparisons. Numba CUDA, Mojo and Codon may compile high-level numerical code but require testing real actuarial formulas, typed state, external calls, solver integration and deployment. Examine licensing, version pinning and toolchain reproducibility for all candidates, especially newer proprietary or source-available tools.

### Complete architecture combinations to prototype

1. Python/modelx + Cython/C++ native execution, with optional generated CUDA backend; Python control plane.
2. Julia-native authoring and execution + CUDA.jl/KernelAbstractions, with Julia or Python application layer.
3. Python or declarative formulas + C++/CUDA engine, native libraries + Python UI/orchestration.
4. Rust or high-level formula layer + Rust runtime/native CPU + CUDA Rust or external CUDA kernels.
5. C# models + .NET / ILGPU or external GPU library + .NET application layer.
6. Python-like authoring + Mojo or Codon backend + Python orchestration.
7. Specialised JAX or another tensor backend for appropriate numerical workloads, whether or not it is the general engine.

These are initial candidates, not an exhaustive or ranked shortlist. Compare with a simple native-library approach that does not require separate model IR/compiler infrastructure.

## 8. CPU/GPU execution, numerical correctness and memory

Investigate actual sources of parallelism rather than assuming projection periods are independent. A single policy-scenario path may execute 600 monthly steps sequentially while millions of independent paths run in parallel. Candidate dimensions include policy, scenario, shock, inner scenario, asset and independent portfolio. Time, solver iterations and portfolio-wide management actions often impose sequential or synchronisation constraints.

### Execution design questions

- How should independence and dependencies be declared or inferred? Can the engine choose vectorisation dimensions, split mixed workloads and fall back to CPU for unsupported portions?
- Compare one GPU thread per policy/path, alternative scenario/policy layouts, tile/block strategies, persistent/fused kernels, GPU reductions, host/device orchestration and CPU SIMD/multithreading. Avoid assuming a particular mapping is always optimal.
- Measure branch divergence from heterogeneous products, policy term and management actions. Test grouping by model type, maturity and other state dimensions without changing results.
- Compare structure-of-arrays versus array-of-structures, contiguous layouts, register pressure, memory coalescing, occupancy, launch overhead, data transfer, pinned host memory, device memory limits and batching. Assess memory bandwidth vs compute bottlenecks using profiling.
- Investigate FP64 throughput on consumer GPUs such as RTX 3070/5090 versus scientific accelerators such as A100/H100, with actual device specifications and price/rental rates. Use current and region-appropriate cost evidence; do not extrapolate speed from FLOPS alone.
- Quantify compilation amortisation, kernel launch overhead, transfer time, CPU preparation, solver overhead, aggregation, result export and total run time. Measure small workloads where CPU may win and determine crossover points.
- Reuse scenario-independent assumptions and policy-independent market data; compare broadcasting, precomputed tables, shared memory and recomputation. Avoid unnecessary full Cartesian materialisation.
- Define how nested runs snapshot or reconstruct outer state, pass changed assumptions/scenarios, retain closing state when needed, and free inner contexts. Test cache reuse across shocks while avoiding stale values and invalidation errors.
- Portfolio-level aggregation, rebalancing and solvers may need staged CPU/GPU execution. Avoid excessive transfers per month; test large heterogeneous portfolios and changes in instrument count. Include reusable prepared batches, aggregation by instrument/risk bucket and dynamically updated holdings.
- Investigate automatic differentiation for risk and optimisation, but compare with finite differences, analytic sensitivities and regulatory shock calculations. Do not assume differentiability through discrete management actions or all solver operations.

### Memory example

At 100,000 policies × 1,000 scenarios × 600 periods × 100 cached FP64 values, the theoretical full cache payload is **48 TB**. Keeping only 20 FP64 state values per path would require **16 GB** across all paths: a 3,000x theoretical reduction. Real systems will use batches and require additional inputs, outputs, snapshots, indexing and working memory. This calculation demonstrates why output selection, liveness, aggregation and state management matter independently of hardware choice. Not all formulas admit rolling state; measure actual peak memory and quantify recomputation versus retention.

### Numerical precision and correctness gates

- Start with FP64 reference calculations and fixed, versioned input sets. Define acceptable absolute and relative tolerances by output, risk measure and purpose before optimising.
- Test FP32 and mixed precision separately, including FP64 accumulation, compensated/pairwise sums, stable reduction order, FMA and compiler fast-math settings. Explain how each change affects errors and reproducibility.
- A base BEL of $1bn and shocked BEL of $1,000,010,000 have a $10k difference. Small relative errors in the individual BELs can produce substantial relative error in DV01 or other difference-based results. Validate those differences, not just overall valuation accuracy.
- Test timing conventions, discounted cash flows, probabilities, mass conservation, curve extrapolation, path reproducibility, edge conditions, near-zero balances, zero rates, maturity, lapses, mortality, stress cases and solver convergence.
- Assess deterministic/reproducible execution across devices and thread counts, or document statistical/numerical equivalence where bitwise reproducibility is not feasible. Validate stochastic outputs using consistent RNG/path inputs and statistical tests where appropriate.
- Treat numerical correctness, required functionality, legal/licensing suitability and security as pass/fail gates. Performance does not compensate for failure on these gates.

## 9. Benchmark programme: compare real actuarial workloads

Use identical inputs, model semantics, precision, requested outputs, timing conventions and comparable optimisation effort. Use the same numerical algorithms where comparing languages; separately compare algorithmic improvements. Publish source, commit hashes, compiler and package versions, flags, hardware, CPU thread counts, GPU configuration, seeds, test data or deterministic generators, raw timings and reproduction instructions.

### Workloads

| Benchmark | Main question |
|---|---|
| BasicTerm SC | Simple liability baseline, recurring state and throughput |
| Cash Value ME | Complex dependencies, recursive performance and compiler overhead |
| MYGA | Interest-sensitive account value/reserve and repeated valuations |
| All lifelib SEC models (where available) | Generality, regression risk and performance distribution across products |
| US VA | Path-dependent guarantees, stochastic paths and heterogeneous terms |
| DV01/KRD/CS01 | Sensitivities, repeated shocks, context reuse and precision |
| Fixed/floating bonds | Typed asset valuation, multi-currency curves, cash flow preparation |
| IRS and FX derivatives | Multi-curve discounting, basis and cash-flow conventions |
| ABS tranches | Prepayments, amortisation, waterfall and instrument state |
| Portfolio optimisation | Constraints, solver integration, warm starts, carry and turnover |
| Monthly ALM with rebalancing | Liability/asset/portfolio interaction and changing instrument counts |
| Nested Bermuda EBS BEL | Opening-state handoff, predefined strategy, inner runs and disposal |
| Full capital stress suite | Repeated runs, dependency reuse and orchestration |
| SOA/JuliaActuary nested VA | External reproducibility and large CPU/GPU throughput |

Test interactive single-cell/single-policy requests, full single-policy projection, 2,500-policy small runs, ~100k-policy deterministic runs, 10k × 1,000 scenarios and larger 100k × 1,000 stochastic cases where feasible. Vary nested dimensions and projection lengths. These are proposed scales, not fixed requirements; adapt to actual portfolio characteristics and available hardware. If full workloads are infeasible, give measured smaller runs and explicitly labelled, justified extrapolations, not invented timings.

### Three levels of implementation for each candidate

1. **Native reference:** idiomatic, appropriately optimised direct implementation without a generic modelling abstraction. Establish a credible performance ceiling. Optimise the handwritten reference as fairly as generated code.
2. **Reusable framework:** implement the same semantics using common authoring, composition, types, dependencies, output selection and state abstractions. Measure the cost of flexibility, including compile time, model size, intermediate memory and execution overhead.
3. **End-to-end platform:** input loading and validation, model/assumption preparation, compilation or artefact loading, execution, output aggregation and data export; add workflow/distribution overhead as needed. Measure the difference from the kernel-only result.

### Required metrics

- Correctness and coverage of model semantics, unsupported features, numerical errors by output and sensitivity, regression tests.
- Warm/cold compilation and startup; incremental recompilation after changing one formula; elapsed interactive response; full run wall time, CPU time, throughput per policy/path/period, and scaling with workers/GPUs.
- Peak resident RAM/device memory, retained state/cache, allocations, bytes transferred, output size and data loading/aggregation time.
- Native reference versus generic framework overhead, both at warm execution and end-to-end; profile and attribute gaps to specific changes (cache lookup, dispatch, bounds checks, allocation, inlining, vectorisation, data layout, etc.). Test each change incrementally; avoid attributing effects to a bundle of changes without evidence.
- Cost per equivalent valuation/run (including CPU preparation, GPU runtime and infrastructure), utilisation and cost crossover. Record actual hardware acquisition/cloud price assumptions and dates.
- Source/model complexity, amount of framework code, boilerplate and code generation, debugging/inspection capability, testability, reproducible build and dependency management.
- Deployment: compressed package and installed size, executable size, shared/runtime dependencies, startup delay, extraction requirements, offline operation, container size where relevant, cross-platform CPU architecture, GPU driver requirements, licensing and distribution rights. Test a real liability + asset + solver application, not just hello-world; verify whether the executable can run GPU calculations on a clean target system with appropriate drivers.

For every major result, report whether directly measured, vendor-reported, source-derived, estimated or still untested. Distinguish latency, throughput, run time and cost; never combine incompatible speedups. Provide variance/repetitions and profile evidence. If hardware is not available, report exactly what was not executed.

## 10. Platform selection scorecard and hard gates

Do not assign false-precision scores before evidence is obtained. The following example initial weights sum to 100 and are adjustable; they are **not approved priorities**. Developer talent-pool size is explicitly excluded.

| Criterion | Illustrative weight | Questions |
|---|---:|---|
| CPU performance | 15 | Small and large workloads, single-threaded and parallel, SIMD, generic overhead |
| GPU performance | 15 | Supported hardware, FP64, workload crossover, nested stochastic execution |
| Modelling flexibility | 15 | Arbitrary dependencies, reusable composition, inheritance, external functions, state and solvers |
| Interactive development | 10 | REPL/notebooks, inspect any cell, rapid edit-test loop, compile latency, debugging |
| Financial/actuarial libraries | 10 | Asset/derivative models, rates, scenarios, numerical libraries, optimisation, integration |
| Memory efficiency | 10 | Nested contexts, peak memory, cache lifecycle, data layouts and batching |
| Deployment and startup | 7 | Compact real artefacts, independent execution, dependencies, startup, portability |
| Data/dashboard integration | 5 | Arrow/Parquet, tabular data, UI, web and API integration |
| Governance/reproducibility | 8 | Versioned inputs and models, testing, reproducible builds/runs, audit and operational controls |
| Technology maturity | 5 | Language/compiler stability, maintenance, licensing, toolchain/support, portability and risk |

Mandatory gates: actuarial/numerical correctness, required semantics and functional scope, licensing/distribution, security and acceptable reproducibility. Define minimum thresholds before performance comparisons. Consider additional explicit criteria if material: implementation effort under AI-assisted development, maintainability, ability to extend/replace components, compiler investment, migration from lifelib, external solver/native library integration, cloud/on-premises/hybrid operation, ecosystem lock-in and long-term TCO. Explain tradeoffs rather than collapsing all decisions into a single score. Perform sensitivity analysis over weights and compare Pareto-efficient architectures.

## 11. Questions to resolve with commercial vendors and source-code research

Seek detailed product manuals, technical presentations, conference proceedings, research papers, case studies, patent disclosures where relevant, public APIs and reproducible examples. Contacting vendors is a potential research avenue, not an instruction to send messages without approval.

- What is the authoring language and semantic model? Is there a typed intermediate representation, dependency graph, generated C++/CUDA or direct JIT? How are models composed, reused and specialised?
- Can one unchanged model definition execute on CPU and GPU? What restrictions apply to calls, recursion, data structures, dynamic indices, branches, solvers and external libraries? What requires user rewriting?
- How are calculation order, caching, intermediate storage and lifetime determined? Can users request arbitrary outputs or inspect intermediate cells? Can calculations be shared across requested outputs, scenarios, shocks and policies?
- What parallel dimensions are supported, how are work units scheduled, and how does the engine handle divergence, GPU memory pressure, host-device transfers, nested projection state, portfolio dependencies and distributed reductions?
- Which operations use FP64, FP32, mixed precision or fast math? What numerical tolerances, deterministic execution and validation guarantees exist? Which GPUs are supported, especially scientific FP64-capable versus consumer GPUs?
- What native functions, numerical solvers, optimisation packages and asset libraries can execute inside or alongside the engine? How are heterogeneous/dynamic portfolios and management actions supported?
- What are compile times, incremental builds, runtime/artefact formats, startup costs, licensing and portability? Can compiled artefacts execute independently of the model-development GUI or server? Can the runtime be embedded or exposed through an API?
- How are run definitions, data/assumption versions, output selection, audit, validation, lineage, retries, governance and deployment organised? How easily can the engine be separated from enterprise workflow infrastructure?
- Can the vendor provide actual code or benchmark details: workload, comparable algorithms, precision, hardware, thread/GPU counts, outputs, preparation/transfer/aggregation overhead, licensing, cost baseline and reproducibility?

## 12. Requested deliverables from the next session

1. **Evidence audit:** reopen references below; correct errors, distinguish current and historical claims, identify exact source passages and missing details. Extend commercial vendor coverage where useful. Provide a source-backed comparison of component boundaries, authoring, computation, data, execution, deployment, GPU and governance. Keep vendor claims labelled.
2. **Candidate technology investigation:** verify CPU/GPU, compiler and numerical features, deployment, library interoperability, data and UI ecosystems for all credible candidates. Analyse how each could implement the required model semantics and ALM, not just a synthetic kernel.
3. **Architectural alternatives:** compare competing model representations and technology combinations, including a minimal solution that leverages existing compilers rather than building a new one. Identify reversible vs irreversible decisions and interface boundaries that allow backends to be replaced. Include a common model and data contract proposal only where justified.
4. **Prototype plan and implementation:** prioritise tests that discriminate between candidates and reduce the largest uncertainties. At minimum, compare current modelx/native baseline, Julia and optimised C++/CUDA, with targeted Rust/.NET/Mojo/Codon/JAX experiments where justified. Do not exclude candidates without evidence. Implement and run feasible tests rather than simply promising them. Preserve reproducible artefacts and raw results; explicitly state unavailable tools/hardware.
5. **Decision record:** report gate results, benchmark results, qualitative tradeoffs, sensitivity to priorities, open risks and recommended next experiments. Recommend a platform only when evidence warrants it. Keep an alternative strategy if GPU, deployment or generic framework goals fail. If a hybrid architecture is proposed, justify its additional integration and operational costs.

The two central unresolved questions are whether an existing native language/compiler (especially Julia, but also other candidates) can eliminate much of the need for a bespoke actuarial compiler while preserving flexible modelling, and whether arbitrary actuarial formula semantics can be lowered into memory-efficient CPU/GPU execution without excessive restrictions or implementation complexity. These are hypotheses to investigate, not conclusions.

## 13. References and research starting points

This list retains the direct links identified in the preceding research and adds labelled official documentation/source-code starting points for the technology comparisons. It is a handover bibliography: URLs and findings have not been independently re-opened or revalidated in the preparation of this file. A prior answer cited some sources by internal search-result identifiers without exposing their URLs; these cannot be transferred to another session as useful citations. Where appropriate, find the underlying source again using the titles/claims in sections 4–5. Do not invent citations for missing sources.

### Commercial products and technical evidence — links carried over

- Aon, [PathWise actuarial software / life risk modelling suite](https://www.aon.com/en/capabilities/strategy-and-technology-group/pathwise-actuarial-software-life-risk-modeling-suite).
- Aon, [historical PathWise technical architecture presentation](https://dslfin.org/slides/mohammad-dslfin-actuarial.pdf), especially page 20 as identified in prior research; verify date and slide numbering.
- Aon/IAA, [July 2025 GPU presentation](https://actuaries.org/app/uploads/2025/08/July_2025_IAALS_GPU_Presentation.pdf) — performance optimisation mechanisms and ranges.
- FIS, [Insurance Risk Suite](https://www.fisglobal.com/products/fis-insurance-risk-suite).
- FIS, [High-performance actuarial modelling: Prophet GPU/CPU looped modules case study (PDF)](https://www.fisglobal.com/-/media/fisglobal/files/pdf/case-study/insurance-risk-suite-prophet--gpu-cpu-looped-modules-case-study.pdf) — the critical illness, annuity and unit-linked cases.
- WTW, [RiskAgility Financial Modeler technical brochure (PDF)](https://www.wtwco.com/-/media/wtw/solutions/products/riskagility-financial-modeler-us.pdf) — Code, Input, Run and Output Managers.
- WTW, [GPU execution announcement, June 2026](https://www.wtwco.com/en-gh/news/2026/06/wtw-speeds-strategic-life-insurer-decisions-with-addition-of-gpu-support).
- WTW, November 2025 GPU/CPU cost-effectiveness analysis — exact URL not preserved; locate the original publication before using the 0.1x–10x cost range.
- Green13 Solutions, [Iris](https://green13solutions.com/).
- Milliman Korea, [Booster-FMS](https://kr.milliman.com/en/products/booster-fms) — VBA/SQL to C++ transpilation. Separately locate the June 2017 GPU launch announcement.
- Korea Insurance Development Institute, ARK Package/ARK Portal, CPU/GPU parallel projection and January 2024 adoption report — exact original URL not preserved; locate primary or reliable Korean-language sources.
- StrinGaze, [company website](https://www.stringaze.com/) and [Actuarial Intelligence platform](https://www.stringaze.com/platform/actuarial-intelligence).
- Actura, [Actura Lab](https://acturalab.com/) — external computational modules and modelling workspace.
- Akur8, [Life / Slope](https://www.akur8.com/life) — verify acquisition and platform capabilities separately.
- Milliman, [Opensource Platform System](https://www.milliman.com/en/products/opensource-platform-system).
- Data Symphony, [Projection Modelling Platform](https://datasymphony.com/software/projection-modelling-platform/).
- Addactis, [products](https://www.addactis.com/en/products/).
- RNA Analytics, [software / R3S](https://www.rnaanalytics.com/software).
- Moody's, [AXIS Cloud](https://www.moodys.com/web/en/us/solutions/capital-management/actuarial-modeling/axis-cloud.html).
- Milliman Integrate and Montoux — prior research discussed architecture, but did not preserve exact source URLs. Find current product documentation and relevant technical papers.
- Actuarial Standards Board, [ASOP No. 56, Modeling](https://www.actuarialstandardsboard.org/asops/modeling-3/) — inputs, processing and results, model risk and governance; verify current version and applicability.

### Research and open-source actuarial evidence — links carried over

- JuliaActuary, [Nested Stochastic Projections: Python vs. Julia](https://juliaactuary.org/posts/nested-stochastic-va/) — reported July 31, 2026 benchmark, state fusion, GPU/CPU and numerical precision.
- Society of Actuaries, [Efficient Computation of Nested Stochastic Projections (2021)](https://www.soa.org/resources/research-reports/2021/efficient-computation-nested-stochastic/) — reference workload; verify exact report title and inputs.
- Milliman, [GPU: Exploring use cases in actuarial modeling](https://www.milliman.com/en/insight/gpu-use-cases-actuarial-modeling), reported February 2026.
- Milliman, [Actuarial use cases, model development, and governance in Julia](https://www.milliman.com/en/insight/actuarial-use-cases-model-governance-julia), reported March 3, 2026 — Figure 4 GPU comparison and ALM examples.
- NVIDIA developer blog, [GPUs and DSLs for Life Insurance Modeling](https://developer.nvidia.com/blog/gpus-dsls-life-insurance-modeling/) — Actulus / QuantAlea, historical F# and GPU kernel generation.
- [fastcashflow source repository](https://github.com/seokhoonj/fastcashflow).
- [Proteus Actuarial Library documentation](https://proteusllp-actuarial-library.readthedocs.io/en/stable/).
- [ULP Model Torch source repository](https://github.com/doandanhtu/ulp-model-torch).
- [KernelAbstractions.jl](https://juliagpu.github.io/KernelAbstractions.jl/) — common CPU/GPU kernel definitions.
- [NVIDIA CUDA Rust](https://github.com/NVIDIA/cuda-rust) — check actual available releases and official announcements.

### Additional official documentation and source-code starting points

These are provided for the next session's verification and implementation work, not as evidence that each feature has already been tested.

**Actuarial frameworks and libraries**

- [modelx source](https://github.com/fumitoh/modelx), [modelx documentation](https://docs.modelx.io/), [modelx-cython source](https://github.com/fumitoh/modelx-cython), [lifelib source](https://github.com/lifelib-dev/lifelib), [lifelib documentation](https://lifelib.io/).
- [Cashflower source](https://github.com/acturtle/cashflower), [Cashflower documentation](https://cashflower.acturtle.com/).
- [JuliaActuary](https://juliaactuary.org/), [JuliaActuary GitHub organisation](https://github.com/JuliaActuary).
- [QuantLib](https://www.quantlib.org/), [QuantLib source](https://github.com/lballabio/QuantLib), [QLNet](https://github.com/amaggiulli/QLNet).

**Julia**

- [Julia documentation](https://docs.julialang.org/), [performance tips](https://docs.julialang.org/en/v1/manual/performance-tips/).
- [CUDA.jl](https://cuda.juliagpu.org/stable/), [AMDGPU.jl](https://amdgpu.juliagpu.org/), [KernelAbstractions.jl](https://juliagpu.github.io/KernelAbstractions.jl/).
- [PackageCompiler.jl](https://julialang.github.io/PackageCompiler.jl/stable/), [JuliaC.jl](https://github.com/JuliaLang/JuliaC.jl), [StaticCompiler.jl](https://github.com/tshort/StaticCompiler.jl).
- [JuMP](https://jump.dev/), [SciML](https://sciml.ai/), [Enzyme](https://enzyme.mit.edu/), [DataFrames.jl](https://dataframes.juliadata.org/), [Pluto](https://plutojl.org/), [Makie](https://docs.makie.org/), [Genie](https://genieframework.com/).

**C++ / native GPU / compiler infrastructure**

- [CUDA programming guide](https://docs.nvidia.com/cuda/cuda-c-programming-guide/), [CUDA best practices](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/).
- [Kokkos](https://kokkos.org/), [HIP](https://rocm.docs.amd.com/projects/HIP/en/latest/), [SYCL](https://www.khronos.org/sycl/), [OpenMP](https://www.openmp.org/), [oneTBB](https://github.com/oneapi-src/oneTBB).
- [LLVM](https://llvm.org/), [MLIR](https://mlir.llvm.org/), [OpenXLA](https://openxla.org/).
- [pybind11](https://pybind11.readthedocs.io/), [nanobind](https://nanobind.readthedocs.io/), [Eigen](https://eigen.tuxfamily.org/).

**Other programming and execution environments**

- [Rust](https://www.rust-lang.org/), [CUDA Rust source](https://github.com/NVIDIA/cuda-rust), [Polars](https://pola.rs/).
- [.NET Native AOT](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/), [ILGPU](https://ilgpu.net/), [ILGPU source](https://github.com/m4rs-mt/ILGPU), [.NET Interactive](https://github.com/dotnet/interactive), [ASP.NET Core](https://learn.microsoft.com/en-us/aspnet/core/).
- [Cython](https://cython.readthedocs.io/), [Numba](https://numba.readthedocs.io/), [NVIDIA numba-cuda](https://github.com/NVIDIA/numba-cuda), [PyPy](https://www.pypy.org/).
- [JAX](https://docs.jax.dev/), [JAX lax.scan](https://docs.jax.dev/en/latest/_autosummary/jax.lax.scan.html), [JAX default dtypes and X64](https://docs.jax.dev/en/latest/default_dtypes.html).
- [Mojo](https://docs.modular.com/mojo/), [Codon](https://github.com/exaloop/codon), [Zig](https://ziglang.org/).

**Cross-platform data, numerical and application infrastructure**

- [Apache Arrow](https://arrow.apache.org/), [Apache Parquet](https://parquet.apache.org/), [DuckDB](https://duckdb.org/).
- [HiGHS](https://highs.dev/), [OSQP](https://osqp.org/), [Ipopt](https://coin-or.github.io/Ipopt/), [SciPy](https://scipy.org/), [CVXPY](https://www.cvxpy.org/).
- [Dash](https://dash.plotly.com/), [Streamlit](https://streamlit.io/), [Panel](https://panel.holoviz.org/).

## 14. Evidence limitations and working assumptions

This handover consolidates previous discussions and published-source research, not a new independent experimental study. Proprietary vendor internals are largely unavailable; performance figures have different workloads, hardware, precision, baseline implementations and scope. Some current or future-dated product announcements in the earlier investigation require fresh verification. No benchmark has been run as part of preparing this handover. The proposed scope, benchmark matrix, scorecard weights, architecture and priorities are working assumptions for discussion. The next session should explicitly challenge them, correct inaccurate claims, and make only evidence-supported choices. Retain all valid alternatives until sufficient information exists to rule them out.
