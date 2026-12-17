<!-- cost-start -->
## Development source measured at canonical origins

| Measure | Python → C++ | C# | Julia |
|---|---:|---:|---:|
| Reviewed obligations | 9 | 13 | 13 |
| Engine E | 4,013 | 2,770 | 2,738 |
| Compiler within E | 2,820 | 1,559 | 1,930 |
| Runtime and integration within E | 1,193 | 1,211 | 808 |
| Engine occupied lines | 4,068 | 3,476 | 3,193 |
| Engine syntax tokens | 47,990 | 39,106 | 34,273 |
| Source and binding | 570 | 62 | 387 |
| Types and semantics | 477 | 139 | 68 |
| Planning | 696 | 510 | 606 |
| Recursion | 131 | 599 | 575 |
| Scheduling and loops | 981 | 500 | 660 |
| Numeric and data | 333 | 515 | 65 |
| Portfolio | 382 | 100 | 58 |
| Integrity | 443 | 345 | 319 |
| Boilerplate A | 0 | 914 | 379 |
| Support I | 545 | 193 | 108 |
| E + A + I | 4,558 | 3,877 | 3,225 |
| Models M | 2,209 | 2,396 | 2,355 |
| Including M | 6,767 | 6,273 | 5,580 |
| Experiments in these sources | 1,755 | 1,012 | 778 |
| MYGA M / A | 584 / 0 | 655 / 266 | 643 / 118 |
| VA M / A | 1,078 / 0 | 1,127 / 379 | 1,105 / 154 |
| ULSG M / A | 547 / 0 | 614 / 269 | 607 / 107 |

Line counts are normalized unless labelled occupied. Tokens and obligations are separate counts. These figures cover the inventoried sources. They cannot establish production E.

| Route | Joint E | E + A + I | Including M |
|---|---:|---:|---:|
| PC | 6,677 | 8,272 | 12,877 |
| PJ | 6,645 | 7,620 | 12,184 |
| CJ | 5,374 | 6,900 | 11,651 |
| PCJ | 9,281 | 11,295 | 18,255 |

### Earlier development snapshot at 98257f2d

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 2,365 | 2,307 |
| Compiler | 2,360 | 1,238 | 1,547 |
| Runtime | 934 | 1,127 | 760 |
| E + A + I | 3,700 | 3,415 | 2,703 |
| Including M | 5,909 | 5,811 | 5,058 |
| Change in measured E | +719 | +405 | +431 |

### Earlier development snapshot at a7aebbb3

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 2,063 | 2,104 |
| Compiler | 2,360 | 952 | 1,387 |
| Runtime | 934 | 1,111 | 717 |
| E + A + I | 3,700 | 3,109 | 2,500 |
| Including M | 5,909 | 5,505 | 4,855 |
| Change in measured E | +719 | +707 | +634 |

### Earlier development snapshot at 7ac929bd

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 1,105 | 1,121 |
| Compiler | 2,360 | 662 | 748 |
| Runtime | 934 | 443 | 373 |
| E + A + I | 3,700 | 2,080 | 1,506 |
| Including M | 5,909 | 4,476 | 3,861 |
| Change in measured E | +719 | +1,665 | +1,617 |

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
