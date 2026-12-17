# Engine cost and reconciliation

All three development inventories have unresolved dependencies. No complete before or after build qualifies for ranking. The table below counts the measured subset of each standalone solution. Each deployed route would carry the full cost of its shared sources. No rule removal or line saving enters selection.

<!-- cost-start -->
## Development source measured at canonical origins

| Measure | Python → C++ | C# | Julia |
|---|---:|---:|---:|
| Reviewed obligations | 9 | 10 | 10 |
| Engine E | 3,294 | 1,105 | 1,121 |
| Compiler within E | 2,360 | 662 | 748 |
| Runtime and integration within E | 934 | 443 | 373 |
| Engine occupied lines | 3,347 | 1,388 | 1,313 |
| Engine syntax tokens | 42,250 | 16,097 | 13,109 |
| Source and binding | 556 | 30 | 85 |
| Types and semantics | 383 | 10 | 14 |
| Planning | 607 | 207 | 199 |
| Recursion | 62 | 172 | 168 |
| Scheduling and loops | 787 | 296 | 431 |
| Numeric and data | 327 | 110 | 25 |
| Portfolio | 305 | 100 | 38 |
| Integrity | 267 | 180 | 161 |
| Boilerplate A | 0 | 914 | 379 |
| Support I | 406 | 61 | 6 |
| E + A + I | 3,700 | 2,080 | 1,506 |
| Models M | 2,209 | 2,396 | 2,355 |
| Including M | 5,909 | 4,476 | 3,861 |
| Experiments in these sources | 881 | 116 | 129 |
| MYGA M / A | 584 / 0 | 655 / 266 | 643 / 118 |
| VA M / A | 1,078 / 0 | 1,127 / 379 | 1,105 / 154 |
| ULSG M / A | 547 / 0 | 614 / 269 | 607 / 107 |

Line counts are normalized unless labelled occupied. Tokens and obligations are separate counts. These figures cover the inventoried sources. They cannot establish production E.

| Route | Joint E | E + A + I | Including M |
|---|---:|---:|---:|
| PC | 4,345 | 5,726 | 10,331 |
| PJ | 4,361 | 5,152 | 9,716 |
| CJ | 2,172 | 3,532 | 8,283 |
| PCJ | 5,412 | 7,178 | 14,138 |

| Unsettled files | P | C | J |
|---|---:|---:|---:|
| Fork and cache specifications | 0 to 47,748 | — | — |
| Historical release dependencies | — | 0 to 996 | 0 to 1,021 |

Ranges are physical lines of the listed disputed files only. A dash means no files in that inventory. Neither range bounds the full solution.
<!-- cost-end -->

## How to reproduce the table

Use the checkout, pins, KIT, RUN and Python environment specified in README.md. Run incumbent setup first for the optional fork inventory. The audit never downloads a library. Missing pins leave ownership unresolved.

```bash
"$p7/replay.sh" audit
cd "$p7"
python -m unittest cost_tests
cmp "$RUN/spans.csv" spans.csv
cmp "$RUN/cost_totals.json" cost_totals.json
cmp "$RUN/cost_summary.md" cost_summary.md
```

The cost_totals.json digest covers the sorted-key JSON representation of the canonical rows in ledger order. Repeated staging cannot add rows. A separate path at the source remains chargeable even if its digest matches. The provenance column compares the entire source file to the entry pin, using Git blob identity. A modified file can contain inherited lines. Its entire size is neither growth nor a saving. The pin column identifies the baseline for that comparison or the immutable toolkit source. The SHA256 column binds the measured contents, including decoded formulas under their Projection names. The three release pins used by the compiled Python route come directly from incumbent.py.

## Reading the counts

* spans.csv contains occupied source lines, normalized lines and syntax tokens per disjoint span. components.json retains the occupied-line convention for continuity. cost_totals.json reports the normalized standalone and joint subtotals. cost_largest.csv ranks the ten largest file and component combinations per route.
* The tree-sitter versions in audit-requirements.txt mask comments. The counter also removes Python docstrings and Julia documentation attached to declarations. Normalization discards rows containing only delimiters and Julia block terminators. It preserves control flow, templates and directives. Tokens are syntax-tree leaves attributed to their first row after masking documentation. They include punctuation and use the enclosing language for embedded source. The parser substitutions for quoted Julia keywords, C# contextual keywords, C++ macros and a conditional branch preserve source rows. There is no formatter-based claim of equivalent complexity across languages.
* E1 through E3 and the generator spans of E4 and E5 make up the compiler. See cost_tables.phase for the exact split. E6 through E8 and the remaining E4 and E5 spans form runtime and integration within E. The separate support column I includes file handling and command transport. The model split charges declarations before the first Cell to A and mixed formula signatures to M. C# Cell and finite-key attributes are A. A zero in this authoring subset does not settle costs of the inherited model or cache declarations.
* The reviewer should inspect revision.py once across all routes, the code inside the Python staging templates, the C# sparse and generated recursive caches and the Julia policy banks and method generation. The separately maintained resident adapters also count. Query diagnostics, edit fixtures, independent comparisons, the unused portion of the oracle and the alternate device driver are experimental. A command wrapper with live source checks or formula binding contributes to E even when it also runs benchmarks.
* Existing rules.csv records individual sites. The companion cost_rules.csv consolidates reviewed obligations across routes. Each row links to source anchors, evidence, the failure consequence and a possible simplification. These are counts of the reviewed subset only. Counting files, methods, AST nodes or spans cannot supply the missing semantic rule inventory. Compiler integration, transitive ownership, custom rules and reachability still need review before a comparable finalist can be scored.

## Transitive ownership

| Route | Included in development spans | Open question and deciding test |
|---|---|---|
| P | Projection capture, live input binding in verified/oracle.py, stage and build adapters, schedules, the C++ host headers, source overlay in incumbent.py and the five pinned incumbent driver and generator files | Replay with clean upstream modelx and modelx-cython releases. Determine responsibility for forked export, generated typing samples and cache domains. Compare stored model definitions and operative inherited overrides. |
| C | Roslyn binding, conversion guard, dependency walk, both emitters, query and resident methods, checked cache and portfolio code | Trace the loaded assemblies for the chosen build and isolate any required toolkit Memo, math and direct runtime paths. Verify behavior after removing each unused path. |
| J | NativeCells binding and type checks, memoization, ordinal planning, worker generation, resident code, canonical artifact checks and checked storage | Trace the loaded methods for the chosen build. Reconcile any PilotCore and pooling imports with the checked implementation, then test invalidation after edits. |

cost_dependencies.csv records the eight historically staged runtime sources independently of the current driver. Their bytes and hashes come from the pinned repositories. They cannot be treated as free or added in full to a driver that might use a different path. The Python fork envelope counts all tracked Python, Cython and native source files under each package outside test directories, plus the three product-specific cache specifications. These are conservative physical ceilings for the named files, including comments. They exclude untracked output, manifests, system libraries and any other untraced paths. Every unresolved entry has an explicit resolution test. The complete production upper bound remains unknown.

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
