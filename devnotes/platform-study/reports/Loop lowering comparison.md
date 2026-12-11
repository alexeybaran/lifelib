# Seven systems lower equations to loops; none does all that ours does

*Research report, 11 December 2026. Detailed notes with sources and quotations for each system are in `devnotes/platform-study/research_notes/Loop lowering comparison/`.*

Our converter takes recursive actuarial formulas as written, works out the order of calculation and the minimum history to keep, and produces a CPU loop and a GPU kernel. None of the seven systems reviewed does all four of those things. Three of them (RECUMA, REPTILE, AlphaZ) make the user supply or direct the schedule. Three (Devito, GT4Py, Cashflower) fix the direction of time by construction. Only one (GT4Py, in one of its back ends) infers rolling storage automatically. Only two (Devito, GT4Py) reach a GPU in open source. What the others have and we lack is a formal basis for scheduling, pruning of work that the outputs do not need, optimisation in a shared middle layer, and a time-outer structure that could carry asset-liability interaction. The practical conclusion is to keep our converter, borrow those four ideas, and not rebuild on MLIR.

## Our approach, for reference

The converter (`looptool`, about 2,800 lines of Python) reads one Python function per cell. It classifies each cell, folds constants, unrolls loops with constant bounds and specialises cells on constant arguments. It then finds the month of every reference by abstract interpretation over affine forms such as `t`, `t - 1`, `t - 13` and `t + [0, 11]`. Each reference is scheduled as one of four kinds: this month (ordered within the month), an earlier month (kept in a ring buffer sized by the deepest look-back), a stateless cell (evaluated on demand), or a later month of a cell with state (handled by retiming, which delays the reader). A cycle with a positive total across months is reported as a true circularity. The result is a neutral schedule, from which separate generators emit source text for each platform, with one GPU thread per policy and the month loop inside the kernel. A reference interpreter defines the meaning, and every back end is checked against it.

## The seven systems side by side

| | What the user writes | Who decides the order | Storage for past values | Branches on data | Output | Status |
|---|---|---|---|---|---|---|
| **Ours** | Recursive Python formulas, one per cell | The tool, including look-ahead by retiming | Ring buffers, sized automatically | Yes, ordinary `if` | CPU loops in six languages; GPU kernels | Project tool, AI-written |
| **RECUMA** | Recurrence equations in tensor notation, plus loop order and formats | The user; the compiler validates and places statements | Full arrays; the time dimension is dropped only when the user marks it | No conditionals in the grammar | C, optional OpenMP | Research prototype, 2024 |
| **REPTILE** | RECUMA's equations plus tile sizes and mappings to library routines | The user; the compiler orders and validates tiles | Not addressed; arrays in place | As RECUMA | Sequential C calling Intel MKL | Research prototype, 2025 |
| **AlphaZ** | Systems of affine recurrence equations over polyhedral domains | The user directs a space-time map; optional automatic schedulers; verified | Full by default; user gives a modulo memory map, checked against the schedule | Only through affine domain cases | C, OpenMP, tiling, MPI. No GPU | Research tool in Java, last commits 2024 to 2025 |
| **Cashflower** | Python functions of `t` with a decorator | The tool: levels by peeling sources; a cycle is computed together step by step | A full array over all months for every variable | Yes, plain Python | Pure-Python loop per model point; multiprocessing | Active, one maintainer |
| **Devito** | Symbolic equations on a grid with a time dimension | Fixed: time is the sequential outer loop; the compiler orders equations within it | The user chooses rolling buffer or full history; an optional pass infers a minimal buffer | Only through conditional dimensions | C with SIMD, OpenMP, MPI; GPU by OpenACC or OpenMP offload | Production, MIT |
| **GT4Py** | Stencils with declared `FORWARD`/`BACKWARD` vertical order, or a scan operator with carried state | The user declares the sequential direction | Ring buffers inferred automatically in one back-end family; full fields elsewhere | Masked execution; limited loops | NumPy, C++ CPU, C++ GPU, DaCe CPU and GPU | Active, beta, ETH Zurich and partners |
| **MLIR** | Nothing: it is infrastructure for building a compiler | Whoever builds on it | Whatever passes are written | Yes | LLVM, NVIDIA, AMD, SPIR-V binaries; C/C++ source only | Mature but with no stability guarantee |

## What each system does, and what it means for us

### RECUMA and REPTILE: the user schedules, the compiler checks

RECUMA ("Compiling Recurrences over Dense and Sparse Arrays", Sundram, Tariq and Kjolstad, OOPSLA 2024, [arXiv 2309.04660](https://arxiv.org/abs/2309.04660)) was suggested as the closest match. It is a partial one. The user writes recurrence equations and also the loop order. The compiler splits the equations into fragments, sorts them on a graph of array accesses, and places each statement at the first point where everything it reads is ready, which fuses loops as a by-product. Self-recurrence is handled by assuming that all earlier slices are complete. Subscripts must be a variable plus a constant, and there are no conditionals. Storage is not contracted unless the user marks a time-step variable.

REPTILE ("Performant Tiling of Recurrences", same group, OOPSLA 2025, [DOI 10.1145/3763074](https://doi.org/10.1145/3763074)) adds cache tiling. It splits the iteration space into tiles, simplifies each tile into its own recurrence, and lets the user map tiles to hand-optimised library routines. With those mappings it matches Intel's library on dense solvers; without them the generated loops are far slower. It emits sequential C only.

**For us:** both solve a different problem, dense matrix recurrences where cache use decides speed. The one transferable idea is the legality check: an independent pass that confirms every read is of a value already computed. We rely on the reference interpreter for that today, which tests outcomes but does not prove the schedule.

### AlphaZ: the theory our scheduler is a special case of

AlphaZ works on systems of affine recurrence equations. Dependences are affine functions held in a reduced dependence graph, and cycles are normal. A schedule assigns each variable an affine time, and it is legal when every value is computed strictly after the values it reads. For uniform recurrences, which is what ours are in the month, a schedule exists exactly when the dependence graph has no cycle of zero total weight (Karp, Miller and Winograd). Storage is a second, separate mapping: an affine projection with a modulo, checked for safety against the schedule. A modulo on time is a ring buffer.

In those terms our converter builds a one-dimensional schedule per cell (the month plus an offset), our retiming is the choice of those offsets, our "positive cycle" report is the computability test, and our rings are modulo memory maps. AlphaZ also has "simplifying reductions", which lower the cost of nested sums, for example a prefix sum from quadratic to linear.

AlphaZ itself is not usable for us: it is a Java research tool, takes only affine indices, has no data-dependent branches and generates C with no GPU output.

**For us:** state the scheduler in these terms. The cell offsets can then be solved as a shortest-path problem with a proof of legality, instead of case by case. The same framework describes a second dimension (the policy) with a reduction over it, which is the shape of asset-liability interaction.

### Cashflower: the same domain, a coarser analysis

Cashflower is the closest in purpose. It parses each function's source, as we do, but records only which variable calls which. For the time argument it uses only the sign: `t - k` means forward, `t + k` backward, and both together in one cycle is an error. Variables are ordered into levels; a cycle is computed together, one time step at a time. Every variable keeps a full array over all months. Execution is a pure-Python loop per model point.

It has two things we lack. It prunes the calculation to the ancestors of the requested output variables, and it aggregates results by a group-by key as it goes.

**For us:** add output pruning. Our loop computes every cell every month, which is why the variable annuity model gained least. Our retiming also handles a case Cashflower rejects: reading ahead within a cycle.

### Devito: a staged pipeline with optimisation in the middle

Devito lowers symbolic equations through named stages: equations, then clusters (groups sharing an iteration space and guards), then a schedule tree, then an iteration and expression tree, then C. Dependence analysis decides loop direction and which equations can share a loop. Optimisation sits at the cluster stage: common sub-expression elimination, factorisation, hoisting of invariants, and elimination of redundancy across iterations. Parallelism is added late, as annotations on the same loops, and a registry keyed by platform and language picks the passes. In open source the GPU is reached by OpenACC or OpenMP offload of those loops; native CUDA is in the commercial version only.

Time is always the sequential outer loop and space the parallel inner one. The user chooses the storage: a rolling buffer of the time order plus one, or full history. Control flow on data exists only as a "conditional dimension", which restricts an equation to some iterations.

**For us:** three things. Put caching of repeated sub-expressions in the shared converter, where Devito puts it; our test showed 32% to 50% on one platform and it currently reaches no other. Consider conditional dimensions as the model for cells that matter only at anniversaries or quarter starts. And note the alternative GPU route: annotated C loops through OpenACC or OpenMP offload, which avoids writing kernels at the price of less control.

### GT4Py: the only other system that infers ring buffers

GT4Py does not derive order from recursive definitions. The user declares that the vertical direction is sequential, forward or backward, and a read at an earlier level then means "already computed". Its newer front end has a scan operator: a pure step function with carried state, which is exactly the form our generated loop has.

One pass, `KCacheDetection`, does what our ring sizing does. It finds fields in sequential loops that are read at several offsets and turns them into a ring buffer shifted on each iteration. Two further passes remove the initial fill and the final flush when they are not needed. Only the GridTools C++ back ends use it. From one intermediate form GT4Py reaches NumPy, C++ on CPU and GPU, and DaCe, a data-flow framework with its own GPU path.

**For us:** the fill and flush pruning is a refinement our rings do not have. The scan operator is worth knowing as an explicit authoring form for anyone writing a loop model directly. Like Devito, GT4Py is time-outer by construction.

### MLIR: infrastructure, with little that applies to our kernels

MLIR supplies an extensible intermediate form and ready lowerings to LLVM and to GPU binaries. Its loop passes are aimed at affine loop nests over arrays. Our kernels are scalar and branching with a time loop that carries state, so few of those passes apply. It can emit C and C++ source only, so it would not replace our generators for Rust, Julia or C#. Its GPU dialect is documented as more likely to change than others, building NVIDIA binaries still needs tools from the CUDA toolkit, and there is no compatibility guarantee across releases. One standard lowering turns `expm1(x)` into `exp(x) - 1`, which would undo the accuracy our single-precision results depend on. No pipeline was run for this review; these points come from the documentation.

**For us:** do not rebuild on MLIR now. It would be worth a prototype only if we needed GPU binaries for several vendors without each vendor's compiler, and the pure-Python xDSL is the cheap way to try.

## Where our converter is ahead, and where it is behind

**Ahead.** No reviewed system combines automatic scheduling of formulas as written, including data-dependent branches and look-ahead, with automatic minimal storage and GPU output. RECUMA, REPTILE and AlphaZ leave the schedule to the user and have no GPU. Cashflower and Devito keep or let the user choose full history. GT4Py needs the direction declared.

**Behind.**

| Gap | Who has it | What to do |
|---|---|---|
| A formal statement of scheduling and a proof of legality | AlphaZ; RECUMA's validation | Restate cell offsets and ring sizes as a schedule and a memory map, solve offsets as shortest paths, and add an independent legality check |
| Pruning to what the outputs need | Cashflower | Compute only the ancestors of requested outputs |
| Cells computed only when they matter | Devito's conditional dimensions; AlphaZ's domains | Guard cells that are non-zero only at anniversaries or quarter starts |
| Optimisation in the shared middle layer | Devito | Move sub-expression caching and hoisting into the converter |
| Unneeded ring initialisation and write-back | GT4Py | Prune ring fills and flushes |
| A time-outer structure | Devito, GT4Py, AlphaZ | See below |

## The structural point for asset-liability interaction

Our loop is policy-outer: each policy runs through all its months alone. That is why a whole-book aggregate fed back each period is out of reach. Devito and GT4Py are time-outer by construction: one sequential step, with everything else parallel inside it. In AlphaZ's terms the interaction is a recurrence over two dimensions, month and policy, with a reduction over policies inside each month.

The implication is a second schedule from the same formulas: month-outer, policy-inner, with a reduction and an asset step between months. Its cost is that the state of every policy must be held between steps (policies times bytes of state, instead of one policy's state at a time), and that the GPU either launches once per month or synchronises inside one kernel. That is a design to prototype, not something any of the seven provides ready-made.

## Limits of this review

Notes were written from papers, documentation and source code; nothing was executed. The RECUMA and REPTILE artifacts could not be opened and no public repository was found for either. Several foundational papers behind AlphaZ were not reachable and are cited at second hand. Repository activity for Cashflower, Devito and GT4Py could not be checked on GitHub. The absence of window inference in GT4Py's newer front end rests on its list of passes, not on a full read.
