module MYGA

using ..NativeCells

"The scalar References read by bare name (refs.json)."
struct Refs
    mgsv_stat_step::Float64
    mgsv_stat_spread::Float64
    mgsv_stat_floor::Float64
    mgsv_stat_cap::Float64
    check_tol_pols::Float64
    check_tol_av::Float64
    issue_age_min::Int
    issue_age_max::Int
    maturity_age::Int
    net_consideration_ratio::Float64
    load_prem_rate::Float64
    renewal_spread::Float64
    comm_rate_acq::Float64
    expense_acq::Float64
    expense_maint::Float64
    inflation_rate::Float64
    free_wd_util::Float64
    annuitization_rate_window::Float64
    lapse_base_igp::Float64
    lapse_base_shock::Float64
    lapse_base_post1::Float64
    lapse_base_post2::Float64
    lapse_base_ult::Float64
    lapse_rate_min::Float64
    lapse_rate_max::Float64
    lapse_slope::Float64
    lapse_buffer::Float64
    lapse_itm_gate::Float64
    lapse_exp_sc::Float64
    lapse_exp_post::Float64
    gmir_band_low::Float64
    gmir_band_high::Float64
    gmir_factor_low::Float64
    gmir_factor_mid::Float64
    gmir_factor_high::Float64
    mva_lapse_factor::Float64
    mva_admin_spread::Float64
    mva_factor_rate_split::Float64
    BEF_NB::Int
    BEF_DECR::Int
    BEF_MORT::Int
    BEF_LAPSE::Int
    AFT_DECR::Int
    BEF_WD::Int
    BEF_INV::Int
    EOM::Int
    DEATH::Int
    LAPSE::Int
    ANNUITIZATION::Int
    MATURITY::Int
    ALL::Int
    MVA_REF_YIELD::Int
    MARKET_RATE::Int
    NONE::Int
    INITIAL::Int
    RENEWAL::Int
end

"The input data read as `data.NAME` (data.json, data/NAME.bin)."
struct Data
    tax_basis_pp_init::Vector{Float64}
    age_at_entry::Array{Int,1}
    av_pp_init::Array{Float64,1}
    credit_rate_init::Array{Float64,1}
    declared_rate_initial::Array{Float64,1}
    duration_mth::Array{Int,1}
    free_wd_allow_init::Array{Float64,1}
    free_wd_mva_exempt::Array{Int,1}
    free_wd_rate::Array{Float64,1}
    free_wd_remain_init::Array{Float64,1}
    gmir::Array{Float64,1}
    guar_period::Array{Int,1}
    interest_credited_pp_init::Array{Float64,1}
    interest_credited_pp_prev_anniv_init::Array{Float64,1}
    is_annual_redeclare::Array{Int,1}
    is_cap_asym_sc_snfl::Array{Int,1}
    is_cap_gmir_floor::Array{Int,1}
    is_cap_min_sc_interest::Array{Int,1}
    is_cap_none::Array{Int,1}
    is_cap_sym_sc::Array{Int,1}
    is_declared_differential::Array{Int,1}
    is_geometric::Array{Int,1}
    is_interest_only::Array{Int,1}
    is_linear_duration::Array{Int,1}
    is_pct_av::Array{Int,1}
    is_rollover::Array{Int,1}
    is_wd_gross::Array{Int,1}
    is_wd_net_of_charges::Array{Int,1}
    market_rate_array::Array{Float64,2}
    mgsv_annual_charge::Array{Float64,1}
    mgsv_pp_init::Array{Float64,1}
    mgsv_rate::Array{Float64,1}
    mort_age_firsts::Array{Int,1}
    mort_age_lasts::Array{Int,1}
    mort_schedule::Array{Int,1}
    mort_table_array::Array{Float64,2}
    mva_factor_array::Array{Float64,2}
    mva_factor_last_year::Int
    mva_ref_yield_array::Array{Float64,2}
    mva_ref_yield_at_issue::Array{Float64,1}
    mva_ref_yield_locked_init::Array{Float64,1}
    point_id::Array{Int,1}
    policy_count::Array{Float64,1}
    prem_accum_gmir_pp_init::Array{Float64,1}
    premium::Array{Float64,1}
    premium_tax_rate::Array{Float64,1}
    scenario_first_mths::Array{Int,1}
    scenario_last_mth::Int
    scenario_number::Array{Int,1}
    surr_charge_age_cap_array::Array{Float64,1}
    surr_charge_age_cap_first::Int
    surr_charge_age_cap_last::Int
    surr_charge_array::Array{Float64,2}
    surr_charge_last_years::Array{Int,1}
    wd_amount_array::Array{Float64,2}
    wd_last_mth::Int
    wd_schedule_number::Array{Int,1}
end
const POLICY_FIELDS = (:age_at_entry, :av_pp_init, :credit_rate_init, :declared_rate_initial, :duration_mth, :free_wd_allow_init, :free_wd_mva_exempt, :free_wd_rate, :free_wd_remain_init, :gmir, :guar_period, :interest_credited_pp_init, :interest_credited_pp_prev_anniv_init, :is_annual_redeclare, :is_cap_asym_sc_snfl, :is_cap_gmir_floor, :is_cap_min_sc_interest, :is_cap_none, :is_cap_sym_sc, :is_declared_differential, :is_geometric, :is_interest_only, :is_linear_duration, :is_pct_av, :is_rollover, :is_wd_gross, :is_wd_net_of_charges, :mgsv_annual_charge, :mgsv_pp_init, :mgsv_rate, :mort_schedule, :mva_ref_yield_at_issue, :mva_ref_yield_locked_init, :point_id, :policy_count, :prem_accum_gmir_pp_init, :premium, :premium_tax_rate, :scenario_number, :wd_schedule_number,)

@cells begin

    # The label of the selected model point, its ``point_id``, from ``Data.point_id``.
    @cell function point_id()::Int
        return trunc(Int, data.point_id[idx + 1])
    end

    # The issue age (ANB) of the selected model point.
    @cell function age_at_entry()::Int
        return trunc(Int, data.age_at_entry[idx + 1])
    end

    # P: the single purchase payment per contract.
    @cell function premium_pp()::Float64
        return Float64(data.premium[idx + 1])
    end

    # The number of contracts the model point stands for, its ``policy_count`` column.
    @cell function policy_count()::Float64
        return Float64(data.policy_count[idx + 1])
    end

    # Contracts in force at the valuation date, before any month-0 event.
    @cell function pols_if_init()::Float64
        return duration_mth_init() > 0 ? policy_count() : 0.0
    end

    # n: the guarantee period in years; the surrender charge and MVA periods equal it.
    @cell function guar_period()::Int
        return trunc(Int, data.guar_period[idx + 1])
    end

    # The declared credited rate guaranteed for the initial term, 4.45% p.a. [S11].
    @cell function declared_rate_initial()::Float64
        return Float64(data.declared_rate_initial[idx + 1])
    end

    # The guaranteed minimum interest rate, 0.25% p.a. [S11].
    @cell function gmir()::Float64
        return Float64(data.gmir[idx + 1])
    end

    # i_nf: the contract GMSV accumulation rate, 2.80% p.a. [S11].
    @cell function mgsv_rate()::Float64
        return Float64(data.mgsv_rate[idx + 1])
    end

    # The annual contract charge deducted from the Model #805 floor.
    @cell function mgsv_annual_charge()::Float64
        return Float64(data.mgsv_annual_charge[idx + 1])
    end

    # Whether the floor deducts each withdrawal gross, ``mgsv_wd_convention`` ``gross``.
    @cell function is_wd_gross()::Bool
        return !iszero(data.is_wd_gross[idx + 1])
    end

    # Whether the floor deducts the cash paid, ``mgsv_wd_convention`` ``net_of_charges``.
    @cell function is_wd_net_of_charges()::Bool
        return !iszero(data.is_wd_net_of_charges[idx + 1])
    end

    # Whether the contract renews under ``rollover``, Camp A.
    @cell function is_rollover()::Bool
        return !iszero(data.is_rollover[idx + 1])
    end

    # Whether the contract renews under ``annual_redeclare``, Camp B.
    @cell function is_annual_redeclare()::Bool
        return !iszero(data.is_annual_redeclare[idx + 1])
    end

    # Whether the free-withdrawal allowance is ``pct_av``, a percentage of the base.
    @cell function is_pct_av()::Bool
        return !iszero(data.is_pct_av[idx + 1])
    end

    # Whether the free-withdrawal allowance is ``interest_only``, last year's interest.
    @cell function is_interest_only()::Bool
        return !iszero(data.is_interest_only[idx + 1])
    end

    # The free-withdrawal percentage under ``pct_av``, 10% [S10].
    @cell function free_wd_rate()::Float64
        return Float64(data.free_wd_rate[idx + 1])
    end

    # Whether the free allowance is exempt from the surrender charge **and** the MVA.
    @cell function free_wd_mva_exempt()::Bool
        return !iszero(data.free_wd_mva_exempt[idx + 1])
    end

    # Whether the MVA is the ``linear_duration`` family.
    @cell function is_linear_duration()::Bool
        return !iszero(data.is_linear_duration[idx + 1])
    end

    # Whether the MVA is the ``geometric`` family.
    @cell function is_geometric()::Bool
        return !iszero(data.is_geometric[idx + 1])
    end

    # Whether the MVA is the ``declared_differential`` family.
    @cell function is_declared_differential()::Bool
        return !iszero(data.is_declared_differential[idx + 1])
    end

    # Whether the MVA is uncapped, ``mva_cap_rule`` ``none``.
    @cell function is_cap_none()::Bool
        return !iszero(data.is_cap_none[idx + 1])
    end

    # Whether the MVA cap is ``sym_sc``, the surrender charge both ways.
    @cell function is_cap_sym_sc()::Bool
        return !iszero(data.is_cap_sym_sc[idx + 1])
    end

    # Whether the MVA cap is ``min_sc_interest``: the charge or the interest, the lesser.
    @cell function is_cap_min_sc_interest()::Bool
        return !iszero(data.is_cap_min_sc_interest[idx + 1])
    end

    # Whether the MVA cap is ``asym_sc_snfl``, the charge on the upside alone.
    @cell function is_cap_asym_sc_snfl()::Bool
        return !iszero(data.is_cap_asym_sc_snfl[idx + 1])
    end

    # Whether the MVA cap is ``gmir_floor``, ``AV + M`` held at ``P_accum`` or above.
    @cell function is_cap_gmir_floor()::Bool
        return !iszero(data.is_cap_gmir_floor[idx + 1])
    end

    # i0 at issue: the MVA reference yield locked for the initial period.
    @cell function mva_ref_yield_at_issue()::Float64
        return Float64(data.mva_ref_yield_at_issue[idx + 1])
    end

    # Premium tax deducted from the contract, 0% **[std]** [S3][S16].
    @cell function premium_tax_rate()::Float64
        return Float64(data.premium_tax_rate[idx + 1])
    end

    # P_accum@GMIR entering month 0, per contract, the ``prem_accum_gmir_pp_init`` column.
    @cell function prem_accum_gmir_pp_init()::Float64
        return Float64(data.prem_accum_gmir_pp_init[idx + 1])
    end

    # Interest credited from issue to the valuation date, per contract.
    @cell function interest_credited_pp_init()::Float64
        return Float64(data.interest_credited_pp_init[idx + 1])
    end

    # Interest credited from issue to the anniversary opening the contract year under way.
    @cell function interest_credited_pp_prev_anniv_init()::Float64
        return Float64(data.interest_credited_pp_prev_anniv_init[idx + 1])
    end

    # The free-withdrawal allowance of the contract year under way at the valuation date.
    @cell function free_wd_allow_init()::Float64
        return Float64(data.free_wd_allow_init[idx + 1])
    end

    # The unused free-withdrawal allowance carried into month 0, per contract.
    @cell function free_wd_remain_init()::Float64
        return Float64(data.free_wd_remain_init[idx + 1])
    end

    # i_cr in force entering month 0: the declared rate credited in the month before.
    @cell function credit_rate_init()::Float64
        return Float64(data.credit_rate_init[idx + 1])
    end

    # i0 in force entering month 0: the MVA reference yield locked for the period in force.
    @cell function mva_ref_yield_locked_init()::Float64
        return Float64(data.mva_ref_yield_locked_init[idx + 1])
    end

    # The point's rate scenario, its row of the scenario arrays, from ``Data``.
    @cell function scenario_number()::Int
        return trunc(Int, data.scenario_number[idx + 1])
    end

    # The point's withdrawal programme, its row of ``Data.wd_amount_array``.
    @cell function wd_schedule_number()::Int
        return trunc(Int, data.wd_schedule_number[idx + 1])
    end

    # The point's sex, its row of ``Data.mort_table_array``.
    @cell function mort_schedule()::Int
        return trunc(Int, data.mort_schedule[idx + 1])
    end

    # Contract term in years: issue to the anniversary at ``maturity_age`` **[std]**.
    @cell function policy_term()::Int
        return maturity_age - age_at_entry()
    end

    # The policy month at which cover ends: ``12 * policy_term()``.
    @cell function maturity_mth()::Int
        return 12 * policy_term()
    end

    # The number of months from the valuation date to the deemed maturity.
    @cell function proj_len()::Int
        if age_at_entry() < issue_age_min
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): issue age $(age_at_entry()) is below issue_age_min, $(issue_age_min)")))
        end
        if age_at_entry() > issue_age_max
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): issue age $(age_at_entry()) is above issue_age_max, $(issue_age_max)")))
        end
        n = maturity_mth() - duration_mth_init()
        if n <= 0
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): duration_mth $(duration_mth_init()) is at or past maturity, policy month $(maturity_mth())")))
        end
        if data.mort_age_lasts[mort_schedule() + 1] < maturity_age - 1
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the mortality table gives no rate at attained age $(maturity_age - 1), the last before the deemed maturity")))
        end
        return n
    end

    # Completed policy months at the valuation date, the ``duration_mth`` column.
    @cell function duration_mth_init()::Int
        return trunc(Int, data.duration_mth[idx + 1])
    end

    # Completed policy months at the start of month t, the **policy** clock.
    @cell function duration_mth(t)::Int
        return duration_mth_init() + t
    end

    # The first month the contract is on the books: ``max(0, -duration_mth_init())``.
    @cell function t_entry()::Int
        return max(0, -duration_mth_init())
    end

    # Whether month t is inside cover: issued, and not yet at the deemed maturity.
    @cell function is_active(t)::Bool
        return 0 <= duration_mth(t) < maturity_mth()
    end

    # y(t) = duration(t) + 1: the 1-based contract year containing month t.
    @cell function policy_year(t)::Int
        return duration(t) + 1
    end

    # Completed contract years at the start of month t, ``duration_mth(t) // 12``.
    @cell function duration(t)::Int
        return fld(duration_mth(t), 12)
    end

    # The attained age (ANB) during month t, ``age_at_entry() + duration(t)``.
    @cell function age(t)::Int
        return age_at_entry() + duration(t)
    end

    # The index of the guarantee period containing month t, on the policy clock.
    @cell function gp_index(t)::Int
        return fld(duration_mth(t), 12 * guar_period()) + 1
    end

    # The first **policy** month of the guarantee period containing month t.
    @cell function gp_start_month(t)::Int
        return 12 * guar_period() * (gp_index(t) - 1)
    end

    # True in the 30-day guarantee-period-end window [S1][S2][S5][S6].
    @cell function in_gp_window(t)::Bool
        if !is_active(t)
            return false
        end
        n12 = 12 * guar_period()
        d = duration_mth(t)
        if d <= 0 || mod(d, n12) != 0
            return false
        end
        if is_annual_redeclare()
            return d == n12
        end
        return true
    end

    # The **policy** month at which the credited rate in force at month t was declared.
    @cell function redeclare_month(t)::Int
        n12 = 12 * guar_period()
        if duration_mth(t) < n12
            return 0
        end
        if is_rollover()
            return n12 * (gp_index(t) - 1)
        end
        return 12 * duration(t)
    end

    # Step-function lookup of column ``name`` in the model point's rate scenario.
    @cell function scenario_rate(t, name)::Float64
        s = scenario_number()
        if t < data.scenario_first_mths[s + 1]
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the rate scenario sets no level of the point's scenario at t = $(t)")))
        end
        m = min(t, data.scenario_last_mth)
        if name == MVA_REF_YIELD
            return Float64(data.mva_ref_yield_array[s + 1, m + 1])
        elseif name == MARKET_RATE
            return Float64(data.market_rate_array[s + 1, m + 1])
        end
        throw(ErrorException(string("ValueError: ", "invalid name")))
    end

    # MR(t): the market competitor rate driving renewal declarations and dynamic lapse.
    @cell function market_rate(t)::Float64
        return scenario_rate(t, MARKET_RATE)
    end

    # it: the MVA reference yield at month t, from the scenario table **[std]**.
    @cell function mva_ref_yield(t)::Float64
        return scenario_rate(t, MVA_REF_YIELD)
    end

    # i_cr(t): the declared credited rate in force, effective annual.
    @cell function credit_rate(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if duration_mth(t) < 12 * guar_period()
            return declared_rate_initial()
        end
        m = redeclare_month(t) - duration_mth_init()
        if m < t_entry()
            return credit_rate_init()
        end
        floor_rate = gmir()
        renewal = market_rate(m) - renewal_spread
        return max(floor_rate, renewal)
    end

    # The monthly credited rate, ``(1 + i_cr(t))^(1/12) - 1``.
    @cell function credit_rate_mth(t)::Float64
        return ((1.0 + credit_rate(t)) ^ (1.0 / 12.0)) - 1.0
    end

    # The monthly GMSV accumulation rate, ``(1 + i_nf)^(1/12) - 1``.
    @cell function mgsv_rate_mth()::Float64
        return ((1.0 + mgsv_rate()) ^ (1.0 / 12.0)) - 1.0
    end

    # AV(-1): the account value per contract entering month 0, the ``av_pp_init`` column.
    @cell function av_pp_init()::Float64
        return Float64(data.av_pp_init[idx + 1])
    end

    # Premium credited to the account value per contract, in the issue month.
    @cell function prem_to_av_pp(t)::Float64
        if duration_mth(t) == 0
            return premium_pp() * (1.0 - load_prem_rate)
        end
        return 0.0
    end

    # The gross withdrawal scheduled for month t in *withdrawal_table.csv*, else zero.
    @cell function wd_scheduled_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        m = duration_mth(t)
        if m > data.wd_last_mth
            return 0.0
        end
        return Float64(data.wd_amount_array[wd_schedule_number() + 1, m + 1])
    end

    # W(t): the gross amount removed from the account value at BOM of month t.
    @cell function wd_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        util = 0.0
        if !iszero(free_wd_util) && mod(duration_mth(t), 12) == 0
            util = free_wd_util * free_wd_allow(policy_year(t))
        end
        return wd_scheduled_pp(t) + util
    end

    # AV(t): account value per contract at the end of month t (closing balance).
    @cell function av_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        opening = t > t_entry() ? av_pp(t - 1) : av_pp_init()
        return (opening + prem_to_av_pp(t) - wd_pp(t)) * (1.0 + credit_rate_mth(t))
    end

    # Account value per contract at month t, read at the point given by ``timing``.
    @cell function av_pp_at(t, timing)::Float64
        if timing == BEF_WD
            if !is_active(t)
                return 0.0
            end
            opening = t > t_entry() ? av_pp(t - 1) : av_pp_init()
            return opening + prem_to_av_pp(t)
        elseif timing == BEF_INV
            return av_pp_at(t, BEF_WD) - wd_pp(t)
        elseif timing == EOM
            return av_pp(t)
        else
            throw(ErrorException(string("ValueError: ", "invalid timing")))
        end
    end

    # Interest credited to one contract's account value at the end of month t.
    @cell function inv_income_pp(t)::Float64
        return av_pp_at(t, BEF_INV) * credit_rate_mth(t)
    end

    # Cumulative interest credited to one contract from issue to the end of month t.
    @cell function interest_credited_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        prior = t > t_entry() ? interest_credited_pp(t - 1) : interest_credited_pp_init()
        return prior + inv_income_pp(t)
    end

    # Premium less prior withdrawals accumulated at the GMIR, at the end of month t.
    @cell function prem_accum_gmir_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        opening = t > t_entry() ? prem_accum_gmir_pp(t - 1) : prem_accum_gmir_pp_init()
        premium = duration_mth(t) == 0 ? premium_pp() : 0.0
        return (opening + premium - wd_pp(t)) * ((1.0 + gmir()) ^ (1.0 / 12.0))
    end

    # FWB(y): the free-withdrawal base fixed at the start of contract year y.
    @cell function free_wd_base(y)::Float64
        if y <= 1
            return premium_pp()
        end
        return av_pp_at(12 * (y - 1) - duration_mth_init(), BEF_WD)
    end

    # The free-withdrawal allowance for contract year y, non-cumulative [S4][S16].
    @cell function free_wd_allow(y)::Float64
        start = 12 * (y - 1) - duration_mth_init()
        if y > 1 && start <= t_entry()
            return free_wd_allow_init()
        end
        if is_pct_av()
            return free_wd_rate() * free_wd_base(y)
        elseif is_interest_only()
            if y <= 1
                return 0.0
            end
            prior = start - 13 >= t_entry() ? interest_credited_pp(start - 13) : interest_credited_pp_prev_anniv_init()
            return interest_credited_pp(start - 1) - prior
        else
            throw(ErrorException(string("ValueError: ", "invalid free_wd_rule")))
        end
    end

    # FW(t): the unused free-withdrawal allowance at BOM of month t, before W(t).
    @cell function free_wd_avail(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if mod(duration_mth(t), 12) == 0
            return free_wd_allow(policy_year(t))
        end
        if t > t_entry()
            return free_wd_avail(t - 1) - wd_free_pp(t - 1)
        end
        return free_wd_remain_init()
    end

    # The portion of W(t) covered by the free allowance, hence free of charge and MVA.
    @cell function wd_free_pp(t)::Float64
        withdrawal = wd_pp(t)
        allowance = free_wd_avail(t)
        return min(withdrawal, allowance)
    end

    # The unused free-withdrawal allowance after month t's withdrawal.
    @cell function free_wd_remain(t)::Float64
        return free_wd_avail(t) - wd_free_pp(t)
    end

    # E(t) for a partial withdrawal: ``max(0, W(t) - FW(t))`` [S8][S9][S10].
    @cell function wd_excess_pp(t)::Float64
        if free_wd_mva_exempt()
            return max(0.0, wd_pp(t) - free_wd_avail(t))
        end
        return wd_pp(t)
    end

    # E(t) for a full surrender at the end of month t: ``AV(t) - FW(t)`` [S8][S11].
    @cell function surr_excess_pp(t)::Float64
        if free_wd_mva_exempt()
            return max(0.0, av_pp(t) - free_wd_remain(t))
        end
        return av_pp(t)
    end

    # The surrender charge schedule in force: ``INITIAL``, ``RENEWAL`` or ``NONE``.
    @cell function surr_charge_id(t)::Int
        if gp_index(t) <= 1
            return INITIAL
        end
        if is_annual_redeclare()
            return NONE
        end
        return RENEWAL
    end

    # sc_clock: the contract year within the schedule in force, 1..n.
    @cell function surr_charge_year(t)::Int
        return policy_year(t) - guar_period() * (gp_index(t) - 1)
    end

    # The attained-age cap on the surrender charge in month t [S1] [S2].
    @cell function surr_charge_age_cap(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return surr_charge_age_cap_at(age(t))
    end

    # The attained-age cap on the surrender charge at attained age ``a``, from its table.
    @cell function surr_charge_age_cap_at(a)::Float64
        lo = data.surr_charge_age_cap_first
        hi = data.surr_charge_age_cap_last
        if a < lo
            return 1.0
        end
        return Float64(data.surr_charge_age_cap_array[min(a, hi) + 1])
    end

    # sc(y): the surrender charge rate in force at month t.
    @cell function surr_charge_rate(t)::Float64
        if !is_active(t)
            return 0.0
        end
        schedule = surr_charge_id(t)
        if schedule == NONE || in_gp_window(t)
            return 0.0
        end
        y = surr_charge_year(t)
        if y < 1 || y > data.surr_charge_last_years[schedule + 1]
            return 0.0
        end
        rate = Float64(data.surr_charge_array[schedule + 1, y + 1])
        cap = surr_charge_age_cap(t)
        return min(rate, cap)
    end

    # T(t): the MVA duration in years at the end of month t [S8].
    @cell function mva_term(t)::Float64
        if !is_active(t)
            return 0.0
        end
        d = duration_mth(t)
        if is_annual_redeclare() && d >= 12 * guar_period()
            return 0.0
        end
        months_to_year_end = 12 * policy_year(t) - (d + 1)
        return months_to_year_end / 12.0 + mva_term_years(t)
    end

    # The whole years of T(t): the MVA period's years left after the current one, an int.
    @cell function mva_term_years(t)::Int
        if !is_active(t)
            return 0
        end
        if is_annual_redeclare() && duration_mth(t) >= 12 * guar_period()
            return 0
        end
        return guar_period() * gp_index(t) - policy_year(t)
    end

    # True when an MVA applies at month t.
    @cell function mva_in_force(t)::Bool
        if !is_active(t)
            return false
        end
        return mva_term(t) > 0.0 && !in_gp_window(t)
    end

    # i0: the reference yield locked at the start of the current guarantee period.
    @cell function mva_ref_yield_locked(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if gp_index(t) <= 1
            return mva_ref_yield_at_issue()
        end
        m = gp_start_month(t) - duration_mth_init()
        return m >= t_entry() ? mva_ref_yield(m) : mva_ref_yield_locked_init()
    end

    # F_s: the declared-differential adjustment factor by years remaining [S14].
    @cell function mva_duration_factor(t)::Float64
        if !is_active(t)
            return 0.0
        end
        column = credit_rate(t) < mva_factor_rate_split ? 0 : 1
        years = mva_term(t)
        last = data.mva_factor_last_year
        lower = mva_term_years(t)
        if lower >= last
            return Float64(data.mva_factor_array[last + 1, column + 1])
        end
        f0 = Float64(data.mva_factor_array[lower + 1, column + 1])
        f1 = Float64(data.mva_factor_array[lower + 1 + 1, column + 1])
        return f0 + (f1 - f0) * (years - lower)
    end

    # mu(t): the market value adjustment rate at month t, signed and dimensionless.
    @cell function mva_rate(t)::Float64
        if !mva_in_force(t)
            return 0.0
        end
        if is_linear_duration()
            return (mva_ref_yield_locked(t) - mva_ref_yield(t)) * mva_term(t)
        elseif is_geometric()
            locked = 1.0 + mva_ref_yield_locked(t)
            current = 1.0 + mva_ref_yield(t) + mva_admin_spread
            if current == 0.0
                throw(DivideError())
            end
            return ((locked / current) ^ (mva_term(t))) - 1.0
        elseif is_declared_differential()
            return (credit_rate(t) - market_rate(t)) * mva_duration_factor(t)
        else
            throw(ErrorException(string("ValueError: ", "invalid mva_family")))
        end
    end

    # C(t): the surrender charge on a full surrender at the end of month t.
    @cell function surr_charge_pp(t)::Float64
        return surr_charge_rate(t) * surr_excess_pp(t)
    end

    # M(t): the capped MVA on a full surrender at the end of month t.
    @cell function mva_pp(t)::Float64
        base = surr_excess_pp(t)
        raw = mva_rate(t) * base
        if is_cap_none()
            return raw
        end
        charge = surr_charge_rate(t) * base
        if is_cap_sym_sc()
            return max(-charge, min(charge, raw))
        elseif is_cap_min_sc_interest()
            limit = min(charge, interest_credited_pp(t))
            return max(-limit, min(limit, raw))
        elseif is_cap_asym_sc_snfl()
            return min(charge, raw)
        elseif is_cap_gmir_floor()
            return max(raw, prem_accum_gmir_pp(t) - av_pp(t))
        else
            throw(ErrorException(string("ValueError: ", "invalid mva_cap_rule")))
        end
    end

    # The surrender charge on month t's partial withdrawal.
    @cell function wd_charge_pp(t)::Float64
        return surr_charge_rate(t) * wd_excess_pp(t)
    end

    # The capped MVA on month t's partial withdrawal.
    @cell function wd_mva_pp(t)::Float64
        base = wd_excess_pp(t)
        raw = mva_rate(t) * base
        if is_cap_none()
            return raw
        end
        charge = surr_charge_rate(t) * base
        if is_cap_sym_sc()
            return max(-charge, min(charge, raw))
        elseif is_cap_min_sc_interest()
            limit = min(charge, interest_credited_pp(t))
            return max(-limit, min(limit, raw))
        elseif is_cap_asym_sc_snfl()
            return min(charge, raw)
        elseif is_cap_gmir_floor()
            return max(raw, prem_accum_gmir_pp(t) - av_pp(t))
        else
            throw(ErrorException(string("ValueError: ", "invalid mva_cap_rule")))
        end
    end

    # The cash paid on month t's withdrawal, ``W(t) + M(t) - C(t)``.
    @cell function wd_payment_pp(t)::Float64
        return wd_pp(t) + wd_mva_pp(t) - wd_charge_pp(t)
    end

    # SV(t): the gross surrender value, ``AV(t) + M(t) - C(t)``, before the floor.
    @cell function surr_value_pp(t)::Float64
        return av_pp(t) + mva_pp(t) - surr_charge_pp(t)
    end

    # SB(t): the surrender benefit actually paid, ``max(SV(t), MGSV(t))`` [S8][S9][S12].
    @cell function surr_benefit_pp(t)::Float64
        cash = surr_value_pp(t)
        guaranteed = mgsv_pp(t)
        return max(cash, guaranteed)
    end

    # MGSV(-1): the Model #805 floor per contract entering month 0.
    @cell function mgsv_pp_init()::Float64
        return Float64(data.mgsv_pp_init[idx + 1])
    end

    # The consideration the Model #805 floor opens with, per contract, in the issue month.
    @cell function prem_to_mgsv_pp(t)::Float64
        if duration_mth(t) == 0
            return net_consideration_ratio * premium_pp()
        end
        return 0.0
    end

    # c(t): the monthly slice of the annual contract charge deducted from the floor.
    @cell function mgsv_charge_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return mgsv_annual_charge() / 12.0
    end

    # d(t): the withdrawal deducted from the Model #805 floor in month t.
    @cell function mgsv_wd_deduct_pp(t)::Float64
        if is_wd_gross()
            return wd_pp(t)
        elseif is_wd_net_of_charges()
            return wd_payment_pp(t)
        else
            throw(ErrorException(string("ValueError: ", "invalid mgsv_wd_convention")))
        end
    end

    # MGSV(t): the Model #805 minimum guaranteed surrender value at end of month t.
    @cell function mgsv_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        opening = t > t_entry() ? mgsv_pp(t - 1) : mgsv_pp_init()
        return (opening + prem_to_mgsv_pp(t) - mgsv_wd_deduct_pp(t) - mgsv_charge_pp(t)) * (1.0 + mgsv_rate_mth())
    end

    # The annual mortality rate at the attained age and sex, from *mort_table.csv*.
    @cell function mort_rate(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return mort_rate_at(age(t))
    end

    # The annual mortality rate at attained age ``a`` for the point's sex.
    @cell function mort_rate_at(a)::Float64
        s = mort_schedule()
        if a < data.mort_age_firsts[s + 1] || a > data.mort_age_lasts[s + 1]
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the mortality table gives no rate at attained age $(a)")))
        end
        return Float64(data.mort_table_array[s + 1, a + 1])
    end

    # q(t): the monthly mortality rate, ``1 - (1 - q_x)^(1/12)``.
    @cell function mort_rate_mth(t)::Float64
        return 1.0 - ((1.0 - mort_rate(t)) ^ (1.0 / 12.0))
    end

    # G: the VM-22 GMIR factor stepping the base lapse rate [R2 6.B.5].
    @cell function gmir_factor()::Float64
        rate = gmir()
        if rate <= gmir_band_low
            return gmir_factor_low
        elseif rate <= gmir_band_high
            return gmir_factor_mid
        else
            return gmir_factor_high
        end
    end

    # Base(y): the prescribed base lapse rate for the contract year containing month t.
    @cell function lapse_rate_base(t)::Float64
        if !is_active(t)
            return 0.0
        end
        year = policy_year(t)
        n = guar_period()
        if is_rollover()
            if year > n && mod(year - 1, n) == 0
                return lapse_base_shock
            end
            return lapse_base_igp
        end
        if year <= n
            return lapse_base_igp
        elseif year == n + 1
            return lapse_base_shock
        elseif year == n + 2
            return lapse_base_post1
        elseif year == n + 3
            return lapse_base_post2
        else
            return lapse_base_ult
        end
    end

    # X: the dynamic-lapse exponent [R2].
    @cell function lapse_dyn_exponent(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if policy_year(t) <= guar_period()
            return lapse_exp_sc
        end
        return lapse_exp_post
    end

    # Market(t): the credited-minus-competitor response of the VM-22 dynamic lapse form.
    @cell function lapse_dyn_market(t)::Float64
        if !is_active(t)
            return 0.0
        end
        cr = credit_rate(t)
        mr = market_rate(t)
        power = lapse_dyn_exponent(t)
        if cr >= mr
            return -lapse_slope * ((cr - mr) ^ (power))
        elseif cr >= mr - lapse_buffer
            return 0.0
        else
            return lapse_slope * ((mr - lapse_buffer - cr) ^ (power))
        end
    end

    # Rate(t): the dynamic term gated by the surrender-charge and negative-MVA haircut.
    @cell function lapse_dyn_rate(t)::Float64
        if !is_active(t)
            return 0.0
        end
        benefit = surr_benefit_pp(t)
        account = av_pp(t)
        if account == 0.0
            throw(DivideError())
        end
        haircut = 1.0 - benefit / account
        return lapse_dyn_market(t) * max(0.0, 1.0 - lapse_itm_gate * haircut)
    end

    # Phi_MVA(t): the factor multiplying the dynamic term while an MVA is in force.
    @cell function mva_lapse_factor_at(t)::Float64
        return mva_in_force(t) ? mva_lapse_factor : 1.0
    end

    # w_annual(t): ``clamp(Base(y) G + Rate(t) Phi_MVA(t), 0.005, 0.90)`` [R2 6.B.5].
    @cell function lapse_rate(t)::Float64
        if !is_active(t)
            return 0.0
        end
        rate = lapse_rate_base(t) * gmir_factor() + lapse_dyn_rate(t) * mva_lapse_factor_at(t)
        return min(lapse_rate_max, max(lapse_rate_min, rate))
    end

    # w(t): the monthly total surrender rate, ``1 - (1 - w_annual)^(1/12)``.
    @cell function lapse_rate_mth(t)::Float64
        return 1.0 - ((1.0 - lapse_rate(t)) ^ (1.0 / 12.0))
    end

    # a(t): the monthly annuitization election rate.
    @cell function annuitization_rate(t)::Float64
        return in_gp_window(t) ? annuitization_rate_window : 0.0
    end

    # l(t-1): the number in force at the **start** of month t, the weight of row t.
    @cell function pols_if(t)::Float64
        return pols_if_at(t, BEF_DECR)
    end

    # Number of contracts issued in month t: ``policy_count()`` in the issue month.
    @cell function pols_new_biz(t)::Float64
        return duration_mth(t) == 0 ? policy_count() : 0.0
    end

    # In-force at month t read at the point given by ``timing``.
    @cell function pols_if_at(t, timing)::Float64
        if timing == BEF_NB
            if !is_active(t)
                return 0.0
            end
            if t == t_entry()
                return pols_if_init()
            end
            return (pols_if_at(t - 1, BEF_NB) + pols_new_biz(t - 1)) * (1.0 - annuitization_rate(t - 1)) * (1.0 - mort_rate_mth(t - 1)) * (1.0 - lapse_rate_mth(t - 1))
        elseif timing == BEF_DECR
            return pols_if_at(t, BEF_NB) + pols_new_biz(t)
        elseif timing == BEF_MORT || timing == BEF_LAPSE || timing == AFT_DECR
            if !is_active(t)
                return 0.0
            end
            pols = pols_if_at(t, BEF_DECR)
            pols = pols * (1.0 - annuitization_rate(t))
            if timing == BEF_MORT
                return pols
            end
            pols = pols * (1.0 - mort_rate_mth(t))
            if timing == BEF_LAPSE
                return pols
            end
            return pols * (1.0 - lapse_rate_mth(t))
        end
        throw(ErrorException(string("ValueError: ", "invalid timing")))
    end

    # Annuitization elections in month t, taken at BOM before crediting.
    @cell function pols_annuitization(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return pols_if_at(t, BEF_DECR) * annuitization_rate(t)
    end

    # Deaths in month t, on the in-force net of annuitization elections.
    @cell function pols_death(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return pols_if_at(t, BEF_MORT) * mort_rate_mth(t)
    end

    # Full surrenders in month t, on the survivors of annuitization and mortality.
    @cell function pols_lapse(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return pols_if_at(t, BEF_LAPSE) * lapse_rate_mth(t)
    end

    # Deemed-maturity annuitizations, non-zero only in the last covered month.
    @cell function pols_maturity(t)::Float64
        if duration_mth(t) != maturity_mth() - 1
            return 0.0
        end
        return pols_if_at(t, AFT_DECR)
    end

    # The number of contracts leaving in month t by benefit ``kind``.
    @cell function pols_decr(t, kind)::Float64
        if kind == DEATH
            return pols_death(t)
        elseif kind == LAPSE
            return pols_lapse(t)
        elseif kind == ANNUITIZATION
            return pols_annuitization(t)
        elseif kind == MATURITY
            return pols_maturity(t)
        else
            throw(ErrorException(string("ValueError: ", "invalid kind")))
        end
    end

    # The amount transferred to the payout model on an annuitization election.
    @cell function annuitization_pp(t)::Float64
        account = av_pp_at(t, BEF_INV)
        if in_gp_window(t)
            return account
        end
        excess = free_wd_mva_exempt() ? max(0.0, account - free_wd_remain(t)) : account
        return account - surr_charge_rate(t) * excess
    end

    # The benefit paid per contract in month t by ``kind``.
    @cell function claim_pp(t, kind)::Float64
        if kind == DEATH
            account = av_pp(t)
            benefit = surr_benefit_pp(t)
            return max(account, benefit)
        elseif kind == LAPSE
            return surr_benefit_pp(t)
        elseif kind == ANNUITIZATION
            return annuitization_pp(t)
        elseif kind == MATURITY
            account = av_pp(t)
            guaranteed = mgsv_pp(t)
            return max(account, guaranteed)
        else
            throw(ErrorException(string("ValueError: ", "invalid kind")))
        end
    end

    # Premium income: the single purchase payment, on the contracts issued in month t.
    @cell function premiums(t)::Float64
        return premium_pp() * pols_new_biz(t)
    end

    # Withdrawal payments in month t: ``(W(t) + M(t) - C(t))`` weighted by ``l(t-1)``.
    @cell function withdrawals(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return wd_payment_pp(t) * pols_if(t)
    end

    # Benefit outgo in month t, for one ``kind`` or, with ``ALL``, all four.
    @cell function claims(t, kind)::Float64
        if kind == ALL
            return claims(t, DEATH) + claims(t, LAPSE) + claims(t, ANNUITIZATION) + claims(t, MATURITY)
        end
        return claim_pp(t, kind) * pols_decr(t, kind)
    end

    # Acquisition commission: 2.00% of premium paid at issue, in the issue month **[std]**.
    @cell function commissions(t)::Float64
        return comm_rate_acq * premiums(t)
    end

    # Premium tax on the purchase payment, 0% **[std]** [S3][S16].
    @cell function premium_taxes(t)::Float64
        return premium_tax_rate() * premiums(t)
    end

    # The expense inflation factor in month t, ``(1 + inflation_rate) ** (t // 12)``.
    @cell function inflation_factor(t)::Float64
        return inflation_factor_for_year(fld(t, 12))
    end

    @cell function inflation_factor_for_year(year)::Float64
        return ((1.0 + inflation_rate) ^ (year))
    end

    # Insurer expenses: acquisition on new business and inflating maintenance **[std]**.
    @cell function expenses(t)::Float64
        if !is_active(t)
            return 0.0
        end
        acquisition = expense_acq * pols_new_biz(t)
        maintenance = expense_maint / 12.0 * inflation_factor(t)
        return acquisition + maintenance * pols_if(t)
    end

    # Net cash flow in month t.
    @cell function net_cf(t)::Float64
        return premiums(t) - withdrawals(t) - claims(t, ALL) - commissions(t) - expenses(t) - premium_taxes(t)
    end

    # The IRC 72 investment in the contract at the start of month ``t_entry()`` [R6].
    @cell function tax_basis_pp_init()::Float64
        return Float64(data.tax_basis_pp_init[idx + 1])
    end

    # Months remaining in the current guarantee period at the end of month t.
    @cell function gp_end(t)::Int
        return 12 * guar_period() * gp_index(t) - (duration_mth(t) + 1)
    end

    # The income-first taxable portion of month t's withdrawal [R6 72(e)(3)(A)].
    @cell function taxable_wd_pp(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        opening_basis = t > t_entry() ? tax_basis_pp(t - 1) : tax_basis_pp_init()
        gain = max(0.0, av_pp_at(t, BEF_WD) - opening_basis)
        return min(wd_pp(t), gain)
    end

    # basis(t): the IRC 72 investment in the contract at the end of month t [R6].
    @cell function tax_basis_pp(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        opening = t > t_entry() ? tax_basis_pp(t - 1) : tax_basis_pp_init()
        return opening - (wd_pp(t) - taxable_wd_pp(t))
    end

    # The account value released per contract by a claim of ``kind``.
    @cell function claim_from_av_pp(t, kind)::Float64
        if kind == ANNUITIZATION
            return av_pp_at(t, BEF_INV)
        elseif kind == DEATH || kind == LAPSE || kind == MATURITY
            return av_pp(t)
        else
            throw(ErrorException(string("ValueError: ", "invalid kind")))
        end
    end

    # Premium credited to the account value, on the contracts issued in month t.
    @cell function prem_to_av(t)::Float64
        return prem_to_av_pp(t) * pols_new_biz(t)
    end

    # The account value released by a claim of ``kind``, in-force weighted.
    @cell function claims_from_av(t, kind)::Float64
        return claim_from_av_pp(t, kind) * pols_decr(t, kind)
    end

    # Benefit paid less the account value released, ``claims - claims_from_av``.
    @cell function claims_over_av(t, kind)::Float64
        if kind == ALL
            return claims_over_av(t, DEATH) + claims_over_av(t, LAPSE) + claims_over_av(t, ANNUITIZATION) + claims_over_av(t, MATURITY)
        end
        return claims(t, kind) - claims_from_av(t, kind)
    end

    # The in-force weighted account value at month t; see :func:`av_pp_at` for ``timing``.
    @cell function av_at(t, timing)::Float64
        if timing == BEF_WD
            return av_pp_at(t, BEF_WD) * pols_if(t)
        elseif timing == BEF_INV
            return av_pp_at(t, BEF_INV) * pols_if_at(t, BEF_MORT)
        elseif timing == EOM
            return av_pp(t) * pols_if_at(t + 1, BEF_NB)
        else
            throw(ErrorException(string("ValueError: ", "invalid timing")))
        end
    end

    # Interest credited to the whole block in month t.
    @cell function inv_income(t)::Float64
        return av_at(t, BEF_INV) * credit_rate_mth(t)
    end

    # The account value released by month t's withdrawals, gross of charge and MVA.
    @cell function wd_from_av(t)::Float64
        return wd_pp(t) * pols_if(t)
    end

    # The change in the block's account value over month t.
    @cell function av_change(t)::Float64
        opening = t > t_entry() ? av_at(t - 1, EOM) : av_pp_init() * pols_if_init()
        return av_at(t, EOM) - opening
    end

    # Account value roll-forward residual in month t; zero to floating point.
    @cell function check_av_roll_fwd_resid(t)::Float64
        expected = prem_to_av(t) - wd_from_av(t) + inv_income(t) - claims_from_av(t, ANNUITIZATION) - claims_from_av(t, DEATH) - claims_from_av(t, LAPSE) - claims_from_av(t, MATURITY)
        return av_change(t) - expected
    end

    # True when the account value roll-forward closes in every projected month.
    @cell function check_av_roll_fwd()::Bool
        tol = check_tol_av * max(policy_count(), 1.0)
        for t in 0:(proj_len() - 1)
            if abs(check_av_roll_fwd_resid(t)) > tol
                return false
            end
        end
        return true
    end

    # In-force roll-forward residual in month t; zero to floating point.
    @cell function check_pols_roll_fwd_resid(t)::Float64
        return pols_if(t) - pols_if_at(t + 1, BEF_NB) - pols_annuitization(t) - pols_death(t) - pols_lapse(t) - pols_maturity(t)
    end

    # True when the in-force roll-forward closes in every projected month.
    @cell function check_pols_roll_fwd()::Bool
        tol = check_tol_pols * max(policy_count(), 1.0)
        for t in 0:(proj_len() - 1)
            if abs(check_pols_roll_fwd_resid(t)) > tol
                return false
            end
        end
        return true
    end
end

# The Model #805 indexed nonforfeiture rate at a 5-year CMT level [R1 4.B].
function mgsv_rate_statutory(policy, cmt5::Float64)::Float64
        step = policy.assumptions.mgsv_stat_step
        if step == 0.0
            throw(DivideError())
        end
        rounded = floor(cmt5 / step + 0.5) * step
        return max(policy.assumptions.mgsv_stat_floor, min(policy.assumptions.mgsv_stat_cap, rounded - policy.assumptions.mgsv_stat_spread))
end

# True when the contract GMSV rate meets the statutory minimum [R1 4.B].
function mgsv_rate_is_compliant(policy, cmt5::Float64)::Bool
        return mgsv_rate(policy) >= mgsv_rate_statutory(policy, cmt5)
end

# The whole-year maturity at which the distribution yield is read [S4].
function mva_ref_term_years(policy, tau::Float64)::Int
        return min(guar_period(policy), trunc(Int, ceil(tau)))
end
end
