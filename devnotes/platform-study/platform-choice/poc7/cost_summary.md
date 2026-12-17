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
