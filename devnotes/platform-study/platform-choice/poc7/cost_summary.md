<!-- cost-start -->
## Development source measured at canonical origins

| Measure | Python → C++ | C# | Julia |
|---|---:|---:|---:|
| Reviewed obligations | 11 | 14 | 14 |
| Engine E | 7,321 | 3,493 | 3,557 |
| Compiler within E | 2,829 | 1,730 | 2,205 |
| Runtime and integration within E | 4,492 | 1,763 | 1,352 |
| Engine occupied lines | 7,487 | 4,391 | 4,162 |
| Engine syntax tokens | 87,300 | 49,929 | 44,470 |
| Source and binding | 572 | 62 | 391 |
| Types and semantics | 477 | 138 | 86 |
| Planning | 697 | 595 | 663 |
| Recursion | 131 | 602 | 571 |
| Scheduling and loops | 987 | 585 | 861 |
| Numeric and data | 3,560 | 903 | 437 |
| Portfolio | 382 | 100 | 75 |
| Integrity | 515 | 508 | 473 |
| Boilerplate A | 0 | 914 | 379 |
| Support I | 627 | 325 | 278 |
| E + A + I | 7,948 | 4,732 | 4,214 |
| Models M | 2,209 | 2,396 | 2,355 |
| Including M | 10,157 | 7,128 | 6,569 |
| Experiments in these sources | 2,212 | 1,571 | 1,367 |
| MYGA M / A | 584 / 0 | 655 / 266 | 643 / 118 |
| VA M / A | 1,078 / 0 | 1,127 / 379 | 1,105 / 154 |
| ULSG M / A | 547 / 0 | 614 / 269 | 607 / 107 |

Line counts are normalized unless labelled occupied. Tokens and obligations are separate counts. These figures cover the inventoried sources. They cannot establish production E.

| Route | Joint E | E + A + I | Including M |
|---|---:|---:|---:|
| PC | 10,708 | 12,512 | 17,117 |
| PJ | 10,772 | 11,994 | 16,558 |
| CJ | 6,934 | 8,733 | 13,484 |
| PCJ | 14,149 | 16,513 | 23,473 |

### Earlier development snapshot at 98257f2d

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 2,365 | 2,307 |
| Compiler | 2,360 | 1,238 | 1,547 |
| Runtime | 934 | 1,127 | 760 |
| E + A + I | 3,700 | 3,415 | 2,703 |
| Including M | 5,909 | 5,811 | 5,058 |
| Change in measured E | +4,027 | +1,128 | +1,250 |

### Earlier development snapshot at a7aebbb3

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 2,063 | 2,104 |
| Compiler | 2,360 | 952 | 1,387 |
| Runtime | 934 | 1,111 | 717 |
| E + A + I | 3,700 | 3,109 | 2,500 |
| Including M | 5,909 | 5,505 | 4,855 |
| Change in measured E | +4,027 | +1,430 | +1,453 |

### Earlier development snapshot at 7ac929bd

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 1,105 | 1,121 |
| Compiler | 2,360 | 662 | 748 |
| Runtime | 934 | 443 | 373 |
| E + A + I | 3,700 | 2,080 | 1,506 |
| Including M | 5,909 | 4,476 | 3,861 |
| Change in measured E | +4,027 | +2,388 | +2,436 |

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
