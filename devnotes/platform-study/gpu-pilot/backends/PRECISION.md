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
| MYGA | none | yes | yes (same as f32) |
| ULSG | `sg_rate_mth` | **no**: shadow account `sg_pp` 4.82e-3 of the policy's largest value (limit 1e-3) | yes: 1.29e-4 |
| VA | none | yes | yes (same as f32) |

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


## DV01 at 25 bp (`dv01_25bp`, scored): a first answer for the agents

Owner: "DV01 can be measured using larger shocks. Let's say 25bps. Also, 0.1% DV01 error is acceptable."
Thresholds (`precision/thresholds.json`, `dv01`):
- liability_pv per policy and book total: 1e-5;
- dv01 and cs01 per close and key (book totals): 1e-3 relative;
- dv01 per policy: 1e-3 of its own value, floored at 1e-3 of the book's largest |dv01_i| for that close and key.

cs01 per policy is not among the outputs.

All the results below are from the reference interpreter against its own float64 at 25 bp.

| variant | book | liability_pv per policy | liability_pv total | dv01 per close/key | cs01 per close/key | dv01 per policy | result |
|---|---|---|---|---|---|---|---|
| f32 | shipped | 3.16e-5 | 2.58e-6 | 8.35e-3 | 1.23e-2 | 6.52e-1 | FAIL |
| f32 | twins1050 | 3.16e-5 | 2.45e-5 | 3.05e-2 | 3.47e-2 | 1.20 | FAIL |
| mixed, 11 doubles (below) | shipped | 8.54e-7 | 1.42e-7 | 9.00e-5 | 1.52e-6 | 9.22e-4 | PASS |
| mixed, 11 doubles | twins1050 | 8.54e-7 | 6.44e-7 | 5.11e-4 | 8.19e-6 | 9.22e-4 | PASS |

**All-single fails at 25 bp too,** but 10 to 30 times less badly than at 1 bp: dv01 per key 8.4e-3 to 3.1e-2,
against 7.3e-2 at 1 bp.

**The coordinator's candidates first** (shipped book):

| double set | result |
|---|---|
| {pv_acc} | cs01 2.2e-4 (passes), dv01 1.9e-3 (fails) |
| {pv_acc, mkt_price} | cs01 3.7e-6; dv01 still 2.0e-3; liability_pv per policy 3.4e-5 |
| {pv_acc, mkt_price, mkt_base_price} | the same |
| {… + mkt_rate, mkt_esg} | the same |

So the discounting fixes cs01, but dv01 needs the **cash flows** in double.

**Proposed double set** (`schedule/dv01_25bp.json` `precision.double`, both levels; `models/dv01/precision_dv01_25bp.json`):

`mkt_price, mkt_base_price, credit_rate, credit_rate_mth, av_pp, pols_if_at_BEF_NB, pols_if_at_BEF_LAPSE, claims_LAPSE, claims_ALL, net_cf, pv_acc`

Why these, by rules 2 to 4 of the method note:
- **Discounting:** the curve prices (rule 3) and the PV accumulator (rule 4).
- **Compounding balances and the decrement chain:** the account value and its crediting rate, and in-force before
  and after lapse (rule 2). The dynamic lapse responds to the shocked market rate through them.
- **Lapse and total claims, and the net cash flow:** differences of large numbers between the base and the shocked
  curves (rule 3).

In the valuation level, 98 of the 410 floating nodes (24%) are double.

**How it was found:**
- group pruning from all 83 floating variables of both levels (73 trials, shipped book), confirmed on twins1050;
- log in `results/backends/precision_search_dv01_25bp.json`.

The set is **locally minimal**: dropping any one member fails. It is not proven to be the smallest. The tightest
test is dv01 per policy, at 9.2e-4 against 1e-3. This is a first answer: each agent confirms it on its own build,
since its rounding, libm and summation order differ.

The 21-name set the platforms found at 1 bp was not available to me. The search started from all variables
instead.

**25 bp against 1 bp** (`results/backends/dv01_25bp_vs_1bp.md`). dv01 ÷ 25 at 25 bp is 0.6% to 1.3% below dv01
at 1 bp per close (sum over keys), and cs01 0.6% to 0.7% below. That is the curvature over the larger shock. Per
key, the largest difference (33%) is on a small value: close 11, key 6, 1.53 at 1 bp against 1.03 per bp at 25 bp.
