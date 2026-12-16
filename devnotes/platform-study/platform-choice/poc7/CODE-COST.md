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

The first span review in ownership.csv covers three different responsibilities. P has 38 lines in normalize.py, including the partial-helper rewrite assigned primarily to planning. C has 126 in the recursive cache generator including its embedded templates. J has 98 in the integer clock analysis. The audit regenerates these rows, including source hashes. This is a check of the counting machinery across languages. These components differ in scope and cannot serve as comparable engine totals.
