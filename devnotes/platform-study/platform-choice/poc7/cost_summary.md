<!-- cost-start -->
## Development source measured at canonical origins

| Measure | Python → C++ | C# | Julia |
|---|---:|---:|---:|
| Reviewed obligations | 9 | 13 | 13 |
| Engine E | 3,849 | 2,570 | 2,491 |
| Compiler within E | 2,742 | 1,402 | 1,718 |
| Runtime and integration within E | 1,107 | 1,168 | 773 |
| Engine occupied lines | 3,903 | 3,236 | 2,907 |
| Engine syntax tokens | 46,358 | 35,911 | 30,987 |
| Source and binding | 556 | 62 | 401 |
| Types and semantics | 475 | 123 | 68 |
| Planning | 696 | 453 | 495 |
| Recursion | 69 | 586 | 530 |
| Scheduling and loops | 981 | 429 | 587 |
| Numeric and data | 333 | 515 | 65 |
| Portfolio | 344 | 100 | 58 |
| Integrity | 395 | 302 | 287 |
| Boilerplate A | 0 | 914 | 379 |
| Support I | 533 | 184 | 99 |
| E + A + I | 4,382 | 3,668 | 2,969 |
| Models M | 2,209 | 2,396 | 2,355 |
| Including M | 6,591 | 6,064 | 5,324 |
| Experiments in these sources | 1,511 | 768 | 534 |
| MYGA M / A | 584 / 0 | 655 / 266 | 643 / 118 |
| VA M / A | 1,078 / 0 | 1,127 / 379 | 1,105 / 154 |
| ULSG M / A | 547 / 0 | 614 / 269 | 607 / 107 |

Line counts are normalized unless labelled occupied. Tokens and obligations are separate counts. These figures cover the inventoried sources. They cannot establish production E.

| Route | Joint E | E + A + I | Including M |
|---|---:|---:|---:|
| PC | 6,345 | 7,928 | 12,533 |
| PJ | 6,266 | 7,229 | 11,793 |
| CJ | 4,958 | 6,475 | 11,226 |
| PCJ | 8,733 | 10,735 | 17,695 |

### Earlier development snapshot at 98257f2d

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 2,365 | 2,307 |
| Compiler | 2,360 | 1,238 | 1,547 |
| Runtime | 934 | 1,127 | 760 |
| E + A + I | 3,700 | 3,415 | 2,703 |
| Including M | 5,909 | 5,811 | 5,058 |
| Change in measured E | +555 | +205 | +184 |

### Earlier development snapshot at a7aebbb3

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 2,063 | 2,104 |
| Compiler | 2,360 | 952 | 1,387 |
| Runtime | 934 | 1,111 | 717 |
| E + A + I | 3,700 | 3,109 | 2,500 |
| Including M | 5,909 | 5,505 | 4,855 |
| Change in measured E | +555 | +507 | +387 |

### Earlier development snapshot at 7ac929bd

| Measure | P | C | J |
|---|---:|---:|---:|
| Engine E | 3,294 | 1,105 | 1,121 |
| Compiler | 2,360 | 662 | 748 |
| Runtime | 934 | 443 | 373 |
| E + A + I | 3,700 | 2,080 | 1,506 |
| Including M | 5,909 | 4,476 | 3,861 |
| Change in measured E | +555 | +1,465 | +1,370 |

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
