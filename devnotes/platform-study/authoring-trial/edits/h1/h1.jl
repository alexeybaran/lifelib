function expenses(t::Int)::Float64
        if !is_active(t)
            return 0.0
        end
        acq = duration_mth(t) == 0 ? expense_acq : 0.0
        per_contract = expense_maint / 12.0 * inflation_factor(t)
        per_av = expense_av_rate / 12.0 * av_pp(t)
        return (acq + per_contract + per_av) * pols_if(t) + (t >= 2 ? fee_by_amount(premiums(t - 2)) : 0.0)
    end
function phi_glwb(t::Int)::Float64
        if !is_active(t)
            return 0.0
        end
        if is_fee_reset_none()
            return phi_glwb_curr
        elseif is_fee_reset_quinquennial()
            steps = fld(duration(t), fee_reset_years)
            return min(phi_glwb_max, phi_glwb_curr + fee_increase_max * steps)
        elseif is_fee_reset_vix()
            return phi_glwb_vix(contract_quarter(t))
        else
            throw(ErrorException(string("ValueError: ", "invalid fee_reset_rule")))
        end
    end
function phi_glwb_vix(k::Int)::Float64
        if k <= 1
            return phi_glwb_curr
        end
        if k == fld(max(duration_mth_init(), 0), 3) + 1
            prior = phi_glwb_init()
        else
            prior = phi_glwb_vix(k - 1)
        end
        avg = vix_sq(k)
        if vix_divisor == 0.0
            throw(DivideError())
        end
        raw = phi_glwb_curr + vix_fee_coef * (avg / vix_divisor - vix_offset)
        lo = max(vix_corridor_lo, prior - vix_band)
        hi = min(vix_corridor_hi, prior + vix_band)
        return min(hi, max(lo, raw))
    end
function av_pp(t::Int)::Float64
        total = 0.0
        for j in 0:(subaccount_count() - 1)
            total = total + sa_pp(t, subaccount_id(j))
        end
        return total
    end
function is_wd_year(t::Int)::Bool
    if !is_active(t)
        return false
    end
    first = t_of_month(12 * (policy_year(t) - 1))
    if first < t_entry() && wd_this_year_init()
        return true
    end
    for u in max(t_entry(), first):(min(first + 12, proj_len()) - 1)
        if is_wd_taken(u)
            return true
        end
    end
    return false
end

function bonus_pp(t::Int)::Float64
        if !is_anniv(t) || depleted_open(t)
            return 0.0
        end
        if t > t_entry()
            prev_end = bonus_end(t - 1)
        else
            prev_end = is_inforce() ? bonus_end_init() : bonus_period_years
        end
        if policy_year(t) > prev_end || is_wd_year(t)
            return 0.0
        end
        return bonus_pct * bb_pp_bef_anniv(t)
    end
function lapse_wd_factor(t::Int)::Float64
        if !is_active(t)
            return 1.0
        end
        return is_wd_year(anniv_mth(t)) ? lapse_wd_year_factor : 1.0
    end
function fee_by_amount(x::Float64)::Float64
 return x > 0.0 ? 0.01375 * x + 0.125 : 0.0
end
