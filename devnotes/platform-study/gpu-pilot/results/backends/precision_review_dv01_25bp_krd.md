# Record: review of the 25 bp double set under the key-rate (KRD) rule (cancelled)

The owner replaced the KRD rule with "0.5% DV01 and CS01 precision at t=0, ignore KRDs" while this review ran. It
was stopped there. This is what had been measured (reference interpreter, mixed build, both books; ratio = worst /
limit, largest over books; the KRD rule's tests; the published set was then the 9 names below, score 0.298).

**All single under the KRD rule:** score 77.5, (c) per policy 77.5, cs01 per key 34.7, liability_pv 3.16.

**Each member made single alone** (ratio per test, largest over the two books):

| member single | lpv per policy | lpv total | (a) | (b) | (c) | (d) cs01 | with its formula exact, stored single |
|---|---|---|---|---|---|---|---|
| none (the 9) | 0.094 | 0.076 | 0.004 | 0.010 | 0.298 | 0.008 | |
| mkt_price | 0.208 | 0.151 | 0.014 | 0.055 | 3.04 | 0.643 | 3.89 (intrinsic) |
| mkt_base_price | 0.088 | 0.061 | 0.007 | 0.033 | 2.95 | 0.008 | 0.298 with mkt_rate exact (carrier) |
| pv_acc | 0.504 | 0.353 | 0.050 | 0.221 | 37.8 | 37.0 | 37.8 (intrinsic) |
| credit_rate | 2.85 | 2.43 | 0.070 | 0.092 | 38.5 | 0.010 | 0.298 with credit_rate_mth's ops double (carrier) |
| credit_rate_mth | 2.85 | 2.43 | 0.070 | 0.092 | 38.5 | 0.010 | 0.298 with av_pp's `1 + rate` in double (artefact) |
| av_pp | 0.389 | 0.125 | 0.007 | 0.020 | 3.02 | 0.008 | 3.02 (intrinsic) |
| pols_if_at_BEF_NB | 0.601 | 0.309 | 0.058 | 0.087 | 1.63 | 0.008 | 1.26 (intrinsic) |
| claim_pp_LAPSE | 0.096 | 0.081 | 0.005 | 0.008 | 0.678 | 0.008 | 0.298 with claims_LAPSE's product in double (carrier) |
| claims_LAPSE | 0.096 | 0.083 | 0.005 | 0.009 | 2.22 | 0.008 | 2.22 (intrinsic) |

- **Pairs:** all 36 pairs of the 9 fail, (c) binding in every one (logged; smallest 1.22, pols_if_at_BEF_NB with
  claim_pp_LAPSE). The groups: market prices 2.83; credited rates 38.5; claims pair 2.22.
- **Carriers.** Three members never change a value when made double (each holds a single value: data or a copy).
  They only make an operation that reads them double, under the spec's rule that an operation is double only if
  an operand is:
  - claim_pp_LAPSE: the product in claims_LAPSE;
  - credit_rate: `1 + credit_rate` in credit_rate_mth;
  - mkt_base_price: the forward-rate ratio and power in mkt_rate.

  With a rule that a double cell evaluates its own formula in double, the set falls to 7 (score 0.314): mkt_price,
  mkt_base_price, pv_acc, credit_rate_mth, av_pp, pols_if_at_BEF_NB, claims_LAPSE.
- **Artefact.** credit_rate_mth: `(1 + i) ** (1/12) - 1` and `x * (1 + rate)` in single. Stable forms:
  `expm1(log1p(i)/12)` and `x + x * rate`.
- **Test driver.** Test (c) on the shipped book drives every member. The binding value is always policy 10 at
  close -1. Its key rates (+84.8, -118.7, +42.4, -16.0, ...) cancel to a total DV01 of -0.76 on a liability of
  108,088, so the floor (1.27) asks for errors of 1.2e-8 of the liability, below single precision's unit.
  - Without policy 10, all single passes (c) at 3.9e-4.
  - With the policy's gross DV01 (sum of |key rates|) as the scale, all single gives 3.6e-4.
- **The JAX case** (policy 7, close 11, key 0: 4.70206 against 4.70780) scores 5.74e-3 / 756.6 (the policy's total
  DV01) = 7.6e-6 under the owner's per-policy rule, ratio 0.0076. JAX's check judged it on its own value.
- **Cost of the 9:** 29.7% of floating operations double. Per item-month: 3.9 double pow and 4.9 double divisions.
