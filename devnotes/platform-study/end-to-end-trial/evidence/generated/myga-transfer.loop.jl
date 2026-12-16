begin
    function report!(p, values, discrete, ids, i, row)
        NativeCells.reset!(p, row)
        ids[i] = point_id(p)
        h = proj_len(p)
        0 <= h <= size(values, 1) || error("invalid projection length")
        for t = 0:h - 1
            if p.recursive === nothing
                let policy = p, month = t
                    av_pp(policy, month)
                    interest_credited_pp(policy, month)
                    free_wd_avail(policy, month)
                    wd_free_pp(policy, month)
                    prem_accum_gmir_pp(policy, month)
                    mgsv_pp(policy, month)
                    pols_if_at(policy, month, policy.assumptions.BEF_NB)
                    pols_new_biz(policy, month)
                    annuitization_rate(policy, month)
                    mort_rate_mth(policy, month)
                    lapse_rate_mth(policy, month)
                end
            end
            values[t + 1, 1, i] = pols_if(p, t)
            values[t + 1, 2, i] = premiums(p, t)
            values[t + 1, 3, i] = withdrawals(p, t)
            values[t + 1, 4, i] = claims(p, t, p.assumptions.DEATH)
            values[t + 1, 5, i] = claims(p, t, p.assumptions.LAPSE)
            values[t + 1, 6, i] = claims(p, t, p.assumptions.ANNUITIZATION)
            values[t + 1, 7, i] = claims(p, t, p.assumptions.MATURITY)
            values[t + 1, 8, i] = commissions(p, t)
            values[t + 1, 9, i] = expenses(p, t)
            values[t + 1, 10, i] = premium_taxes(p, t)
            values[t + 1, 11, i] = net_cf(p, t)
            values[t + 1, 12, i] = av_pp(p, t)
            values[t + 1, 13, i] = mgsv_pp(p, t)
            values[t + 1, 14, i] = mva_pp(p, t)
            values[t + 1, 15, i] = surr_value_pp(p, t)
            values[t + 1, 16, i] = pols_lapse(p, t)
        end
    end
end