# REPTILE ("Replite"): how it tiles recurrences and lowers them to loops

Research date: 2026-12-11.

## Identification

- **"Replite" is REPTILE.** No recurrence or loop-lowering system named Replite/RepLite/REPLite exists; the name is a letter transposition of REPTILE ("Recurrences with Performant Tiling", Section 1). The requester confirmed this identification and supplied the paper.
- **Paper:** Muhammad Usman Tariq, Shiv Sundram, Fredrik Kjolstad (Stanford), "REPTILE: Performant Tiling of Recurrences", Proc. ACM Program. Lang. 9, OOPSLA2, Article 296 (October 2025), 27 pages. DOI https://doi.org/10.1145/3763074 . Received 25 March 2025, accepted 12 August 2025, published 9 October 2025; CC BY 4.0. Metadata: https://api.crossref.org/works/10.1145%2F3763074
- **Text read:** the published version from the NSF public access repository, https://par.nsf.gov/servlets/purl/10664651 (record: https://par.nsf.gov/biblio/10664651-reptile-performant-tiling-recurrences ), and the requester's copy of the same paper. Read in full except the reference list; figures were read only through captions and the text that survives PDF extraction.
- **Not on arXiv** as far as an arXiv title search shows (no hit for "Performant Tiling of Recurrences", http://export.arxiv.org/api/query?search_query=ti:%22Performant+Tiling+of+Recurrences%22 ).
- **Relation to the group's other work:** REPTILE builds on RECUMA (see `recuma.md`) and is cited by the later Cyclotron paper as a single-processor system: "RECUMA ... and REPTILE ... showed how user-provided recurrences, along with user-provided schedules can be lowered to C code that runs on a single processor" (Cyclotron, Section 1, https://arxiv.org/abs/2511.09987 ). REPTILE is not Cyclotron's implementation name.

### Other things named "replite" (all unrelated)

- `jtpio/replite`: "An embeddable REPL powered by JupyterLite"; PyPI package `replite` 0.1.1, "Custom JupyterLab Extension for the embeddable replite console". https://github.com/jtpio/replite , https://pypi.org/pypi/replite/json
- `lichuang/replited` (SQLite replication, Rust) and `erfanium/replite` (SQLite binlog replication, Rust). https://api.github.com/search/repositories?q=replite
- About 120 other GitHub repositories matching "replite" are personal Replit exports, crawlers and empty repositories; none concerns compilers (same search URL; first 50 results inspected).
- crates.io and npm searches for "replite" return only Replit-related packages. https://crates.io/api/v1/crates?q=replite
- arXiv full-text search for "replite" returns 11 papers, none about a compiler of that name. http://export.arxiv.org/api/query?search_query=all:replite

Unless another URL is given, every statement below is from the paper (https://par.nsf.gov/servlets/purl/10664651), cited by section.

Marks: **[verified]** = stated in the paper; **[inference]** = my reading, not stated; **[not verified]** = could not be checked.

Headline for the comparison: REPTILE is a cache-tiling extension of RECUMA for dense linear-algebra solvers. The user writes array recurrence equations plus a schedule (loop order, tile size, mappings of tiles to BLAS/LAPACK routines); the compiler splits the iteration space into tiles, works out which simplified recurrence each tile computes, orders the tiles by dependencies, and emits sequential C that mixes generated loops with calls to Intel MKL. It does not take recursive host-language code, does not choose storage, and has no GPU or SIMD back end. It overlaps with a per-policy month-loop converter only in the general idea "check a loop order against recurrence dependencies".

## 1. What the user writes

- **[verified]** Two inputs: "the recurrence equations expressed in a recurrence language, [and] a schedule specifying loop order (which determines the tiling direction, e.g., tiling rows vs. columns), tile size, and external function mappings" (Section 4).
- **[verified]** Equations are strings in RECUMA's recurrence language, passed through a Python-embedded front end (Fig. 6; Data Availability Statement). Example (Fig. 6):
  ```
  cholRec1 = Recurrence("L[i,j] = (A[i,j]-sigma(k,0,j, L[j,k]*L[i,k]))/L[j,j] : 0<=k<j<i<N")
  cholRec2 = Recurrence("L[i,j] = sqrt(A[i,j]-sigma(k,0,j, L[j,k]*L[j,k])) : 0<=k<j==i<N")
  recProgram = RecurrenceProgram([cholRec1, cholRec2])
  recProgram.schedule.ordering = [j,i,k]   # tiling direction is j, the first var
  recProgram.schedule.tileSize = 1000
  isValidMap = recProgram.schedule.map(mapping, lib[tri])
  rin = recProgram.codeGen()
  output = rin.cCodeGen()
  ```
- **[verified]** External functions are registered with a "capability" written as a recurrence in the same language, plus a signature; the user then gives a mapping of tensors and index variables from the capability to a tile, e.g. `mapping = "trsm([A,L,L], [i,j,k, j0,j1,j1,N])"` (Fig. 6, Sections 7.1, 7.2).
- **[verified]** "The recurrence input languages for both [RECUMA and REPTILE] are the same, whereas REPTILE's scheduling language is different to allow for tiling and mapping" (Section 10).
- **[verified]** The language has index-variable constraints (`j<i`, `j=i`), several interleaved equations writing different parts of one result, and non-distributive outer operations over reductions such as `sqrt` over a sum (Section 3).
- **[inference]** As with RECUMA, there is no analysis of Python functions, recursion or memoisation: Python only carries the equation strings and schedule.

## 2. Dependency analysis

- **[verified] Two levels.** "REPTILE manages dependencies at two levels: between tiles and within tiles, creating a hierarchical dependency management system" (Section 6). Within a tile the method is RECUMA's; the new part is the tile level.
- **[verified] Mechanism 1, loop iteration readiness** (Section 6.1): what is known to be computed at the start of each loop iteration, derived from which output dimension the loop variable indexes. For a loop with current lower bound `l0` over dimension `d'`: all values with index below `l0` in `d'` are computed, for the full extent of the other dimensions. For column tiling, `L(:, :j0)` is computed at the start of tile iteration `t`. This is RECUMA's "inductive assumptions", "extended ... to reason about loops over tiles".
- **[verified] Mechanism 2, computation state tracking** (Section 6.2): after a tile is placed, regions of the output that no later tile writes are marked "computed", so later tiles in the same tile-loop iteration can read them. Within a tile it "follows RECUMA's approach"; the paper defers details to RECUMA.
- **[verified] Placement rule:** "code for a tile can only be placed into the IR once the tiles it is dependent on are computed" (Section 6, Algorithm 2). Unlike RECUMA, one recurrence can appear in several tiles; each tile "maintains its own isolated dependency analysis, while respecting cross-tile dependencies".
- **[verified] Self-dependency and mutual recursion:** handled as in RECUMA; the running example is Cholesky with two mutually dependent equations (Sections 2, 6).
- **[verified] Cycles between tiles are an error, not something resolved:** "If the lowering process indicates that a particular tile can't be placed because its dependencies can't be satisfied, it means that tiling isn't possible for that recurrence and schedule, and REPTILE will inform the user accordingly ... If a different recurrence had circular dependencies between a lower and upper block, column-wise tiling would be impossible" (Section 6). Also Section 4: if no program respects the loop order and the dependencies, "the compiler reports an error".
- **[verified] Several indices** are the normal case (2-D outputs, 3-variable nests, triangular domains).
- **[inference] Look-ahead** (reading a value at a larger index than the one being written) is not discussed. All examples read smaller indices, and the readiness rule only asserts values below the loop's lower bound, so forward references would presumably fail placement under an ascending loop. Descending loops are not mentioned. **[not verified]**

## 3. How the execution order is derived, and who decides

- **[verified] The user decides loop order, tile size and mappings; the compiler validates and fills in the rest.** The tiling direction is simply the first variable of the user's loop order: "REPTILE selects the tiling direction based on the outermost loop variable in the user-specified loop order" (Section 5.1). Tile size "is specified by the user in the schedule" (Section 5.2). There is no automatic search or cost model; the evaluation picks the best tile size by trying several (Section 9.1).
- **[verified] Tiling algorithm** (Algorithm 1, Section 5):
  1. Tiling variable `v` gets bounds `v0 = t*Ts`, `v1 = (t+1)*Ts` for tile-loop iteration `t`.
  2. Every other variable may lie in one of three ranges relative to those bounds: `[0,v0)`, `[v0,v1)`, `[v1,N)`. All combinations give candidate tiles (9 for Cholesky).
  3. Filter: keep a tile only if it intersects the iteration space of some recurrence (4 remain for Cholesky).
  4. Simplify: intersect each recurrence with the tile bounds. Where a reduction is cut off by the tile bound, the outer non-distributive operation (subtract/divide/sqrt) is dropped, so different tiles compute different recurrences (the four Cholesky tiles become SYRK, POTRF, GEMM, TRSM).
  5. Order tiles by ascending bounds, first on non-reduction variables (those indexing the output), then on reduction variables (Section 5.5).
- **[verified]** Tiles are then lowered one by one into an initially empty loop nest in the IR "Recurrence Index Notation" (RIN), with the dependency checks of Section 6. RIN is RECUMA's IR plus a production for external function calls (Fig. 13).
- **[verified] One tiling level per schedule.** Multi-level (recursive) tiling is expressed by mapping a tile to another REPTILE-generated function (Sections 4, 7).

## 4. Storage (full history versus rolling)

- **[verified]** Storage is not a subject of the paper. Recurrences are treated as in-place computations on whole arrays: "Recurrences are in-place computations that use previously computed values to compute the current value" (Section 3). Generated functions take full arrays (`double* L, double* A`, Fig. 5).
- **[inference]** There is no storage-format input (RECUMA's dense/compressed `Storage` declarations do not appear in REPTILE's example), no sparse support described, and no reduction of an array to a rolling window or ring buffer. All evaluated kernels keep the whole output matrix, which is the result the user wants.
- **[not verified]** Whether RECUMA's timestep variables are accepted by REPTILE; the paper does not mention them.

## 5. Code generation targets

- **[verified]** Output is C: "This RIN is then lowered to executable C code ... a straightforward translation of the loop structures, arithmetic operations, and dependencies captured in the RIN into C code" (Section 8), built on RECUMA's approach.
- **[verified] External library mapping** (Section 7): a tile's loop nest is replaced by a call when the user's mapping is verified. Verification checks that the tile's expression and its iteration space are equivalent to the function's capability, by AST equivalence under the user-supplied tensor and variable renaming; inequalities are made part of the AST so triangular domains are checked too (Sections 7.1, 7.2). Derived from Mosaic (Bansal et al. 2023). "REPTILE currently includes eighteen external functions"; users can register more, including REPTILE-generated functions.
- **[verified]** Evaluated external target: Intel MKL; generated code compiled with gcc 9.4 (Section 9).
- **[verified by absence]** No GPU back end, no explicit SIMD or vectorisation, no threading or OpenMP in the generated loops: none of these is mentioned as a feature. Cyclotron describes REPTILE's output as C "that runs on a single processor" (https://arxiv.org/abs/2511.09987 , Section 1). The conclusion presents heterogeneous and distributed targets as future direction: "lays the foundation for creating a compiler for recurrences that ... can hence target single node, heterogeneous, and distributed memory machines alike" (Section 11).
- **[not verified]** Whether MKL ran multithreaded in the benchmarks; the paper states only the machine (20-core Xeon Silver).

## 6. What is unsupported or left to the user

- **[verified]** LU with pivoting: "We leave computing LU with pivoting as future work, as it requires swapping rows" (Section 9).
- **[verified]** Schedules whose tiles have circular dependencies are rejected (Section 6).
- **[verified]** No automatic choice of loop order, tiling direction, tile size or mapping; results depend on "good tiling specifications" (Abstract). A poor direction can leave tiles unmappable: for LU, `i` or `j` tiling gives tiles that "do not map ... to BLAS or LAPACK calls" (Section 9.4).
- **[verified]** One level of tiling per schedule, along one direction (the outermost loop variable) (Sections 4, 5.1).
- **[inference]** Not covered: sparse arrays, general host-language recursion, data-dependent control flow or indices, look-ahead, storage reduction, parallel or GPU code.

## 7. Reported results

- **[verified] Setup:** 20-core Intel Xeon Silver, 50 MiB L3; gcc 9.4, Ubuntu; baselines Intel MKL for solvers and Parasail for sequence alignment (Section 9).
- **[verified] Speedup over MKL with the best tile size** (Abstract; Section 9, Figs. 20, 21): LU without pivoting 0.79 to 1.27x; Cholesky 0.97 to 1.21x (peak about 1.2x at n=5000); lower-triangular inversion (TRTRI) 1.61 to 2.72x; TRSM 1.01 to 1.14x. These kernels call MKL routines per tile, so the gain comes from the decomposition and tile size, not from generated loops.
- **[verified] Internal inconsistency:** the abstract gives 1.61 to 2.72x for TRTRI, while Sections 9.1 and 9.4 say "up to 1.6x" and "1.4x (row) and 1.6x (col)" for the largest sizes.
- **[verified] Triangular solve (TRSV):** mapping only the matrix-vector product and leaving the small solve as generated loops beats both MKL and the fully mapped version, up to 1.4x (Section 9.5).
- **[verified] Unmapped loops are far slower than mapped tiles:** LU n=4000, 52.1 s unmapped (`jik`) versus 0.122 s mapped (`kij`) (Table 3). Unmapped Cholesky n=4096: 2.49 s untiled, 1.74 s at best tile size 1024; cache-miss rate and runtime correlate at 0.97 (Table 4, Section 9.3).
- **[verified] Needleman-Wunsch and Smith-Waterman** (no mappings, generated loops only): 1.14 to 1.73x over handwritten implementations (Abstract); tiled beats untiled; versus Parasail, both Smith-Waterman versions win and only the tiled Needleman-Wunsch wins (Section 9.6).
- **[verified] Compile time:** 0.01 to 0.30 s per kernel, independent of matrix size (Table 1).

## 8. Maturity

- **[verified]** Self-described "prototype compiler" (Section 1), "implemented in Python as a separate compiler from RECUMA" (Section 10).
- **[verified] Code:** only as a paper artifact on Zenodo, a Docker container: "REPTILE artifact", DOI https://doi.org/10.5281/zenodo.15761691 , issued 2025-06-27, resource type Software, licence CC BY 4.0 (DataCite record: https://api.datacite.org/dois/10.5281/zenodo.15761691 ).
- **[not verified]** Artifact contents and any licence file inside it: zenodo.org returned HTTP 403 to this session, so the archive was not inspected.
- **[not verified]** No public GitHub repository was found (GitHub repository searches "reptile recurrences tiling" and "reptile recurrence compiler" returned nothing); one may exist under another name.
- **[verified]** Last known activity: paper publication, 9 October 2025; ACM page showed 0 citations as of 8 February 2026 (cover sheet of the PDF). The group's later paper, Cyclotron (November 2025), is a separate system.

## Differences from RECUMA

| Aspect | RECUMA (OOPSLA1 2024) | REPTILE (OOPSLA2 2025) |
|---|---|---|
| Equation language | defines it | same language (Section 10) |
| Schedule | loop order, storage formats | loop order, tile size, external mappings |
| Arrays | dense and sparse | dense only shown **[inference]** |
| Dependencies | within one loop nest | hierarchical: between tiles and within tiles (Section 6) |
| Where an equation appears | exactly once in the IR | may appear in several tiles, simplified per tile |
| IR | RIN | RIN plus external call node (Fig. 13) |
| Output | C loops | C loops mixed with BLAS/LAPACK (MKL) calls |
| Code base | separate | separate Python implementation |

## Relevance to the actuarial converter

- **[inference]** Shared idea: a loop order is accepted only if, at each program point, everything the equation reads is known to be computed (readiness at loop entry plus state tracking inside the iteration). The converter's month loop with look-back reads is the one-dimensional case of this.
- **[inference]** Not shared: REPTILE never shrinks storage (no ring buffers), never derives the order itself, does not read host-language recursion, and has no GPU path. Its tiling targets cache reuse in O(n^3) dense kernels; a per-policy projection with a few scalars of state per month has no such reuse to exploit.
- **[inference]** Possibly transferable: describing library routines as recurrences and proving a sub-computation equivalent before substituting a call; and the "outer operation is dropped when a reduction is cut by a block boundary" rule, should the converter ever block the time axis.
