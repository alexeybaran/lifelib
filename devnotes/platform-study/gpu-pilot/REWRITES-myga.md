# myga: what the converter rewrote

The converter (looptool/stable_forms.py, on by default; `"stable_forms": false` in the model's configuration, or `--no-stable-forms` on the exporters, turns it off) writes these forms instead of the ones in the formulas. Each is an identity in exact arithmetic: the model's formulas are unchanged, and float64 results move by a few units in the last place (the checkers pass). They remove the forms that lose digits in float32 (a number near 1 formed, then the 1 removed; owner's decision after the precision study, precision-study/PRECISION-STUDY.md section 2.1).

In the text below References and bound parameters are already replaced by their values (as the converter sees the formula), and `1/12` is `0.08333333333333333`.

| rewrite | sites |
|---|---|
| growth: `A * (1 + r) -> A + A * r` | 2 |
| stable_decrement: `1 - (1 - q) ** c -> -expm1(c * log1p(-q))` | 2 |
| stable_rate: `(1 + x) ** c - 1 -> expm1(c * log1p(x))` | 2 |
| survival: `A * (1 - q) -> A - A * q` | 9 |
| **all** | **15** |

## Sites

| cell | rewrite | original | emitted |
|---|---|---|---|
| av_pp | growth | `(opening + prem_to_av_pp(t) - wd_pp(t)) * (1.0 + credit_rate_mth(t))` | `opening + prem_to_av_pp(t) - wd_pp(t) + (opening + prem_to_av_pp(t) - wd_pp(t)) * credit_rate_mth(t)` |
| credit_rate_mth | stable_rate | `(1.0 + credit_rate(t)) ** 0.08333333333333333 - 1.0` | `expm1(0.08333333333333333 * log1p(credit_rate(t)))` |
| lapse_rate_mth | stable_decrement | `1.0 - (1.0 - lapse_rate(t)) ** 0.08333333333333333` | `-expm1(0.08333333333333333 * log1p(-lapse_rate(t)))` |
| mgsv_pp | growth | `(opening + prem_to_mgsv_pp(t) - mgsv_wd_deduct_pp(t) - mgsv_charge_pp(t)) * (1.0 + mgsv_rate_mth())` | `opening + prem_to_mgsv_pp(t) - mgsv_wd_deduct_pp(t) - mgsv_charge_pp(t) + (opening + prem_to_mgsv_pp(t) - mgsv_wd_deduct_pp(t) - mgsv_charge_pp(t)) * mgsv_rate_mth()` |
| mgsv_rate_mth | stable_rate | `(1.0 + mgsv_rate()) ** 0.08333333333333333 - 1.0` | `expm1(0.08333333333333333 * log1p(mgsv_rate()))` |
| mort_rate_mth | stable_decrement | `1.0 - (1.0 - mort_rate(t)) ** 0.08333333333333333` | `-expm1(0.08333333333333333 * log1p(-mort_rate(t)))` |
| pols_if_at_AFT_DECR | survival | `pols * (1.0 - annuitization_rate(t))` | `pols - pols * annuitization_rate(t)` |
| pols_if_at_AFT_DECR | survival | `pols * (1.0 - mort_rate_mth(t))` | `pols - pols * mort_rate_mth(t)` |
| pols_if_at_AFT_DECR | survival | `pols * (1.0 - lapse_rate_mth(t))` | `pols - pols * lapse_rate_mth(t)` |
| pols_if_at_BEF_LAPSE | survival | `pols * (1.0 - annuitization_rate(t))` | `pols - pols * annuitization_rate(t)` |
| pols_if_at_BEF_LAPSE | survival | `pols * (1.0 - mort_rate_mth(t))` | `pols - pols * mort_rate_mth(t)` |
| pols_if_at_BEF_MORT | survival | `pols * (1.0 - annuitization_rate(t))` | `pols - pols * annuitization_rate(t)` |
| pols_if_at_BEF_NB | survival | `(pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * (1.0 - annuitization_rate(t - 1))` | `pols_if_at(t - 1, 0) + pols_new_biz(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * annuitization_rate(t - 1)` |
| pols_if_at_BEF_NB | survival | `(pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * (1.0 - annuitization_rate(t - 1)) * (1.0 - mort_rate_mth(t - 1))` | `pols_if_at(t - 1, 0) + pols_new_biz(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * annuitization_rate(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * annuitization_rate(t - 1)) * mort_rate_mth(t - 1)` |
| pols_if_at_BEF_NB | survival | `(pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * (1.0 - annuitization_rate(t - 1)) * (1.0 - mort_rate_mth(t - 1)) * (1.0 - lapse_rate_mth(t - 1))` | `pols_if_at(t - 1, 0) + pols_new_biz(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * annuitization_rate(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * annuitization_rate(t - 1)) * mort_rate_mth(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * annuitization_rate(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * annuitization_rate(t - 1)) * mort_rate_mth(t - 1)) * lapse_rate_mth(t - 1)` |
