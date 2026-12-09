# The 19-variable liability toy as relationships, scheduled by @relmodel (relmodel.jl).
# Compare experiments/relproj/liab_model.py line for line.
@relmodel liab_fused begin
    @inputs av0 guar sc0 qx lapse0
    @series rate
    mort_rate(t) = t == 0 ? qx : mort_rate(t - 1) * 1.001
    sc_months(t) = t == 0 ? sc0 : fmax(sc_months(t - 1) - 1.0, 0.0)
    sc_rate(t) = 0.07 * sc_months(t) / 84.0
    cred_rate(t) = fmax(guar, rate(t) - 0.015)
    function lapse_rate(t)
        shortfall = fmax(rate(t) - cred_rate(t) - sc_rate(t), 0.0)
        fmin(lapse0 * (1.0 + 20.0 * shortfall), 1.0) / 12.0
    end
    deaths(t) = pols_if(t - 1) * mort_rate(t)
    lapses(t) = (pols_if(t - 1) - deaths(t)) * lapse_rate(t)
    pols_if(t) = t == 0 ? 1.0 : pols_if(t - 1) - deaths(t) - lapses(t)
    interest(t) = av_pp(t - 1) * cred_rate(t) / 12.0
    av_pp(t) = t == 0 ? av0 : av_pp(t - 1) + interest(t)
    death_benefit(t) = deaths(t) * av_pp(t)
    surrender_benefit(t) = lapses(t) * av_pp(t) * (1.0 - sc_rate(t))
    @total inflation(t) = t == 0 ? 1.0 : inflation(t - 1) * 1.0016515813019202
    expense(t) = pols_if(t - 1) * 5.0 * inflation(t)
    net_cf(t) = death_benefit(t) + surrender_benefit(t) + expense(t)
    @total total_cf(t) = sum_over(net_cf(t))
    @total account_value(t) = sum_over(pols_if(t) * av_pp(t))
    @total discount(t) = t == 0 ? 1.0 : discount(t - 1) / (1.0 + rate(t) / 12.0)
    @total pv_cf(t) = t == 0 ? 0.0 : pv_cf(t - 1) + total_cf(t) * discount(t)
end

function scenario_fused(b::Book, rate, T)
    r = liab_fused(T; av0=b.av0, guar=b.guar, sc0=b.sc0, qx=b.qx, lapse0=b.lapse0, rate=rate)
    return r.total_cf, r.pv_cf
end
