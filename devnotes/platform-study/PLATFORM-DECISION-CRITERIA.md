# Platform selection: all criteria, and where the evidence for each comes from

Written 2026-12-09 on the owner's instruction: "platform evaluation shouldn't be limited by pilot
results. Review all the criteria for platform selection." Candidates: Julia, the current stack
(modelx, modelx-cython, Cython kernels), Rust, .NET, Codon, Mojo.

The pilot is one source of evidence. It measures what one agent can build, tune and change in a
few hours on four liability models and one asset step. It cannot show maturity, long-term
sustainability, ecosystem, scaling beyond four cores, or the harder model structures. This
document lists every criterion the owner has named (the needs statement `../alm/NEEDS.md`, the
owner's checklist of twelve criteria, and the instructions given since), says what the pilot
covers of each, and what has to be assessed outside it.

## 1. The criteria

"Pilot" names the pilot criterion that measures it (C1 correctness, C2 changing the model, C3
modelling form, C4 performance, C5 edit-build-run cycle, C7 dashboard integration, C8 unseen
models, C9 complexity). "Outside the pilot" is what still has to be assessed, and from what.

| # | Criterion (source) | What the pilot covers | What the pilot does not cover; evidence needed outside it |
|---|---|---|---|
| 1 | **Execution performance** (checklist; needs: fast) | C4: asset step and three liability models, one and four workers, tuned, like-for-like structure | Nested valuations at scale (the DV01 timings are reported, not scored); the real asset step with growing and merging book, decisions and the funding solve at 5,000 instruments; batches of valuations end to end (capital at one date, forward balance sheet, outer scenarios); headroom from restructuring (recursion turned into loops by the platform); behaviour beyond four cores |
| 2 | **Memory efficiency** (checklist) | Peak memory of runs and builds, memory per policy (reported; part of C4) | Memory under thousands of live items and nested batches; release of memory when items are deleted; garbage-collection pauses under threads; cache management policy |
| 3 | **Modelling flexibility** (checklist; needs: declarative, composable) | C3 on three named relationships; the models ported | Constructs the pilot models do not use: inheritance and variants of a model, dynamic references, items keyed by several parameters, nested projections from a projected state, warm-up loops, searches, `try`/`except`, lags and windows, with-profits mechanics; the UK SEC models; a new instrument type or regime added without touching a core |
| 4 | **Recursive and direct styles together** (owner, 2026-12-09) | Task A in relationship style, task B in direct style; how a relationship calls direct code | Cost of the call between the two styles at scale; kernels holding state (the milestone's finding that the asset book is 17.5 times faster as a kernel); whether direct code stays inspectable |
| 5 | **Development productivity** (checklist) | Time each agent took; lines written; C9 | Productivity on work that is not porting: designing a new model, a new product feature across several models, refactoring the engine |
| 6 | **AI-driven development** (checklist; needs: assemblable by Claude; the owner's end goal) | C2 and C8: a change and two unseen models by an agent, errors found late; all agents' logs | How reliably an agent writes and debugs on the platform when it goes wrong (compiler crashes, silent stale binaries, data races were each met once in the pilot); quality of compiler messages; amount and currency of public material the assistant has learned from (Mojo and Codon are thin and change quickly); static checking available; how an error in one formula shows itself |
| 7 | **Compilation and iteration** (checklist; owner: compile time counts) | C5: clean and incremental build on the scored configuration, per model | Build time and memory at full model size (a full SEC model, the nested DV01 model, many models at once); just-in-time warm-up in a long-lived dashboard process; time to first result on a fresh machine |
| 8 | **Parallel scalability** (checklist; needs: use all cores) | One against four workers on the timing books | Threads against processes; scaling to 32 and more cores; distributed runs; SIMD; GPU; shared read-only data between workers |
| 9 | **Correctness and safety** (checklist; needs: correct) | C1: every output against references from the live Python model | Type safety and memory safety of the platform; what the compiler rejects; undefined behaviour; numeric behaviour of built-in functions; automated verification and testing tools; what silently wrong results look like on each platform |
| 10 | **Transparency, debugging and auditability** (checklist; needs: transparent) | Task F (explain one number); C3 | Tracing a reported number to formula and inputs at scale; inspecting intermediate values of a compiled run; profilers and debuggers; a live or interpreted mode as the explanation path |
| 11 | **Ecosystem and interoperability** (checklist) | Not covered | Optimisation solvers (LP, QP, MIP) and their bindings; numerical and actuarial libraries; scenario generators; data handling (frames, columnar files); calling to and from Python; automatic differentiation for sensitivities |
| 12 | **Dashboard integration** (owner's named criterion; needs: usable interactively) | C7: a re-run after a parameter change in one process; explain | A real front end: in-process or as a service, latency under load, several users, incremental recomputation, streaming results, querying detail on request; which dashboard stacks the platform pairs with |
| 13 | **Deployment** (checklist; owner's named criterion; removed from the pilot by the owner) | Not covered | Installing and running on a user's machine, a server and the cloud without a toolchain; packaging; operating systems (Windows, macOS, Linux variants; ARM); start-up cost; operational complexity. Known so far: Codon had to be built from source here because no binary was reachable; Mojo is distributed only as vendor wheels needing a recent Linux |
| 14 | **Reproducing an older run** (owner's named criterion, clarified: to within a tolerance, possibly in a re-created environment; qualitative) | Not covered | Whether old versions of the language, toolchain and packages stay installable; pinning and restoring dependencies; stability of the language across versions; known sources of numerical drift |
| 15 | **Long-term sustainability** (checklist) | Not covered | Maturity and age of the technology; who governs it; licence; backward compatibility record; release cadence; risk that the vendor or project stops; what the project itself would have to own and maintain (ties to C9) |
| 16 | **Migration and incremental adoption** (checklist: evaluate greenfield and incremental; needs: open to change) | Reuse of the existing Python formulas as model source (seen in five of six prototypes) | Cost of moving 19 US and 7 UK SEC models, the DV01 model, the Milestone I and II asset models and their tests; whether the existing models stay the source of truth; coexistence during migration; what of the milestone's work carries over |
| 17 | **Complexity of what is owned** (owner, 2026-12-09) | C9, from the coordinator's code review | How that machinery grows with the full range of models and features in rows 3 and 4 |

| 18 | **Potential use of GPUs** (owner, 2026-12-09: to be included in the comparison, not critical and not to be overweighted) | Not covered | Whether and how each platform can run these models on a GPU: the libraries and their maturity; which GPU vendors; whether the relationship-style model can be kept or must be restructured (memoised recursion per policy does not run on a GPU as it is; a GPU needs each relationship evaluated for all policies at once in a fixed order, so this row is tied to the question of the platform turning recursion into loops); double precision and agreement with the CPU results within tolerance; what part of a valuation batch would gain. Evidence: a desk assessment for all six, then a small GPU pilot on the owner's local machine for the leading candidates |

Not weighed, on the owner's instruction: the availability of human programmers for a platform.

## 2. How the final decision is made

1. **Pilot score** (criteria C1 to C9, weights as last set by the owner; `round2/SELECTION-CRITERIA.md`),
   after the coordinator's code review, the harmonised versions and independent benchmarking.
2. **Assessment outside the pilot.** For each row above, a short evidence-led assessment of each
   candidate, from: the two earlier platform reviews and their experiments (Julia on the nested DV01
   model, the asset step, with-profits and universal life; start-up, executables, package pinning);
   the milestone's measurements on the current stack (batches of valuations, kernel-held book,
   prebuilt binaries, free-threaded runs); current documentation and release history of each platform;
   and small targeted experiments where a row can be settled cheaply. Each row is rated for each
   candidate as *strong*, *adequate*, *weak* or *blocking*, with the evidence and its source, marked
   measured, read from a source, or judgement.
3. **Decision.** The owner sees both side by side: the pilot totals, and the table of ratings.
   A *blocking* rating on any row removes a candidate whatever its pilot total. Otherwise the pilot
   ranking stands unless the ratings outside the pilot show a clear reason against the leader; the
   reasons are then stated and the owner decides. No weights are placed on the rows outside the pilot
   unless the owner sets them: they are too different in kind to add up honestly.
4. **Confirmation on the hard structures.** Before an irreversible commitment, the leading one or two
   candidates are taken through what no pilot task covered: the nested DV01 model at full size, the
   real asset step with decisions and the funding solve, and one batch of valuations end to end, each
   against the current stack's measured figures.

### GPU pilot (owner's local machine; low weight)

Rated like the other rows outside the pilot (strong, adequate, weak), never blocking, and used at most as
a late tie-breaker. Plan:
1. Desk assessment for all six platforms: the GPU route each offers, its maturity, and what would have to
   change in the model layer.
2. A small pilot for the two or three leading candidates, run by the owner on a local GPU machine from a
   self-contained package: one liability model (the MYGA timing book, scaled up to a book large enough
   for a GPU to matter, for example 1,000,000 policies) written so that each relationship is evaluated
   for all policies at once; results checked against the CPU references within tolerance in double
   precision; time and memory on the GPU against the same code on all CPU cores of that machine;
   lines changed relative to the CPU model and whether the relationship style survives.
3. Needed from the owner before the package is prepared: the GPU's vendor and model, its memory, the
   operating system, and whether a C compiler and the vendor's toolkit are installed.

## 3. What is already known outside the pilot, in brief

To be completed by the assessment in step 2; listed here so that the gaps are visible.
- **Current stack:** runs every representative model today; measured on batches of valuations;
  prebuilt binaries shown without a compiler; long builds, sizes fixed at build time, no cache
  invalidation in compiled models, forked compiler to maintain.
- **Julia:** ran the nested DV01 model, the asset step, with-profits and universal life in the second
  review, with matching results; start-up of several seconds, a large bundle, some errors only at run time.
- **Rust and .NET:** before the pilot, measured on toys only.
- **Codon and Mojo:** before the pilot, not measured (Codon) or on a toy only (Mojo); both young; install
  routes restricted in this environment.
