# Engine cost and reconciliation

All three development inventories have unresolved dependencies. No complete before or after build qualifies for ranking. The table below counts the measured subset of each standalone solution. Each deployed route would carry the full cost of its shared sources. No rule removal or line saving enters selection.

<!-- cost-start -->
## Development source measured at canonical origins

| Measure | Python → C++ | C# | Julia |
|---|---:|---:|---:|
| Reviewed obligations | 11 | 14 | 14 |
| Engine E | 7,424 | 4,144 | 4,217 |
| Compiler within E | 2,830 | 2,265 | 2,502 |
| Runtime and integration within E | 4,594 | 1,879 | 1,715 |
| Engine occupied lines | 7,590 | 5,208 | 4,959 |
| Engine syntax tokens | 88,230 | 58,381 | 52,932 |
| Source and binding | 572 | 62 | 404 |
| Types and semantics | 477 | 142 | 140 |
| Planning | 698 | 809 | 793 |
| Recursion | 226 | 751 | 588 |
| Scheduling and loops | 987 | 753 | 976 |
| Numeric and data | 3,560 | 930 | 624 |
| Portfolio | 382 | 150 | 166 |
| Integrity | 522 | 547 | 526 |
| Boilerplate A | 0 | 914 | 382 |
| Support I | 627 | 328 | 278 |
| E + A + I | 8,051 | 5,386 | 4,877 |
| Models M | 2,209 | 2,396 | 2,355 |
| Including M | 10,260 | 7,782 | 7,232 |
| Experiments and unstaged source | 2,480 | 2,088 | 4,796 |
| MYGA M / A | 584 / 0 | 655 / 266 | 643 / 119 |
| VA M / A | 1,078 / 0 | 1,127 / 379 | 1,105 / 155 |
| ULSG M / A | 547 / 0 | 614 / 269 | 607 / 108 |

Line counts are normalized unless labelled occupied. Tokens and obligations are separate counts. These figures cover the inventoried sources. They cannot establish production E.

| Route | Joint E | E + A + I | Including M |
|---|---:|---:|---:|
| PC | 11,462 | 13,269 | 17,874 |
| PJ | 11,535 | 12,760 | 17,324 |
| CJ | 8,243 | 10,048 | 14,799 |
| PCJ | 15,561 | 17,931 | 24,891 |

### Earlier development snapshot at 98257f2d

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 2,365 | 2,307 |
| Compiler | 2,360 | 1,238 | 1,547 |
| Runtime | 934 | 1,127 | 760 |
| E + A + I | 3,700 | 3,415 | 2,703 |
| Including M | 5,909 | 5,811 | 5,058 |
| Change in measured E | +4,130 | +1,779 | +1,910 |

### Earlier development snapshot at a7aebbb3

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 2,063 | 2,104 |
| Compiler | 2,360 | 952 | 1,387 |
| Runtime | 934 | 1,111 | 717 |
| E + A + I | 3,700 | 3,109 | 2,500 |
| Including M | 5,909 | 5,505 | 4,855 |
| Change in measured E | +4,130 | +2,081 | +2,113 |

### Earlier development snapshot at 7ac929bd

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 1,105 | 1,121 |
| Compiler | 2,360 | 662 | 748 |
| Runtime | 934 | 443 | 373 |
| E + A + I | 3,700 | 2,080 | 1,506 |
| Including M | 5,909 | 4,476 | 3,861 |
| Change in measured E | +4,130 | +3,039 | +3,096 |

Changes combine new code and changes in coverage. None counts as a verified saving.

### Staged handover source included above

The replay driver retains the projection routines, policy selector and one policy field declaration per model. X includes unstaged sections of their pinned files.

| Staged name | Route | E | A | I | X | Pinned source |
|---|---|---:|---:|---:|---:|---|
| Toolkit.cs | C | 342 | 0 | 0 | 14 | kit/pilot/dotnet/src/Runtime/Runtime.cs @ cac62ffa |
| Util.cs | C | 38 | 0 | 22 | 41 | kit/pilot/dotnet/src/Runtime/Util.cs @ cac62ffa |
| GapR.cs | C | 191 | 0 | 0 | 0 | gpu-pilot/backends/dotnet/src/R.cs @ 0925d0bc |
| Cells.jl | J | 551 | 0 | 0 | 7 | kit/pilot/julia/src/Cells.jl @ cac62ffa |
| proj_driver.jl | J | 44 | 0 | 0 | 45 | kit/pilot/julia/src/proj_driver.jl @ cac62ffa |
| ModelIO.jl | J | 9 | 0 | 0 | 51 | kit/pilot/julia/src/ModelIO.jl @ cac62ffa |
| runtime.jl | J | 125 | 0 | 0 | 0 | gpu-pilot/backends/julia/src/runtime.jl @ 0925d0bc |
| myga.jl | J | 0 | 1 | 0 | 686 | kit/pilot/julia/model/myga.jl @ cac62ffa |
| va.jl | J | 0 | 1 | 0 | 1155 | kit/pilot/julia/model/va.jl @ cac62ffa |
| unseen.jl | J | 0 | 1 | 0 | 620 | kit/pilot/julia/model/unseen.jl @ cac62ffa |

| Unsettled files | P | C | J |
|---|---:|---:|---:|
| Fork and cache specifications | 0 to 47,748 | — | — |
| Historical release dependencies | — | — | 0 to 59 |

Ranges are physical lines of the listed disputed files only. A dash means no files in that inventory. Neither range bounds the full solution.
<!-- cost-end -->

## How to reproduce the table

Use the checkout, pins, KIT, RUN and Python environment specified in README.md. Run incumbent setup first for the optional fork inventory. The audit never downloads a library. Missing pins leave ownership unresolved.

```bash
"$p7/replay.sh" audit
cd "$p7"
COST_SNAPSHOT="$RUN" python -m unittest cost_tests
cmp "$RUN/spans.csv" spans.csv
cmp "$RUN/cost_totals.json" cost_totals.json
cmp "$RUN/cost_summary.md" cost_summary.md
```

The test suite can also inspect the committed tables by leaving COST_SNAPSHOT unset. It checks the current local source digests as well as the table digest. The cost_totals.json digest covers the sorted-key JSON representation of the canonical rows in ledger order. Repeated staging cannot add rows. A separate path at the source remains chargeable even if its digest matches. The provenance column compares the entire source file to the entry pin, using Git blob identity. A modified file can contain inherited lines. Its entire size is neither growth nor a saving. The pin column identifies the baseline for that comparison or the immutable toolkit source. The SHA256 column binds the measured contents, including decoded formulas under their Projection names. The three release pins used by the compiled Python route come directly from incumbent.py.

## Reading the counts

* spans.csv contains occupied source lines, normalized lines and syntax tokens per disjoint span. components.json retains the occupied-line convention for continuity. cost_totals.json reports the normalized standalone and joint subtotals. cost_largest.csv ranks the ten largest file and component combinations per route.
* The tree-sitter versions in audit-requirements.txt mask comments. The counter also removes Python docstrings and Julia documentation attached to declarations. Normalization discards rows containing only delimiters and Julia block terminators. It preserves control flow, templates and directives. Tokens are syntax-tree leaves attributed to their first row after masking documentation. They include punctuation and use the enclosing language for embedded source. The parser substitutions for quoted and contextual Julia keywords, C# contextual keywords, C++ macros and a conditional branch preserve source rows. There is no formatter-based claim of equivalent complexity across languages.
* E1 through E3 and the generator spans of E4 and E5 make up the compiler. See cost_tables.phase for the exact split. E6 through E8 and the remaining E4 and E5 spans form runtime and integration within E. The separate support column I includes file handling and command transport. The model split charges declarations before the first Cell to A and mixed formula signatures to M. C# Cell and finite-key attributes are A. A zero in this authoring subset does not settle costs of the inherited model or cache declarations.
* The reviewer should inspect revision.py once across all routes, the code inside the Python staging templates, the C# sparse and generated recursive caches and the Julia policy banks and method generation. The resident adapters charge interrupted portfolio work and cleanup to E7, revision binding and edit validation to E8 and command transport to I. The shared interrupt.py client counts as support. Its independent session, cancellation and rollback checks are experiments. Query diagnostics, edit fixtures, independent comparisons, the unused portion of the oracle and the alternate device driver are experimental. A command wrapper with live source checks or formula binding contributes to E even when it also runs benchmarks.
* Existing rules.csv records individual sites. The companion cost_rules.csv consolidates reviewed obligations across routes. Each row links to source anchors, evidence, the failure consequence and a possible simplification. These are counts of the reviewed subset only. Counting files, methods, AST nodes or spans cannot supply the missing semantic rule inventory. Compiler integration, transitive ownership, custom rules and reachability still need review before a comparable finalist can be scored.

## Handover converters

The standalone C# and Julia launchers and their staging steps are included in this inventory. The Bash census uses tree-sitter-bash 0.25.1 and excludes closing fi, esac and done tokens on their own lines. The historical handover.py staging oracle and cs_gap_emit.py experiment are counted as X. Native staging owns the retained transformations.

This census covers the union of the checked paths and the retained native handover, compact, inline, full memo, wide, turbo, reuse, split, prefix, fast, interior, dense, rows and native replay variants. Earlier totals come from the committed cost_totals.json at 98257f2d (inline), a7aebbb3 (handover) and 7ac929bd (before handover). Each normalized line still has one primary role. The changes from the older snapshot include newly covered staging and verification code. The comparison cannot isolate the cost of improving speed.

The audit runs handover.stage for C# and Julia in fresh temporary directories. It checks the shared compact and inline Julia stage, full memo, wide, turbo, reuse, fast, interior and dense settings with CPU, recursive and combined staging. It verifies the Julia worker adapter, factory call, cache limit, recovery counter and mode flags. The reuse checks cover CS_VA22 and POC7_VA22 in the trial identity and replay controls. The Julia stage enables reuse only with both wide and turbo active. It checks that every C# driver file and each top-level Julia include has a source classification. It compares the four original runtime digests, the three complete C# files, the Julia insertion into NativeCells.jl and the single reduction sink in main.jl. The previous R.cs inventory used the entry pin. The active converter uses the loop pin at 0925d0bc, with byte-identical R.cs content. These two observations are charged once. Removing an unused class or macro would require a tested narrower stage.

* Python charges the five pinned incumbent source files once, plus the active binding and build overlays in incumbent.py and p_wide.py. The ledger applies the wide and pooled gather changes in a temporary copy and checks projection bounds, additive writes and item cleanup. It applies the C++ changes to copies of gen.py and host/pilot.cpp and checks the archive against the entry pin. The entire maintained cpp_patch.py script counts, including the classification template removed by p_experiment.py before emission. The live patch logic, bitwise site memoization, initialized history and transposed reduction count separately at their own origins. The census includes precision.py as staged type analysis. Hurdle-only edits, optional counters and comparison runs remain in X. Generated workers and staged copies contribute no duplicate rows.
* C# charges the toolkit memo tables to recursive execution. Numeric helpers in Toolkit.cs, Util.cs and GapR.cs enter E6. File handling and profiling enter I and X. HandoverSchedule.cs includes overload validation, liveness analysis, generated hot and checked paths, policy constants, typed inline bodies and an exact power fallback. RecursiveInline.cs binds symbols (E1), checks operation eligibility (E2) and walks possible callbacks (E3). RecursiveHot.cs and RecursiveEmitter.cs charge slot generation, sentinel storage, direct epoch arrays and resets to E4. Wide retiming is E3, single-return emission is E5 and the rate cache is E6. The reuse variant charges finite-key eligibility to E3, input failure checks to E2 and per-policy slot generation to E5. Timing.cs charges vector reduction over active months to E7, with warmup, sample collection and telemetry in X. The reduction setting in nativebench.py is command transport (I). Both emitters share the power cache template, counted once in HandoverSchedule.cs. The generated reduction template is counted in cs_gap_emit.py at its source.
* Julia charges actual Cells.jl code at the toolkit pin, including the typed caches, clock-independent numeric helpers, graph analysis, memo generator and macros. The pilot graph, typed state checks, pool generator, history locals and power cache added to the checked converter are separate maintained code. The compact step generator in loop.jl includes checked replay after speculative failure. The pilot_space.jl adapter includes helper capture and binding, early read checks, selector splitting and key checks, power storage, report generation and fallback. The full memo limit replacement counts in handover.py. The wide compact loop and ordinal prefix reuse count in loop.jl. For the reuse variant, validated key-list storage counts as runtime. The analysis of leading guards and direct consumers counts as planning, and the emitted reads count as loop generation. The j_experiment_sum.jl sink contributes to E7.
* The native replay adds the Roslyn recursive and scheduled emitters, pinned memo classes, per-worker portfolio drivers and direct reduction checks. The Julia stage extracts the projection driver and policy selection function from the pinned toolkit. The Julia loop generator uses the archived numerical runtime and derives monthly and boundary methods from native expressions.
* Shared preparation and identity checks in handover.py, nativebench.py, trial.py, campaign.py, wide_screen.py and migration.py are charged by consuming route. The timing comparisons and standalone ablations are experiments. The PilotCore wrapper and Common remain disputed historical dependencies. Additional shell setup, deployment and closure evidence remain outside the measured subset.

## Transitive ownership

| Route | Included in development spans | Open question and deciding test |
|---|---|---|
| P | Projection capture, live input binding in verified/oracle.py, stage and build adapters, schedules, the C++ host headers, source overlay in incumbent.py and the five pinned incumbent driver and generator files | Replay with clean upstream modelx and modelx-cython releases. Determine responsibility for forked export, generated typing samples and cache domains. Compare stored model definitions and operative inherited overrides. |
| C | Roslyn binding, conversion guard, dependency walk, both emitters, query and resident methods, checked cache, portfolio code and handover variants | Trace the loaded assemblies and isolate unused toolkit Memo, math and direct runtime paths. Verify behavior after removing each unused path. |
| J | NativeCells binding and type checks, memoization, ordinal planning, worker generation, resident code, canonical artifact checks and checked storage | Trace the loaded methods for the chosen build. Isolate unused PilotCore code and test invalidation after edits. |

cost_dependencies.csv records the eight historically staged runtime sources independently of the current driver. Their bytes and hashes come from the pinned repositories. Six of these paths now carry charges at origin. Replay uses the selection function in ModelIO and the projection driver in proj_driver. Three model metadata declarations and the Julia loop runtime add four further pinned origins. Unstaged lines are excluded. They do not also enter the unsettled ranges. The Python fork envelope counts all tracked Python, Cython and native source files under each package outside test directories, plus the three product-specific cache specifications. These are conservative physical ceilings for the named files, including comments. They exclude untracked output, manifests, system libraries and any other untraced paths. Every unresolved entry has an explicit resolution test. The complete production upper bound remains unknown.

The larger mixed files still need independent classification. In particular P shares C++ emission across targets and carries wrappers for reporting. C# and Julia model revision generators embed test business edits. Boilerplate for stored models, raw template formatting, expression strings in adapters, generated regeneration evidence, and file-level exclusions across the rest of the tree remain possible sources of ranking changes. No partial score should consume these numbers.

## Historical reconciliation

| Reproduced historical checkpoint | P | C | J |
|---|---:|---:|---:|
| Prior inventory | 6,506 | 14,580 | 7,716 |
| Base model source volume | 2,209 | 5,466 | 3,705 |
| Shared fixture and diagnostic files recorded in inventory | 0 | 2,046 | 2,046 |
| Release patch net growth including fast emitters | 0 | 117 | 63 |
| Imported native runtime source staged for release | unmeasured | 860 | 927 |

The table shows overlapping checkpoints. Do not add the rows. Python model volume excludes docstrings and covers 457 Cells decoded from the formula exports. C# and Julia volumes include declarations and wrappers. The old Python census counted 109 authored lines and missed most business formulas. The old C# census included two VA variants with 2,479 lines each matching the base, plus 61 lines of patch files. The 1,952 fixture lines and 94 contract lines are data and test configuration. The Python path also reads the contract. The 1,733 historical shared lines need a consumer review.

Run replay.sh audit to reproduce files.csv and runtime.csv from the pins. Historical roles in files.csv are retained for reconciliation. The classification column is deliberately unknown except for identified fixtures. The counts in runtime.csv use the earlier comment convention. Project runtime dependencies require a reachability review.

The counting policy requires one authoritative source ID per maintained copy. ownership.py checks supplied executable line sets and reviewed spans, charges shared sources in full to each consuming route and checks that claimed savings reconcile to removals. The production closure and reviewed spans are outstanding. In particular P requires review of inherited overlays and compiled recursion, C of overlapping runtime and exception paths, and J of compact memoization, checked histories and the release runtime. Deleting test copies earns no engine credit.

## Reviewed slice

The first span review in ownership.csv covers three different responsibilities. P has 38 lines in normalize.py, including the partial-helper rewrite assigned primarily to planning. C has 126 in the recursive cache generator including its embedded templates. J has 112 in the integer clock analysis. The audit regenerates these rows, including source hashes. This is a check of the counting machinery across languages. These components differ in scope and cannot serve as comparable engine totals.

## Isolated simplification trials

The three patches in evidence/simplify-*.patch apply from the study directory. Each JSON receipt binds the original and modified file hashes to three output checks. P added four net lines and was rejected. C reused SparseMemo and J reused the clock analyzer. C removed eight lines and added four. J removed five and added one. The candidate builds still contain the original implementations. No savings enter selection until the full checks and performance comparisons pass.

cost_reductions.csv reapplies all three patches to isolated copies at commit 5e39f9b6, verifies their source and amended digests, and recomputes normalized changes. The counts in the preceding paragraph refer to raw patch additions and removals. Each production credit is zero because none of these experimental patches is the selected build.
