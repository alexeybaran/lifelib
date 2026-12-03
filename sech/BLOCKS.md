# Where the released constructs went: SEC → SECH by block of syntax

Every difference between each released `X_SEC` (lifelib-products main `4de4d352`) and its higher-level `X_SECH`
(this branch), cell by cell, in exactly one bucket: the block of syntax that made the SEC construct unnecessary, or
one of the not-syntax buckets B, C and E. The baseline is SEC, not SE. Section 1 is the bucket tables; section 2 the
totals per bucket; section 3 the buckets with little or no benefit; section 4 the lowered sites per compiler block in
each build; section 5 why PA_UK and Term_US measure below 1; section 6 the override list.

## Method

`sech/harness/blocks.py` lists every item of `Data` and `Projection` in both texts: each cell, and each module-level
Reference by name. A released item is identical, changed or removed; a higher-level item is in the released text or
new. Lines are counted as in `sech/CASE-ALL.md`: code lines, without docstrings, comments or blank lines
(`cells_lib.py`). Each changed, removed or new item gets one bucket, and its line delta (higher minus released) and
cell delta (−1 removed, +1 new) go to that bucket, so the buckets sum exactly to each Space's change; the script
checks the sum for every model and Space.

The bucket comes from rules in `classify` or, where a rule cannot class an item or classes it wrongly, from the
model's override file `sech/harness/blocks_overrides/<MODEL>.json`. The rules alone left 136 items unclassed and
misclassed others; 349 overrides, each with a one-line note, settle them (section 6). Two conventions decide the
hard cases:
- **Dominance.** An item touched by two things goes to the one that accounts for most of its line change; the note
  names the other. No item is split.
- **Moves.** Where logic moves from one item to another (a refusal out of a removed helper into its caller, a count
  cell's check into the table that replaces it), both items go to the same bucket.

**Validation on MYGA.** CASE-MYGA section 2 groups the same changes by construct. The buckets reproduce it:
- `Data`: buckets 1 + 2 = −64 − 42 = **−106** (row reads); 3 + 4 + 5 = −28 − 39 − 26 = **−93** (arrays and
  extents); B = **0** (SE's spelling).
- `Projection`: 1 + 2 = **−2**; 3 + 4 + 5 = −1 + 0 + 4 = **+3**; B = **−16**.
- Cells: `Data` 21 identical, 1 changed, 5 new; `Projection` 102 identical, 55 changed, 2 new, 3 removed.

The page's two-row overlap (`proj_len`, `scenario_rate`, `mort_rate` in both rows) is resolved to single buckets:
`proj_len` 4, `scenario_rate` 5, and `mort_rate` 3 together with the removed `mort_rate_at`, one move.

Reproduce: `sech/harness/blocks.py MODEL [--items | --dump]` (reconciliation, every item with its bucket and note, or
every diff); `blocks_md.py OUT MODEL ...` (the tables of this page); `blocks_sites.py BUILDS OUT MODEL ...`
(section 4); `cellcost.py BUILD DUMP` (section 5).

Buckets:
- **1** row attribute read: `model_point()["x"]` in place of a `Data` vector read at `[idx]`. This includes keying by
  `point_id`, the `model_points` table, and per-policy numbers as model-point columns.
- **2** text decode from the row: `is_*` cells comparing the row's text, in place of decoded `Data` vectors and the
  released integer code constants.
- **3** keyed table read `.loc[key, col]`, in place of a padded value array.
- **4** membership `key in index` / KeyError, in place of count, extent, first/last and bound cells and range guards.
- **5** step lookup `index.asof`, in place of a step array expanded per month.
- **6** per-policy sub-table or prefix view `.loc[group]` and loops over its index.
- **7** vectors: list-valued cells in place of hand-split scalars or arrays.
- **8** generators and reductions: `sum`/`any`/`all`/`max`/`min` over a generator or tuple, in place of hand loops
  and hand-written adds.
- **9** tuple unpacking / multi-value cells in place of a hand split.
- **B** SE's spelling where SEC differs only in form.
- **C** items that exist only for the domain rule.
- **E** anything else, each item named.

## 1. Model × bucket

Line deltas, `Data`:

| model | 1 | 2 | 3 | 4 | 5 | 6 | 7 | B | E | total | released → higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Term_US | +2 |  | -2 | -32 |  |  |  | -1 | -8 | -41 | 242 → 201 |
| ULB_UK | -43 | -6 | -17 |  |  |  |  |  |  | -66 | 297 → 231 |
| CI_UK | -51 | -18 | -30 |  |  |  |  |  |  | -99 | 407 → 308 |
| WholeLife_US | -1 | -11 | -51 | -86 |  |  |  |  |  | -149 | 545 → 396 |
| Term_UK | -65 | -36 | -29 | -3 |  |  |  | -1 |  | -134 | 543 → 409 |
| SPIA_US | -333 | -28 | -11 | -40 |  |  |  | +0 | +0 | -412 | 674 → 262 |
| WOL_UK | -32 | -12 | -12 |  |  |  |  |  |  | -56 | 435 → 379 |
| UL_US | -69 | -12 | -35 | -9 |  |  |  |  |  | -125 | 609 → 484 |
| IP_UK | -31 | -12 | -45 | -14 |  | -27 |  | -2 |  | -131 | 562 → 431 |
| PA_UK | -267 | -27 | -15 |  |  |  |  |  |  | -309 | 604 → 295 |
| ULSG_US | -80 | -20 | -49 | -30 |  |  |  |  |  | -179 | 600 → 421 |
| WP_UK | -45 |  | -16 | -2 |  |  | -14 |  |  | -77 | 399 → 322 |
| VUL_US | -83 | -10 | -30 | -41 |  |  |  |  |  | -164 | 787 → 623 |
| DIA_US | -331 | -41 | -21 | -42 |  | -30 |  |  | +0 | -465 | 1,093 → 628 |
| IUL_US | -87 | -16 | -78 | -12 |  |  |  | +0 |  | -193 | 740 → 547 |
| FIA_US | -78 | -21 | -44 | -41 |  | -34 |  | +0 |  | -218 | 820 → 602 |
| VA_US | -68 | -30 | -67 | -34 |  | -129 |  | -12 |  | -340 | 1,076 → 736 |
| RILA_US | -83 | -20 | -72 | -69 | -105 |  |  | -2 |  | -351 | 877 → 526 |
| MYGA_US | -64 | -42 | -28 | -39 | -26 |  |  | +0 |  | -199 | 706 → 507 |
| **all** | **-1,809** | **-362** | **-652** | **-494** | **-131** | **-220** | **-14** | **-18** | **-8** | **-3,708** | **12,016 → 8,308** |

Cell deltas, `Data`:

| model | 1 | 2 | 3 | 4 | 5 | 6 | 7 | B | E | total | released → higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Term_US | -3 |  | -1 | -4 |  |  |  | +0 | -4 | -12 | 29 → 17 |
| ULB_UK | -14 | -1 | -1 |  |  |  |  |  |  | -16 | 28 → 12 |
| CI_UK | -14 | -3 | +0 |  |  |  |  |  |  | -17 | 31 → 14 |
| WholeLife_US | -8 | -3 | -2 | -8 |  |  |  |  |  | -21 | 49 → 28 |
| Term_UK | -18 | -6 | -3 | -1 |  |  |  | +0 |  | -28 | 45 → 17 |
| SPIA_US | -40 | -11 | -1 | -6 |  |  |  | +0 | +0 | -58 | 70 → 12 |
| WOL_UK | -12 | -2 | +0 |  |  |  |  |  |  | -14 | 30 → 16 |
| UL_US | -17 | -6 | -2 | -1 |  |  |  |  |  | -26 | 53 → 27 |
| IP_UK | -11 | -2 | -4 | -2 |  | -1 |  | +0 |  | -20 | 41 → 21 |
| PA_UK | -36 | -11 | -1 |  |  |  |  |  |  | -48 | 59 → 11 |
| ULSG_US | -20 | -4 | -5 | -4 |  |  |  |  |  | -33 | 56 → 23 |
| WP_UK | -16 |  | +0 | -1 |  |  | -1 |  |  | -18 | 33 → 15 |
| VUL_US | -19 | -5 | +0 | -4 |  |  |  |  |  | -28 | 65 → 37 |
| DIA_US | -43 | -17 | -6 | -6 |  | -2 |  |  | +0 | -74 | 93 → 19 |
| IUL_US | -24 | -8 | -6 | -2 |  |  |  | +0 |  | -40 | 68 → 28 |
| FIA_US | -25 | -7 | -3 | -13 |  | -1 |  | +0 |  | -49 | 76 → 27 |
| VA_US | -24 | -10 | -4 | -9 |  | -8 |  | +1 |  | -54 | 90 → 36 |
| RILA_US | -29 | -10 | -5 | -9 | -5 |  |  | -1 |  | -59 | 81 → 22 |
| MYGA_US | -22 | -14 | -1 | -9 | -2 |  |  | +0 |  | -48 | 75 → 27 |
| **all** | **-395** | **-120** | **-45** | **-79** | **-7** | **-12** | **-1** | **+0** | **-4** | **-663** | **1,072 → 409** |

Line deltas, `Projection`:

| model | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | B | E | total | released → higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Term_US | -2 | +2 | +2 |  |  |  |  |  |  | -1 | +1 | 268 → 269 |
| ULB_UK | -2 | -5 | +1 |  |  |  |  | +0 | -38 |  | -44 | 546 → 502 |
| CI_UK | -2 | +0 | +2 |  |  |  |  | -25 |  |  | -25 | 648 → 623 |
| WholeLife_US | -6 | -2 | +7 |  |  |  |  |  | +0 |  | -1 | 550 → 549 |
| Term_UK | -2 | +0 | +1 | -2 |  |  |  | -11 | -4 |  | -18 | 531 → 513 |
| SPIA_US | +0 | +17 | +1 |  |  |  |  | +0 | +0 |  | +18 | 590 → 608 |
| WOL_UK | -2 |  | -1 |  |  |  |  | -3 | -63 |  | -69 | 693 → 624 |
| UL_US | +2 | +0 | +6 | -9 |  |  |  |  | +4 |  | +3 | 567 → 570 |
| IP_UK | +4 | -6 | +0 | -2 |  | +10 | +10 | -68 | +0 |  | -52 | 772 → 720 |
| PA_UK | +0 | +13 | +2 |  |  |  |  | +0 | -73 |  | -58 | 798 → 740 |
| ULSG_US | -1 | +8 | +11 | -4 |  |  |  | -12 | +1 |  | +3 | 794 → 797 |
| WP_UK | -2 | +0 | +0 |  |  |  | +5 | -38 | -118 |  | -153 | 1,134 → 981 |
| VUL_US | +2 | +0 | +11 | -22 |  |  |  | -15 | +2 |  | -22 | 897 → 875 |
| DIA_US | +4 | +20 | -1 |  |  |  |  | -12 | -5 | +0 | +6 | 1,110 → 1,116 |
| IUL_US | +2 | +0 | +8 | -14 |  |  |  |  | +6 |  | +2 | 1,070 → 1,072 |
| FIA_US | -1 | +0 | +1 |  |  | +4 |  |  | +4 |  | +8 | 1,215 → 1,223 |
| VA_US | -2 | +0 | +5 |  |  | -1 |  |  | -27 |  | -25 | 1,385 → 1,360 |
| RILA_US | -2 | +0 | +6 | -2 | +3 |  | -33 | -35 | -17 |  | -80 | 1,436 → 1,356 |
| MYGA_US | -2 | +0 | -1 | +0 | +4 |  |  |  | -16 |  | -15 | 798 → 783 |
| **all** | **-12** | **+47** | **+61** | **-55** | **+7** | **+13** | **-18** | **-219** | **-344** | **-1** | **-521** | **15,802 → 15,281** |

Cell deltas, `Projection`:

| model | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | B | E | total | released → higher |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Term_US | -1 | +0 | +0 |  |  |  |  |  |  | +0 | -1 | 64 → 63 |
| ULB_UK | -1 | -1 | +0 |  |  |  |  | +0 | -4 |  | -6 | 89 → 83 |
| CI_UK | -1 | +0 | +0 |  |  |  |  | +0 |  |  | -1 | 80 → 79 |
| WholeLife_US | -3 | +2 | +0 |  |  |  |  |  | -3 |  | -4 | 118 → 114 |
| Term_UK | -1 | +0 | +0 | +0 |  |  |  | +0 | +0 |  | -1 | 91 → 90 |
| SPIA_US | -1 | +0 | +0 |  |  |  |  | +0 | +0 |  | -1 | 98 → 97 |
| WOL_UK | -1 |  | -1 |  |  |  |  | +0 | -6 |  | -8 | 85 → 77 |
| UL_US | +1 | +0 | +0 | +0 |  |  |  |  | -2 |  | -1 | 136 → 135 |
| IP_UK | -1 | -2 | +0 | -1 |  | -1 | +1 | +0 | +0 |  | -4 | 89 → 85 |
| PA_UK | -1 | +0 | +0 |  |  |  |  | +0 | -7 |  | -8 | 100 → 92 |
| ULSG_US | -1 | +0 | +0 | -1 |  |  |  | -3 | +0 |  | -5 | 165 → 160 |
| WP_UK | -1 | +0 | -1 |  |  |  | +1 | -1 | -8 |  | -10 | 124 → 114 |
| VUL_US | +1 | +0 | +2 | +0 |  |  |  | +0 | -2 |  | +1 | 181 → 182 |
| DIA_US | -1 | +0 | -1 |  |  |  |  | +1 | +0 | +0 | -1 | 154 → 153 |
| IUL_US | +1 | +0 | +0 | +0 |  |  |  |  | -2 |  | -1 | 202 → 201 |
| FIA_US | -1 | +0 | +0 |  |  | +0 |  |  | +0 |  | -1 | 200 → 199 |
| VA_US | -1 | +0 | +0 |  |  | -2 |  |  | +0 |  | -3 | 241 → 238 |
| RILA_US | -1 | +0 | +0 | +0 | +1 |  | -1 | +0 | +0 |  | -1 | 202 → 201 |
| MYGA_US | -1 | +0 | +0 | +0 | +1 |  |  |  | -1 |  | -1 | 160 → 159 |
| **all** | **-15** | **-1** | **-1** | **-2** | **+2** | **-3** | **+1** | **-3** | **-35** | **+0** | **-57** | **2,579 → 2,522** |

Reconciliation: `Data` 12,016 → 8,308 lines (−3,708) and 1,072 → 409 cells (−663); `Projection` 15,802 → 15,281
(−521) and 2,579 → 2,522 (−57). Every row sums to its model's change, and the script asserts it for each model and
Space.

## 2. Totals per bucket

| bucket | Data lines | Data cells | Projection lines | Projection cells | items | models |
|---|---:|---:|---:|---:|---:|---|
| 1 row attribute read | -1,809 | -395 | -12 | -15 | 992 | 19 |
| 2 text decode from the row | -362 | -120 | +47 | -1 | 261 | 19 |
| 3 keyed table read | -652 | -45 | +61 | -1 | 258 | 19 |
| 4 membership | -494 | -79 | -55 | -2 | 114 | 15 |
| 5 step lookup (asof) | -131 | -7 | +7 | +2 | 11 | 2: RILA_US, MYGA_US |
| 6 per-policy sub-table / prefix view | -220 | -12 | +13 | -3 | 53 | 4: IP_UK, DIA_US, FIA_US, VA_US |
| 7 vectors (list cells) | -14 | -1 | -18 | +1 | 12 | 3: IP_UK, WP_UK, RILA_US |
| 8 generators and reductions | +0 | +0 | -219 | -3 | 40 | 12 |
| 9 tuple / multi-value cells | | | | | 0 | none |
| B SE spelling | -18 | +0 | -344 | -35 | 185 | 18 |
| C domain rule | | | | | 0 | none |
| E other | -8 | -4 | -1 | +0 | 9 | 3: Term_US, SPIA_US, DIA_US |

**Bucket B, split.** Of B's −344 `Projection` lines, **-230** lines and -20 cells (43 items) are
the released year-step construct: `*_py` cells that carry a chain by policy year, to bound the recursion depth of
the compiled chain, and the cells that called them. The higher-level text returns to SE's month chain. These sit in
four models:

| model | year-step lines | cells | items | all of B, `Projection` lines |
|---|---:|---:|---:|---:|
| ULB_UK | -30 | -3 | 6 | -38 |
| WOL_UK | -63 | -6 | 10 | -63 |
| PA_UK | -22 | -3 | 6 | -73 |
| WP_UK | -115 | -8 | 21 | -118 |

The rest of B, **−114** lines, is SE's spelling elsewhere: operands passed straight to `min`/`max`,
helper cells SE does not have, and line breaks.

**Stack depth.** Dropping the year-step chains removes the released models' stack-depth margin, and nothing in the
proposed compiler replaces it.
- **Why the released text has them.** A compiled chain recurses C to C, one frame a cell, on the C stack, which the
  interpreter's recursion limit does not count. The released text blocks its chains by policy year so that a cold
  call in the last month runs a chain of about 215 cells, not about 1,236.
- **Why no run here hit the limit.** The harness's runs warm every chain in ascending months, so each call finds the
  month before cached. They also run on the 8 MiB main thread, and `threads.py` gives each worker 64 MiB.
- **The test.** `sech/harness/coldstack.py` runs the released models' own deepest cold call, compiled, on both
  builds:
  - the rows and References of each model's `test_the_longest_cover_runs_cold_on_a_one_megabyte_stack`: the longest
    cover, issued now and 120 months on;
  - each head called once at `proj_len() - 1` on a fresh item, on a thread of each stack size from 64 KiB to 2 MiB.
  - Results, smallest thread stack that returns every value:

| model | heads | released (year-step chains) | higher-level (month chains) |
|---|---|---:|---:|
| WP_UK | `net_cf`, `check_pols_roll_fwd_resid`, `claims(ALL)` | 128 KiB | 320 KiB |
| WP_UK | `smoothing_account` | 96 KiB | 192 KiB |
| WOL_UK | `net_cf`, `check_pols_roll_fwd_resid`, `claims(DEATH_PU)` | 128 KiB | 320 KiB |
| ULB_UK | `net_cf`, `check_unit_funding_resid` | 96 KiB | 320 KiB |
| PA_UK | `net_cf`, `cum_annuity_all`, `vp_balance` | 128 KiB | 320 KiB |

- **Below those sizes** the child either ends on a segfault or is stopped by Python's own C-stack guard
  (`RecursionError: Stack overflow`). No size gave a different value.
- **At 1 MiB and on the main thread**, both builds return every value, identical between the released and the
  higher-level build. At 1 MiB the higher-level text has about 3.2 times its need, against 8 to 10 times for the
  released text.
- **Not tested:** Linux only, on this machine; Windows and a CI runner were not tried. The released notes found a CI
  runner needing two to four times this machine's stack, which would put 320 KiB at 640 KiB to 1.28 MiB, at or past
  1 MiB.

**Beside the buckets** (not in the reconciliation):

| model | identical cells (Data; Projection) | of them by choice (differ from SE) | refusal lines released → higher (Data; Projection) | sample run lines released → higher |
|---|---|---|---|---|
| Term_US | 12; 47 | 8; 6 | 60 → 58; 18 → 19 | 31 → 14 |
| ULB_UK | 10; 55 | 5; 16 | 81 → 81; 134 → 134 | 18 → 17 |
| CI_UK | 10; 54 | 6; 21 | 105 → 101; 228 → 228 | 28 → 15 |
| WholeLife_US | 24; 66 | 18; 12 | 114 → 114; 24 → 27 | 41 → 20 |
| Term_UK | 12; 57 | 4; 21 | 128 → 127; 81 → 75 | 29 → 16 |
| SPIA_US | 5; 60 | 0; 8 | 84 → 84; 117 → 118 | 32 → 17 |
| WOL_UK | 12; 42 | 6; 14 | 137 → 137; 205 → 205 | 25 → 23 |
| UL_US | 18; 95 | 4; 17 | 169 → 158; 40 → 29 | 42 → 26 |
| IP_UK | 14; 40 | 4; 4 | 146 → 146; 249 → 253 | 25 → 25 |
| PA_UK | 5; 50 | 2; 7 | 83 → 83; 248 → 246 | 27 → 23 |
| ULSG_US | 18; 121 | 4; 30 | 148 → 145; 48 → 48 | 41 → 25 |
| WP_UK | 11; 50 | 5; 10 | 116 → 116; 323 → 321 | 49 → 49 |
| VUL_US | 20; 121 | 3; 34 | 192 → 185; 74 → 51 | 68 → 50 |
| DIA_US | 12; 102 | 7; 16 | 234 → 234; 135 → 136 | 52 → 37 |
| IUL_US | 16; 145 | 4; 38 | 191 → 184; 73 → 54 | 56 → 38 |
| FIA_US | 21; 144 | 11; 45 | 220 → 220; 77 → 78 | 84 → 53 |
| VA_US | 24; 163 | 15; 40 | 253 → 253; 151 → 142 | 140 → 98 |
| RILA_US | 18; 123 | 5; 57 | 205 → 205; 200 → 188 | 113 → 87 |
| MYGA_US | 21; 102 | 11; 31 | 195 → 195; 38 → 38 | 54 → 27 |
| **all** | 283; 1,637 | 122; 427 | 2,861 → 2,826; 2,463 → 2,390 | 955 → 660 |

- *Identical by choice*: cells identical to SEC and different from SE's text, or absent from it. These are
  bucket A of the request: zero delta, counted only.
- *Refusal lines*: code lines of `raise` statements and of `if` tests whose body is only a `raise`, in each text.
  Reading the figures with or without them is the request's bucket C (section 3).
- *Sample run* (D): `sample_sec.py` against `sample_sech.py`. The spec file `spec_sec.py` is shared, unchanged.

## 3. Buckets with little or no benefit

- **9, tuple / multi-value cells: none.** No released text hand-splits a tuple-valued cell that the higher-level text
  joins.
  - The two candidates are SE's own spelling and are in B: the `claims(t, kind)` dispatch that replaces released
    `claims_death`/`claims_lapse` cells (UL, IUL, VUL, WholeLife; in ULSG the removed hand compensated sum
    dominates, so 8), and `lo, hi = ...` in WholeLife.
  - IP's tuple cohorts, the one SE form that needed tuple-valued cells, are written in the adjusted model's form
    instead: CASE-ALL section 3, tuples 100,067,490 instructions per projection (7.86) against 8,065,795 (0.634).
- **C, domain rule: no item exists only for it.** Every refusal, clamp or emulation the domain rule added sits in an
  item that also changes its data access, so it is in that item's bucket, with C in the note. Examples: MYGA's
  `scenario_rate` (5), DIA's `premium_pm` (3), WholeLife's `policy_term` and `modal_factor` (2).
  - Read with or without the refusals: refusal lines are 2,861 → 2,826 in `Data` and 2,463 → 2,390 in `Projection`
    over the 19 models.
  - So the higher-level texts have 35 and 73 fewer refusal lines than the released ones. The released guard lines
    they no longer need (count and extent checks, index guards) outnumber the domain-rule refusals they carry.
- **7, vectors: 3 models, −32 lines in all** (IP, WP, RILA).
  - The vector compiler block's 44 sites (section 4) are all in cells that changed, most classed in other buckets by
    dominance:
    - list-cell loops replacing the released integer-range loops over subaccounts (VUL, VA; buckets 8, 6 and 4);
    - `horizon_mths`, a `min` over a list of one or two ages (SPIA, PA, DIA);
    - IP's cohort vectors (7 and 8).
  - In the released builds those loops are C integer ranges, with no list and no vector report. No figure isolates
    the list form: not measured.
  - The one measured form choice is IP's, which went the other way: the SE form with lists built by comprehension
    and concatenation measured 29,635,850 (2.33); the adjusted model's form with a C loop, 8,065,795 (0.634)
    (CASE-ALL section 3).
- **5, asof: 2 models** (MYGA, RILA), −131 `Data` lines, +7 `Projection`. It is the bucket with the largest measured
  effect per site:
  - MYGA: SE's text column name 1.835, the adjusted `asof` form 1.022;
  - RILA: SE's form 2.10, the adjusted form 1.089 (CASE-ALL section 3).
- **6, sub-table / prefix view: 4 models** (IP, DIA, FIA, VA), −220 `Data` lines, +13 `Projection`. No with/without
  figure was measured.
- **8, generators and reductions: 12 models, −219 `Projection` lines, 0 in `Data`.** Most of it is hand compensated
  sums replaced by `sum(...)`. By model: IP −68, WP −38, RILA −35, CI −25 (`claims` alone).
  - The reductions are lowered at 69 sites in all (section 4). 22 reductions over Python objects stay boxed
    (`reduction-on-objects`), among them RILA's `opt_portfolio_at` over `opt_legs()` and WholeLife's `ALL` sums.
  - No with/without instruction figure was measured for this bucket.
- **E: 9 items, −9 lines.**
  - Term_US's shock-lapse group: four column and count cells of a product table, replaced by a loop over its rows
    as SE writes it.
  - Re-wrapped messages in SPIA's and DIA's `Data.point_id`, and a renamed local in DIA's `annuity_factor_at`.

- Term_US Data.`shock_lapse_table` (changed, +3): empty-table refusal moved in from shock_lapse_buckets; one move with it
- Term_US Data.`shock_lapse_buckets` (removed, -5): bucket count of the shock lapse table; its refusal moved into shock_lapse_table, shock_lapse_rate iterates the table rows
- Term_US Data.`shock_lapse_jump_lo` (removed, -2): column vector of the shock lapse table; shock_lapse_rate iterates the table rows
- Term_US Data.`shock_lapse_jump_hi` (removed, -2): column vector of the shock lapse table; shock_lapse_rate iterates the table rows
- Term_US Data.`shock_lapse_bucket_rate` (removed, -2): column vector of the shock lapse table; shock_lapse_rate iterates the table rows
- Term_US Projection.`shock_lapse_rate` (changed, -1): iterates the shock lapse table rows as SE does, in place of its column vectors and bucket count
- SPIA_US Data.`point_id` (changed, +0): refusal messages re-wrapped only; no code change and SE has no such cell
- DIA_US Data.`point_id` (changed, +0): refusal message strings re-wrapped only; no change in logic
- DIA_US Projection.`annuity_factor_at` (changed, +0): local variable horizon renamed last; no change in logic

## 4. Lowered sites per compiler block

Counted from each committed SECH build's reports (the final pass at `2c1b77dc`; `sech/harness/blocks_sites.py`), with
the block names of the compiler fork's `devnotes/syntax-blocks.md` (`r5/reads-no-recorder`, `d0ff3db`). Sources:
- P1–P6: the `_mx_table_reads.json` entries by form (`frame_reads.py`): P1 = L2, P2 = L1, P3 = L3, P4 = L6,
  P5 = L7, P6 = L8 + L5.
- P7: the frames prepared at bind.
- V: the vector sites lowered (`vectors.lowered`).
- G: `native_expressions` less one per native-math helper, plus `native_tuple_int_loops`. The report folds lowered
  reductions, enum memberships and native math into one count, and no build has an enum comparison.
- E: `native_enum_comparisons` + `native_enum_constants`.
- L, typed item locals: not in the reports, so not counted.

| model | P1 row read | P2 keyed .loc | P3 sub-table / prefix view | P4 asof | P5 membership | P6 index loops, extremes | P7 admission (frames prepared) | V vectors | G reductions | E enums | reductions left on objects | reads left on pandas |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Term_US | 13 | 3 |  |  | 2 | 1 | 8 |  |  |  |  | 13 (Data 13) |
| ULB_UK | 19 | 2 |  |  |  |  | 6 |  | 4 |  |  | 30 (Data 30) |
| CI_UK | 26 | 5 |  |  |  | 1 | 6 |  | 5 |  | 2 | 30 (Data 30) |
| WholeLife_US | 30 | 5 |  |  | 5 |  | 10 |  | 7 |  | 4 | 29 (Data 29) |
| Term_UK | 34 | 6 |  |  |  |  | 9 |  | 4 |  |  | 46 (Data 46) |
| SPIA_US | 54 | 3 |  |  | 2 | 2 | 10 | 2 | 7 |  | 5 | 21 (Data 21) |
| WOL_UK | 22 | 3 |  |  |  | 1 | 9 |  | 2 |  |  | 44 (Data 44) |
| UL_US | 26 | 9 |  |  | 3 | 7 | 14 |  | 1 |  |  | 57 (Data 57) |
| IP_UK | 18 | 5 | 2 |  | 1 | 1 | 12 | 19 | 6 |  | 2 | 54 (Data 54) |
| PA_UK | 52 | 1 |  |  |  | 1 | 7 | 2 | 4 |  | 1 | 24 (Data 24) |
| ULSG_US | 33 | 10 |  |  | 4 | 1 | 12 |  | 1 |  |  | 54 (Data 54) |
| WP_UK | 23 | 3 |  |  |  |  | 9 |  | 7 |  | 1 | 39 (Data 39) |
| VUL_US | 35 | 14 |  |  | 3 | 11 | 23 | 12 | 1 |  |  | 71 (Data 71) |
| DIA_US | 63 | 5 | 2 |  | 5 | 2 | 12 | 2 | 5 |  | 1 | 57 (Data 56, Projection 1) |
| IUL_US | 42 | 15 |  |  | 4 | 6 | 16 |  | 1 |  |  | 63 (Data 63) |
| FIA_US | 45 | 11 | 1 |  | 3 | 8 | 18 |  |  |  |  | 75 (Data 75) |
| VA_US | 55 | 11 | 4 |  | 6 | 12 | 25 | 7 | 2 |  | 2 | 76 (Data 76) |
| RILA_US | 54 | 4 | 5 | 5 | 5 | 2 | 11 |  | 12 |  | 4 | 51 (Data 51) |
| MYGA_US | 50 | 5 | 2 | 2 | 4 | 5 | 19 |  |  |  |  | 52 (Data 52) |
| **all** | **694** | **120** | **16** | **7** | **47** | **61** | **236** | **44** | **69** | **0** | **22** | **886** |

- **Zero in all 19: E** (enums). The higher-level texts use the released integer codes, not `IntEnum` labels.
- **P4** has sites in two builds (MYGA, RILA) and **P3** in six.
- **G**'s 69 sites are mostly check cells and `claims`.
- The reads left on pandas are all in `Data` (load time), except one reporting cell of DIA, `premium_schedule`,
  which is not read per step.

Model-side buckets onto compiler blocks:

| bucket | compiler block |
|---|---|
| 1 row attribute read | P1 (and P7 for the `model_points` frame) |
| 2 text decode from the row | P1: a comparison of a row field; E is not used |
| 3 keyed table read | P2 |
| 4 membership | P5 |
| 5 step lookup | P4 |
| 6 sub-table / prefix view | P3, P6 |
| 7 vectors | V |
| 8 generators and reductions | G |
| 9 tuple / multi-value | none: no site; the tuple-valued cells rule was sized, not built (CASE-ALL) |
| B, C, E | none |

## 5. Below 1: PA_UK and Term_US

Self cost per cell from the `sech.py ir` callgrind dumps already taken (released on the reference compiler
`eb7fcc4`, higher-level on the proposed `e23959e`), per projection; `sech/harness/cellcost.py`. Self cost, not
inclusive: inclusive cost double counts in recursive cells and in the interpreter's tail calls.

**PA_UK, 0.690: 2,371,193 against 1,635,725 instructions per projection, a gap of 735,468.**

Most of the gap is the compiler, not the text.
- **The boxed power, about 437,000 (59%).** `improve_factor` and `inflation_factor` raise `base ** k`. Their text
  is the same in both, apart from `point_id`.
  - The reference compiler casts both operands to Python objects (`_mx_cy.cast(object, base) ** _mx_cy.cast(object,
    k)`, kept to raise Python's `OverflowError`). In the released profile that is `PyNumber_Power` at 150.8M
    instructions inclusive, about 437,000 per projection, with the interpreter's self cost at 541,216 per
    projection against 21,943.
  - The proposed compiler emits a C power for the same line.
- **The remainder, about 300,000**, includes:
  - `pols_if_at` (45,278) and `pols_if` (42,272): their own functions in the released build. In the higher-level
    build they are folded into their callers: `claims` +40,122, `expenses` +28,964 and `vp_balance` +7,636 there.
  - libc (+69,374, of which memset 14,000).
  - The self cost of the two power cells (+69,194).
  - `lives_if` (+24,543): the released year-step `lives_if_py` chain (bucket B, year-step).

**Term_US, 0.946: 999,169 against 945,483 instructions per projection, a gap of 53,686.**

Most of the gap is the text.
- **Extent reads, 32,322 (60%).** The released `mort_rate_base` checks the attained age against
  `data.mort_age_first()` and `data.mort_age_last()` on every step: two `Data` cell calls at 16,161 per projection
  each. The higher-level text tests `a not in table.index` (bucket 4), which the compiler lowers to a C membership
  test (P5).
- **The premium read**, `premium_pp_ann_py` (+3,258) and `premium_pp` (+2,624). The released text compares the
  policy year with `data.premium_first_year()[s]` and `premium_last_year()[s]` and reads a padded array. The
  higher-level text reads a keyed table with a membership test (buckets 3 and 4).
- **The interpreter's self cost**, +5,716.
- **`mort_rate_base` and `mort_rate`'s own code**, +3,624 together.

## 6. Overrides

349 overrides in 19 files (`sech/harness/blocks_overrides/`). "Rule's class" is what the rules gave the
item before the override.

| model | item | bucket | rule's class | note |
|---|---|---|---|---|
| Term_US | Data.`shock_lapse_table` | E | C | empty-table refusal moved in from shock_lapse_buckets; one move with it |
| Term_US | Data.`premium_schedules` | 3 | unclassed | schedule count and checks of the padded premium array; checks moved into premium_rates_by_number, one move |
| Term_US | Data.`premium_first_year` | 4 | 3 | first year per premium schedule; premium_pp_ann_py now tests key membership |
| Term_US | Data.`premium_last_year` | 4 | 3 | last year per premium schedule; premium_pp_ann_py now tests key membership |
| Term_US | Data.`shock_lapse_buckets` | E | unclassed | bucket count of the shock lapse table; its refusal moved into shock_lapse_table, shock_lapse_rate iterates the table rows |
| Term_US | Data.`shock_lapse_jump_lo` | E | unclassed | column vector of the shock lapse table; shock_lapse_rate iterates the table rows |
| Term_US | Data.`shock_lapse_jump_hi` | E | unclassed | column vector of the shock lapse table; shock_lapse_rate iterates the table rows |
| Term_US | Data.`shock_lapse_bucket_rate` | E | unclassed | column vector of the shock lapse table; shock_lapse_rate iterates the table rows |
| Term_US | Projection.`band` | 1 | unclassed | band computed from the row's sum_assured as SE does, in place of Data.band()[idx] |
| Term_US | Projection.`policy_term` | 2 | unclassed | decoded from the row's plan text, int(plan()[1:]), in place of Data.policy_term()[idx] |
| Term_US | Projection.`modal_factor` | 2 | B | compares the row's premium_mode text in place of the prem_cycle code; adds SE's invalid-mode refusal (C) |
| Term_US | Projection.`prem_cycle` | 2 | unclassed | decoded from the row's premium_mode text in place of Data.prem_cycle()[idx] |
| Term_US | Projection.`shock_lapse_rate` | E | unclassed | iterates the shock lapse table rows as SE does, in place of its column vectors and bucket count |
| ULB_UK | Data.`wd_pattern_code` | 2 | 1 | integer code vector decoded from the wd_pattern text; wd_rate now compares the row's text |
| ULB_UK | Data.`gmdb_flag` | 1 | 2 | a boolean column the released text parses through its text; the higher text reads the boolean from the row, as its Projection reader does |
| ULB_UK | Projection.`wd_pattern_code` | 2 | unclassed | accessor of the decoded code vector; wd_rate now compares the row's text |
| ULB_UK | Projection.`proj_len` | B | unclassed | min operands bound to names in released, passed straight as SE does; point_id (1) |
| ULB_UK | Projection.`surr_rate` | 1 | B | point_id() read as the point_id Reference only |
| ULB_UK | Projection.`wd_cum_pp` | B | unclassed | year-warming branch to wd_cum_pp_py dropped, SE's one-line prior; one move with wd_cum_pp_py |
| ULB_UK | Projection.`allowance_cum_pp` | 1 | B | point_id() read as the point_id Reference only |
| ULB_UK | Projection.`claims` | 8 | B | hand-written add replaced by sum() over a generator |
| ULB_UK | Projection.`NONE` | 2 | unclassed | wd_pattern code constant; wd_rate now compares the row's text |
| ULB_UK | Projection.`ALLOWANCE_5PCT` | 2 | unclassed | wd_pattern code constant; wd_rate now compares the row's text |
| ULB_UK | Projection.`CUSTOM` | 2 | unclassed | wd_pattern code constant; wd_rate now compares the row's text |
| CI_UK | Data.`children_cover` | 1 | 2 | a boolean column the released text parses through its text; the higher text reads the boolean from the row, as its Projection reader does |
| CI_UK | Data.`indexation` | 1 | 2 | a boolean column the released text parses through its text; the higher text reads the boolean from the row, as its Projection reader does |
| CI_UK | Data.`ci_rates_by_number` | 3 | unclassed | CI rate table re-keyed by (rate_group, age), read by pivot_interp |
| CI_UK | Data.`pivot_interp` | 3 | unclassed | log-linear pivot interpolation moved out of the padded i_ci_array and q_d_array builders |
| CI_UK | Projection.`is_accelerated` | 2 | unclassed | compares the row's contract_type text in place of Data.is_accelerated()[idx] |
| CI_UK | Projection.`is_joint` | 2 | unclassed | compares the row's life_basis text in place of Data.is_joint()[idx] |
| CI_UK | Projection.`is_reviewable` | 2 | unclassed | compares the row's premium_guarantee text in place of Data.is_reviewable()[idx] |
| CI_UK | Projection.`proj_len` | 1 | unclassed | point_id() read as the point_id Reference; is_reviewable() test written as the row's text comparison (2) |
| CI_UK | Projection.`claims` | 8 | B | hand Neumaier sum over four parts replaced by sum() over a generator |
| CI_UK | Projection.`check_claim_split_resid` | 1 | B | point_id() read as the point_id Reference only |
| WholeLife_US | Data.`dividend_option_code` | 2 | 1 | code vector decoded from the dividend_option text; Projection compares the row's text |
| WholeLife_US | Data.`has_premium_rate` | 4 | 3 | 0/1 presence vector; premium_rate tests key in table.index |
| WholeLife_US | Data.`has_np_guar` | 4 | 3 | 0/1 presence vector; np_guar tests key in table.index |
| WholeLife_US | Projection.`is_par` | 2 | unclassed | compares product() text with WL_PAR in place of the decoded vector |
| WholeLife_US | Projection.`premium_period_code` | 2 | unclassed | code accessor; callers compare premium_period() text |
| WholeLife_US | Projection.`dividend_option_code` | 2 | unclassed | code accessor; callers use the is_div_* text decodes |
| WholeLife_US | Projection.`annual_premium` | 1 | unclassed | accessor at [idx]; premium_pp_ann reads the row's column inline, one move with it |
| WholeLife_US | Projection.`pua_rider_premium` | 1 | unclassed | accessor at [idx]; rider_premium_pp_ann and mec_flag read the row's column inline, one move with them |
| WholeLife_US | Projection.`is_blended` | 2 | B | dividend_option() text compare in place of the code; line joined (B) |
| WholeLife_US | Projection.`policy_term` | 2 | B | premium_period() text compares in place of codes; adds an invalid-period refusal (C) |
| WholeLife_US | Projection.`mec_flag` | 2 | B | premium_period() text compare in place of the code; pua_rider_premium read from the row (1) |
| WholeLife_US | Projection.`modal_factor` | 2 | B | premium_mode() text compares in place of prem_cycle codes; adds an invalid-mode refusal (C) |
| WholeLife_US | Projection.`prem_cycle` | 2 | unclassed | decodes premium_mode text in place of the Data code vector |
| WholeLife_US | Projection.`premium_pp_ann` | 1 | B | reads annual_premium from the row inline; the removed accessor's move |
| WholeLife_US | Projection.`premium_net_pp_ann` | 2 | unclassed | is_reduce_prem() in place of the dividend option code compare |
| WholeLife_US | Projection.`rider_premium_pp_ann` | 1 | B | reads pua_rider_premium from the row inline; the removed accessor's move |
| WholeLife_US | Projection.`nsp_mth` | B | B | lo, hi = ... in one line as SE writes it, in place of two assignments |
| WholeLife_US | Projection.`div_to_pua` | 2 | unclassed | is_div_pua()/is_reduce_prem() in place of the dividend option code compares |
| WholeLife_US | Projection.`div_cash` | 2 | unclassed | is_div_cash() in place of the dividend option code compare |
| WholeLife_US | Projection.`div_accum` | 2 | unclassed | is_div_accum() in place of the dividend option code compare |
| WholeLife_US | Projection.`pua_face_rider` | B | B | lo, hi = ... in one line as SE writes it, in place of two assignments |
| WholeLife_US | Projection.`pua_face_offset` | 2 | unclassed | is_reduce_prem() in place of the dividend option code compare |
| WholeLife_US | Projection.`claims` | B | 8 | one claims(t, kind) cell as SE writes it, the split claim cells inlined as kinds; ALL is a sum over the kinds (8) |
| WholeLife_US | Projection.`claims_death` | B | B | a released helper cell SE does not have, inlined as a kind of claims(t, kind), one move with claims |
| WholeLife_US | Projection.`claims_lapse` | B | B | a released helper cell SE does not have, inlined as a kind of claims(t, kind), one move with claims |
| WholeLife_US | Projection.`claims_maturity` | B | B | a released helper cell SE does not have, inlined as a kind of claims(t, kind), one move with claims |
| WholeLife_US | Projection.`liability_cf` | B | unclassed | calls claims(t, kind) as SE writes it, in place of the split claim cells |
| WholeLife_US | Projection.`result_cf` | B | B | calls claims(t, kind) as SE writes it, in place of the split claim cells |
| WholeLife_US | Projection.`TO_100` | 2 | unclassed | integer code constant removed; premium_period text compared |
| WholeLife_US | Projection.`PAY_10` | 2 | unclassed | integer code constant removed; premium_period text compared |
| WholeLife_US | Projection.`PAY_20` | 2 | unclassed | integer code constant removed; premium_period text compared |
| WholeLife_US | Projection.`TO_65` | 2 | unclassed | integer code constant removed; premium_period text compared |
| WholeLife_US | Projection.`PUA` | 2 | unclassed | integer code constant removed; dividend_option text compared |
| WholeLife_US | Projection.`CASH` | 2 | unclassed | integer code constant removed; dividend_option text compared |
| WholeLife_US | Projection.`ACCUM` | 2 | unclassed | integer code constant removed; dividend_option text compared |
| WholeLife_US | Projection.`REDUCE_PREM` | 2 | unclassed | integer code constant removed; dividend_option text compared |
| WholeLife_US | Projection.`NONE` | 2 | unclassed | integer code constant removed; dividend_option text compared |
| WholeLife_US | Projection.`ALL` | B | unclassed | the ALL kind of SE's claims(t, kind), with the split claim cells inlined |
| Term_UK | Data.`model_point_table` | B | unclassed | refusal message lines rewrapped as SE wraps them; no code change |
| Term_UK | Data.`wop_pipeline_count` | 1 | B | returns the Series keyed by point_id in place of a numpy vector read at [idx] |
| Term_UK | Data.`wop_pipeline_last` | 1 | B | returns the Series keyed by point_id in place of a numpy vector read at [idx] |
| Term_UK | Data.`indexation` | 1 | 2 | a boolean column the released text parses through its text; the higher text reads the boolean from the row, as its Projection reader does |
| Term_UK | Data.`wop` | 1 | 2 | a boolean column the released text parses through its text; the higher text reads the boolean from the row, as its Projection reader does |
| Term_UK | Projection.`wop_deferred_init` | 4 | 3 | lag range guard dropped for the KeyError of .loc; keyed read (3) |
| Term_UK | Projection.`proj_len` | B | 4 | refusal messages rewrapped as SE wraps them; also point_id keying (1) |
| Term_UK | Projection.`check_fib_ledger_resid` | 8 | B | hand-compensated summation loop replaced by sum over a generator |
| SPIA_US | Data.`point_id` | E | unclassed | refusal messages re-wrapped only; no code change and SE has no such cell |
| SPIA_US | Data.`mort_sexes` | 3 | unclassed | removed; its table validation moved into mort_rates, which builds the keyed table, one move (refusals, C) |
| SPIA_US | Data.`improvement_sexes` | 3 | unclassed | removed; its table validation moved into improvement_rates, which builds the keyed table, one move (refusals, C) |
| SPIA_US | Data.`mort_rates` | 3 | unclassed | keyed mortality table by (age, sex) behind mort_rates_by_number; validation moved in from mort_sexes (C) |
| SPIA_US | Data.`improvement_rates` | 3 | unclassed | keyed improvement table by (age, sex) behind improvement_rates_by_number; validation moved in from improvement_sexes (C) |
| SPIA_US | Data.`np` | 1 | unclassed | numpy Module reference dropped; its users were the removed per-policy vectors (1) and padded arrays (3) |
| SPIA_US | Projection.`horizon_mths` | 8 | B | min over a list of the lives' ages replaces the hand-written compare |
| SPIA_US | Projection.`surr_charge_rate` | 3 | 9 | keyed .loc read of the scale replaces the padded array; first/last cells inlined (4) by tuple unpacking (9) |
| WOL_UK | Data.`lapse_last_year` | 3 | unclassed | per-cell last-year array becomes a table keyed by cell, read by .loc; the Projection lapse_last_year read moved into lapse_rate_base, one move |
| WOL_UK | Projection.`cover_pp` | 1 | B | point_id() read as point_id in the refusal message only |
| WOL_UK | Projection.`premium_pp` | 1 | B | point_id() read as point_id in the refusal message only |
| WOL_UK | Projection.`lapse_rate_base` | 3 | 3 | keyed .loc reads of the lapse table and of the last year; the latter moved in from the removed lapse_last_year |
| WOL_UK | Projection.`lapse_last_year` | 3 | unclassed | removed; its read of Data.lapse_last_year moved into lapse_rate_base as a .loc read, one move with it |
| WOL_UK | Projection.`benefit_pp` | 1 | B | point_id() read as point_id in the refusal message only |
| WOL_UK | Projection.`premiums` | 1 | B | point_id() read as point_id in the refusal message only |
| WOL_UK | Projection.`claims` | 8 | B | sum over the kinds replaces the hand-written add; also point_id() read as point_id (1) |
| WOL_UK | Projection.`expenses` | 1 | B | point_id() read as point_id in the refusal message only |
| WOL_UK | Projection.`commissions` | 1 | B | point_id() read as point_id in the refusal message only |
| WOL_UK | Projection.`net_cf` | 1 | B | point_id() read as point_id in the refusal message only |
| WOL_UK | Projection.`check_pols_roll_fwd` | 8 | B | all() over a generator replaces the hand loop with early return |
| UL_US | Data.`coi_schedules` | 3 | unclassed | schedule count sizing the padded coi_rate_array removed; its coi_rates refusals (C) moved into coi_rate_last_years, one move |
| UL_US | Data.`coi_schedule` | 3 | unclassed | checks the table through coi_rate_last_years in place of the removed coi_schedules, one move with it |
| UL_US | Data.`coi_rate_last_years` | 3 | B | per-policy last-year vector becomes a table keyed by sex, class and age; the coi_rates refusals (C) moved in from the removed coi_schedules |
| UL_US | Data.`has_surr_charge` | 1 | 2 | a boolean column the released text parses through its text; the higher text reads the boolean from the row, as its Projection reader does |
| UL_US | Data.`class_factor` | 1 | unclassed | per-policy factor vector removed; its rate_class refusal moved into class_number, one move; the factor is now read by .loc (3) |
| UL_US | Data.`surr_charge_rate_max` | 1 | 4 | per-policy charge vector removed; its schedule refusals moved into surr_charge_number, one move; the charge is now read by .loc (3) |
| UL_US | Data.`surr_charge_runoff_years` | 1 | 4 | per-policy run-off vector removed; its schedule refusals moved into surr_charge_number, one move; the years are now read by .loc (3) |
| UL_US | Data.`has_surr_charge_schedule` | 4 | 1 | per-policy 0/1 membership vector replaced by surr_charge_number() in the table's index |
| UL_US | Data.`class_number` | 1 | unclassed | numbers each policy's rate_class for its row; the refusal moved in from the removed class_factor |
| UL_US | Data.`surr_charge_number` | 1 | unclassed | numbers each policy's schedule for its row; the schedule refusals moved in from surr_charge_rate_max and surr_charge_runoff_years |
| UL_US | Projection.`is_db_option_a` | 2 | unclassed | compares the row's db_option text in place of a decoded Data vector |
| UL_US | Projection.`is_db_option_b` | 2 | unclassed | compares the row's db_option text in place of a decoded Data vector |
| UL_US | Projection.`is_gpt` | 2 | unclassed | compares the row's qual_test text in place of a decoded Data vector |
| UL_US | Projection.`is_level_premium` | 2 | unclassed | compares the row's premium_type text in place of a decoded Data vector |
| UL_US | Projection.`is_single_premium` | 2 | unclassed | compares the row's premium_type text in place of a decoded Data vector |
| UL_US | Projection.`is_target_premium` | 2 | unclassed | compares the row's premium_type text in place of a decoded Data vector |
| UL_US | Projection.`prem_persistency_py` | 4 | 3 | the y < 1 range guard and refusal dropped for the table's KeyError; padded array read becomes .loc (3) |
| UL_US | Projection.`coi_rate_guar_py` | 4 | 3 | the y < 1 range guard and refusal dropped for the table's KeyError; padded array read becomes .loc (3) |
| UL_US | Projection.`coi_rate_last_year` | 4 | 3 | the no-scale guard and refusal dropped for the table's KeyError; per-policy vector read becomes .loc (3) |
| UL_US | Projection.`lapse_rate_base_py` | 4 | 3 | the y < 1 range guard and refusal dropped for the table's KeyError; padded array read becomes .loc (3) |
| UL_US | Projection.`claims` | B | 8 | claims_death and claims_lapse inlined as kinds of one claims(t, kind) as SE writes it; ALL is sum over the kinds (8) |
| UL_US | Projection.`net_cf` | B | unclassed | calls claims(t, ALL) as SE writes it, with claims_death and claims_lapse inlined into claims |
| UL_US | Projection.`ALL` | B | unclassed | the ALL kind constant SE's claims(t, kind) uses, with claims_death and claims_lapse inlined |
| IP_UK | Data.`escalation_rpi` | 2 | 1 | 0/1 vector decoded from the escalation text; Projection compares the row's escalation to "RPI" |
| IP_UK | Data.`recovery_code` | 2 | 1 | code vector decoded from the recovery_basis text; Projection compares the row's recovery_basis to "exit" |
| IP_UK | Data.`future_horizon_mth` | B | unclassed | the Reference as SE writes it, 120, not 120.0 |
| IP_UK | Projection.`occ_class` | 1 | 1 | row read; the refusal of an unknown class (C) moved in from the removed Data.inception_schedule lookup |
| IP_UK | Projection.`deferred_weeks` | 1 | 1 | row read; the refusal of an unknown deferral (C) moved in from the removed Data.inception_schedule lookup |
| IP_UK | Projection.`inception_schedule` | 6 | unclassed | per-policy index into the padded inception array removed; inception_rate keys the sub-table by sex, class and weeks |
| IP_UK | Projection.`is_escalating` | 2 | unclassed | decoded-vector read removed; esc_rate and esc_lapse_factor compare the row's escalation text |
| IP_UK | Projection.`recovery_code` | 2 | unclassed | decoded-code read removed; callers compare the row's recovery_basis text |
| IP_UK | Projection.`claim_dur_live` | 7 | B | per-t loop bound over hand-split cohort cells, gone with the list-valued sick_cohorts |
| IP_UK | Projection.`esc_rate` | 2 | B | compares the row's escalation text in place of is_escalating |
| IP_UK | Projection.`esc_lapse_factor` | 2 | B | compares the row's escalation text in place of is_escalating |
| IP_UK | Projection.`pols_sick_dur` | 7 | B | reads one entry of the list-valued sick_cohorts in place of its own per-z recursion |
| IP_UK | Projection.`pols_sick` | 8 | B | sum over sick_cohorts in place of a hand compensated-sum loop; list cell (7) named |
| IP_UK | Projection.`pols_sick_surv` | 8 | B | sum over a generator in place of a hand compensated-sum loop; reads list cells (7) |
| IP_UK | Projection.`pols_recovery` | 8 | B | sum over a generator in place of a hand compensated-sum loop; reads list cells (7) |
| IP_UK | Projection.`pols_death_sick` | 8 | B | sum over a generator in place of a hand compensated-sum loop; reads list cells (7), unpacks a tuple (9) |
| IP_UK | Projection.`pols_exit` | 2 | B | compares the row's recovery_basis text in place of recovery_code() == EXIT |
| IP_UK | Projection.`pols_active` | 2 | B | compares the row's recovery_basis text in place of recovery_code() == EXIT |
| IP_UK | Projection.`pols_maturity` | 2 | B | compares the row's recovery_basis text in place of recovery_code() == EXIT |
| IP_UK | Projection.`claims` | 8 | B | sum over a tuple of kinds in place of hand-written adds; kind in a tuple (B) |
| IP_UK | Projection.`pv_benefits` | 8 | B | sum over a generator in place of a hand compensated-sum loop |
| IP_UK | Projection.`check_pols_roll_fwd` | 8 | B | all() over a generator in place of a hand loop, as SE writes it (B) |
| IP_UK | Projection.`check_states` | 8 | B | all() over a generator in place of a hand loop, as SE writes it (B) |
| IP_UK | Projection.`claim_rate_vectors` | 7 | unclassed | list-valued rates by claim duration in place of per-z scalar reads; returned as a tuple of three (9) |
| IP_UK | Projection.`RETURN_TO_H` | 2 | unclassed | integer code constant removed; the row's recovery_basis text is compared |
| IP_UK | Projection.`EXIT` | 2 | unclassed | integer code constant removed; the row's recovery_basis text is compared |
| IP_UK | Projection.`issue_age_min` | B | unclassed | the Reference as SE writes it, an int, not a float |
| IP_UK | Projection.`issue_age_max` | B | unclassed | the Reference as SE writes it, an int, not a float |
| IP_UK | Projection.`expiry_age_min` | B | unclassed | the Reference as SE writes it, an int, not a float |
| IP_UK | Projection.`expiry_age_max` | B | unclassed | the Reference as SE writes it, an int, not a float |
| PA_UK | Data.`model_point_table` | 1 | unclassed | reads the flag codes by column name for the row's columns, not a [row, i] array in loops |
| PA_UK | Data.`mort_sexes` | 3 | unclassed | sex count sizing the per-sex padded arrays removed; its table refusals (C) moved into mort_age_first, one move with it |
| PA_UK | Data.`mort_age_first` | 3 | C | per-sex padded first-age array becomes the table's one first age; the table refusals (C) moved in from the removed mort_sexes, one move with it |
| PA_UK | Data.`mort_age_last` | 3 | B | per-sex padded last-age array becomes the table's one last age, as SE writes it (B) |
| PA_UK | Data.`flag_codes` | 1 | unclassed | the 0/1/-1 flag codes as a frame keyed by column, carried to the row as *_code columns, not a 3 x n array |
| PA_UK | Data.`overlap` | 1 | 3 | per-policy overlap vector; Projection now reads the row's overlap_code column |
| PA_UK | Data.`proportion` | 1 | 3 | per-policy proportion vector; Projection now reads the row's proportion_code column |
| PA_UK | Data.`np` | 1 | unclassed | numpy Reference dropped with the per-policy vectors and padded arrays it built |
| PA_UK | Projection.`horizon_mths` | 8 | B | min() over the lives' ages in place of a hand-written compare, as SE writes it (B) |
| PA_UK | Projection.`proj_len` | 3 | 4 | per-sex padded mort_age_last read at mort_schedule replaced by the table's one last age; alive named as a form change |
| PA_UK | Projection.`claims` | B | B | a two-line product joined onto one line as SE writes it; also sum over a tuple of the two parts (8) |
| ULSG_US | Data.`coi_schedules` | 3 | unclassed | schedule count sizing the padded coi arrays removed; its coi_rates refusals (C) moved into coi_rate_last_ages, one move |
| ULSG_US | Data.`coi_schedule` | 3 | unclassed | checks the table through coi_rate_last_ages in place of the removed coi_schedules, one move with it |
| ULSG_US | Data.`coi_rate_last_ages` | 3 | C | padded per-schedule last-age array becomes a Series keyed by sex and class; the coi_rates refusals (C) moved in from the removed coi_schedules |
| ULSG_US | Data.`rop_last_anniv` | 4 | unclassed | extent of the padded rop arrays removed; is_rop_anniv tests y in the table's index |
| ULSG_US | Data.`rop_anniv_flags` | 4 | 3 | padded 0/1 anniversary flag array replaced by y in rop_table().index |
| ULSG_US | Data.`has_surr_charge` | 1 | 2 | a boolean column the released text parses through its text; the higher text reads the boolean from the row, as its Projection reader does |
| ULSG_US | Data.`rop_elected` | 1 | 2 | a boolean column the released text parses through its text; the higher text reads the boolean from the row, as its Projection reader does |
| ULSG_US | Data.`class_factor` | 1 | unclassed | per-policy factor vector removed; its rate_class refusal moved into model_points, one move; the factor is now read by .loc (3) |
| ULSG_US | Data.`surr_charge_rate_max` | 1 | 4 | per-policy charge vector removed; its schedule refusal moved into model_points, one move; the charge is now read by .loc (3) |
| ULSG_US | Data.`surr_charge_runoff_years` | 1 | 4 | per-policy run-off vector removed; its schedule refusal moved into model_points, one move; the years are now read by .loc (3) |
| ULSG_US | Data.`has_surr_charge_schedule` | 4 | 1 | per-policy 0/1 membership vector replaced by the row's surr_charge_id in the table's index |
| ULSG_US | Projection.`surr_charge_rate_max` | 3 | 1 | the schedule table read by .loc at the row's surr_charge_id, with membership (4), in place of a per-policy vector |
| ULSG_US | Projection.`surr_charge_runoff_years` | 3 | 1 | the schedule table read by .loc at the row's surr_charge_id, with membership (4), in place of a per-policy vector |
| ULSG_US | Projection.`class_factor` | 3 | 1 | the factor table read by .loc at the row's rate_class in place of a per-policy vector |
| ULSG_US | Projection.`claims` | 8 | 8 | sum over the kinds in place of a hand compensated-sum chain; claims_death, claims_lapse and claims_refund inlined as kinds (B) |
| ULSG_US | Projection.`claims_death` | 8 | B | inlined as a kind of claims(t, kind) (B), one move with claims |
| ULSG_US | Projection.`claims_lapse` | 8 | B | inlined as a kind of claims(t, kind) (B), one move with claims |
| ULSG_US | Projection.`claims_refund` | 8 | B | inlined as a kind of claims(t, kind) (B), one move with claims |
| ULSG_US | Projection.`net_cf` | B | unclassed | calls claims(t, ALL) as SE writes it, with the claims_* helpers inlined into claims |
| ULSG_US | Projection.`ALL` | B | unclassed | the ALL kind constant SE's claims(t, kind) uses, with the claims_* helpers inlined |
| WP_UK | Data.`lapse_last_year` | 3 | unclassed | per-chassis last lapse year as a frame keyed by chassis, read by .loc, not a 2-slot array; Projection.lapse_last_year folded into surr_rate_base, one move |
| WP_UK | Data.`guarantee_flags` | 7 | 1 | padded policy x year flag array replaced by the list-valued Projection.guarantee_years read from the row |
| WP_UK | Projection.`is_unitised` | 2 | B | compares the row's chassis text in place of the chassis code against the UWP_BOND constant |
| WP_UK | Projection.`is_guarantee_year` | 8 | 4 | flag lookup with its year-range guard removed; the test moved into guarantee_imminent as any() over guarantee_years, one move |
| WP_UK | Projection.`guar_charge_cum_pp` | B | unclassed | year-step call to the removed guar_charge_cum_pp_py dropped, if/else to a conditional as SE writes it |
| WP_UK | Projection.`guar_charge_cum_refusal` | B | unclassed | year-step call to the removed guar_charge_cum_pp_py dropped, if/else to a conditional as SE writes it |
| WP_UK | Projection.`lapse_last_year` | 3 | unclassed | the 2-slot array read removed; surr_rate_base reads data.lapse_last_year by .loc, one move with Data.lapse_last_year |
| WP_UK | Projection.`guarantee_imminent` | 8 | B | any() over guarantee_years in place of the is_guarantee_year flag test, moved in from the removed is_guarantee_year |
| WP_UK | Projection.`smoothing_account` | B | unclassed | year-step call to the removed smoothing_account_py dropped, if/else to a conditional as SE writes it |
| WP_UK | Projection.`smoothing_account_refusal` | B | unclassed | year-step call to the removed smoothing_account_py dropped, if/else to a conditional as SE writes it |
| WP_UK | Projection.`check_pols_roll_fwd` | 8 | B | all() over a generator in place of a hand loop, as SE writes it (B) |
| WP_UK | Projection.`check_asset_share_roll_fwd` | 8 | B | all() over a generator in place of a hand loop, as SE writes it (B) |
| WP_UK | Projection.`check_fb_mvr_exclusive` | 8 | B | all() over a generator in place of a hand loop, as SE writes it (B) |
| WP_UK | Projection.`check_mvr_bound` | 8 | B | all() over a generator in place of a hand loop, as SE writes it (B) |
| WP_UK | Projection.`check_fund_nonneg` | 8 | B | all() over a generator in place of a hand loop, as SE writes it (B) |
| WP_UK | Projection.`guarantee_years` | 7 | 1 | list-valued cell, the row's guarantee years as a tuple, in place of the padded Data.guarantee_flags |
| VUL_US | Data.`model_point_table` | 4 | B | loops over subaccounts().index in place of range(subaccount_count()) |
| VUL_US | Data.`subaccount_count` | 4 | 4 | count cell of the lineup; its validation moved into subaccounts, one move with it |
| VUL_US | Data.`subaccounts` | 4 | B | takes subaccount_count's validation and returns the lineup keyed by subaccount_id (3) in place of a count plus id vector |
| VUL_US | Data.`fund_expense_ann` | 3 | unclassed | fund expense vector; now read by subaccounts_by_number().loc[i, col] |
| VUL_US | Data.`scenario_count` | 4 | 4 | count cell of the scenarios; its validation moved into scenario_last_mths, one move with it |
| VUL_US | Data.`scenario_last_mths` | 4 | C | takes scenario_count's validation; returns a keyed Series (3) in place of the padded array |
| VUL_US | Data.`scenario_first_mths` | 3 | 4 | padded first-month array replaced by scenario_first_mths_by_number, read .loc |
| VUL_US | Data.`coi_schedules` | 4 | unclassed | count cell of the COI schedules; its validation moved into coi_rate_last_years, one move with it |
| VUL_US | Data.`coi_schedule` | 4 | unclassed | asks coi_rate_last_years in place of the removed coi_schedules count; part of that move |
| VUL_US | Data.`coi_rate_last_years` | 4 | B | takes coi_schedules' validation; returns the keyed Series of last years (3) in place of a padded array |
| VUL_US | Data.`alloc` | 1 | 3 | per-policy allocation matrix; Projection reads the alloc_<id> column of the row |
| VUL_US | Data.`sa_pp_init` | 1 | 3 | per-policy subaccount value matrix; Projection reads the sa_pp_init_<id> column of the row |
| VUL_US | Data.`has_surr_charge` | 1 | 2 | a boolean column the released text parses through its text; the higher text reads the boolean from the row, as its Projection reader does |
| VUL_US | Data.`class_factor` | 1 | unclassed | per-policy factor vector; its rate_class refusal moved into class_number, one move with it; factor read by .loc (3) |
| VUL_US | Data.`surr_charge_rate_max` | 1 | 4 | per-policy vector; its refusals moved into surr_charge_number, one move with it; value read by .loc (3) |
| VUL_US | Data.`surr_charge_runoff_years` | 1 | 4 | per-policy vector; its refusals moved into surr_charge_number, one move with it; value read by .loc (3) |
| VUL_US | Data.`has_surr_charge_schedule` | 4 | 1 | 0/1 vector of schedule presence; replaced by surr_charge_number() in tbl.index |
| VUL_US | Data.`scenario_index` | 1 | 3 | per-policy scenario number; renamed scenario_number and carried as a row column |
| VUL_US | Data.`scenario_number` | 1 | unclassed | numbers each policy's scenario for its row; scenario_index's move |
| VUL_US | Data.`class_number` | 1 | unclassed | numbers each policy's rate_class for its row; takes class_factor's refusal |
| VUL_US | Data.`surr_charge_number` | 1 | unclassed | numbers each policy's surrender schedule for its row; takes the refusals of the two removed vectors |
| VUL_US | Projection.`alloc` | 4 | unclassed | range guard on i dropped for the KeyError of subaccount_id(i); read is now a row column (1) |
| VUL_US | Projection.`fund_expense_ann` | 4 | 3 | range guard on i dropped for the KeyError of .loc; keyed read (3) |
| VUL_US | Projection.`sa_pp_init` | 4 | unclassed | range guard on i dropped for the KeyError of subaccount_id(i); read is now a row column (1) |
| VUL_US | Projection.`av_pp_init` | 4 | unclassed | loops over subaccount_numbers() in place of range(subaccount_count()) |
| VUL_US | Projection.`scenario_index` | 1 | unclassed | accessor at [idx]; scenario_number reads the row's column instead |
| VUL_US | Projection.`proj_len` | 4 | unclassed | len(subaccount_numbers()) in place of subaccount_count(); also point_id keying (1) |
| VUL_US | Projection.`scenario_last_mth` | 4 | 3 | range guard on i dropped for the KeyError of .loc; keyed read (3) |
| VUL_US | Projection.`prem_persistency_py` | 4 | 3 | y < 1 guard dropped for the KeyError of .loc; keyed read (3) |
| VUL_US | Projection.`coi_rate_last_year` | 4 | 3 | no-scale guard dropped for the KeyError of .loc; keyed read (3) |
| VUL_US | Projection.`coi_rate_guar_at` | 4 | 3 | y < 1 guard dropped for the KeyError of .loc; keyed read (3) |
| VUL_US | Projection.`lapse_rate_base_py` | 4 | 3 | y < 1 guard dropped for the KeyError of .loc; keyed read (3) |
| VUL_US | Projection.`claims` | B | 8 | one claims(t, kind) cell as SE writes it, the split claim cells inlined as kinds; ALL is a sum over the kinds (8) |
| VUL_US | Projection.`claims_death` | B | B | a released helper cell SE does not have, inlined as a kind of claims(t, kind), one move with claims |
| VUL_US | Projection.`claims_lapse` | B | B | a released helper cell SE does not have, inlined as a kind of claims(t, kind), one move with claims |
| VUL_US | Projection.`net_cf` | B | unclassed | calls claims(t, kind) as SE writes it, in place of the split claim cells |
| VUL_US | Projection.`result_cf` | B | B | calls claims(t, kind) as SE writes it, in place of the split claim cells |
| VUL_US | Projection.`result_av` | 4 | unclassed | loops over subaccount_numbers() and subaccount_id(i) in place of the count and id vector; lines joined (B) |
| VUL_US | Projection.`result_net` | B | B | calls claims(t, kind) as SE writes it, in place of the split claim cells |
| VUL_US | Projection.`subaccount_numbers` | 4 | unclassed | the lineup's index in place of subaccount_count; subaccount_count's move |
| VUL_US | Projection.`ALL` | B | unclassed | the ALL kind of SE's claims(t, kind), with the split claim cells inlined |
| DIA_US | Data.`point_id` | E | unclassed | refusal message strings re-wrapped only; no change in logic |
| DIA_US | Data.`mort_sexes` | 4 | unclassed | count of sexes that sized the padded mortality array and numbered the schedules |
| DIA_US | Data.`improvement_sexes` | 4 | unclassed | count of sexes that sized the padded improvement array and numbered the schedules |
| DIA_US | Data.`payout_income_start_age` | 3 | 1 | column vector of the payout factor table, now a key of payout_factors_by_number |
| DIA_US | Data.`payout_sex` | 3 | 1 | column vector of the payout factor table, now a key of payout_factors_by_number |
| DIA_US | Data.`payout_form_code` | 3 | 1 | column vector of the payout factor table, now a key of payout_factors_by_number |
| DIA_US | Data.`payout_factor_value` | 3 | 1 | column vector of the payout factor table, now read by .loc on payout_factors_by_number |
| DIA_US | Data.`rop_issue_age` | 3 | 1 | column vector of the ROP factor table, now a key of rop_factors_by_number |
| DIA_US | Data.`rop_sex` | 3 | 1 | column vector of the ROP factor table, now a key of rop_factors_by_number |
| DIA_US | Data.`rop_deferral_years` | 3 | 4 | column vector of the ROP factor table, now a key of rop_factors_by_number |
| DIA_US | Data.`rop_factor_value` | 3 | 1 | column vector of the ROP factor table, now read by .loc on rop_factors_by_number |
| DIA_US | Data.`premium_last` | 6 | 4 | last premium month per policy; guarantee_mths_pricing now loops over the point's premiums_by_mth rows |
| DIA_US | Data.`payout_factors_by_number` | 3 | 1 | payout factor table keyed by (income_start_age, sex number, form number), read by .loc |
| DIA_US | Data.`rop_factors_by_number` | 3 | 1 | ROP factor table keyed by (issue_age, sex number, deferral_years), read by .loc |
| DIA_US | Data.`premiums_by_mth` | 3 | 3 | the premium schedule keyed by (point_id, premium_mth), read by .loc in premium_pm; guarantee_mths_pricing also loops over the point's rows (6) |
| DIA_US | Data.`np` | 1 | unclassed | numpy import, used only by the removed per-policy vectors (1) and padded arrays (3) |
| DIA_US | Projection.`premium_schedule` | 1 | B | point_id() read as the point_id Reference only |
| DIA_US | Projection.`premium_pm` | 3 | 3 | padded premium_array read replaced by .loc on premiums_by_mth; adds C emulation of negative array index and its IndexError |
| DIA_US | Projection.`annuity_factor_at` | E | unclassed | local variable horizon renamed last; no change in logic |
| DIA_US | Projection.`guarantee_mths_pricing` | 8 | 6 | hand Neumaier sum over premium_rows replaced by sum() over the sub-table; loop over sched.index (6); discount moved to disc_mths |
| DIA_US | Projection.`payout_factor` | 3 | 1 | scan over factor-table vectors replaced by .loc on payout_factors_by_number, with membership refusal |
| DIA_US | Projection.`rop_factor` | 3 | 1 | scan over factor-table vectors replaced by .loc on rop_factors_by_number; rop_deferral_yrs inlined as SE's int(round(deferral_yrs(k))) (B), one move |
| DIA_US | Projection.`rop_deferral_yrs` | 3 | B | hand half-even rounding helper, now int(round(deferral_yrs(k))) inline in rop_factor (B form); one move with rop_factor |
| DIA_US | Projection.`annuity_factor_def` | B | unclassed | operands bound to names in released, passed straight as SE does |
| DIA_US | Projection.`disc_mths` | 8 | 6 | discount factor moved out of guarantee_mths_pricing; one move with it |
| DIA_US | Projection.`PRE_ISSUE` | B | unclassed | phase code constant; phase now returns SE's strings, one move with phase |
| DIA_US | Projection.`DEFERRAL` | B | unclassed | phase code constant; phase now returns SE's strings, one move with phase |
| DIA_US | Projection.`PAYOUT` | B | unclassed | phase code constant; phase now returns SE's strings, one move with phase |
| DIA_US | Projection.`TERMINATED` | B | unclassed | phase code constant; phase now returns SE's strings, one move with phase |
| IUL_US | Data.`inforce_segments` | B | unclassed | assign keywords as SE writes them; one refusal message re-wrapped |
| IUL_US | Data.`inforce_segment_count` | 1 | B | per-policy count as a Series keyed by point_id, read at [point_id], in place of a positional array |
| IUL_US | Data.`inforce_segment_last` | 1 | B | per-policy last slot as a Series keyed by point_id, read at [point_id], in place of a positional array |
| IUL_US | Data.`coi_schedules` | 3 | unclassed | removed count cell; its coi table validation moved into coi_rate_last_years, one move (refusals, C) |
| IUL_US | Data.`coi_schedule` | 3 | unclassed | calls the validation at its new home coi_rate_last_years; follows that move |
| IUL_US | Data.`coi_rate_last_years` | 3 | B | returns the last-year table keyed by sex, class and entry age; validation moved in from coi_schedules (C) |
| IUL_US | Data.`has_surr_charge` | 1 | 2 | a boolean column the released text parses through its text; the higher text reads the boolean from the row, as its Projection reader does |
| IUL_US | Data.`class_factor` | 1 | unclassed | per-policy factor vector removed; its refusal moved into class_number, one move; the factor is read by .loc (3) |
| IUL_US | Data.`surr_charge_rate_max` | 1 | 4 | per-policy value vector removed; its refusals moved into surr_charge_number, one move; value read by .loc (3) |
| IUL_US | Data.`surr_charge_runoff_years` | 1 | 4 | per-policy value vector removed; its refusals moved into surr_charge_number, one move; value read by .loc (3) |
| IUL_US | Data.`has_surr_charge_schedule` | 4 | 1 | 0/1 has-schedule vector replaced by surr_charge_number() in index in the Projection readers |
| IUL_US | Data.`class_number` | 1 | unclassed | numbers each policy's rate_class for its row; refusal moved in from class_factor |
| IUL_US | Data.`surr_charge_number` | 1 | unclassed | numbers each policy's surrender schedule for its row; refusals moved in from surr_charge_rate_max and surr_charge_runoff_years |
| IUL_US | Projection.`seg_bal_pp_init` | 4 | 3 | slot range guard dropped for KeyError on the keyed read; .loc[(point_id, k)] replaces the padded array (3) |
| IUL_US | Projection.`seg_ded_cum_pp_init` | 4 | 3 | slot range guard dropped for KeyError on the keyed read; .loc[(point_id, k)] replaces the padded array (3) |
| IUL_US | Projection.`seg_wd_cum_pp_init` | 4 | 3 | slot range guard dropped for KeyError on the keyed read; .loc[(point_id, k)] replaces the padded array (3) |
| IUL_US | Projection.`seg_index_start_init` | 4 | 3 | slot range guard dropped for KeyError on the keyed read; .loc[(point_id, k)] replaces the padded array (3) |
| IUL_US | Projection.`seg_index_cap_init` | 4 | 3 | slot range guard dropped for KeyError on the keyed read; .loc[(point_id, k)] replaces the padded array (3) |
| IUL_US | Projection.`proj_len` | B | 4 | refusal messages wrapped as SE wraps them (+2); segment count and last read at [point_id] (1), 0 lines net |
| IUL_US | Projection.`coi_rate_guar_py` | 4 | 3 | y < 1 guard dropped for KeyError on the keyed read; .loc replaces the padded array (3) |
| IUL_US | Projection.`lapse_rate_base_py` | 4 | 3 | y < 1 guard dropped for KeyError on the keyed read; .loc replaces the padded array (3) |
| IUL_US | Projection.`claims` | B | 8 | one claims(t, kind) cell as SE writes it, claims_death and claims_lapse inlined; ALL is a sum over kinds (8) |
| IUL_US | Projection.`net_cf` | B | unclassed | calls claims(t, ALL), following the claims(t, kind) rewrite |
| IUL_US | Projection.`ALL` | B | unclassed | kind constant for the claims(t, kind) rewrite, where SE uses kind=None |
| FIA_US | Data.`joint_age` | 1 | 3 | per-policy vector with the blank-means-issue-age fill; the fill moved into Projection.joint_age as a row read, one move |
| FIA_US | Data.`mort_age_base` | 4 | 3 | bound cell of the padded mortality array; the base age is computed inline only in the refusal message |
| FIA_US | Data.`mort_age_held` | 4 | 3 | bound cell aliasing read_last_age; the range guard now reads Data.read_last_age |
| FIA_US | Data.`rollup_last_year` | 4 | 6 | bound cell; rollup_rate_py now guards on read_last_mth // 12 + 1 itself |
| FIA_US | Data.`payout_rate_held_age` | 4 | 3 | bound cell aliasing read_last_age; payout_rate_at now reads Data.read_last_age |
| FIA_US | Data.`wd_last_year` | 4 | 3 | bound cell; wd_scheduled_at now guards on read_last_mth // 12 and reads by key in index |
| FIA_US | Projection.`joint_age` | 1 | 1 | row read of joint_age with the blank fill moved in from the removed Data.joint_age vector |
| FIA_US | Projection.`proj_len` | B | 4 | refusal messages wrapped as SE wraps them (+2); the mort_age_lasts bound becomes key not in index (4), 0 lines |
| FIA_US | Projection.`index_level` | 6 | B | passes the column name to scenario_value's sub-table read in place of INDEX_LEVEL |
| FIA_US | Projection.`mva_ref_yield` | 6 | B | passes the column name to scenario_value's sub-table read in place of MVA_REF_YIELD |
| FIA_US | Projection.`net_cf` | B | unclassed | line breaks as in SE's text |
| FIA_US | Projection.`INDEX_LEVEL` | 6 | unclassed | integer selector removed; scenario_value reads the sub-table column by name, one move with it |
| FIA_US | Projection.`MVA_REF_YIELD` | 6 | unclassed | integer selector removed; scenario_value reads the sub-table column by name, one move with it |
| VA_US | Data.`gawa_pct_zero_by_point` | B | B | SE's text: loop moved to gawa_pct_zero_band; result now a Series keyed by point_id (1) |
| VA_US | Data.`fund_sub_count` | 6 | 4 | subaccount count per fund set; replaced by the fund set's sub-table index in sub_ids |
| VA_US | Data.`fund_sub_ids` | 6 | 3 | padded subaccount ids per fund set; sub_ids now lists the fund set's sub-table index |
| VA_US | Data.`fund_sub_id_last` | 6 | 4 | last subaccount per fund set; now max over the fund set's sub-table index in sub_ids and proj_len |
| VA_US | Data.`return_first_mths` | 6 | 4 | first return month per scenario and subaccount; inv_return_mth now searches the sub-table index |
| VA_US | Data.`rate_first_mths` | 6 | 4 | first rate month per scenario; scenario_rate now searches the sub-table index |
| VA_US | Data.`cdsc_last_years` | 6 | 4 | last year per CDSC scale; surr_charge_rate_at now takes it from the sub-table index |
| VA_US | Data.`gawa_pct_zero_band` | B | unclassed | SE's helper, the band loop factored out of model_point_table and gawa_pct_zero_by_point as SE writes it |
| VA_US | Projection.`subaccount_count` | 6 | 4 | count of positions replaced by the fund set's sub-table index in sub_ids; one move with sub_ids |
| VA_US | Projection.`subaccount_id` | 6 | 4 | position-to-id read of a padded array; its refusal moved into sub_ids, which lists the sub-table index; one move |
| VA_US | Projection.`sub_ids` | 6 | C | list of the fund set's sub-table index; refusal moved in from subaccount_id, one move with it |
| VA_US | Projection.`av_pp_init` | 6 | B | loops over sub_ids(), the fund set's sub-table index, in place of subaccount_count/subaccount_id positions |
| VA_US | Projection.`proj_len` | B | 6 | SE's form: depleted and floored named, curr, lo, hi unpacked; top from the sub-table index (6); point_id (1) |
| VA_US | Projection.`vix_sq` | 6 | B | passes the column name to scenario_rate, which reads the scenario sub-table; one move with scenario_rate |
| VA_US | Projection.`cmt10` | 6 | B | passes the column name to scenario_rate, which reads the scenario sub-table; one move with scenario_rate |
| VA_US | Projection.`av_pp_at` | 6 | B | loops over sub_ids(), the fund set's sub-table index, in place of subaccount_count/subaccount_id positions |
| VA_US | Projection.`av_pp` | 6 | B | loops over sub_ids(), the fund set's sub-table index, in place of subaccount_count/subaccount_id positions |
| VA_US | Projection.`gross_inv_income_pp` | 6 | B | loops over sub_ids(), the fund set's sub-table index, in place of subaccount_count/subaccount_id positions |
| VA_US | Projection.`fund_expense_pp` | 6 | B | loops over sub_ids(), the fund set's sub-table index, in place of subaccount_count/subaccount_id positions |
| VA_US | Projection.`asset_charge_pp` | 6 | B | loops over sub_ids(), the fund set's sub-table index, in place of subaccount_count/subaccount_id positions |
| VA_US | Projection.`result_av` | 6 | B | loops over sub_ids(), the fund set's sub-table index, in place of subaccount_count/subaccount_id positions |
| VA_US | Projection.`VIX_SQ` | 6 | unclassed | array selector constant; scenario_rate now reads the sub-table column by name |
| VA_US | Projection.`CMT10` | 6 | unclassed | array selector constant; scenario_rate now reads the sub-table column by name |
| RILA_US | Data.`cap_uncapped` | B | unclassed | released helper SE does not have; cap_rate returns math.inf inline as SE writes it, one move with cap_rate |
| RILA_US | Data.`guar_min_cap` | 3 | 1 | per-policy vector joined from guar_min_rate_table; guar_min_rate now reads the table .loc[term_years()] |
| RILA_US | Data.`guar_min_step` | 3 | 1 | per-policy vector joined from guar_min_rate_table; guar_min_rate now reads the table .loc[term_years()] |
| RILA_US | Data.`guar_min_edge` | 3 | 1 | per-policy vector joined from guar_min_rate_table; guar_min_rate now reads the table .loc[term_years()] |
| RILA_US | Data.`mort_sexes` | 4 | unclassed | count of sexes sizing the padded mortality arrays; the table's index takes its place |
| RILA_US | Data.`mort_age_held` | 4 | 3 | the read_last_age bound cell; callers read data.read_last_age directly |
| RILA_US | Data.`lapse_years` | 3 | 4 | year vector of the lapse table; lapse_rate_base_py loops over the table's index and reads .loc, one move with it |
| RILA_US | Data.`lapse_rates` | 3 | 6 | rate vector of the lapse table; lapse_rate_base_py reads .loc[year, col], one move with it |
| RILA_US | Projection.`cap_rate` | B | unclassed | max operands passed straight and math.inf inline as SE writes them; cap_uncapped's move |
| RILA_US | Projection.`opt_leg_count` | 7 | B | hand-split leg count, replaced by the opt_legs tuple; refusal moved to opt_legs |
| RILA_US | Projection.`opt_leg` | 7 | B | hand-split leg by index, replaced by the opt_legs tuple; one move with opt_legs |
| RILA_US | Projection.`opt_portfolio` | 7 | B | iterates opt_legs() in place of opt_leg(i) for i in range(opt_leg_count()) |
| RILA_US | Projection.`opt_portfolio_abs` | 7 | B | iterates opt_legs() in place of opt_leg(i) for i in range(opt_leg_count()) |
| RILA_US | Projection.`opt_portfolio_abs_at` | 8 | unclassed | hand-compensated summation loop replaced by sum over a generator; also iterates opt_legs (7) |
| RILA_US | Projection.`wd_alloc_pp` | 8 | B | hand-compensated summation loop over buckets replaced by sum over a generator |
| RILA_US | Projection.`lapse_rate_base_py` | 3 | 6 | lapse table read by contract_year key in place of the year/rate vectors; membership refusal kept (4) |
| RILA_US | Projection.`result_iv` | 7 | B | iterates opt_legs() in place of opt_leg(i) for i in range(opt_leg_count()) |
| RILA_US | Projection.`opt_legs` | 7 | C | tuple-valued cell of the legs replacing opt_leg(i)/opt_leg_count; carries their crediting_type refusal (C) |
| MYGA_US | Projection.`mort_rate` | 3 | 4 | the mortality table read by key; the membership refusal moved in from the removed mort_rate_at (4), one move with it |
