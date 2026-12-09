| Model | Formulas | Nodes reached (stage arguments specialised) | Reads at a month computed from data | Reads of the future (t+k) | Calls with a data-computed argument | Calls with a loop index | Same-month cycles: number, sizes |
|---|---|---|---|---|---|---|---|
| CI_UK_SEC | 80 | 78 | 18 | 0 | 0 | 1 | 0: [] |
| IP_UK_SEC | 89 | 72 | 20 | 0 | 2 | 5 | 0: [] |
| PA_UK_SEC | 100 | 96 | 21 | 3 | 11 | 2 | 2: [2, 1] |
| Term_UK_SEC | 91 | 88 | 18 | 0 | 3 | 1 | 0: [] |
| ULB_UK_SEC | 89 | 68 | 22 | 0 | 3 | 0 | 0: [] |
| WOL_UK_SEC | 85 | 76 | 32 | 0 | 6 | 0 | 0: [] |
| WP_UK_SEC | 124 | 114 | 39 | 0 | 13 | 0 | 0: [] |

WP_UK_SEC
  reads at a computed month: [('asset_share_py', 'asset_share'), ('bonus_rate', 'bonus_rate'), ('bonus_rate', 'bonus_supportable'), ('fund_exhaust_mth', 'units'), ('guar_benefit_pp_py', 'guar_benefit_pp'), ('guar_charge_cum_pp_py', 'guar_charge_cum_pp'), ('pols_if_py', 'mort_rate_mth'), ('pols_if_py', 'pols_if_at'), ('pols_if_py', 'pols_new_biz'), ('pols_if_py', 'surr_rate_mth'), ('result_cf', 'asset_share'), ('result_cf', 'claims')]
  future reads: []
  data-computed arguments: [('asset_share', 'asset_share_py'), ('guar_benefit_pp', 'guar_benefit_pp_py'), ('guar_benefit_refusal', 'guar_benefit_pp_py'), ('guar_charge_cum_pp', 'guar_charge_cum_pp_py'), ('guar_charge_cum_refusal', 'guar_charge_cum_pp_py'), ('guarantee_imminent', 'is_guarantee_year'), ('is_guarantee_date', 'is_guarantee_year'), ('pols_if_at', 'pols_if_py'), ('smoothed_payout', 'smoothed_payout_py'), ('unit_price', 'unit_price_py'), ('unit_price_refusal', 'unit_price_py'), ('units', 'units_py')]
