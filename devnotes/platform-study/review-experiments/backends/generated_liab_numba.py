def scenario(T, av0, guar, sc0, qx, lapse0, rate, out):
    n = av0.shape[0]
    av_pp_cur = np.zeros(n); av_pp_prev = np.zeros(n)
    mort_rate_cur = np.zeros(n); mort_rate_prev = np.zeros(n)
    pols_if_cur = np.zeros(n); pols_if_prev = np.zeros(n)
    sc_months_cur = np.zeros(n); sc_months_prev = np.zeros(n)
    t = 0
    discount_c = 1.0
    inflation_c = 1.0
    pv_cf_c = 0.0
    for i in range(n):
        av_pp_c = av0[i]
        av_pp_cur[i] = av_pp_c
        mort_rate_c = qx[i]
        mort_rate_cur[i] = mort_rate_c
        pols_if_c = 1.0
        pols_if_cur[i] = pols_if_c
        sc_months_c = sc0[i]
        sc_months_cur[i] = sc_months_c
    av_pp_prev, av_pp_cur = av_pp_cur, av_pp_prev
    discount_p = discount_c
    inflation_p = inflation_c
    mort_rate_prev, mort_rate_cur = mort_rate_cur, mort_rate_prev
    pols_if_prev, pols_if_cur = pols_if_cur, pols_if_prev
    pv_cf_p = pv_cf_c
    sc_months_prev, sc_months_cur = sc_months_cur, sc_months_prev
    for t in range(1, T + 1):
        inflation_c = (inflation_p * 1.0016515813019202)
        discount_c = (discount_p / (1.0 + (rate[t] / 12.0)))
        total_cf_sum0 = 0.0
        account_value_sum1 = 0.0
        for i in range(n):
            mort_rate_c = (mort_rate_prev[i] * 1.001)
            mort_rate_cur[i] = mort_rate_c
            sc_months_c = fmax((sc_months_prev[i] - 1.0), 0.0)
            sc_months_cur[i] = sc_months_c
            sc_rate_c = ((0.07 * sc_months_c) / 84.0)
            cred_rate_c = fmax(guar[i], (rate[t] - 0.015))
            lapse_rate_c = (fmin((lapse0[i] * (1.0 + (20.0 * fmax(((rate[t] - cred_rate_c) - sc_rate_c), 0.0)))), 1.0) / 12.0)
            deaths_c = (pols_if_prev[i] * mort_rate_c)
            lapses_c = ((pols_if_prev[i] - deaths_c) * lapse_rate_c)
            pols_if_c = ((pols_if_prev[i] - deaths_c) - lapses_c)
            pols_if_cur[i] = pols_if_c
            interest_c = ((av_pp_prev[i] * cred_rate_c) / 12.0)
            av_pp_c = (av_pp_prev[i] + interest_c)
            av_pp_cur[i] = av_pp_c
            death_benefit_c = (deaths_c * av_pp_c)
            surrender_benefit_c = ((lapses_c * av_pp_c) * (1.0 - sc_rate_c))
            expense_c = ((pols_if_prev[i] * 5.0) * inflation_c)
            net_cf_c = ((death_benefit_c + surrender_benefit_c) + expense_c)
            total_cf_sum0 += net_cf_c
            account_value_sum1 += (pols_if_c * av_pp_c)
        total_cf_c = total_cf_sum0
        account_value_c = account_value_sum1
        pv_cf_c = (pv_cf_p + (total_cf_c * discount_c))
        out[0, t - 1] = total_cf_c
        out[1, t - 1] = pv_cf_c
        av_pp_prev, av_pp_cur = av_pp_cur, av_pp_prev
        discount_p = discount_c
        inflation_p = inflation_c
        mort_rate_prev, mort_rate_cur = mort_rate_cur, mort_rate_prev
        pols_if_prev, pols_if_cur = pols_if_cur, pols_if_prev
        pv_cf_p = pv_cf_c
        sc_months_prev, sc_months_cur = sc_months_cur, sc_months_prev
