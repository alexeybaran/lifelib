# ulsg: what the converter rewrote

The converter (looptool/stable_forms.py, on by default; `"stable_forms": false` in the model's configuration, or `--no-stable-forms` on the exporters, turns it off) writes these forms instead of the ones in the formulas. Each is an identity in exact arithmetic: the model's formulas are unchanged, and float64 results move by a few units in the last place (the checkers pass). They remove the forms that lose digits in float32 (a number near 1 formed, then the 1 removed; owner's decision after the precision study, precision-study/PRECISION-STUDY.md section 2.1).

In the text below References and bound parameters are already replaced by their values (as the converter sees the formula), and `1/12` is `0.08333333333333333`.

| rewrite | sites |
|---|---|
| fold: `an expression of literals (References included), with **, computed once in float64` | 4 |
| growth: `A * (1 + r) -> A + A * r` | 2 |
| stable_decrement: `1 - (1 - q) ** c -> -expm1(c * log1p(-q))` | 2 |
| stable_rate: `(1 + x) ** c - 1 -> expm1(c * log1p(x))` | 1 |
| survival: `A * (1 - q) -> A - A * q` | 5 |
| **all** | **14** |

## Sites

| cell | rewrite | original | emitted |
|---|---|---|---|
| guar_rate_mth | fold | `1.02 ** 0.08333333333333333 - 1` | `0.0016515813019202241` |
| inv_return_mth | stable_rate | `(1 + crediting_rate_ann(t)) ** 0.08333333333333333 - 1` | `expm1(0.08333333333333333 * log1p(crediting_rate_ann(t)))` |
| lapse_rate_mth | stable_decrement | `1 - (1 - lapse_rate(t)) ** 0.08333333333333333` | `-expm1(0.08333333333333333 * log1p(-lapse_rate(t)))` |
| loan_bal_pp | growth | `loan_bal_pp_at(t, 9) * (1 + loan_rate_mth())` | `loan_bal_pp_at(t, 9) + loan_bal_pp_at(t, 9) * loan_rate_mth()` |
| loan_bal_pp_at_BEF_INT | growth | `loan_bal_pp_at(t - 1, 9) * (1 + loan_rate_mth())` | `loan_bal_pp_at(t - 1, 9) + loan_bal_pp_at(t - 1, 9) * loan_rate_mth()` |
| loan_cr_rate_mth | fold | `1.03 ** 0.08333333333333333 - 1` | `0.0024662697723036864` |
| loan_rate_mth | fold | `1.05 ** 0.08333333333333333 - 1` | `0.0040741237836483535` |
| mort_improve_factor | survival | `mort_improve_factor(t - 12) * (1 - mort_improve_rate(t - 12))` | `mort_improve_factor(t - 12) - mort_improve_factor(t - 12) * mort_improve_rate(t - 12)` |
| mort_rate_mth | stable_decrement | `1 - (1 - mort_rate(t)) ** 0.08333333333333333` | `-expm1(0.08333333333333333 * log1p(-mort_rate(t)))` |
| pols_lapse | survival | `pols_if(t) * (1 - mort_rate_mth(t))` | `pols_if(t) - pols_if(t) * mort_rate_mth(t)` |
| pols_rop | survival | `pols_if(t) * (1 - mort_rate_mth(t))` | `pols_if(t) - pols_if(t) * mort_rate_mth(t)` |
| pols_rop | survival | `pols_if(t) * (1 - mort_rate_mth(t)) * (1 - lapse_rate_mth(t))` | `pols_if(t) - pols_if(t) * mort_rate_mth(t) - (pols_if(t) - pols_if(t) * mort_rate_mth(t)) * lapse_rate_mth(t)` |
| prem_to_av_pp | survival | `premium_pp(t) * (1 - load_prem_rate())` | `premium_pp(t) - premium_pp(t) * load_prem_rate()` |
| sg_rate_mth | fold | `1.055 ** 0.08333333333333333 - 1` | `0.004471698917043021` |
