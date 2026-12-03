# Tables-only SEC texts: all nineteen models

Each released `X_SEC` model in lifelib-products (main, `4de4d352`) has a text `X_SECH` beside it on this branch. The
text is **the released `X_SEC` text with table improvements only**; the baseline is the released SEC text, not the
SE text. A table improvement is one of buckets 1 to 6 of `sech/BLOCKS.md`:
1. a policy attribute read from the policy's row, `model_point()["x"]`, and the projection keyed by `point_id`;
2. a text decode from the row;
3. a keyed table read, `.loc[key, col]`;
4. a membership test, `key in index`;
5. a step lookup, `index.asof`;
6. a per-policy sub-table, and a loop over its index.

Everything else is the released text: its list cells, its hand loops and adds in place of generator reductions, its
spelling, its year-step `*_py` chains and its split `claims` cells. Where one cell mixes a table change with any of
these, only the table change is kept. The recipe is `sech/ADAPT-RECIPE.md`; MYGA is the worked example
(`lifelib/libraries/uslib/products/fixed_deferred_annuity/CASE-MYGA.md`).

## Summary

- **Equality, warnings and checks.** All nineteen texts give values bit-identical to the released models'. Compiled,
  they give the live values, leave no read on pandas and pass the strict check. The only translate warnings are the
  spec cache-size warnings the released builds share (VUL 2, RILA 4).
- **Only table improvements.** Every remaining difference from the released text is in buckets 1 to 6. Buckets 7
  (vectors), 8 (generators and reductions), 9 (tuple cells), B (SE spelling), C (domain) and E (other) hold
  nothing, in any model (section 2).
- **No vector site or lowered reduction beyond the released text.** In every model, built on the same compiler, no
  cell has more vector sites or lowered reductions than the released text's.
- **Cost.** Instructions per projection, the tables-only text on the tables-only compiler `ea86cae`:
  - (a) against the released text on the reference compiler `eb7fcc4`: 0.694 to 1.108, all within the gate of 1.15;
  - (b) against the released text on the same compiler `ea86cae`: 0.949 to 1.108. Twelve models are within 2%
    either way, and four below it. Three are above 2%: VA 1.108, RILA 1.048 and MYGA 1.030 (section 4).
- **Domain.** A scripted grid of 8.6 million direct calls over all nineteen models finds no difference from the
  released models outside the array accidents listed per model (section 3).
- **Stack.** On the four UK models with long cold chains, no head needs more C stack than the released build
  (section 5).
- **Size.**
  - Data: released 12,016 code lines in 1,072 cells, tables-only 8,381 in 414.
  - Projection: released 15,802 in 2,579, tables-only 15,946 in 2,570.
  - Code lines changed from the released text: Data +973/−4,608, Projection +1,755/−1,611.

## 1. The models

All figures are for the committed texts at `5cb6f0a9`, built on the tables-only compiler `ea86cae`. The released
text was built twice: on the reference compiler `eb7fcc4` and on `ea86cae`.

| model | Data lines/cells: released → tables-only | Projection lines/cells: released → tables-only | code lines changed (Data; Projection) | values bit-identical | released on eb7fcc4 | released on ea86cae | tables-only on ea86cae | ratio (a) | ratio (b) | translate warnings | grid: calls, different | array accidents |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---|
| Term_US ² | 242/29 → 211/21 | 268/64 → 269/63 | +62/−93; +27/−26 | 118,669 of 118,669 | 999,151 | 998,683 | 947,650 | 0.948 | 0.949 | 0 | 94,707, 0 | 0 |
| ULB_UK | 297/28 → 231/12 | 546/89 → 549/88 | +7/−73; +57/−54 | 219,113 of 219,113 | 1,019,790 | 1,019,499 | 1,003,061 | 0.984 | 0.984 | 0 | 186,901, 0 | 0 |
| CI_UK | 407/31 → 332/13 | 648/80 → 646/79 | +41/−116; +71/−73 | 176,517 of 176,517 | 934,568 | 934,222 | 935,873 | 1.001 | 1.002 | 0 | 230,897, 0 | 64 ⁴ |
| WholeLife_US | 545/49 → 396/28 | 550/118 → 571/117 | +43/−192; +72/−51 | 751,367 of 751,367 | 1,925,288 | 1,925,683 | 1,887,188 | 0.980 | 0.980 | 0 | 470,531, 0 | 0 |
| Term_UK | 543/45 → 410/17 | 531/91 → 527/90 | +47/−180; +63/−67 | 154,904 of 154,904 | 833,532 | 834,255 | 819,995 | 0.984 | 0.983 | 0 | 240,062, 0 | 64 ⁴ |
| SPIA_US | 674/70 → 262/12 | 590/98 → 609/97 | +62/−474; +117/−98 | 545,020 of 545,020 | 2,434,522 | 2,436,009 | 2,402,158 | 0.987 | 0.986 | 0 | 297,097, 0 | 0 |
| WOL_UK | 435/30 → 379/16 | 693/85 → 691/84 | +22/−78; +66/−68 | 440,192 of 440,192 | 1,818,822 | 1,818,909 | 1,774,895 | 0.976 | 0.976 | 0 | 177,524, 0 | 0 |
| UL_US | 609/53 → 484/27 | 567/136 → 566/137 | +61/−186; +58/−59 | 575,911 of 575,911 | 2,657,185 | 2,657,522 | 2,614,284 | 0.984 | 0.984 | 0 | 294,759, 0 | 0 |
| IP_UK | 562/41 → 433/21 | 772/89 → 795/87 | +44/−173; +110/−87 | 1,025,103 of 1,025,103 | 12,725,707 | 12,142,466 | 12,272,667 | 0.964 | 1.011 | 0 | 309,651, 0 | 0 |
| PA_UK | 604/59 → 295/11 | 798/100 → 816/99 | +82/−391; +141/−123 | 494,934 of 494,934 | 2,371,203 | 1,681,326 | 1,646,176 | 0.694 | 0.979 | 0 | 246,971, 0 | 0 |
| ULSG_US | 600/56 → 421/23 | 794/165 → 808/163 | +39/−218; +74/−60 | 538,547 of 538,547 | 3,009,697 | 3,010,430 | 2,972,211 | 0.988 | 0.987 | 0 | 386,204, 0 | 0 |
| WP_UK | 399/33 → 340/17 | 1,134/124 → 1,132/123 | +18/−77; +98/−100 | 680,672 of 680,672 | 2,310,760 | 2,049,579 | 2,060,040 | 0.891 | 1.005 | 0 | 396,436, 0 | 0 |
| VUL_US ² | 787/65 → 626/37 | 897/181 → 890/184 | +134/−295; +81/−88 | 821,281 of 821,281 | 5,856,114 | 5,856,056 | 5,727,887 | 0.978 | 0.978 | 2 ¹ | 654,239, 0 | 0 |
| DIA_US | 1,093/93 → 622/18 | 1,110/154 → 1,138/154 | +90/−561; +155/−127 | 846,033 of 846,033 | 2,359,215 | 2,357,946 | 2,313,465 | 0.981 | 0.981 | 0 | 541,797, 0 | 36 ⁵ |
| IUL_US | 740/68 → 547/28 | 1,070/202 → 1,066/203 | +63/−256; +110/−114 | 1,708,114 of 1,708,114 | 9,322,954 | 9,323,111 | 9,202,480 | 0.987 | 0.987 | 0 | 464,902, 0 | 0 |
| FIA_US | 820/76 → 602/27 | 1,215/200 → 1,220/199 | +28/−246; +107/−102 | 1,257,766 of 1,257,766 | 2,855,135 | 2,855,433 | 2,876,900 | 1.008 | 1.008 | 0 | 668,122, 0 | 0 |
| VA_US | 1,076/90 → 756/36 | 1,385/241 → 1,404/240 | +81/−401; +144/−125 | 1,863,329 of 1,863,329 | 4,002,176 | 4,002,199 | 4,434,731 | 1.108 | 1.108 | 0 | 1,132,590, 0 | 0 |
| RILA_US | 877/81 → 528/23 | 1,436/202 → 1,447/202 | +24/−373; +130/−119 | 606,479 of 606,479 | 3,488,695 | 3,485,193 | 3,651,735 | 1.047 | 1.048 | 4 ¹ | 1,153,414, 0 | 0 |
| MYGA_US | 706/75 → 506/27 | 798/160 → 802/161 | +25/−225; +74/−70 | 626,189 of 626,189 | 2,340,005 | 2,340,125 | 2,410,710 | 1.030 | 1.030 | 0 | 671,713, 0 | 0; 60 ⁶ |
| **all 19** | 12,016/1,072 → 8,381/414 | 15,802/2,579 → 15,946/2,570 | +973/−4,608; +1,755/−1,611 | all | | | | 0.694–1.108 | 0.949–1.108 | | 8,618,517, 0 | |

How each figure was taken:
- **Lines and cells.** These count code lines: docstrings, comments and blank lines are left out, and a cell's
  lines include its `def`. Code lines changed are the lines added and removed against the released text.
- **Values.** Every value the released model caches when its sample runs is compared against the tables-only text's
  value for the same cell and arguments, both computed live in modelx.
- **Instructions.** Per projection, under callgrind, 15 passes of the committed points, two concurrent counts, mean
  of the two. Ratio (a) is the tables-only text on `ea86cae` over the released text on `eb7fcc4`; the gate is 1.15.
  Ratio (b) is the tables-only text over the released text, both on `ea86cae`. PA's and WP's ratios differ between (a)
  and (b) because `ea86cae` runs their released text faster than `eb7fcc4` does.
- **Checks.** In every model the strict table-read switch exits 0, no pandas call runs in the measured loop, and the
  compiled values equal the live ones.
- **Grid.** Section 3.

¹ Spec cache-size warnings, identical in the released build. The unchanged `spec_sec.py` gives the cells a window
above the dense limit (65,536 entries), so their values are kept in the hash store:
- VUL: `sa_pricing_pp_at`, 1465 × 9 × 9;
- RILA: `opt_component_at` and `opt_component_pp`, 1203 × 7 × 9.

² Measured on `d4f15ac`, the tables-only compiler before `ea86cae`. Each of these two texts, and its released text,
was translated again on `ea86cae`; every generated `.py`, `.pyx` and `.pxd` file is byte-identical to `d4f15ac`'s
(10 files a build; 8 for the released Term_US). So the builds and their figures are the same on `ea86cae`. The released
MYGA and IP texts were measured the same way; every other build was made and measured on `ea86cae`.

³ ⁴ ⁵ Section 3.

**Compilers.**
- Tables-only: modelx-cython `ea86caebe9c71830c3bf9acfa1c04c95c1d66c98` (branch `r5/tables-only`; `8d7f6e3` after
  it adds only a devnote) with modelx `f83a55a0ca3b7f15896184234f2b8fd06a1da215`.
- Reference: modelx-cython `eb7fcc41fcf07e94938d06e9433dc0bc42b3e4df` with modelx
  `fec516d7e9b5813e7d40819a72731bd35fc2972f`.
- `ea86cae` is `d4f15ac` with one fix: a `Data` frame cell named like a `Projection` cell is read as a shared frame,
  not taken for the item cell. With it, WOL and WP keep the released name `lapse_last_year` for their per-chassis
  table, where on `d4f15ac` the name had to change.

## 2. What changed, by bucket

`sech/harness/blocks.py` classes every cell and Reference that differs from the released text. Lines and cells are
the change from the released text, summed over the nineteen models; the per-model tables are in `sech/BLOCKS.md`.

| bucket | Data lines | Data cells | Projection lines | Projection cells | items | models |
|---|---:|---:|---:|---:|---:|---|
| 1 row attribute read | -1,804 | -395 | -3 | -13 | 1041 | 19 |
| 2 text decode from the row | -362 | -120 | +81 | +0 | 227 | 19 |
| 3 keyed table read | -653 | -47 | +79 | +3 | 260 | 19 |
| 4 membership | -488 | -78 | -46 | -1 | 116 | 15 |
| 5 step lookup (asof) | -131 | -7 | +4 | +2 | 11 | 2: RILA_US, MYGA_US |
| 6 per-policy sub-table / prefix view | -197 | -11 | +29 | +0 | 45 | 4: IP_UK, DIA_US, FIA_US, VA_US |
| 7 vectors (list cells) | | | | | 0 | none |
| 8 generators and reductions | | | | | 0 | none |
| 9 tuple / multi-value cells | | | | | 0 | none |
| B SE spelling | | | | | 0 | none |
| C domain rule | | | | | 0 | none |
| E other | | | | | 0 | none |

Totals: Data 12,016 → 8,381 code lines and 1,072 → 414 cells; Projection 15,802 → 15,946 lines and 2,579 → 2,570
cells. Each model's buckets sum to its change exactly. 246 items carry an override of the rules' class, each with a
one-line note (`sech/harness/blocks_overrides/`).

Most of the change is in `Data`: the per-policy attribute vectors (bucket 1), the decoded 0/1 vectors (2), the padded
lookup arrays with their extents and bounds (3), the counts and extents that guarded them (4), and the first-month
and last-month arrays (5, 6) are gone. `Projection` changes by about as many lines as it loses: a cell that read a
vector by position reads the row or the table instead.

**DIA_US's pricing bound.** `guarantee_mths_pricing` keeps the released range loop over the premium months and its
membership test of `(point_id, month)`. Its bound, the point's last premium month, is the cell `premium_last()`, read
from the point's rows of `Data.premiums_by_mth` (bucket 6), in place of the released `Data.premium_last()[idx]`.
Read as a local in the pricing cell, the bound left the power `v ** (k / 12)` in the loop boxed (1.474); read through
the cell, the power is memoised as in the released build (0.981).

**Released helpers kept.** Where the released text has a cached helper cell, a per-key reader or a per-policy
accessor, the tables-only text keeps it: the released name, signature and callers, with only the helper's read
changed from the array to the row or the table.
- MYGA_US `mort_rate_at(a)`: the mortality table read by key once per age, as the released cell reads its array;
  `mort_rate(t)` is the released cell.
- IP_UK `is_escalating()` and `recovery_code()`, WholeLife_US `dividend_option_code()`, `premium_period_code()`,
  `annual_premium()` and `pua_rider_premium()`, and ULB_UK `wd_pattern_code()`: per-policy accessors that decode the
  row's text once per policy into the released integer codes (bucket 2), or read the row (bucket 1). Their callers
  are the released cells, comparing the released code References, so no per-month cell compares text.

An earlier tables-only text had folded these into their callers; keeping them lowered the ratio (b) of MYGA from
1.049 to 1.030, IP from 1.014 to 1.011 and WholeLife from 0.988 to 0.980, and left ULB's within 0.1% (0.983 to
0.984).

## 3. Domain

**The rule.**
- Every deliberate refusal of the released model stays. Where both texts refuse, a different exception type or
  message is counted as "both raise".
- Every call a projection of a valid point can make, and every in-range direct call, returns the released value.
- An out-of-range direct call whose released result exists only because of an array is not emulated: a
  negative-index wraparound, a padding value, the array's width or a clamp to it. The text refuses there, or reads
  the table as it is. Each such case is listed in `sech/harness/grid_accidents/MODEL.json` with the condition, the
  released result, the text's result and the reason.
- A released result that is deliberate stays: the ULB and WP sums carried back to issue before the valuation date
  are the example.

**The grid.** `sech/harness/domaingrid.py` calls every Projection cell that reads a table, in both texts, directly,
outside any projection, over a grid of keys, and compares the outcomes: the same value, both raise, or different.
Each model is run on its committed tables and on doctored copies of each table it reads: a key below the first, one
past the last, and a gap. The time grid takes each parameter's committed range, the released extents and their
neighbours, and an in-force point's past. A difference that falls in a listed entry is counted as an array accident,
not as a difference.

Every model gives 0 differences. Array accidents, all listed:

| model | cell | when | released | tables-only text | calls |
|---|---|---|---|---|---:|
| CI_UK ³ | `sex`, `smoker` | `life == 2` | NaN: the blank second-life column read as if the point had a second life | refuses | 64 |
| Term_UK ³ | `sex`, `smoker` | `life == 2` | as CI_UK | refuses | 64 |
| DIA_US ⁴ | `premium_pm` | `k < 0` | wraps to the end of the padded premium array; below −width, IndexError | 0.0, the table's value for a month with no row | 36 |
| MYGA_US ⁵ | `scenario_rate`, `market_rate`, `mva_ref_yield` | `t > 1321` | the rate at month 1,321, the last month the released arrays hold (`Data.read_last_mth`) | the table's row for the month | 60 |

No caller in a projection reaches any of these. MYGA's entries are exercised only by the far grid (`--far`), which adds
a month-keyed row 1,500 months past each group's last and raises its rates by 0.01; the standard grid gives 0 accidents
for MYGA.

**Borderline cases, listed for the owner and not decided:**
1. MYGA `scenario_rate` refuses a month before `max(first, 0)`. The released text floors at 0 because its arrays start
   at 0; the text keeps the same condition. Whether the floor is itself an array accident is open.
2. VUL `scenario_last_mth` keeps the released cap at the horizon. No valid projection reaches the difference, and a
   direct in-range call returns the released capped value.
3. IP `lapse_rate_base`, `rec_rate` and `mort_rate_sick` take the table's last row for later years. Read as the
   deliberate "5+" row, not padding; kept.
4. WP `guarantee_flags` is a long table keyed by `(point_id, policy year)`, in place of a per-point slice of the padded
   array.
5. List and dict comprehensions inside the `Data` cells that build tables (PA `model_points` and `flag_codes`, the WOL
   and WP lapse tables, WP's `*_by_number`) are read as table construction, not as buckets 7 or 8.
6. SPIA: the released `min()` checks of `mort_sexes` and `improvement_sexes` move unchanged into `mort_rates` and
   `improvement_rates`, whose counts they guarded. The per-cell site check passes on `ea86cae`.
7. RILA `proj_len` keeps the released refusal of a cover past `read_last_age`, an array-width refusal.

Counted as "both raise", not listed further: VUL's released range guards (`alloc`, `fund_expense_ann`, `sa_pp_init`,
`scenario_last_mth`, and the `y < 1` guards of the `*_py` cells) raise ValueError with a message; the text raises
KeyError from `.loc` at the same inputs.

## 4. Cost above 2% on the same compiler

Where ratio (b) is above 1.02, `sech/harness/cellcost.py` gives each cell's own instructions in one callgrind dump of
each build. The texts were not changed to avoid these costs.

| model | (b) | extra per dump | where |
|---|---:|---:|---|
| VA_US | 1.108 | +298.5M | The table-read helper +44.7M, 22.3M of it in the sub-table's prefix range, and the class module +62.2M. `inv_return_mth` +31.8M and `scenario_rate`: bucket 6, a search of the point's scenario and subaccount sub-table index in place of the padded arrays with `return_first_mths` and `rate_first_mths`. The interpreter +39.8M, mainly int keys boxed for those reads under `charge_income`'s and the surrender cells' inlined callees. `db_pp`, `free_wd_avail` and `net_cf` are unchanged cells whose cost moved with inlining; `expenses`, `free_wd_allow` and `charge_pp_due` moved the other way. |
| MYGA_US | 1.030 | +14.8M | The table-read helper +14.1M (`PreparedTable.code_ll` 10.7M, `asof_at` 9.0M, `position` 5.0M, some inlined into the class module, +11.0M). `mort_rate_at` 0.85M: the mortality table read by key once per age, as the released cell reads its array, with `mort_rate` the released cell. `wd_scheduled_pp` +2.3M (bucket 3, keyed read) and `scenario_rate` +1.4M (bucket 5, `asof`). `redeclare_month` +3.8M, an unchanged cell no longer inlined. Less in the removed extents: `Data.scenario_last_mth` −4.5M, `Data.wd_last_mth` −2.5M. |
| RILA_US | 1.048 | +119.8M | The helper +32.9M and the class module +34.4M. `opt_portfolio_abs_at` +10.1M, an unchanged cell no longer inlined. The count cell `market_scenario_count` +8.1M against the removed extent `scenario_last_mth` −8.1M (bucket 4). `lapse_rate_base_py` +1.6M: bucket 3, the lapse table read by key in place of the year and rate vectors. |

## 5. Stack depth

The released UK models block their chains by policy year (the `*_py` cells), so that a cold call in the last month
runs a chain of about 215 cells, not about 1,236. A compiled chain recurses C to C, one frame a cell, on the C stack,
which the interpreter's recursion limit does not count. The tables-only texts keep those chains.

`sech/harness/coldstack.py` runs each model's own deepest cold call, compiled: the rows and References of its
`test_the_longest_cover_runs_cold_on_a_one_megabyte_stack` (the longest cover, issued now and 120 months on), each head
called once at `proj_len() - 1` on a fresh item, on threads of 64 KiB to 2 MiB. Smallest thread stack that returns
every value:

| model | heads | released, on `eb7fcc4` and on `ea86cae` | tables-only, on `ea86cae` |
|---|---|---:|---:|
| WP_UK | `net_cf`, `check_pols_roll_fwd_resid`, `claims(ALL)` | 128 KiB | 96 KiB |
| WP_UK | `smoothing_account` | 96 KiB | 96 KiB |
| WOL_UK | `net_cf`, `check_pols_roll_fwd_resid`, `claims(DEATH_PU)` | 128 KiB | 96 KiB |
| ULB_UK | `net_cf`, `check_unit_funding_resid` | 96 KiB | 96 KiB |
| PA_UK | `net_cf`, `cum_annuity_all`, `vp_balance` | 128 KiB | 96 KiB |

No head needs more than the released build, on either compiler. The released build gives the same sizes on both
compilers, so where the tables-only build needs less, the text makes the difference, not the compiler. (The texts made
earlier from SE, with month chains in place of the year-step chains, needed 192 to 320 KiB; `sech/BLOCKS.md`.)

At every size both builds return values identical to each other and to the main thread's. Below the sizes shown, the
child ends on a segfault or is stopped by Python's own C-stack guard (`RecursionError: Stack overflow`). Linux only,
on this machine.

## Reproduction

- **Released models:** lifelib-products main `4de4d352`.
- **Tables-only texts:** this branch at `5cb6f0a9`.
- **Harness:** `sech/harness/`:
  - `sech.py` (`values`, `build`, `check`, `ir`, `count`);
  - `blocks.py` and `blocks_md.py` (section 2), `blocks_sites.py --compare` (sites);
  - `domaingrid.py` with `grid_accidents/` (section 3), `cellcost.py` (section 4), `coldstack.py` (section 5);
  - `tables_only.py`, which made the drafts from the classification.
- **Machine:** a 4-core 2.30 GHz cloud container, free-threaded CPython 3.14 with the GIL off.

The texts made earlier from each model's SE text, measured on the proposed compiler `e23959e`, are in the history of
this file and of each `X_SECH` folder before `3053fb56`.
