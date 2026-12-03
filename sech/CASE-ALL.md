# Higher-level SEC texts: all nineteen models

Each released `X_SEC` model in lifelib-products (main, `4de4d352`) has a higher-level text `X_SECH` beside it on this
branch. Each text starts from the model's SE text, the tree at the parent `c^` of its compile-step commit `c`, and
changes it only as far as the proposed compiler needs, or as far as equality with the released model requires. The
recipe, the departure kinds and the harness are in `sech/ADAPT-RECIPE.md`; MYGA is the worked example
(`CASE-MYGA.md`).

## Summary

- **Equality, warnings and gate.** All nineteen texts give values bit-identical to the released models'. They
  compile to the live values, leave no read on pandas and pass the strict check; the only translate warnings are
  spec cache-size warnings the released builds share. Instructions per projection run from 0.634 to 1.128 of the
  released model: eight within 5% either way, MYGA at 1.056, Term_US at 0.946, and IP and PA about a third lower.
- **Domain.** Each text refuses where its released model refuses and returns the same value where it returns one,
  on direct calls of its cells too. A scripted grid of direct calls over all nineteen models found differences in
  five; each was fixed, and the grid now finds none (section 2).
- **Size.**
  - Data: SE 6,148 lines in 239 cells, released 12,016 in 1,072, higher-level 8,308 in 409.
  - Projection: SE 13,626 in 2,460, released 15,802 in 2,579, higher-level 15,281 in 2,522.
- **Lines changed from SE.**
  - The released compile step: Data +6,070/−202, Projection +5,037/−2,861.
  - The higher-level texts: Data +2,253/−93, Projection +3,219/−1,564.
- **Departures.** Six models needed nothing beyond the four things every model takes (section 2). The other
  thirteen needed one or two further departures each. Six of those are already the adjusted `X_S` model's own
  forms: IP, FIA, RILA, MYGA, VUL and IUL.
- **Compiler.** One change was made, the strict audit's prefix-view fix from `dc5608c` to `e23959e`, 3 lines. Four
  rules were sized and not built, sized in the compiler fork's `devnotes/sec-gap-sizing.md` (`93aa36c`, branch
  `r5/reads-no-recorder`):
  - typed locals in lowered index loops, 55–85 non-test lines (DIA);
  - list concatenation of vector expressions written straight into the vector, 80–140 (IP);
  - tuple-valued cells, 200–300 (IP);
  - a text-field read by a run-time column name, 25–35 (per-life accessors, CI and Term_UK).

## 1. The models

All figures are for the committed texts at `2c1b77dc`. Every model was built from its committed text on the
proposed compiler, against the released model at main. Ten models, unchanged since `59fb5032`, were measured in one
pass there; the nine changed since (ULB, CI, Term_UK, WP, VUL, DIA, VA, RILA, MYGA) were measured again at their
last commit.

| model | Data lines/cells: SE · released · higher | Projection lines/cells: SE · released · higher | lines changed SE→SEC (Data; Projection) | lines changed SE→higher (Data; Projection) | values bit-identical | released, instructions per projection | higher, instructions per projection | ratio | translate warnings |
|---|---|---|---|---|---|---:|---:|---:|---:|
| Term_US | 55/6 · 242/29 · 201/17 | 242/62 · 268/64 · 269/63 | +188/−1; +66/−40 | +147/−1; +42/−15 | 118,669 of 118,669 | 999,151 | 945,502 | 0.946 | 0 |
| ULB_UK | 192/8 · 297/28 · 231/12 | 472/82 · 546/89 · 502/83 | +117/−12; +171/−97 | +51/−12; +72/−42 | 218,099 of 218,099 | 1,019,790 | 938,527 | 0.920 | 0 |
| CI_UK | 213/5 · 407/31 · 308/14 | 563/77 · 648/80 · 623/79 | +202/−8; +255/−170 | +103/−8; +176/−116 | 176,517 of 176,517 | 934,568 | 999,483 | 1.069 | 0 |
| WholeLife_US | 106/7 · 545/49 · 396/28 | 500/106 · 550/118 · 549/114 | +439/−0; +146/−96 | +290/−0; +104/−55 | 751,288 of 751,288 | 1,925,288 | 2,062,913 | 1.071 | 0 |
| Term_UK | 329/12 · 543/45 · 409/17 | 458/83 · 531/91 · 513/90 | +221/−7; +178/−105 | +84/−4; +121/−66 | 154,904 of 154,904 | 833,532 | 857,042 | 1.028 | 0 |
| SPIA_US | 143/6 · 674/70 · 262/12 | 534/95 · 590/98 · 608/97 | +533/−2; +162/−106 | +120/−1; +106/−32 | 545,020 of 545,020 | 2,434,522 | 2,404,553 | 0.988 | 0 |
| WOL_UK | 312/9 · 435/30 · 379/16 | 548/74 · 693/85 · 624/77 | +138/−15; +264/−119 | +82/−15; +136/−60 | 438,228 of 438,228 | 1,818,822 | 1,870,077 | 1.028 | 0 |
| UL_US | 335/18 · 609/53 · 484/27 | 539/133 · 567/136 · 570/135 | +281/−7; +126/−98 | +151/−2; +91/−60 | 575,911 of 575,911 | 2,657,185 | 2,762,315 | 1.040 | 0 |
| IP_UK | 384/14 · 562/41 · 431/21 | 668/84 · 772/89 · 720/85 | +204/−26; +272/−168 | +47/−0; +98/−46 | 1,020,326 of 1,020,326 | 12,725,707 | 8,066,084 | 0.634 | 0 |
| PA_UK | 225/6 · 604/59 · 295/11 | 651/91 · 798/100 · 740/92 | +407/−28; +298/−151 | +92/−22; +146/−57 | 492,039 of 492,039 | 2,371,203 | 1,635,803 | 0.690 | 0 |
| ULSG_US | 343/18 · 600/56 · 421/23 | 752/160 · 794/165 · 797/160 | +260/−3; +198/−156 | +78/−0; +141/−96 | 538,547 of 538,547 | 3,009,697 | 3,210,776 | 1.067 | 0 |
| WP_UK | 275/9 · 399/33 · 322/15 | 938/112 · 1,134/124 · 981/114 | +140/−16; +392/−196 | +63/−16; +120/−77 | 674,398 of 674,398 | 2,310,760 | 2,257,068 | 0.977 | 0 |
| VUL_US | 448/23 · 787/65 · 623/37 | 821/176 · 897/181 · 875/182 | +358/−19; +262/−186 | +179/−4; +197/−143 | 821,263 of 821,263 | 5,856,114 | 6,127,704 | 1.046 | 2 ¹ |
| DIA_US | 476/11 · 1,093/93 · 628/19 | 910/149 · 1,110/154 · 1,116/153 | +620/−3; +372/−172 | +155/−3; +269/−63 | 846,029 of 846,029 | 2,359,215 | 2,646,207 | 1.122 | 0 |
| IUL_US | 425/19 · 740/68 · 547/28 | 1,041/198 · 1,070/202 · 1,072/201 | +323/−8; +250/−221 | +122/−0; +186/−155 | 1,708,114 of 1,708,114 | 9,322,954 | 9,391,699 | 1.007 | 0 |
| FIA_US | 494/17 · 820/76 · 602/27 | 1,100/198 · 1,215/200 · 1,223/199 | +327/−1; +305/−190 | +108/−0; +247/−124 | 1,257,766 of 1,257,766 | 2,855,135 | 2,877,732 | 1.008 | 0 |
| VA_US | 559/20 · 1,076/90 · 736/36 | 1,219/231 · 1,385/241 · 1,360/238 | +556/−39; +375/−209 | +179/−2; +248/−107 | 1,863,260 of 1,863,260 | 4,002,176 | 4,515,303 | 1.128 | 0 |
| RILA_US | 456/14 · 877/81 · 526/22 | 959/192 · 1,436/202 · 1,356/201 | +424/−3; +711/−234 | +73/−3; +561/−164 | 606,385 of 606,385 | 3,488,695 | 3,802,838 | 1.090 | 4 ¹ |
| MYGA_US | 378/17 · 706/75 · 507/27 | 711/157 · 798/160 · 783/159 | +332/−4; +234/−147 | +129/−0; +158/−86 | 620,476 of 620,476 | 2,340,005 | 2,470,637 | 1.056 | 0 |
| **all 19** | 6,148/239 · 12,016/1,072 · 8,308/409 | 13,626/2,460 · 15,802/2,579 · 15,281/2,522 | +6,070/−202; +5,037/−2,861 | +2,253/−93; +3,219/−1,564 | all | | | 0.634–1.128 | |

How each figure was taken:
- **Lines and cells.** These count code lines: docstrings, comments and blank lines are left out, and a cell's
  lines include its `def`. Lines changed are code lines added and removed against the SE text.
- **Values.** Every value the released model caches when its sample runs is compared against the higher-level
  text's value for the same cell and arguments, both computed live in modelx. Where a cell's signature changed,
  the comparison follows the change through `values_map.json`, beside the sample (`claims(t, kind)` with `ALL`;
  VA's and FIA's text-named scenario cells are left out of that comparison and covered through their callers).
- **Instructions.** Per projection, under callgrind, 15 passes of the committed points, two concurrent counts,
  mean of the two. The released text is built on the reference compiler and the higher-level text on the proposed
  compiler. The gate is 1.15.
- **Translate warnings.** In every model the strict table-read switch exits 0, no pandas call runs in the measured
  loop, and the compiled values equal the live ones.

¹ These are spec cache-size warnings, identical in the released build. The unchanged `spec_sec.py` gives the
cells a window above the dense limit (65,536 entries), so their values are kept in the hash store:
- VUL: `sa_pricing_pp_at`, 1465 × 9 × 9;
- RILA: `opt_component_at` and `opt_component_pp`, 1203 × 7 × 9.
No read warning is left in any model.

**Compilers.**
- Proposed: modelx-cython `e23959e02a05b49165cea735bcf65e7c1237ddca` with modelx
  `f83a55a0ca3b7f15896184234f2b8fd06a1da215`.
- Reference: modelx-cython `eb7fcc41fcf07e94938d06e9433dc0bc42b3e4df` with modelx
  `fec516d7e9b5813e7d40819a72731bd35fc2972f`.
- Earlier, `dc5608c` (`dc5608cd84e…`) was used to accept models up to ULSG_US. It is `e23959e` without the strict
  audit's fix for the prefix-view fallback. **`dc5608c` and `e23959e` generate identical sources:** each of the 19 committed texts was translated again on `dc5608c`, and every generated `.py`, `.pyx` and `.pxd` file (12 to 19 a model) is byte-identical to `e23959e`'s. Only the report files differ.

## 2. Departures from SE, by kind

**Every model takes four things:**
- the released integer labels (timings, kinds with `ALL`, columns, schedules), with `claims(t, kind)` keeping SE's
  sum;
- his numbering of text identifiers, in the lookup table and the model point table;
- the formula changes made at or after `c`;
- the released model's refusals, under the domain rule (below).

| model | further departures (kind) |
|---|---|
| Term_US | none (the mortality cap is a post-`c` formula) |
| ULB_UK | none |
| CI_UK | per-age rate table in `Data` (per-age table); `is_reviewable`, `is_accelerated` (per-policy decode) |
| WholeLife_US | five per-policy decodes (`is_graded`, `is_div_pua`, `is_div_cash`, `is_div_accum`, `is_reduce_prem`); the released `div_round_digits` switch (post-`c` formula) |
| Term_UK | five per-policy decodes (`is_level`, `is_decreasing`, `is_fib`, `prem_cycle`, `is_select_basis`) |
| SPIA_US | none |
| WOL_UK | a code-keyed `Data.lapse_last_year` table in place of SE's text-keyed cell (compiler need: SE's cell keeps a dictionary cache with pandas reads per step, 10 read warnings) |
| UL_US | none |
| IP_UK | `sick_cohorts` and `claim_rate_vectors` as the adjusted `IP_UK_S` writes them (adjusted-model form) |
| PA_UK | none (post-compile follow-ups are post-`c` formulas) |
| ULSG_US | none |
| WP_UK | a code-keyed lapse extent, as in WOL (compiler need) |
| VUL_US | `surr_charge_rate` as released, without SE's per-step `int()` (released line) |
| DIA_US | the pricing power `v ** (k / 12)` read from an integer-keyed cell `disc_mths(k)` (power moved to an integer-keyed cell) |
| IUL_US | the six segment cells keyed by slot `(t, k)` as released, where SE keys by creation month (cache-bound keying, spec need); float-key inlines |
| FIA_US | `payout_rate` as the adjusted `FIA_US_S` writes it, by index and `.loc` (adjusted-model form) |
| VA_US | `lapse_itm_mult`'s parameter renamed `m` → `ratio`, since the spec sizes `m` as a 1,021-slot cache (compiler need, spec); float-key inlines |
| RILA_US | `market_state` as the adjusted `RILA_US_S` writes it, `sub.index.asof(t)` over a `market_table()` cell, with his column codes (adjusted-model form); float-key inlines of the Black-Scholes cells |
| MYGA_US | `scenario_rate` as the adjusted `MYGA_US_S` writes it, with his column codes (adjusted-model form); float-key inlines |

**The domain rule.** Equality includes the released model's domain, in both directions:
- Where the released model refuses an input, the higher-level text refuses it too. That includes a direct call of
  a cell outside any projection, and a table it would load.
- Where the released model returns a value, the text returns the same value.
- A refusal that protects only a padded array is left out only when the text still raises without it, or returns
  the same value.

Every model was audited against this rule after acceptance. The audit took the following, each with the released
message and written against the tables:
- the negative-age table refusals in CI, UL, ULSG, VUL, IUL and DIA;
- the 2**53 and non-finite-rate refusals in CI;
- the read extents of VA, FIA, VUL and RILA (`read_last_mth`, `read_last_age`, `read_last_sub_id`,
  `return_horizon_mth`), as References;
- in the other direction:
  - Term_UK's `select_factor` at `int(d)`;
  - WholeLife's `div_round_digits` expression;
  - VA's `sa_pp_init` reading 0.0 for an id the fund set lacks;
  - VUL's last month capped at the horizon.
- the first month and the past, against the released conditions:
  - MYGA's `scenario_rate` refuses a month before the later of the scenario's first month and 0, and reads no month
    past `Data.read_last_mth`, the released clamp;
  - RILA's `mort_rate_base_at` refuses an age below 0;
  - VA's `inv_return_mth` and `scenario_rate` check the read extent first, in the released order, and refuse a point
    with no rate scenario;
  - VUL's `gross_return_mth` refuses a month before its scenario's first.
Values stayed bit-identical through every fix.

**The domain grid.** The audit was then repeated by script for all nineteen models (`sech/harness/domaingrid.py`).
It calls every Projection cell that reads a table, in both texts, directly, outside any projection, over a grid of
keys, and compares the outcomes: the same value, both raise, or different. Each model is run on its committed tables
and on doctored copies of each table it reads: a key below the first, one past the last, and a gap. The time grid
takes each parameter's committed range, the released extents and their neighbours, and an in-force point's past:
for a point `d` months in force, −d−1, −d, −d+1, −d//2, −2 and −1.

| model | cells | calls | different before | different after | fix |
|---|---:|---:|---:|---:|---|
| Term_US | 37 | 94,707 | 0 | 0 | |
| ULB_UK | 56 | 171,126 | 16 ² | 0 | `wd_cum_pp` before the valuation date sums back to issue (`d6b986c4`) |
| CI_UK | 53 | 230,897 | 64 | 0 | `sex(2)` and `smoker(2)` on a single-life point return the blank column, NaN, not a refusal (`c8ca6ffe`) |
| WholeLife_US | 72 | 470,315 | 0 | 0 | |
| Term_UK | 65 | 240,062 | 64 | 0 | as CI_UK (`c8ca6ffe`) |
| SPIA_US | 70 | 297,097 | 0 | 0 | |
| WOL_UK | 60 | 151,433 | 0 | 0 | |
| UL_US | 70 | 294,759 | 0 | 0 | |
| IP_UK | 62 | 299,350 | 0 | 0 | |
| PA_UK | 77 | 209,339 | 0 | 0 | |
| ULSG_US | 73 | 386,204 | 0 | 0 | |
| WP_UK | 86 | 367,123 | 384 | 0 | `guar_charge_cum_pp`, `smoothing_account` and their refusal cells sum back to issue before the valuation date (`9e518cf9`) |
| VUL_US | 95 | 663,465 ³ | 0 | 0 | |
| DIA_US | 112 | 541,797 | 36 | 0 | `premium_pm(k)` at a negative `k` reads as the released array index does, `k` + the schedule's width, and raises below it; 0.0 past month 1,439 (`2c1b77dc`) |
| IUL_US | 109 | 464,902 | 0 | 0 | |
| FIA_US | 111 | 668,122 | 0 | 0 | |
| VA_US | 143 | 1,131,966 | 0 | 0 | |
| RILA_US | 127 | 1,153,030 | 0 | 0 | |
| MYGA_US | 115 | 666,149 | 0 | 0 | |

² On the first grid, which went below zero at −3 and −1 only; 0 on the wider grid after the fix.
³ 654,194 calls of 89 cells over every variant, and 9,271 calls of the six pricing-path cells (`sa_pricing_pp_at`,
`sa_pricing_pp`, `fa_pricing_pp_at`, `av_pricing_pp_at`, `av_pricing_pp`, `db_pricing_pp`) on the committed tables
only. Those six recurse at every negative month to modelx's limit of 100,000 calls, about 7 s a call, in both
texts, which both then refuse; they were not run on the doctored tables.

What the grid does not see:
- callers more than one level above a table read;
- points other than three a variant (the first committed, the first issued after the valuation date, the first in
  force) and the doctored rows, so a branch only other points take is not probed, such as the joint-life path of CI
  and Term_UK;
- keys between the sampled ones; below zero, keys further back than −d−1 on an in-force point, or than −3 on any
  other (DIA's −61 and −62 were found by direct calls);
- more than one change to a table at a time, and any change to a column that is not a key;
- which cell refuses, or with which message, when both texts refuse to load a doctored table: many below, beyond and
  gap variants end there, for example WholeLife's cash value, mortality and single-premium tables, WOL's and
  Term_UK's lapse and mortality tables, and WP's;
- cells in one text only, unless mapped by name;
- a parameter's role is read from its name: `d` is taken as months, and an age-like parameter takes the past in
  policy years;
- with two label parameters, special values are paired with labels at random;
- at most 400 calls per cell and point.

## 3. Figures without each departure

Each departure is shown against the text without it, both on the proposed compiler, with the ratio to the released
model. The accepted figures are the ones measured when each departure was accepted; section 1 has the final ones.

| model | without the departure | with it, accepted |
|---|---|---|
| Term_UK | 971,593 (1.165), per-step text comparisons | 857,537 (1.03) |
| WholeLife_US | `ALL` with no decodes: 2,294,921 (1.192); the released three-cell split: 2,134,065 (1.108) | 2,063,218 (1.072) |
| CI_UK | SE form 1,895,430 (2.03); integer column code 1,451,249 (1.55); plus `searchsorted` 1,136,990 (1.21); per-age table alone 1,124,278 (1.20); decodes alone 1,015,420 (1.086) | per-age table and decodes, 1,006,161 (1.077) |
| VUL_US | SE's per-step `int()`: 6,746,911 (1.152) | the released line, 6,086,287 (1.039) |
| DIA_US | as SE writes it, the power in the loop: 3,933,537 (1.667) | `disc_mths(k)`, 2,634,125 (1.117) |
| IP_UK | as SE writes it, tuples: 100,067,490 (7.86); with a per-age table, 97,877,519 (7.69); lists built by comprehension and `[x] + [...]`: 29,635,850 (2.33) | the adjusted model's forms, 8,065,795 (0.634) |
| FIA_US | `iterrows` and `iloc[-1]` in `payout_rate`: 2,877,034 (1.008), but 2 read warnings and strict exit 1, as in the released build | 2,877,314 (1.008), warnings 0 |
| RILA_US | SE's text column name: 7,312,023 (2.10); his column codes with SE's body: 4,731,040 (1.36) | the adjusted model's form, 3,798,019 (1.089) |
| MYGA_US | SE's text column name: 4,293,275 (1.835) | the adjusted model's form, 2,391,342 (1.022) |
| WOL_UK | SE's text-keyed `lapse_last_year(cell)`: 1,877,265 (1.032), but 10 read warnings (5 pandas reads per step left in a dictionary-cached cell), so check fails | the code-keyed table, 1,870,077 (1.028), warnings 0 |
| WP_UK | SE's text-keyed `lapse_last_year(chassis)`: 2,267,371 (0.981), the same 10 read warnings | the code-keyed table, 2,257,096 (0.977), warnings 0 |
| IUL_US | SE's creation-month key `(t, m)`: no figure; the unchanged spec bounds the segment cells by slot `(t, k)` only, so `(t, m)` does not fit its dense window | `(t, k)`, 9,391,587 (1.007) |
| VA_US | SE's parameter name `m` in `lapse_itm_mult`: no figure; the unchanged spec sizes a parameter named `m` as a 1,021-slot integer key, and `lapse_itm_mult`'s argument is a float ratio | `ratio`, 4,476,465 (1.118) |

Not taken: WP_UK's closed-form `guarantee_imminent` measured 2,143,428 (0.928) against SE's 2,257,184 (0.977). It
was below the gate either way, so SE's text stays.

MYGA was first made from the released text (`74afc43`, 2,360,083 instructions per projection, 1.009). It was redone
from its SE text (`4641cce`) under the same recipe as the others. The redo measures 1.056: 1.047 of `74afc43`, the
difference being the per-step range refusals and the month clamp the domain rule takes. `74afc43` remains in the history.

## 4. Constructs met beyond MYGA's

**Read natively** (the SE form is kept):
- subaccount loops over a list cell (`for i in sub_ids()`, VA);
- loops over a per-point prefix view's index with integer comparisons (VA);
- three-argument caches `(t, i, timing)` (VA, VUL, RILA);
- `kind in (codes)` tuple tests;
- sums over a generator of a list cell or over a literal tuple of codes. These cost more, but stay under the gate
  (`opt_portfolio_at` in RILA, VUL, WholeLife);
- SE's interpolation by `max`/`min` over generators (IP's `inception_rate`, under the gate).

**Not read natively, resolved by a departure in section 2:**
- text compared per step (decodes);
- a text-keyed cell (code-keyed tables);
- a text column name passed to a per-step cell (adjusted-model forms in MYGA and RILA);
- tuple-valued cohort cells read with `sum`/`zip`, and lists built by comprehension and concatenation (IP,
  adjusted-model form with a C loop);
- a power with a float exponent inside a loop over a prefix view's index (DIA);
- an engine cell with arguments reading `iterrows` and `iloc[-1]` (FIA, adjusted-model form).

**Cache windows above the dense limit** under the unchanged spec (VUL, RILA): hash store, as in the released build.

## 5. Models stopped

None in the end. Three were stopped on the way and reported with a minimal reproduction:
- **DIA_US** at 1.667: a loop over a prefix view's index left its locals untyped and the power boxed. Resolved by
  `disc_mths(k)`. The compiler alternative, typed locals in lowered index loops, was not done.
- **IP_UK** at 7.69: tuple cohorts; with lists, 2.33. Resolved by the adjusted model's form.
- **FIA_US** on strict: the engine cell `payout_rate`. Resolved by the adjusted model's form.

## 6. Four workers

Three models (MYGA_US, one US model and one UK model) were run in both texts at 1 and 4 workers. The released text
runs on the reference compiler and the higher-level text on the proposed one.

**Route.** The per-thread route:
- Each worker takes a contiguous block of the book's keys, disjoint from the others' blocks.
- For each key, the worker creates the policy's item, projects it (`policy_cashflows()`) and releases it
  (`del P[k]`).
- This route is outside the documented threading contract of modelx's export, which does not allow `del space[key]`
  while other threads call the same Space. Here no two threads touch the same key.

**Setup.**
- **Warm-up:** the main thread loads the build and projects the committed points once, single-threaded, before
  the workers start. It checks that the GIL is off.
- **Book:** the committed points repeated in order. `point_id` is renumbered, and each copy's `policy_id` becomes
  `COPY-` and its number (`sech/harness/book.py`).
- **Rounds:** seven, alternating which worker count runs first.
- **Wall time:** from the start of the workers to the last join.

| model | text | policies | wall time, 1 worker: median (range), s | wall time, 4 workers: median (range), s | 4-worker values = 1-worker values |
|---|---|---:|---|---|---|
| MYGA_US | released | 20,000 | 3.422 (3.238–3.764) | 1.274 (1.196–1.348) | yes, all 7 rounds |
| MYGA_US | higher | 20,000 | 3.173 (3.082–3.254) | 1.323 (1.102–1.520) | yes, all 7 rounds |
| Term_US | released | 50,000 | 3.172 (2.974–3.682) | 0.985 (0.935–1.072) | yes, all 7 rounds |
| Term_US | higher | 50,000 | 2.588 (2.376–2.918) | 0.810 (0.767–0.891) | yes, all 7 rounds |
| ULB_UK | released | 50,000 | 3.027 (2.829–3.170) | 0.975 (0.894–1.028) | yes, all 7 rounds |
| ULB_UK | higher | 50,000 | 2.568 (2.497–2.727) | 0.819 (0.790–0.899) | yes, all 7 rounds |

In every run:
- every value equals live modelx's for the committed point it copies;
- the 4-worker values equal the 1-worker values exactly, and every repeat of a run gives the same values;
- no worker raised and nothing crashed.

Wall times come from one shared 4-core cloud container and are given only as measured.

## Reproduction

- **Released models:** lifelib-products main `4de4d352`.
- **SE texts, `c^` of each compile step:**
  - Term_US `abfb36e`, ULB_UK `40029f9`, CI_UK `e0f9909`, WholeLife_US `e9c5427`, Term_UK `efd3f12`;
  - SPIA_US `4eedea4`, WOL_UK `6f99495`, UL_US `f77b290`, IP_UK `c2fa96d`, PA_UK `aeab5f4`;
  - ULSG_US `19e3bf4`, WP_UK `d49985a`, VUL_US `bc8ce29`, DIA_US `a186a7c`, IUL_US `c2a958f`;
  - FIA_US `72a94fb`, VA_US `fb8c527`, RILA_US `7cf4074`, MYGA_US `4641cce`.
- **Adjusted `X_S` models:** `alexeybaran/lifelib` `04d69dbb`.
- **Harness:** `sech/harness/` (`sech.py`; `threads.py` and `book.py` for section 6).
- **Machine:** a 4-core 2.30 GHz cloud container, free-threaded CPython 3.14 with the GIL off.
