# RECUMA: how it turns recurrences into loops

Research date: 2026-12-11.

## Identification (found)

- **Paper:** Shiv Sundram, Muhammad Usman Tariq, Fredrik Kjolstad (Stanford), "Compiling Recurrences over Dense and Sparse Arrays", Proc. ACM Program. Lang. 8, OOPSLA1, Article 103 (April 2024), 26 pages. DOI https://doi.org/10.1145/3649820 (Crossref: published 2024-04-29, CC BY 4.0).
- **Name:** "we developed a compiler for recurrences called RECUMA (RECUrrence computation MAchine)" (Section 1).
- **Texts read in full:** the published version from the NSF public access repository, https://par.nsf.gov/servlets/purl/10638158 . The arXiv preprint (v1, 9 Sep 2023), https://arxiv.org/abs/2309.04660 , was downloaded and only skimmed; it has the same structure but slightly different wording.
- **Follow-up by the same group (abstract only read):** "Cyclotron: Compilation of Recurrences to Distributed and Systolic Architectures", Sundram, Balasingam, Zhang, Olukotun, Kjolstad, arXiv 2511.09987 (13 Nov 2025), https://arxiv.org/abs/2511.09987 . Targets distributed-memory CPU clusters and simulated systolic arrays, not GPUs.

Unless another URL is given, every quotation below is from https://par.nsf.gov/servlets/purl/10638158 , cited by section.

Marks: **[verified]** = stated in the paper; **[inference]** = my reading of what the paper implies, not stated; **[not verified]** = could not be checked.

Headline for the comparison: RECUMA is not a recursion-to-loop converter for general recursive, memoised code. It is a scheduling compiler in the TACO/Halide tradition: the user states array recurrences as equations and also supplies the loop order; the compiler checks that order against the dependencies, places statements in the loop nest, and emits C. Its focus is sparse/dense linear algebra and dynamic programming, not time-stepped per-entity projections.

## 1. What the user writes (input language/representation)

- **[verified]** Three separate inputs: equations, a schedule, and storage formats. "users specify a system of recurrences, the types of data structures that store inputs and outputs, and scheduling commands for optimization" (Abstract).
- **[verified]** The equations are a small declarative DSL extending tensor index notation, passed as strings through a Python front end. Example from Section 4.2:
  ```
  rec1 = "L(i,j) = (A(i,j) - Sum{k}(L(i,k)*L(j,k))) / L(j,j) : [k<j, j<i]"
  rec2 = "L(i,j) = sqrt(A(i,j) - Sum{k}(L(i,k)*L(j,k))) : [k<j, j=i]"
  schedule["ordering"] = "ijk"
  storage["A"] = Storage([Dense(0), Compressed(1)])
  storage["L"] = Storage([Dense(0), Compressed(1)])
  program = Program([rec1, rec2], schedule, storage)  # generate C program
  ```
- **[verified]** Four extensions over tensor index notation (Section 4): recurrences (same array on both sides), constraints between index variables (`j<i`, `j<=i`, `j=i`), multiple equations computing disjoint parts of a result, and timestep variables.
- **[verified]** Grammar (Fig. 4): a subscript is `iVar + constantInt` or a constant; expressions are tensor accesses, constants, negation, sums/products, and reductions `Sum{k}`. "Supported binary operations include addition, subtraction, multiplication, min, max ... unary operations include square roots and negations" (Section 4.1).
- **[verified]** It does not take Python functions or recursive code as input: the Python layer only carries strings and settings. So there is no analysis of host-language recursion or memoisation.

## 2. Dependency analysis; cycles, look-ahead, mutual recursion, multiple indices

- **[verified]** Equations are first split into "fragments": each summation goes into its own recurrence writing a temporary (`tL`). "A fragment is a recurrence in which a summation expression ... is placed in a separate recurrence" (Section 5.1).
- **[verified]** A dependency graph is built over tensor accesses: "each tensorAccess expression is a node and each dependency is an edge" (Section 5.1); "a directed edge A -> B ... exists if there exists a recurrence equation with B as the result and A as an operand" (Section 6.3). The fragments are topologically sorted to give the order in which statements are placed.
- **[verified] Self-dependency (the "cycle" of a recurrence on itself)** is handled by inductive assumptions, not by the graph: "A statement may depend on a value in the output calculated by itself in an earlier loop iteration ... Due to this cyclic dependency, placing this statement into the loop is not possible without a prescient guarantee ... These guarantees are made in the form of inductive assumptions" (Section 6.4). An assumption over loop variable `v` says that at the start of iteration `v` all slices of the output below `v` are computed ("`:v` represents all potential indices less than `v`"). Assumptions are made in loop-order sequence, at most one per output dimension.
- **[verified] Mutual recursion** between equations is supported and is the running example (Cholesky: off-diagonal and diagonal equations depend on each other): "these recurrences can be mutually dependent; result components computed in one recurrence equation may be used to calculate components in another equation, and vice versa" (Section 4). The interleaving comes out of fragment placement in one fused nest.
- **[verified] Multiple index arguments** are the normal case (2-D and 3-index nests; triangular bounds from constraints). Variables with the same range can be substituted for one another ("isomorphic" variables, Section 6.5, Eq. 3) so that a fragment written over `j` can be placed in a loop over `i`.
- **[verified] True cycles / unsatisfiable orders** are rejected, not solved: "If it is not possible to generate a program that respects both the desired loop order and the dependencies of the recurrences, then the compiler reports an error" (Section 3). No fixed-point or iterative solving of circular definitions is described.
- **[inference] Look-ahead (reading t+1, backward recursion).** Not discussed anywhere in the paper. The grammar permits a positive offset (`iVar '+' constantInt`), but the inductive assumption is only defined for "all indices less than v", and the introduction says of a prefix sum that "one cannot compute the values backwards with i stepping from n down to 0". I found no mention of descending loops or loop reversal, so a recurrence such as `pv(t) = cf(t) + pv(t+1)*v` appears not to be schedulable as written; it would have to be re-indexed by the user. **[not verified]** against the implementation.
- **[inference]** The analysis is purely structural (index variables, constant offsets, ordering constraints). It is described as "a simple and effective alternative dependency management to that of the polyhedral model" (Section 10); no dependence distances or polyhedra are computed.

## 3. How the execution order (schedule / loop nest) is derived

- **[verified]** The loop order is not derived; the user gives it. "The main component of a schedule is an ordered list of index variables denoting loop ordering" (Section 4.2). The compiler's job is to check it and to decide where each statement goes.
- **[verified]** Algorithm (Fig. 7, Section 6): generate fragments; topologically sort them; start from an empty nest in the user's order; for each fragment, "greedily place statement into first location where dependencies are satisfied"; if it cannot be placed, add an inductive assumption on the next loop variable and retry; if still impossible, "return fail loop_ordering is impossible".
- **[verified]** Readiness tracking: the compiler keeps "a table that maps program locations to outputs" recording which slices of each output are ready at each program point (Section 6.4, Eq. 1 and 2). Placement location = the earliest point where all dependencies are in the ready set.
- **[verified]** The target of this stage is an imperative IR, Recurrence Index Notation (RIN): abstract `for` / `forall` loops with triangular bounds over logical arrays, "in which a for loop has loop-carried dependencies, and a forall does not" (Section 6.1). Data structures are not known at this stage.
- **[verified]** Different orders give structurally different nests, not just permuted headers (e.g. `jki` Cholesky has two `i` loops, Fig. 1), which is why the nest is built per order instead of being reordered afterwards.
- **[verified]** Loop fusion is a by-product of greedy placement: "the algorithm will always try to fuse the statement into an existing loop before attempting to place it in a subsequent loop" (Section 8.2).
- Note on the source: Section 6.4 says an assumption "corresponds to converting the for loop over v to a forall loop", while Fig. 9 and Section 6.1 show the opposite (`forall` becomes `for`, i.e. the loop gains a carried dependency). I read the sentence as a slip in the paper.

## 4. Storage: full table versus rolling/contracted storage; liveness

- **[verified]** Storage contraction exists only for a user-declared *timestep variable*, written as a superscript. For Floyd-Warshall: "the algorithm does not require the output data structure D to store the distances from every intermediate timestep k, since the algorithm only requires knowing the last k-1th timestep to make progress. D can thus be implemented as a two-dimensional (instead of three-dimensional) tensor" (Section 4.1).
- **[verified]** This is a user decision, not a liveness analysis. For Viterbi: "The index variable j is expressible as a timestep variable, but is here used as a normal index variable because knowing intermediate states is useful" (Section 8.1).
- **[inference]** The paper describes dropping the time dimension entirely (in-place update, as in Floyd-Warshall and the in-place Gauss-Seidel stencil). It gives no rule for timestep offsets deeper than 1, no ring buffer of depth k, and no computation of the maximum look-back. Whether `F(k) = F(k-1) + F(k-2)` with `k` as a timestep variable is accepted is **[not verified]**.
- **[verified]** Otherwise outputs are stored in full, in the format the user chose (`Dense` / `Compressed` per dimension, as in TACO). Summation temporaries (`tL`) are scalars or dense workspace rows in the generated code (Fig. 2).
- **[verified]** No liveness or last-use analysis is described anywhere in the paper.

## 5. Code generation: targets, parallelisation

- **[verified]** Output is C for CPUs only: "our compiler generates bespoke code for CPUs" (Section 1); RIN "is then lowered to C code" using "the code generation ideas from the TACO compiler", extended for triangular bounds (Section 7).
- **[verified]** Dense and sparse (CSR/CSC-style level formats) from the same RIN; a mismatched access order is handled by inserting a binary search, so the result stays correct but slower (Section 7). Sparse-only options: user-supplied masks (Section 8.3) and "marching pointers" (Section 8.4).
- **[verified]** Parallelisation is OpenMP on `forall` loops over dense data, enabled by the user: "If a loop is a forall and operates solely over dense data structures, the corresponding C loop is parallelized with an OpenMP pragma"; "schedule[\"omp\"] = \"i\"" (Section 8.1).
- **[verified]** No SIMD and no GPU: "We leave vectorization of RECUMA kernels and wavefront loop skewing as future work" (Section 10); "tiling and wavefront parallelism, are not currently supported" (Section 8). The word GPU does not occur in the paper.
- **[inference]** There is no notion of an outer batch dimension over independent entities (policies); such a dimension would simply be another index variable whose loop is `forall`.

## 6. What is rejected or unsupported

- **[verified]** Non-constant-offset subscripts: "our indexing expressions do not include the full spectrum of affine indexing expressions" (Section 4.1). Only `var + const` or a constant; so no `t - d(t)`, no `2*i`, no data-dependent indices in subscripts.
- **[verified]** A loop order that violates dependencies is an error (Sections 3, 6.4).
- **[verified]** Number of inductive assumptions is capped at the dimensionality of the highest-dimensional output (Section 6.4).
- **[verified]** Not supported, by the paper's own statement: tiling, wavefront/skewed parallelism, vectorisation, supernodal methods (Sections 8, 10); mask generation is out of scope and must be supplied (Section 8.3).
- **[inference]** Branches: the grammar has no conditional expression. Piecewise definitions are written as separate equations over disjoint index domains (e.g. `j<i` and `j=i`), with `min`/`max` available. A value-dependent `if` (e.g. "if av(t) > 0 then ... else ...") has no stated representation. **[not verified]** against the implementation.
- **[inference]** Base cases / boundary values are not discussed as a language feature; examples rely on constraints and zero defaults ("upper triangular elements are not calculated ... and thus default to zeros", Section 2).
- **[inference]** Backward (descending) recurrences: see item 2.

## 7. Reported results and baselines

All from Section 9; a "40-core Intel Xeon CPU", times averaged over 100 trials unless noted. The claim is parity with hand-written libraries, not large speed-ups.

- **[verified]** Sparse triangular solve (`ji`, CSC) vs CXSparse: "performance is comparable" (Fig. 12; Table 2, e.g. cbuckle 2946 us vs 3291 us).
- **[verified]** Sparse Cholesky (`ikj`, CSC, marching pointers, mask) vs CXSparse (Table 3, microseconds): 1138_bus 1310 vs 1976; nasa 10123 vs 12583; bodyy6 5,916,360 vs 6,415,100; cbuckle 447,210 vs 441,425. Note that the mask is precomputed for RECUMA and computed inside the loop for CXSparse.
- **[verified]** Dense Floyd-Warshall vs Boost Graph Library: RECUMA faster (bar chart only, roughly up to 2x on the axis; no table). Stated reason: "Boost uses unnecessary C++ features and abstractions".
- **[verified]** Dense Needleman-Wunsch vs Parasail: Parasail wins at small sizes, RECUMA at larger sizes; the authors add that Parasail's vectorised code was probably not tuned for the machine.
- **[verified]** Dense Gauss-Seidel vs PolyBench: "nearly identical". SpMV and SDDMM vs TACO: "nearly equivalent".
- **[verified]** Fusion: two fused sparse triangular solves vs two separate RECUMA kernels: 1.92x to 1.98x (Table 4).
- **[verified]** Parallel Viterbi (OpenMP on `i`): slower for small N, faster for large N (Fig. 14, no numbers in text). Sparse vs dense Viterbi format shown in Fig. 13.
- **[verified]** No benchmark resembles a long time-series recurrence over many independent entities, and none measures memory.

## 8. Maturity

- **[verified]** Implementation language: "Our RECUMA recurrence compiler is written in Python" (Section 7); it emits C.
- **[verified]** Artifact: "Artifact for OOPSLA 2024 Paper: Compiling Recurrences over Dense and Sparse Arrays (version 1)", DOI https://doi.org/10.5281/zenodo.10774458 , issued 2024-03-03, licence CC BY 4.0, described as "a docker container containing the artifact" with a Google Docs getting-started guide. Source: DataCite record https://api.datacite.org/dois/10.5281/zenodo.10774458 . Only one version is registered (concept DOI 10.5281/zenodo.10774457).
- **[not verified]** Contents of the artifact (whether the compiler source is inside, any software licence other than the record's CC BY 4.0): zenodo.org returned HTTP 403 to this session, so the files and the guide were not inspected.
- **[not verified / not found]** No public source repository located. GitHub repository search for "recuma" returned only unrelated projects; the first author's public repositories (github.com/shivsundram) contain nothing named for it; the paper cites no repository URL. A repository may exist under another name or privately.
- **[verified]** Activity: artifact frozen March 2024. The line of work continues as Cyclotron (arXiv 2511.09987, Nov 2025), which is a different back end (distributed and systolic targets). Crossref lists 6 citations of the OOPSLA paper as of this date (https://api.crossref.org/works/10.1145/3649820).
- **Assessment [inference]:** research prototype with a reproducibility container; not a maintained, installable library.

## Comparison pointers for the actuarial converter

| Aspect | RECUMA | Month-loop converter (as described to me) |
|---|---|---|
| Input | Equation strings in a DSL plus an explicit loop order | Recursive memoised Python functions |
| Order | User-given; compiler validates and places statements | Derived by the converter |
| Self-recurrence | Inductive assumption per loop variable | Loop over t |
| Look-ahead | Not described; ascending induction only [inference] | Needed for backward recursions |
| Storage | Whole time dimension dropped if user marks a timestep variable; otherwise full arrays | Ring buffers sized by look-back |
| Liveness | None | Needed to size buffers |
| Targets | C on CPU, optional OpenMP | CPU loops and GPU kernels |
| Branches | No conditional in grammar; piecewise via index constraints, min/max | Presumably needed |

The parts most worth borrowing are the readiness table with greedy first-legal placement (which gives fusion of several formulas into one loop for free) and the explicit error when no legal placement exists.
