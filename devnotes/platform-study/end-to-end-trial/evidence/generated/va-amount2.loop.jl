begin
    function report!(p, values, discrete, ids, i, row)
        NativeCells.reset!(p, row)
        ids[i] = point_id(p)
        h = proj_len(p)
        0 <= h <= size(values, 1) || error("invalid projection length")
        for t = 0:h - 1
            if p.recursive === nothing
                let policy = p, month = t
                    depleted_flag(policy, month)
                    has_wd_by(policy, month)
                    gawa_pct_fixed(policy, month)
                    sum_wd_pp(policy, month)
                    gawa_pp(policy, month)
                    bb_pp(policy, month)
                    bonus_end(policy, month)
                    gwb_pp(policy, month)
                    adj_pp(policy, month)
                    for key = 0:subaccount_count(policy) - 1
                        sa_pp(policy, month, subaccount_id(policy, key))
                    end
                    gmdb_dfd_acc_pp(policy, month)
                    gmdb_factor_acc(policy, month)
                    rb_pp(policy, month)
                    np_pp(policy, month)
                    pols_if_at(policy, month, policy.assumptions.BEF_NB)
                    pols_new_biz(policy, month)
                    mort_rate_mth(policy, month)
                    lapse_rate_mth(policy, month)
                    free_wd_used_cum_pp(policy, month)
                    rp_pp(policy, month)
                    premiums(policy, month)
                end
            end
            values[t + 1, 1, i] = pols_if(p, t)
            values[t + 1, 2, i] = pols_lapse(p, t)
            values[t + 1, 3, i] = premiums(p, t)
            values[t + 1, 4, i] = asset_charges(p, t)
            values[t + 1, 5, i] = fees_glwb(p, t)
            values[t + 1, 6, i] = fees_gmdb(p, t)
            values[t + 1, 7, i] = maint_fees(p, t)
            values[t + 1, 8, i] = withdrawals(p, t)
            values[t + 1, 9, i] = glwb_payments(p, t)
            values[t + 1, 10, i] = claims(p, t, p.assumptions.DEATH)
            values[t + 1, 11, i] = claims(p, t, p.assumptions.LAPSE)
            values[t + 1, 12, i] = surr_benefit_pp(p, t)
            values[t + 1, 13, i] = expenses(p, t)
            values[t + 1, 14, i] = net_cf(p, t)
            values[t + 1, 15, i] = av_pp(p, t)
            values[t + 1, 16, i] = sa_pp(p, t, 1)
            values[t + 1, 17, i] = fund_expense_pp(p, t)
            values[t + 1, 18, i] = gwb_pp(p, t)
            values[t + 1, 19, i] = gawa_pp(p, t)
            values[t + 1, 20, i] = db_pp(p, t)
            values[t + 1, 21, i] = lapse_wd_factor(p, t)
            values[t + 1, 22, i] = bonus_pp(p, t)
        end
    end
end