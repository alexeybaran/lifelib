# va: what the converter rewrote

The converter (looptool/stable_forms.py, on by default; `"stable_forms": false` in the model's configuration, or `--no-stable-forms` on the exporters, turns it off) writes these forms instead of the ones in the formulas. Each is an identity in exact arithmetic: the model's formulas are unchanged, and float64 results move by a few units in the last place (the checkers pass). They remove the forms that lose digits in float32 (a number near 1 formed, then the 1 removed; owner's decision after the precision study, precision-study/PRECISION-STUDY.md section 2.1).

In the text below References and bound parameters are already replaced by their values (as the converter sees the formula), and `1/12` is `0.08333333333333333`.

| rewrite | sites |
|---|---|
| growth: `A * (1 + r) -> A + A * r` | 20 |
| stable_decrement: `1 - (1 - q) ** c -> -expm1(c * log1p(-q))` | 2 |
| survival: `A * (1 - q) -> A - A * q` | 6 |
| **all** | **28** |

## Sites

| cell | rewrite | original | emitted |
|---|---|---|---|
| asset_charge_pp | growth | `sa_pos_at(t, 0, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 0, 6) + sa_pos_at(t, 0, 6) * inv_return_mth(t, i)` |
| asset_charge_pp | growth | `sa_pos_at(t, 1, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 1, 6) + sa_pos_at(t, 1, 6) * inv_return_mth(t, i)` |
| asset_charge_pp | growth | `sa_pos_at(t, 2, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 2, 6) + sa_pos_at(t, 2, 6) * inv_return_mth(t, i)` |
| asset_charge_pp | growth | `sa_pos_at(t, 3, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 3, 6) + sa_pos_at(t, 3, 6) * inv_return_mth(t, i)` |
| asset_charge_pp | growth | `sa_pos_at(t, 4, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 4, 6) + sa_pos_at(t, 4, 6) * inv_return_mth(t, i)` |
| asset_charge_pp | growth | `sa_pos_at(t, 5, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 5, 6) + sa_pos_at(t, 5, 6) * inv_return_mth(t, i)` |
| asset_charge_pp | growth | `sa_pos_at(t, 6, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 6, 6) + sa_pos_at(t, 6, 6) * inv_return_mth(t, i)` |
| asset_charge_pp | growth | `sa_pos_at(t, 7, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 7, 6) + sa_pos_at(t, 7, 6) * inv_return_mth(t, i)` |
| asset_charge_pp | growth | `sa_pos_at(t, 8, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 8, 6) + sa_pos_at(t, 8, 6) * inv_return_mth(t, i)` |
| fund_expense_pp | growth | `sa_pos_at(t, 0, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 0, 6) + sa_pos_at(t, 0, 6) * inv_return_mth(t, i)` |
| fund_expense_pp | growth | `sa_pos_at(t, 1, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 1, 6) + sa_pos_at(t, 1, 6) * inv_return_mth(t, i)` |
| fund_expense_pp | growth | `sa_pos_at(t, 2, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 2, 6) + sa_pos_at(t, 2, 6) * inv_return_mth(t, i)` |
| fund_expense_pp | growth | `sa_pos_at(t, 3, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 3, 6) + sa_pos_at(t, 3, 6) * inv_return_mth(t, i)` |
| fund_expense_pp | growth | `sa_pos_at(t, 4, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 4, 6) + sa_pos_at(t, 4, 6) * inv_return_mth(t, i)` |
| fund_expense_pp | growth | `sa_pos_at(t, 5, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 5, 6) + sa_pos_at(t, 5, 6) * inv_return_mth(t, i)` |
| fund_expense_pp | growth | `sa_pos_at(t, 6, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 6, 6) + sa_pos_at(t, 6, 6) * inv_return_mth(t, i)` |
| fund_expense_pp | growth | `sa_pos_at(t, 7, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 7, 6) + sa_pos_at(t, 7, 6) * inv_return_mth(t, i)` |
| fund_expense_pp | growth | `sa_pos_at(t, 8, 6) * (1.0 + inv_return_mth(t, i))` | `sa_pos_at(t, 8, 6) + sa_pos_at(t, 8, 6) * inv_return_mth(t, i)` |
| lapse_rate_mth | stable_decrement | `1.0 - (1.0 - lapse_rate(t)) ** 0.08333333333333333` | `-expm1(0.08333333333333333 * log1p(-lapse_rate(t)))` |
| mort_rate_mth | stable_decrement | `1.0 - (1.0 - mort_rate(t)) ** 0.08333333333333333` | `-expm1(0.08333333333333333 * log1p(-mort_rate(t)))` |
| pols_if_at_AFT_DECR | survival | `pols_if_at(t, 1) * (1.0 - mort_rate_mth(t))` | `pols_if_at(t, 1) - pols_if_at(t, 1) * mort_rate_mth(t)` |
| pols_if_at_AFT_DECR | survival | `pols * (1.0 - lapse_rate_mth(t))` | `pols - pols * lapse_rate_mth(t)` |
| pols_if_at_BEF_LAPSE | survival | `pols_if_at(t, 1) * (1.0 - mort_rate_mth(t))` | `pols_if_at(t, 1) - pols_if_at(t, 1) * mort_rate_mth(t)` |
| pols_if_at_BEF_NB | survival | `(pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * (1.0 - mort_rate_mth(t - 1))` | `pols_if_at(t - 1, 0) + pols_new_biz(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * mort_rate_mth(t - 1)` |
| pols_if_at_BEF_NB | survival | `(pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * (1.0 - mort_rate_mth(t - 1)) * (1.0 - lapse_rate_mth(t - 1))` | `pols_if_at(t - 1, 0) + pols_new_biz(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * mort_rate_mth(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1) - (pols_if_at(t - 1, 0) + pols_new_biz(t - 1)) * mort_rate_mth(t - 1)) * lapse_rate_mth(t - 1)` |
| prem_to_av_pp | survival | `premium_pp(t) * (1.0 - premium_tax_rate())` | `premium_pp(t) - premium_pp(t) * premium_tax_rate()` |
| rb_pp | growth | `r * (1.0 + rollup_rate(t))` | `r + r * rollup_rate(t)` |
| unit_growth_any | growth | `(1.0 + inv_return_mth(t, i)) * (1.0 - fund_expense_rate(i) / 12.0)` | `1.0 - fund_expense_rate(i) / 12.0 + (1.0 - fund_expense_rate(i) / 12.0) * inv_return_mth(t, i)` |
