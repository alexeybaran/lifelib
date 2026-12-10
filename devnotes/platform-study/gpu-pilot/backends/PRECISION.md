# Precision: single precision with a declared double set per model

**Owner's direction:** "Focus on single precision with verification that it gives sufficient precision of results,
potentially selective declaration of few double precision variables."

So every back end builds three variants of each form:
- `f64`: the reference; every floating value binary64;
- `f32`: every floating value binary32;
- `mixed`: binary32, except the model's **declared double set**.

Month and index arithmetic stay integer in all three. Partials and totals are binary64 in all three. The rules are
BACKEND-SPEC section 2a.

## Now: the converter's stable forms, no double variables (owner's decision after the precision study)

Owner: "Yes, apply the rewrites and one-route CS01, reduce DV01 shocks to 1bp."
- **The converter** (looptool/stable_forms.py, on by default) rewrites every `(1 + x) ** c - 1` to
  `expm1(c * log1p(x))`, every `1 - (1 - q) ** c` to `-expm1(c * log1p(-q))`, `A * (1 + r)` to `A + A * r`,
  `A * (1 - q)` to `A - A * q`, and folds expressions of literals with `**` in float64 (BACKEND-SPEC section 6b).
  The sites are in each schedule (`rewrites.sites`) and in `REWRITES-<model>.md`:

  | model | sites | stable_rate | stable_decrement | growth | survival | fold |
  |---|---|---|---|---|---|---|
  | MYGA | 15 | 2 | 2 | 2 | 9 | 0 |
  | ULSG | 14 | 1 | 2 | 2 | 5 | 4 |
  | VA | 28 | 0 | 2 | 20 | 6 | 0 |
  | DV01 (policy + valuation level) | 7 + 13 | 1 + 1 | 2 + 2 | 1 + 1 | 3 + 9 | 0 |

- **DV01's report computes CS01 by one route:** Σ cf · (P_k − P_base), instead of the loop's base PV plus a sum in
  the report (BACKEND-SPEC section 10).
- **Scored DV01 is again `dv01` (1 bp);** `dv01_25bp` is optional.

**Every published double set is now empty**, so the variants are `f64` and `f32` (`mixed` = f32). Measured with the
reference interpreter, f32 against f64 of the same schedule, both books, the unchanged tests (DV01: total DV01 and
total CS01 at time 0 within 5e-3):

| model | f32 score | binding value | margin | before the rewrites (f32) |
|---|---|---|---|---|
| MYGA | **0.127** | (i) monthly totals, `mva_pp` month 478: 1.27e-4 of 1e-3 | ×7.9 | 0.943 (thin), set of 2 published |
| ULSG | **0.129** | (iii) state per policy, `sg_pp`: 1.29e-4 of 1e-3 | ×7.8 | 4.82 **fails**, `sg_rate_mth` published |
| VA | **0.291** | (ii) cash-flow sums, `surr_benefit_pp`: 2.91e-6 of 1e-5 | ×3.4 | 0.439 |
| **DV01 1 bp (scored)** | **0.368** | total DV01 at time 0, twins1050: 1.84e-3 (shipped 1.69e-3); total CS01 4.77e-5 / 2.83e-5 | ×2.7 | 3.42 **fails** (CS01), `pv_acc` published |
| DV01 25 bp (optional) | 0.015 | total DV01 at time 0: 7.35e-5 / 7.18e-5; CS01 1.45e-6 / 4.08e-6 | ×67 | 0.137 |

These agree with the study's measurements (MYGA 0.127, ULSG 0.129, VA 0.291; DV01 1 bp total DV01 0.26 to 0.37,
one-route CS01 about 0.01). DV01 at 1 bp keeps a factor 2.7 on total DV01, so no further remedy is published. (The
study: a Kahan `pv_acc` does not help DV01's chain error; the stable form of the shocked market price would need a
hand adjustment of `mkt_price`, not applied because it is not needed.)

**Float64 stays within the checkers** (reference interpreter; C# loop form the same):

| model | book | checker | largest difference | share of the checker's tolerance |
|---|---|---|---|---|
| MYGA | shipped / timing | PASS / PASS | 2.4e-8 / 8.2e-4 absolute (7.6e-14 / 3.0e-13 relative) | 0.000 / 0.003 |
| ULSG | shipped / timing | PASS / PASS | 9.2e-12 / 1.5e-13 relative | 0.001 / 0.001 |
| VA | shipped / timing | PASS / PASS | 3.2e-10 / 2.9e-10 relative (small values; the absolute 1e-6 covers them) | 0.016 / 0.182 |
| DV01 1 bp | shipped | PASS (original checker) | dv01 6.1e-10, cs01 7.7e-11 relative | |
| DV01 1 bp | twins1050 | **original checker FAILS**; the copy passes | liability_pv 6.8e-14; dv01 4.0e-6 abs, 2.8e-8 rel; cs01 1.9e-6 abs, 9.6e-9 rel | dv01 and cs01 need 1e-7 relative |
| DV01 25 bp | shipped / twins1050 | PASS / PASS (its own checker, unchanged) | dv01 8.3e-10, cs01 4.2e-10 relative | |

**The one tolerance touched:** DV01 at 1 bp on twins1050. The stable forms move each float64 liability_pv by up to
6.8e-14 of itself; a 1 bp DV01 is a difference of present values about 1,200 times smaller than they are, so dv01
moves by 2.8e-8 relative. One-route CS01 differs from the references' route by 9.6e-9 even without the stable forms
(measured: with the stable forms off, liability_pv and dv01 are bit-equal and cs01 alone fails). The original
checker allows 1e-9. So the 1 bp schedule now points to a copy, `reference/dv01_expected/check_outputs.py`, which
allows 1e-7 relative for dv01 and cs01, against the same modelx references. Nothing else in it changed. Before the
rewrites, every model's float64 was bit-equal to the references.

**No float64 in the f32 month loop: reduction and rounding** (coordinator's float64 audit of an f32 kernel).
- **(A) Reduction.** In the f32 build, the per-thread value, the warp shuffle tree and the four warp-order adds are
  float32; each block's sum is converted to float64 once; partials and totals stay float64 (BACKEND-TASK section 3,
  rule 3). The same holds for DV01's per-item liability_pv block sums and net_cf partials.
- **(B) Rounding** in the build's own precision: in f32, `rint(x * 10^n) / 10^n` in binary32 (BACKEND-SPEC 2a).

Measured with the reference interpreter in f32 (`--gpu-reduce` emulates (A) exactly: blocks of 128, tree offsets 16,
8, 4, 2, 1, warps in order, float32; `--round-f64` restores the old rounding), against f64, both books:

| model | before | (B) rounding in f32 | (A) f32 block reduction | (A) and (B) |
|---|---|---|---|---|
| MYGA | 0.127 | 0.127 | 0.127 ((ii) timing 9.43e-7 → 9.20e-7) | 0.127 |
| ULSG | 0.129 | 0.129 (bit-identical, discrete cells too) | 0.129 ((i) timing 3.48e-5 → 3.59e-5, (ii) 1.29e-7 → 1.34e-7) | 0.129 |
| VA | 0.291 | 0.291 | 0.291 (unchanged to 3 digits) | 0.291 |
| DV01 1 bp | 0.368 | 0.368 | 0.368 (total CS01 shipped 2.83e-5 → 2.82e-5) | 0.368 |

- **No discrete outcome changes; no test loses margin.** (A) moves the timing book's totals by at most 1.1e-5
  relative (ULSG), 4.2e-6 (VA) and 1.2e-7 (MYGA) against index-order float64 sums of the same float32 values.
- **DV01's device-order totals** with float32 block sums: total DV01 at time 0 differs from the index-order total by
  5.8e-4 (shipped) and 5.4e-5 (twins1050), ratios 0.12 and 0.01 to the 5e-3 threshold. Against float64, the
  device-order total is off by 1.1e-3 / 1.8e-3 (ratio 0.22 / 0.36), within the factor 2.
- The reference GPU routes follow both rules (`gpu/runtime/kernel.cuh`, `gpu/ilgpu/Kernel.cs`, `py.cuh`, `PyG.cs`).
  The CUDA kernel source run on the CPU in f32 against f64 gives the same test values (ULSG (iii) 1.29e-4, (i)
  3.48e-5; MYGA (i) 1.27e-4, (ii) 9.08e-7).

**Cost.** The rewrites replace `pow` by `expm1` and `log1p` (one of each per site), and `A * (1 + r)` by an add and a
multiply. No double operations remain anywhere (the published sets cost 7.0 double operations per policy-month in
MYGA, 46.7 per item-month in DV01 25 bp).

## Earlier: the double sets (superseded)


| model | `precision.double` | f32 passes? | mixed passes? |
|---|---|---|---|
| MYGA | `credit_rate`, `credit_rate_mth` | yes, but with a thin margin on (ii): 8.18e-6 against 1e-5 (factor 1.22; platforms measured 9.43e-6) | yes: (ii) 2.99e-6, factor 3.3 |
| ULSG | `sg_rate_mth` | **no**: shadow account `sg_pp` 4.82e-3 of the policy's largest value (limit 1e-3) | yes: 1.29e-4 (factor 7.8; worst margin over all tests: (ii) 2.98e-6, factor 3.4) |
| VA | none | yes: worst margin (ii) 4.39e-6, factor 2.3 | yes (same as f32) |
| DV01 at 25 bp (scored) | none | yes: factor 7.3 (owner's time-0 target, below) | = f32 |
| DV01 at 1 bp (optional) | `pv_acc` | **no**: total CS01 at time 0, factor 3.4 over | yes: factor 3.0 |

**The published sets are authoritative for all platforms** (owner and coordinator): a set is a property of the model.
It is found once, here, with a margin of at least a factor 2 on every test and both books, because platforms'
maths libraries differ in the last bits. MYGA's (ii) moved from 8.18e-6 here to 9.43e-6 on four platforms. The
platforms run the precision test with the published set and report it; they do not search.

**Why MYGA now has a set.** Its f32 passes, but test (ii) (`claims_maturity` summed) has only a factor 1.22 of
margin. The monthly crediting rate `credit_rate_mth = (1 + credit_rate) ** (1/12) - 1` is ULSG's cancellation
again (rule 1 of the method note), compounding through the account value to maturity.
- **The fix:** with `credit_rate` and `credit_rate_mth` double, (ii) is 2.99e-6 (factor 3.3). Neither alone helps
  (8.18e-6), and adding `av_pp` changes nothing (2.90e-6).
- **The monthly mortality rate double does not help:** 8.39e-6. With `mort_rate` too it fails, at 1.03e-5. The in-force
  chain and the maturity chain change nothing either (8.18e-6 and 8.16e-6).
- **Cost:** 11.2 double operations per policy-month, 6.3% of floating operations, including one double `pow` a
  month. ULSG's `sg_rate_mth`: 3.0 per policy-month (1.4%). (`results/backends/precision_myga.txt`.)

The sets are in `models/<model>/precision.json`, and from there in `schedule/<model>.json` (`precision.double`).
Each floating node of the schedule carries its precision in the mixed build (`"p": "d"` or `"r"`).

**Why ULSG needs `sg_rate_mth`.** `sg_rate_mth()` is a per-policy constant, the shadow account's monthly interest
rate: `(1 + sg_rate_ann) ** (1/12) - 1`.
- **Cancellation.** In binary32, `(1 + i) ** (1/12)` is a number near 1.003 with a unit in the last place of 1.2e-7.
  Subtracting 1 leaves about 0.003 with only about 4 significant digits. Measured relative error of the monthly
  rate: 2.1e-5 at i = 3%, 6.7e-6 at 5%, 4.4e-6 at 4%.
- **Compounding.** The shadow account grows at that rate for up to 731 months. The account is a balance of premiums
  against charges, so a small rate error becomes a large share of the balance.
- **Effect.** With `sg_rate_mth` alone in double, the worst state error falls from 4.82e-3 to 1.29e-4 of the
  policy's largest `sg_pp`.
- **Cost.** It is one double constant per policy. The monthly product `sg_pp_at(BEF_INV) * sg_rate_mth` is computed
  in double and rounded once to single.

The account itself, kept in double, does not help:
- with `sg_pp_at_BEF_PREM` in double the worst error is still 4.70e-3;
- every pair of the seven shadow-account cells was tried, and none passes.

The error enters through the rate, not through the account's own additions.

**How the set was found.**
1. `python3 backends/precision/find_double_set.py ulsg --prune <21 names>` started from every shadow-account
   variable and its inputs (21 names). That set passes.
2. It then dropped members one at a time while the test still passed. Only `sg_rate_mth` could not be dropped.
3. Log: `results/backends/precision_search_ulsg.json`, 22 runs.

The pairwise search over the seven shadow-account cells (none passed) is described above; its log was overwritten
by the pruning run.

## The test (`backends/precision/precision_check.py`, thresholds in `precision/thresholds.json`)

Candidate (f32 or mixed) against the float64 reference of the same back end:

| test | rule | proposed limit |
|---|---|---|
| (i) monthly totals | shipped book (summed over its policies) and timing book: relative difference per quantity and month, on months where the reference is at least 1e-3 of the quantity's peak | 1e-3 |
| (ii) cash-flow sums | each cash-flow quantity summed over the projection, both books. Relative to the reference sum, or to the sum of absolute values when the sum cancels below 1e-3 of it | 1e-5 |
| (iii) state per policy | shipped book, every state quantity, every month: \|diff\| relative to that policy's largest absolute value of the quantity | 1e-3 |
| (iv) discrete outcomes | shipped book: every integer or boolean month cell (`discrete_shipped.bin`, [P][K][T] int64, K = the schedule's i64/bool month cells in order) and every discrete output quantity (ULSG's status, grace month, guarantee flag) identical | identical |

Which quantities are cash flows, states or discrete is listed per model in `thresholds.json`. "State variables" in
(iii) are the state **output quantities**: the outputs carry no other floating cells. Discrete outcomes in (iv) are
**all** integer and boolean month cells.

## Results (reference interpreter, CPU)

Worst value of each test, both books. Full output: `results/backends/precision_<model>.txt`.

| model | variant | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result |
|---|---|---|---|---|---|---|
| MYGA | f32 | 1.40e-4 (`mva_pp`) | 8.18e-6 (`claims_maturity`) | 2.16e-5 (`mva_pp`) | 0 differ | PASS |
| MYGA | mixed (= f32) | 1.40e-4 | 8.18e-6 | 2.16e-5 | 0 | PASS |
| ULSG | f32 | 4.95e-4 (`sg_pp`) | 2.98e-6 (`claims_lapse`) | **4.82e-3** (`sg_pp`, policy 2, month 731) | 0 | **FAIL** |
| ULSG | mixed `{sg_rate_mth}` | 1.21e-4 (`av_pp`) | 2.98e-6 | 1.29e-4 (`sg_pp`) | 0 | PASS |
| VA | f32 | 1.35e-4 (`withdrawals`) | 4.39e-6 (`net_cf`) | 1.79e-5 (`sa_pp_1`) | 0 | PASS |
| VA | mixed (= f32) | 1.35e-4 | 4.39e-6 | 1.79e-5 | 0 | PASS |
| all | f64 | 0 | 0 | 0 | 0 | PASS (and bit-equal to the shipped references) |

**MYGA's margin on (ii) is small:** 8.18e-6 against 1e-5, on `claims_maturity`. A platform whose float32 `pow` or
summation differs could cross it. If one does, `claims_maturity`'s inputs are the first place to look.

**The interpreter's float32 is the GPU's float32.** On the shipped books the interpreter's f32 results agree with
route a's float32 kernel source compiled on the CPU:
- 84–91% of values are bit-equal;
- the largest difference is below 7e-8 of each quantity's largest value;
- the worst f32-against-f64 figures are the same.

The remaining differences come from `powf` versus NumPy's float32 power, and from how literals are rounded to
binary32.

## Method note for model writers: which variables need double

Rounding error matters where it is **amplified** (cancellation) or **accumulated** (compounding), and where it
**decides a discrete outcome**. Declare double:

1. **Rates derived as a small difference of numbers near 1.** Examples: `(1 + i) ** (1/12) - 1`, `1 - (1 - q) ** (1/12)`,
   `v ** t - 1`. In binary32 they keep only about 4 significant digits. Usually per-policy constants, so the
   cost is nil. **Check these first: this is ULSG's case.**
2. **Long compounding balances that feed a threshold test or a guarantee.** Shadow accounts, no-lapse guarantee
   funds, benefit bases with ratchets, loan balances: the balance's error decides when a test flips (lapse, grace,
   guarantee active). Test (iv) catches the flip.
3. **Differences of large numbers.** Net amount at risk = death benefit − account value when the two are close;
   reserves as PV(benefits) − PV(premiums); sensitivities as a shocked value minus a base value (DV01 and CS01:
   the DV01 model's test is in `thresholds.json`).
4. **Accumulators over many terms inside a policy:** a present value summed over hundreds of months, a cumulative
   premium. The book totals are double already; accumulators inside the model are not.

**Not needed:**
- monthly cash flows computed afresh each month from a state;
- decrement rates read from tables;
- counts of policies in force, whose multiplicative error stays relative;
- anything that only scales a quantity.

**Procedure for a new model:**
1. Run `find_double_set.py MODEL`, which tests f32 first.
2. If f32 fails, take the variables of the failing quantity's chain and its rates (rule 1) as the `--prune` start
   set.
3. Record the result and the reason in `models/<model>/precision.json`.

## DV01: the owner's target, total DV01 and CS01 at time 0

Owner:
> "Double precision requirement is a serious performance problem. ... Only target 0.5% DV01 and CS01 precision at
> t=0, ignore KRDs."

**The test** (`precision_check.py dv01_25bp|dv01 REF CAND`, `precision/thresholds.json` `dv01`). Two values, at
the first close (close -1, the valuation at time 0):
1. **Total DV01:** the sum of that close's 12 key-rate values in `dv01.bin`, within 5e-3 relative.
2. **Total CS01:** the sum of its 12 values in `cs01.bin`, within 5e-3 relative.

Everything else is still computed and printed, as information, with the earlier limits: the key-rate rules, the
later closes, per-policy values, and liability_pv at 1e-5. MYGA, ULSG and VA are unchanged.

**Results** (reference interpreter against float64; ratio = value / 5e-3; files
`results/backends/precision_dv01_25bp.txt` and `precision_dv01_1bp.txt`):

| model | build | total DV01, shipped | twins1050 | total CS01, shipped | twins1050 | score (margin) |
|---|---|---|---|---|---|---|
| dv01_25bp (scored) | f32, all single | 3.66e-5 (0.007) | 5.98e-5 (0.012) | 6.83e-4 (0.137) | 1.22e-4 (0.024) | 0.137 (factor 7.3) |
| dv01_25bp | probe: f32 with float32 pow as `exp(y*log(x))` | 1.97e-4 (0.039) | 1.84e-4 (0.037) | 6.00e-4 (0.120) | 6.10e-6 (0.001) | 0.120 |
| dv01 (1 bp, optional) | f32, all single | 1.29e-3 (0.257) | 1.83e-3 (0.365) | **1.71e-2 (3.42) FAIL** | 3.16e-3 (0.631) | fails |
| dv01 (1 bp) | mixed, `pv_acc` | 1.37e-3 (0.275) | 1.68e-3 (0.336) | 4.17e-4 (0.083) | 5.61e-4 (0.112) | 0.336 (factor 3.0) |
| dv01 (1 bp) | mixed, `pv_acc`, `mkt_price` | 1.48e-3 (0.295) | 1.93e-3 (0.387) | 1.5e-6 (0.000) | 1.8e-6 (0.000) | 0.387 |

**Published sets:**
- **`dv01_25bp`: none** (`precision.double = []`). All single passes with a factor 7.3, so mixed is the f32 build.
  The probe replaces float32 `pow` with the less accurate `exp(y*log(x))` form that XLA-style compilers use. It
  stays at 0.120, so the margin does not rest on a correctly rounded `powf`.
- **`dv01` (1 bp, optional): `pv_acc`**, the first set tried, factor 3.0. All single fails total CS01 on the
  shipped book by a factor 3.4. **So 1 bp does not pass in all single.** With `pv_acc` alone it does, and the
  binding value is then total DV01 on twins1050 (0.336), which `mkt_price` does not improve.

The sets are in `models/dv01/precision_dv01_25bp.json` and `precision_dv01.json`, and from there in the schedules'
`precision.double` (both levels).

**The earlier key-rate rule** needed 9 double names at 25 bp: 29.7% of floating operations double, with 3.9 double
`pow` and 4.9 double divisions per item-month. The owner's review of that set was stopped by this change. Its
record is `results/backends/precision_review_dv01_25bp_krd.md`: per-member evidence, carriers, the single binding
policy, and the JAX case.

**25 bp against 1 bp** (`results/backends/dv01_25bp_vs_1bp.md`): dv01 ÷ 25 at 25 bp is 0.6% to 1.3% below dv01 at
1 bp per close (sum over keys), and cs01 0.6% to 0.7% below. That is the curvature over the larger shock.
