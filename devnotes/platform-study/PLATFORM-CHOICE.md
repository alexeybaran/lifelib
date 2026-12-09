# Platform choice for assembling financial models with Claude

| | |
|---|---|
| Date | 2026-12-09 |
| Author | Independent analyst (Claude). Not part of the Milestone II work |
| Question | Which platform best serves `devnotes/alm/NEEDS.md`, including the owner's two additions of 2026-12-09 on recursive definitions |
| Status | Study with small experiments. Nothing in the project was changed |
| Evidence labels | **[measured]** run in this study, files in `experiments/`, figures in `experiments/RESULTS.md`. **[repo]** read from the project's records. **[published]** from documentation or release notes, checked by web search this week. **[judgement]** mine |

Words used: a *relationship* is one variable defined from other variables, such as `x(t)` from
`x(t-1)` and `y(t)`. *Memoised recursion* evaluates such definitions on demand and keeps each
result (what modelx does). A *kernel* is ordinary direct code for a self-contained
calculation, such as a bond price. *JIT* means compiled when first run. A *wheel* is a prebuilt
Python package.

## 1. Recommendation

**Use a hybrid: models written in Python as relationships, executed by a small native engine
over whole vectors, with kernels in direct code.**

1. **Model layer.** A model is a set of small Python functions, one per variable, each stating
   one relationship in `t` and `t-1`, in the modelx style. Nobody writes the month loop or the
   order of calculation.
2. **Engine.** The model is not run by Python. Each function is called once with a symbolic
   `t`. That gives a graph of the relationships. The graph is checked, ordered, and executed by
   a native engine (Rust, shipped as a wheel). The engine evaluates each relationship for all
   policies or instruments at once and runs scenarios on all cores.
3. **Kernels.** Pricing and similar calculations are direct code, called once per month with
   whole arrays: Rust in the library, or Python compiled by Numba for a user's own kernel.
4. **Live mode.** The same model source also runs in plain Python by memoised recursion. It is
   slow, every value can be read, and it is the independent reference for the engine.
5. **Dashboards** in Python over the engine (section 5).

Main reasons, from measurements here and in the project's records:
- **The recursive form runs at near-sequential speed.** A 19-variable liability toy written as
  relationships ran 1.3 times slower than the same model as one hand-written Rust loop. Compiled
  memoised recursion was 7 times slower; live Python 30 times. The project's own gap between
  Cells per instrument and a sequential kernel is 17.5 times [repo, L53].
- **No build step.** Tracing the model took 0.2 ms. The current stack takes 12 to 758 s to
  build [repo, E1, E24], fixes sizes at build time, and cannot clear its caches.
- **Guards for AI-written models.** Five typical mistakes were all reported at tracing, before
  any number. Engine and live results were equal bit for bit, so each checks the other.
- **Deployable and reproducible.** The engine ran from a wheel with no compiler on the user
  side, on standard and free-threaded Python. A Rust build with its own `exp` gave the same
  bits against two C libraries; with the system `exp` it did not.

Main risks:
- The engine and model layer are bespoke. The experiment is about 600 lines and covers toys.
  Growing books, nested valuations, solves, optimiser steps and backward recursions are not
  shown.
- Two languages: Python for models, Rust for the engine and library kernels.
- No public code exists for the model layer, so Claude works from a written spec, not from
  what it has learned.
- Julia, the runner-up, could not be measured here.

**Do first:** the two-week pilot in section 7, on the real liability model and the real asset
roll-forward, with pass marks set in advance.

**Runner-up:** Julia. **Fallback if nothing new may be built:** modelx with array-valued Cells
run live or exported, and compiled code kept for kernels only.

## 2. Criteria and weights

| # | Criterion | Weight | Why this weight |
|---|---|---|---|
| C1 | Models as independent relationships, order derived; direct code for kernels alongside, called cheaply | 18 | First rank by the owner's additions. Decides whether big models stay maintainable |
| C2 | Claude writes, changes, tests and debugs models reliably and fast | 20 | The stated goal. The owner's review time is scarce; machine checks must carry the load |
| C3 | Throughput of large nested batches, all cores, bounded memory; GPU or cluster later | 16 | Defines whether strategy exploration is possible at all |
| C4 | Transparency: every number traceable; detail on request | 10 | A requirement; several designs can meet it |
| C5 | Composable from blocks; extend without touching a core | 8 | Needed, but most general-purpose platforms manage |
| C6 | Interactive use: re-run on a parameter change, partial recomputation, serving a browser | 8 | The product is the dashboard |
| C7 | Same numbers across runs, machines and platforms | 7 | Required; cheap if designed in, costly otherwise |
| C8 | No compiler for users; small-team maintenance; licences; solvers and libraries | 13 | Decides whether the result survives |

## 3. Comparison

Scores 1 (poor) to 5 (strong). They are my judgement, anchored on the measurements cited in
section 4. Total is the weighted sum as a percentage.

| Candidate | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | Total |
|---|---|---|---|---|---|---|---|---|---|
| **Hybrid: Python relationships, native vector engine, kernels** | 5 | 4 | 4 | 5 | 4 | 5 | 5 | 3.5 | **87** |
| Julia | 4 | 3 | 4.5 | 3 | 5 | 3 | 4 | 3 | 73 |
| Rust for everything (models as Rust code) | 2 | 4 | 5 | 3 | 4 | 3 | 4 | 3 | 70 |
| modelx or similar with array-valued Cells, run live | 4 | 3 | 2 | 5 | 4 | 3 | 2 | 4 | 67 |
| .NET or JVM (C#, F#, Kotlin, Scala) | 2 | 4 | 4 | 3 | 4 | 3 | 4 | 3 | 67 |
| Python with Numba, sequential models | 1 | 3 | 5 | 2 | 3 | 3 | 3 | 4 | 60 |
| C++ | 2 | 3 | 5 | 2 | 3 | 2 | 3 | 3 | 59 |
| Python array engines (NumPy, JAX, PyTorch) | 2 | 3 | 3.5 | 2 | 3 | 3 | 1.5 | 4 | 57 |
| Reactive or incremental engine as the model layer | 3 | 2 | 2 | 5 | 3 | 4 | 3 | 2 | 56 |
| **Incumbent: modelx + modelx-cython + Cython kernels** | 4 | 2 | 3 | 3.5 | 3 | 2 | 2 | 2 | 55 |
| Go | 1 | 4 | 3 | 2 | 3 | 3 | 3 | 2 | 52 |
| Polars or DuckDB as the engine | 1 | 3 | 2 | 3 | 2 | 4 | 2 | 4 | 51 |
| Mojo | 1.5 | 1 | 4 | 2 | 2 | 1 | 3 | 1 | 38 |

## 3a. The owner's question: relationships without sequential code

**(1) Which platforms offer the form.**
- Memoised recursion: modelx, lifelib, heavylight, cashflower (Python). Any language can do it
  with a cache per variable.
- Synchronous dataflow languages (Lustre, SCADE, Zelus) and equation-based ones (Modelica,
  Julia's ModelingToolkit): equations with "previous value", order derived by the compiler.
- Lazy functional languages (Haskell), Datalog engines, spreadsheets.
- Commercial actuarial platforms: variables with formulas, order derived (my recollection of
  Prophet, AXIS and similar; vendor internals not checked).

Platforms that force sequential whole-model code when used directly: Numba, Rust, C++, Go,
JVM and .NET loops, a JAX `scan` step, and Cython kernels. The incumbent's fast asset form is
of this kind: a kernel of 1,754 lines [repo, L50]. This is counted against them in C1.

**(2) How the form can run fast.** Three techniques exist.

| Technique | What it does | Measured cost per variable value | Exists today |
|---|---|---|---|
| Compiled memoisation | Keep the recursion; compile it; a "have I got it" test on every read | 2.2 ns in plain Rust [measured]; 5 ns in modelx-cython at best; 15 to 156 ns for a Cell per instrument-month [repo, A2, B, L41] | modelx-cython |
| Static scheduling | Analyse dependencies, sort the variables within a month, emit one loop | Equal to sequential code in principle | Lustre and SCADE compilers [published]; cashflower in a small way; commercial platforms |
| Vector at a time | Evaluate each relationship once per month for all policies together, so the per-variable overhead is shared by thousands of rows | **0.42 ns, against 0.32 ns for hand-written sequential Rust** [measured] | Vectorised database engines work this way (Kersten et al. 2018) [published]; lifelib's models with a vector of model points do it in NumPy (the same technique cost 9.6 ns here) |

The experiment combined the second and third: order derived when the model is traced,
execution a vector at a time. The modeller never wrote the sequential form. The result equals
the live recursive evaluation bit for bit. The same graph lowered to Polars, an existing
engine, worked in 57 lines but was 12 times slower, with no defined summation order
[measured]. So the engine has to be built, but it is small: 377 lines of Rust for the toys.

**(3) Is there a way around recursion?** None is needed: the recursive form itself can be
fast. What gives maintainability is "one named variable, one relationship, order derived".
Forms with the same property:
- The same relationship with dependencies as named arguments, `interest(av_prev, cred_rate)`.
  It can be tested with plain numbers. The proposed layer could accept both spellings (not
  built).
- Whole-series equations (`in_force = cumprod(1 - decrement)`) for models with no feedback.
  They fail when variables feed back, as in crediting from asset yield.
- Forward accumulations in place of backward recursions. The toy computes present value this
  way.

**(4) How well Claude writes each form.** modelx-style Python functions: well; each is local
and familiar. The one error class no platform catches is a wrong time offset (`t` for `t-1`);
only reference tests find it. Lustre, Modelica, Datalog, APL and Haskell: less reliable; little
public code. A stand-alone bespoke language: worst; no public code and tooling to build. That
is why the model layer is embedded in Python.

**Two styles side by side.**

| Candidate | Cost of a recursive definition calling direct code | Direct code inspectable | Languages |
|---|---|---|---|
| Hybrid | One call per kernel per month for a whole block of rows. The whole relationship layer added 27 µs per scenario-month for 2,000 bonds [measured] | Inputs and outputs are graph values, readable like any variable | Python; kernels in Rust, or Python via Numba [measured: same bytes] |
| Incumbent | About 0.3 µs per month for scalar Cells calling a kernel; 209 ns per call if called per instrument [repo, B, L17] | Kernel state is hidden; sharing a book gave wrong results silently [repo, E11] | Python formulas, Cython kernels |
| Julia | A plain function call, usually inlined [judgement] | Yes, at the prompt | One |
| Rust for everything | A function call; the recursive style costs 7 times [measured] | By an observer [measured: 11 values in 0.6 ms] | One |
| C++, Go, .NET, JVM, Mojo | As Rust [judgement] | By hand-written logging | One |
| Numba, JAX | No recursive style: everything is sequential or array code | Weak | One |
| Polars, reactive engines | Direct code only through plug-ins or slow call-backs | Yes | Two |

Where the boundary falls: direct code for anything that needs no memory of other variables
over time, such as the price of an instrument given a curve, a discount table, one month of a
deal's waterfall, or one optimiser solve. Anything carried from month to month stays a
relationship.

## 4. The candidates

**Hybrid (recommended).** [measured] Liability toy, 1,000 policies, 64 scenarios, 600 months:
0.31 s on one thread and 0.11 s on four, against 0.23 and 0.08 s sequential. Bond toy with
three kernels: 1.6 times the sequential loop. State per run is two months of vectors, so memory
is bounded by construction and there is no cache to go stale. [judgement] The graph also gives
exact partial recomputation, skips variables nobody asks for, and can later be lowered to a
GPU array backend. It is the construction Polars uses: a Python layer builds a plan and a Rust
engine runs it. Weakness: it must be built and owned; the toys do not prove the hard parts.

**Incumbent.** Strengths: the form the owner wants; a live runtime with full transparency;
lifelib's models; compiled Cells with no interpreter in the loop. Frictions, all [repo]:
- builds of 12 to 758 s; types found by running a sample, so a build made on 7 policies fails
  on 14 (E4); sizes fixed at build; prebuilt models "not possible as things stand";
- compiled models have no invalidation; a changed Reference leaves stale values silently;
- the fast form hides state in kernels; items take a fixed 1.5 MB each;
- three runtimes that differ (live, exported, compiled);
- bit-equality needed four emulations, one Linux-only and thread-count dependent (L51);
- recursion is compiled as recursion: a 268 MB thread stack is set for the chains (A2).
The compiler is at version 0.1.0 with one upstream author [published, PyPI], and the project
carries its own branch of it. The owner's addition sharpens the problem: balance-sheet
roll-forward should be declarative, yet here it is either 17.5 times slower as Cells or a
sequential kernel.

**modelx with array-valued Cells, run live (the cheap fallback).** Each Cell returns a vector
over policies; nothing is compiled. [measured, same technique in the toy] 23 times slower than
the engine on one thread. NumPy results depend on the processor: `np.exp` changed 93,619 of
2,000,000 results when AVX-512 was switched off. Every value is retained unless windows are
managed [repo, L2].

**Python with Numba.** [measured] Equal to C++ on the bond toy (1.63 s; 0.57 s on four
threads), same bits, 1.5 s JIT per process. No compiler needed by users; free-threaded Python
supported since 0.65 [published]. But models must be sequential loops, error messages are
obscure, and there is no ahead-of-time build. Good for user kernels; not a model layer.

**Python array engines (NumPy, JAX, PyTorch).** [measured] On the bond toy, NumPy arrays over
scenarios and bonds took 40 s, 24 times the native loop. JAX on CPU took 4.6 s, gained nothing
from four cores, and 96 % of its results differ in the last digits; JIT 1 to 4 s for 80 lines. Strengths: GPU and automatic
derivatives for sensitivities. Weaknesses: fixed array shapes, kernels must be array code, no
defined numerical contract across machines [published]. Keep as a possible GPU backend for
the hybrid's graph.

**Polars or DuckDB.** Right for storing and querying results. As the projection engine: 12
times slower than the small engine, 3 ms fixed cost per month [measured].

**Julia.** One language for relationships (a short macro plus broadcasting), kernels,
optimisation (JuMP, the best algebraic modelling tool) and reactive notebooks (Pluto). It has
the only open actuarial ecosystem outside Python (JuliaActuary). Julia 1.13 (September 2026)
cut latency again; small static binaries were experimental in 1.12 and I could not confirm
their status now [published]. Weaknesses: no checks before running; type slips cost speed
silently; less public code for Claude to have learned from; a runtime to install. Not
measured here.

**Rust for everything.** [measured] Fast, same bits on 1 and 4 threads, rebuild 1 to 3 s after
an edit on small crates. The compiler rules out shared mutable state, the cause of the
incumbent's worst hazards. But models become sequential code, or memoised cells at 7 times the
cost; a toolchain is needed wherever models are assembled; actuarial and fixed-income
libraries are thin. Right for the engine, wrong for the model layer.

**C++.** Fastest here by a little (1.49 s). The richest fixed-income library (QuantLib).
`-O3 -march=native` changed the bits [measured]. Memory errors compile; build tooling is heavy
for a small team.

**Mojo.** 1.0 in August 2026, compiler opened a week later, no binary compatibility promise
yet [published]. That is after my knowledge ends: I cannot write it reliably, and there is
little public code. Revisit in two years.

**Go.** Simple and quick to compile, so Claude is reliable in it. No operator overloading, a
thin numerical ecosystem, solvers only through a C bridge. Not a fit.

**.NET and JVM.** Static types, fast builds, good tools; F# has units of measure. Weak links
to Python solvers and dashboards, less control of memory layout. They add nothing over Rust for
the engine and nothing over Python for the model layer.

**Reactive and incremental engines** (salsa, differential dataflow, spreadsheet graphs). They
give the form and exact invalidation, but cost 100 ns to microseconds per node [judgement, from
their designs]. salsa is still pre-1.0 [published]. Use the idea at coarse grain only: cache
whole stages.

**Commercial platforms (reference only).** As I recall, they share one architecture:
variables with formulas, order derived, compiled to native or GPU code, output chosen per run.
One vendor describes a spreadsheet-like modelling layer over a GPU engine [published, vendor
claim]. The hybrid is the same architecture, kept small.

## 5. Dashboards and interactivity

What can be served, with the project's own figures [repo]: one asset run at 5,000 instruments
repeats in about 28 ms, and a solve of eight trials takes 0.3 to 0.9 s. So:

| Tier | What | How | Response |
|---|---|---|---|
| 1 | Capital at one date (base plus 10 to 20 stresses) | Recompute on demand on a few cores | Seconds |
| 2 | Forward balance sheet; a few hundred outer scenarios | Background batch, progress shown, results cached by input hash | Minutes |
| 3 | Full nested exploration across strategies | Precomputed batches, then a proxy fitted to them (regression on strategy parameters and state) | Instant on the proxy, with error bars |

- **Front end.** Start with marimo: a Python notebook that is a dependency graph, re-runs only
  what a control affects, and runs as an app [published]. Streamlit re-runs the whole script.
  Dash and Panel suit a fixed multi-user dashboard. Observable, or a custom web front end
  reading result files and calling the engine service, is for later; Claude writes that well,
  but it is a second product.
- **Engine as a service.** One long-lived process holds the shared data (instruments,
  scenarios, liability cash flows). A run is a pure function of that data and the parameters.
  Results go to columnar files queried with DuckDB or Polars.
- **Constraints on the engine.** No build on a parameter change. No sizes fixed in advance.
  Exact knowledge of what a parameter affects. Deterministic results, so caching by hash is
  safe. Thread-safe by construction. A compiled-per-book model with no invalidation fits
  none of these; the hybrid's graph gives all of them.

## 6. AI-assisted development

What goes wrong, by platform:

| Platform | Typical failures when an assistant writes models | Guards |
|---|---|---|
| Incumbent | Stale values after a changed Reference; wrong results from Space order; a silently broken `bind` (17.99 for 11,269,847); segfault in a kernel; a build that fits one book only [repo, L13, L27, L30, E11, E4] | Reference tests only; cycles of minutes |
| NumPy, JAX | Broadcasting along the wrong axis runs and gives wrong numbers; last-digit drift | Tests only |
| Numba | Loops that are hard to review; obscure typing errors | JIT errors |
| Julia | Misspelt fields and wrong keywords fail only on the path executed; slow code from type slips | Tests; optional analysers |
| Rust, C#, Kotlin | Fewer silent errors; long, sequential model code | Compiler |
| Hybrid | Wrong time offsets; engine bugs | Structural checks at tracing; engine against live mode; compiler on the engine |

Evidence from this study:
- Five planted mistakes (circular definition, Python `if` on a model value, lag outside the
  window, misspelt name, missing opening value) were all reported at tracing in 0.2 ms, with
  the variable named [measured].
- Every engine result was checked against live mode bit for bit. This found nothing wrong, and
  it is the guard I would trust most: two independent evaluations of one source.
- The Rust engine, its Python binding and the wheels compiled and gave equal results on the
  first attempt; the compiler flagged an undeclared feature flag on the way. The one coding
  error of the study was in the Python layer (the live walk started at month 0). It showed
  only at run time, as runaway recursion. That is the difference a compiler makes.
- Cycle time: trace and run in under a second on the toys. Engine edits rebuild in seconds
  here; I expect 10 to 30 s for a real engine [judgement].
- Public code: Python and Rust are plentiful. The model layer has none, so it needs a spec of
  a few pages in the repository and errors that say what to do. modelx has little; Mojo
  almost none.

Human review also gets easier: a reviewer reads one relationship at a time and can ask for
its value for one policy in one month.

## 7. Migration and pilot

What carries over:

| Existing work | Under the hybrid |
|---|---|
| lifelib liability formulas (cut-down FDA model, 243 Cells) | Ported nearly line for line: they are already relationships. Data-dependent `if` becomes `where`; per-policy scalars become vectors |
| Compiled modelx model and its test constants | The independent reference |
| Asset state as Cells per instrument (form C) | Becomes the asset model; the engine removes its cost |
| Sequential asset kernel (form K) | Retired, or kept as a cross-check |
| Valuation kernel, market context (Cython) | Kept as kernels behind a C interface, or ported to Rust later |
| Optimiser layer and solver protocol | Reused at decision months |
| Captures and Milestone I references | Tolerance references under a library-defined summation order |
| modelx-cython patches, emulations | Not needed |

**Pilot, one to two weeks of assistant work.**
1. Extend the toy engine by what the two cases need: lags, sums by key, selected outputs.
2. Port the cut-down liability model. Pass: results within the test tolerance of the compiled
   reference; at least 5 times faster than the compiled model on the same book and outputs
   (8.4 s for 1,050 policies on the full model [repo]); engine equal to live mode bit for bit;
   a model edit to a new result in under 5 s.
3. Write the asset roll-forward as relationships, with the valuation kernel as direct code, on
   the 5,000-instrument book. Pass: within 2 times of form K on the same terms (27.8 ms per
   repeat; form C takes 487 ms) [repo, L53]. A growing book is the hard part; record what it
   took.
4. Change test: Claude adds one product feature and one new instrument type, on the hybrid and
   on the current stack.
   Record time, lines touched and errors found late.
5. Control arm, two days: the liability toy in Julia with a memo macro and broadcasting, timed
   the same way.

If steps 2 and 3 pass, continue: nested valuations and solves; decisions and the optimiser;
liabilities that react to assets (natural in one graph); the service and dashboards. If step 3
fails by a wide margin, keep a kernel for per-instrument asset state, use the hybrid for
liabilities, balance-sheet totals and management rules, and reconsider Julia.

## 8. Sensitivity and open questions

- **If C1 had no weight**, the hybrid still leads (no build step, transparency), with Rust for
  everything second.
- **If nothing bespoke may be owned**, choose Julia, or the modelx fallback if staying in
  Python matters more than speed.
- **If GPU becomes central**, keep the hybrid's graph and add an array backend, or move to
  Julia. Rust has no strong GPU story for this kind of code.
- **If Claude were not the main author**, Julia would rise: people read it more easily than a
  two-language stack.
- **What would change my mind:** the pilot's asset step missing by more than 3 times; more than
  about a fifth of real formulas needing escape hatches; or the Julia arm matching the engine
  with a 100-line macro and acceptable start-up time.

Open or uncertain:
- Julia and Mojo were not run. Julia's download hosts are outside this session's allowed
  network; allowing `julialang.org` would let the control arm run.
- The engine's cost on models with hundreds of variables, where more data moves through
  memory, is not measured.
- An optimiser inside each scenario limits parallel speed unless problems are assembled
  natively. The project's 5 to 10 ms build per decision [repo, E32] is the figure to beat.
- Whether the owner accepts a self-made model layer. Direction 5g (no self-made construction
  interface) was given for modelx. Here the layer is the platform, and models stay plain
  Python functions that also run without the engine. That is the exit route.
- Scores in section 3 are judgement. Only the hybrid, Rust, C++, Numba, JAX, NumPy and Polars
  rows rest on measurements made here.

## 9. Sources

**Experiments** (code and figures in `experiments/`; commands in `experiments/RESULTS.md`):
`toy/` (bond toy in plain Python, NumPy, Numba, JAX, C++, Rust), `rust-engine/` (Rust library
with typed indices, observer, deterministic `exp`), `relproj/` (model layer, engine, both toys
as relationships, sequential and memoised Rust versions, Polars backend, planted mistakes,
wheel and free-threaded run).

**Project records read:** `devnotes/alm/NEEDS.md`; `NATIVE-EXECUTION-ANALYSIS.md` (A2 to A5,
B, Part C); `PLAN-M2.md` sections 0 to 3 (facts E1 to E37, register rows 2, 5, 19, 29);
`experiments/m2/LEARNINGS.md` (L2, L4, L11 to L17, L27 to L32, L38 to L54);
`reviews/CRITIQUE-M2-plan-v10.md`, `reviews/CRITIQUE-native-plan.md`.

**Published, checked 2026-12-09:**
- PyPI metadata: modelx 0.33.0, modelx-cython 0.1.0, numba 0.68.1, jax 0.12.1, polars 2.2.0,
  marimo 0.26.1, maturin 1.16.0, mojo 1.2.0, highspy 1.16.1, cashflower 0.10.9, heavylight
  1.0.11.
- Free-threaded Python: PEP 779 (supported from 3.14), PEP 803 (stable interface for
  free-threaded builds, for 3.15) — peps.python.org.
- Numba release notes 0.63 to 0.65 (free-threading) — numba.readthedocs.io.
- PyO3 guide, free-threading chapter, 0.28 and 0.29 — docs.rs/crate/pyo3.
- Julia 1.12 and 1.13 highlights — julialang.org/blog (through search; the site was not
  reachable from this session).
- Mojo 1.0 and open-sourcing — modular.com/blog, theregister.com, simonwillison.net (through
  search).
- salsa 0.28 — docs.rs/crate/salsa.
- Rust `f64` documentation on non-deterministic precision of `exp` and similar —
  doc.rust-lang.org.
- JAX against Numba for sequential code: QuantEcon style guide — manual.quantecon.org.
- Compilation of synchronous dataflow: M. Pouzet, course notes and LCTES 2008 — di.ens.fr.
- Vector-at-a-time against compiled execution: Kersten et al., PVLDB 11(13), 2018.
- marimo's dataflow execution — docs.marimo.io, marimo.io/blog/dataflow.
- JuliaActuary — github.com/JuliaActuary; lifelib benchmark notes —
  github.com/actuarialopensource/benchmarks.
- Aon PathWise product page — aon.com (vendor claim).

**Not verified, stated from memory:** the internals of Prophet and AXIS; cashflower's
ordering method; licences (the tools named are under permissive open licences as far as I
know; modelx I recall as LGPL).
