# GT4Py: how stencil definitions are lowered to CPU and GPU code

Research notes, compiled 2026-12-11. Scope: `gt4py.cartesian` (GTScript), `gt4py.next` (field operators, GTIR), and the DaCe back ends of both.

Conventions used here:

- `RAW/` stands for `https://raw.githubusercontent.com/GridTools/gt4py/main/` (the `main` branch as fetched on 2026-12-11; all repository facts are from these files, read as text, nothing was executed).
- **[UNVERIFIED]** marks a statement I could not confirm in a primary source.
- **[STALE DOC]** marks a place where the published documentation or paper disagrees with the current source code.
- The GitHub API and web UI were not reachable from this session, so repository facts come from raw files, the PyPI JSON API, arXiv and the DaCe documentation only.

Primary sources used:

| Short name | URL |
| --- | --- |
| GT4Py paper | https://arxiv.org/abs/2311.08322 (Paredes et al., "GT4Py: High Performance Stencils for Weather and Climate Applications using Python", 14 Nov 2023) |
| FV3/DaCe paper | https://arxiv.org/abs/2205.04148 (Ben-Nun et al., "Productive Performance Engineering for Weather and Climate Modeling with Python") |
| DaCe paper | https://arxiv.org/abs/1902.10345 (Ben-Nun et al., SDFG paper) |
| DaCe docs | https://spcldace.readthedocs.io/en/latest/ |
| README | RAW/README.md |
| Cartesian user docs | RAW/docs/user/cartesian/{index,quickstart,gtscript,lang_design,arrays}.rst |
| Next user docs | RAW/docs/user/next/{index,quickstart}.md, RAW/docs/user/next/dsl/{field-operators,scan-operators,programs,premap}.md, RAW/docs/user/next/python/running.md |
| ADRs | RAW/docs/development/ADRs/cartesian/..., RAW/docs/development/ADRs/next/... |
| PyPI | https://pypi.org/pypi/gt4py/json |

Two generations exist and are not compatible. README: "GT4Py contains two generations of the library, which are not compatible with each other. `gt4py.next` is the current one, where most of the active development happens, and the one to choose for new projects. `gt4py.cartesian` is the previous generation, limited to Cartesian grids: it is still maintained for the models relying on it and enriched with features where needed." (RAW/README.md)

---

## 1. What the user writes

### gt4py.cartesian (GTScript)

- A stencil is a Python function decorated with `@gtscript.stencil(backend=...)`; fields are annotated `gtscript.Field[dtype]`, run-time scalars are keyword-only parameters. The body is not executed as Python: "GTScript is syntactically a subset of Python, but has different semantics." (RAW/docs/user/cartesian/quickstart.rst)
- The body consists of `with computation(PARALLEL | FORWARD | BACKWARD), interval(start, end):` blocks containing assignments. "`Computations` and `interval` determine the iteration space and schedule in the vertical direction." `interval(0,1)` is K=0 only, `interval(1, None)` is K>=1, `interval(...)` is the whole column, negative bounds count from the top. (quickstart.rst, section "Computations and Intervals")
- Indices are relative offsets, not positions: "The indices inside the brackets are interpreted as offsets relative to the current point in the iteration, and not as absolute positions in the data fields." Forms: `field[0, 0, -1]` or the axis form `field[K-1]`, `A[I+1]`. (quickstart.rst, "Offset syntax")
- The loops are implicit: "The machine code equivalent to a computation context would be a triple-nested for loop over each dimension." (RAW/docs/user/cartesian/gtscript.rst)
- Reusable pieces are `@gtscript.function`: pure, must `return`, are inlined ("There is no overhead attached to function calls since they are inlined in the generated code", quickstart.rst). "Stencils can not call other stencils (this is a limitation in GT4Py's design)" (gtscript.rst).
- A name first assigned inside the stencil is a temporary field (see section 4).
- Canonical recurrence example, the Thomas tridiagonal solver, straight from the quick start:

  ```python
  with computation(FORWARD):
      with interval(0, 1):
          sup = sup / diag
          rhs = rhs / diag
      with interval(1, None):
          sup = sup / (diag - sup[0, 0, -1] * inf)
          rhs = (rhs - inf * rhs[0, 0, -1]) / (diag - sup[0, 0, -1] * inf)
  with computation(BACKWARD):
      with interval(0, -1):
          out = rhs - sup * out[0, 0, 1]
      with interval(-1, None):
          out = rhs
  ```
  (RAW/docs/user/cartesian/quickstart.rst)

- The cumulative sum, i.e. the direct analogue of `av(t) = av(t-1) + x(t)`:

  ```python
  with computation(FORWARD), interval(1, None):
      field += field[0, 0, -1]
  ```
  "`field[0, 0, -1]` refers to the value of the element directly below **after processing**." (RAW/docs/user/cartesian/gtscript.rst, "Forward Contexts")

### gt4py.next

- `@gtx.field_operator`: a pure function on whole fields with named dimensions. "Its body is written in a subset of Python where values are whole fields: there are no loops over grid points and no indices." Neighbour access is by calling a field with an offset, `phi(I + 1)` (called "premap"), or a connectivity `a(E2C[0])` on unstructured meshes. (RAW/docs/user/next/dsl/field-operators.md, RAW/docs/user/next/dsl/premap.md)
- `@gtx.scan_operator(axis=K, forward=True, init=0.0)`: "A scan operator is a function describing **one step** of the iteration, the computation done at a single level." The first parameter is the carried state. (RAW/docs/user/next/dsl/scan-operators.md)

  ```python
  @gtx.scan_operator(axis=K, forward=True, init=0.0)
  def cumulative_sum(state: float, value: float) -> float:
      return state + value
  ```
- `@gtx.program`: groups operator calls and binds results to caller-owned output fields: "nothing is returned and no field is allocated for the results: they are written **in place** into fields provided by the caller". Each call takes `out=` and optionally `domain=`. (RAW/docs/user/next/dsl/programs.md)
- Without a back end the code runs "embedded" in Python on NumPy/CuPy/JAX arrays; `op.with_backend(gtx.gtfn_cpu)` compiles it. (RAW/docs/user/next/python/running.md, RAW/docs/user/next/index.md)

---

## 2. How dependencies are analysed

### Horizontal plane versus vertical (cartesian)

- The parallel model fixes the roles of the axes instead of discovering them: "Computations on the horizontal plane are always executed in parallel and thus `I` and `J` are called parallel axes, while computations on K are executed sequentially and thus `K` is called a sequential axis." (RAW/docs/user/cartesian/lang_design.rst, "Parallel Model")
- Order of execution is given by the program text, not by a dependency solver: "1. computations are executed sequentially in the order they appear in the code, 2. vertical intervals are executed sequentially in the order defined by the iteration policy of the computation, 3. every vertical interval is executed as a sequential for-loop over the `K`-range following the order defined by the iteration policy" (lang_design.rst).
- `PARALLEL` versus `FORWARD`/`BACKWARD` also changes statement interleaving: "For `PARALLEL`, we can assume that each statement ... is applied to the full vertical domain, before the next one starts. If `FORWARD` or `BACKWARD` is specified however, all statements are applied to each slice with the same `K`, one after each other, before moving to `K+1` or `K-1`" (quickstart.rst).
- Horizontal dependencies are handled by **extent analysis**, not by ordering: every statement's compute domain is widened so that later horizontally-offset reads find their data. "The computation domain of every statement is extended to ensure that any required data to execute all stencil statements on the compute domain is present." (lang_design.rst, "Compute Domain"). The implementation is `StencilExtentComputer` in RAW/src/gt4py/cartesian/gtc/passes/oir_optimizations/utils.py ("Compute extent for fields and horizontal blocks").
- All access analysis is by collecting (field, offset, read/write, order) tuples per block (`AccessCollector` in the same `utils.py`); there is no polyhedral or general dependence analysis. The on-the-fly merging pass says so explicitly: "Works on the level of whole horizontal executions, no full dependency analysis is performed" (RAW/src/gt4py/cartesian/gtc/passes/oir_optimizations/horizontal_execution_merging.py).

### Recurrence in k through FORWARD / BACKWARD

- The user states the direction; the compiler does not infer it. "Vertical offsets have special meanings in forward or backward contexts, where the elements in the direction we come from are considered already processed. In forward contexts, this is the case for negative vertical offsets, in backward contexts for positive ones." (gtscript.rst)
- Lowered form: `oir.VerticalLoop(loop_order: LoopOrder, sections: List[VerticalLoopSection], caches: List[CacheDesc])` with `LoopOrder` in {`PARALLEL`, `FORWARD`, `BACKWARD`}; each section is one `interval` with its `HorizontalExecution`s. (RAW/src/gt4py/cartesian/gtc/oir.py, RAW/src/gt4py/cartesian/gtc/common.py)
- The paper adds that vertical offsets are checked statically: "In case of FORWARD and BACKWARD computations, these offsets are checked at compilation time to detect mistakes in accessing the values." (GT4Py paper, section 2.2). The K-bounds check lives in RAW/src/gt4py/cartesian/gtc/passes/gtir_k_boundary.py.

### Restrictions on self-assignment and offsets (cartesian)

These are enforced as IR validators, so they fail at stencil-definition time (all from RAW/src/gt4py/cartesian/gtc/gtir.py unless stated):

- "Lhs of assignment must not have a horizontal offset." Frontend equivalent: "Assignment to non-zero offsets is not supported in IJ." (RAW/src/gt4py/cartesian/frontend/gtscript_frontend.py)
- "Self-assignment with offset in I or J is illegal." (`ParAssignStmt.no_write_and_read_with_offset_of_same_field`)
- Per vertical loop: "In the same VerticalLoop a field must not be written and read with a horizontal offset. Temporaries don't have this constraint. Backends are required to implement them using block-private halos."
- In `PARALLEL`: "In a parallel vertical loop we disallow writing and reading the same field with a non-zero offset. To write and read with non-zero offset creates a race condition in parallel. There's an exception for vertical loops with size one, e.g. `interval(0, 1)`." Error text: "Not allowed to write and read with k-offsets in PARALLEL loops".
- Writing at a K offset is allowed only in sequential loops: "Assignment to non-zero offsets in K is not available in PARALLEL. Choose FORWARD or BACKWARD." (gtscript_frontend.py)
- Language-level statement of the same rule (rule 4): "within a stencil, it is illegal to assign to an external field ... if it is also read with horizontal offset in any expression that is (transitively) used to compute the r.h.s. of the assignment"; the motivation given is "These cases are forbidden as, in general, there is no efficient mapping to a blocked execution." (lang_design.rst)
- The paper states the reason from the storage side: assignment semantics would "require the creation of a temporary field, which is unacceptable for performance reasons. For this reason, self assignment is forbidden if the computation is PARALLEL and has dependencies in any direction." (GT4Py paper, section 2.2)
- **[STALE DOC]** gtscript.rst still shows, under "Parallel Contexts", a stencil that writes `field` while reading `field[0, 0, -1]` and `field[0, 0, 1]` in `PARALLEL` and says the reads see the old values. The current GTIR validator quoted above rejects that pattern. I trust the source code.

### gt4py.next

- Field operators have no ordering at all: "In a field operator the result at a point never depends on the result at another point, so all the points can be computed in any order." (scan-operators.md)
- Sequential dependence is expressed only through `scan_operator`: "A **scan operator** expresses this kind of dependency along the vertical dimension. It replaces a loop over the levels." The state parameter "receives the result of the previous step. At the first step of the iteration it receives the value of `init`"; the return value "becomes the state of the next step". `axis` "must be a `VERTICAL` dimension". (scan-operators.md)
- Carried state can be a tuple or named collection of scalars; "`init` and the returned value have the same structure". (scan-operators.md)
- A scan body sees scalars only: "A scan operator is a function of scalars, not of fields, so it cannot access the neighbors of a point. If the value of a neighbor is needed, compute it in the field operator and pass it as one more argument". So `x(t-2)` must either be carried in the state tuple or passed in as a pre-shifted input field. (scan-operators.md)
- Columns are independent: "Fields with horizontal dimensions are processed column by column, and every column is independent from the others." (scan-operators.md) This is the same shape as a per-policy month loop.
- What analysis exists is **domain inference**: starting from the `out`/`domain` of each call, the pass `infer_domain.infer_program` propagates backwards through shifts to find the domain on which every intermediate must be computed. (RAW/src/gt4py/next/iterator/transforms/infer_domain.py, called from RAW/src/gt4py/next/iterator/transforms/pass_manager.py)

---

## 3. Lowering stages by name

### gt4py.cartesian

Current pipeline, with the file that implements each step:

| Stage | What it is / does | Source |
| --- | --- | --- |
| Python AST -> **Definition IR** | `GTScriptParser` walks the Python `ast`, inlines `@gtscript.function` calls and externals, resolves `computation`/`interval` contexts, builds `nodes.StencilDefinition`. | RAW/src/gt4py/cartesian/frontend/gtscript_frontend.py, RAW/src/gt4py/cartesian/frontend/nodes.py |
| Definition IR -> **GTIR** | "GTIR represents a computation with the semantics of the GTScript parallel model ... Type constraints and validators narrow the IR as much as reasonable to valid (executable) IR." Structure: `Stencil` -> `VerticalLoop` (interval, loop order, temporaries, body). | RAW/src/gt4py/cartesian/frontend/defir_to_gtir.py, RAW/src/gt4py/cartesian/gtc/gtir.py |
| GTIR passes | `check_assignments` (definitive assignment), `prune_unused_parameters`, `resolve_dtype`, `upcast`. | RAW/src/gt4py/cartesian/gtc/passes/gtir_pipeline.py |
| GTIR -> **OIR** | "Optimizable Intermediate Representation ... OIR represents a computation at the level of GridTools stages and multistages, e.g. stage merging, staged computations to compute-on-the-fly, cache annotations, etc." Structure: `Stencil` -> `VerticalLoop` -> `VerticalLoopSection` -> `HorizontalExecution`; field `if` becomes `MaskStmt`. | RAW/src/gt4py/cartesian/gtc/gtir_to_oir.py, RAW/src/gt4py/cartesian/gtc/oir.py |
| OIR passes | `DefaultPipeline` (see section 5). | RAW/src/gt4py/cartesian/gtc/passes/oir_pipeline.py |
| OIR -> **NPIR** -> Python | NumPy back end: vectorised slice assignments; local scalars are turned back into temporaries (`ScalarsToTemporaries`). | RAW/src/gt4py/cartesian/backend/numpy_backend.py, RAW/src/gt4py/cartesian/gtc/numpy/ |
| OIR -> **GTCpp IR** -> C++ | `gt:*` back ends: `OIRToGTCpp`, then `GTCppCodegen` emits GridTools C++ stencil-library code (`execute_forward()`, `.k_cached(...)`, stages) plus Python bindings. | RAW/src/gt4py/cartesian/backend/gtcpp_backend.py, RAW/src/gt4py/cartesian/gtc/gtcpp/ |
| OIR -> **Tree IR** -> DaCe **schedule tree** -> **SDFG** -> C++/CUDA | `dace:*` back ends. "oir --> treeir --> stree --> sdfg --> codegen". | RAW/docs/development/ADRs/cartesian/backend/dace-schedule-tree.md, RAW/src/gt4py/cartesian/backend/dace_backend.py |
| OIR -> plain Python loops | `debug` back end: "transparently maps OIR to plain python loops". | RAW/docs/development/ADRs/cartesian/backend/debug.md |

Notes:

- **CUIR is gone.** The CUDA IR (`gtc/cuir/`) and the `cuda` back end no longer exist on `main` (the file paths return 404). CHANGELOG 1.1.0 (2025-11-05): "Removed deprecated `cuda` backend." Deprecated in 1.0.4: "The `cuda` backend is deprecated ..., use `gt:gpu` or `dace:gpu` instead." (RAW/CHANGELOG.md, RAW/docs/development/ADRs/cartesian/archived/backend-cuda.md: "g4py version 1.0.9 was the last one to contain the `cuda` backend")
- **[STALE DOC]** The 2023 paper describes an earlier two-IR design: "frontend components which generate a high-level internal representation of the stencil (definition IR), 2) an internal analysis pipeline analyzing and transforming this high-level IR into a low-level IR (implementation IR), closer to the parallel model of the implementation, and 3) backend components", and lists back ends "debug, ... Num ..., and finally gtx86, gtmc and gtcuda". The implementation IR has been replaced by GTIR/OIR (the "gtc" tool chain) and the back ends renamed to `gt:cpu_kfirst`, `gt:cpu_ifirst`, `gt:gpu`. (GT4Py paper, section 2.3, versus the source files above)
- The older direct OIR -> SDFG bridge with library-node expansion (`gtc/dace/oir_to_dace.py`, `expansion/`) is also gone from `main` (404); it was replaced by the schedule-tree route because "We were unhappy with the performance of the DaCe backends, especially on CPU." (dace-schedule-tree.md)

### gt4py.next

| Stage | What it is / does | Source |
| --- | --- | --- |
| Python function -> **FOAST** | Field Operator AST: parsed from the Python `ast` of `@field_operator` / `@scan_operator`, then type-deduced; errors "reported when the operator is defined, before anything runs". | RAW/src/gt4py/next/ffront/func_to_foast.py, RAW/src/gt4py/next/ffront/foast_passes/type_deduction.py |
| Python function -> **PAST** | Program AST for `@program`; linted (`past_lint`), arguments processed. A bare operator call is wrapped into a one-call program (`field_view_op_to_prog`). | RAW/src/gt4py/next/backend.py (class `Transforms`, steps `func_to_foast`, `func_to_past`, `foast_to_itir`, `field_view_op_to_prog`, `past_lint`, `field_view_prog_args_transform`, `past_to_itir`) |
| FOAST/PAST -> **GTIR** (historically "Iterator IR", ITIR) | A small functional IR: `Program(function_definitions, params, declarations: List[Temporary], body: List[Stmt])`, statements `SetAt(expr, domain, target)` and `IfStmt`, expressions `Lambda`, `FunCall`, `SymRef`, literals. Field computations are `as_fieldop(stencil, domain)(args...)`; a scan lowers to `as_fieldop(scan(definition, forward, init, axis))(*args)`. | RAW/src/gt4py/next/iterator/ir.py, RAW/src/gt4py/next/ffront/foast_to_gtir.py (`_lower_scan`), RAW/src/gt4py/next/ffront/past_to_itir.py |
| GTIR passes | `apply_common_transforms` (gtfn) or `apply_fieldview_transforms` (DaCe); see section 5. | RAW/src/gt4py/next/iterator/transforms/pass_manager.py |
| GTIR -> **GTFN IR** -> C++ | "We introduce an IR which is close to the generated code. It is different to Iterator IR in the following: no `lift` built-in; allows allocation of temporaries; Iterator IR built-ins are replaced by the corresponding C++ operator". Nodes include `StencilExecution`, `ScanPassDefinition`, `ScanExecution`, `TemporaryAllocation`. Output is header-only GridTools `fn` C++. | RAW/docs/development/ADRs/next/0006-Cpp-Backend.md, RAW/src/gt4py/next/program_processors/codegens/gtfn/{gtfn_ir.py,itir_to_gtfn_ir.py,gtfn_module.py} |
| GTIR -> **SDFG** -> C++/CUDA | `lower_program_to_sdfg`, then `gt_auto_optimize`, then DaCe code generation. | RAW/src/gt4py/next/program_processors/runners/dace/lowering/gtir_to_sdfg.py, RAW/src/gt4py/next/program_processors/runners/dace/workflow/translation.py |
| Bindings + build | "DSL -> IR -> Generate source -> [Bindings -> Write to FS -> Python Module] -> CompiledProgram -> Decorate -> Execute program" (the "on-the-fly" workflow). Bindings via nanobind, build via CMake / compile database. | RAW/docs/development/ADRs/next/0011-On_The_Fly_Compilation.md, RAW/src/gt4py/next/program_processors/runners/gtfn.py |

Design statement: "Iterator IR is the central structure of the Declarative GT4Py, it is the interface between frontend and backend, and the target of (most) optimizations." (RAW/docs/development/ADRs/next/0005-Extending_Iterator_IR.md)

Naming caution: "GTIR" means two different things. In cartesian it is the validated parallel-model IR; in next it is the field-view form of the iterator IR (module still named `gt4py.next.iterator.ir`, imported as `itir`).

---

## 4. How storage is chosen

### User-visible fields and halos (cartesian)

- Fields are caller-owned arrays; layout is a property of the back end. `gt4py.storage` allocators return "either a `numpy.ndarray` (for CPU backends) or a `cupy.ndarray` (for GPU backends)" with a back-end-specific layout and alignment (`aligned_index`). (quickstart.rst, "Allocation"; layout table in RAW/src/gt4py/storage/cartesian/layout.py)
- There is no halo declaration. The halo is implied by `origin` and `domain` at call time: "an index can be designated as the `origin` of the array to denote the start of the index range considered to be the `iteration domain`" (quickstart.rst, "Array Interfaces"). The required halo width is the computed extent of each field; "execution of a program is illegal if any field access in any branch is outside of array bounds" (lang_design.rst rule 6). "For horizontal offsets, GTScript will automatically take care of the margins and leave them untouched." (gtscript.rst)
- Halo *exchange* between MPI ranks is not part of GT4Py; the paper lists "a halo exchange library" as future integration. (GT4Py paper, section 4)

### Temporaries (cartesian)

- Declared implicitly: "Fields appearing for the fist time on the lhs of expressions ... are considered local field variables and are treated as temporary fields. This gives GT4Py the ability to exploit the memory systems of the backend architectures, since their values are not observable outside the computations." (GT4Py paper, section 2.2)
- Default shape: "Variable declarations inside a computation are interpreted as temporary field declarations spanning the actual computation domain of the `computation` where they are defined." and they are uninitialised outside the interval that writes them. (lang_design.rst, "Variable Declarations")
- Temporaries get halos sized by extent analysis: "Backends are required to implement them using block-private halos." (gtir.py)

### Demotion (cartesian, OIR level)

Source: RAW/src/gt4py/cartesian/gtc/passes/oir_optimizations/temporaries.py and `caches.py` in the same folder.

- **Temporary -> scalar**, `LocalTemporariesToScalars`: "Replaces temporary fields accessed only within a single horizontal execution by scalars."
- **Temporary -> scalar**, `WriteBeforeReadTemporariesToScalars`: "Replaces temporary fields that are always written before read by scalars." Only for temporaries accessed at offset `(0,0,0)` and whose first access is an unconditional write.
- **Temporary -> 2D buffer**, `IJCacheDetection`: in `PARALLEL` loops, a temporary with no vertical offsets gets an `IJCache`. "IJ-caches are used in purely horizontal k-parallel stencils and replace the fully 3D temporary field by 2D buffers (in block-local shared memory on GPUs and thread-local memory on CPUs)."
- **Field -> ring buffer in k**, `KCacheDetection`: this is the rolling-window storage. "K-caches are used in vertical sweeps, most notably tridiagonal solvers. They cache values from vertical accesses in a ring buffer, that is shifted on each loop iteration. K-cache values can optionally be filled with values from global memory or flushed to global memory, then acting like normal temporary fields, but only requiring one read operation per loop iteration, independent of the number of vertical accesses. ... When fills and flushes are omitted, all field accesses are replaced by just a few registers."
  - Inferred automatically for a field in a `FORWARD`/`BACKWARD` loop when: it is accessed at more than one distinct offset, has no horizontal offsets, no variable-offset reads, all `|k offset| <= max_cacheable_offset` (default 5), and every loop section has exactly one horizontal execution. Starts as `KCache(fill=True, flush=True)`.
  - `PruneKCacheFills` drops the fill unless "There is a read with offset in the direction of looping" or "The first centered access is a read access."
  - `PruneKCacheFlushes` drops the flush when "All accesses to the field are read-only in the current vertical loop" or (for temporaries) "There are no read accesses to the field in a following loop."
  - The window length is not stored in OIR; the node is only `KCache(name, fill, flush)`. It is emitted as `.k_cached(cache_io_policy::fill(), cache_io_policy::flush(), name)` and GridTools C++ sizes the buffer from the accessor extents. (RAW/src/gt4py/cartesian/gtc/gtcpp/gtcpp_codegen.py). **[UNVERIFIED]** I did not open the GridTools C++ sources or docs to confirm how the ring buffer is sized and shifted there.
- **Where caches actually apply: only the `gt:*` back ends.** The NumPy back end skips `IJCacheDetection, KCacheDetection, PruneKCacheFills, PruneKCacheFlushes` (numpy_backend.py); the DaCe back end does the same ("Deactivate caches", dace_backend.py) and its lowering raises `NotImplementedError("Caches are not supported in this prototype.")` if any remain (RAW/src/gt4py/cartesian/gtc/dace/oir_to_treeir.py).
- User-declared 2D temporaries are an experimental feature: `tmp_2D: Field[IJ, np.float64] = 0`, with the caveat "GridTools C++ does not natively offer 2D temporaries." (RAW/docs/development/ADRs/cartesian/experimental/2d-temporaries.md)

### gt4py.next

- Program-level fields are always caller-owned: "All the fields used by a program are allocated outside of it, including the ones for intermediate results." (programs.md)
- Inside an operator, intermediates are either fused away or become compiler temporaries. gtfn runs `apply_common_transforms(..., extract_temporaries=True, unroll_reduce=True)` (gtfn_module.py); `create_global_tmps`: "Given an `itir.Program` create temporaries for intermediate values. This pass looks at all `as_fieldop` calls and transforms field-typed subexpressions of its arguments into temporaries." (RAW/src/gt4py/next/iterator/transforms/global_tmps.py). The temporary's domain comes from domain inference; it is a full field over that domain.
- Scan results are full fields: "The whole state is stored at every level, so the result of `running_stats` is a `RunningStats` of two fields. The field operator calling it decides which of them are needed." (scan-operators.md). The carry between levels is a scalar (or tuple of scalars) in the generated loop; unused state components can then be removed by dead-code elimination / tuple collapsing. I found **no pass in gt4py.next that infers a rolling window or ring buffer** for a field read at several vertical offsets; that inference exists only as the cartesian K-cache. **[UNVERIFIED as a negative]**: based on the pass list in pass_manager.py and the DaCe auto-optimiser arguments, not on an exhaustive read of every transformation file.
- DaCe back end: intermediates are SDFG "transients". Their lifetime is a `TransientMemoryMode` (`SCOPED`, `PERSISTENT`, `POOL`, `EXTERNAL`); `gt_auto_optimize` defaults to `POOL`; an optional `reuse_transients` runs "the `TransientReuse` transformation, might reduce memory footprint". (RAW/docs/development/ADRs/next/0027-External_Workspace_Memory.md, RAW/src/gt4py/next/program_processors/runners/dace/transformations/auto_optimize.py). CHANGELOG 1.2.7: "Default to persistent memory for temporary fields in the DaCe CPU backend."

---

## 5. Optimisations and where they sit

### cartesian: OIR `DefaultPipeline`, in order

From RAW/src/gt4py/cartesian/gtc/passes/oir_pipeline.py (`all_steps`); each is skippable and back ends can supply their own `oir_pipeline`:

1. `AdjacentLoopMerging`: merges consecutive vertical loops with the same loop order and touching interval bounds into one loop with several sections (vertical_loop_merging.py).
2. `HorizontalExecutionMerging`: stage merging; fuses consecutive horizontal executions when no horizontal-offset dependency crosses them.
3. `OnTheFlyMerging`: "Merges consecutive horizontal executions inside parallel vertical loops by introducing redundant computations." i.e. recompute a producer at each offset it is read at, instead of storing it. Limits "are totally arbitrary" (`max_horizontal_execution_body_size = 100`).
4. `LocalTemporariesToScalars`, 5. `WriteBeforeReadTemporariesToScalars`: demotion (section 4).
6. `MaskStmtMerging`, 7. `MaskInlining`: conditional clean-up.
8. `UnreachableStmtPruning`, 9. `NoFieldAccessPruning`: dead code.
10. `IJCacheDetection`, 11. `KCacheDetection`, 12. `PruneKCacheFills`, 13. `PruneKCacheFlushes`: buffer demotion (GridTools back ends only).

All of these are back-end neutral rewrites of one IR; target-specific work happens after OIR.

### cartesian: DaCe back end

- Schedule decisions are made on DaCe's schedule tree before an SDFG exists: "DaCe's schedule tree is ideally suited for schedule-level optimizations like loop re-ordering or loop merges with over-computation." (dace-schedule-tree.md)
- Loop order is matched to memory layout with `SwapHorizontalMaps` and `PushVerticalMapDown`; for GPU or threaded CPU the sequential K loop is pushed inside the horizontal map "to maximize parallelism". Then `stree.as_sdfg(simplify=True, skip={...})`, `MapCollapse` repeatedly, and `sdfg.simplify`. (RAW/src/gt4py/cartesian/backend/dace_backend.py, RAW/src/gt4py/cartesian/gtc/dace/passes/__init__.py)
- Map schedule is chosen by device: `GPU_Device` on GPU, `CPU_Multicore` (OpenMP) or `Sequential` on CPU. (RAW/src/gt4py/cartesian/gtc/dace/oir_to_treeir.py, `_resolve_map_schedule`)
- Why DaCe at all: "Stencil-only optimizations don't cut through this. DaCe allows us to do (data-flow) optimization on the full program, not only inside stencils." (RAW/docs/development/ADRs/cartesian/backend/dace.md). The FV3 paper reports the result: "The workflow utilizes both local and full-program optimization, as well as user-guided fine-tuning ... achieving speedups of up to 3.92x over the tuned production implementation". (FV3/DaCe paper abstract)

### next: GTIR passes

From RAW/src/gt4py/next/iterator/transforms/pass_manager.py, `apply_common_transforms`, roughly in order: `MergeLet`, `InlineFundefs`, `NormalizeShifts`, `InlineLifts`, tuple expansion, `dead_code_elimination`, `InlineDynamicShifts`, `InferDomainOps`, `infer_domain.infer_program`, `prune_empty_concat_where`, `RemoveBroadcast`; then a fixed-point loop (max 10 rounds) of `InlineLambdas`, `ConstantFolding`, `CollapseTuple`, `InlineScalar`, `FuseAsFieldOp` ("Merge multiple `as_fieldop` calls into one", i.e. loop fusion at IR level); then `CommonSubexpressionElimination`, optional `create_global_tmps`, `FuseMaps`, optional `UnrollReduce`.

- gtfn does all optimisation here; the C++ back end is deliberately dumb: "The backend will not be able to transform the IR, therefore any patterns that need IR transformations need to happen before C++ code generation." (ADR 0006)
- The DaCe route runs only the lighter `apply_fieldview_transforms` (inlining, DCE, domain inference) and leaves fusion to the SDFG level. Optional GTIR-level "scan-input fusion" (`fuse_scan_inputs`) merges producers into the scan before lowering. (RAW/src/gt4py/next/program_processors/runners/dace/workflow/translation.py, `_preprocess_program`)

### next: DaCe SDFG transformations

`gt_auto_optimize` docstring (RAW/src/gt4py/next/program_processors/runners/dace/transformations/auto_optimize.py): "The initial SDFG is assumed to have a very large number of rather simple Maps." Steps: "An initial simplification ... The top level Maps are optimized, the goal of this step is to increase the computational intensity. This is mostly, but not limited to fusing then together. ... The interior dataflow of the top level Maps are optimized. ... The Maps are configured. This involves setting their iteration order, such that the unit stride dimension is associated to the `x` block (GPU) or inner most loop-nest (CPU). But it also involves moving everything to GPU, if needed and setting the block size. ... The transients are processed". Options visible in the signature: loop blocking (`blocking_dims`, `blocking_size`), `scan_loop_unrolling`, vertical/horizontal map split-fusion, GPU block sizes and launch bounds, `fuse_tasklets`, `reuse_transients`.

The SDFG handed to these passes must obey a canonical form (RAW/docs/development/ADRs/next/0018-Canonical_SDFG_in_GT4Py_Transformations.md), e.g. "It is invalid to call DaCe's simplification pass directly ... The only valid way to call _simplify()_ is to call the `gt_simplify()` function provided by GT4Py."

DaCe concepts used (DaCe docs, https://spcldace.readthedocs.io/en/latest/sdfg/ir.html): tasklets "are the computational nodes of SDFGs"; a Map is "A scope that denotes parallelism"; optimisation is by "transformations, passes, or auto-tuning" (https://spcldace.readthedocs.io/en/latest/optimization/optimization.html).

---

## 6. Back ends and GPU lowering

### cartesian back ends on `main`

Registered names (quickstart.rst list plus RAW/src/gt4py/cartesian/backend/{gtcpp_backend,numpy_backend,dace_backend,debug_backend}.py):

| Name | Target | Mechanism |
| --- | --- | --- |
| `numpy` | CPU, Python | generated vectorised NumPy module, "a vectorized Python backend" |
| `debug` | CPU, Python | plain Python loops, "used for prototyping new features" |
| `gt:cpu_kfirst` | CPU, C++ | GridTools stencil library, "performance-optimized for x86 architecture" |
| `gt:cpu_ifirst` | CPU, C++ | GridTools, "targeting many core architectures" |
| `gt:gpu` | NVIDIA GPU | same generated GridTools code compiled with the GridTools `gpu` back end; bindings file is `.cu`; `languages = {"computation": "cuda"}` |
| `dace:cpu`, `dace:cpu_kfirst`, `dace:cpu_KJI` | CPU, C++/OpenMP | SDFG code generation; variants differ only in layout / loop order (ADRs dace-cpu-kfirst.md, dace-cpu-KJI.md) |
| `dace:gpu` (and `dace:gpu_IJK` in source) | GPU | SDFG with `GPU_Device` maps; "we get support for both, NVIDIA and AMD cards, with the `dace:gpu` backends" (dace.md) |
| `cuda` | removed in 1.1.0 | hand-written CUDA via CUIR; "only targets NVIDIA cards" (archived ADR) |

- **How one stencil reaches several targets:** the same Definition IR -> GTIR -> OIR is produced for any `backend=` string; the back end class picks the OIR pipeline (e.g. skipping caches) and the last IR + code generator. For `gt:*` the *identical* generated `computation.hpp` is specialised only by a template tag (`gt_backend_t` = `cpu_ifirst` / `cpu_kfirst` / `gpu`), so CPU/GPU portability is delegated to GridTools C++. (`GTExtGenerator.__call__` in gtcpp_backend.py)
- **CuPy** is not a code-generation target in cartesian; it is the array type for GPU storage ("a `cupy.ndarray` (for GPU backends)", quickstart.rst) and an install extra (`cuda12`, `cuda13`, `rocm6`, `rocm7` in RAW/pyproject.toml).
- **GPU kernels in DaCe:** "Each Map scope that has a GPU_Device schedule will create a GPU kernel call. The number of blocks, and threads in each block, are determined by the Map's parameters." "The GPUTransformSDFG transformation takes an existing SDFG and transforms it into a GPU program." (https://spcldace.readthedocs.io/en/latest/optimization/gpu.html)
- **JIT and caching:** code is generated and compiled when the decorator runs. "GT4Py takes your stencils written in GTScript and generates optimized C++ code, which is compiled just-in-time" (index.rst). "The generated code is written to and compiled in a local '.gt_cache' folder. Subsequent invocations will check whether a recent version of the stencil already exists in the cache." (quickstart.rst). The key is a fingerprint of source, externals, annotations and build options; "This caching is based on fingerprinting in such a way that code reformatting would not trigger a new compilation." (GT4Py paper, section 2.3; implementation in RAW/src/gt4py/cartesian/caching.py, `stencil_id`). Location is controlled by `GT_CACHE_ROOT` / `GT_CACHE_DIR_NAME` (README).

### gt4py.next back ends

- Exported: "`gtx.dace_cpu` Code generated and optimized with the DaCe framework, for CPUs; `gtx.dace_gpu` The same for GPUs; `gtx.gtfn_cpu` C++ code using the GridTools library, for CPUs; `gtx.gtfn_gpu` The same for GPUs". (running.md; RAW/src/gt4py/next/__init__.py)
- Embedded (no back end): "the code is executed by the Python interpreter. Every operation on fields is evaluated by the array library holding their data, which is NumPy for fields allocated in the default way. Other libraries, such as CuPy or JAX, are selected when allocating the fields". So CuPy *is* an execution route here, as an eager array back end rather than a compiled kernel. (running.md)
- gtfn GPU: the same generated C++ is instantiated with `gridtools::fn::backend::gpu<generated::block_sizes_t>{}` and header `gridtools/fn/backend/gpu.hpp` for `DeviceType.CUDA | DeviceType.ROCM`, versus `gridtools::fn::backend::naive{}` for CPU. (RAW/src/gt4py/next/program_processors/codegens/gtfn/gtfn_module.py). Note the CPU choice is the `naive` GridTools fn back end; **[UNVERIFIED]** whether that is single-threaded in practice (I did not read the GridTools header).
- DaCe GPU: `gt_gpu_transformation` / `gt_auto_optimize(gpu=True)` move maps to the device and set thread-block sizes (default `gpu_block_size=(32, 8, 1)`). (translation.py, auto_optimize.py)
- Scans in the back ends: gtfn has dedicated `ScanPassDefinition` / `ScanExecution` nodes (gtfn_ir.py). DaCe has no scan primitive; the ADR's plan was "Use a DaCe map for the parallel dimensions of the scan, and implement the scan dimension as a nested SDFG with a sequential loop represented by a state machine" (RAW/docs/development/ADRs/next/0014-DaCe_backend.md), implemented in RAW/src/gt4py/next/program_processors/runners/dace/lowering/gtir_to_sdfg_scan.py, whose docstring warns "The current GTIR representation of the scan operator is based on iterator view. This is likely to change in the future, to enable GTIR optimizations for scan."
- **JIT and caching:** "By default the compilation is done _just in time_: the first call generates the code, compiles it and runs it, and the next calls only run it." Ahead-of-time is `program.compile()`. Build cache: `GT4PY_BUILD_CACHE_LIFETIME` = `session` (default, deleted at exit) or `persistent`; `GT4PY_BUILD_CACHE_DIR`. "With the default settings every run of an application compiles its programs again." (running.md)
- Cache key: "an iterative Merkle-style content hash over the object graph"; "The OTF build cache (`CachedStep`) keys compiled artifacts by a fingerprint of the workflow step **and** its input". (RAW/docs/development/ADRs/next/0023-Fingerprinting.md)
- Specialisation: `static_params` compile one variant per value; `static_domains=True` fixes field sizes at compile time. "We currently recommend using static domains: the optimizations for domains which are only known at run time are not as good." (running.md)

---

## 7. What is rejected or hard

### cartesian

- Statement vocabulary is small. Paper: "Currently, GTScript supports only two kind of statements in the body of with interval: assignments and if-else control-flow operations." (GT4Py paper, section 2.2). The current source additionally has `while` (below) and horizontal regions.
- Data-dependent `if` on a field is allowed but is *masked execution*, not branching: "The condition is evaluated for all gridpoints and stored in a mask. Each statement inside the if and else branches is executed according to the same rules as statements outside of branches." (`FieldIfStmt`, gtir.py). In OIR this is `MaskStmt`.
- `while` loops: "GTScript has limited support for while loops, which iterate a set of statements nested inside it a number of times until all IJ points fail the condition. Note that this means certain IJ indices could execute the statements a different number of iterations." Constraint: "In a while loop all variables must not be written and read with a horizontal offset." (lang_design.rst "Loops"; gtir.py `While`). No `for` loops over grid points.
- Offsets must be compile-time constants, except in K: `VariableKOffset` ("Variable vertical index must be an integer expression") and the experimental absolute index `field.at(K=...)` (`AbsoluteKIndex`: "Restrictions: Centered I/J; No data dimensions; Read-only"). Both are banned for read+write of the same field in `PARALLEL` loops. Variable-offset reads also disable K-caches. (RAW/src/gt4py/cartesian/gtc/common.py, gtir.py, caches.py; ADR RAW/docs/development/ADRs/cartesian/experimental/indexing-absolute-k.md)
- No writes at horizontal offsets, no horizontally shifted self-assignment, no K-offset self-dependence in `PARALLEL` (section 2).
- Intervals may not overlap within a computation ("Overlapping intervals detected"); no assignment to several targets; no function calls in `if` conditions; no recursion ("Found recursive function call"); no `*args`/`**kwargs`. (gtscript_frontend.py error messages)
- No stencil-to-stencil calls (gtscript.rst). Program-level structure between stencils is ordinary Python, which is exactly what the DaCe "orchestration" work in the FV3 paper addresses.
- Fixed IJK world: 1D temporaries and other shapes are "ill-defined within `gtscript` which pre-supposes that the horizontal dimensions are always computed upon" (2d-temporaries.md).
- New features may be missing in some back ends: experimental features "generally might not be available in all backends" (RAW/docs/development/ADRs/cartesian/README.md).

### next

Explicit table in field-operators.md, "Unsupported Python, and what to use instead":

| Not supported | Use instead |
| --- | --- |
| "`for` and `while` loops" | "Field expressions, or a scan operator" |
| "`if` with a field as condition" | "`where` or `concat_where`" |
| "Indexing a field, `a[i, j]`" | "Premap, `a(I + 1)`" |
| "Modifying an argument in place" | "Return a new field" |
| "Calling NumPy or other Python functions" | "The built-in functions, or compute the value before the call" |

- `where(mask, a, b)`: "Both `a` and `b` are computed at all the points." `if` takes a scalar condition only and is "meant for configuration options". Inside a scan body, where everything is scalar, ordinary `if` and conditional expressions work. (field-operators.md, scan-operators.md)
- Scans: vertical axis only, one direction per operator, state must have the same type as `init` and the return value, no neighbour access inside the body, "A scan operator needs at least one field argument". No early exit and no data-dependent trip count. (scan-operators.md)
- Programs: "The body of a program can only contain calls to operators. Assignments, conditionals, loops and `return` are not supported." (programs.md)
- Dynamic (data-dependent) offsets are only partly supported: they are inlined early because "domain inference does not support dynamic offsets yet". (pass_manager.py comment)
- No implicit type promotion ("Mixing data types, `2 * a`" is rejected).

---

## 8. Maturity

- **Version:** 1.2.7, uploaded 2026-12-10T15:31:35 (PyPI JSON; CHANGELOG heading "## [1.2.7] - 2026-12-10"). 32 releases on PyPI from 1.0.0 (CHANGELOG: 2022-12-21). Recent cadence is roughly every two to four weeks (1.2.3 2026-10-05, 1.2.4 2026-11-04, 1.2.5 2026-11-18, 1.2.6 2026-11-24).
- **Development status classifier:** "Development Status :: 4 - Beta". (PyPI JSON)
- **Licence:** BSD-3-Clause (`license = 'BSD-3-Clause'` in RAW/pyproject.toml; README; SPDX headers "Copyright (c) 2014-2024, ETH Zurich"). **[STALE elsewhere]** older releases (0.x, early 1.0.x) were GPL-3.0-or-later according to my recollection; I did not verify the date of the relicensing in a primary source. **[UNVERIFIED]**
- **Python:** `>=3.12, <3.15` (PyPI `requires_python`). Key pins: `dace==2.0.0b2` (a beta), `gridtools-cpp>=2.4.0,==2.*`, `numpy>=2.1.0`. (RAW/pyproject.toml)
- **Maintainers:** package author "ETH Zurich <gridtools@cscs.ch>" (PyPI). AUTHORS.md lists 36 people, mostly "ETH Zurich - CSCS" and "ETH Zurich - EXCLAIM", plus MeteoSwiss, SSAI/NASA-GSFC, NOAA-GFDL, ECMWF and the Allen Institute for AI. Cartesian ADRs come from the NASA/NOAA side (GEOS, FV3 use cases); next ADRs from CSCS/EXCLAIM (authors named in ADR headers, e.g. Hannes Vogt, Till Ehrengruber, Enrique González Paredes, Philip Müller, Edoardo Paone). (RAW/AUTHORS.md, ADR files)
- **Users named in sources:** FV3 dynamical core / Pace (FV3/DaCe paper), GEOS physics (2d-temporaries ADR), the Tasmania isentropic model (GT4Py paper). ICON4Py as a gt4py.next user is stated in the task brief and is consistent with the EXCLAIM authorship, but I did not fetch an ICON4Py source. **[UNVERIFIED]**
- **Stability caveats found:** the cartesian DaCe back end depends on a GridTools fork branch of DaCe until schedule trees are merged upstream ("we stay on a branch that lives on the GridTools fork", RAW/docs/development/ADRs/cartesian/backend/dace-version.md, possibly superseded by the `dace==2.0.0b2` pin); the cartesian user docs still contain text that predates the current validators (section 2); the 2023 paper describes a superseded IR stack (section 3).
- **Not checked:** GitHub stars, open issue counts, CI status, contributor activity (GitHub API unavailable in this session). **[UNVERIFIED]**

---

## Comparison notes for the actuarial converter

These are my reading of the evidence above, not statements from GT4Py sources.

| Aspect | Month-loop converter | GT4Py cartesian | GT4Py next |
| --- | --- | --- | --- |
| Sequential axis | month `t`, found from recursion | `K`, fixed by the language | any `VERTICAL` dimension, named in `scan_operator(axis=...)` |
| Parallel axis | policy | `I`, `J` | all non-scan dimensions (columns) |
| Who decides loop direction | inferred from `t-1` / `t+1` references | user writes `FORWARD` / `BACKWARD`; offsets are then checked | user writes `forward=True/False` |
| Recurrence form | memoised `f(t)` calling `f(t-1)` | in-place field update reading `f[0,0,-1]` | pure step function `(state, inputs) -> state` |
| Statement order inside a step | derived from the call graph | textual order | textual order within the scan body; dataflow between operators |
| Rolling storage | small ring buffers, inferred | K-cache ring buffer, inferred (offset <= 5, no horizontal or variable offsets), GridTools back ends only | none inferred; carry is a scalar tuple, outputs are full fields |
| Scalar demotion | (yours) | `LocalTemporariesToScalars`, `WriteBeforeReadTemporariesToScalars` | fusion + DCE; DaCe transient handling |
| Neutral schedule IR | your schedule | OIR (`VerticalLoop` / `VerticalLoopSection` / `HorizontalExecution` + cache annotations) | GTIR (`SetAt` of `as_fieldop` / `scan`) |
| GPU route | kernels from the schedule | GridTools C++ `gpu` tag, or DaCe `GPU_Device` maps | GridTools fn `gpu` back end, or DaCe |

Points worth taking from GT4Py:

1. The closest structural match to "neutral schedule plus ring buffers" is **OIR with `KCache(fill, flush)` annotations**. The fill/flush pruning rules are a compact statement of when a window must be loaded from, or written back to, full storage.
2. GT4Py never *discovers* the sequential order from recursive definitions; the user supplies it. Deriving the month loop from memoised recursion is a step GT4Py does not have.
3. The DaCe back ends drop the ring-buffer optimisation entirely and rely on map fusion and transient handling instead, so "window storage" is not a universal lowering even inside one project.
4. In gt4py.next a lag of more than one step has to be put into the scan state by hand (tuple state), which is the manual version of what a ring buffer does.
