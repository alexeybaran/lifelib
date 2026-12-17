<!-- cost-start -->
## Development source measured at canonical origins

| Measure | Python → C++ | C# | Julia |
|---|---:|---:|---:|
| Reviewed obligations | 9 | 13 | 13 |
| Engine E | 3,294 | 2,365 | 2,307 |
| Compiler within E | 2,360 | 1,238 | 1,547 |
| Runtime and integration within E | 934 | 1,127 | 760 |
| Engine occupied lines | 3,347 | 2,979 | 2,684 |
| Engine syntax tokens | 42,250 | 33,273 | 28,762 |
| Source and binding | 556 | 59 | 315 |
| Types and semantics | 383 | 98 | 68 |
| Planning | 607 | 412 | 411 |
| Recursion | 62 | 544 | 495 |
| Scheduling and loops | 787 | 376 | 621 |
| Numeric and data | 327 | 502 | 61 |
| Portfolio | 305 | 92 | 52 |
| Integrity | 267 | 282 | 284 |
| Boilerplate A | 0 | 914 | 379 |
| Support I | 406 | 136 | 17 |
| E + A + I | 3,700 | 3,415 | 2,703 |
| Models M | 2,209 | 2,396 | 2,355 |
| Including M | 5,909 | 5,811 | 5,058 |
| Experiments in these sources | 881 | 462 | 222 |
| MYGA M / A | 584 / 0 | 655 / 266 | 643 / 118 |
| VA M / A | 1,078 / 0 | 1,127 / 379 | 1,105 / 154 |
| ULSG M / A | 547 / 0 | 614 / 269 | 607 / 107 |

Line counts are normalized unless labelled occupied. Tokens and obligations are separate counts. These figures cover the inventoried sources. They cannot establish production E.

| Route | Joint E | E + A + I | Including M |
|---|---:|---:|---:|
| PC | 5,605 | 7,061 | 11,666 |
| PJ | 5,547 | 6,349 | 10,913 |
| CJ | 4,579 | 6,014 | 10,765 |
| PCJ | 7,819 | 9,660 | 16,620 |

### Earlier development snapshot at a7aebbb3

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 2,063 | 2,104 |
| Compiler | 2,360 | 952 | 1,387 |
| Runtime | 934 | 1,111 | 717 |
| E + A + I | 3,700 | 3,109 | 2,500 |
| Including M | 5,909 | 5,505 | 4,855 |
| Change in measured E | +0 | +302 | +203 |

### Earlier development snapshot at 7ac929bd

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 1,105 | 1,121 |
| Compiler | 2,360 | 662 | 748 |
| Runtime | 934 | 443 | 373 |
| E + A + I | 3,700 | 2,080 | 1,506 |
| Including M | 5,909 | 4,476 | 3,861 |
| Change in measured E | +0 | +1,260 | +1,186 |

Changes combine new code and changes in coverage. None counts as a verified saving.

### Staged handover source included above

| Staged name | Route | E | I | X | Pinned source |
|---|---|---:|---:|---:|---|
| Toolkit.cs | C | 342 | 0 | 14 | kit/pilot/dotnet/src/Runtime/Runtime.cs @ cac62ffa |
| Util.cs | C | 38 | 22 | 41 | kit/pilot/dotnet/src/Runtime/Util.cs @ cac62ffa |
| GapR.cs | C | 191 | 0 | 0 | gpu-pilot/backends/dotnet/src/R.cs @ 0925d0bc |
| Cells.jl | J | 551 | 0 | 7 | kit/pilot/julia/src/Cells.jl @ cac62ffa |

| Unsettled files | P | C | J |
|---|---:|---:|---:|
| Fork and cache specifications | 0 to 47,748 | — | — |
| Historical release dependencies | — | — | 0 to 284 |

Ranges are physical lines of the listed disputed files only. A dash means no files in that inventory. Neither range bounds the full solution.
<!-- cost-end -->
