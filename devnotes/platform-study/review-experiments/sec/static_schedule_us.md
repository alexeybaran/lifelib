| Model | Formulas | Nodes reached (stage arguments specialised) | Reads at a month computed from data | Reads of the future (t+k) | Calls with a data-computed argument | Calls with a loop index | Same-month cycles: number, sizes |
|---|---|---|---|---|---|---|---|
| DIA_US_SEC | 154 | 138 | 19 | 1 | 21 | 9 | 1: [1] |
| MYGA_US_SEC | 160 | 145 | 28 | 0 | 4 | 0 | 0: [] |
| FIA_US_SEC | 200 | 166 | 47 | 0 | 8 | 0 | 1: [1] |
| ULSG_US_SEC | 165 | 138 | 31 | 1 | 7 | 0 | 0: [] |
| SPIA_US_SEC | 98 | 98 | 17 | 2 | 13 | 3 | 2: [1, 1] |
| IUL_US_SEC | 202 | 167 | 32 | 0 | 20 | 1 | 0: [] |
| RILA_US_SEC | 202 | 177 | 33 | 3 | 6 | 3 | 0: [] |
| Term_US_SEC | 64 | 54 | 14 | 0 | 5 | 0 | 0: [] |
| UL_US_SEC | 136 | 108 | 27 | 0 | 5 | 0 | 0: [] |
| VA_US_SEC | 241 | 212 | 46 | 0 | 18 | 5 | 1: [1] |
| VUL_US_SEC | 181 | 151 | 33 | 0 | 17 | 6 | 1: [8] |
| WholeLife_US_SEC | 118 | 106 | 25 | 0 | 10 | 0 | 0: [] |

FIA_US_SEC
  reads at a computed month: [('av_fixed_pp_year_open', 'av_fixed_pp'), ('av_fixed_pp_year_open', 'prem_to_av_pp'), ('av_pp_year_open', 'av_pp'), ('av_pp_year_open', 'prem_to_av_pp'), ('benefit_base_pp_at', 'benefit_base_pp'), ('lapse_moneyness_factor', 'av_pp'), ('lapse_moneyness_factor', 'benefit_base_pp'), ('lapse_rate', 'phase'), ('lapse_rate', 'phase_open'), ('lw_pp_at', 'lw_pp'), ('payout_rate_locked', 'payout_rate_locked'), ('phase_year_open', 'phase')]
  future reads: []
  data-computed arguments: [('index_return', 'index_level'), ('mort_rate', 'mort_rate_base_at'), ('mva_rate', 'mva_ref_yield'), ('payout_rate_locked', 'payout_rate_at'), ('rollup_rate', 'rollup_rate_py'), ('surr_charge_rate', 'surr_charge_rate_py'), ('vest_rate', 'vest_rate_py'), ('wd_scheduled_pp', 'wd_scheduled_at')]
  cycle of 1: ['pols_if_at BEF_DECR']

VA_US_SEC
  reads at a computed month: [('is_wd_year', 'is_wd_taken'), ('lapse_wd_factor', 'is_wd_year'), ('rb_prior_anniv_pp', 'rb_pp'), ('rb_prior_anniv_pp', 'rb_pp_at'), ('result_av', 'asset_charge_pp'), ('result_av', 'av_pp'), ('result_av', 'av_pp_at'), ('result_av', 'fee_glwb_pp'), ('result_av', 'fee_gmdb_pp'), ('result_av', 'fund_expense_pp'), ('result_av', 'maint_fee_pp'), ('result_av', 'sa_pp')]
  future reads: []
  data-computed arguments: [('asset_charge_pp', 'fund_expense_rate'), ('asset_charge_pp', 'inv_return_mth'), ('asset_charge_pp', 'sa_pp_at'), ('av_pp', 'sa_pp'), ('av_pp_at', 'sa_pp_at'), ('av_pp_init', 'sa_pp_init'), ('gawa_pct_fixed', 'gawa_pct_at_age'), ('gawa_pp_at', 'gawa_pct_at_age'), ('is_wd_year', 't_of_month'), ('mort_rate', 'mort_rate_base_at'), ('phi_glwb', 'phi_glwb_vix'), ('phi_glwb_vix', 'phi_glwb_vix')]
  cycle of 1: ['phi_glwb_vix <data>']
