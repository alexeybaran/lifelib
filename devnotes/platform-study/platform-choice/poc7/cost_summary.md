<!-- cost-start -->
## Development source measured at canonical origins

| Measure | Python → C++ | C# | Julia |
|---|---:|---:|---:|
| Reviewed obligations | 9 | 13 | 13 |
| Engine E | 3,294 | 2,063 | 2,104 |
| Compiler within E | 2,360 | 952 | 1,387 |
| Runtime and integration within E | 934 | 1,111 | 717 |
| Engine occupied lines | 3,347 | 2,603 | 2,448 |
| Engine syntax tokens | 42,250 | 29,858 | 26,405 |
| Source and binding | 556 | 42 | 283 |
| Types and semantics | 383 | 18 | 68 |
| Planning | 607 | 375 | 386 |
| Recursion | 62 | 424 | 458 |
| Scheduling and loops | 787 | 343 | 546 |
| Numeric and data | 327 | 501 | 61 |
| Portfolio | 305 | 92 | 52 |
| Integrity | 267 | 268 | 250 |
| Boilerplate A | 0 | 914 | 379 |
| Support I | 406 | 132 | 17 |
| E + A + I | 3,700 | 3,109 | 2,500 |
| Models M | 2,209 | 2,396 | 2,355 |
| Including M | 5,909 | 5,505 | 4,855 |
| Experiments in these sources | 881 | 452 | 219 |
| MYGA M / A | 584 / 0 | 655 / 266 | 643 / 118 |
| VA M / A | 1,078 / 0 | 1,127 / 379 | 1,105 / 154 |
| ULSG M / A | 547 / 0 | 614 / 269 | 607 / 107 |

Line counts are normalized unless labelled occupied. Tokens and obligations are separate counts. These figures cover the inventoried sources. They cannot establish production E.

| Route | Joint E | E + A + I | Including M |
|---|---:|---:|---:|
| PC | 5,303 | 6,755 | 11,360 |
| PJ | 5,344 | 6,146 | 10,710 |
| CJ | 4,074 | 5,505 | 10,256 |
| PCJ | 7,314 | 9,151 | 16,111 |

### Earlier development snapshot at 7ac929bd

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 1,105 | 1,121 |
| Compiler | 2,360 | 662 | 748 |
| Runtime | 934 | 443 | 373 |
| E + A + I | 3,700 | 2,080 | 1,506 |
| Including M | 5,909 | 4,476 | 3,861 |
| Change in measured E | +0 | +958 | +983 |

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
