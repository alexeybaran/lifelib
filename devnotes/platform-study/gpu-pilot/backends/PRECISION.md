# Precision: single precision with a declared double set per model

**Owner's direction:** "Focus on single precision with verification that it gives sufficient precision of results,
potentially selective declaration of few double precision variables."

So every back end builds three variants of each form:
- `f64`: the reference; every floating value binary64;
- `f32`: every floating value binary32;
- `mixed`: binary32, except the model's **declared double set**.

Month and index arithmetic stay integer in all three. Partials and totals are binary64 in all three. The rules are
BACKEND-SPEC section 2a.

## The double sets

| model | `precision.double` | f32 passes? | mixed passes? |
|---|---|---|---|
| MYGA | `credit_rate`, `credit_rate_mth` | yes, but with a thin margin on (ii): 8.18e-6 against 1e-5 (factor 1.22; platforms measured 9.43e-6) | yes: (ii) 2.99e-6, factor 3.3 |
| ULSG | `sg_rate_mth` | **no**: shadow account `sg_pp` 4.82e-3 of the policy's largest value (limit 1e-3) | yes: 1.29e-4 (factor 7.8; worst margin over all tests: (ii) 2.98e-6, factor 3.4) |
| VA | none | yes: worst margin (ii) 4.39e-6, factor 2.3 | yes (same as f32) |
| DV01 at 25 bp (scored) | 9 names, below | **no** | yes: factor 3.4 |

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

## DV01 (stage 2): f32 alone, for reference

The double set of DV01 is the platform agents' to find. As a reference point, the interpreter's f32 on the shipped
book fails DV01's test (`precision_check.py dv01`):

| test | worst | limit |
|---|---|---|
| liability_pv per policy (relative) | 3.10e-5 | 1e-5 |
| liability_pv book totals (relative) | 2.09e-6 | 1e-5 (passes) |
| dv01 per close and key (relative to the book total) | 7.33e-2 | 1e-3 |
| cs01 per close and key (relative to the book total) | 3.05e-1 | 1e-3 |
| dv01 per policy (of \|liability_pv\| × 1 bp) | 1.03e-1 | 1e-3 |

A sensitivity to a one-basis-point shock is a difference of two present values that agree to about 4 to 6
significant digits, which is all binary32 holds (method note, rule 3). Candidates to try first (not
measured): the present-value accumulator (`pv_acc`), the discounting (`mkt_price`, `mkt_rate`), then the account and
in-force chains that feed the cash flows.


## DV01 at 25 bp (`dv01_25bp`, scored): the published set

Owner:
> "DV01 can be measured using larger shocks. Let's say 25bps. Also, 0.1% DV01 error is acceptable."
> "KRDs tolerance should be 0.1% of total DV01."

The thresholds (`precision/thresholds.json`, `dv01`) are below. The model outputs only key-rate DV01s (3 closes ×
12 keys), so a close's total DV01 is the sum of its 12 key-rate values.

| test | rule | f32 shipped | f32 twins1050 | mixed shipped | mixed twins1050 |
|---|---|---|---|---|---|
| liability_pv per policy | rel ≤ 1e-5 | 3.16e-05 FAIL | 3.16e-05 FAIL | 9.41e-07 | 9.41e-07 |
| liability_pv book totals | rel ≤ 1e-5 | 2.58e-06 | 2.45e-05 FAIL | 1.35e-07 | 7.64e-07 |
| (a) key-rate dv01 | \|error\| ≤ 1e-3 × \|close total DV01\| | 7.00e-05 | 9.14e-05 | 3.00e-06 | 3.97e-06 |
| (b) close total DV01 | rel ≤ 1e-3 | 2.23e-04 | 3.44e-04 | 7.09e-06 | 1.02e-05 |
| (c) per policy, as (a) with the policy's total (floored at 1e-3 of the book's largest) | ≤ 1e-3 | 7.75e-02 FAIL | 1.43e-04 | 2.98e-04 | 6.65e-06 |
| (d) cs01 per close and key | rel ≤ 1e-3 | 1.23e-02 FAIL | 3.47e-02 FAIL | 1.55e-06 | 8.19e-06 |

Full output: `results/backends/precision_dv01_25bp.txt`.

**All-single fails:** per-policy key rates (shipped book), cs01 and liability_pv. The book-level key-rate rules
(a) and (b) pass with margin.

**Published set** (`schedule/dv01_25bp.json` `precision.double`, both levels; `models/dv01/precision_dv01_25bp.json`):

`mkt_price, mkt_base_price, pv_acc, credit_rate, credit_rate_mth, av_pp, pols_if_at_BEF_NB, claim_pp_LAPSE, claims_LAPSE`

- **Score** (the largest worst/limit over all tests and both books): **0.298**, a margin factor of **3.4**. The
  binding test is (c), per policy, on the shipped book.
- **Margin note per member** (the score with that member single; above 1 fails):

| member | score without it | what it is |
|---|---|---|
| credit_rate | 38.5 | crediting rate, from the shocked market rate (rule 1 with credit_rate_mth) |
| credit_rate_mth | 38.5 | (1 + credit_rate) ** (1/12) − 1: cancellation (rule 1) |
| pv_acc | 37.8 | the present-value accumulator (rule 4) |
| mkt_price | 3.04 | shocked curve prices (rule 3) |
| av_pp | 3.02 | account value, compounding (rule 2) |
| mkt_base_price | 2.95 | base curve prices (rule 3) |
| claims_LAPSE | 2.22 | lapse claims: base minus shocked differ by little (rule 3) |
| pols_if_at_BEF_NB | 1.63 | in-force carried between months (rule 2) |
| claim_pp_LAPSE | 0.68 | lapse benefit per policy (rule 3; fails the margin target, not the test) |

**How it was found** (reference interpreter, both books per trial, four trials in parallel; log in
`results/backends/precision_search_dv01_25bp.json`):
1. Starting points:

   | set | score |
   |---|---|
   | empty (f32) | 77.5 |
   | {pv_acc, mkt_price, mkt_base_price} | 45.6 |
   | the 11 of the first answer | 1.45 (fails (c)) |
   | the platforms' 21 names at 1 bp | 0.060 |

2. Drop-one from the 21 (21 trials). Then members were removed greedily in order of least effect while the score
   stayed ≤ 0.5. That gave 12 names at 0.457.
3. A second drop-one round showed the score is **not monotone**: dropping `claims_ALL` *lowered* it to 0.298. Then
   `lapse_rate_mth` and `net_cf` could go too, at 0.298.
4. Drop-one of the 9 confirms every member is needed for the margin target (all above 0.5).

The set is locally minimal for a factor-2 margin. It is not proven to be the smallest.

**Cost:** mixed with this set runs 46.7 double operations per policy- or item-month, **29.7% of all floating
operations** (shipped book). On a GPU whose double rate is 1/64 of single (the RTX 3070), that may leave little of
single precision's speed. The platforms' timings will show it.

**25 bp against 1 bp** (`results/backends/dv01_25bp_vs_1bp.md`): dv01 ÷ 25 at 25 bp is 0.6% to 1.3% below dv01 at
1 bp per close (sum over keys), and cs01 0.6% to 0.7% below. That is the curvature over the larger shock. Per key,
the largest difference (33%) is on a small value: close 11, key 6, 1.53 at 1 bp against 1.03 per bp at 25 bp.
