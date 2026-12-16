module VA

using ..NativeCells

"The scalar References read by bare name (refs.json)."
struct Refs
    check_tol_pols::Float64
    check_tol_charge::Float64
    check_tol_av::Float64
    PRE_ISSUE::Int
    EXPIRED::Int
    DEPLETED::Int
    ACCUM::Int
    issue_age_min::Int
    issue_age_max::Int
    glwb_issue_age_max::Int
    gmdb_issue_age_max::Int
    subaccount_id_max::Int
    omega_age::Int
    asset_charge_me::Float64
    asset_charge_admin::Float64
    phi_glwb_curr::Float64
    phi_glwb_max::Float64
    phi_gmdb_curr::Float64
    fee_increase_max::Float64
    fee_reset_years::Int
    maint_fee::Float64
    maint_fee_waiver_av::Float64
    free_wd_rate::Float64
    surr_charge_years::Int
    bonus_pct::Float64
    bonus_period_years::Int
    bonus_restart_age::Int
    gwb_cap::Float64
    gwb_adj_pct::Float64
    gwb_adj_age::Int
    gwb_adj_min_year::Int
    rollup_pct_young::Float64
    rollup_pct_old::Float64
    rollup_age_split::Int
    gmdb_growth_cutoff_age::Int
    forlife_age::Int
    av_depletion_threshold::Float64
    lapse_rate_sc::Float64
    lapse_rate_shock::Float64
    lapse_rate_ult::Float64
    lapse_itm_upper::Float64
    lapse_itm_lower::Float64
    lapse_itm_mult_coef::Float64
    lapse_itm_threshold::Float64
    lapse_wd_year_factor::Float64
    vix_fee_coef::Float64
    vix_divisor::Float64
    vix_offset::Float64
    vix_band::Float64
    vix_corridor_lo::Float64
    vix_corridor_hi::Float64
    cmt_spread::Float64
    cmt_spread_predraw::Float64
    cmt_round_step::Float64
    cmt_floor::Float64
    cmt_cap::Float64
    expense_maint::Float64
    expense_base_year::Int
    valuation_year::Int
    expense_av_rate::Float64
    inflation_rate::Float64
    expense_acq::Float64
    comm_rate_acq::Float64
    BEF_NB::Int
    BEF_DECR::Int
    BEF_LAPSE::Int
    AFT_DECR::Int
    BEF_PREM::Int
    BEF_WD::Int
    BEF_INV::Int
    BEF_FEE::Int
    EOM::Int
    BEF_ANNIV::Int
    DEATH::Int
    LAPSE::Int
    MATURITY::Int
    ALL::Int
    VIX_SQ::Int
    CMT10::Int
end

"The input data read as `data.NAME` (data.json, data/NAME.bin)."
struct Data
    adj_pp_init::Array{Float64,1}
    age_at_entry::Array{Int,1}
    alloc_array::Array{Float64,2}
    bb_pp_init::Array{Float64,1}
    bonus_end_init::Array{Int,1}
    cdsc_last_years::Array{Int,1}
    cdsc_number::Array{Int,1}
    cmt10_array::Array{Float64,2}
    duration_mth::Array{Int,1}
    free_wd_used_cum_pp_ytd_init::Array{Float64,1}
    fund_expense_array::Array{Float64,2}
    fund_held::Array{Int,2}
    fund_set_number::Array{Int,1}
    fund_sub_count::Array{Int,1}
    fund_sub_id_last::Array{Int,1}
    fund_sub_ids::Array{Int,2}
    gawa_grid_number::Array{Int,1}
    gawa_last_band::Array{Int,1}
    gawa_pct_array::Array{Float64,2}
    gawa_pct_init::Array{Float64,1}
    gawa_pct_zero_by_point::Array{Int,1}
    gawa_pp_init::Array{Float64,1}
    gmdb_dfd_acc_pp_ytd_init::Array{Float64,1}
    gmdb_factor_acc_ytd_init::Array{Float64,1}
    gwb_pp_init::Array{Float64,1}
    has_wd_init::Array{Int,1}
    is_fee_reset_none::Array{Int,1}
    is_fee_reset_quinquennial::Array{Int,1}
    is_fee_reset_vix::Array{Int,1}
    is_gmdb_basic::Array{Int,1}
    is_gmdb_ratchet::Array{Int,1}
    is_gmdb_rollup::Array{Int,1}
    is_rollup_cmt_linked::Array{Int,1}
    is_rollup_fixed::Array{Int,1}
    is_stepup_annual::Array{Int,1}
    is_stepup_highest_quarterly::Array{Int,1}
    mort_age_base::Int
    mort_age_firsts::Array{Int,1}
    mort_age_lasts::Array{Int,1}
    mort_last_age::Int
    mort_schedule::Array{Int,1}
    mort_table_array::Array{Float64,2}
    np_pp_init::Array{Float64,1}
    phi_glwb_init::Array{Float64,1}
    point_id::Array{Int,1}
    policy_count::Array{Float64,1}
    prem_amount_array::Array{Float64,2}
    premium::Array{Float64,1}
    premium_tax_rate::Array{Float64,1}
    rate_first_mths::Array{Int,1}
    rate_scenario_number::Array{Int,1}
    rb_pp_init::Array{Float64,1}
    rb_pp_prev_anniv_init::Array{Float64,1}
    read_last_age::Int
    read_last_mth::Int
    read_last_sub_id::Int
    return_array::Array{Float64,3}
    return_first_mths::Array{Int,2}
    return_scenario_number::Array{Int,1}
    rp_pp_init::Array{Float64,1}
    sa_pp_init_array::Array{Float64,2}
    stepup_base_pp_ytd_init::Array{Float64,1}
    sum_wd_pp_ytd_init::Array{Float64,1}
    surr_charge_rate_array::Array{Float64,2}
    txn_number::Array{Int,1}
    vix_sq_array::Array{Float64,2}
    wd_amount_array::Array{Float64,2}
    wd_intensity::Array{Float64,1}
    wd_start_age::Array{Int,1}
    wd_this_year_init::Array{Int,1}
end
const POLICY_FIELDS = (:adj_pp_init, :age_at_entry, :bb_pp_init, :bonus_end_init, :cdsc_number, :duration_mth, :free_wd_used_cum_pp_ytd_init, :fund_set_number, :gawa_grid_number, :gawa_pct_init, :gawa_pct_zero_by_point, :gawa_pp_init, :gmdb_dfd_acc_pp_ytd_init, :gmdb_factor_acc_ytd_init, :gwb_pp_init, :has_wd_init, :is_fee_reset_none, :is_fee_reset_quinquennial, :is_fee_reset_vix, :is_gmdb_basic, :is_gmdb_ratchet, :is_gmdb_rollup, :is_rollup_cmt_linked, :is_rollup_fixed, :is_stepup_annual, :is_stepup_highest_quarterly, :mort_schedule, :np_pp_init, :phi_glwb_init, :point_id, :policy_count, :premium, :premium_tax_rate, :rate_scenario_number, :rb_pp_init, :rb_pp_prev_anniv_init, :return_scenario_number, :rp_pp_init, :sa_pp_init_array, :stepup_base_pp_ytd_init, :sum_wd_pp_ytd_init, :txn_number, :wd_intensity, :wd_start_age, :wd_this_year_init,)

@cells begin

    # The label of the selected model point, its ``point_id``, from ``Data.point_id``.
    @cell function point_id()::Int
        return trunc(Int, data.point_id[idx + 1])
    end

    # x: the issue age (ANB) of the selected model point.
    @cell function age_at_entry()::Int
        return trunc(Int, data.age_at_entry[idx + 1])
    end

    # The number ``Data`` gives the point's ``sex``, by which its mortality is read.
    @cell function mort_schedule()::Int
        return trunc(Int, data.mort_schedule[idx + 1])
    end

    # The number of contracts the model point stands for, its ``policy_count`` column.
    @cell function policy_count()::Float64
        return Float64(data.policy_count[idx + 1])
    end

    # l(-1): contracts in force at the valuation date, before any month-0 event.
    @cell function pols_if_init()::Float64
        return duration_mth_init() > 0 ? policy_count() : 0.0
    end

    # tau: premium tax deducted from the purchase payment, 0% **[std]**, 0-3.5% [S2].
    @cell function premium_tax_rate()::Float64
        return Float64(data.premium_tax_rate[idx + 1])
    end

    # The single purchase payment, paid at the beginning of the issue month.
    @cell function premium_single()::Float64
        return Float64(data.premium[idx + 1])
    end

    # The number ``Data`` gives the point's ``fund_set``, by which its funds are read.
    @cell function fund_set_number()::Int
        return trunc(Int, data.fund_set_number[idx + 1])
    end

    # The number of subaccounts the point's fund set holds.
    @cell function subaccount_count()::Int
        return trunc(Int, data.fund_sub_count[fund_set_number() + 1])
    end

    # The id of the subaccount at position ``j`` of the point's fund set, in file order.
    @cell function subaccount_id(j)::Int
        f = fund_set_number()
        if data.fund_sub_id_last[f + 1] > data.read_last_sub_id
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the fund set holds subaccount $(data.fund_sub_id_last[f + 1]), past Data.read_last_sub_id, $(data.read_last_sub_id)")))
        end
        if j < 0 || j >= subaccount_count()
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the fund set holds no subaccount at position $(j)")))
        end
        return trunc(Int, data.fund_sub_ids[f + 1, j + 1])
    end

    # alloc[i]: the share of net premium allocated to subaccount i, no rebalancing.
    @cell function alloc(i)::Float64
        f = fund_set_number()
        if i < 1 || i > data.read_last_sub_id || data.fund_held[f + 1, i + 1] == 0
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the fund set holds no subaccount $(i)")))
        end
        return Float64(data.alloc_array[f + 1, i + 1])
    end

    # e_i: the annual fund expense ratio of subaccount i, paid to the fund [S2].
    @cell function fund_expense_rate(i)::Float64
        f = fund_set_number()
        if i < 1 || i > data.read_last_sub_id || data.fund_held[f + 1, i + 1] == 0
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the fund set holds no subaccount $(i)")))
        end
        return Float64(data.fund_expense_array[f + 1, i + 1])
    end

    # The number ``Data`` gives the point's ``glwb_option``, the row of its GAWA% grid.
    @cell function gawa_grid_number()::Int
        return trunc(Int, data.gawa_grid_number[idx + 1])
    end

    # Whether the step-up basis is ``annual_CV``, the column decoded once a point.
    @cell function is_stepup_annual()::Bool
        return !iszero(data.is_stepup_annual[idx + 1])
    end

    # Whether the step-up basis is ``highest_quarterly_CV``, the column decoded.
    @cell function is_stepup_highest_quarterly()::Bool
        return !iszero(data.is_stepup_highest_quarterly[idx + 1])
    end

    # Whether the GMDB election is ``rollup``, the column decoded once a point.
    @cell function is_gmdb_rollup()::Bool
        return !iszero(data.is_gmdb_rollup[idx + 1])
    end

    # Whether the GMDB election is ``ratchet``, the annual ratchet, the column decoded.
    @cell function is_gmdb_ratchet()::Bool
        return !iszero(data.is_gmdb_ratchet[idx + 1])
    end

    # Whether the GMDB election is ``basic``, the return of premium, the column decoded.
    @cell function is_gmdb_basic()::Bool
        return !iszero(data.is_gmdb_basic[idx + 1])
    end

    # The number ``Data`` gives the point's ``cdsc_schedule``, the row of its scale.
    @cell function cdsc_number()::Int
        return trunc(Int, data.cdsc_number[idx + 1])
    end

    # Whether the GLWB fee reset rule is ``none``, the column decoded once a point.
    @cell function is_fee_reset_none()::Bool
        return !iszero(data.is_fee_reset_none[idx + 1])
    end

    # Whether the GLWB fee reset rule is ``quinquennial``, the column decoded.
    @cell function is_fee_reset_quinquennial()::Bool
        return !iszero(data.is_fee_reset_quinquennial[idx + 1])
    end

    # Whether the GLWB fee reset rule is ``vix``, the column decoded once a point.
    @cell function is_fee_reset_vix()::Bool
        return !iszero(data.is_fee_reset_vix[idx + 1])
    end

    # Whether the GMDB roll-up rule is ``fixed``, the column decoded once a point.
    @cell function is_rollup_fixed()::Bool
        return !iszero(data.is_rollup_fixed[idx + 1])
    end

    # Whether the GMDB roll-up rule is ``cmt_linked``, the column decoded once a point.
    @cell function is_rollup_cmt_linked()::Bool
        return !iszero(data.is_rollup_cmt_linked[idx + 1])
    end

    # The attained age at which GLWB withdrawals begin; 70 in the base run **[std]**.
    @cell function wd_start_age()::Int
        return trunc(Int, data.wd_start_age[idx + 1])
    end

    # The fraction of the annual limit withdrawn once activated; 100% **[std]**.
    @cell function wd_intensity()::Float64
        return Float64(data.wd_intensity[idx + 1])
    end

    # The number ``Data`` gives the point's ``scenario_id`` in the return scenarios.
    @cell function return_scenario_number()::Int
        return trunc(Int, data.return_scenario_number[idx + 1])
    end

    # The number ``Data`` gives the point's ``scenario_id`` in the rate scenarios.
    @cell function rate_scenario_number()::Int
        return trunc(Int, data.rate_scenario_number[idx + 1])
    end

    # The number ``Data`` gives the point's ``txn_id``, the row of its programme.
    @cell function txn_number()::Int
        return trunc(Int, data.txn_number[idx + 1])
    end

    # Completed policy months at the valuation date, the ``duration_mth`` column.
    @cell function duration_mth_init()::Int
        return trunc(Int, data.duration_mth[idx + 1])
    end

    # True when the model point is in force at the valuation date, not issued at or after.
    @cell function is_inforce()::Bool
        return duration_mth_init() > 0
    end

    # AV entering month 0, per contract: the sum of the subaccount values carried in.
    @cell function av_pp_init()::Float64
        total = 0.0
        for j in 0:(subaccount_count() - 1)
            total = total + sa_pp_init(subaccount_id(j))
        end
        return total
    end

    # SA_i entering month 0, per contract: the model point's ``sa_pp_init_<i>`` column.
    @cell function sa_pp_init(i)::Float64
        if i < 1 || i > data.read_last_sub_id
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): subaccount ids run from 1 to $(data.read_last_sub_id), Data.read_last_sub_id; there is no subaccount $(i)")))
        end
        return Float64(data.sa_pp_init_array[idx + 1, i + 1])
    end

    # GWB entering month 0, the ``gwb_pp_init`` column.
    @cell function gwb_pp_init()::Float64
        return Float64(data.gwb_pp_init[idx + 1])
    end

    # GAWA entering month 0, the ``gawa_pp_init`` column.
    @cell function gawa_pp_init()::Float64
        return Float64(data.gawa_pp_init[idx + 1])
    end

    # The GAWA% locked by the valuation date; 0 when none has been locked.
    @cell function gawa_pct_init()::Float64
        return Float64(data.gawa_pct_init[idx + 1])
    end

    # Whether a withdrawal was taken before the valuation date, the ``has_wd_init`` column.
    @cell function has_wd_init()::Bool
        return !iszero(data.has_wd_init[idx + 1])
    end

    # Bonus Base entering month 0, the ``bb_pp_init`` column; it initializes at GWB [S1].
    @cell function bb_pp_init()::Float64
        return Float64(data.bb_pp_init[idx + 1])
    end

    # GMDB Benefit Base entering month 0, the ``rb_pp_init`` column.
    @cell function rb_pp_init()::Float64
        return Float64(data.rb_pp_init[idx + 1])
    end

    # Cumulative Net Premiums entering month 0, the ``np_pp_init`` column.
    @cell function np_pp_init()::Float64
        return Float64(data.np_pp_init[idx + 1])
    end

    # Remaining Premium entering month 0, the ``rp_pp_init`` column; the CDSC basis [S2].
    @cell function rp_pp_init()::Float64
        return Float64(data.rp_pp_init[idx + 1])
    end

    # GWB Adjustment entering month 0, the ``adj_pp_init`` column.
    @cell function adj_pp_init()::Float64
        return Float64(data.adj_pp_init[idx + 1])
    end

    # The contract year the Bonus Period ends, carried into the frame.
    @cell function bonus_end_init()::Int
        return trunc(Int, data.bonus_end_init[idx + 1])
    end

    # SumW_y entering month 0: the withdrawals of the contract year to date, per contract.
    @cell function sum_wd_pp_ytd_init()::Float64
        return Float64(data.sum_wd_pp_ytd_init[idx + 1])
    end

    # The free allowance used in the contract year to date, entering month 0.
    @cell function free_wd_used_cum_pp_ytd_init()::Float64
        return Float64(data.free_wd_used_cum_pp_ytd_init[idx + 1])
    end

    # The GMDB dollar-for-dollar reduction accrued in the contract year to date.
    @cell function gmdb_dfd_acc_pp_ytd_init()::Float64
        return Float64(data.gmdb_dfd_acc_pp_ytd_init[idx + 1])
    end

    # The GMDB proportional factor accrued in the contract year to date, entering month 0.
    @cell function gmdb_factor_acc_ytd_init()::Float64
        return Float64(data.gmdb_factor_acc_ytd_init[idx + 1])
    end

    # Whether the contract year under way took a withdrawal before the valuation month.
    @cell function wd_this_year_init()::Bool
        return !iszero(data.wd_this_year_init[idx + 1])
    end

    # RB at the anniversary that opened the contract year under way at the valuation date.
    @cell function rb_pp_prev_anniv_init()::Float64
        return Float64(data.rb_pp_prev_anniv_init[idx + 1])
    end

    # The highest account value at the year's quarterly anniversaries before month 0.
    @cell function stepup_base_pp_ytd_init()::Float64
        return Float64(data.stepup_base_pp_ytd_init[idx + 1])
    end

    # The VIX-formula GLWB charge rate of the last contract quarter before month 0.
    @cell function phi_glwb_init()::Float64
        return Float64(data.phi_glwb_init[idx + 1])
    end

    # Contract term in years: entry age to ``omega_age`` **[std]**.
    @cell function policy_term()::Int
        return omega_age - age_at_entry()
    end

    # The policy month at which cover ends: ``12 * policy_term()``.
    @cell function maturity_mth()::Int
        return 12 * policy_term()
    end

    # The number of months from the valuation date to the end of cover.
    @cell function proj_len()::Int
        x = age_at_entry()
        if x < issue_age_min
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): issue age $(x) is below issue_age_min, $(issue_age_min); lower issue_age_min, and rebuild a compiled model, whose caches it sizes, to project it")))
        end
        if x > issue_age_max
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): issue age $(x) is above issue_age_max, $(issue_age_max); raise issue_age_max to project it")))
        end
        if x > glwb_issue_age_max
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): issue age $(x) is above glwb_issue_age_max, $(glwb_issue_age_max), the GLWB's oldest; raise glwb_issue_age_max to project it")))
        end
        if (is_gmdb_rollup() || is_gmdb_ratchet()) && x > gmdb_issue_age_max
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): issue age $(x) is above gmdb_issue_age_max, $(gmdb_issue_age_max), the add-on GMDB's oldest; raise gmdb_issue_age_max to project it")))
        end
        top = data.fund_sub_id_last[fund_set_number() + 1]
        if top > subaccount_id_max
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): its fund set holds subaccount $(top), above subaccount_id_max, $(subaccount_id_max); raise subaccount_id_max and Data.read_last_sub_id, and rebuild a compiled model, whose caches it sizes, to project it")))
        end
        if maturity_mth() <= 0
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): age_at_entry $(age_at_entry()) is at or past omega_age $(omega_age): the contract has no cover")))
        end
        n = maturity_mth() - duration_mth_init()
        if n <= 0
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): duration_mth $(duration_mth_init()) is at or past the end of cover, policy month $(maturity_mth())")))
        end
        d = duration_mth_init()
        if d <= 0
            return n
        end
        threshold = av_depletion_threshold
        if av_pp_init() <= threshold && !(abs(av_pp_init()) <= 1e-08)
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): av_pp_init must be 0, to within 1e-8, on a policy depleted at the valuation date, its account value at or below av_depletion_threshold $(threshold): depletion releases the account in month 0 with no flow; it is $(av_pp_init())")))
        end
        if !has_wd_init() && !(av_pp_init() <= threshold) && gawa_pct_init() > 0.0
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): gawa_pct_init must be 0 on a policy that has not withdrawn and is not depleted, its account value above av_depletion_threshold $(threshold): the GAWA% locks at the first withdrawal or at depletion; it is $(gawa_pct_init())")))
        end
        if !has_wd_init() && av_pp_init() <= threshold && gawa_pct_init() == 0.0 && data.gawa_pct_zero_by_point[idx + 1] == 0
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): gawa_pct_init must be more than 0 on a depleted policy that has not withdrawn: depletion locks the GAWA% of the attained age it falls at, which the point's grid gives as more than 0 at every attained age the policy reached before the valuation month")))
        end
        if is_stepup_highest_quarterly() && mod(d, 12) >= 3 && !(av_pp_init() <= threshold) && !(stepup_base_pp_ytd_init() > threshold)
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): stepup_base_pp_ytd_init must be above av_depletion_threshold $(threshold) on a policy not depleted, duration_mth % 12 3 or more: every quarter end of the year before the valuation month closed above it; it is $(stepup_base_pp_ytd_init())")))
        end
        curr = phi_glwb_curr
        lo = vix_corridor_lo
        hi = vix_corridor_hi
        if is_fee_reset_vix() && 3 <= d < 6 && phi_glwb_init() != curr
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): phi_glwb_init must be phi_glwb_curr, $(curr), in the second contract quarter, duration_mth 3 to 5: the prior is the first quarter's rate; it is $(phi_glwb_init())")))
        end
        if is_fee_reset_vix() && d >= 6 && !(phi_glwb_init() <= hi && (phi_glwb_init() >= lo || !(curr >= lo && lo <= hi)))
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): phi_glwb_init must be at most vix_corridor_hi, $(hi), and at least vix_corridor_lo, $(lo), where phi_glwb_curr is, from the third contract quarter, duration_mth 6 or more: the clip holds every rate after the first there; it is $(phi_glwb_init())")))
        end
        return n
    end

    # Policy months already **elapsed** at the start of month t.
    @cell function duration_mth(t)::Int
        return duration_mth_init() + t
    end

    # The first month the contract is on the books: ``max(0, -duration_mth_init())``.
    @cell function t_entry()::Int
        return max(0, -duration_mth_init())
    end

    # Whether month ``t`` is inside cover: issued, and not past the last covered month.
    @cell function is_active(t)::Bool
        return 0 <= duration_mth(t) < maturity_mth()
    end

    # y(t): the contract year containing month t, **1-based**: 1 in the first year.
    @cell function policy_year(t)::Int
        return fld(duration_mth(t), 12) + 1
    end

    # Completed contract years at month t, ``policy_year(t) - 1``; 0 in the first year.
    @cell function duration(t)::Int
        return fld(duration_mth(t), 12)
    end

    # a(t) = x + y - 1: the attained age (ANB) during month t.
    @cell function age(t)::Int
        return age_at_entry() + duration(t)
    end

    # The attained age just after the Contract Anniversary at the end of month t.
    @cell function age_at_anniv(t)::Int
        return age_at_entry() + policy_year(t)
    end

    # k(t): the contract quarter containing month t, **1-based**: 1 in months 0 to 2.
    @cell function contract_quarter(t)::Int
        return fld(duration_mth(t), 3) + 1
    end

    # True at the end of a Contract Anniversary month.
    @cell function is_anniv(t)::Bool
        return is_active(t) && mod(duration_mth(t) + 1, 12) == 0
    end

    # True at a Contract Quarterly Anniversary, at the end of month t **[std]**.
    @cell function is_quarterly_anniv(t)::Bool
        return is_active(t) && mod(duration_mth(t) + 1, 3) == 0
    end

    # True in the first month of a contract year, where SumW_y resets [S1].
    @cell function is_year_start(t)::Bool
        return is_active(t) && mod(duration_mth(t), 12) == 0
    end

    # The month that **closes** the contract year of month ``t``, on the valuation clock.
    @cell function anniv_mth(t)::Int
        return t + 11 - mod(duration_mth(t), 12)
    end

    # The month whose **closing** value opens the contract year of month ``t``.
    @cell function year_open_mth(t)::Int
        return t - 1 - mod(duration_mth(t), 12)
    end

    # The projection index t of the policy month with m months elapsed.
    @cell function t_of_month(m)::Int
        return m - duration_mth_init()
    end

    # r_i(t): the gross monthly fund return of subaccount i, a scenario input.
    @cell function inv_return_mth(t, i)::Float64
        if i < 1 || i > data.read_last_sub_id
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): subaccount ids are held from 1 to $(data.read_last_sub_id), Data.read_last_sub_id; there is no subaccount $(i)")))
        end
        s = return_scenario_number()
        if t < data.return_first_mths[s + 1, i + 1]
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the return scenario sets no return for subaccount $(i) by month $(t)")))
        end
        if t > data.read_last_mth
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the return scenarios are held to month $(data.read_last_mth), Data.read_last_mth, and no projection reads month $(t)")))
        end
        return Float64(data.return_array[s + 1, i + 1, t + 1])
    end

    # Step-function lookup of column ``name`` in the model point's rate scenario.
    @cell function scenario_rate(t, name)::Float64
        s = rate_scenario_number()
        if t < data.rate_first_mths[s + 1]
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the rate scenario sets no level by month $(t)")))
        end
        if t > data.read_last_mth
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the rate scenarios are held to month $(data.read_last_mth), Data.read_last_mth, and no projection reads month $(t)")))
        end
        if name == VIX_SQ
            return Float64(data.vix_sq_array[s + 1, t + 1])
        elseif name == CMT10
            return Float64(data.cmt10_array[s + 1, t + 1])
        end
        throw(ErrorException(string("ValueError: ", "invalid name")))
    end

    # The quarterly average of daily VIX-squared for contract quarter k [S4][S6].
    @cell function vix_sq(k)::Float64
        return scenario_rate(t_of_month(3 * k - 1), VIX_SQ)
    end

    # The 20-day average 10-year Constant Maturity Treasury rate at month t [S7].
    @cell function cmt10(t)::Float64
        return scenario_rate(t, CMT10)
    end

    # The monthly unit value factor of subaccount i.
    @cell function unit_growth(t, i)::Float64
        return (1.0 + inv_return_mth(t, i)) * (1.0 - fund_expense_rate(i) / 12.0) * (1.0 - (asset_charge_me + asset_charge_admin) / 12.0)
    end

    # SA_i at month t read at the point given by ``timing``; see the Space docstring.
    @cell function sa_pp_at(t, i, timing)::Float64
        if !is_active(t) || depleted_open(t)
            return 0.0
        end
        sa = t > t_entry() ? sa_pp(t - 1, i) : sa_pp_init(i)
        if timing == BEF_PREM
            return sa
        end
        sa = sa + alloc(i) * prem_to_av_pp(t)
        if timing == BEF_WD
            return sa
        end
        base = av_pp_at(t, BEF_WD)
        sa = base > 0.0 ? sa * (1.0 - wd_pp(t) / base) : 0.0
        if timing == BEF_INV
            return sa
        end
        sa = sa * unit_growth(t, i)
        if timing == BEF_FEE
            return sa
        end
        if timing == EOM
            return sa_pp(t, i)
        end
        throw(ErrorException(string("ValueError: ", "invalid timing")))
    end

    # SA_i(t): the value of subaccount i per contract at the end of month t.
    @cell function sa_pp(t, i)::Float64
        if !is_active(t) || depleted_open(t)
            return 0.0
        end
        before_fees = sa_pp_at(t, i, BEF_FEE)
        account_value = av_pp_at(t, BEF_FEE)
        return account_value > 0.0 ? before_fees * (1.0 - charge_pp(t) / account_value) : 0.0
    end

    # AV at month t read at the point given by ``timing``: the sum over subaccounts.
    @cell function av_pp_at(t, timing)::Float64
        total = 0.0
        for j in 0:(subaccount_count() - 1)
            total = total + sa_pp_at(t, subaccount_id(j), timing)
        end
        return total
    end

    # AV(t): the contract value per contract at the end of month t.
    @cell function av_pp(t)::Float64
        total = 0.0
        for j in 0:(subaccount_count() - 1)
            total = total + sa_pp(t, subaccount_id(j))
        end
        return total
    end

    # The funds' own expense collected inside the unit value.
    @cell function fund_expense_pp(t)::Float64
        if !is_active(t) || depleted_open(t)
            return 0.0
        end
        total = 0.0
        for j in 0:(subaccount_count() - 1)
            i = subaccount_id(j)
            total = total + sa_pp_at(t, i, BEF_INV) * (1.0 + inv_return_mth(t, i)) * fund_expense_rate(i) / 12.0
        end
        return total
    end

    # The M&E and administrative asset charge collected inside the unit value.
    @cell function asset_charge_pp(t)::Float64
        if !is_active(t) || depleted_open(t)
            return 0.0
        end
        rate = (asset_charge_me + asset_charge_admin) / 12.0
        total = 0.0
        for j in 0:(subaccount_count() - 1)
            i = subaccount_id(j)
            total = total + sa_pp_at(t, i, BEF_INV) * (1.0 + inv_return_mth(t, i)) * (1.0 - fund_expense_rate(i) / 12.0) * rate
        end
        return total
    end

    # The gross premium the point's programme schedules at policy month ``m``, else 0.
    @cell function prem_scheduled_pm(m)::Float64
        if m < 0
            return 0.0
        end
        if m > data.read_last_mth
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the programmes are held to policy month $(data.read_last_mth), Data.read_last_mth, and no projection reads policy month $(m)")))
        end
        return Float64(data.prem_amount_array[txn_number() + 1, m + 1])
    end

    # The gross premium scheduled for month t in *transaction_table.csv*, else zero.
    @cell function prem_scheduled_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return prem_scheduled_pm(duration_mth(t))
    end

    # P(t): the gross premium paid at BOM of month t.
    @cell function premium_pp(t)::Float64
        if !is_active(t) || depleted_open(t)
            return 0.0
        end
        single = duration_mth(t) == 0 ? premium_single() : 0.0
        return single + prem_scheduled_pp(t)
    end

    # P(t)(1 - tau): the net premium that buys units and raises the guarantee bases.
    @cell function prem_to_av_pp(t)::Float64
        return premium_pp(t) * (1.0 - premium_tax_rate())
    end

    # The gross withdrawal the point's programme schedules at policy month ``m``, else 0.
    @cell function wd_scheduled_pm(m)::Float64
        if m < 0
            return 0.0
        end
        if m > data.read_last_mth
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the programmes are held to policy month $(data.read_last_mth), Data.read_last_mth, and no projection reads policy month $(m)")))
        end
        return Float64(data.wd_amount_array[txn_number() + 1, m + 1])
    end

    # The gross withdrawal scheduled for month t in *transaction_table.csv*, else zero.
    @cell function wd_scheduled_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return wd_scheduled_pm(duration_mth(t))
    end

    # True when the GLWB utilization withdrawal falls in month t.
    @cell function is_wd_month(t)::Bool
        if !is_active(t) || wd_start_age() <= 0
            return false
        end
        if depleted_open(t) || !is_year_start(t)
            return false
        end
        return age(t) >= wd_start_age()
    end

    # True when any withdrawal is taken in month t, before its amount is known.
    @cell function is_wd_taken(t)::Bool
        if !is_active(t) || depleted_open(t)
            return false
        end
        return wd_scheduled_pp(t) > 0.0 || is_wd_month(t)
    end

    # True when a withdrawal has been taken at or before month t.
    @cell function has_wd_by(t)::Bool
        if !is_active(t)
            return false
        end
        prior = t > t_entry() ? has_wd_by(t - 1) : has_wd_init()
        return !iszero(prior) || is_wd_taken(t)
    end

    # True in the month of the contract's first withdrawal.
    @cell function is_first_wd(t)::Bool
        return is_wd_taken(t) && iszero(t > t_entry() ? has_wd_by(t - 1) : has_wd_init())
    end

    # True when any withdrawal falls in the contract year containing month t.
    # Whether a withdrawal has occurred so far in the contract year.
    @cell function wd_in_year(t)::Bool
        is_active(t) || return false
        is_wd_taken(t) && return true
        if t == t_entry() || is_year_start(t)
            return t_of_month(12 * (policy_year(t) - 1)) < t_entry() && wd_this_year_init()
        end
        return wd_in_year(t - 1)
    end

    @cell function is_wd_year(t)::Bool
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

    # g(a): the GAWA% for attained age a, from *gawa_pct_table.csv* [S3].
    @cell function gawa_pct_at_age(a)::Float64
        g = gawa_grid_number()
        if a < 0
            return 0.0
        end
        if a > data.read_last_age
            if data.gawa_last_band[g + 1] > data.read_last_age
                throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the GAWA% grids are held to age $(data.read_last_age), Data.read_last_age, and no projection reads age $(a)")))
            end
            a = data.read_last_age
        end
        return Float64(data.gawa_pct_array[g + 1, a + 1])
    end

    # L(t) = max(GAWA, RMD): the annual withdrawal limit governing month t [S1].
    @cell function wd_limit_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if is_first_wd(t)
            return gawa_pct_at_age(age(t)) * gwb_pp_at(t, BEF_WD)
        end
        return gawa_pp_at(t, BEF_WD)
    end

    # The GLWB utilization withdrawal: ``wd_intensity x L(t)`` once activated **[std]**.
    @cell function wd_glwb_pp(t)::Float64
        return is_wd_month(t) ? wd_intensity() * wd_limit_pp(t) : 0.0
    end

    # The gross withdrawal requested at BOM of month t, before capping at AV.
    @cell function wd_pp_due(t)::Float64
        if !is_active(t) || depleted_open(t)
            return 0.0
        end
        return wd_scheduled_pp(t) + wd_glwb_pp(t)
    end

    # W(t): the gross amount removed from the contract value at BOM of month t.
    @cell function wd_pp(t)::Float64
        due = wd_pp_due(t)
        held = av_pp_at(t, BEF_WD)
        return min(due, held)
    end

    # SumW_y: cumulative withdrawals in the current contract year, including W(t) [S1].
    @cell function sum_wd_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if is_year_start(t)
            prev = 0.0
        elseif t > t_entry()
            prev = sum_wd_pp(t - 1)
        else
            prev = sum_wd_pp_ytd_init()
        end
        return prev + wd_pp(t)
    end

    # E(t) = min(W, SumW_y - L) if SumW_y > L else 0: the excess withdrawal [S1].
    @cell function wd_excess_pp(t)::Float64
        if wd_pp(t) <= 0.0
            return 0.0
        end
        over = sum_wd_pp(t) - wd_limit_pp(t)
        return over > 0.0 ? min(wd_pp(t), over) : 0.0
    end

    # N(t) = W(t) - E(t): the guaranteed portion of the withdrawal [S1].
    @cell function wd_nonexcess_pp(t)::Float64
        return wd_pp(t) - wd_excess_pp(t)
    end

    # CV_pre: the contract value after the non-excess portion has been deducted [S1].
    @cell function cv_pre_excess_pp(t)::Float64
        return av_pp_at(t, BEF_WD) - wd_nonexcess_pp(t)
    end

    # ``1 - E(t)/CV_pre``: the pro-rata factor applied to GWB, GAWA and BB [S1].
    @cell function excess_factor(t)::Float64
        base = cv_pre_excess_pp(t)
        if base <= 0.0
            return 0.0
        end
        return max(0.0, 1.0 - wd_excess_pp(t) / base)
    end

    # The charge-free amount at month t: earnings first, then 10% of Remaining Premium.
    @cell function free_wd_allow(t)::Float64
        if !is_active(t)
            return 0.0
        end
        rp = (t > t_entry() ? rp_pp(t - 1) : rp_pp_init()) + premium_pp(t)
        earnings = max(0.0, av_pp_at(t, BEF_WD) - rp)
        return max(earnings, free_wd_rate * rp)
    end

    # The free-withdrawal allowance still unused in the contract year at BOM of month t.
    @cell function free_wd_avail(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if is_year_start(t)
            used = 0.0
        elseif t > t_entry()
            used = free_wd_used_cum_pp(t - 1)
        else
            used = free_wd_used_cum_pp_ytd_init()
        end
        return max(0.0, free_wd_allow(t) - used)
    end

    # The free-allowance portion of month t's withdrawal: ``min(FW, E(t))``.
    @cell function wd_free_pp(t)::Float64
        avail = free_wd_avail(t)
        excess = wd_excess_pp(t)
        return min(avail, excess)
    end

    # The free allowance consumed so far in the contract year, including month t.
    @cell function free_wd_used_cum_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if is_year_start(t)
            prev = 0.0
        elseif t > t_entry()
            prev = free_wd_used_cum_pp(t - 1)
        else
            prev = free_wd_used_cum_pp_ytd_init()
        end
        return prev + wd_free_pp(t)
    end

    # The portion of W(t) bearing no withdrawal charge at all.
    @cell function wd_exempt_pp(t)::Float64
        w = wd_pp(t)
        cap = wd_nonexcess_pp(t) + free_wd_avail(t)
        return min(w, cap)
    end

    # The portion of W(t) exposed to the CDSC: ``max(0, E(t) - free allowance)``.
    @cell function wd_chargeable_pp(t)::Float64
        return wd_pp(t) - wd_exempt_pp(t)
    end

    # The withdrawal charge rate of the point's schedule at ``k`` completed years.
    @cell function surr_charge_rate_at(k)::Float64
        c = cdsc_number()
        if k < 0
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the withdrawal charge scale gives no rate at $(k) completed years")))
        end
        last = data.cdsc_last_years[c + 1]
        y = min(k, last)
        if y > fld(data.read_last_mth, 12)
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the withdrawal charge scales are held to $(fld(data.read_last_mth, 12)) completed years, and no projection reads $(y)")))
        end
        return Float64(data.surr_charge_rate_array[c + 1, y + 1])
    end

    # The CDSC rate at month t, read off the **contract duration** [S2].
    @cell function surr_charge_rate(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return surr_charge_rate_at(duration(t))
    end

    # c(t): the withdrawal charge on month t's withdrawal [S2].
    @cell function wd_charge_pp(t)::Float64
        return surr_charge_rate(t) * wd_chargeable_pp(t)
    end

    # The cash paid on month t's withdrawal, ``W(t) - c(t)``.
    @cell function wd_payment_pp(t)::Float64
        return wd_pp(t) - wd_charge_pp(t)
    end

    # The charge-free amount left for a full surrender at the end of month t.
    @cell function surr_free_pp(t)::Float64
        rp = rp_pp(t)
        earnings = max(0.0, av_pp(t) - rp)
        allow = max(earnings, free_wd_rate * rp)
        return max(0.0, allow - free_wd_used_cum_pp(t))
    end

    # The Remaining Premium withdrawn on a full surrender, net of the free amount [S2].
    @cell function surr_chargeable_pp(t)::Float64
        rp = rp_pp(t)
        over = max(0.0, av_pp(t) - surr_free_pp(t))
        return min(rp, over)
    end

    # The CDSC on a full surrender at the end of month t.
    @cell function surr_charge_pp(t)::Float64
        return surr_charge_rate(t) * surr_chargeable_pp(t)
    end

    # Surrender proceeds: ``AV(t)`` less the CDSC.
    @cell function surr_benefit_pp(t)::Float64
        return av_pp(t) - surr_charge_pp(t)
    end

    # phi_G: the annual GLWB rider charge rate in force in month t.
    @cell function phi_glwb(t)::Float64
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

    # The VIX-formula GLWB charge rate in contract quarter k [S4][S6].
    @cell function phi_glwb_vix(k)::Float64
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

    # phi_D: the annual GMDB rider charge rate in force in month t.
    @cell function phi_gmdb(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return is_gmdb_basic() ? 0.0 : phi_gmdb_curr
    end

    # rho at election: 6.00% at age 69 or younger, 5.00% from 70 [S3].
    @cell function rollup_pct()::Float64
        if age_at_entry() >= rollup_age_split
            return rollup_pct_old
        end
        return rollup_pct_young
    end

    # rho(t): the GMDB roll-up percentage credited at the anniversary ending month t.
    @cell function rollup_rate(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if is_rollup_fixed()
            return rollup_pct()
        elseif is_rollup_cmt_linked()
            spread = has_wd_by(t) ? cmt_spread : cmt_spread_predraw
            raw = cmt10(t) + spread
            step = cmt_round_step
            if step == 0.0
                throw(DivideError())
            end
            v = raw / step + 0.5
            if v != v
                throw(ErrorException(string("ValueError: ", "cannot convert float NaN to integer")))
            end
            if v - v != 0.0
                throw(ErrorException(string("OverflowError: ", "cannot convert float infinity to integer")))
            end
            rounded = fld(v, 1.0) * step
            return max(cmt_floor, min(cmt_cap, rounded))
        else
            throw(ErrorException(string("ValueError: ", "invalid rollup_rule")))
        end
    end

    # Fee_G = (phi_G/4) x GWB at a Contract Quarterly Anniversary [S1][S3].
    @cell function fee_glwb_pp_due(t)::Float64
        if !is_active(t) || depleted_open(t) || !is_quarterly_anniv(t)
            return 0.0
        end
        return phi_glwb(t) / 4.0 * gwb_pp_at(t, BEF_ANNIV)
    end

    # Fee_D = (phi_D/4) x RB at a Contract Quarterly Anniversary [S2][S3].
    @cell function fee_gmdb_pp_due(t)::Float64
        if !is_active(t) || depleted_open(t) || !is_quarterly_anniv(t)
            return 0.0
        end
        return phi_gmdb(t) / 4.0 * rb_pp_at(t, BEF_ANNIV)
    end

    # f_c: the $35 annual contract fee, waived at a contract value of $50,000 or more.
    @cell function maint_fee_pp_due(t)::Float64
        if !is_active(t) || depleted_open(t) || !is_anniv(t)
            return 0.0
        end
        after_riders = av_pp_at(t, BEF_FEE) - fee_glwb_pp_due(t) - fee_gmdb_pp_due(t)
        return after_riders >= maint_fee_waiver_av ? 0.0 : maint_fee
    end

    # The total unit cancellation due at EOM before capping at the contract value.
    @cell function charge_pp_due(t)::Float64
        return fee_glwb_pp_due(t) + fee_gmdb_pp_due(t) + maint_fee_pp_due(t)
    end

    # The fraction of the charges due that the contract value can actually pay **[std]**.
    @cell function charge_scale(t)::Float64
        due = charge_pp_due(t)
        if due <= 0.0
            return 0.0
        end
        return min(1.0, av_pp_at(t, BEF_FEE) / due)
    end

    # The GLWB rider fee actually collected in month t.
    @cell function fee_glwb_pp(t)::Float64
        return fee_glwb_pp_due(t) * charge_scale(t)
    end

    # The GMDB rider fee actually collected in month t.
    @cell function fee_gmdb_pp(t)::Float64
        return fee_gmdb_pp_due(t) * charge_scale(t)
    end

    # The annual contract fee actually collected in month t.
    @cell function maint_fee_pp(t)::Float64
        return maint_fee_pp_due(t) * charge_scale(t)
    end

    # The total unit cancellation at EOM of month t: the two rider fees and f_c.
    @cell function charge_pp(t)::Float64
        return charge_pp_due(t) * charge_scale(t)
    end

    # GWB at month t read at ``BEF_PREM``, ``BEF_WD`` or ``BEF_ANNIV`` [S1].
    @cell function gwb_pp_at(t, timing)::Float64
        if !is_active(t)
            return 0.0
        end
        g = t > t_entry() ? gwb_pp(t - 1) : gwb_pp_init()
        if depleted_open(t)
            return g
        end
        if timing == BEF_PREM
            return g
        end
        g = min(gwb_cap, g + prem_to_av_pp(t))
        if timing == BEF_WD
            return g
        end
        if wd_pp(t) > 0.0
            if sum_wd_pp(t) <= wd_limit_pp(t)
                g = max(g - wd_pp(t), 0.0)
            else
                g = max((g - wd_nonexcess_pp(t)) * excess_factor(t), 0.0)
            end
        end
        if timing == BEF_ANNIV
            return g
        end
        throw(ErrorException(string("ValueError: ", "invalid timing")))
    end

    # The Bonus Base carried into the anniversary events of month t [S1].
    @cell function bb_pp_bef_anniv(t)::Float64
        if !is_active(t)
            return 0.0
        end
        prev = t > t_entry() ? bb_pp(t - 1) : bb_pp_init()
        if depleted_open(t)
            return prev
        end
        b = min(gwb_cap, prev + prem_to_av_pp(t))
        if wd_pp(t) > 0.0 && sum_wd_pp(t) > wd_limit_pp(t)
            b = min(gwb_pp_at(t, BEF_ANNIV), b)
        end
        return b
    end

    # The GLWB bonus credited at the Contract Anniversary ending month t.
    @cell function bonus_pp(t)::Float64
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

    # GWB after anniversary sub-step 3, the GLWB bonus.
    @cell function gwb_pp_aft_bonus(t)::Float64
        return gwb_pp_at(t, BEF_ANNIV) + bonus_pp(t)
    end

    # The contract value the step-up test is made against [S1][S3].
    @cell function stepup_base_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if is_stepup_annual()
            return av_pp(t)
        elseif is_stepup_highest_quarterly()
            best = av_pp(t)
            for j in 1:(4 - 1)
                u = t - 3 * j
                if u >= t_entry()
                    best = max(best, av_pp(u))
                end
            end
            if duration_mth_init() > 0 && year_open_mth(t) < t_entry()
                best = max(best, stepup_base_pp_ytd_init())
            end
            return best
        else
            throw(ErrorException(string("ValueError: ", "invalid stepup_basis")))
        end
    end

    # True when the anniversary step-up fires: the contract value exceeds the GWB [S1].
    @cell function is_stepup(t)::Bool
        return is_anniv(t) && stepup_base_pp(t) > gwb_pp_aft_bonus(t)
    end

    # GWB after anniversary sub-step 4, the step-up.
    @cell function gwb_pp_aft_stepup(t)::Float64
        if !is_anniv(t)
            return gwb_pp_aft_bonus(t)
        end
        g = gwb_pp_aft_bonus(t)
        cv = stepup_base_pp(t)
        return max(g, cv)
    end

    # The contract year of the GWB Adjustment Date [S1].
    @cell function gwb_adj_year()::Int
        return max(gwb_adj_min_year, gwb_adj_age - age_at_entry())
    end

    # True at the Contract Anniversary that is the GWB Adjustment Date.
    @cell function is_gwb_adj_date(t)::Bool
        return is_anniv(t) && policy_year(t) == gwb_adj_year()
    end

    # ADJ carried into the anniversary events of month t [S1][S3].
    @cell function adj_pp_bef_anniv(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if has_wd_by(t)
            return 0.0
        end
        rate = duration_mth(t) < 12 ? gwb_adj_pct : 1.0
        prev = t > t_entry() ? adj_pp(t - 1) : adj_pp_init()
        return prev + rate * prem_to_av_pp(t)
    end

    # ADJ(t): the GWB Adjustment amount at the end of month t; 0 once it terminates.
    @cell function adj_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if is_gwb_adj_date(t) || policy_year(t) > gwb_adj_year()
            return 0.0
        end
        prev = t > t_entry() ? adj_pp(t - 1) : adj_pp_init()
        if has_wd_by(t)
            return 0.0
        end
        rate = duration_mth(t) < 12 ? gwb_adj_pct : 1.0
        return prev + rate * prem_to_av_pp(t)
    end

    # GWB(t): the Guaranteed Withdrawal Balance at the end of month t [S1].
    @cell function gwb_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        prev = t > t_entry() ? gwb_pp(t - 1) : gwb_pp_init()
        if depleted_open(t)
            return forlife_flag() ? prev : max(0.0, prev - glwb_payment_pp(t))
        end
        g = gwb_pp_aft_stepup(t)
        if is_gwb_adj_date(t) && !has_wd_by(t)
            g = max(g, adj_pp_bef_anniv(t))
        end
        return min(gwb_cap, g)
    end

    # BB(t): the Bonus Base at the end of month t [S1].
    @cell function bb_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        prev = t > t_entry() ? bb_pp(t - 1) : bb_pp_init()
        if depleted_open(t)
            return prev
        end
        b = bb_pp_bef_anniv(t)
        if is_stepup(t)
            b = max(gwb_pp_aft_stepup(t), b)
        end
        return min(gwb_cap, b)
    end

    # The contract year in which the Bonus Period ends [S1].
    @cell function bonus_end(t)::Int
        if !is_active(t)
            return 0
        end
        if t > t_entry()
            prev = bonus_end(t - 1)
        else
            prev = is_inforce() ? bonus_end_init() : bonus_period_years
        end
        if is_stepup(t) && age_at_anniv(t) <= bonus_restart_age && gwb_pp_aft_stepup(t) > bb_pp_bef_anniv(t)
            return policy_year(t) + bonus_period_years
        end
        return prev
    end

    # The GAWA% locked at the first withdrawal; 0 until then [S1].
    @cell function gawa_pct_fixed(t)::Float64
        if !is_active(t)
            return 0.0
        end
        prev = t > t_entry() ? gawa_pct_fixed(t - 1) : gawa_pct_init()
        if prev > 0.0
            return prev
        end
        if is_first_wd(t) || depleted_flag(t)
            return gawa_pct_at_age(age(t))
        end
        return 0.0
    end

    # GAWA at month t read at ``BEF_PREM``, ``BEF_WD`` or ``BEF_ANNIV`` [S1].
    @cell function gawa_pp_at(t, timing)::Float64
        if !is_active(t)
            return 0.0
        end
        g = t > t_entry() ? gawa_pp(t - 1) : gawa_pp_init()
        if depleted_open(t)
            return g
        end
        if timing == BEF_PREM
            return g
        end
        had_wd = t > t_entry() ? has_wd_by(t - 1) : has_wd_init()
        if !iszero(had_wd) && prem_to_av_pp(t) > 0.0
            pct = t > t_entry() ? gawa_pct_fixed(t - 1) : gawa_pct_init()
            g = g + pct * prem_to_av_pp(t)
        end
        if timing == BEF_WD
            return g
        end
        if is_first_wd(t)
            g = gawa_pct_at_age(age(t)) * gwb_pp_at(t, BEF_WD)
        end
        if wd_pp(t) > 0.0 && sum_wd_pp(t) > wd_limit_pp(t)
            scaled = g * excess_factor(t)
            cap = gwb_pp_at(t, BEF_ANNIV)
            g = min(scaled, cap)
        end
        if timing == BEF_ANNIV
            return g
        end
        throw(ErrorException(string("ValueError: ", "invalid timing")))
    end

    # GAWA(t): the Guaranteed Annual Withdrawal Amount at the end of month t [S1].
    @cell function gawa_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        prev = t > t_entry() ? gawa_pp(t - 1) : gawa_pp_init()
        if depleted_open(t)
            return prev
        end
        g = gawa_pp_at(t, BEF_ANNIV)
        if is_anniv(t)
            pct = gawa_pct_fixed(t)
            if has_wd_by(t) && pct > 0.0
                if bonus_pp(t) > 0.0
                    g = max(pct * gwb_pp_aft_bonus(t), g)
                end
                if is_stepup(t)
                    g = max(pct * gwb_pp_aft_stepup(t), g)
                end
            end
            if !forlife_flag() && gwb_pp(t) < g
                g = gwb_pp(t)
            end
        end
        if g <= 0.0 && depleted_flag(t) && gawa_pct_fixed(t) > 0.0
            g = gawa_pct_fixed(t) * gwb_pp(t)
        end
        return g
    end

    # NP(t): cumulative Net Premiums, a floor under the death benefit [S1].
    @cell function np_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        prev = t > t_entry() ? np_pp(t - 1) : np_pp_init()
        if depleted_open(t)
            return prev
        end
        return prev + prem_to_av_pp(t)
    end

    # The premium portion of month t's withdrawal, earnings coming out first **[std]**.
    @cell function rp_reduction_pp(t)::Float64
        if !is_active(t) || wd_pp(t) <= 0.0
            return 0.0
        end
        rp = (t > t_entry() ? rp_pp(t - 1) : rp_pp_init()) + premium_pp(t)
        earnings = max(0.0, av_pp_at(t, BEF_WD) - rp)
        return min(rp, max(0.0, wd_pp(t) - earnings))
    end

    # RP(t): Remaining Premium, the basis the CDSC is charged on [S2].
    @cell function rp_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        prev = t > t_entry() ? rp_pp(t - 1) : rp_pp_init()
        if depleted_open(t)
            return prev
        end
        return max(0.0, prev + premium_pp(t) - rp_reduction_pp(t))
    end

    # RB at the Contract Anniversary preceding month t, the d-f-d allowance base [S1].
    @cell function rb_prior_anniv_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        u = year_open_mth(t)
        if u >= t_entry()
            return rb_pp(u)
        end
        if duration_mth_init() > 0
            return rb_pp_prev_anniv_init()
        end
        return rb_pp_at(t_entry(), BEF_WD)
    end

    # The contract year's dollar-for-dollar GMDB withdrawal allowance [S1].
    @cell function gmdb_allow_pp(t)::Float64
        return rollup_rate(t) * rb_prior_anniv_pp(t)
    end

    # The dollar-for-dollar portion of month t's withdrawal against the allowance [S1].
    @cell function gmdb_wd_dfd_pp(t)::Float64
        if !is_active(t) || wd_pp(t) <= 0.0 || !is_gmdb_rollup()
            return 0.0
        end
        if is_year_start(t)
            used = 0.0
        elseif t > t_entry()
            used = gmdb_dfd_acc_pp(t - 1)
        else
            used = gmdb_dfd_acc_pp_ytd_init()
        end
        w = wd_pp(t)
        left = max(0.0, gmdb_allow_pp(t) - used)
        return min(w, left)
    end

    # The portion of month t's withdrawal above the GMDB d-f-d allowance [S1].
    @cell function gmdb_wd_excess_pp(t)::Float64
        if !is_active(t) || !is_gmdb_rollup()
            return 0.0
        end
        return wd_pp(t) - gmdb_wd_dfd_pp(t)
    end

    # The proportional factor month t's excess GMDB withdrawal accrues **[std]**.
    @cell function gmdb_wd_factor(t)::Float64
        if gmdb_wd_excess_pp(t) <= 0.0
            return 1.0
        end
        base = av_pp_at(t, BEF_WD) - gmdb_wd_dfd_pp(t)
        if base <= 0.0
            return 0.0
        end
        return max(0.0, 1.0 - gmdb_wd_excess_pp(t) / base)
    end

    # The dollar-for-dollar reduction accrued so far in the contract year [S1].
    @cell function gmdb_dfd_acc_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if is_year_start(t)
            prev = 0.0
        elseif t > t_entry()
            prev = gmdb_dfd_acc_pp(t - 1)
        else
            prev = gmdb_dfd_acc_pp_ytd_init()
        end
        return prev + gmdb_wd_dfd_pp(t)
    end

    # The proportional factor accrued so far in the contract year **[std]**.
    @cell function gmdb_factor_acc(t)::Float64
        if !is_active(t)
            return 1.0
        end
        if is_year_start(t)
            prev = 1.0
        elseif t > t_entry()
            prev = gmdb_factor_acc(t - 1)
        else
            prev = gmdb_factor_acc_ytd_init()
        end
        return prev * gmdb_wd_factor(t)
    end

    # RB at month t read at ``BEF_PREM``, ``BEF_WD`` or ``BEF_ANNIV``.
    @cell function rb_pp_at(t, timing)::Float64
        if !is_active(t)
            return 0.0
        end
        r = t > t_entry() ? rb_pp(t - 1) : rb_pp_init()
        if depleted_open(t)
            return r
        end
        if timing == BEF_PREM
            return r
        end
        r = r + prem_to_av_pp(t)
        if timing == BEF_WD
            return r
        end
        if wd_pp(t) > 0.0 && !is_gmdb_rollup()
            base = av_pp_at(t, BEF_WD)
            r = base > 0.0 ? r * max(0.0, 1.0 - wd_pp(t) / base) : 0.0
        end
        if timing == BEF_ANNIV
            return r
        end
        throw(ErrorException(string("ValueError: ", "invalid timing")))
    end

    # RB(t): the GMDB Benefit Base at the end of month t.
    @cell function rb_pp(t)::Float64
        if !is_active(t)
            return 0.0
        end
        prev = t > t_entry() ? rb_pp(t - 1) : rb_pp_init()
        if depleted_open(t)
            return prev
        end
        r = rb_pp_at(t, BEF_ANNIV)
        if !is_anniv(t)
            return r
        end
        if is_gmdb_rollup()
            r = max(0.0, (r - gmdb_dfd_acc_pp(t)) * gmdb_factor_acc(t))
            if age_at_anniv(t) <= gmdb_growth_cutoff_age
                r = r * (1.0 + rollup_rate(t))
            end
        elseif is_gmdb_ratchet()
            if age_at_anniv(t) <= gmdb_growth_cutoff_age
                r = max(r, av_pp(t))
            end
        elseif is_gmdb_basic()
            nothing
        else
            throw(ErrorException(string("ValueError: ", "invalid gmdb_option")))
        end
        return r
    end

    # The guarantee actually floored under the death benefit [S1].
    @cell function gmdb_guarantee_pp(t)::Float64
        if is_gmdb_basic()
            return rb_pp(t)
        end
        net = np_pp(t)
        rb = rb_pp(t)
        return max(net, rb)
    end

    # DB(t) = max(AV(t), NP(t), RB(t)): the **gross** death benefit outflow [S1].
    @cell function db_pp(t)::Float64
        if depleted_flag(t)
            return 0.0
        end
        av = av_pp(t)
        floor = gmdb_guarantee_pp(t)
        return max(av, floor)
    end

    # ``max(0, max(NP, RB) - AV)``: the **net general-account strain** on death [S1].
    @cell function gmdb_claim_pp(t)::Float64
        if depleted_flag(t)
            return 0.0
        end
        return max(0.0, gmdb_guarantee_pp(t) - av_pp(t))
    end

    # Whether the For Life Guarantee is in effect from issue [S1].
    @cell function forlife_flag()::Bool
        return age_at_entry() >= forlife_age
    end

    # Whether the contract enters month t depleted: the status at the start of the month.
    @cell function depleted_open(t)::Bool
        if !is_active(t)
            return false
        end
        if t > t_entry()
            return depleted_flag(t - 1)
        end
        return duration_mth_init() > 0 && av_pp_init() <= av_depletion_threshold
    end

    # True once the contract value has reached zero with the GLWB in force [S1].
    @cell function depleted_flag(t)::Bool
        if !is_active(t)
            return false
        end
        if t > t_entry()
            if depleted_flag(t - 1)
                return true
            end
        elseif depleted_open(t)
            return true
        end
        return av_pp(t) <= av_depletion_threshold
    end

    # The insurer-funded GLWB payment in month t once the contract is depleted [S1].
    @cell function glwb_payment_pp(t)::Float64
        if !is_active(t) || !depleted_open(t)
            return 0.0
        end
        if !is_year_start(t)
            return 0.0
        end
        amount = t > t_entry() ? gawa_pp(t - 1) : gawa_pp_init()
        if forlife_flag()
            return amount
        end
        return min(amount, t > t_entry() ? gwb_pp(t - 1) : gwb_pp_init())
    end

    # The table's annual mortality rate at attained age ``x`` and the model point's sex.
    @cell function mort_rate_base_at(x)::Float64
        top = data.mort_last_age
        b = min(x, top)
        s = mort_schedule()
        if b < data.mort_age_firsts[s + 1] || b > data.mort_age_lasts[s + 1]
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the mortality table gives no rate at attained age $(b)")))
        end
        base = data.mort_age_base
        if b < base || b > data.read_last_age
            throw(ErrorException(string("ValueError: ", "point_id $(point_id()): the mortality table is held from age $(base) to $(data.read_last_age), Data.read_last_age, and no projection reads age $(b)")))
        end
        return Float64(data.mort_table_array[s + 1, b - base + 1])
    end

    # The annual mortality rate at the attained age and sex, from *mort_table.csv*.
    @cell function mort_rate(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return mort_rate_base_at(age(t))
    end

    # q^d(t): the monthly mortality rate, ``1 - (1 - q_x)^(1/12)`` **[std]**.
    @cell function mort_rate_mth(t)::Float64
        return 1.0 - ((1.0 - mort_rate(t)) ^ (1.0 / 12.0))
    end

    # q^w_base(y): VM-21 Table 6.3's "under 50% ITM" column **[std]** [R1].
    @cell function lapse_rate_base(t)::Float64
        if !is_active(t)
            return 0.0
        end
        year = policy_year(t)
        if year <= surr_charge_years
            return lapse_rate_sc
        elseif year == surr_charge_years + 1
            return lapse_rate_shock
        end
        return lapse_rate_ult
    end

    # M_G(t) = GWB(t) / AV(t): the living-benefit in-the-moneyness ratio [R1].
    @cell function moneyness_glwb(t)::Float64
        return av_pp(t) > 0.0 ? gwb_pp(t) / av_pp(t) : 0.0
    end

    # M_D(t) = max(NP(t), RB(t)) / AV(t): the death-benefit moneyness ratio [R1].
    @cell function moneyness_gmdb(t)::Float64
        return av_pp(t) > 0.0 ? gmdb_guarantee_pp(t) / av_pp(t) : 0.0
    end

    # lambda*(t) = min(lambda(M_G), lambda(M_D)) [R1].
    @cell function lapse_dyn_mult(t)::Float64
        if !is_active(t)
            return 1.0
        end
        m_g = moneyness_glwb(t)
        raw_g = 1.0 - lapse_itm_mult_coef * (m_g - lapse_itm_threshold)
        lam_g = min(lapse_itm_upper, max(lapse_itm_lower, raw_g))
        m_d = moneyness_gmdb(t)
        raw_d = 1.0 - lapse_itm_mult_coef * (m_d - lapse_itm_threshold)
        lam_d = min(lapse_itm_upper, max(lapse_itm_lower, raw_d))
        return min(lam_g, lam_d)
    end

    # kappa(t): 0.60 in any contract year with a projected withdrawal, else 1.00 [R1].
    @cell function lapse_wd_factor(t)::Float64
        if !is_active(t)
            return 1.0
        end
        return is_wd_year(anniv_mth(t)) ? lapse_wd_year_factor : 1.0
    end

    # q^w_annual(t) = min[1, base x lambda* x kappa] **[std] composition** [R1].
    @cell function lapse_rate(t)::Float64
        if !is_active(t)
            return 0.0
        end
        if av_pp(t) <= 0.0
            return 0.0
        end
        return min(1.0, lapse_rate_base(t) * lapse_dyn_mult(t) * lapse_wd_factor(t))
    end

    # q^w(t): the monthly surrender rate, ``1 - (1 - q^w_annual)^(1/12)`` **[std]**.
    @cell function lapse_rate_mth(t)::Float64
        return 1.0 - ((1.0 - lapse_rate(t)) ^ (1.0 / 12.0))
    end

    # The in-force count at the **start** of projection month t, after its new business.
    @cell function pols_if(t)::Float64
        return pols_if_at(t, BEF_DECR)
    end

    # In-force at month t read at ``BEF_NB``, ``BEF_DECR``, ``BEF_LAPSE`` or ``AFT_DECR``.
    @cell function pols_if_at(t, timing)::Float64
        if timing == BEF_NB
            if !is_active(t)
                return 0.0
            end
            if t == t_entry()
                return pols_if_init()
            end
            return (pols_if_at(t - 1, BEF_NB) + pols_new_biz(t - 1)) * (1.0 - mort_rate_mth(t - 1)) * (1.0 - lapse_rate_mth(t - 1))
        elseif timing == BEF_DECR
            return pols_if_at(t, BEF_NB) + pols_new_biz(t)
        elseif timing == BEF_LAPSE || timing == AFT_DECR
            if !is_active(t)
                return 0.0
            end
            pols = pols_if_at(t, BEF_DECR) * (1.0 - mort_rate_mth(t))
            if timing == BEF_LAPSE
                return pols
            end
            return pols * (1.0 - lapse_rate_mth(t))
        end
        throw(ErrorException(string("ValueError: ", "invalid timing")))
    end

    # New business in month t: ``policy_count()`` in the issue month, else 0.
    @cell function pols_new_biz(t)::Float64
        return duration_mth(t) == 0 ? policy_count() : 0.0
    end

    # Deaths in month t, on the contracts in force at the start of it.
    @cell function pols_death(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return pols_if(t) * mort_rate_mth(t)
    end

    # Full surrenders in month t, on the survivors of mortality; 0.0 outside cover.
    @cell function pols_lapse(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return pols_if_at(t, BEF_LAPSE) * lapse_rate_mth(t)
    end

    # Survivors carried out at the end of cover; zero in every other month.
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
        elseif kind == MATURITY
            return pols_maturity(t)
        else
            throw(ErrorException(string("ValueError: ", "invalid kind")))
        end
    end

    # The benefit paid per contract in month t by ``kind``.
    @cell function claim_pp(t, kind)::Float64
        if kind == DEATH
            return db_pp(t)
        elseif kind == LAPSE
            return surr_benefit_pp(t)
        elseif kind == MATURITY
            return surr_benefit_pp(t)
        else
            throw(ErrorException(string("ValueError: ", "invalid kind")))
        end
    end

    # Premium income in month t, weighted by the contracts in force at the start of it.
    @cell function premiums(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return premium_pp(t) * pols_if(t)
    end

    # Charge income from the M&E and administrative asset charge, in-force weighted.
    @cell function asset_charges(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return asset_charge_pp(t) * pols_if(t)
    end

    # Charge income from the GLWB rider fee, in-force weighted; 0.0 outside cover.
    @cell function fees_glwb(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return fee_glwb_pp(t) * pols_if(t)
    end

    # Charge income from the GMDB rider fee, in-force weighted; 0.0 outside cover.
    @cell function fees_gmdb(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return fee_gmdb_pp(t) * pols_if(t)
    end

    # Charge income from the annual contract fee, in-force weighted; 0.0 outside cover.
    @cell function maint_fees(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return maint_fee_pp(t) * pols_if(t)
    end

    # Total insurer charge income in month t, excluding the double-counted CDSC.
    @cell function charge_income(t)::Float64
        return asset_charges(t) + fees_glwb(t) + fees_gmdb(t) + maint_fees(t)
    end

    # Withdrawal proceeds ``W(t) - c(t)``, weighted by ``pols_if(t)``.
    @cell function withdrawals(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return wd_payment_pp(t) * pols_if(t)
    end

    # Insurer-funded post-depletion GLWB payments, weighted by ``pols_if(t)``.
    @cell function glwb_payments(t)::Float64
        if !is_active(t)
            return 0.0
        end
        return glwb_payment_pp(t) * pols_if(t)
    end

    # Benefit outgo in month t, for one ``kind`` or, with ``ALL``, all three.
    @cell function claims(t, kind)::Float64
        if kind == ALL
            return claims(t, DEATH) + claims(t, LAPSE) + claims(t, MATURITY)
        end
        return claim_pp(t, kind) * pols_decr(t, kind)
    end

    # Acquisition commission; **0 in the base run [std]**, the notes not modelling it.
    @cell function commissions(t)::Float64
        return comm_rate_acq * premiums(t)
    end

    # Premium tax deducted from the purchase payment, 0% **[std]** [S2].
    @cell function premium_taxes(t)::Float64
        return premium_tax_rate() * premiums(t)
    end

    # The VM-21 §6.C.2 expense inflation factor for the projection year containing t.
    @cell function inflation_factor(t)::Float64
        return inflation_factor_for_year(fld(t, 12))
    end

    @cell function inflation_factor_for_year(year)::Float64
        base = 1.0 + inflation_rate
        n = valuation_year - expense_base_year + year
        if base == 0.0 && n < 0
            throw(DivideError())
        end
        factor = ((base) ^ (n))
        if factor - factor != 0.0 && base - base == 0.0
            throw(ErrorException("raise"))
        end
        return factor
    end

    # VM-21 §6.C.2 prescribed maintenance expense [R1].
    @cell function expenses(t)::Float64
        if !is_active(t)
            return 0.0
        end
        acq = duration_mth(t) == 0 ? expense_acq : 0.0
        per_contract = expense_maint / 12.0 * inflation_factor(t)
        per_av = expense_av_rate / 12.0 * av_pp(t)
        return (acq + per_contract + per_av) * pols_if(t)
    end

    # The technical notes' cash flow ledger, summed with the notes' own signs.
    @cell function net_cf(t)::Float64
        return premiums(t) + charge_income(t) - withdrawals(t) - glwb_payments(t) - claims(t, ALL) - expenses(t) - commissions(t) - premium_taxes(t)
    end

    # The phase at month t, a code: PRE_ISSUE, ACCUM, DEPLETED or EXPIRED.
    @cell function phase(t)::Int
        if iszero(is_active(t))
            return t < t_entry() ? PRE_ISSUE : EXPIRED
        end
        return !iszero(depleted_flag(t)) ? DEPLETED : ACCUM
    end

    # w_i(t): the value weight of subaccount i, the pro-rata deduction key [S2].
    @cell function sa_weight(t, i)::Float64
        base = av_pp_at(t, BEF_FEE)
        return base > 0.0 ? sa_pp_at(t, i, BEF_FEE) / base : 0.0
    end

    # The gross fund return over month t, before any charge.
    @cell function gross_inv_income_pp(t)::Float64
        if iszero(is_active(t)) || !iszero(depleted_open(t))
            return 0.0
        end
        total = 0.0
        for j in 0:(subaccount_count() - 1)
            i = subaccount_id(j)
            total = total + sa_pp_at(t, i, BEF_INV) * inv_return_mth(t, i)
        end
        return total
    end

    # The change in AV over month t from investment, net of both per-unit charges.
    @cell function inv_income_pp(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        return av_pp_at(t, BEF_FEE) - av_pp_at(t, BEF_INV)
    end

    # Insurer charge income per contract in month t.
    @cell function charge_income_pp(t)::Float64
        return asset_charge_pp(t) + charge_pp(t)
    end

    # The contract value released per contract by a claim of ``kind``.
    @cell function claim_from_av_pp(t, kind)::Float64
        if kind == DEATH || kind == LAPSE || kind == MATURITY
            return av_pp(t)
        end
        throw(ErrorException(string("ValueError: ", "invalid kind")))
    end

    # Net premium credited to the block's contract value in month t; 0.0 outside cover.
    @cell function prem_to_av(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        return prem_to_av_pp(t) * pols_if(t)
    end

    # The CDSC collected on withdrawals, in-force weighted — a **memo line**.
    @cell function wd_charges(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        return wd_charge_pp(t) * pols_if(t)
    end

    # The contract value released by a claim of ``kind``, in-force weighted.
    @cell function claims_from_av(t, kind)::Float64
        return claim_from_av_pp(t, kind) * pols_decr(t, kind)
    end

    # Benefit paid less the contract value released, ``claims - claims_from_av``.
    @cell function claims_over_av(t, kind)::Float64
        if kind == ALL
            return claims_over_av(t, DEATH) + claims_over_av(t, LAPSE) + claims_over_av(t, MATURITY)
        end
        return claims(t, kind) - claims_from_av(t, kind)
    end

    # The net general-account strain on death, ``GuaranteeClaim x deaths`` — a memo.
    @cell function gmdb_claims(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        return gmdb_claim_pp(t) * pols_death(t)
    end

    # The general-account view: charge income less guarantee strain and expenses.
    @cell function net_cf_ga(t)::Float64
        return charge_income(t) - gmdb_claims(t) - glwb_payments(t) - expenses(t) - commissions(t) - premium_taxes(t)
    end

    # The in-force weighted contract value at month t; see :func:`av_pp_at`.
    @cell function av_at(t, timing)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        if timing == EOM
            return av_pp(t) * pols_if_at(t + 1, BEF_NB)
        end
        return av_pp_at(t, timing) * pols_if(t)
    end

    # Investment income credited to the block's contract value in month t.
    @cell function inv_income(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        return inv_income_pp(t) * pols_if(t)
    end

    # The contract value released by month t's withdrawals, gross of the charge.
    @cell function wd_from_av(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        return wd_pp(t) * pols_if(t)
    end

    # The contract value cancelled by month t's per-contract and benefit-base charges.
    @cell function charges_from_av(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        return charge_pp(t) * pols_if(t)
    end

    # The change in the block's contract value over month t.
    @cell function av_change(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        opening = t > t_entry() ? av_at(t - 1, EOM) : av_pp_init() * pols_if_init()
        return av_at(t, EOM) - opening
    end

    # Contract value roll-forward residual; zero to floating point in every covered month.
    @cell function check_av_roll_fwd_resid(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        expected = prem_to_av(t) - wd_from_av(t) + inv_income(t) - charges_from_av(t) - claims_from_av(t, DEATH) - claims_from_av(t, LAPSE) - claims_from_av(t, MATURITY)
        return av_change(t) - expected
    end

    # True when the contract value roll-forward closes at **every** projected month.
    @cell function check_av_roll_fwd()::Bool
        tol = check_tol_av * max(policy_count(), 1.0)
        for t in 0:(proj_len() - 1)
            if !(abs(check_av_roll_fwd_resid(t)) < tol)
                return false
            end
        end
        return true
    end

    # In-force roll-forward residual; zero to floating point in every covered month.
    @cell function check_pols_roll_fwd_resid(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        return pols_if(t) - pols_if_at(t + 1, BEF_NB) - pols_death(t) - pols_lapse(t) - pols_maturity(t)
    end

    # True when the in-force roll-forward closes at **every** projected month.
    @cell function check_pols_roll_fwd()::Bool
        tol = check_tol_pols * max(policy_count(), 1.0)
        for t in 0:(proj_len() - 1)
            if !(abs(check_pols_roll_fwd_resid(t)) < tol)
                return false
            end
        end
        return true
    end

    # Residual of the investment identity; zero to floating point in every covered month.
    @cell function check_charge_split_resid(t)::Float64
        if iszero(is_active(t))
            return 0.0
        end
        return gross_inv_income_pp(t) - fund_expense_pp(t) - asset_charge_pp(t) - inv_income_pp(t)
    end

    # True when the investment identity closes at **every** projected month.
    @cell function check_charge_split()::Bool
        for t in 0:(proj_len() - 1)
            if !(abs(check_charge_split_resid(t)) < check_tol_charge)
                return false
            end
        end
        return true
    end
end

# The unclipped VIX-squared fee formula [S4][S6].
function fee_rate_vix_raw(policy, phi_0::Float64, vix_sq_avg::Float64)::Float64
        return phi_0 + policy.assumptions.vix_fee_coef * (vix_sq_avg / policy.assumptions.vix_divisor - policy.assumptions.vix_offset)
end

# Clip a VIX-formula rate to the movement band and the absolute corridor [S4].
function fee_rate_vix_clip(policy, prior::Float64, raw::Float64)::Float64
        lo = max(policy.assumptions.vix_corridor_lo, prior - policy.assumptions.vix_band)
        hi = min(policy.assumptions.vix_corridor_hi, prior + policy.assumptions.vix_band)
        return min(hi, max(lo, raw))
end

# lambda(M): the VM-21 §7.B.1 Alternative Methodology multiplier [R1].
function lapse_itm_mult(policy, ratio::Float64)::Float64
        raw = 1.0 - policy.assumptions.lapse_itm_mult_coef * (ratio - policy.assumptions.lapse_itm_threshold)
        return min(policy.assumptions.lapse_itm_upper, max(policy.assumptions.lapse_itm_lower, raw))
end
end
