# Second review of the platform choice: shortlist and pilot

| | |
|---|---|
| Date | 2026-12-09 |
| Reviewer | Second-round reviewer (Claude). No part in the study, the first review or the project's implementation |
| Reviewed | `PLATFORM-CHOICE.md` (the study) and `REVIEW.md` (the first review), with their experiments, against `devnotes/alm/NEEDS.md` and the owner's checklist |
| Output | A shortlist of three platforms and a pilot that picks between them: `PILOT-BRIEF.md`, `PILOT-ADDENDUM-julia.md`, `PILOT-ADDENDUM-incumbent.md`, `PILOT-ADDENDUM-rust.md`, `PILOT-EVALUATION.md`, `pilot-inputs/` |
| Labels | **[M]** measured here, with the file under `round2/results/`. **[R]** read from the project's records or the earlier documents. **[E]** estimated. **[J]** judgement |
| Machine | 4 cores, 15 GB, shared with a test suite of another job. Load average 0.6 to 4 during the work, stated per table. Timings are best of 3 to 15 on one thread unless stated; 4-thread figures are less reliable |
| Scope | By the owner's direction part-way through, the ports stop where they stood and the pilot package comes first. Section 8 lists what was left |

## 1. Recommendation

**Act on neither earlier recommendation as written. Run the pilot on three platforms and choose by its rule.**

| Shortlist | What it is | Why it is on the list |
|---|---|---|
| **Julia** | One language. Relationships as memoised functions, direct code as plain functions. Existing modelx formulas can be translated mechanically | Runs the nested DV01 model and the asset step bit-equal to the references at the incumbent's speed, with a change cycle of seconds [M] |
| **Incumbent, evolved** (modelx, modelx-cython, Cython kernels) | Python formulas compiled to C; kernels in Cython | Runs every representative model today. Its best routes are as fast as anything measured. Its costs are build time, no invalidation and thread support [M] [R] |
| **Rust** | A typed model checked by the compiler; a wheel for Python | The only candidate where the compiler catches the mistakes that Julia and Python find at run time. Nothing is measured on a real model: the pilot is its test [R] [J] |

No alternative is clearly dominant. On the two hardest structures measured, Julia and the incumbent
are within a factor of 2 of each other in both directions. Reserve, if the owner wants a managed
typed platform in place of Rust: .NET (measured on the toy only).

**How this differs from the earlier documents**

| Document | Its recommendation | This review |
|---|---|---|
| Study | Python relationships traced into a graph, run by a bespoke Rust vector engine | Not built. Agree with the first review: the traced form cannot express the SEC models, and existing compilers run the same graph faster [R, first review's files; its toy figures re-run here] |
| First review | Julia, by mechanical translation; "5 times faster than the compiled incumbent" | Julia stays a finalist, but not on speed. The factor 5 holds against the incumbent's stock build of one model. On the nested DV01 model the Julia translation is 1.3 to 1.6 times **slower** than the incumbent's best route [M]. Julia's measured gains are the change cycle and threads. Rust is added because nobody tested a typed platform on a real model |

**Confidence.** About 85 % that the bespoke vector engine should not be built. About 55 % that
Julia comes first in the pilot, 30 % that the incumbent stays (the rule asks a challenger to lead
by 10 points), 15 % Rust [J].

## 2. Alternatives considered

| Candidate | For | Against | Conclusion |
|---|---|---|---|
| **Julia** | DV01 and asset step ported, bit-equal; 6 to 7 ns per cell value on every model; edit to verified result 10 s; 4 threads 3.5 times, same bits; 2023 packages still install [M] | 4 to 8 s start; 104 MB bundle; errors show at run time unless JET is run; direct calls from several Python threads hang; migration of all models [M] | **Shortlist** |
| **Incumbent** | Everything exists; 5 ns per cell value on its tuned route; dashboard re-run 28 to 35 ms; starts in 1.4 s [M] [R] | 27 ns per cell value on a stock SEC build; 99 to 760 s builds; no invalidation; threads need free-threaded Python [M] [R] | **Shortlist** |
| **Rust** | Compiler-checked; no runtime; wheels; installs in 9 s here [M]; reproducible with the `libm` crate [R] | No real model run; build time of a 6,000-line model unknown; ownership rules against memoised items that refer to each other [J] | **Shortlist** |
| .NET (C#) | Loop 0.19 to 0.23 s, memoised cells 1.51 s, same bits as the other languages; 5 s build [M] | Weaker fit to Python dashboards and wheels; math functions come from the platform library [J] | Reserve |
| Python formulas as source, native code generated | It is what both Julia (measured) and the incumbent do | Not a separate platform: the question is the target | Inside the shortlist |
| Study's hybrid (bespoke Rust vector engine) | Checks at tracing; no build | Cannot express SEC models without a rewrite [R] | No |
| Tracer with Numba or JAX | 0.159 s on the toy [M re-run] | Same restriction on the model form [R] | Vector-shaped parts only |
| Mojo 1.2 | Loop 0.24 s; compiled on the first attempt [M] | Memoised cells 7.4 s untuned; vendor licence on the index [M] | No |
| Codon | — | `codon-jit` needs the SDK from `exaloop.io` or GitHub releases, both refused [M] | Not assessed |
| JVM, Go, C++, C, Pythran, mypyc, NumPy, Polars | As the first review measured [R] | No relationship form, or slower | No |
| PyPy, Zig, Fortran | Hosts now reachable | Not run: no time; none offers a relationship form [J] | Not assessed |

Liability toy, 1,000 policies, 64 scenarios, 600 months, 1 thread, load 1.1 [M] (`results/other_languages.txt`, `results/review1_rerun_sample.txt`; code in `other-languages/`):

| Form | .NET 10 | Mojo 1.2 | Julia | Rust | JVM [R] |
|---|---|---|---|---|---|
| One loop per policy, s | 0.227 | 0.238 | 0.265 | 0.239 [R] | 0.222 |
| Blocked loop, s | 0.190 | — | 0.079 [R] | 0.097 | — |
| Memoised cells, s | 1.51 | 7.37 | 2.12 | 1.68 [R] | 1.58 |

## 3. Results

**3.1 `VA_US_SEC`: the first review's headline, re-run** [M] (`results/va_julia_sizes.txt`, `va_incumbent_breakdown.txt`, `va_count_cells.txt`; code in `va/`)

| Item | First review | Here |
|---|---|---|
| Julia, `net_cf`, µs per policy-month | 0.59 | 0.58 to 0.61; 0.65 with caches sized as the incumbent's contract sizes |
| Incumbent, `net_cf`, µs per policy-month | 3.04 | 2.65 to 3.75; 2.90 with the Data Space locked as the project's DV01 build does |
| Values checked against live modelx | 1,567,366 bit-equal | the same, reproduced |
| Cell values behind one `net_cf` | not stated | 96 per policy-month: Julia 6 ns per value, incumbent 27 ns |
| Where the incumbent's time goes | not examined | Not item creation (2 to 4 %) and not page faults (48 per item): about 210 instructions per cell value in its generated code. Its own DV01 route runs at 5 ns per value [R] |
| Like for like? | — | Yes on policies, outputs, horizon and thread. No on configuration: the incumbent figure is its stock SEC build, not its best |
| "194 of 194 exercised" | 47 left out as "report tables, labels" | The 47 include real calculations (`lapse_itm_mult`, `fee_rate_vix_*`, `gmdb_claims`, `net_cf_ga`). The incumbent's own sample types all 241. The extended translator takes 41 of them untyped and unchecked; 6 fail (report tables, `model_point`, a list) |
| Not translated at all | Data Space | Data Space and its input validation; error messages of `raise` |

**3.2 More SEC models through the translator** [M] (`results/sec_more_models.txt`; `sec/py2jl2.py`, 265 lines against the original 206)

| Model | Cells exercised / all | Values bit-equal to live modelx | Julia µs per policy-month | What broke in the original translator |
|---|---|---|---|---|
| `WP_UK_SEC` (with-profits) | 97 / 124 | 659,569 of 659,569 | 0.45 | Calls made for effect (warm-up loops), `try`/`except OverflowError` around a power, `raise float.__pow__(...)`, `in`, `continue`: 10 formulas failed until added |
| `UL_US_SEC` (universal life) | 92 / 136 | 460,025 of 460,025 | 0.32 | Nothing. The 44 not exercised include the tax tests (`gsp`, `glp`, `seven_pay_limit`, `is_mec`) |
| `MYGA_US_SEC` | 126 / 160 | 529,009 of 529,009 | 0.42 | `math.floor`, `math.ceil` |

Checked against live modelx on the committed model points, not against the 5,000 to 8,500-line test modules.

**3.3 Nested DV01 model in Julia** [M] (`results/dv01_julia_vs_incumbent.txt`, `dv01_julia_threads.txt`, `dv01_jet.txt`; code in `dv01/`)

| Item | Result |
|---|---|
| How | Formulas of Market, Actual and Valuation taken from live modelx and translated by `gen_dv01.py` (292 lines): 6,618 generated lines. Driver by hand, 126 lines. No formula rewritten |
| Structures | Items per valuation month, policy, scenario and shock: one struct per Space. Shared formulas with some replaced: two methods of one function. Dynamic reference `act`: a typed field. `Market(a, s, k)`: a dictionary keyed by a tuple |
| Check | `dv01` 36 of 36 bit-equal to live modelx; total equals the test constant 1213.0078861005604; 3,377,141 cached values of 258 cells bit-equal; `cs01` within 9.3e-10 (the live model sums with BLAS) |
| 14 policies, 1 thread | Julia 0.14 to 0.22 s. Incumbent 0.21 to 0.23 s (collect), 0.44 to 0.54 s (direct) [R]. Live modelx 699 s |
| 1,050 policies, 1 thread, same hour, load 1.0 to 1.4 | Julia 10.9 to 11.4 s (10.4 with bounds checks off). Incumbent 6.9 to 8.2 s (collect), 22.7 to 23.6 s (direct). Totals bit-equal |
| 1,050 policies, 2 / 4 threads | Julia 6.6 / 3.15 s, same bits as 1 thread and under a generic CPU target. Incumbent not run on threads here (needs free-threaded Python; 3.12 s on another machine [R]) |
| Per cell value | 42,736 values per Valuation item; 6.2 ns each; C `pow` is 18 % of the time |
| Memory | Peak 400 to 510 MB; item 0.51 MB (incumbent 1.5 MB fixed [R]); garbage collection 0.2 s in 11 s |
| Compile | Load 0.8 s, first report 0.2 to 0.35 s more |
| Static check | JET: 0 errors, 0 run-time dispatch on the report path |

**3.4 Asset step in Julia** [M] (`results/asset_w6_julia.txt`; code in `asset/`)

| Item | Result |
|---|---|
| What | The project's plain-Python reference of the Milestone II step (`devnotes/alm/m2/w6ref.py`): growing book, cash by currency, collateral by netting set, FX, decision and funding in the loop. Ported by hand to direct Julia code, 320 lines, in about 20 minutes [E] |
| Check | 102,000 of 102,000 monthly values and all final units bit-equal to the reference, for 5 opening amounts, at 100 and 5,000 instruments. Correct on the first run |
| Repeat run, 5,000 instruments | Julia 32 to 37 ms (load 1.7). Incumbent form K 27.8 ms [R]; 28 to 35 ms measured here through the dashboard slice. Python reference 1.3 s |
| Solve trial | Julia 35 to 36 ms. Incumbent 42 ms [R] |
| 64 runs on 4 threads | 0.75 s against 2.1 to 2.3 s serial |
| First run | 1.3 to 1.4 s (compile) |

**3.5 Julia in operation** [M]

| Item | Result | File |
|---|---|---|
| Full VA model, fresh process to first result | Script 4.4 to 4.8 s. Precompiled package 0.26 s. System image 0.21 to 0.32 s (build 369 s, 205 MB). Compiled executable 0.033 s (build 50 s, 104 MB bundle) | `julia_deploy_va.txt` |
| No Julia installed | The bundle ran with an empty environment on this machine. Another machine not tried | `julia_deploy_va.txt` |
| First review's failed system image | Its script passed `precompile_execution_file=nothing`, a type error. Not a Julia fault | reproduced in `julia-ops/` |
| juliacall, one thread | 7.7 ms median, 15 ms at the 99th percentile, 72 ms worst in 300 calls; ready 9 s after start | `juliacall_load.txt` |
| juliacall, 4 Python threads calling directly | Hung; killed after 300 s. Through one thread that owns Julia: works | `juliacall_load.txt` |
| 4 processes | 100 to 113 calls per second each; 575 MB each | `juliacall_load.txt` |
| `exp`, `log`, `pow` across CPU targets, 1,000,000 values | Julia's own: 176 `exp` values change. Library shipped inside Julia: none change, also with FMA masked. The machine's C library with FMA masked: 687 `exp`, 25 `log`, 687 `pow` change | `repro_math.txt` |
| Models across CPU targets and threads | DV01 and asset step: same bits under a generic target and on 4 threads | `repro_models.txt` |
| Old versions | Julia 1.9.4 (2023) with JuMP 1.17.0, HiGHS 1.7.5 and others installed in 140 s; the Manifest instantiated again in an empty depot and also ran under 1.13.4. Dependencies were resolved today, not taken from a 2023 lock file | `julia_old_manifest.txt` |

A reproducible Julia run needs: the Julia version, `Manifest.toml`, `exp`/`log`/`pow` taken from the
library shipped with Julia (or another pinned software one), no fused or reordered sums, results
summed in a fixed order across threads. The incumbent and CPython have the same exposure to the
machine's `pow`.

**3.6 AI-driven development** [M]

| Test | Julia route | Incumbent | File |
|---|---|---|---|
| Add a rider to `VA_US_SEC` (3 new cells, 1 Reference, 3 changed formulas; 24 lines added, 3 removed, same source for both) | Translate 0.08 s; compile and check 1,605,671 values 9.7 s | Build 101 s; check 0.9 s | `change_test.txt` |
| Reference run both need (live modelx) | 54 s | 54 s | |
| Errors found late in that change | none | none | |
| Seven planted mistakes in one formula | None rejected at load. JET reports 4 in 0.1 to 0.3 s (misspelt cell, missing argument, string for a number, misspelt field). Silent wrong numbers: wrong time offset, integer where a rate is. At run only: read past a cache | A typed compiler would reject the same 4 at build [J]; Python finds them at run | `planted_julia.txt` |

My own errors while writing about 1,300 lines for the ports: a cache sized by argument name made a
2 MB table (silent, found by profiling); a variable named like a constant function failed after a
60 s check had run; a regular expression failed at run time; one translator ordering bug raised at
generation. No wrong number reached a result. A compiler would have caught the second. Mojo, a
language newer than my training, compiled on the first attempt; its memoised form was slow untuned.

**3.7 Dashboard slice** [M] (`results/dashboard_slice.txt`; code in `dashboard/`)

A page with one control (opening funding ratio) over the asset step at 5,000 instruments; a Python
HTTP server; the engine in-process. Both engines return the same bits.

| | Julia (juliacall) | Incumbent (compiled form K) |
|---|---|---|
| Engine per change | 37 ms | 28 to 35 ms |
| HTTP round trip, median / worst of 60 | 39 / 176 to 193 ms | 37 / 42 ms |
| In headless Chrome: fetch, parse, redraw | 84 ms | 72 ms |
| Ready after start | 8 s | 1.4 s |
| Peak memory | 2.4 GB (the reviewer's dense tables, not inherent) | 0.57 GB |

## 4. Representative models

| Model | Julia | Incumbent | Rust |
|---|---|---|---|
| US SEC | Directly, by translation: VA, UL, MYGA ran, exercised cells bit-equal. Input validation not carried | Exists; VA build re-run here | Not run. Needs writing, by hand or generator [J] |
| UK SEC | Directly: with-profits ran after 5 translator additions | Exists [R] | Not run |
| DV01 | Directly: ran, bit-equal, 0.6 to 0.8 of the incumbent's best speed on 1 thread | Exists; re-run here | Not run. The pilot's task A |
| Bermuda EBS | Asset step with the simple policy: directly, ran. Optimiser in the loop, merging cohorts, forward starts: read only | Exists [R]; form K re-run through the dashboard slice | Not run. The pilot's task B covers the simple step |

## 5. The three named criteria

| Criterion | Julia | Incumbent | Rust |
|---|---|---|---|
| Dashboard | In-process through one owning thread, or a service. 37 ms per change. Any parameter changes without a rebuild. 8 s start [M] | In-process. 28 to 35 ms for a parameter that is an item key. A changed Reference leaves stale values unless a new item or process is made [M] [R] | A wheel in the Python process [R, study]. Not measured on a model |
| Deployment | Julia installed plus a precompiled package (0.26 s start), or a 104 MB bundle (0.03 s) [M]. Other systems not tried | Wheels without a compiler shown for a kernel model [R]. A model change needs a C compiler and 99 to 760 s | One binary or wheel per system [R]. Model changes need the Rust toolchain |
| A run a year later | Version plus Manifest restore today for 2023 packages [M]. Needs pinned math functions | Needs the forks at fixed commits, the C compiler and four emulations [R]. Same exposure to the machine's `pow` [M] | `Cargo.lock`; old toolchains downloadable [R]. `libm` crate for math |

## 6. Findings on the earlier documents

| # | Finding | Evidence |
|---|---|---|
| 1 | First review: "5 times faster than the compiled incumbent" is one model against a stock build. On DV01 the Julia translation is 1.3 to 1.6 times slower than the incumbent's best route and 2 times faster than its direct route | 3.1, 3.3 |
| 2 | First review: "194 of 194" counts only cells its own sample reached, and describes the rest wrongly. 19 to 32 % of the formulas of the four models were never run in Julia | 3.1, 3.2 |
| 3 | First review: its translator handled one model. With-profits needed five more constructs. They were small (59 lines) | 3.2 |
| 4 | First review: "Direct [J]" for DV01 is confirmed by a port. For the Bermuda step it is confirmed for the simple policy only | 3.3, 3.4 |
| 5 | First review: the failed system image was its own script error. A real one takes 6 minutes to build | 3.5 |
| 6 | First review: dashboard latency of 1.6 ms was a toy. On the asset step it is 37 ms, and calls from several Python threads hang. It did not test threads | 3.5, 3.7 |
| 7 | First review: "pinned `exp` and `pow` required" is right and applies to every finalist. Its bit-equality with modelx rests on this machine's C library | 3.5 |
| 8 | First review's figures re-run: VA 0.58 to 0.61 (0.59); incumbent 2.65 to 3.75 (3.04); toy 0.102 (0.101), cells 2.12 (2.07), Numba 0.159 (0.159), blocked Rust 0.097 (0.106). They reproduce. Numba's compile took 1.7 s, not 0.94 | `review1_rerun_sample.txt` |
| 9 | Study: it excluded Rust as a model language because memoised cells cost 7 times a toy loop. Memoised cells are what the SEC models are, and every platform runs them at 5 to 7 ns a value. That is why Rust is on the shortlist | 3.1, 3.3, section 2 |
| 10 | Study and first review: neither tested a typed platform on a real model, nor the incumbent's own best configuration | — |

Not re-checked: the first review's count that 11 % of SEC formulas pass the study's tracer, and its probes.

## 7. Risks, and what would reverse the shortlist

| Risk | What would show it |
|---|---|
| Julia: run-time-only errors slow an AI author on larger models | The pilot's change tests (S2) and error log |
| Julia: start-up and Python glue hurt dashboards | Pilot task C2; a service design if juliacall stays single-threaded |
| Incumbent: build time and missing invalidation block interactive use | Pilot tasks C1, C2 and S5 |
| Rust: a 6,000-line generated model builds slowly, or ownership rules force an awkward form | Pilot task A and S5 |
| All: the optimiser in the loop, merged cohorts and forward starts are untested on the challengers | Not in the pilot. First work after the choice |
| The pilot has one agent per platform | A second agent on the two leaders if the totals are within 15 points |

The shortlist would change if: the owner rules out a second language runtime beside Python (then
Julia leaves and Rust behind a wheel or the incumbent remain); or the owner rules out any
migration (then only the incumbent's build levers matter).

## 8. Not done, and the pilot

**Not done**
- The DV01 port stops at the report: the model's own Outer and collect cells are a hand-written driver; ESG and Data are exported values; 80 cells never evaluated are translated untyped and unchecked; one ESG path.
- The Bermuda port stops at the simple policy on one path: no optimiser, no merging, no haircuts, no forward start, no relationship-style month layer.
- Rust and .NET were not run on any real model. PyPy, Zig, Fortran and Codon were not run.
- No GPU, no distributed run, no other operating system, no ARM.
- The incumbent's VA cost per cell was located (generated code) but not explained.
- A Manifest written in 2023 was not available; old versions were pinned and resolved today.

**The pilot** (ready to hand out)

| File | For |
|---|---|
| `PILOT-BRIEF.md` | All three agents: tasks, interface, outputs, tolerances, rules. 4 hours each, hard stop at 5 |
| `PILOT-ADDENDUM-julia.md`, `-incumbent.md`, `-rust.md` | One per agent: installation from the allowed hosts, starting material, what is known |
| `PILOT-EVALUATION.md` | The evaluator only: 13 checks, 8 weighted criteria with anchors, gates, the decision rule, threats to validity. It holds a change the agents must not see |
| `pilot-inputs/` | 20 MB, 97 files: neutral inputs, reference results, `check_outputs.py`. Verified: the DV01 report and the asset step reproduce from these files alone; change C1's reference was confirmed by live modelx (36 of 36 `dv01` values bit-equal) |

Tasks kept because they separate the platforms: the nested DV01 model in relationship style (A),
the asset step in direct style with a solve (B), one changed relationship (C1), a re-run after a
parameter change (C2), threads and math-library reproducibility (D), running without the toolchain
(E), explaining one number (F). Left out because the review already settles them or they do not
fit a few hours: further SEC models, 5,000 instruments, the optimiser, a graphical dashboard.

Before the pilots start: commit `PILOT-BRIEF.md`, the addenda and `pilot-inputs/` to the `lifelib`
fork branch. Keep `PILOT-EVALUATION.md`, this report and the experiment directories of `round2/`
away from the agents: they contain a complete Julia solution of tasks A and B.
