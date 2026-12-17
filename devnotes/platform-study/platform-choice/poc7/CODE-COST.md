# Code cost and reconciliation

No candidate has a verified before or after engine total. Compiler, runtime, E + A + I and rules removed remain unknown for all three routes. There is no credited saving and no engine ranking.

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

## Development source census

The new spans.csv and components.json cover the specific sources listed in ledger.py. The engine components and authoring split are provisional. They cannot establish production E. Unlisted dependencies have unknown cost. An absent component in this subset carries no evidence of zero cost.

| Observed subset | Python | C# | Julia |
|---|---:|---:|---:|
| E1–E8 combined | 2,696 | 1,290 | 1,264 |
| Integration I | 0 | 23 | 0 |
| E + A + I | 2,696 | 2,242 | 1,649 |
| Including M | 4,905 | 6,779 | 4,963 |
| MYGA M / A | 584 / 0 | 1,240 / 271 | 892 / 120 |
| VA M / A | 1,078 / 0 | 2,108 / 384 | 1,562 / 156 |
| ULSG M / A | 547 / 0 | 1,189 / 274 | 860 / 109 |

The parser counts lines after masking comments and documentation, preserving strings with embedded rules. It decodes Python Cells at their authoritative JSON keys. C# declaration and attribute lines and the Julia schema blocks are separated from model bodies. Mixed signature lines are charged to the formula. Six standalone Julia documentation lines explain the difference from the earlier inventory. Header macros, a conditional C++ branch, a C# contextual keyword and Julia quoted keywords require lexical substitutions for parsing. These affect the counter alone. Every counted span retains the original SHA256.

The staging adapters, generated variants, inherited exports, Cython toolchain and external runtimes need a transitive ownership review. The C++ generator includes mixed targets and the file boundaries in the census do not resolve every backend. Splitting those responsibilities or resolving a disputed line cannot earn reduction credit.

Each route includes all 54 lines of revision.py under integrity. Julia includes 12 more lines for canonicalizing source locations in the generated report. The shared span occurs once in spans.csv with consumers PCJ. Zero in this table means no separate charge in the listed files.

## Isolated simplification trials

The three patches in evidence/simplify-*.patch apply from the study directory. Each JSON receipt binds the original and modified file hashes to three output checks. P added four net lines and was rejected. C reused SparseMemo and J reused the clock analyzer. C removed eight lines and added four. J removed five and added one. The candidate builds still contain the original implementations. No savings enter selection until the full checks and performance comparisons pass.
