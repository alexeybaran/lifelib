module UNSEEN

using ..NativeCells

"The scalar References read by bare name (refs.json)."
struct Refs
    BEF_NB::Int
    BEF_DECR::Int
    BEF_MAT::Int
    BEF_PREM::Int
    BEF_WD::Int
    BEF_FEE::Int
    BEF_COI::Int
    BEF_INV::Int
    EOM::Int
    BEF_INT::Int
    DEATH::Int
    LAPSE::Int
    REFUND::Int
    GRACE::Int
    WITHDRAWAL::Int
    MATURITY::Int
    PRE_ISSUE::Int
    IN_FORCE::Int
    IN_FORCE_GUARANTEE::Int
    LAPSED::Int
    CEASED::Int
    issue_age_min::Int
    charges_cease_age::Int
    lifetime_guarantee_age::Int
    guar_rate_ann::Float64
    crediting_rate_curr::Float64
    sg_rate_ann::Float64
    coi_curr_factor::Float64
    coi_sg_factor::Float64
    load_prem_rate_sg::Float64
    expense_pol_mth::Float64
    expense_unit_mth::Float64
    expense_unit_mth_sg::Float64
    loan_rate_ann::Float64
    loan_cr_rate_ann::Float64
    wd_fee::Float64
    wd_first_year::Int
    ten_pay_years::Int
    prem_persistency_ann::Float64
    grace_months::Int
    rop_cap_rate::Float64
    mort_ae_factor::Float64
    mort_improve_rate_init::Float64
    mort_improve_full_age::Int
    mort_improve_end_age::Int
    mort_improve_max_years::Int
    lapse_guar_mult::Float64
    lapse_pattern_mult_single::Float64
    lapse_pattern_mult_ten_pay::Float64
    lapse_dyn_mult_guar_only::Float64
    lapse_dyn_mult_guar_failed::Float64
    lapse_rate_floor::Float64
    lapse_rate_cap::Float64
    expense_acq::Float64
    expense_acq_prem_rate::Float64
    expense_maint::Float64
    expense_claim::Float64
    inflation_rate::Float64
    premium_tax_rate::Float64
end

"The input data read as `data.NAME` (data.json, data/NAME.bin)."
struct Data
    age_at_entry::Array{Int,1}
    av_pp_init::Array{Float64,1}
    class_factor::Array{Float64,1}
    coi_rate_array::Array{Float64,2}
    coi_rate_dp::Array{Int,1}
    coi_rate_first_ages::Array{Int,1}
    coi_rate_last_ages::Array{Int,1}
    coi_schedule::Array{Int,1}
    corridor_age_first::Int
    corridor_age_last::Int
    corridor_factor_array::Array{Float64,1}
    cum_prem_init::Array{Float64,1}
    duration_mth::Array{Int,1}
    grace_mth_init::Array{Int,1}
    guarantee_age::Array{Int,1}
    has_prem_persistency_override::Array{Int,1}
    has_surr_charge::Array{Int,1}
    has_surr_charge_schedule::Array{Int,1}
    is_level_premium::Array{Int,1}
    is_single_premium::Array{Int,1}
    is_ten_pay_premium::Array{Int,1}
    lapse_last_year::Int
    lapse_rate_array::Array{Float64,1}
    load_prem_rate::Array{Float64,1}
    loan_bal_init::Array{Float64,1}
    mort_age_first::Int
    mort_age_last::Int
    mort_table_array::Array{Float64,1}
    point_id::Array{Int,1}
    policy_count::Array{Float64,1}
    prem_persistency_override::Array{Float64,1}
    premium_freq::Array{Int,1}
    premium_pp_ann::Array{Float64,1}
    rop_anniv_flags::Array{Int,1}
    rop_elected::Array{Int,1}
    rop_last_anniv::Int
    rop_rate_array::Array{Float64,1}
    rop_ratio_array::Array{Float64,1}
    sg_pp_init::Array{Float64,1}
    sum_assured::Array{Float64,1}
    surr_charge_rate_max::Array{Float64,1}
    surr_charge_runoff_years::Array{Float64,1}
    wd_pp::Array{Float64,1}
end
const POLICY_FIELDS = (:age_at_entry, :av_pp_init, :class_factor, :coi_rate_dp, :coi_schedule, :cum_prem_init, :duration_mth, :grace_mth_init, :guarantee_age, :has_prem_persistency_override, :has_surr_charge, :has_surr_charge_schedule, :is_level_premium, :is_single_premium, :is_ten_pay_premium, :load_prem_rate, :loan_bal_init, :point_id, :policy_count, :prem_persistency_override, :premium_freq, :premium_pp_ann, :rop_elected, :sg_pp_init, :sum_assured, :surr_charge_rate_max, :surr_charge_runoff_years, :wd_pp,)

@cells begin

    # The label of the selected model point, its ``point_id``, from ``Data.point_id``.
    @cell function point_id()::Int
        return trunc(Int, data.point_id[idx + 1])
    end

    # The issue age (ANB) of the selected model point.
    @cell function age_at_entry()::Int
        return trunc(Int, data.age_at_entry[idx + 1])
    end

    # F: the initial face amount of the selected model point [S4][S6].
    @cell function sum_assured()::Float64
        return Float64(data.sum_assured[idx + 1])
    end

    # The elected secondary-guarantee age, any attained age from 90 to 121 [S1][S2][S9].
    @cell function guarantee_age()::Int
        return trunc(Int, data.guarantee_age[idx + 1])
    end

    # Whether the premium pattern is LEVEL: ``premium_type`` is ``"LEVEL"``.
    @cell function is_level_premium()::Bool
        return !iszero(data.is_level_premium[idx + 1])
    end

    # Whether the premium pattern is SINGLE: ``premium_type`` is ``"SINGLE"``.
    @cell function is_single_premium()::Bool
        return !iszero(data.is_single_premium[idx + 1])
    end

    # Whether the premium pattern is TEN_PAY: ``premium_type`` is ``"TEN_PAY"``.
    @cell function is_ten_pay_premium()::Bool
        return !iszero(data.is_ten_pay_premium[idx + 1])
    end

    # The scheduled annual premium per policy, or the single premium for ``"SINGLE"``.
    @cell function premium_pp_ann()::Float64
        return Float64(data.premium_pp_ann[idx + 1])
    end

    # pi: the base premium expense charge, 25% of every premium, all years [S3][S7].
    @cell function load_prem_rate()::Float64
        return Float64(data.load_prem_rate[idx + 1])
    end

    # av_init: the base account value per policy entering month 0, 0 before issue.
    @cell function av_pp_init()::Float64
        return Float64(data.av_pp_init[idx + 1])
    end

    # sg_init: the shadow account value per policy entering month 0, 0 before issue.
    @cell function sg_pp_init()::Float64
        return Float64(data.sg_pp_init[idx + 1])
    end

    # loan_init: the policy loan per policy entering month 0, 0 in every shipped point.
    @cell function loan_bal_init()::Float64
        return Float64(data.loan_bal_init[idx + 1])
    end

    # cumprem_init: the premiums already paid per policy entering month 0.
    @cell function cum_prem_init()::Float64
        return Float64(data.cum_prem_init[idx + 1])
    end

    # g at the valuation date: the months already spent in grace entering month 0.
    @cell function grace_mth_init()::Int
        return trunc(Int, data.grace_mth_init[idx + 1])
    end

    # The number of policies the model point stands for, its ``policy_count`` column.
    @cell function policy_count()::Float64
        return Float64(data.policy_count[idx + 1])
    end

    # l_0 at the valuation date: the policies in force there, before any month-0 event.
    @cell function pols_if_init()::Float64
        return duration_mth_init() > 0 ? policy_count() : 0.0
    end

    # Completed policy months at the valuation date, the ``duration_mth`` column.
    @cell function duration_mth_init()::Int
        return trunc(Int, data.duration_mth[idx + 1])
    end

    # Whether a surrender charge schedule applies to this model point.
    @cell function has_surr_charge()::Bool
        return !iszero(data.has_surr_charge[idx + 1])
    end

    # The schedule's charge per $1,000 of initial face, before any of it runs off.
    @cell function surr_charge_rate_max()::Float64
        rate = Float64(data.surr_charge_rate_max[idx + 1])
        if iszero(data.has_surr_charge_schedule[idx + 1])
            throw(ErrorException(string("KeyError: ", "point_id $(point_id()): surr_charge_table.csv has no schedule for its surr_charge_id")))
        end
        return rate
    end

    # The number of years over which the schedule's charge runs off, linearly.
    @cell function surr_charge_runoff_years()::Float64
        years = Float64(data.surr_charge_runoff_years[idx + 1])
        if iszero(data.has_surr_charge_schedule[idx + 1])
            throw(ErrorException(string("KeyError: ", "point_id $(point_id()): surr_charge_table.csv has no schedule for its surr_charge_id")))
        end
        return years
    end

    # Whether the return-of-premium endorsement applies [S1].
    @cell function rop_elected()::Bool
        return !iszero(data.rop_elected[idx + 1])
    end

    # The model point's premium persistency pin, a number, or NaN where blank.
    @cell function prem_persistency_override()::Float64
        return Float64(data.prem_persistency_override[idx + 1])
    end

    # Whether the model point pins its premium persistency.
    @cell function has_prem_persistency_override()::Bool
        return !iszero(data.has_prem_persistency_override[idx + 1])
    end

    # Decimal places the declared COI scales are quoted to per $1,000; -1 = exact.
    @cell function coi_rate_dp()::Int
        return trunc(Int, data.coi_rate_dp[idx + 1])
    end

    # Completed policy months at the beginning of month t, the **policy** clock.
    @cell function duration_mth(t)::Int
        return duration_mth_init() + t
    end

    # Completed policy years at the beginning of month t, ``duration_mth(t) // 12``.
    @cell function duration(t)::Int
        return fld(duration_mth(t), 12)
    end

    # y: the policy year containing month t, ``duration(t) + 1``, 1-based.
    @cell function policy_year(t)::Int
        return duration(t) + 1
    end

    # x_t: the attained age (ANB) in month t, ``age_at_entry() + duration(t)``.
    @cell function age(t)::Int
        return age_at_entry() + duration(t)
    end

    # The policy month at which the projection ends, the first at attained age 121.
    @cell function charges_cease_mth()::Int
        return 12 * (charges_cease_age - age_at_entry())
    end

    # The number of months from the valuation date to the end of the projection.
    @cell function proj_len()::Int
        if charges_cease_mth() <= 0
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): age_at_entry $(age_at_entry()) is at or past charges_cease_age, $(charges_cease_age): a policy issued there would never be in cover")))
        end
        n = charges_cease_mth() - duration_mth_init()
        if n <= 0
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): duration_mth $(duration_mth_init()) is at or past the end of the projection, policy month $(charges_cease_mth()), attained age $(charges_cease_age)")))
        end
        if grace_mth_init() >= grace_months
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): grace_mth_init $(grace_mth_init()) is at or past grace_months, $(grace_months): the grace expired before the valuation date, so the policy lapsed then, with no value")))
        end
        if age_at_entry() < issue_age_min
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): issue age $(age_at_entry()) is below issue_age_min, $(issue_age_min)")))
        end
        return n
    end

    # The first month the policy is on the books: ``max(0, -duration_mth_init())``.
    @cell function t_entry()::Int
        return max(0, -duration_mth_init())
    end

    # Whether month t is inside cover: issued, and inside the projection.
    @cell function is_active(t)::Bool
        return 0 <= duration_mth(t) < charges_cease_mth()
    end

    # F(t): the face amount in month t; zero outside cover.
    @cell function sum_assured_at(t)::Float64
        return is_active(t) ? sum_assured() : 0.0
    end

    # U: the face amount in $1,000 units, ``sum_assured_at(t) / 1000``.
    @cell function units(t)::Float64
        return sum_assured_at(t) / 1000
    end

    # i^c: the current declared annual effective credited rate, 3.50% **[std]**.
    @cell function crediting_rate_ann(t)::Float64
        return crediting_rate_curr
    end

    # j_c: the monthly credited rate, ``(1 + i^c)^(1/12) - 1``, floored at j_g.
    @cell function inv_return_mth(t)::Float64
        return max(((1 + crediting_rate_ann(t)) ^ (1 / 12)) - 1, guar_rate_mth())
    end

    # j_g: the monthly guaranteed rate, ``(1 + i_guar)^(1/12) - 1`` = 0.0016516.
    @cell function guar_rate_mth()::Float64
        return ((1 + guar_rate_ann) ^ (1 / 12)) - 1
    end

    # j^g: the monthly shadow credited rate, ``(1 + i^g)^(1/12) - 1`` = 0.0044717.
    @cell function sg_rate_mth()::Float64
        return expm1(log1p(sg_rate_ann) / 12)
    end

    # The base NAAR factor, ``1 + j_g`` = 1.0016516.
    @cell function naar_factor()::Float64
        return 1 + guar_rate_mth()
    end

    # The shadow NAAR factor, ``1 + j^g`` = 1.0044717 **[std]**.
    @cell function sg_naar_factor()::Float64
        return 1 + sg_rate_mth()
    end

    # The monthly charged loan rate, ``(1 + r_L)^(1/12) - 1`` at r_L = 5.0% [S4].
    @cell function loan_rate_mth()::Float64
        return ((1 + loan_rate_ann) ^ (1 / 12)) - 1
    end

    # The monthly rate credited on the loaned account value, 3.0% annual [S4].
    @cell function loan_cr_rate_mth()::Float64
        return ((1 + loan_cr_rate_ann) ^ (1 / 12)) - 1
    end

    # Scheduled premium payments per policy year, from the ``premium_mode`` column [S2].
    @cell function premium_freq()::Int
        if data.premium_freq[idx + 1] == 0
            throw(ErrorException(string("ValueError: ", "invalid premium mode")))
        end
        return trunc(Int, data.premium_freq[idx + 1])
    end

    # Whether a scheduled premium falls due at BOM of month t; False outside cover.
    @cell function is_premium_mth(t)::Bool
        if !is_active(t)
            return false
        end
        if is_single_premium()
            return duration_mth(t) == 0
        elseif is_ten_pay_premium()
            if duration(t) >= ten_pay_years
                return false
            end
        elseif !is_level_premium()
            throw(ErrorException(string("ValueError: ", "invalid premium type")))
        end
        return mod(duration_mth(t), fld(12, premium_freq())) == 0
    end

    # phi_t: the probability the scheduled premium is actually paid **[std]**.
    @cell function prem_persistency(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if has_prem_persistency_override()
            return prem_persistency_override()
        end
        return is_level_premium() ? prem_persistency_ann : 1.0
    end

    # P_t: the premium received per policy at BOM of month t.
    @cell function premium_pp(t)::Float64
        if !is_active(t) || age(t) >= charges_cease_age
            return 0.0
        end
        if !is_premium_mth(t)
            return 0.0
        end
        if is_single_premium()
            return premium_pp_ann() * prem_persistency(t)
        end
        return premium_pp_ann() / premium_freq() * prem_persistency(t)
    end

    # The net premium credited to the base account value, ``(1 - pi) P_t`` [S3][S7].
    @cell function prem_to_av_pp(t)::Float64
        return premium_pp(t) * (1 - load_prem_rate())
    end

    # The net premium credited to the shadow account, ``(1 - pi^g) P_t`` **[std]**.
    @cell function prem_to_sg_pp(t)::Float64
        return premium_pp(t) * (1 - load_prem_rate_sg)
    end

    # Premium income at BOM of month t, weighted by the in force at BOM.
    @cell function premiums(t)::Float64
        return premium_pp(t) * pols_if(t)
    end

    # CumPrem_t: cumulative premiums paid per policy, after the premium of month t.
    @cell function cum_prem_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        prev = t > t_entry() ? cum_prem_pp(t - 1) : cum_prem_init()
        return prev + premium_pp(t)
    end

    # The planned partial withdrawal per policy, in each month withdrawals are allowed.
    @cell function wd_pp_mth()::Float64
        return Float64(data.wd_pp[idx + 1])
    end

    # W_t: the partial withdrawal per policy at BOM of month t.
    @cell function wd_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if duration_mth(t) < 12 * wd_first_year
            return 0.0
        end
        if age(t) >= charges_cease_age
            return 0.0
        end
        return wd_pp_mth()
    end

    # The $25 withdrawal fee, charged only in a month with a withdrawal [S2][S3][S4][S7].
    @cell function wd_fee_pp(t)::Float64
        return wd_pp(t) > 0 ? wd_fee : 0.0
    end

    # kappa: the GPT corridor factor at attained age a [R4][REG-R13], the table's reader.
    @cell function corridor_factor_at(a)::Float64
        last = data.corridor_age_last
        a = min(max(a, data.corridor_age_first), last)
        return Float64(data.corridor_factor_array[a + 1])
    end

    # kappa(x_t): the GPT corridor factor at the attained age in month t [R4][REG-R13].
    @cell function corridor_factor(t)::Float64
        return is_active(t) ? corridor_factor_at(age(t)) : 0.0
    end

    # DB_t: the death benefit per policy, ``max(F, kappa(x_t) max(AV'_t, 0))`` [S2][S4].
    @cell function db_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return max(sum_assured_at(t), corridor_factor(t) * max(av_pp_at(t, BEF_COI), 0.0))
    end

    # NAAR_t: ``max(DB_t / (1 + j_g) - max(AV'_t, 0), 0)`` [S3].
    @cell function net_amt_at_risk(t)::Float64
        return max(0.0, db_pp(t) / naar_factor() - max(av_pp_at(t, BEF_COI), 0.0))
    end

    # NAAR_t^g: the shadow NAAR, ``max(DB_t / (1 + j^g) - max(SG'_t, 0), 0)``.
    @cell function sg_net_amt_at_risk(t)::Float64
        return max(0.0, db_pp(t) / sg_naar_factor() - max(sg_pp_at(t, BEF_COI), 0.0))
    end

    # The number of this point's guaranteed COI scale, its row of ``Data.coi_rate_array``.
    @cell function coi_schedule()::Int
        return trunc(Int, data.coi_schedule[idx + 1])
    end

    # The last attained age of this point's guaranteed COI scale: its extent.
    @cell function coi_rate_last_age()::Int
        return trunc(Int, data.coi_rate_last_ages[coi_schedule() + 1])
    end

    # The first attained age of this point's guaranteed COI scale.
    @cell function coi_rate_first_age()::Int
        return trunc(Int, data.coi_rate_first_ages[coi_schedule() + 1])
    end

    # The guaranteed maximum **annual** COI rate per $1,000 of NAAR at attained age a.
    @cell function coi_rate_guar_at(a)::Float64
        last = coi_rate_last_age()
        if a < coi_rate_first_age()
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): coi_rates.csv has no rate for the point's sex and rate_class at attained age $(a)")))
        end
        return Float64(data.coi_rate_array[coi_schedule() + 1, min(a, last) + 1])
    end

    # m_t^max: the guaranteed maximum **monthly** COI rate per $1,000 of NAAR.
    @cell function coi_rate_guar(t)::Float64
        return is_active(t) ? coi_rate_guar_at(age(t)) / 12 : 0.0
    end

    # m_t: the current monthly COI rate, 65% of the guaranteed maximum **[std]**.
    @cell function coi_rate(t)::Float64
        r = coi_curr_factor * coi_rate_guar(t)
        dp = coi_rate_dp()
        return dp < 0 ? r : modelround(r, dp)
    end

    # m_t^g: the shadow monthly COI rate, 55% of the guaranteed maximum **[std]**.
    @cell function sg_coi_rate(t)::Float64
        r = coi_sg_factor * coi_rate_guar(t)
        dp = coi_rate_dp()
        return dp < 0 ? r : modelround(r, dp)
    end

    # COI_t: the base cost of insurance charge, ``m_t NAAR_t / 1000``.
    @cell function coi_pp(t)::Float64
        if !is_active(t) || age(t) >= charges_cease_age
            return 0.0
        end
        return coi_rate(t) / 1000 * net_amt_at_risk(t)
    end

    # COI_t^g: the shadow cost of insurance charge, ``m_t^g NAAR_t^g / 1000`` **[std]**.
    @cell function sg_coi_pp(t)::Float64
        if !is_active(t) || age(t) >= charges_cease_age
            return 0.0
        end
        return sg_coi_rate(t) / 1000 * sg_net_amt_at_risk(t)
    end

    # Rider charges deducted monthly, 0 in the base model **[std]**.
    @cell function rider_charge_pp(t)::Float64
        return 0.0
    end

    # The non-COI part of the base monthly deduction, ``e_pol + e_u U + rc`` [S3][S7].
    @cell function maint_fee_pp(t)::Float64
        if !is_active(t) || age(t) >= charges_cease_age
            return 0.0
        end
        return expense_pol_mth + expense_unit_mth * units(t) + rider_charge_pp(t)
    end

    # The non-COI part of the shadow monthly deduction, ``e_u^g U`` **[std]**.
    @cell function sg_maint_fee_pp(t)::Float64
        if !is_active(t) || age(t) >= charges_cease_age
            return 0.0
        end
        return expense_unit_mth_sg * units(t)
    end

    # MD_t: the full base monthly deduction scheduled at BOM, ``maint_fee + COI``.
    @cell function mth_deduction_pp(t)::Float64
        return maint_fee_pp(t) + coi_pp(t)
    end

    # The full shadow monthly deduction, ``sg_maint_fee_pp + sg_coi_pp`` **[std]**.
    @cell function sg_deduction_pp(t)::Float64
        return sg_maint_fee_pp(t) + sg_coi_pp(t)
    end

    # The part of :func:`maint_fee_pp` the account value could actually carry.
    @cell function maint_fee_taken_pp(t)::Float64
        return min(maint_fee_pp(t), max(av_pp_at(t, BEF_FEE), 0.0))
    end

    # The part of :func:`coi_pp` the account value could actually carry.
    @cell function coi_taken_pp(t)::Float64
        return min(coi_pp(t), max(av_pp_at(t, BEF_COI), 0.0))
    end

    # The monthly deduction actually taken from the account value in month t.
    @cell function mth_deduction_taken_pp(t)::Float64
        return maint_fee_taken_pp(t) + coi_taken_pp(t)
    end

    # D_t: the monthly deduction forgone because the account value is exhausted.
    @cell function mth_deduction_forgone_pp(t)::Float64
        return mth_deduction_pp(t) - mth_deduction_taken_pp(t)
    end

    # Monthly deductions forgone because the account value is exhausted, in force.
    @cell function mth_deduction_forgone(t)::Float64
        return mth_deduction_forgone_pp(t) * pols_if(t)
    end

    # Base account value per policy at an intra-month point of month t.
    @cell function av_pp_at(t, timing)::Float64
        if timing == BEF_PREM
            if !(0 <= duration_mth(t) <= charges_cease_mth())
                return 0.0
            end
            if t == t_entry()
                return av_pp_init()
            end
            av = av_pp_at(t - 1, BEF_PREM) + prem_to_av_pp(t - 1)
            av = av - wd_pp(t - 1) - wd_fee_pp(t - 1)
            av = av - maint_fee_pp(t - 1)
            av = max(0.0, av - coi_pp(t - 1))
            loaned = loan_bal_pp_at(t - 1, BEF_INT)
            return av + ((av - loaned) * inv_return_mth(t - 1) + loaned * loan_cr_rate_mth())
        elseif timing == BEF_WD
            if !is_active(t)
                return 0.0
            end
            return av_pp_at(t, BEF_PREM) + prem_to_av_pp(t)
        elseif timing == BEF_FEE
            return av_pp_at(t, BEF_WD) - wd_pp(t) - wd_fee_pp(t)
        elseif timing == BEF_COI
            return av_pp_at(t, BEF_FEE) - maint_fee_pp(t)
        elseif timing == BEF_INV
            return max(0.0, av_pp_at(t, BEF_COI) - coi_pp(t))
        else
            throw(ErrorException(string("ValueError: ", "invalid timing")))
        end
    end

    # Interest credited to the base account value at EOM of month t.
    @cell function inv_income_pp(t)::Float64
        loaned = loan_bal_pp_at(t, BEF_INT)
        unloaned = av_pp_at(t, BEF_INV) - loaned
        return unloaned * inv_return_mth(t) + loaned * loan_cr_rate_mth()
    end

    # AV_t: the base account value per policy at the end of month t.
    @cell function av_pp(t)::Float64
        return av_pp_at(t, BEF_INV) + inv_income_pp(t)
    end

    # Policy loan balance per policy at an intra-month point of month t.
    @cell function loan_bal_pp_at(t, timing)::Float64
        if timing == BEF_INT
            if !is_active(t)
                return 0.0
            end
            if t == t_entry()
                return loan_bal_init()
            end
            return loan_bal_pp_at(t - 1, BEF_INT) * (1 + loan_rate_mth())
        else
            throw(ErrorException(string("ValueError: ", "invalid timing")))
        end
    end

    # L_t: the policy loan balance per policy at the end of month t.
    @cell function loan_bal_pp(t)::Float64
        return loan_bal_pp_at(t, BEF_INT) * (1 + loan_rate_mth())
    end

    # Shadow account value per policy at an intra-month point of month t.
    @cell function sg_pp_at(t, timing)::Float64
        if timing == BEF_PREM
            if !is_active(t)
                return 0.0
            end
            if t == t_entry()
                return sg_pp_init()
            end
            sg = sg_pp_at(t - 1, BEF_PREM) + prem_to_sg_pp(t - 1)
            sg = sg - wd_pp(t - 1)
            sg = sg - sg_maint_fee_pp(t - 1)
            sg = sg - sg_coi_pp(t - 1)
            return sg + sg * sg_rate_mth()
        elseif timing == BEF_WD
            if !is_active(t)
                return 0.0
            end
            return sg_pp_at(t, BEF_PREM) + prem_to_sg_pp(t)
        elseif timing == BEF_FEE
            return sg_pp_at(t, BEF_WD) - wd_pp(t)
        elseif timing == BEF_COI
            return sg_pp_at(t, BEF_FEE) - sg_maint_fee_pp(t)
        elseif timing == BEF_INV
            return sg_pp_at(t, BEF_COI) - sg_coi_pp(t)
        else
            throw(ErrorException(string("ValueError: ", "invalid timing")))
        end
    end

    # Interest credited to the shadow account at EOM, ``SG''_t x j^g`` **[std]**.
    @cell function sg_inv_income_pp(t)::Float64
        return sg_pp_at(t, BEF_INV) * sg_rate_mth()
    end

    # SG_t: the shadow account value per policy at the end of month t.
    @cell function sg_pp(t)::Float64
        return sg_pp_at(t, BEF_INV) + sg_inv_income_pp(t)
    end

    # SG_t - L_t: the shadow account net of indebtedness, the in-force test quantity.
    @cell function sg_net_pp(t)::Float64
        return sg_pp(t) - loan_bal_pp(t)
    end

    # The step-9 in-force test: ``SG_t - L_t > 0`` [S4][S2][S9].
    @cell function is_guar_active(t)::Bool
        return sg_net_pp(t) > 0
    end

    # The step-6 test: ``SG''_t - L_{t-1} > 0``, measured before the interest credits.
    @cell function is_guar_supported(t)::Bool
        return sg_pp_at(t, BEF_INV) - loan_bal_pp_at(t, BEF_INT) > 0
    end

    # C_t: the premium restoring the guarantee, ``max(0, -(SG_t - L_t)) / (1 - pi^g)``.
    @cell function catch_up_prem_pp(t)::Float64
        return max(0.0, -sg_net_pp(t)) / (1 - load_prem_rate_sg)
    end

    # SC per $1,000 of initial face in month t **[std]**.
    @cell function surr_charge_rate(t)::Float64
        if !is_active(t) || !has_surr_charge()
            return 0.0
        end
        init = surr_charge_rate_max()
        yrs = surr_charge_runoff_years()
        m = duration_mth(t) + 1
        return max(0.0, init - init / yrs * (m / 12))
    end

    # SC_t: the surrender charge scheduled per policy in month t.
    @cell function surr_charge_pp(t)::Float64
        return surr_charge_rate(t) * sum_assured() / 1000
    end

    # The cash surrender value per policy, ``AV_t - SC_t``, floored at zero.
    @cell function csv_pp(t)::Float64
        return max(0.0, av_pp(t) - surr_charge_pp(t))
    end

    # CSV_t in the notes: the net cash surrender value, ``max(AV_t - SC_t - L_t, 0)``.
    @cell function ncsv_pp(t)::Float64
        return max(0.0, csv_pp(t) - loan_bal_pp(t))
    end

    # Whether the monthly deduction attempt failed: ``AV'_t - COI_t < 0``.
    @cell function is_shortfall(t)::Bool
        return av_pp_at(t, BEF_COI) - coi_pp(t) < 0
    end

    # g_t: months elapsed in the grace period, 0 when not in grace [S7].
    @cell function grace_mth(t)::Int
        if !is_active(t)
            return 0
        end
        if is_lapsed(t)
            return 0
        end
        if !is_shortfall(t) || is_guar_supported(t)
            return 0
        end
        return (t > t_entry() ? grace_mth(t - 1) : grace_mth_init()) + 1
    end

    @cell function grace_expired(t)::Bool
        return grace_mth(t) >= grace_months
    end

    # Whether the policy has terminated for insufficiency at or before BOM of month t.
    @cell function is_lapsed(t)::Bool
        if !(0 <= duration_mth(t) <= charges_cease_mth())
            return false
        end
        if t == t_entry()
            return false
        end
        return is_lapsed(t - 1) || grace_expired(t - 1)
    end

    # The worked example's Status column as a code, and why a month is outside cover.
    @cell function status(t)::Int
        if duration_mth(t) < 0
            return PRE_ISSUE
        end
        if duration_mth(t) >= charges_cease_mth()
            return CEASED
        end
        if is_lapsed(t)
            return LAPSED
        end
        if grace_mth(t) > 0
            return GRACE
        end
        if av_pp(t) <= 0
            return IN_FORCE_GUARANTEE
        end
        return IN_FORCE
    end

    # The return-of-premium anniversary whose window contains month t, or 0 [S1].
    @cell function rop_anniversary(t)::Int
        if !is_active(t) || !rop_elected()
            return 0
        end
        if mod(duration_mth(t), 12) != 0
            return 0
        end
        y = duration(t)
        return is_rop_anniv(y) ? y : 0
    end

    # rho: the fraction of cumulative premiums refunded in the window, 50% or 100% [S1].
    @cell function rop_ratio(t)::Float64
        a = rop_anniversary(t)
        if a == 0
            return 0.0
        end
        return rop_ratio_anniv(a)
    end

    # w^ROP: the fraction of eligible in-force exercising in the window **[std]**.
    @cell function rop_rate(t)::Float64
        a = rop_anniversary(t)
        if a == 0
            return 0.0
        end
        return rop_rate_anniv(a)
    end

    # Whether a return-of-premium window follows policy anniversary y [S1].
    @cell function is_rop_anniv(y)::Bool
        last = data.rop_last_anniv
        if y < 0 || y > last
            return false
        end
        return !iszero(data.rop_anniv_flags[y + 1])
    end

    # rho at policy anniversary y: the ``refund_ratio`` column of *rop_table.csv* [S1].
    @cell function rop_ratio_anniv(y)::Float64
        if !is_rop_anniv(y)
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): rop_table.csv has no anniversary $(y)")))
        end
        return Float64(data.rop_ratio_array[y + 1])
    end

    # w^ROP at policy anniversary y: the ``exercise_rate`` column of *rop_table.csv*.
    @cell function rop_rate_anniv(y)::Float64
        if !is_rop_anniv(y)
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): rop_table.csv has no anniversary $(y)")))
        end
        return Float64(data.rop_rate_array[y + 1])
    end

    # The underwriting-class multiplier on the best-estimate mortality table **[std]**.
    @cell function class_factor()::Float64
        return Float64(data.class_factor[idx + 1])
    end

    # The annual mortality improvement rate at the attained age in month t **[std]**.
    @cell function mort_improve_rate(t)::Float64
        a = age(t)
        if a <= mort_improve_full_age
            return mort_improve_rate_init
        end
        if a >= mort_improve_end_age
            return 0.0
        end
        return mort_improve_rate_init * ((mort_improve_end_age - a) / (mort_improve_end_age - mort_improve_full_age))
    end

    # The cumulative mortality improvement factor in month t **[std]**.
    @cell function mort_improve_factor(t)::Float64
        k = fld(t, 12)
        if k <= 0
            return 1.0
        end
        if k > mort_improve_max_years
            return mort_improve_capped_factor()
        end
        return mort_improve_factor(t - 12) * (1 - mort_improve_rate(t - 12))
    end

    @cell function mort_improve_capped_factor()::Float64
        return mort_improve_factor(12 * mort_improve_max_years)
    end

    # The annual best-estimate mortality rate in month t, capped at 1.
    @cell function mort_rate(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return min(mort_rate_base_at(age(t)) * class_factor() * mort_ae_factor * mort_improve_factor(t), 1.0)
    end

    # The base table's annual mortality rate at attained age a: the table's one reader.
    @cell function mort_rate_base_at(a)::Float64
        last = data.mort_age_last
        a = min(max(a, data.mort_age_first), last)
        return Float64(data.mort_table_array[a + 1])
    end

    # q_t^d: the monthly best-estimate mortality rate, ``1 - (1 - q)^(1/12)``.
    @cell function mort_rate_mth(t)::Float64
        return 1 - ((1 - mort_rate(t)) ^ (1 / 12))
    end

    # b(d): the base annual lapse rate by policy year **[std]**.
    @cell function lapse_rate_base(t)::Float64
        return is_active(t) ? lapse_rate_base_py(policy_year(t)) : 0.0
    end

    # b in policy year y, from *lapse_table.csv*: the table's one reader.
    @cell function lapse_rate_base_py(y)::Float64
        last = data.lapse_last_year
        if y < 1
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): lapse_table.csv has no rate for policy year $(y)")))
        end
        return Float64(data.lapse_rate_array[min(y, last) + 1])
    end

    # G: the guarantee-duration lapse multiplier, 0.55 for a lifetime election.
    @cell function lapse_rate_guar_mult()::Float64
        if guarantee_age() >= lifetime_guarantee_age
            return lapse_guar_mult
        end
        return 1.0
    end

    # Phi: the premium-pattern lapse multiplier **[std]**.
    @cell function lapse_rate_pattern_mult()::Float64
        if is_single_premium()
            return lapse_pattern_mult_single
        elseif is_ten_pay_premium()
            return lapse_pattern_mult_ten_pay
        elseif is_level_premium()
            return 1.0
        else
            throw(ErrorException(string("ValueError: ", "invalid premium type")))
        end
    end

    # Psi_t: the funding-status dynamic lapse factor **[std]**.
    @cell function lapse_rate_dyn_mult(t)::Float64
        if !is_active(t)
            return 1.0
        end
        if !is_guar_active(t)
            return lapse_dyn_mult_guar_failed
        end
        if av_pp(t) > 0
            return 1.0
        end
        return lapse_dyn_mult_guar_only
    end

    # The total annual lapse rate, ``min(0.5, max(0.003, b(d) G Phi Psi_t))`` **[std]**.
    @cell function lapse_rate(t)::Float64
        if !is_active(t)
            return 0.0
        end
        rate = lapse_rate_base(t) * lapse_rate_guar_mult() * lapse_rate_pattern_mult() * lapse_rate_dyn_mult(t)
        return min(lapse_rate_cap, max(lapse_rate_floor, rate))
    end

    # w_t: the monthly lapse rate, ``1 - (1 - w_annual)^(1/12)``.
    @cell function lapse_rate_mth(t)::Float64
        return 1 - ((1 - lapse_rate(t)) ^ (1 / 12))
    end

    # l_t: the number of policies in force at the beginning of month t, row t's weight.
    @cell function pols_if(t)::Float64
        return pols_if_at(t, BEF_DECR)
    end

    # Number of policies in force at a point of month t, by ``timing``.
    @cell function pols_if_at(t, timing)::Float64
        if timing == BEF_NB
            if !(0 <= duration_mth(t) <= charges_cease_mth())
                return 0.0
            end
            if t == t_entry()
                return pols_if_init()
            end
            if is_lapsed(t)
                return 0.0
            end
            prev = pols_if_at(t - 1, BEF_NB) + pols_new_biz(t - 1)
            return prev - pols_death(t - 1) - pols_lapse(t - 1) - pols_rop(t - 1) - pols_lapse_grace(t - 1)
        elseif timing == BEF_DECR
            return pols_if_at(t, BEF_NB) + pols_new_biz(t)
        elseif timing == BEF_MAT
            return pols_if_at(t, BEF_DECR)
        else
            throw(ErrorException(string("ValueError: ", "invalid timing")))
        end
    end

    # Number of policies issued in month t: ``policy_count()`` in the issue month.
    @cell function pols_new_biz(t)::Float64
        return duration_mth(t) == 0 ? policy_count() : 0.0
    end

    # Number of deaths at the end of month t, ``l_t x q_t^d``.
    @cell function pols_death(t)::Float64
        return is_active(t) ? pols_if(t) * mort_rate_mth(t) : 0.0
    end

    # Number of surrenders at the end of month t.
    @cell function pols_lapse(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return pols_if(t) * (1 - mort_rate_mth(t)) * lapse_rate_mth(t)
    end

    # Number of return-of-premium exercises at the end of month t.
    @cell function pols_rop(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return pols_if(t) * (1 - mort_rate_mth(t)) * (1 - lapse_rate_mth(t)) * rop_rate(t)
    end

    # Number of policies terminating for insufficiency at the end of month t.
    @cell function pols_lapse_grace(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if is_lapsed(t) || !is_lapsed(t + 1)
            return 0.0
        end
        return pols_if(t) - pols_death(t) - pols_lapse(t) - pols_rop(t)
    end

    # Number of maturing policies: always zero.
    @cell function pols_maturity(t)::Float64
        return 0.0
    end

    # The claim amount per policy by ``kind``.
    @cell function claim_pp(t, kind)::Float64
        if kind == DEATH
            return db_pp(t) - loan_bal_pp(t)
        elseif kind == LAPSE
            return ncsv_pp(t)
        elseif kind == REFUND
            return max(0.0, min(rop_ratio(t) * cum_prem_pp(t), rop_cap_rate * sum_assured_at(t)) - loan_bal_pp(t))
        elseif kind == WITHDRAWAL
            return wd_pp(t)
        elseif kind == GRACE
            return 0.0
        else
            throw(ErrorException(string("ValueError: ", "invalid kind")))
        end
    end

    # Claim outgo in month t: death, surrender and refund claims together.
    @cell function claims(t)::Float64
        f = 0.0 + claims_death(t)
        c = 0.0
        x = claims_lapse(t)
        s = f + x
        if abs(f) >= abs(x)
            c = c + (f - s + x)
        else
            c = c + (x - s + f)
        end
        f = s
        x = claims_refund(t)
        s = f + x
        if abs(f) >= abs(x)
            c = c + (f - s + x)
        else
            c = c + (x - s + f)
        end
        f = s
        if c != 0.0 && isfinite(c)
            f = f + c
        end
        return f
    end

    # Death claims in month t: :func:`pols_death` at the death benefit less the loan per
    @cell function claims_death(t)::Float64
        return claim_pp(t, DEATH) * pols_death(t)
    end

    # Surrender claims at the end of month t: :func:`pols_lapse` at the net cash
    @cell function claims_lapse(t)::Float64
        return claim_pp(t, LAPSE) * pols_lapse(t)
    end

    # Return-of-premium refunds at the end of month t: :func:`pols_rop` at the refund per
    @cell function claims_refund(t)::Float64
        return claim_pp(t, REFUND) * pols_rop(t)
    end

    # Partial withdrawal payments in month t, for the policies in force.
    @cell function withdrawals(t)::Float64
        return claim_pp(t, WITHDRAWAL) * pols_if(t)
    end

    # The expense inflation factor, ``(1 + inflation_rate)^(t // 12)`` **[std]**.
    @cell function inflation_factor(t)::Float64
        return inflation_factor_for_year(fld(t, 12))
    end

    @cell function inflation_factor_for_year(year)::Float64
        return ((1 + inflation_rate) ^ (year))
    end

    # The insurer's own expenses in month t **[std]**.
    @cell function expenses(t)::Float64
        if !is_active(t)
            return 0.0
        end
        acq = duration_mth(t) == 0 ? expense_acq : 0.0
        if policy_year(t) == 1
            acq = acq + expense_acq_prem_rate * premium_pp(t)
        end
        return (acq + expense_maint / 12 * inflation_factor(t)) * pols_if(t) + expense_claim * pols_death(t)
    end

    # Percent-of-premium expense, **zero** on this product.
    @cell function premium_taxes(t)::Float64
        return premium_tax_rate * premiums(t)
    end

    # Net liability cash flow in month t, **undiscounted**.
    @cell function net_cf(t)::Float64
        return premiums(t) - claims(t) - withdrawals(t) - expenses(t) - premium_taxes(t)
    end

    # Net premium credited to base account values, for the policies in force.
    @cell function prem_to_av(t)::Float64
        return prem_to_av_pp(t) * pols_if(t)
    end

    # Withdrawal fees retained by the insurer, for the policies in force.
    @cell function wd_fees(t)::Float64
        return wd_fee_pp(t) * pols_if(t)
    end

    # Non-COI monthly charges actually deducted from account values, in force.
    @cell function maint_fee(t)::Float64
        return maint_fee_taken_pp(t) * pols_if(t)
    end

    # Cost of insurance charges actually deducted from account values, in force.
    @cell function coi(t)::Float64
        return coi_taken_pp(t) * pols_if(t)
    end

    # Monthly deductions actually taken from account values, in force.
    @cell function mth_deduction(t)::Float64
        return mth_deduction_taken_pp(t) * pols_if(t)
    end

    # Base account value in force at an intra-month point of month t.
    @cell function av_at(t, timing)::Float64
        if timing == EOM
            return av_pp(t) * pols_if(t)
        end
        return av_pp_at(t, timing) * pols_if(t)
    end

    # Interest credited to base account values, for the policies in force.
    @cell function inv_income(t)::Float64
        return inv_income_pp(t) * pols_if(t)
    end

    # Change in the base account value in force over month t.
    @cell function av_change(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        return av_at(t + 1, BEF_PREM) - av_at(t, BEF_PREM)
    end

    # Surrender charge actually collected from the policies surrendering in month t.
    @cell function surr_charge(t)::Float64
        return (av_pp(t) - csv_pp(t)) * pols_lapse(t)
    end

    # The payment that would cure a grace: the deduction shortfall, grossed up.
    @cell function cure_premium_pp(t)::Float64
        if 1 - load_prem_rate() == 0
            throw(DivideError())
        end
        return mth_deduction_forgone_pp(t) / (1 - load_prem_rate())
    end

    # The part of a claim released from the account value, by ``kind``.
    @cell function claims_from_av(t, kind)::Float64
        if kind == DEATH
            return av_pp(t) * pols_death(t)
        elseif kind == LAPSE
            return av_pp(t) * pols_lapse(t)
        elseif kind == REFUND
            return av_pp(t) * pols_rop(t)
        elseif kind == GRACE
            return av_pp(t) * pols_lapse_grace(t)
        elseif kind == WITHDRAWAL
            return withdrawals(t)
        elseif kind == MATURITY
            return 0.0
        else
            throw(ErrorException(string("ValueError: ", "invalid kind")))
        end
    end

    # Death claims in excess of the account value released.
    @cell function claims_over_av(t)::Float64
        return (claim_pp(t, DEATH) - av_pp(t)) * pols_death(t)
    end

    # Expense margin: the charges the insurer keeps, net of its own outgo.
    @cell function margin_expense(t)::Float64
        return load_prem_rate() * premiums(t) + wd_fees(t) + maint_fee(t) + surr_charge(t) + claims_from_av(t, GRACE) - expenses(t) - premium_taxes(t)
    end

    # Mortality margin: :func:`coi` net of :func:`claims_over_av`.
    @cell function margin_mortality(t)::Float64
        return coi(t) - claims_over_av(t)
    end

    # Return-of-premium margin: the account value released less the refund paid.
    @cell function margin_rop(t)::Float64
        return (av_pp(t) - claim_pp(t, REFUND)) * pols_rop(t)
    end

    # Check the base account value roll-forward.
    @cell function check_av_roll_fwd()::Bool
        for t in 0:(proj_len() - 1)
            if !(abs(check_av_roll_fwd_resid(t)) <= 1e-09)
                return false
            end
        end
        return true
    end

    # The account value roll-forward's relative residual in month t; zero everywhere.
    @cell function check_av_roll_fwd_resid(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        av = av_at(t, BEF_PREM) + prem_to_av(t) - withdrawals(t) - wd_fees(t) - mth_deduction(t) + inv_income(t) - claims_from_av(t, DEATH) - claims_from_av(t, LAPSE) - claims_from_av(t, REFUND) - claims_from_av(t, GRACE)
        nxt = av_at(t + 1, BEF_PREM)
        return Float64((nxt - av) / max(abs(nxt), abs(av), 1.0))
    end

    # Check the shadow account roll-forward, per policy.
    @cell function check_sg_roll_fwd()::Bool
        for t in 0:(proj_len() - 1)
            if !(abs(check_sg_roll_fwd_resid(t)) <= 1e-09)
                return false
            end
        end
        return true
    end

    # The shadow account roll-forward's relative residual in month t; zero everywhere.
    @cell function check_sg_roll_fwd_resid(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        sg = sg_pp_at(t, BEF_PREM) + prem_to_sg_pp(t) - wd_pp(t) - sg_deduction_pp(t) + sg_inv_income_pp(t)
        end_ = sg_pp(t)
        return Float64((end_ - sg) / max(abs(end_), abs(sg), 1.0))
    end

    # Check the net cash flow against the expense, mortality and refund margins.
    @cell function check_margin()::Bool
        for t in 0:(proj_len() - 1)
            if !(abs(check_margin_resid(t)) <= 1e-09)
                return false
            end
        end
        return true
    end

    # The margin identity's relative residual in month t; zero everywhere.
    @cell function check_margin_resid(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        rhs = margin_expense(t) + margin_mortality(t) + margin_rop(t) + av_change(t) - inv_income(t) + min(loan_bal_pp(t), csv_pp(t)) * pols_lapse(t)
        lhs = net_cf(t)
        return Float64((lhs - rhs) / max(abs(lhs), abs(rhs), 1.0))
    end
end

end
