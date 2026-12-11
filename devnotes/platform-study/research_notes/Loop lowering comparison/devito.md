# Devito: how symbolic equations are lowered to CPU and GPU loops

Research notes, compiled 2026-12-11. Scope: the compilation pipeline only.

## Sources and how they were read

| Tag | Source | URL |
|---|---|---|
| [L20] | Luporini et al., "Architecture and Performance of Devito, a System for Automated Stencil Computation", ACM TOMS 46(1), 2020 (arXiv preprint read in full text) | https://arxiv.org/abs/1807.03032 (DOI 10.1145/3374916) |
| [Lo19] | Louboutin et al., "Devito (v3.1.0): an embedded domain-specific language for finite differences and geophysical exploration", GMD 12, 2019 (arXiv preprint) | https://arxiv.org/abs/1808.01995 (DOI 10.5194/gmd-12-1165-2019) |
| [B25] | Bisbas et al., "Automated MPI-X code generation for scalable finite-difference solvers", IPDPS 2025 (arXiv v5) | https://arxiv.org/abs/2312.13094 |
| [README] | Repository README, `main` branch | https://github.com/devitocodes/devito/blob/main/README.md |
| [FAQ] | Repository FAQ, `main` branch | https://github.com/devitocodes/devito/blob/main/FAQ.md |
| [SRC:path] | Source file on `main`, read via raw.githubusercontent.com on 2026-12-11 | https://github.com/devitocodes/devito/blob/main/`path` |
| [PyPI] | PyPI JSON metadata | https://pypi.org/pypi/devito/json |
| [PRO] | Devito Codes "DevitoPRO features" page | https://www.devitocodes.com/features/ |

Marks used below:

- **[NOT VERIFIED]** means I could not confirm the statement from a primary source.
- **[INFERRED]** means the statement is my reading of code, not something the authors say in words.

Caveats on the evidence:

- The two papers describe Devito v3.1 (2018). The source on `main` (2026) has moved on: the "DSE/DLE" names are gone, a schedule tree stage was added, and blocking moved from the loop tree to the cluster level. Where paper and code differ I say so.
- The GitHub web pages and API were not reachable from this session (only raw file content was), so the GitHub releases page, commit history and contributor list were not read. Release data comes from PyPI.
- Nothing from the repository was executed. Generated-code claims come from docstrings and papers, not from running Devito.

---

## 1. What the user writes

- **The four core objects are `Grid`, `TimeFunction`, `Eq`, `Operator`.** The README example is the whole program for 2D diffusion [README]:

  ```python
  grid = Grid(shape=(10, 10))
  f = TimeFunction(name='f', grid=grid, space_order=2)
  eqn = Eq(f.dt, 0.5 * f.laplace)
  op = Operator(Eq(f.forward, solve(eqn, f.forward)))
  op(t=timesteps, dt=dt)
  ```

- **An `Operator` takes an ordered list of equations.** "An `Operator` generates low-level code from an ordered collection of `Eq`" [README]. Code is generated when the `Operator` is constructed and JIT-compiled to a shared object that is called through `ctypes` [FAQ, "Do Devito Operators release the GIL"; L20 §4.8].
- **The user writes the PDE, then asks SymPy to rearrange it into an explicit update.** `f.dt`, `f.laplace`, `f.dx` are symbolic `Derivative` objects; `solve(eqn, f.forward)` isolates the `t+dt` term; `f.forward` / `f.backward` are the shifted accesses `f(t+dt, ...)` / `f(t-dt, ...)` [README; FAQ, the printed `Eq(u_x(t + dt, x, z), ...)` output].
- **`space_order` sets stencil width and halo size.** "By default, `space_order` points are available on both sides of a generic point of interest, including those nearby the grid boundary" [SRC:devito/types/dense.py, `TimeFunction` docstring].
- **`time_order` sets the time-derivative order and, by default, the number of time slices stored.** "`time_order` : int, optional. Discretization order for time derivatives. Defaults to 1." [SRC:devito/types/dense.py].
- **`save` chooses between a rolling buffer and full history.** From the `TimeFunction` docstring [SRC:devito/types/dense.py]:

  > "By default, `save=None`, which indicates the use of alternating buffers. This enables cyclic writes to the TimeFunction. For example, if the TimeFunction `u(t, x)` has shape (3, 100), then, in an Operator, `t` will assume the values `1, 2, 0, 1, 2, 0, 1, ...` ... The default size of the time buffer when `save=None` is `time_order + 1`. To specify a different size for the time buffer, one should use the syntax `save=Buffer(mysize)`. Alternatively, if all of the intermediate results are required (or, simply, to avoid using an alternating buffer), an explicit value for `save` (an integer) must be provided."

  The docstring examples show the shapes: `time_order=1` gives `(2, 4, 4)`, `time_order=2` gives `(3, 4, 4)`, `save=20` gives `(20, 4, 4)`.
- **Saving every k-th step is a separate, explicit equation.** The paper's running example adds "an equation that saves the content of u every 4 iterations, up to a maximum of save = 100 time slices", using a `ConditionalDimension` with a `factor` [L20 §3.4].
- **Off-grid points use `SparseFunction` / `SparseTimeFunction`.** `p.interpolate(expr)` and `p.inject(field, expr)` generate ordinary equations that are passed to the `Operator` "alongside the main stencil expression" [Lo19 §3.2.4].
- **Optimisation level and target are configuration, not source.** `Operator(..., opt='noop')`, `opt=('advanced', {'blocklevels': 2})`, or the environment variables `DEVITO_OPT`, `DEVITO_LANGUAGE`, `DEVITO_PLATFORM`, `DEVITO_ARCH`, `DEVITO_MPI` [FAQ, "What environment variables control how Devito works?"; SRC:examples/performance/00_overview.ipynb].

## 2. How dependencies are analysed

- **Analysis works on array accesses, per dimension, and classifies flow, anti and output dependences.** "Robust data-dependence analysis, capable of tracking flow-, anti-, and output-dependencies at the level of array accesses, is necessary ... The data-dependence analysis performed is conservative; that is, a dependency is always assumed when a test is inconclusive. Dependence testing is based on the standard Lamport test" [L20 §4.3.2].
- **In current code this lives in `devito/ir/support/basic.py`.** The classes are `IterationInstance`, `TimedAccess`, `Relation`, `Dependence` (with `is_flow`, `is_anti`, `is_waw`, `is_reduction`, `is_carried(dim)`, `is_storage_related`) and `Scope`, which collects all dependences among a group of expressions [SRC:devito/ir/support/basic.py].
- **Accesses are tagged `AFFINE`, `REGULAR` or `IRREGULAR`.** "The downside of irregular IterationInstances is that dependence testing is harder, which in turn may require the data dependence analyzer to act more conservatively" [SRC:devito/ir/support/basic.py, `IterationInstance` docstring].
- **Each equation first gets an iteration space and a data space in isolation ("local analysis").** The iteration space records, per dimension, an interval and a direction; for the wave stencil it is `[t[0,0]+, x[0,0]*]`, where `+` means forward because "there is a flow dependency in t" and `*` means the direction is arbitrary [L20 §4.2].
- **The loop direction along time is derived, not declared.** "in `u[t+1, x] = u[t, x]`, the iteration Dimension `t` gets assigned the `Forward` direction, to honor the flow-dependence along `t`. Instead, in `u[t-1, x] = u[t, x]`, `t` gets assigned the `Backward` direction" [SRC:devito/ir/clusters/algorithms.py, `Schedule` docstring]. Adjoint (backward-in-time) operators therefore need no separate mechanism.
- **Equations are grouped into Clusters.** "A Cluster is a sequence of equations having (i) same ISpace, (ii) same control flow (i.e., same ConditionalDimensions), and (iii) no dimension-carried 'true' anti-dependencies among them" [L20 §4.3].
- **Dependences decide what may share a loop nest.**
  - A flow plus an anti-dependence along one dimension keeps two statements "in separate Clusters and then scheduled to different loop nests" [SRC:devito/ir/clusters/algorithms.py, `Schedule` docstring].
  - If all cross-cluster dependences along a dimension are backward-carried, the clusters are kept apart to preserve parallelism: "this is what low-level compilers call 'loop fission' -- only that here it occurs at a much higher level of abstraction" [same docstring].
  - Increments are recognised as reductions and "do not break clustering" [L20 §4.3.2].
- **Equation order may change.** "The Devito compiler computes a topological ordering of the input equations based on data dependency analysis. Heuristically, some equations might be moved around to improve performance (e.g., data locality)" [FAQ, "the equations appear in a different order than I expected"]. In code this is `fuse(clusters, toposort=True)` [SRC:devito/core/cpu.py].
- **Parallelism is a derived property.** After clustering, `analyze(clusters)` determines "relevant computational properties (e.g., parallelism)" [SRC:devito/ir/clusters/algorithms.py, `clusterize`]. The paper places the equivalent step on the loop tree ("IET analysis", properties `sequential`, `parallel`, `vectorizable`) [L20 §4.6]; in current code it is done on clusters.
- **Scheduling into loop nests reuses outer loops.** "Each Cluster is eventually placed in its own loop (Iteration) nest, although some (outer) loops may be shared by multiple Clusters" [L20 §4.5]. In the running example three clusters (stencil, save, injection) share one `t` loop.

## 3. The lowering stages by name

The driver is `Operator._lower`, whose docstring is "Perform the lowering Expressions -> Clusters -> ScheduleTree -> IET" [SRC:devito/operator/operator.py]. The stages, with the timer names the compiler prints:

| # | Stage (timer name) | Input to output | What it does | Source |
|---|---|---|---|---|
| 1 | Equations lowering (`lowering.Expressions`) | `Eq` to `LoweredEq` | "Apply rewrite rules; Evaluate derivatives; Flatten vectorial equations; Indexify Functions; Apply substitution rules; Shift indices for domain alignment." Derivatives become finite-difference sums; `u(t+dt, x)` becomes the array access `u[t+1, x]`; indices are shifted by the halo width. | [SRC:devito/operator/operator.py, `_lower_exprs`; L20 §4.1] |
| 2 | Clustering (`lowering.Clusters`) | `LoweredEq` to `Cluster` list | "Group expressions into Clusters; Introduce guards for conditional Clusters; Analyze Clusters to detect computational properties such as parallelism; Optimize Clusters for performance." `clusterize` runs, in order: `impose_total_ordering`, `Schedule`, `Stepper`, `guard`, `analyze`, `normalize`, `communications`. | [SRC:devito/operator/operator.py, `_lower_clusters`; SRC:devito/ir/clusters/algorithms.py] |
| 2b | Cluster optimisation (`specializing.Clusters`) | `Cluster` to `Cluster` | Fusion, code motion, CIRE, factorisation, CSE, blocking. See section 5. | [SRC:devito/core/cpu.py] |
| 3 | Schedule tree (`lowering.ScheduleTree`) | `Cluster` list to `ScheduleTree` | "Turn a sequence of Clusters into a ScheduleTree; Derive and attach metadata for distributed-memory parallelism; Derive sections for performance profiling." Node types are `NodeSection`, `NodeIteration`, `NodeConditional`, `NodeSync`, `NodeExprs`, `NodeHalo`. Consecutive clusters with a matching iteration-space prefix reuse the same subtree. | [SRC:devito/operator/operator.py, `_lower_stree`; SRC:devito/ir/stree/tree.py; SRC:devito/ir/stree/algorithms.py] |
| 4 | Unbounded IET (`lowering.uIET`) | `ScheduleTree` to IET | "Turn a ScheduleTree into an unbounded Iteration/Expression tree, that is in essence a 'floating' IET where one or more variables may be unbounded (i.e., no definition placed yet)." | [SRC:devito/operator/operator.py, `_lower_uiet`] |
| 5 | IET lowering (`lowering.IET`, with `specializing.IET` inside) | IET to target IET | "Introduce distributed-memory, shared-memory, and SIMD parallelism; Introduce optimizations for data locality; Finalize (e.g., symbol definitions, array casts)." The tree is wrapped in an `EntryFunction` and held in a `Graph` of callables. | [SRC:devito/operator/operator.py, `_lower_iet`] |
| 6 | Synthesis and JIT | IET to C/C++ string to `.so` | A visitor prints the tree; the file is cached, compiled by the backend compiler and loaded. | [L20 §4.8] |

Further points:

- **The IET is an abstract syntax tree of loops and statements.** "An IET is an abstract syntax tree in which Iterations and Expressions—two special node types—are the main actors. Equations are wrapped within Expressions, while Iterations represent loops" [L20 §4.5].
- **There is no notion of a loop before the schedule tree.** "the DSE only operates on Clusters (i.e., on collections of equations); there is no concept of 'loop' at this stage yet. However, by altering Clusters, the DSE has an indirect impact on the final loop-nest structure" [L20 §4.4]. A cluster carries an iteration space (dimensions, intervals, directions, sub-iterators) rather than loop syntax.
- **Each stage has a backend hook.** `_specialize_dsl`, `_specialize_exprs`, `_specialize_clusters`, `_specialize_stree`, `_specialize_iet` are overridden per target [SRC:devito/operator/operator.py].
- **The phrase "Cluster-level IR" is not used as a formal name in the sources I read.** The code comments say "Compilation -- Cluster level", "Compilation -- ScheduleTree level", "Compilation -- Iteration/Expression tree level" [SRC:devito/operator/operator.py].
- **Paper versus code.** The 2020 paper's Figure 2 has no schedule tree; it goes Clusters to IET directly, and names the optimisers DSE (symbolic) and DLE (loops) [L20 §4, Fig. 2]. The FAQ flow chart still lists "DSE" and "DLE/YLE" and is marked "**needs links**" by its authors, so it is stale [FAQ, "Is there a flow chart?"].

## 4. How storage is chosen

- **The decision is the user's, made by the `save` argument when the `TimeFunction` is created. The compiler does not infer it.** The shape is set in `__shape_setup__` [SRC:devito/types/dense.py]:

  ```python
  if save is None:
      shape.insert(cls._time_position, time_order + 1)
  elif isinstance(save, Buffer):
      shape.insert(cls._time_position, save.val)
  elif is_integer(save):
      shape.insert(cls._time_position, save)
  ```

- **`save` also selects which dimension indexes the array.** `time_dim = grid.time_dim if is_integer(save) else grid.stepping_dim` [SRC:devito/types/dense.py, `__indices_setup__`]. A saved function is indexed by `time`; a buffered one by `t`, a `SteppingDimension` that "cyclically produces a finite range of values, such as `0, 1, 2, 0, 1, 2, 0, ...` (also referred to as 'modulo buffered iteration')" [SRC:devito/types/dimension.py].
- **The buffer size is not checked against the offsets used. [INFERRED]** I found no code that enlarges a default buffer when an equation reads further back than `time_order` steps; the size is simply `time_order + 1` or `Buffer(n)`. A user who needs deeper history must raise `time_order` or pass `save=Buffer(n)`. I did not test what happens if the offsets exceed the buffer.
- **Modulo indices are introduced at the cluster stage by the `Stepper` pass.** It collects every distinct time offset used (for example `t-1`, `t`, `t+1`), and for each creates a `ModuloDimension` `t0, t1, t2` with the buffer size as modulus, then substitutes these into the expressions [SRC:devito/ir/clusters/algorithms.py, `Stepper`]. "the ModuloDimensions `t0, t1, t2, ...` are generated by the compiler to implement modulo iteration along a TimeDimension. For example, `t0`'s `origin` may be `t + 0` ... `t1`'s `origin` will then be `t + 1`" [SRC:devito/types/dimension.py].
- **Buffers of different sizes coexist.** "there could be `u[t+1, ...]` and `v[t+1, ...]`, where `u` and `v` are TimeFunction with circular time buffers (save=None) *but* different modulo extent. The `t+1` indices above are therefore conceptually different, so they will be replaced with the proper ModuloDimension" [SRC:devito/ir/clusters/algorithms.py].
- **No pointer swapping.** "Instead of swapping arrays, devito uses the modulus of a time index to map increasing temporal indices [0, 1, 2, 3, 4, 5, ...] into cyclic indices [0, 1, 2, 0, 1, 2, ...]" [FAQ, "are wavefield arrays 'swapped'"]. The paper puts it as "The iterative method will then access u via modulo iteration, that is u[t%3, ...]" [L20 §3.4].
- **One multiplexing rule in equations lowering exists to make this easier.** Derivatives along stepping dimensions are always expanded "because it drastically simplifies the subsequent lowering into ModuloDimensions" [SRC:devito/operator/operator.py, `_lower_exprs`].
- **A separate, optional compiler pass called `buffering` can shrink saved functions.** It "Replace[s] written Functions with Arrays", turning `Eq(u[time+1, x], u[time, x] + u[time-1, x] + 1)` into an initialise / compute-on-buffer / copy-back triple. "By default, the buffer size is the minimal one, inferred from the memory accesses in the `clusters` themselves" [SRC:devito/passes/clusters/buffering.py]. Here the size is inferred by the compiler. It is registered only in the custom-pass mappers, with a callback selecting `TimeFunction`s that have `save` set (CPU) or functions that do not fit on the device (GPU, `gpu-fit` option) [SRC:devito/core/cpu.py; SRC:devito/core/gpu.py]. It is not in the default `advanced` sequence.
- **Compiler temporaries can also be rotated.** The CIRE option `cire-rotate` makes "the pass ... use modulo indexing for the outermost Dimension iterated over by the temporaries. This will sacrifice a parallel loop for a reduced working set size. Defaults to False" [SRC:devito/passes/clusters/aliases.py].

## 5. Optimisations and where they sit

Current default (`opt='advanced'`) order on CPU, all at the cluster stage [SRC:devito/core/cpu.py, `Cpu64AdvOperator._specialize_clusters`]:

1. `collect_derivatives` (before lowering, on unexpanded derivatives; `_specialize_dsl`).
2. `fuse(clusters, toposort=True)`: topological sort plus loop fusion.
3. `cire(clusters, 'invariants', ...)` then `Lift()`: hoist dimension-invariant sub-expressions.
4. `blocking` if `blockeager`.
5. `cire(clusters, 'sops', ...)`: cross-iteration redundancy elimination proper.
6. `factorize`.
7. `fuse` again.
8. `cse`.
9. `blocking` if `blocklazy`.
10. `apply_par_tiles`.

Then at the IET stage [`Cpu64AdvOperator._specialize_iet`]: `avoid_denormals`, `mpiize`, `relax_incr_dimensions`, `make_simd`, `make_parallel`, `hoist_prodders`, `check_stability`, data manager (symbol definitions, allocation), `linearize`.

Per optimisation:

- **Common sub-expression elimination.** Cluster stage, after factorisation. The paper describes two implementations, one on SymPy's `cse` and a lighter one that "does not capture integer index expressions" and "tries not to break factorization opportunities"; the lighter one was the default in v3.1 [L20 §5.1].
- **Factorisation.** Cluster stage. "This pass visits each expression tree and tries to factorize FD weights. Factorization is applied without altering the expression structure ... and without performing any heuristic search across groups of expressions" [L20 §5.1]. The FAQ shows a case where a common term is missed, costing about 10 percent in operation count [FAQ, "Does Devito optimize complex expressions?"].
- **Code motion (CIRE `invariants`).** Cluster stage. Example from the docstring: `t0 = (cos(a[x,y,z])*sin(b[x,y,z]))*c[t,x,y,z]` becomes `t1[x,y,z] = cos(a[x,y,z])*sin(b[x,y,z]); t0 = t1[x,y,z]*c[t,x,y,z]` [SRC:devito/passes/clusters/aliases.py]. "the compiler trades the redundant computation of `sinf(f)` for additional storage" [SRC:examples/performance/00_overview.ipynb].
- **Cross-iteration redundancy elimination (CIRE `sops`).** Cluster stage. Finds sub-expressions that are the same up to an index shift and stores them once in a tensor temporary: `2.0*a[x,y,z]*b[x,y,z]` and `3.0*a[x,y,z+1]*b[x,y,z+1]` become reads of `t2[x,y,z]` and `t2[x,y,z+1]` [SRC:devito/passes/clusters/aliases.py]. "CIRE searches for redundancies across consecutive loop iterations. These are often induced by a mixture of nested, high-order, partial derivatives" [SRC:examples/performance/00_overview.ipynb]. The 2020 paper calls the same idea "shift-invariants" / "aliases" [L20 §5.1, §6]. It trades memory for operations; options `min-storage`, `cire-maxpar`, `cire-rotate`, `cire-mingain` control the trade.
- **Loop fusion and fission.** Cluster stage (`fuse`, `fission`; fission is in the default sequence only on GPU) [SRC:devito/core/gpu.py].
- **Loop blocking.** Now a cluster-stage pass: classical, `blockinner`, and two-level hierarchical; block sizes are runtime parameters such as `x0_blk0_size`, tunable by an autotuner [SRC:devito/passes/clusters/blocking.py; SRC:examples/performance/00_overview.ipynb]. In the 2020 paper it was an IET transformation in the DLE and "only supports blocking over fully-parallel Iterations" [L20 §5.2]. A `skewing` option exists and defaults to False [SRC:devito/passes/clusters/blocking.py; SRC:devito/core/gpu.py]. Time tiling was listed as future work in 2020 [L20 §8]; **[NOT VERIFIED]** whether `skewing` now gives production-quality time blocking.
- **SIMD.** IET stage, by pragma, leaving the vectorisation itself to the C compiler. "Implemented by enforcing compiler auto-vectorization via special pragmas from the OpenMP 4.0 language" [L20 §5.2]; the pragmas are `omp simd` and `omp simd aligned(...)` [SRC:devito/passes/iet/languages/openmp.py].
- **Shared-memory parallelism.** IET stage, `#pragma omp parallel` / `omp for collapse(...)` on the outermost parallel loop [L20 §5.2; SRC:examples/performance/00_overview.ipynb].
- **Powers and late rewrites.** `optimize_pows` runs "as late as possible in the compilation process to maximize the optimization potential", and `unevaluate` then freezes expressions so that "no reconstructions can unpick any of the symbolic optimizations" [SRC:devito/operator/operator.py].
- **Reported effect.** The compiler logs the operation count, for example "Flops reduction after symbolic optimization: [1160 --> 136]" [FAQ].

## 6. GPU lowering and multiple targets

- **Open-source GPU support is directive-based only: OpenMP target offloading and OpenACC.** `DEVITO_LANGUAGE`: "The default is `C`, which means sequential C. Use `openmp` to emit C+OpenMP or `openacc` for C+OpenACC" [FAQ]. With a device platform (`nvidiaX`, `amdgpuX`, `intelgpuX`) and `openmp`, "the compiler will generate OpenMP code for device offloading"; `openacc` "Requires: `PLATFORM=nvidiaX` and `ARCH=nvc`" [FAQ, "accepted combinations of PLATFORM, ARCH, and LANGUAGE"].
- **CUDA, HIP and SYCL are DevitoPRO only.** The FAQ marks `LANGUAGE=cuda`, `hip` and `sycl` each as "_DevitoPRO only._", and says "GPU support for CUDA, HIP, and SYCL is included in DevitoPRO" [FAQ]. The vendor page lists "CUDA, HIP and SYCL code generation from one symbolic spec" [PRO]. The open-source registry accepts the language names `'cuda', 'hip', 'sycl'` [SRC:devito/operator/registry.py] but `devito/core/__init__.py` registers no operator classes for them; only `C`, `CXX`, `openmp`, `Copenmp`, `CXXopenmp` and `openacc` are registered [SRC:devito/core/__init__.py]. How DevitoPRO generates CUDA is closed and **[NOT VERIFIED]**.
- **One source reaches several targets through a registry keyed by (platform, optimisation mode, language).** For example `operator_registry.add(Cpu64AdvOmpOperator, Cpu64, 'advanced', 'openmp')` and `operator_registry.add(DeviceAdvAccOperator, Device, 'advanced', 'openacc')` [SRC:devito/core/__init__.py]. `Operator(...)` picks the class from configuration. Stages 1 to 4 are shared; a target differs in its `_specialize_clusters` / `_specialize_iet` pass list and in a `_Target` bundle holding a `Parizer` (parallelisation), a `DataManager` (allocation and host/device transfer), an `Orchestrator`, a printer, and a language dictionary `langbb` [SRC:devito/core/gpu.py; SRC:devito/operator/operator.py].
- **The language dictionary maps abstract actions to pragmas.** OpenACC: loops become `acc parallel loop`; transfers are `acc enter data copyin(...)`, `acc update self(...)`, `acc exit data delete(...)` [SRC:devito/passes/iet/languages/openacc.py]. OpenMP offload: loops become `omp target teams distribute parallel for`; transfers are `omp target enter data map(to: ...)`, `omp target update from(...)` [SRC:devito/passes/iet/languages/openmp.py]. The same IET node carries either set.
- **The GPU cluster pass list is nearly the CPU one.** `DeviceAdvOperator._specialize_clusters` adds `fission` after the first `fuse`; the IET pass list drops `make_simd` and `avoid_denormals` and relies on the device `DataManager` [SRC:devito/core/gpu.py].
- **GPU defaults differ by options rather than by algorithm.** Always collapse loops (`par-collapse-ncores = 1`), "Never use nested parallelism", "No host parallelism by default", `linearize` on for OpenMP offload, and `gpu-fit` to say which saved functions fit in device memory [SRC:devito/core/gpu.py].
- **The stated GPU strategy is to keep data on the device.** "Longer pipelines, less travel to host (do more work on the GPU before communicating data between host and GPU)" [FAQ, "What are the keys to fast code?"].
- **MPI is generated by the same compiler.** Halo-exchange requirements are derived at the cluster stage (`communications(clusters)`), carried as `NodeHalo` in the schedule tree, and turned into calls by the IET pass `mpiize` [SRC:devito/ir/clusters/algorithms.py; SRC:devito/ir/stree/tree.py; SRC:devito/core/cpu.py]. Three communication patterns (basic, diagonal, full) are generated, and the user code does not change [B25, abstract and contributions]. `DEVITO_MPI=full` adds "computation/communication overlap" [FAQ]. As of that paper only the basic pattern targets GPUs: Table I lists Basic as "CPU, GPU" and Diagonal and Full as "CPU", because "the preallocation of buffers on device-memory is not yet supported for GPUs" [B25, Table I and §III]. **[NOT VERIFIED]** whether this still holds on `main`.
- **Earlier back ends.** The 2020 paper describes a second backend that handed loops to the YASK stencil compiler, and an OPS backend in progress [L20 §4.9, §5.3, §8]. Neither appears in the current registry [SRC:devito/core/__init__.py]. **[INFERRED]** they were removed; I did not find the commit or release note.

## 7. What is rejected or hard

- **Scope is explicit schemes on structured grids.** The README describes "optimized stencil computation (e.g., finite differences, image processing, machine learning)" and "explicit finite difference methods" as the typical use [README]. Nothing in the sources read offers implicit solvers or unstructured meshes in open-source Devito. **[NOT VERIFIED]** whether recent releases added a linear-solver interface (a PETSc integration has been discussed publicly; I did not confirm its status).
- **There is no general `if` on data; control flow is expressed through dimensions.** A `ConditionalDimension` is "implemented by the compiler generating conditional 'if-then' code within the parent Dimension's iteration space", with either a `factor` (every n-th iteration) or a `condition`, "An arbitrary SymPy expression, typically involving the `parent` Dimension" [SRC:devito/types/dimension.py]. The condition may read array data (`indirect=True` covers "arrays ... accessed indirectly via the `condition` expression"), so data-dependent guards are possible, but each distinct guard splits the equations into separate clusters [L20 §4.3.2, `control_flow`]. Data-dependent loop bounds or early exit from the time loop are not described anywhere I read. **[NOT VERIFIED]** that they are impossible.
- **Recursion is expressed only as index offsets along a dimension.** Every equation is an assignment to an array access; there is no function-call or memoisation model. **[INFERRED]** from the API as a whole.
- **Time is one sequential outer loop.** Blocking in v3.1 applied only to fully parallel loops; blocking across time "would require a preliminary pass known as loop skewing" [L20 §5.2].
- **Mixed dependences are handled by splitting, not by rejection.** A flow plus anti-dependence along a dimension forces separate loop nests [SRC:devito/ir/clusters/algorithms.py]. When a test is inconclusive "a dependency is always assumed" [L20 §4.3.2], which costs fusion and parallelism rather than correctness.
- **Indirect and non-affine accesses are supported but degrade analysis.** Irregular accesses make "the data dependence analyzer ... act more conservatively" [SRC:devito/ir/support/basic.py]. The independence test is described by its authors as "A rudimentary test ... inspired by the Banerjee test, but it's way more simplistic" [SRC:devito/ir/support/basic.py]. Non-affine loops get a separate thread count and chunk size (`par-chunk-nonaffine`) [SRC:devito/passes/iet/parpragma.py].
- **Sparse functions are a second, separate abstraction.** "Since such operations are not captured by the finite differences abstractions for implementing PDEs, Devito implements a secondary high-level representation of sparse objects" [Lo19 §3.2.4]. Injection writes through computed indices and is treated as a reduction; on GPUs it is emitted with atomic updates (`acc atomic update`) [SRC:devito/passes/iet/languages/openacc.py]. Sparse clusters are excluded from the operation-count metric (`if c.is_dense`) [SRC:devito/operator/operator.py].
- **One hard error found in the lowering code.** `CompilationError("Cannot use multiple SteppingDimensions to index into a Function")` [SRC:devito/ir/clusters/algorithms.py].
- **Very large saved arrays hit a 32-bit index limit.** With linearised indexing and `index-mode=int32`, a function with more than 2^31 elements is rejected at run time: "is too big for int32 pointer arithmetic. Consider using the 'index-mode=int64' option, the save=Buffer(..) API (TimeFunction only), or domain decomposition via MPI" [SRC:devito/types/dense.py, `_arg_check`].
- **Factorisation and CSE are heuristic.** The FAQ documents missed factorisations [FAQ].
- **A systematic list of unsupported constructs does not exist in the documentation I read.** The points above are assembled from code and papers, so absence of a construct here is not proof it is supported.

## 8. Maturity

- **Version and last release.** 4.8.23, uploaded to PyPI on 2026-08-07. Preceding releases: 4.8.22 (2026-06-22), 4.8.21 (2026-02-23), 4.8.20 (2025-09-02), 4.8.19 (2025-06-20) [PyPI]. This is the newest version PyPI listed on 2026-12-11. The GitHub releases page was not reachable, so **[NOT VERIFIED]** whether a newer tag exists there, and the date of the last commit on `main` is also not verified.
- **Licence.** MIT. "The MIT License (MIT) Copyright (c) 2016, Imperial College, London" [SRC:LICENSE.md]; classifier "License :: OSI Approved :: MIT License" [SRC:pyproject.toml].
- **Status claimed by the project.** "Development Status :: 5 - Production/Stable"; Python `>=3.10,<3.15` [SRC:pyproject.toml].
- **Maintainers.** `pyproject.toml` lists authors "Imperial College London" (contact g.gorman@imperial.ac.uk), Fabio Luporini and Mathias Louboutin, and maintainers Fabio Luporini, Mathias Louboutin and Gerard Gorman, the latter three with devitocodes.com addresses [SRC:pyproject.toml]. Devito Codes Ltd describes itself as "The commercial arm of the open-source Devito project" (company no. 12437078, England and Wales) and sells DevitoPRO [PRO]. The 2025 MPI paper's authors are split between Imperial College London and Devito Codes [B25].
- **Age and citation base.** Copyright from 2016; the two reference papers are GMD 2019 and ACM TOMS 2020; the MPI paper is IPDPS 2025 [SRC:CITATION.md].
- **Testing.** The README carries CI badges for the core backend, MPI and GPU test workflows, code coverage and an `asv` performance-regression site [README]. I did not check their current pass/fail state. **[NOT VERIFIED]**
- **Open core.** The open-source compiler is complete for CPU (C, C++, OpenMP), MPI, and directive-based GPU (OpenMP offload, OpenACC). Native GPU languages, advanced autotuning and other production features are commercial [FAQ; PRO].
- **Contributor count, issue backlog and commit frequency.** **[NOT VERIFIED]**; GitHub pages were not reachable.

---

## Points of comparison with a recursive-formula converter

These are my observations, not statements from the Devito sources.

- **Direction of specification.** Devito's user writes the update as an assignment to `u[t+1]` in terms of `u[t]`, `u[t-1]`. A memoised recursive formula `av(t) = av(t-1) + ...` is the same information written as a definition at `t`. Devito derives the loop direction from the sign of the offsets, which is the equivalent of discovering that the recursion runs forward.
- **Ring buffer size.** Devito does not infer it from the equations by default: it is `time_order + 1` or an explicit `Buffer(n)`. Only the optional `buffering` pass infers a minimal size from the accesses. A converter that sizes ring buffers from the maximum lag is doing what `buffering` does, not what the default path does.
- **Modulo indexing.** Devito materialises one named index per distinct offset (`t0 = t % 3`, `t1 = (t+1) % 3`, ...) as sub-iterators of the time loop, computed once per step, so the inner loops contain no modulo arithmetic.
- **Neutral schedule.** Devito's closest analogue is the Cluster list followed by the schedule tree: ordered groups of equations, each with an iteration space, direction, guards and properties, with no loop syntax. Target differences enter only after that.
- **Batch dimension.** Devito's parallel and GPU dimension is space; time is the sequential outer loop. In a per-policy model the policy index plays the role of space, and it has no stencil coupling, so halo, blocking and CIRE have little to offer, while fusion, CSE, invariant hoisting and the storage rules carry over directly.
- **Target selection.** A registry keyed by (platform, mode, language) choosing a pass list plus a pragma dictionary is a compact way to keep one pipeline for several back ends. Devito's open-source GPU path never generates kernels; it annotates the same C loops.
