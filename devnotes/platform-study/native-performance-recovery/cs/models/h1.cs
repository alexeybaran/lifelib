// VA monthly actuarial model. Cell names are stable fixture identifiers.
using System;
using System.Collections.Generic;
using NativeStudy;

namespace NativeStudy.Models;

public sealed class ProductAssumptions(InputBook book)
{
    public double CheckTolPols { get; } = book.Assumption<double>("check_tol_pols");
    public double CheckTolCharge { get; } = book.Assumption<double>("check_tol_charge");
    public double CheckTolAv { get; } = book.Assumption<double>("check_tol_av");
    public long PreIssue { get; } = book.Assumption<long>("PRE_ISSUE");
    public long Expired { get; } = book.Assumption<long>("EXPIRED");
    public long Depleted { get; } = book.Assumption<long>("DEPLETED");
    public long Accum { get; } = book.Assumption<long>("ACCUM");
    public long AftDecr { get; } = book.Assumption<long>("AFT_DECR");
    public long All { get; } = book.Assumption<long>("ALL");
    public long BefAnniv { get; } = book.Assumption<long>("BEF_ANNIV");
    public long BefDecr { get; } = book.Assumption<long>("BEF_DECR");
    public long BefFee { get; } = book.Assumption<long>("BEF_FEE");
    public long BefInv { get; } = book.Assumption<long>("BEF_INV");
    public long BefLapse { get; } = book.Assumption<long>("BEF_LAPSE");
    public long BefNb { get; } = book.Assumption<long>("BEF_NB");
    public long BefPrem { get; } = book.Assumption<long>("BEF_PREM");
    public long BefWd { get; } = book.Assumption<long>("BEF_WD");
    public long Cmt10 { get; } = book.Assumption<long>("CMT10");
    public long Death { get; } = book.Assumption<long>("DEATH");
    public long Eom { get; } = book.Assumption<long>("EOM");
    public long Lapse { get; } = book.Assumption<long>("LAPSE");
    public long Maturity { get; } = book.Assumption<long>("MATURITY");
    public long VixSq { get; } = book.Assumption<long>("VIX_SQ");
    public double AssetChargeAdmin { get; } = book.Assumption<double>("asset_charge_admin");
    public double AssetChargeMe { get; } = book.Assumption<double>("asset_charge_me");
    public double AvDepletionThreshold { get; } = book.Assumption<double>("av_depletion_threshold");
    public double BonusPct { get; } = book.Assumption<double>("bonus_pct");
    public long BonusPeriodYears { get; } = book.Assumption<long>("bonus_period_years");
    public long BonusRestartAge { get; } = book.Assumption<long>("bonus_restart_age");
    public double CmtCap { get; } = book.Assumption<double>("cmt_cap");
    public double CmtFloor { get; } = book.Assumption<double>("cmt_floor");
    public double CmtRoundStep { get; } = book.Assumption<double>("cmt_round_step");
    public double CmtSpread { get; } = book.Assumption<double>("cmt_spread");
    public double CmtSpreadPredraw { get; } = book.Assumption<double>("cmt_spread_predraw");
    public double CommRateAcq { get; } = book.Assumption<double>("comm_rate_acq");
    public double ExpenseAcq { get; } = book.Assumption<double>("expense_acq");
    public double ExpenseAvRate { get; } = book.Assumption<double>("expense_av_rate");
    public long ExpenseBaseYear { get; } = book.Assumption<long>("expense_base_year");
    public double ExpenseMaint { get; } = book.Assumption<double>("expense_maint");
    public double FeeIncreaseMax { get; } = book.Assumption<double>("fee_increase_max");
    public long FeeResetYears { get; } = book.Assumption<long>("fee_reset_years");
    public long ForlifeAge { get; } = book.Assumption<long>("forlife_age");
    public double FreeWdRate { get; } = book.Assumption<double>("free_wd_rate");
    public long GlwbIssueAgeMax { get; } = book.Assumption<long>("glwb_issue_age_max");
    public long GmdbGrowthCutoffAge { get; } = book.Assumption<long>("gmdb_growth_cutoff_age");
    public long GmdbIssueAgeMax { get; } = book.Assumption<long>("gmdb_issue_age_max");
    public long GwbAdjAge { get; } = book.Assumption<long>("gwb_adj_age");
    public long GwbAdjMinYear { get; } = book.Assumption<long>("gwb_adj_min_year");
    public double GwbAdjPct { get; } = book.Assumption<double>("gwb_adj_pct");
    public double GwbCap { get; } = book.Assumption<double>("gwb_cap");
    public double InflationRate { get; } = book.Assumption<double>("inflation_rate");
    public long IssueAgeMax { get; } = book.Assumption<long>("issue_age_max");
    public long IssueAgeMin { get; } = book.Assumption<long>("issue_age_min");
    public double LapseItmLower { get; } = book.Assumption<double>("lapse_itm_lower");
    public double LapseItmMultCoef { get; } = book.Assumption<double>("lapse_itm_mult_coef");
    public double LapseItmThreshold { get; } = book.Assumption<double>("lapse_itm_threshold");
    public double LapseItmUpper { get; } = book.Assumption<double>("lapse_itm_upper");
    public double LapseRateSc { get; } = book.Assumption<double>("lapse_rate_sc");
    public double LapseRateShock { get; } = book.Assumption<double>("lapse_rate_shock");
    public double LapseRateUlt { get; } = book.Assumption<double>("lapse_rate_ult");
    public double LapseWdYearFactor { get; } = book.Assumption<double>("lapse_wd_year_factor");
    public double MaintFee { get; } = book.Assumption<double>("maint_fee");
    public double MaintFeeWaiverAv { get; } = book.Assumption<double>("maint_fee_waiver_av");
    public long OmegaAge { get; } = book.Assumption<long>("omega_age");
    public double PhiGlwbCurr { get; } = book.Assumption<double>("phi_glwb_curr");
    public double PhiGlwbMax { get; } = book.Assumption<double>("phi_glwb_max");
    public double PhiGmdbCurr { get; } = book.Assumption<double>("phi_gmdb_curr");
    public long RollupAgeSplit { get; } = book.Assumption<long>("rollup_age_split");
    public double RollupPctOld { get; } = book.Assumption<double>("rollup_pct_old");
    public double RollupPctYoung { get; } = book.Assumption<double>("rollup_pct_young");
    public long SubaccountIdMax { get; } = book.Assumption<long>("subaccount_id_max");
    public long SurrChargeYears { get; } = book.Assumption<long>("surr_charge_years");
    public long ValuationYear { get; } = book.Assumption<long>("valuation_year");
    public double VixBand { get; } = book.Assumption<double>("vix_band");
    public double VixCorridorHi { get; } = book.Assumption<double>("vix_corridor_hi");
    public double VixCorridorLo { get; } = book.Assumption<double>("vix_corridor_lo");
    public double VixDivisor { get; } = book.Assumption<double>("vix_divisor");
    public double VixFeeCoef { get; } = book.Assumption<double>("vix_fee_coef");
    public double VixOffset { get; } = book.Assumption<double>("vix_offset");
}

public sealed class ProductData(InputBook book)
{
    public Table<double> AdjPpInit { get; } = book.Table<double>("adj_pp_init");
    public Table<long> AgeAtEntry { get; } = book.Table<long>("age_at_entry");
    public Table<double> AllocArray { get; } = book.Table<double>("alloc_array");
    public Table<double> BbPpInit { get; } = book.Table<double>("bb_pp_init");
    public Table<long> BonusEndInit { get; } = book.Table<long>("bonus_end_init");
    public Table<long> CdscLastYears { get; } = book.Table<long>("cdsc_last_years");
    public Table<long> CdscNumber { get; } = book.Table<long>("cdsc_number");
    public Table<double> Cmt10Array { get; } = book.Table<double>("cmt10_array");
    public Table<long> DurationMth { get; } = book.Table<long>("duration_mth");
    public Table<double> FreeWdUsedCumPpYtdInit { get; } = book.Table<double>("free_wd_used_cum_pp_ytd_init");
    public Table<double> FundExpenseArray { get; } = book.Table<double>("fund_expense_array");
    public Table<long> FundHeld { get; } = book.Table<long>("fund_held");
    public Table<long> FundSetNumber { get; } = book.Table<long>("fund_set_number");
    public Table<long> FundSubCount { get; } = book.Table<long>("fund_sub_count");
    public Table<long> FundSubIdLast { get; } = book.Table<long>("fund_sub_id_last");
    public Table<long> FundSubIds { get; } = book.Table<long>("fund_sub_ids");
    public Table<long> GawaGridNumber { get; } = book.Table<long>("gawa_grid_number");
    public Table<long> GawaLastBand { get; } = book.Table<long>("gawa_last_band");
    public Table<double> GawaPctArray { get; } = book.Table<double>("gawa_pct_array");
    public Table<double> GawaPctInit { get; } = book.Table<double>("gawa_pct_init");
    public Table<long> GawaPctZeroByPoint { get; } = book.Table<long>("gawa_pct_zero_by_point");
    public Table<double> GawaPpInit { get; } = book.Table<double>("gawa_pp_init");
    public Table<double> GmdbDfdAccPpYtdInit { get; } = book.Table<double>("gmdb_dfd_acc_pp_ytd_init");
    public Table<double> GmdbFactorAccYtdInit { get; } = book.Table<double>("gmdb_factor_acc_ytd_init");
    public Table<double> GwbPpInit { get; } = book.Table<double>("gwb_pp_init");
    public Table<long> HasWdInit { get; } = book.Table<long>("has_wd_init");
    public Table<long> IsFeeResetNone { get; } = book.Table<long>("is_fee_reset_none");
    public Table<long> IsFeeResetQuinquennial { get; } = book.Table<long>("is_fee_reset_quinquennial");
    public Table<long> IsFeeResetVix { get; } = book.Table<long>("is_fee_reset_vix");
    public Table<long> IsGmdbBasic { get; } = book.Table<long>("is_gmdb_basic");
    public Table<long> IsGmdbRatchet { get; } = book.Table<long>("is_gmdb_ratchet");
    public Table<long> IsGmdbRollup { get; } = book.Table<long>("is_gmdb_rollup");
    public Table<long> IsRollupCmtLinked { get; } = book.Table<long>("is_rollup_cmt_linked");
    public Table<long> IsRollupFixed { get; } = book.Table<long>("is_rollup_fixed");
    public Table<long> IsStepupAnnual { get; } = book.Table<long>("is_stepup_annual");
    public Table<long> IsStepupHighestQuarterly { get; } = book.Table<long>("is_stepup_highest_quarterly");
    public long MortAgeBase { get; } = book.Scalar<long>("mort_age_base");
    public Table<long> MortAgeFirsts { get; } = book.Table<long>("mort_age_firsts");
    public Table<long> MortAgeLasts { get; } = book.Table<long>("mort_age_lasts");
    public long MortLastAge { get; } = book.Scalar<long>("mort_last_age");
    public Table<long> MortSchedule { get; } = book.Table<long>("mort_schedule");
    public Table<double> MortTableArray { get; } = book.Table<double>("mort_table_array");
    public Table<double> NpPpInit { get; } = book.Table<double>("np_pp_init");
    public Table<double> PhiGlwbInit { get; } = book.Table<double>("phi_glwb_init");
    public Table<long> PointId { get; } = book.Table<long>("point_id");
    public Table<double> PolicyCount { get; } = book.Table<double>("policy_count");
    public Table<double> PremAmountArray { get; } = book.Table<double>("prem_amount_array");
    public Table<double> Premium { get; } = book.Table<double>("premium");
    public Table<double> PremiumTaxRate { get; } = book.Table<double>("premium_tax_rate");
    public Table<long> RateFirstMths { get; } = book.Table<long>("rate_first_mths");
    public Table<long> RateScenarioNumber { get; } = book.Table<long>("rate_scenario_number");
    public Table<double> RbPpInit { get; } = book.Table<double>("rb_pp_init");
    public Table<double> RbPpPrevAnnivInit { get; } = book.Table<double>("rb_pp_prev_anniv_init");
    public long ReadLastAge { get; } = book.Scalar<long>("read_last_age");
    public long ReadLastMth { get; } = book.Scalar<long>("read_last_mth");
    public long ReadLastSubId { get; } = book.Scalar<long>("read_last_sub_id");
    public Table<double> ReturnArray { get; } = book.Table<double>("return_array");
    public Table<long> ReturnFirstMths { get; } = book.Table<long>("return_first_mths");
    public Table<long> ReturnScenarioNumber { get; } = book.Table<long>("return_scenario_number");
    public Table<double> RpPpInit { get; } = book.Table<double>("rp_pp_init");
    public Table<double> SaPpInitArray { get; } = book.Table<double>("sa_pp_init_array");
    public Table<double> StepupBasePpYtdInit { get; } = book.Table<double>("stepup_base_pp_ytd_init");
    public Table<double> SumWdPpYtdInit { get; } = book.Table<double>("sum_wd_pp_ytd_init");
    public Table<double> SurrChargeRateArray { get; } = book.Table<double>("surr_charge_rate_array");
    public Table<long> TxnNumber { get; } = book.Table<long>("txn_number");
    public Table<double> VixSqArray { get; } = book.Table<double>("vix_sq_array");
    public Table<double> WdAmountArray { get; } = book.Table<double>("wd_amount_array");
    public Table<double> WdIntensity { get; } = book.Table<double>("wd_intensity");
    public Table<long> WdStartAge { get; } = book.Table<long>("wd_start_age");
    public Table<long> WdThisYearInit { get; } = book.Table<long>("wd_this_year_init");
}

public sealed partial class Projection(InputBook book) : PolicyProjection
{
    private ProductAssumptions Assumptions { get; } = new(book);
    private ProductData Data { get; } = new(book);
    // The label of the selected model point, its point_id, from Data.point_id.
    [Cell("point_id")]
    public long PointId()
    {
        return Data.PointId[PolicyRow];
    }

    // x: the issue age (ANB) of the selected model point.
    [Cell("age_at_entry")]
    public long AgeAtEntry()
    {
        return Data.AgeAtEntry[PolicyRow];
    }

    // The number Data gives the point's sex, by which its mortality is read.
    [Cell("mort_schedule")]
    public long MortSchedule()
    {
        return Data.MortSchedule[PolicyRow];
    }

    // The number of contracts the model point stands for, its policy_count column.
    [Cell("policy_count")]
    public double PolicyCount()
    {
        return Data.PolicyCount[PolicyRow];
    }

    // l(-1): contracts in force at the valuation date, before any month-0 event.
    [Cell("pols_if_init")]
    public double PolsIfInit()
    {
        return DurationMthInit() > 0 ? PolicyCount() : 0.0;
    }

    // tau: premium tax deducted from the purchase payment, 0% **[std]**, 0-3.5% [S2].
    [Cell("premium_tax_rate")]
    public double PremiumTaxRate()
    {
        return Data.PremiumTaxRate[PolicyRow];
    }

    // The single purchase payment, paid at the beginning of the issue month.
    [Cell("premium_single")]
    public double PremiumSingle()
    {
        return Data.Premium[PolicyRow];
    }

    // The number Data gives the point's fund_set, by which its funds are read.
    [Cell("fund_set_number")]
    public long FundSetNumber()
    {
        return Data.FundSetNumber[PolicyRow];
    }

    // The number of subaccounts the point's fund set holds.
    [Cell("subaccount_count")]
    public long SubaccountCount()
    {
        return Data.FundSubCount[FundSetNumber()];
    }

    // The id of the subaccount at position j of the point's fund set, in file order.
    [Cell("subaccount_id")]
    public long SubaccountId(long j)
    {
        long f = FundSetNumber();
        if (Data.FundSubIdLast[f] > Data.ReadLastSubId)
        {
            throw new ArgumentException($"PointId {PointId()}: the fund set holds subaccount {Data.FundSubIdLast[f]}, past Data.read_last_sub_id, {Data.ReadLastSubId}");
        }
        if (j < 0 || j >= SubaccountCount())
        {
            throw new ArgumentException($"PointId {PointId()}: the fund set holds no subaccount at position {j}");
        }
        return Data.FundSubIds[(f) * Data.FundSubIds.Stride(0) + j];
    }

    // alloc[i]: the share of net premium allocated to subaccount i, no rebalancing.
    [Cell("alloc")]
    public double Alloc(long i)
    {
        long f = FundSetNumber();
        if (i < 1 || i > Data.ReadLastSubId || Data.FundHeld[(f) * Data.FundHeld.Stride(0) + i] == 0)
        {
            throw new ArgumentException($"PointId {PointId()}: the fund set holds no subaccount {i}");
        }
        return Data.AllocArray[(f) * Data.AllocArray.Stride(0) + i];
    }

    // e_i: the annual fund expense ratio of subaccount i, paid to the fund [S2].
    [Cell("fund_expense_rate")]
    public double FundExpenseRate(long i)
    {
        long f = FundSetNumber();
        if (i < 1 || i > Data.ReadLastSubId || Data.FundHeld[(f) * Data.FundHeld.Stride(0) + i] == 0)
        {
            throw new ArgumentException($"PointId {PointId()}: the fund set holds no subaccount {i}");
        }
        return Data.FundExpenseArray[(f) * Data.FundExpenseArray.Stride(0) + i];
    }

    // The number Data gives the point's glwb_option, the row of its GAWA% grid.
    [Cell("gawa_grid_number")]
    public long GawaGridNumber()
    {
        return Data.GawaGridNumber[PolicyRow];
    }

    // Whether the step-up basis is annual_CV, the column decoded once a point.
    [Cell("is_stepup_annual")]
    public bool IsStepupAnnual()
    {
        return Data.IsStepupAnnual[PolicyRow] != 0;
    }

    // Whether the step-up basis is highest_quarterly_CV, the column decoded.
    [Cell("is_stepup_highest_quarterly")]
    public bool IsStepupHighestQuarterly()
    {
        return Data.IsStepupHighestQuarterly[PolicyRow] != 0;
    }

    // Whether the GMDB election is rollup, the column decoded once a point.
    [Cell("is_gmdb_rollup")]
    public bool IsGmdbRollup()
    {
        return Data.IsGmdbRollup[PolicyRow] != 0;
    }

    // Whether the GMDB election is ratchet, the annual ratchet, the column decoded.
    [Cell("is_gmdb_ratchet")]
    public bool IsGmdbRatchet()
    {
        return Data.IsGmdbRatchet[PolicyRow] != 0;
    }

    // Whether the GMDB election is basic, the return of premium, the column decoded.
    [Cell("is_gmdb_basic")]
    public bool IsGmdbBasic()
    {
        return Data.IsGmdbBasic[PolicyRow] != 0;
    }

    // The number Data gives the point's cdsc_schedule, the row of its scale.
    [Cell("cdsc_number")]
    public long CdscNumber()
    {
        return Data.CdscNumber[PolicyRow];
    }

    // Whether the GLWB fee reset rule is none, the column decoded once a point.
    [Cell("is_fee_reset_none")]
    public bool IsFeeResetNone()
    {
        return Data.IsFeeResetNone[PolicyRow] != 0;
    }

    // Whether the GLWB fee reset rule is quinquennial, the column decoded.
    [Cell("is_fee_reset_quinquennial")]
    public bool IsFeeResetQuinquennial()
    {
        return Data.IsFeeResetQuinquennial[PolicyRow] != 0;
    }

    // Whether the GLWB fee reset rule is vix, the column decoded once a point.
    [Cell("is_fee_reset_vix")]
    public bool IsFeeResetVix()
    {
        return Data.IsFeeResetVix[PolicyRow] != 0;
    }

    // Whether the GMDB roll-up rule is fixed, the column decoded once a point.
    [Cell("is_rollup_fixed")]
    public bool IsRollupFixed()
    {
        return Data.IsRollupFixed[PolicyRow] != 0;
    }

    // Whether the GMDB roll-up rule is cmt_linked, the column decoded once a point.
    [Cell("is_rollup_cmt_linked")]
    public bool IsRollupCmtLinked()
    {
        return Data.IsRollupCmtLinked[PolicyRow] != 0;
    }

    // The attained age at which GLWB withdrawals begin; 70 in the base run **[std]**.
    [Cell("wd_start_age")]
    public long WdStartAge()
    {
        return Data.WdStartAge[PolicyRow];
    }

    // The fraction of the annual limit withdrawn once activated; 100% **[std]**.
    [Cell("wd_intensity")]
    public double WdIntensity()
    {
        return Data.WdIntensity[PolicyRow];
    }

    // The number Data gives the point's scenario_id in the return scenarios.
    [Cell("return_scenario_number")]
    public long ReturnScenarioNumber()
    {
        return Data.ReturnScenarioNumber[PolicyRow];
    }

    // The number Data gives the point's scenario_id in the rate scenarios.
    [Cell("rate_scenario_number")]
    public long RateScenarioNumber()
    {
        return Data.RateScenarioNumber[PolicyRow];
    }

    // The number Data gives the point's txn_id, the row of its programme.
    [Cell("txn_number")]
    public long TxnNumber()
    {
        return Data.TxnNumber[PolicyRow];
    }

    // Completed policy months at the valuation date, the duration_mth column.
    [Cell("duration_mth_init")]
    public long DurationMthInit()
    {
        return Data.DurationMth[PolicyRow];
    }

    // True when the model point is in force at the valuation date, not issued at or after.
    [Cell("is_inforce")]
    public bool IsInforce()
    {
        return DurationMthInit() > 0;
    }

    // AV entering month 0, per contract: the sum of the subaccount values carried in.
    [Cell("av_pp_init")]
    public double AvPpInit()
    {
        double total = 0.0;
        for (long j = 0, _end1 = SubaccountCount(); j < _end1; j += 1)
        {
            total = total + SaPpInit(SubaccountId(j));
        }
        return total;
    }

    // SA_i entering month 0, per contract: the model point's sa_pp_init_<i> column.
    [Cell("sa_pp_init")]
    public double SaPpInit(long i)
    {
        if (i < 1 || i > Data.ReadLastSubId)
        {
            throw new ArgumentException($"PointId {PointId()}: subaccount ids run from 1 to {Data.ReadLastSubId}, Data.read_last_sub_id; there is no subaccount {i}");
        }
        return Data.SaPpInitArray[(PolicyRow) * Data.SaPpInitArray.Stride(0) + i];
    }

    // GWB entering month 0, the gwb_pp_init column.
    [Cell("gwb_pp_init")]
    public double GwbPpInit()
    {
        return Data.GwbPpInit[PolicyRow];
    }

    // GAWA entering month 0, the gawa_pp_init column.
    [Cell("gawa_pp_init")]
    public double GawaPpInit()
    {
        return Data.GawaPpInit[PolicyRow];
    }

    // The GAWA% locked by the valuation date; 0 when none has been locked.
    [Cell("gawa_pct_init")]
    public double GawaPctInit()
    {
        return Data.GawaPctInit[PolicyRow];
    }

    // Whether a withdrawal was taken before the valuation date, the has_wd_init column.
    [Cell("has_wd_init")]
    public bool HasWdInit()
    {
        return Data.HasWdInit[PolicyRow] != 0;
    }

    // Bonus Base entering month 0, the bb_pp_init column; it initializes at GWB [S1].
    [Cell("bb_pp_init")]
    public double BbPpInit()
    {
        return Data.BbPpInit[PolicyRow];
    }

    // GMDB Benefit Base entering month 0, the rb_pp_init column.
    [Cell("rb_pp_init")]
    public double RbPpInit()
    {
        return Data.RbPpInit[PolicyRow];
    }

    // Cumulative Net Premiums entering month 0, the np_pp_init column.
    [Cell("np_pp_init")]
    public double NpPpInit()
    {
        return Data.NpPpInit[PolicyRow];
    }

    // Remaining Premium entering month 0, the rp_pp_init column; the CDSC basis [S2].
    [Cell("rp_pp_init")]
    public double RpPpInit()
    {
        return Data.RpPpInit[PolicyRow];
    }

    // GWB Adjustment entering month 0, the adj_pp_init column.
    [Cell("adj_pp_init")]
    public double AdjPpInit()
    {
        return Data.AdjPpInit[PolicyRow];
    }

    // The contract year the Bonus Period ends, carried into the frame.
    [Cell("bonus_end_init")]
    public long BonusEndInit()
    {
        return Data.BonusEndInit[PolicyRow];
    }

    // SumW_y entering month 0: the withdrawals of the contract year to date, per contract.
    [Cell("sum_wd_pp_ytd_init")]
    public double SumWdPpYtdInit()
    {
        return Data.SumWdPpYtdInit[PolicyRow];
    }

    // The free allowance used in the contract year to date, entering month 0.
    [Cell("free_wd_used_cum_pp_ytd_init")]
    public double FreeWdUsedCumPpYtdInit()
    {
        return Data.FreeWdUsedCumPpYtdInit[PolicyRow];
    }

    // The GMDB dollar-for-dollar reduction accrued in the contract year to date.
    [Cell("gmdb_dfd_acc_pp_ytd_init")]
    public double GmdbDfdAccPpYtdInit()
    {
        return Data.GmdbDfdAccPpYtdInit[PolicyRow];
    }

    // The GMDB proportional factor accrued in the contract year to date, entering month 0.
    [Cell("gmdb_factor_acc_ytd_init")]
    public double GmdbFactorAccYtdInit()
    {
        return Data.GmdbFactorAccYtdInit[PolicyRow];
    }

    // Whether the contract year under way took a withdrawal before the valuation month.
    [Cell("wd_this_year_init")]
    public bool WdThisYearInit()
    {
        return Data.WdThisYearInit[PolicyRow] != 0;
    }

    // RB at the anniversary that opened the contract year under way at the valuation date.
    [Cell("rb_pp_prev_anniv_init")]
    public double RbPpPrevAnnivInit()
    {
        return Data.RbPpPrevAnnivInit[PolicyRow];
    }

    // The highest account value at the year's quarterly anniversaries before month 0.
    [Cell("stepup_base_pp_ytd_init")]
    public double StepupBasePpYtdInit()
    {
        return Data.StepupBasePpYtdInit[PolicyRow];
    }

    // The VIX-formula GLWB charge rate of the last contract quarter before month 0.
    [Cell("phi_glwb_init")]
    public double PhiGlwbInit()
    {
        return Data.PhiGlwbInit[PolicyRow];
    }

    // Contract term in years: entry age to omega_age **[std]**.
    [Cell("policy_term")]
    public long PolicyTerm()
    {
        return Assumptions.OmegaAge - AgeAtEntry();
    }

    // The policy month at which cover ends: 12 * policy_term().
    [Cell("maturity_mth")]
    public long MaturityMth()
    {
        return 12 * PolicyTerm();
    }

    // The number of months from the valuation date to the end of cover.
    [Cell("proj_len")]
    public long ProjLen()
    {
        long x = AgeAtEntry();
        if (x < Assumptions.IssueAgeMin)
        {
            throw new ArgumentException($"PointId {PointId()}: issue Age {x} is below Assumptions.IssueAgeMin, {Assumptions.IssueAgeMin}; lower Assumptions.IssueAgeMin, and rebuild a compiled model, whose caches it sizes, to project it");
        }
        if (x > Assumptions.IssueAgeMax)
        {
            throw new ArgumentException($"PointId {PointId()}: issue Age {x} is above Assumptions.IssueAgeMax, {Assumptions.IssueAgeMax}; raise Assumptions.IssueAgeMax to project it");
        }
        if (x > Assumptions.GlwbIssueAgeMax)
        {
            throw new ArgumentException($"PointId {PointId()}: issue Age {x} is above Assumptions.GlwbIssueAgeMax, {Assumptions.GlwbIssueAgeMax}, the GLWB's oldest; raise Assumptions.GlwbIssueAgeMax to project it");
        }
        if ((IsGmdbRollup() || IsGmdbRatchet()) && x > Assumptions.GmdbIssueAgeMax)
        {
            throw new ArgumentException($"PointId {PointId()}: issue Age {x} is above Assumptions.GmdbIssueAgeMax, {Assumptions.GmdbIssueAgeMax}, the add-on GMDB's oldest; raise Assumptions.GmdbIssueAgeMax to project it");
        }
        long top = Data.FundSubIdLast[FundSetNumber()];
        if (top > Assumptions.SubaccountIdMax)
        {
            throw new ArgumentException($"PointId {PointId()}: its fund set holds subaccount {top}, above Assumptions.SubaccountIdMax, {Assumptions.SubaccountIdMax}; raise Assumptions.SubaccountIdMax and Data.read_last_sub_id, and rebuild a compiled model, whose caches it sizes, to project it");
        }
        if (MaturityMth() <= 0)
        {
            throw new ArgumentException($"PointId {PointId()}: AgeAtEntry {AgeAtEntry()} is at or past Assumptions.OmegaAge {Assumptions.OmegaAge}: the contract has no cover");
        }
        long n = MaturityMth() - DurationMthInit();
        if (n <= 0)
        {
            throw new ArgumentException($"PointId {PointId()}: DurationMth {DurationMthInit()} is at or past the end of cover, policy month {MaturityMth()}");
        }
        long d = DurationMthInit();
        if (d <= 0)
        {
            return n;
        }
        double threshold = Assumptions.AvDepletionThreshold;
        if (AvPpInit() <= threshold && !(Math.Abs(AvPpInit()) <= 1e-08))
        {
            throw new ArgumentException($"PointId {PointId()}: AvPpInit must be 0, to within 1e-8, on a policy depleted at the valuation date, its account value at or below Assumptions.AvDepletionThreshold {threshold}: depletion releases the account in month 0 with no flow; it is {AvPpInit()}");
        }
        if (!HasWdInit() && !(AvPpInit() <= threshold) && GawaPctInit() > 0.0)
        {
            throw new ArgumentException($"PointId {PointId()}: GawaPctInit must be 0 on a policy that has not withdrawn and is not depleted, its account value above Assumptions.AvDepletionThreshold {threshold}: the GAWA% locks at the first withdrawal or at depletion; it is {GawaPctInit()}");
        }
        if (!HasWdInit() && AvPpInit() <= threshold && GawaPctInit() == 0.0 && Data.GawaPctZeroByPoint[PolicyRow] == 0)
        {
            throw new ArgumentException($"PointId {PointId()}: GawaPctInit must be more than 0 on a depleted policy that has not withdrawn: depletion locks the GAWA% of the attained Age it falls at, which the point's grid gives as more than 0 at every attained Age the policy reached before the valuation month");
        }
        if (IsStepupHighestQuarterly() && MonthInPeriod(d, 12) >= 3 && !(AvPpInit() <= threshold) && !(StepupBasePpYtdInit() > threshold))
        {
            throw new ArgumentException($"PointId {PointId()}: StepupBasePpYtdInit must be above Assumptions.AvDepletionThreshold {threshold} on a policy not depleted, DurationMth % 12 3 or more: every quarter end of the year before the valuation month closed above it; it is {StepupBasePpYtdInit()}");
        }
        double curr = Assumptions.PhiGlwbCurr;
        double lo = Assumptions.VixCorridorLo;
        double hi = Assumptions.VixCorridorHi;
        if (IsFeeResetVix() && (3 <= d && d < 6) && PhiGlwbInit() != curr)
        {
            throw new ArgumentException($"PointId {PointId()}: PhiGlwbInit must be Assumptions.PhiGlwbCurr, {curr}, in the second contract quarter, DurationMth 3 to 5: the prior is the first quarter's rate; it is {PhiGlwbInit()}");
        }
        if (IsFeeResetVix() && d >= 6 && !(PhiGlwbInit() <= hi && (PhiGlwbInit() >= lo || !(curr >= lo && lo <= hi))))
        {
            throw new ArgumentException($"PointId {PointId()}: PhiGlwbInit must be at most Assumptions.VixCorridorHi, {hi}, and at least Assumptions.VixCorridorLo, {lo}, where Assumptions.PhiGlwbCurr is, from the third contract quarter, DurationMth 6 or more: the clip holds every rate after the first there; it is {PhiGlwbInit()}");
        }
        return n;
    }

    // Policy months already **elapsed** at the start of month t.
    [Cell("duration_mth")]
    public long DurationMth(long month)
    {
        return DurationMthInit() + month;
    }

    // The first month the contract is on the books: max(0, -duration_mth_init()).
    [Cell("t_entry")]
    public long TEntry()
    {
        return Math.Max(0, -DurationMthInit());
    }

    // Whether month t is inside cover: issued, and not past the last covered month.
    [Cell("is_active")]
    public bool IsActive(long month)
    {
        return 0 <= DurationMth(month) && DurationMth(month) < MaturityMth();
    }

    // y(t): the contract year containing month t, **1-based**: 1 in the first year.
    [Cell("policy_year")]
    public long PolicyYear(long month)
    {
        return PeriodIndex(DurationMth(month), 12) + 1;
    }

    // Completed contract years at month t, policy_year(t) - 1; 0 in the first year.
    [Cell("duration")]
    public long Duration(long month)
    {
        return PeriodIndex(DurationMth(month), 12);
    }

    // a(t) = x + y - 1: the attained age (ANB) during month t.
    [Cell("age")]
    public long Age(long month)
    {
        return AgeAtEntry() + Duration(month);
    }

    // The attained age just after the Contract Anniversary at the end of month t.
    [Cell("age_at_anniv")]
    public long AgeAtAnniv(long month)
    {
        return AgeAtEntry() + PolicyYear(month);
    }

    // k(t): the contract quarter containing month t, **1-based**: 1 in months 0 to 2.
    [Cell("contract_quarter")]
    public long ContractQuarter(long month)
    {
        return PeriodIndex(DurationMth(month), 3) + 1;
    }

    // True at the end of a Contract Anniversary month.
    [Cell("is_anniv")]
    public bool IsAnniv(long month)
    {
        return IsActive(month) && MonthInPeriod(DurationMth(month) + 1, 12) == 0;
    }

    // True at a Contract Quarterly Anniversary, at the end of month t **[std]**.
    [Cell("is_quarterly_anniv")]
    public bool IsQuarterlyAnniv(long month)
    {
        return IsActive(month) && MonthInPeriod(DurationMth(month) + 1, 3) == 0;
    }

    // True in the first month of a contract year, where SumW_y resets [S1].
    [Cell("is_year_start")]
    public bool IsYearStart(long month)
    {
        return IsActive(month) && MonthInPeriod(DurationMth(month), 12) == 0;
    }

    // The month that **closes** the contract year of month t, on the valuation clock.
    [Cell("anniv_mth")]
    public long AnnivMth(long month)
    {
        return month + 11 - MonthInPeriod(DurationMth(month), 12);
    }

    // The month whose **closing** value opens the contract year of month t.
    [Cell("year_open_mth")]
    public long YearOpenMth(long month)
    {
        return month - 1 - MonthInPeriod(DurationMth(month), 12);
    }

    // The projection index t of the policy month with m months elapsed.
    [Cell("t_of_month")]
    public long TOfMonth(long m)
    {
        return m - DurationMthInit();
    }

    // r_i(t): the gross monthly fund return of subaccount i, a scenario input.
    [Cell("inv_return_mth")]
    public double InvReturnMth(long month, [FiniteKey("subaccount_id_max", 1, memberCount: nameof(SubaccountCount), memberAt: nameof(SubaccountId))] long i)
    {
        if (i < 1 || i > Data.ReadLastSubId)
        {
            throw new ArgumentException($"PointId {PointId()}: subaccount ids are held from 1 to {Data.ReadLastSubId}, Data.read_last_sub_id; there is no subaccount {i}");
        }
        long s = ReturnScenarioNumber();
        if (month < Data.ReturnFirstMths[(s) * Data.ReturnFirstMths.Stride(0) + i])
        {
            throw new ArgumentException($"PointId {PointId()}: the return scenario sets no return for subaccount {i} by month {month}");
        }
        if (month > Data.ReadLastMth)
        {
            throw new ArgumentException($"PointId {PointId()}: the return scenarios are held to month {Data.ReadLastMth}, Data.read_last_mth, and no projection reads month {month}");
        }
        return Data.ReturnArray[(s) * Data.ReturnArray.Stride(0) + (i) * Data.ReturnArray.Stride(1) + month];
    }

    // Step-function lookup of column name in the model point's rate scenario.
    [Cell("scenario_rate")]
    public double ScenarioRate(long month, long name)
    {
        long s = RateScenarioNumber();
        if (month < Data.RateFirstMths[s])
        {
            throw new ArgumentException($"PointId {PointId()}: the rate scenario sets no level by month {month}");
        }
        if (month > Data.ReadLastMth)
        {
            throw new ArgumentException($"PointId {PointId()}: the rate scenarios are held to month {Data.ReadLastMth}, Data.read_last_mth, and no projection reads month {month}");
        }
        if (name == Assumptions.VixSq)
        {
            return Data.VixSqArray[(s) * Data.VixSqArray.Stride(0) + month];
        }
        else if (name == Assumptions.Cmt10)
        {
            return Data.Cmt10Array[(s) * Data.Cmt10Array.Stride(0) + month];
        }
        throw new ArgumentException("invalid name");
    }

    // The quarterly average of daily VIX-squared for contract quarter k [S4][S6].
    [Cell("vix_sq")]
    public double VixSq(long k)
    {
        return ScenarioRate(TOfMonth(3 * k - 1), Assumptions.VixSq);
    }

    // The 20-day average 10-year Constant Maturity Treasury rate at month t [S7].
    [Cell("cmt10")]
    public double Cmt10(long month)
    {
        return ScenarioRate(month, Assumptions.Cmt10);
    }

    // The monthly unit value factor of subaccount i.
    [Cell("unit_growth")]
    public double UnitGrowth(long month, [FiniteKey("subaccount_id_max", 1, memberCount: nameof(SubaccountCount), memberAt: nameof(SubaccountId))] long i)
    {
        return (1.0 + InvReturnMth(month, i)) * (1.0 - FundExpenseRate(i) / 12.0) * (1.0 - (Assumptions.AssetChargeMe + Assumptions.AssetChargeAdmin) / 12.0);
    }

    // SA_i at month t read at the point given by timing; see the Space docstring.
    [Cell("sa_pp_at")]
    public double SaPpAt(long month, [FiniteKey("subaccount_id_max", 1, memberCount: nameof(SubaccountCount), memberAt: nameof(SubaccountId))] long i, long timing)
    {
        if (!IsActive(month) || DepletedOpen(month))
        {
            return 0.0;
        }
        double sa = month > TEntry() ? SaPp(month - 1, i) : SaPpInit(i);
        if (timing == Assumptions.BefPrem)
        {
            return sa;
        }
        sa = sa + Alloc(i) * PremToAvPp(month);
        if (timing == Assumptions.BefWd)
        {
            return sa;
        }
        double @base = AvPpAt(month, Assumptions.BefWd);
        sa = @base > 0.0 ? sa * (1.0 - WdPp(month) / @base) : 0.0;
        if (timing == Assumptions.BefInv)
        {
            return sa;
        }
        sa = sa * UnitGrowth(month, i);
        if (timing == Assumptions.BefFee)
        {
            return sa;
        }
        if (timing == Assumptions.Eom)
        {
            return SaPp(month, i);
        }
        throw new ArgumentException("invalid timing");
    }

    // SA_i(t): the value of subaccount i per contract at the end of month t.
    [Cell("sa_pp")]
    public double SaPp(long month, [FiniteKey("subaccount_id_max", 1, memberCount: nameof(SubaccountCount), memberAt: nameof(SubaccountId))] long i)
    {
        if (!IsActive(month) || DepletedOpen(month))
        {
            return 0.0;
        }
        double beforeFees = SaPpAt(month, i, Assumptions.BefFee);
        double accountValue = AvPpAt(month, Assumptions.BefFee);
        return accountValue > 0.0 ? beforeFees * (1.0 - ChargePp(month) / accountValue) : 0.0;
    }

    // AV at month t read at the point given by timing: the sum over subaccounts.
    [Cell("av_pp_at")]
    public double AvPpAt(long month, long timing)
    {
        double total = 0.0;
        for (long j = 0, _end1 = SubaccountCount(); j < _end1; j += 1)
        {
            total = total + SaPpAt(month, SubaccountId(j), timing);
        }
        return total;
    }

    // AV(t): the contract value per contract at the end of month t.
    [Cell("av_pp")]
    public double AvPp(long month)
    {
        double total = 0.0;
        for (long j = 0, _end1 = SubaccountCount(); j < _end1; j += 1)
        {
            total = total + SaPp(month, SubaccountId(j));
        }
        return total;
    }

    // The funds' own expense collected inside the unit value.
    [Cell("fund_expense_pp")]
    public double FundExpensePp(long month)
    {
        long i = default;
        if (!IsActive(month) || DepletedOpen(month))
        {
            return 0.0;
        }
        double total = 0.0;
        for (long j = 0, _end1 = SubaccountCount(); j < _end1; j += 1)
        {
            i = SubaccountId(j);
            total = total + SaPpAt(month, i, Assumptions.BefInv) * (1.0 + InvReturnMth(month, i)) * FundExpenseRate(i) / 12.0;
        }
        return total;
    }

    // The M&E and administrative asset charge collected inside the unit value.
    [Cell("asset_charge_pp")]
    public double AssetChargePp(long month)
    {
        long i = default;
        if (!IsActive(month) || DepletedOpen(month))
        {
            return 0.0;
        }
        double rate = (Assumptions.AssetChargeMe + Assumptions.AssetChargeAdmin) / 12.0;
        double total = 0.0;
        for (long j = 0, _end1 = SubaccountCount(); j < _end1; j += 1)
        {
            i = SubaccountId(j);
            total = total + SaPpAt(month, i, Assumptions.BefInv) * (1.0 + InvReturnMth(month, i)) * (1.0 - FundExpenseRate(i) / 12.0) * rate;
        }
        return total;
    }

    // The gross premium the point's programme schedules at policy month m, else 0.
    [Cell("prem_scheduled_pm")]
    public double PremScheduledPm(long m)
    {
        if (m < 0)
        {
            return 0.0;
        }
        if (m > Data.ReadLastMth)
        {
            throw new ArgumentException($"PointId {PointId()}: the programmes are held to policy month {Data.ReadLastMth}, Data.read_last_mth, and no projection reads policy month {m}");
        }
        return Data.PremAmountArray[(TxnNumber()) * Data.PremAmountArray.Stride(0) + m];
    }

    // The gross premium scheduled for month t in *transaction_table.csv*, else zero.
    [Cell("prem_scheduled_pp")]
    public double PremScheduledPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return PremScheduledPm(DurationMth(month));
    }

    // P(t): the gross premium paid at BOM of month t.
    [Cell("premium_pp")]
    public double PremiumPp(long month)
    {
        if (!IsActive(month) || DepletedOpen(month))
        {
            return 0.0;
        }
        double single = DurationMth(month) == 0 ? PremiumSingle() : 0.0;
        return single + PremScheduledPp(month);
    }

    // P(t)(1 - tau): the net premium that buys units and raises the guarantee bases.
    [Cell("prem_to_av_pp")]
    public double PremToAvPp(long month)
    {
        return PremiumPp(month) * (1.0 - PremiumTaxRate());
    }

    // The gross withdrawal the point's programme schedules at policy month m, else 0.
    [Cell("wd_scheduled_pm")]
    public double WdScheduledPm(long m)
    {
        if (m < 0)
        {
            return 0.0;
        }
        if (m > Data.ReadLastMth)
        {
            throw new ArgumentException($"PointId {PointId()}: the programmes are held to policy month {Data.ReadLastMth}, Data.read_last_mth, and no projection reads policy month {m}");
        }
        return Data.WdAmountArray[(TxnNumber()) * Data.WdAmountArray.Stride(0) + m];
    }

    // The gross withdrawal scheduled for month t in *transaction_table.csv*, else zero.
    [Cell("wd_scheduled_pp")]
    public double WdScheduledPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return WdScheduledPm(DurationMth(month));
    }

    // True when the GLWB utilization withdrawal falls in month t.
    [Cell("is_wd_month")]
    public bool IsWdMonth(long month)
    {
        if (!IsActive(month) || WdStartAge() <= 0)
        {
            return false;
        }
        if (DepletedOpen(month) || !IsYearStart(month))
        {
            return false;
        }
        return Age(month) >= WdStartAge();
    }

    // True when any withdrawal is taken in month t, before its amount is known.
    [Cell("is_wd_taken")]
    public bool IsWdTaken(long month)
    {
        if (!IsActive(month) || DepletedOpen(month))
        {
            return false;
        }
        return WdScheduledPp(month) > 0.0 || IsWdMonth(month);
    }

    // True when a withdrawal has been taken at or before month t.
    [Cell("has_wd_by")]
    public bool HasWdBy(long month)
    {
        if (!IsActive(month))
        {
            return false;
        }
        bool prior = month > TEntry() ? HasWdBy(month - 1) : HasWdInit();
        return prior || IsWdTaken(month);
    }

    // True in the month of the contract's first withdrawal.
    [Cell("is_first_wd")]
    public bool IsFirstWd(long month)
    {
        return IsWdTaken(month) && !(month > TEntry() ? HasWdBy(month - 1) : HasWdInit());
    }

    // Whether any withdrawal falls in the contract year containing month t.
    [Cell("is_wd_year")]
    public bool IsWdYear(long month)
    {
        if (!IsActive(month)) return false;
        long first = TOfMonth(12 * (PolicyYear(month) - 1));
        if (first < TEntry() && WdThisYearInit()) return true;
        for (long u = Math.Max(TEntry(), first); u < Math.Min(first + 12, ProjLen()); u += 1)
        {
            if (IsWdTaken(u)) return true;
        }
        return false;
    }

    // g(a): the GAWA% for attained age a, from *gawa_pct_table.csv* [S3].
    [Cell("gawa_pct_at_age")]
    public double GawaPctAtAge(long a)
    {
        long g = GawaGridNumber();
        if (a < 0)
        {
            return 0.0;
        }
        if (a > Data.ReadLastAge)
        {
            if (Data.GawaLastBand[g] > Data.ReadLastAge)
            {
                throw new ArgumentException($"PointId {PointId()}: the GAWA% grids are held to Age {Data.ReadLastAge}, Data.read_last_age, and no projection reads Age {a}");
            }
            a = Data.ReadLastAge;
        }
        return Data.GawaPctArray[(g) * Data.GawaPctArray.Stride(0) + a];
    }

    // L(t) = max(GAWA, RMD): the annual withdrawal limit governing month t [S1].
    [Cell("wd_limit_pp")]
    public double WdLimitPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (IsFirstWd(month))
        {
            return GawaPctAtAge(Age(month)) * GwbPpAt(month, Assumptions.BefWd);
        }
        return GawaPpAt(month, Assumptions.BefWd);
    }

    // The GLWB utilization withdrawal: wd_intensity x L(t) once activated **[std]**.
    [Cell("wd_glwb_pp")]
    public double WdGlwbPp(long month)
    {
        return IsWdMonth(month) ? WdIntensity() * WdLimitPp(month) : 0.0;
    }

    // The gross withdrawal requested at BOM of month t, before capping at AV.
    [Cell("wd_pp_due")]
    public double WdPpDue(long month)
    {
        if (!IsActive(month) || DepletedOpen(month))
        {
            return 0.0;
        }
        return WdScheduledPp(month) + WdGlwbPp(month);
    }

    // W(t): the gross amount removed from the contract value at BOM of month t.
    [Cell("wd_pp")]
    public double WdPp(long month)
    {
        double due = WdPpDue(month);
        double held = AvPpAt(month, Assumptions.BefWd);
        return Math.Min(due, held);
    }

    // SumW_y: cumulative withdrawals in the current contract year, including W(t) [S1].
    [Cell("sum_wd_pp")]
    public double SumWdPp(long month)
    {
        double prev = default;
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (IsYearStart(month))
        {
            prev = 0.0;
        }
        else if (month > TEntry())
        {
            prev = SumWdPp(month - 1);
        }
        else
        {
            prev = SumWdPpYtdInit();
        }
        return prev + WdPp(month);
    }

    // E(t) = min(W, SumW_y - L) if SumW_y > L else 0: the excess withdrawal [S1].
    [Cell("wd_excess_pp")]
    public double WdExcessPp(long month)
    {
        if (WdPp(month) <= 0.0)
        {
            return 0.0;
        }
        double over = SumWdPp(month) - WdLimitPp(month);
        return over > 0.0 ? Math.Min(WdPp(month), over) : 0.0;
    }

    // N(t) = W(t) - E(t): the guaranteed portion of the withdrawal [S1].
    [Cell("wd_nonexcess_pp")]
    public double WdNonexcessPp(long month)
    {
        return WdPp(month) - WdExcessPp(month);
    }

    // CV_pre: the contract value after the non-excess portion has been deducted [S1].
    [Cell("cv_pre_excess_pp")]
    public double CvPreExcessPp(long month)
    {
        return AvPpAt(month, Assumptions.BefWd) - WdNonexcessPp(month);
    }

    // 1 - E(t)/CV_pre: the pro-rata factor applied to GWB, GAWA and BB [S1].
    [Cell("excess_factor")]
    public double ExcessFactor(long month)
    {
        double @base = CvPreExcessPp(month);
        if (@base <= 0.0)
        {
            return 0.0;
        }
        return Math.Max(0.0, 1.0 - WdExcessPp(month) / @base);
    }

    // The charge-free amount at month t: earnings first, then 10% of Remaining Premium.
    [Cell("free_wd_allow")]
    public double FreeWdAllow(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double rp = (month > TEntry() ? RpPp(month - 1) : RpPpInit()) + PremiumPp(month);
        double earnings = Math.Max(0.0, AvPpAt(month, Assumptions.BefWd) - rp);
        return Math.Max(earnings, Assumptions.FreeWdRate * rp);
    }

    // The free-withdrawal allowance still unused in the contract year at BOM of month t.
    [Cell("free_wd_avail")]
    public double FreeWdAvail(long month)
    {
        double used = default;
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (IsYearStart(month))
        {
            used = 0.0;
        }
        else if (month > TEntry())
        {
            used = FreeWdUsedCumPp(month - 1);
        }
        else
        {
            used = FreeWdUsedCumPpYtdInit();
        }
        return Math.Max(0.0, FreeWdAllow(month) - used);
    }

    // The free-allowance portion of month t's withdrawal: min(FW, E(t)).
    [Cell("wd_free_pp")]
    public double WdFreePp(long month)
    {
        double avail = FreeWdAvail(month);
        double excess = WdExcessPp(month);
        return Math.Min(avail, excess);
    }

    // The free allowance consumed so far in the contract year, including month t.
    [Cell("free_wd_used_cum_pp")]
    public double FreeWdUsedCumPp(long month)
    {
        double prev = default;
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (IsYearStart(month))
        {
            prev = 0.0;
        }
        else if (month > TEntry())
        {
            prev = FreeWdUsedCumPp(month - 1);
        }
        else
        {
            prev = FreeWdUsedCumPpYtdInit();
        }
        return prev + WdFreePp(month);
    }

    // The portion of W(t) bearing no withdrawal charge at all.
    [Cell("wd_exempt_pp")]
    public double WdExemptPp(long month)
    {
        double w = WdPp(month);
        double cap = WdNonexcessPp(month) + FreeWdAvail(month);
        return Math.Min(w, cap);
    }

    // The portion of W(t) exposed to the CDSC: max(0, E(t) - free allowance).
    [Cell("wd_chargeable_pp")]
    public double WdChargeablePp(long month)
    {
        return WdPp(month) - WdExemptPp(month);
    }

    // The withdrawal charge rate of the point's schedule at k completed years.
    [Cell("surr_charge_rate_at")]
    public double SurrChargeRateAt(long k)
    {
        long c = CdscNumber();
        if (k < 0)
        {
            throw new ArgumentException($"PointId {PointId()}: the withdrawal charge scale gives no rate at {k} completed years");
        }
        long last = Data.CdscLastYears[c];
        long y = Math.Min(k, last);
        if (y > PeriodIndex(Data.ReadLastMth, 12))
        {
            throw new ArgumentException($"PointId {PointId()}: the withdrawal charge scales are held to {PeriodIndex(Data.ReadLastMth, 12)} completed years, and no projection reads {y}");
        }
        return Data.SurrChargeRateArray[(c) * Data.SurrChargeRateArray.Stride(0) + y];
    }

    // The CDSC rate at month t, read off the **contract duration** [S2].
    [Cell("surr_charge_rate")]
    public double SurrChargeRate(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return SurrChargeRateAt(Duration(month));
    }

    // c(t): the withdrawal charge on month t's withdrawal [S2].
    [Cell("wd_charge_pp")]
    public double WdChargePp(long month)
    {
        return SurrChargeRate(month) * WdChargeablePp(month);
    }

    // The cash paid on month t's withdrawal, W(t) - c(t).
    [Cell("wd_payment_pp")]
    public double WdPaymentPp(long month)
    {
        return WdPp(month) - WdChargePp(month);
    }

    // The charge-free amount left for a full surrender at the end of month t.
    [Cell("surr_free_pp")]
    public double SurrFreePp(long month)
    {
        double rp = RpPp(month);
        double earnings = Math.Max(0.0, AvPp(month) - rp);
        double allow = Math.Max(earnings, Assumptions.FreeWdRate * rp);
        return Math.Max(0.0, allow - FreeWdUsedCumPp(month));
    }

    // The Remaining Premium withdrawn on a full surrender, net of the free amount [S2].
    [Cell("surr_chargeable_pp")]
    public double SurrChargeablePp(long month)
    {
        double rp = RpPp(month);
        double over = Math.Max(0.0, AvPp(month) - SurrFreePp(month));
        return Math.Min(rp, over);
    }

    // The CDSC on a full surrender at the end of month t.
    [Cell("surr_charge_pp")]
    public double SurrChargePp(long month)
    {
        return SurrChargeRate(month) * SurrChargeablePp(month);
    }

    // Surrender proceeds: AV(t) less the CDSC.
    [Cell("surr_benefit_pp")]
    public double SurrBenefitPp(long month)
    {
        return AvPp(month) - SurrChargePp(month);
    }

    // phi_G: the annual GLWB rider charge rate in force in month t.
    [Cell("phi_glwb")]
    public double PhiGlwb(long month)
    {
        long steps = default;
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (IsFeeResetNone())
        {
            return Assumptions.PhiGlwbCurr;
        }
        else if (IsFeeResetQuinquennial())
        {
            steps = PeriodIndex(Duration(month), Assumptions.FeeResetYears);
            return Math.Min(Assumptions.PhiGlwbMax, Assumptions.PhiGlwbCurr + Assumptions.FeeIncreaseMax * (double)steps);
        }
        else if (IsFeeResetVix())
        {
            return PhiGlwbVix(ContractQuarter(month));
        }
        else
        {
            throw new ArgumentException("invalid fee_reset_rule");
        }
    }

    // The VIX-formula GLWB charge rate in contract quarter k [S4][S6].
    [Cell("phi_glwb_vix")]
    public double PhiGlwbVix([FiniteKey("omega_age", 1, 4, clock: nameof(ContractQuarter))] long k)
    {
        double prior = default;
        if (k <= 1)
        {
            return Assumptions.PhiGlwbCurr;
        }
        if (k == PeriodIndex(Math.Max(DurationMthInit(), 0), 3) + 1)
        {
            prior = PhiGlwbInit();
        }
        else
        {
            prior = PhiGlwbVix(k - 1);
        }
        double avg = VixSq(k);
        if (Assumptions.VixDivisor == 0.0)
        {
            throw new DivideByZeroException("float division by zero");
        }
        double raw = Assumptions.PhiGlwbCurr + Assumptions.VixFeeCoef * (avg / Assumptions.VixDivisor - Assumptions.VixOffset);
        double lo = Math.Max(Assumptions.VixCorridorLo, prior - Assumptions.VixBand);
        double hi = Math.Min(Assumptions.VixCorridorHi, prior + Assumptions.VixBand);
        return Math.Min(hi, Math.Max(lo, raw));
    }

    // phi_D: the annual GMDB rider charge rate in force in month t.
    [Cell("phi_gmdb")]
    public double PhiGmdb(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return IsGmdbBasic() ? 0.0 : Assumptions.PhiGmdbCurr;
    }

    // rho at election: 6.00% at age 69 or younger, 5.00% from 70 [S3].
    [Cell("rollup_pct")]
    public double RollupPct()
    {
        if (AgeAtEntry() >= Assumptions.RollupAgeSplit)
        {
            return Assumptions.RollupPctOld;
        }
        return Assumptions.RollupPctYoung;
    }

    // rho(t): the GMDB roll-up percentage credited at the anniversary ending month t.
    [Cell("rollup_rate")]
    public double RollupRate(long month)
    {
        double raw = default;
        double rounded = default;
        double spread = default;
        double step = default;
        double v = default;
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (IsRollupFixed())
        {
            return RollupPct();
        }
        else if (IsRollupCmtLinked())
        {
            spread = HasWdBy(month) ? Assumptions.CmtSpread : Assumptions.CmtSpreadPredraw;
            raw = Cmt10(month) + spread;
            step = Assumptions.CmtRoundStep;
            if (step == 0.0)
            {
                throw new DivideByZeroException("float division by zero");
            }
            v = raw / step + 0.5;
            if (v != v)
            {
                throw new ArgumentException("cannot convert float NaN to integer");
            }
            if (v - v != 0.0)
            {
                throw new OverflowException("cannot convert float infinity to integer");
            }
            rounded = Math.Floor(v / 1.0) * step;
            return Math.Max(Assumptions.CmtFloor, Math.Min(Assumptions.CmtCap, rounded));
        }
        else
        {
            throw new ArgumentException("invalid rollup_rule");
        }
    }

    // Fee_G = (phi_G/4) x GWB at a Contract Quarterly Anniversary [S1][S3].
    [Cell("fee_glwb_pp_due")]
    public double FeeGlwbPpDue(long month)
    {
        if (!IsActive(month) || DepletedOpen(month) || !IsQuarterlyAnniv(month))
        {
            return 0.0;
        }
        return PhiGlwb(month) / 4.0 * GwbPpAt(month, Assumptions.BefAnniv);
    }

    // Fee_D = (phi_D/4) x RB at a Contract Quarterly Anniversary [S2][S3].
    [Cell("fee_gmdb_pp_due")]
    public double FeeGmdbPpDue(long month)
    {
        if (!IsActive(month) || DepletedOpen(month) || !IsQuarterlyAnniv(month))
        {
            return 0.0;
        }
        return PhiGmdb(month) / 4.0 * RbPpAt(month, Assumptions.BefAnniv);
    }

    // f_c: the $35 annual contract fee, waived at a contract value of $50,000 or more.
    [Cell("maint_fee_pp_due")]
    public double MaintFeePpDue(long month)
    {
        if (!IsActive(month) || DepletedOpen(month) || !IsAnniv(month))
        {
            return 0.0;
        }
        double after_riders = AvPpAt(month, Assumptions.BefFee) - FeeGlwbPpDue(month) - FeeGmdbPpDue(month);
        return after_riders >= Assumptions.MaintFeeWaiverAv ? 0.0 : Assumptions.MaintFee;
    }

    // The total unit cancellation due at EOM before capping at the contract value.
    [Cell("charge_pp_due")]
    public double ChargePpDue(long month)
    {
        return FeeGlwbPpDue(month) + FeeGmdbPpDue(month) + MaintFeePpDue(month);
    }

    // The fraction of the charges due that the contract value can actually pay **[std]**.
    [Cell("charge_scale")]
    public double ChargeScale(long month)
    {
        double due = ChargePpDue(month);
        if (due <= 0.0)
        {
            return 0.0;
        }
        return Math.Min(1.0, AvPpAt(month, Assumptions.BefFee) / due);
    }

    // The GLWB rider fee actually collected in month t.
    [Cell("fee_glwb_pp")]
    public double FeeGlwbPp(long month)
    {
        return FeeGlwbPpDue(month) * ChargeScale(month);
    }

    // The GMDB rider fee actually collected in month t.
    [Cell("fee_gmdb_pp")]
    public double FeeGmdbPp(long month)
    {
        return FeeGmdbPpDue(month) * ChargeScale(month);
    }

    // The annual contract fee actually collected in month t.
    [Cell("maint_fee_pp")]
    public double MaintFeePp(long month)
    {
        return MaintFeePpDue(month) * ChargeScale(month);
    }

    // The total unit cancellation at EOM of month t: the two rider fees and f_c.
    [Cell("charge_pp")]
    public double ChargePp(long month)
    {
        return ChargePpDue(month) * ChargeScale(month);
    }

    // GWB at month t read at BEF_PREM, BEF_WD or BEF_ANNIV [S1].
    [Cell("gwb_pp_at")]
    public double GwbPpAt(long month, long timing)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double g = month > TEntry() ? GwbPp(month - 1) : GwbPpInit();
        if (DepletedOpen(month))
        {
            return g;
        }
        if (timing == Assumptions.BefPrem)
        {
            return g;
        }
        g = Math.Min(Assumptions.GwbCap, g + PremToAvPp(month));
        if (timing == Assumptions.BefWd)
        {
            return g;
        }
        if (WdPp(month) > 0.0)
        {
            if (SumWdPp(month) <= WdLimitPp(month))
            {
                g = Math.Max(g - WdPp(month), 0.0);
            }
            else
            {
                g = Math.Max((g - WdNonexcessPp(month)) * ExcessFactor(month), 0.0);
            }
        }
        if (timing == Assumptions.BefAnniv)
        {
            return g;
        }
        throw new ArgumentException("invalid timing");
    }

    // The Bonus Base carried into the anniversary events of month t [S1].
    [Cell("bb_pp_bef_anniv")]
    public double BbPpBefAnniv(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double prev = month > TEntry() ? BbPp(month - 1) : BbPpInit();
        if (DepletedOpen(month))
        {
            return prev;
        }
        double b = Math.Min(Assumptions.GwbCap, prev + PremToAvPp(month));
        if (WdPp(month) > 0.0 && SumWdPp(month) > WdLimitPp(month))
        {
            b = Math.Min(GwbPpAt(month, Assumptions.BefAnniv), b);
        }
        return b;
    }

    // The GLWB bonus credited at the Contract Anniversary ending month t.
    [Cell("bonus_pp")]
    public double BonusPp(long month)
    {
        double prev_end = default;
        if (!IsAnniv(month) || DepletedOpen(month))
        {
            return 0.0;
        }
        if (month > TEntry())
        {
            prev_end = BonusEnd(month - 1);
        }
        else
        {
            prev_end = (double)(IsInforce() ? BonusEndInit() : Assumptions.BonusPeriodYears);
        }
        if (PolicyYear(month) > prev_end || IsWdYear(month))
        {
            return 0.0;
        }
        return Assumptions.BonusPct * BbPpBefAnniv(month);
    }

    // GWB after anniversary sub-step 3, the GLWB bonus.
    [Cell("gwb_pp_aft_bonus")]
    public double GwbPpAftBonus(long month)
    {
        return GwbPpAt(month, Assumptions.BefAnniv) + BonusPp(month);
    }

    // The contract value the step-up test is made against [S1][S3].
    [Cell("stepup_base_pp")]
    public double StepupBasePp(long month)
    {
        double best = default;
        long u = default;
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (IsStepupAnnual())
        {
            return AvPp(month);
        }
        else if (IsStepupHighestQuarterly())
        {
            best = AvPp(month);
            for (long j = 1, _end1 = 4; j < _end1; j += 1)
            {
                u = month - 3 * j;
                if (u >= TEntry())
                {
                    best = Math.Max(best, AvPp(u));
                }
            }
            if (DurationMthInit() > 0 && YearOpenMth(month) < TEntry())
            {
                best = Math.Max(best, StepupBasePpYtdInit());
            }
            return best;
        }
        else
        {
            throw new ArgumentException("invalid stepup_basis");
        }
    }

    // True when the anniversary step-up fires: the contract value exceeds the GWB [S1].
    [Cell("is_stepup")]
    public bool IsStepup(long month)
    {
        return IsAnniv(month) && StepupBasePp(month) > GwbPpAftBonus(month);
    }

    // GWB after anniversary sub-step 4, the step-up.
    [Cell("gwb_pp_aft_stepup")]
    public double GwbPpAftStepup(long month)
    {
        if (!IsAnniv(month))
        {
            return GwbPpAftBonus(month);
        }
        double g = GwbPpAftBonus(month);
        double cv = StepupBasePp(month);
        return Math.Max(g, cv);
    }

    // The contract year of the GWB Adjustment Date [S1].
    [Cell("gwb_adj_year")]
    public long GwbAdjYear()
    {
        return Math.Max(Assumptions.GwbAdjMinYear, Assumptions.GwbAdjAge - AgeAtEntry());
    }

    // True at the Contract Anniversary that is the GWB Adjustment Date.
    [Cell("is_gwb_adj_date")]
    public bool IsGwbAdjDate(long month)
    {
        return IsAnniv(month) && PolicyYear(month) == GwbAdjYear();
    }

    // ADJ carried into the anniversary events of month t [S1][S3].
    [Cell("adj_pp_bef_anniv")]
    public double AdjPpBefAnniv(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (HasWdBy(month))
        {
            return 0.0;
        }
        double rate = DurationMth(month) < 12 ? Assumptions.GwbAdjPct : 1.0;
        double prev = month > TEntry() ? AdjPp(month - 1) : AdjPpInit();
        return prev + rate * PremToAvPp(month);
    }

    // ADJ(t): the GWB Adjustment amount at the end of month t; 0 once it terminates.
    [Cell("adj_pp")]
    public double AdjPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (IsGwbAdjDate(month) || PolicyYear(month) > GwbAdjYear())
        {
            return 0.0;
        }
        double prev = month > TEntry() ? AdjPp(month - 1) : AdjPpInit();
        if (HasWdBy(month))
        {
            return 0.0;
        }
        double rate = DurationMth(month) < 12 ? Assumptions.GwbAdjPct : 1.0;
        return prev + rate * PremToAvPp(month);
    }

    // GWB(t): the Guaranteed Withdrawal Balance at the end of month t [S1].
    [Cell("gwb_pp")]
    public double GwbPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double prev = month > TEntry() ? GwbPp(month - 1) : GwbPpInit();
        if (DepletedOpen(month))
        {
            return ForlifeFlag() ? prev : Math.Max(0.0, prev - GlwbPaymentPp(month));
        }
        double g = GwbPpAftStepup(month);
        if (IsGwbAdjDate(month) && !HasWdBy(month))
        {
            g = Math.Max(g, AdjPpBefAnniv(month));
        }
        return Math.Min(Assumptions.GwbCap, g);
    }

    // BB(t): the Bonus Base at the end of month t [S1].
    [Cell("bb_pp")]
    public double BbPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double prev = month > TEntry() ? BbPp(month - 1) : BbPpInit();
        if (DepletedOpen(month))
        {
            return prev;
        }
        double b = BbPpBefAnniv(month);
        if (IsStepup(month))
        {
            b = Math.Max(GwbPpAftStepup(month), b);
        }
        return Math.Min(Assumptions.GwbCap, b);
    }

    // The contract year in which the Bonus Period ends [S1].
    [Cell("bonus_end")]
    public double BonusEnd(long month)
    {
        double prev = default;
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (month > TEntry())
        {
            prev = BonusEnd(month - 1);
        }
        else
        {
            prev = (double)(IsInforce() ? BonusEndInit() : Assumptions.BonusPeriodYears);
        }
        if (IsStepup(month) && AgeAtAnniv(month) <= Assumptions.BonusRestartAge && GwbPpAftStepup(month) > BbPpBefAnniv(month))
        {
            return (double)(PolicyYear(month) + Assumptions.BonusPeriodYears);
        }
        return prev;
    }

    // The GAWA% locked at the first withdrawal; 0 until then [S1].
    [Cell("gawa_pct_fixed")]
    public double GawaPctFixed(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double prev = month > TEntry() ? GawaPctFixed(month - 1) : GawaPctInit();
        if (prev > 0.0)
        {
            return prev;
        }
        if (IsFirstWd(month) || DepletedFlag(month))
        {
            return GawaPctAtAge(Age(month));
        }
        return 0.0;
    }

    // GAWA at month t read at BEF_PREM, BEF_WD or BEF_ANNIV [S1].
    [Cell("gawa_pp_at")]
    public double GawaPpAt(long month, long timing)
    {
        double cap = default;
        double pct = default;
        double scaled = default;
        if (!IsActive(month))
        {
            return 0.0;
        }
        double g = month > TEntry() ? GawaPp(month - 1) : GawaPpInit();
        if (DepletedOpen(month))
        {
            return g;
        }
        if (timing == Assumptions.BefPrem)
        {
            return g;
        }
        bool had_wd = month > TEntry() ? HasWdBy(month - 1) : HasWdInit();
        if (had_wd && PremToAvPp(month) > 0.0)
        {
            pct = month > TEntry() ? GawaPctFixed(month - 1) : GawaPctInit();
            g = g + pct * PremToAvPp(month);
        }
        if (timing == Assumptions.BefWd)
        {
            return g;
        }
        if (IsFirstWd(month))
        {
            g = GawaPctAtAge(Age(month)) * GwbPpAt(month, Assumptions.BefWd);
        }
        if (WdPp(month) > 0.0 && SumWdPp(month) > WdLimitPp(month))
        {
            scaled = g * ExcessFactor(month);
            cap = GwbPpAt(month, Assumptions.BefAnniv);
            g = Math.Min(scaled, cap);
        }
        if (timing == Assumptions.BefAnniv)
        {
            return g;
        }
        throw new ArgumentException("invalid timing");
    }

    // GAWA(t): the Guaranteed Annual Withdrawal Amount at the end of month t [S1].
    [Cell("gawa_pp")]
    public double GawaPp(long month)
    {
        double pct = default;
        if (!IsActive(month))
        {
            return 0.0;
        }
        double prev = month > TEntry() ? GawaPp(month - 1) : GawaPpInit();
        if (DepletedOpen(month))
        {
            return prev;
        }
        double g = GawaPpAt(month, Assumptions.BefAnniv);
        if (IsAnniv(month))
        {
            pct = GawaPctFixed(month);
            if (HasWdBy(month) && pct > 0.0)
            {
                if (BonusPp(month) > 0.0)
                {
                    g = Math.Max(pct * GwbPpAftBonus(month), g);
                }
                if (IsStepup(month))
                {
                    g = Math.Max(pct * GwbPpAftStepup(month), g);
                }
            }
            if (!ForlifeFlag() && GwbPp(month) < g)
            {
                g = GwbPp(month);
            }
        }
        if (g <= 0.0 && DepletedFlag(month) && GawaPctFixed(month) > 0.0)
        {
            g = GawaPctFixed(month) * GwbPp(month);
        }
        return g;
    }

    // NP(t): cumulative Net Premiums, a floor under the death benefit [S1].
    [Cell("np_pp")]
    public double NpPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double prev = month > TEntry() ? NpPp(month - 1) : NpPpInit();
        if (DepletedOpen(month))
        {
            return prev;
        }
        return prev + PremToAvPp(month);
    }

    // The premium portion of month t's withdrawal, earnings coming out first **[std]**.
    [Cell("rp_reduction_pp")]
    public double RpReductionPp(long month)
    {
        if (!IsActive(month) || WdPp(month) <= 0.0)
        {
            return 0.0;
        }
        double rp = (month > TEntry() ? RpPp(month - 1) : RpPpInit()) + PremiumPp(month);
        double earnings = Math.Max(0.0, AvPpAt(month, Assumptions.BefWd) - rp);
        return Math.Min(rp, Math.Max(0.0, WdPp(month) - earnings));
    }

    // RP(t): Remaining Premium, the basis the CDSC is charged on [S2].
    [Cell("rp_pp")]
    public double RpPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double prev = month > TEntry() ? RpPp(month - 1) : RpPpInit();
        if (DepletedOpen(month))
        {
            return prev;
        }
        return Math.Max(0.0, prev + PremiumPp(month) - RpReductionPp(month));
    }

    // RB at the Contract Anniversary preceding month t, the d-f-d allowance base [S1].
    [Cell("rb_prior_anniv_pp")]
    public double RbPriorAnnivPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        long u = YearOpenMth(month);
        if (u >= TEntry())
        {
            return RbPp(u);
        }
        if (DurationMthInit() > 0)
        {
            return RbPpPrevAnnivInit();
        }
        return RbPpAt(TEntry(), Assumptions.BefWd);
    }

    // The contract year's dollar-for-dollar GMDB withdrawal allowance [S1].
    [Cell("gmdb_allow_pp")]
    public double GmdbAllowPp(long month)
    {
        return RollupRate(month) * RbPriorAnnivPp(month);
    }

    // The dollar-for-dollar portion of month t's withdrawal against the allowance [S1].
    [Cell("gmdb_wd_dfd_pp")]
    public double GmdbWdDfdPp(long month)
    {
        double used = default;
        if (!IsActive(month) || WdPp(month) <= 0.0 || !IsGmdbRollup())
        {
            return 0.0;
        }
        if (IsYearStart(month))
        {
            used = 0.0;
        }
        else if (month > TEntry())
        {
            used = GmdbDfdAccPp(month - 1);
        }
        else
        {
            used = GmdbDfdAccPpYtdInit();
        }
        double w = WdPp(month);
        double left = Math.Max(0.0, GmdbAllowPp(month) - used);
        return Math.Min(w, left);
    }

    // The portion of month t's withdrawal above the GMDB d-f-d allowance [S1].
    [Cell("gmdb_wd_excess_pp")]
    public double GmdbWdExcessPp(long month)
    {
        if (!IsActive(month) || !IsGmdbRollup())
        {
            return 0.0;
        }
        return WdPp(month) - GmdbWdDfdPp(month);
    }

    // The proportional factor month t's excess GMDB withdrawal accrues **[std]**.
    [Cell("gmdb_wd_factor")]
    public double GmdbWdFactor(long month)
    {
        if (GmdbWdExcessPp(month) <= 0.0)
        {
            return 1.0;
        }
        double @base = AvPpAt(month, Assumptions.BefWd) - GmdbWdDfdPp(month);
        if (@base <= 0.0)
        {
            return 0.0;
        }
        return Math.Max(0.0, 1.0 - GmdbWdExcessPp(month) / @base);
    }

    // The dollar-for-dollar reduction accrued so far in the contract year [S1].
    [Cell("gmdb_dfd_acc_pp")]
    public double GmdbDfdAccPp(long month)
    {
        double prev = default;
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (IsYearStart(month))
        {
            prev = 0.0;
        }
        else if (month > TEntry())
        {
            prev = GmdbDfdAccPp(month - 1);
        }
        else
        {
            prev = GmdbDfdAccPpYtdInit();
        }
        return prev + GmdbWdDfdPp(month);
    }

    // The proportional factor accrued so far in the contract year **[std]**.
    [Cell("gmdb_factor_acc")]
    public double GmdbFactorAcc(long month)
    {
        double prev = default;
        if (!IsActive(month))
        {
            return 1.0;
        }
        if (IsYearStart(month))
        {
            prev = 1.0;
        }
        else if (month > TEntry())
        {
            prev = GmdbFactorAcc(month - 1);
        }
        else
        {
            prev = GmdbFactorAccYtdInit();
        }
        return prev * GmdbWdFactor(month);
    }

    // RB at month t read at BEF_PREM, BEF_WD or BEF_ANNIV.
    [Cell("rb_pp_at")]
    public double RbPpAt(long month, long timing)
    {
        double @base = default;
        if (!IsActive(month))
        {
            return 0.0;
        }
        double r = month > TEntry() ? RbPp(month - 1) : RbPpInit();
        if (DepletedOpen(month))
        {
            return r;
        }
        if (timing == Assumptions.BefPrem)
        {
            return r;
        }
        r = r + PremToAvPp(month);
        if (timing == Assumptions.BefWd)
        {
            return r;
        }
        if (WdPp(month) > 0.0 && !IsGmdbRollup())
        {
            @base = AvPpAt(month, Assumptions.BefWd);
            r = @base > 0.0 ? r * Math.Max(0.0, 1.0 - WdPp(month) / @base) : 0.0;
        }
        if (timing == Assumptions.BefAnniv)
        {
            return r;
        }
        throw new ArgumentException("invalid timing");
    }

    // RB(t): the GMDB Benefit Base at the end of month t.
    [Cell("rb_pp")]
    public double RbPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double prev = month > TEntry() ? RbPp(month - 1) : RbPpInit();
        if (DepletedOpen(month))
        {
            return prev;
        }
        double r = RbPpAt(month, Assumptions.BefAnniv);
        if (!IsAnniv(month))
        {
            return r;
        }
        if (IsGmdbRollup())
        {
            r = Math.Max(0.0, (r - GmdbDfdAccPp(month)) * GmdbFactorAcc(month));
            if (AgeAtAnniv(month) <= Assumptions.GmdbGrowthCutoffAge)
            {
                r = r * (1.0 + RollupRate(month));
            }
        }
        else if (IsGmdbRatchet())
        {
            if (AgeAtAnniv(month) <= Assumptions.GmdbGrowthCutoffAge)
            {
                r = Math.Max(r, AvPp(month));
            }
        }
        else if (IsGmdbBasic())
        {
        }
        else
        {
            throw new ArgumentException("invalid gmdb_option");
        }
        return r;
    }

    // The guarantee actually floored under the death benefit [S1].
    [Cell("gmdb_guarantee_pp")]
    public double GmdbGuaranteePp(long month)
    {
        if (IsGmdbBasic())
        {
            return RbPp(month);
        }
        double net = NpPp(month);
        double rb = RbPp(month);
        return Math.Max(net, rb);
    }

    // DB(t) = max(AV(t), NP(t), RB(t)): the **gross** death benefit outflow [S1].
    [Cell("db_pp")]
    public double DbPp(long month)
    {
        if (DepletedFlag(month))
        {
            return 0.0;
        }
        double av = AvPp(month);
        double floor = GmdbGuaranteePp(month);
        return Math.Max(av, floor);
    }

    // Whether the For Life Guarantee is in effect from issue [S1].
    [Cell("forlife_flag")]
    public bool ForlifeFlag()
    {
        return AgeAtEntry() >= Assumptions.ForlifeAge;
    }

    // Whether the contract enters month t depleted: the status at the start of the month.
    [Cell("depleted_open")]
    public bool DepletedOpen(long month)
    {
        if (!IsActive(month))
        {
            return false;
        }
        if (month > TEntry())
        {
            return DepletedFlag(month - 1);
        }
        return DurationMthInit() > 0 && AvPpInit() <= Assumptions.AvDepletionThreshold;
    }

    // True once the contract value has reached zero with the GLWB in force [S1].
    [Cell("depleted_flag")]
    public bool DepletedFlag(long month)
    {
        if (!IsActive(month))
        {
            return false;
        }
        if (month > TEntry())
        {
            if (DepletedFlag(month - 1))
            {
                return true;
            }
        }
        else if (DepletedOpen(month))
        {
            return true;
        }
        return AvPp(month) <= Assumptions.AvDepletionThreshold;
    }

    // The insurer-funded GLWB payment in month t once the contract is depleted [S1].
    [Cell("glwb_payment_pp")]
    public double GlwbPaymentPp(long month)
    {
        if (!IsActive(month) || !DepletedOpen(month))
        {
            return 0.0;
        }
        if (!IsYearStart(month))
        {
            return 0.0;
        }
        double amount = month > TEntry() ? GawaPp(month - 1) : GawaPpInit();
        if (ForlifeFlag())
        {
            return amount;
        }
        return Math.Min(amount, month > TEntry() ? GwbPp(month - 1) : GwbPpInit());
    }

    // The table's annual mortality rate at attained age x and the model point's sex.
    [Cell("mort_rate_base_at")]
    public double MortRateBaseAt(long x)
    {
        long top = Data.MortLastAge;
        long b = Math.Min(x, top);
        long s = MortSchedule();
        if (b < Data.MortAgeFirsts[s] || b > Data.MortAgeLasts[s])
        {
            throw new ArgumentException($"PointId {PointId()}: the mortality table gives no rate at attained Age {b}");
        }
        long @base = Data.MortAgeBase;
        if (b < @base || b > Data.ReadLastAge)
        {
            throw new ArgumentException($"PointId {PointId()}: the mortality table is held from Age {@base} to {Data.ReadLastAge}, Data.read_last_age, and no projection reads Age {b}");
        }
        return Data.MortTableArray[(s) * Data.MortTableArray.Stride(0) + b - @base];
    }

    // The annual mortality rate at the attained age and sex, from *mort_table.csv*.
    [Cell("mort_rate")]
    public double MortRate(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return MortRateBaseAt(Age(month));
    }

    // q^d(t): the monthly mortality rate, 1 - (1 - q_x)^(1/12) **[std]**.
    [Cell("mort_rate_mth")]
    public double MortRateMth(long month)
    {
        return 1.0 - Math.Pow(1.0 - MortRate(month), 1.0 / 12.0);
    }

    // q^w_base(y): VM-21 Table 6.3's "under 50% ITM" column **[std]** [R1].
    [Cell("lapse_rate_base")]
    public double LapseRateBase(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        long year = PolicyYear(month);
        if (year <= Assumptions.SurrChargeYears)
        {
            return Assumptions.LapseRateSc;
        }
        else if (year == Assumptions.SurrChargeYears + 1)
        {
            return Assumptions.LapseRateShock;
        }
        return Assumptions.LapseRateUlt;
    }

    // M_G(t) = GWB(t) / AV(t): the living-benefit in-the-moneyness ratio [R1].
    [Cell("moneyness_glwb")]
    public double MoneynessGlwb(long month)
    {
        return AvPp(month) > 0.0 ? GwbPp(month) / AvPp(month) : 0.0;
    }

    // M_D(t) = max(NP(t), RB(t)) / AV(t): the death-benefit moneyness ratio [R1].
    [Cell("moneyness_gmdb")]
    public double MoneynessGmdb(long month)
    {
        return AvPp(month) > 0.0 ? GmdbGuaranteePp(month) / AvPp(month) : 0.0;
    }

    // lambda*(t) = min(lambda(M_G), lambda(M_D)) [R1].
    [Cell("lapse_dyn_mult")]
    public double LapseDynMult(long month)
    {
        if (!IsActive(month))
        {
            return 1.0;
        }
        double m_g = MoneynessGlwb(month);
        double raw_g = 1.0 - Assumptions.LapseItmMultCoef * (m_g - Assumptions.LapseItmThreshold);
        double lam_g = Math.Min(Assumptions.LapseItmUpper, Math.Max(Assumptions.LapseItmLower, raw_g));
        double m_d = MoneynessGmdb(month);
        double raw_d = 1.0 - Assumptions.LapseItmMultCoef * (m_d - Assumptions.LapseItmThreshold);
        double lam_d = Math.Min(Assumptions.LapseItmUpper, Math.Max(Assumptions.LapseItmLower, raw_d));
        return Math.Min(lam_g, lam_d);
    }

    // kappa(t): 0.60 in any contract year with a projected withdrawal, else 1.00 [R1].
    [Cell("lapse_wd_factor")]
    public double LapseWdFactor(long month)
    {
        if (!IsActive(month))
        {
            return 1.0;
        }
        return IsWdYear(AnnivMth(month)) ? Assumptions.LapseWdYearFactor : 1.0;
    }

    // q^w_annual(t) = min[1, base x lambda* x kappa] **[std] composition** [R1].
    [Cell("lapse_rate")]
    public double LapseRate(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (AvPp(month) <= 0.0)
        {
            return 0.0;
        }
        return Math.Min(1.0, LapseRateBase(month) * LapseDynMult(month) * LapseWdFactor(month));
    }

    // q^w(t): the monthly surrender rate, 1 - (1 - q^w_annual)^(1/12) **[std]**.
    [Cell("lapse_rate_mth")]
    public double LapseRateMth(long month)
    {
        return 1.0 - Math.Pow(1.0 - LapseRate(month), 1.0 / 12.0);
    }

    // The in-force count at the **start** of projection month t, after its new business.
    [Cell("pols_if")]
    public double PolsIf(long month)
    {
        return PolsIfAt(month, Assumptions.BefDecr);
    }

    // In-force at month t read at BEF_NB, BEF_DECR, BEF_LAPSE or AFT_DECR.
    [Cell("pols_if_at")]
    public double PolsIfAt(long month, long timing)
    {
        double pols = default;
        if (timing == Assumptions.BefNb)
        {
            if (!IsActive(month))
            {
                return 0.0;
            }
            if (month == TEntry())
            {
                return PolsIfInit();
            }
            return (PolsIfAt(month - 1, Assumptions.BefNb) + PolsNewBiz(month - 1)) * (1.0 - MortRateMth(month - 1)) * (1.0 - LapseRateMth(month - 1));
        }
        else if (timing == Assumptions.BefDecr)
        {
            return PolsIfAt(month, Assumptions.BefNb) + PolsNewBiz(month);
        }
        else if (timing == Assumptions.BefLapse || timing == Assumptions.AftDecr)
        {
            if (!IsActive(month))
            {
                return 0.0;
            }
            pols = PolsIfAt(month, Assumptions.BefDecr) * (1.0 - MortRateMth(month));
            if (timing == Assumptions.BefLapse)
            {
                return pols;
            }
            return pols * (1.0 - LapseRateMth(month));
        }
        throw new ArgumentException("invalid timing");
    }

    // New business in month t: policy_count() in the issue month, else 0.
    [Cell("pols_new_biz")]
    public double PolsNewBiz(long month)
    {
        return DurationMth(month) == 0 ? PolicyCount() : 0.0;
    }

    // Deaths in month t, on the contracts in force at the start of it.
    [Cell("pols_death")]
    public double PolsDeath(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return PolsIf(month) * MortRateMth(month);
    }

    // Full surrenders in month t, on the survivors of mortality; 0.0 outside cover.
    [Cell("pols_lapse")]
    public double PolsLapse(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return PolsIfAt(month, Assumptions.BefLapse) * LapseRateMth(month);
    }

    // Survivors carried out at the end of cover; zero in every other month.
    [Cell("pols_maturity")]
    public double PolsMaturity(long month)
    {
        if (DurationMth(month) != MaturityMth() - 1)
        {
            return 0.0;
        }
        return PolsIfAt(month, Assumptions.AftDecr);
    }

    // The number of contracts leaving in month t by benefit kind.
    [Cell("pols_decr")]
    public double PolsDecr(long month, long kind)
    {
        if (kind == Assumptions.Death)
        {
            return PolsDeath(month);
        }
        else if (kind == Assumptions.Lapse)
        {
            return PolsLapse(month);
        }
        else if (kind == Assumptions.Maturity)
        {
            return PolsMaturity(month);
        }
        else
        {
            throw new ArgumentException("invalid kind");
        }
    }

    // The benefit paid per contract in month t by kind.
    [Cell("claim_pp")]
    public double ClaimPp(long month, long kind)
    {
        if (kind == Assumptions.Death)
        {
            return DbPp(month);
        }
        else if (kind == Assumptions.Lapse)
        {
            return SurrBenefitPp(month);
        }
        else if (kind == Assumptions.Maturity)
        {
            return SurrBenefitPp(month);
        }
        else
        {
            throw new ArgumentException("invalid kind");
        }
    }

    // Premium income in month t, weighted by the contracts in force at the start of it.
    [Cell("premiums")]
    public double Premiums(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return PremiumPp(month) * PolsIf(month);
    }

    // Charge income from the M&E and administrative asset charge, in-force weighted.
    [Cell("asset_charges")]
    public double AssetCharges(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return AssetChargePp(month) * PolsIf(month);
    }

    // Charge income from the GLWB rider fee, in-force weighted; 0.0 outside cover.
    [Cell("fees_glwb")]
    public double FeesGlwb(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return FeeGlwbPp(month) * PolsIf(month);
    }

    // Charge income from the GMDB rider fee, in-force weighted; 0.0 outside cover.
    [Cell("fees_gmdb")]
    public double FeesGmdb(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return FeeGmdbPp(month) * PolsIf(month);
    }

    // Charge income from the annual contract fee, in-force weighted; 0.0 outside cover.
    [Cell("maint_fees")]
    public double MaintFees(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return MaintFeePp(month) * PolsIf(month);
    }

    // Total insurer charge income in month t, excluding the double-counted CDSC.
    [Cell("charge_income")]
    public double ChargeIncome(long month)
    {
        return AssetCharges(month) + FeesGlwb(month) + FeesGmdb(month) + MaintFees(month);
    }

    // Withdrawal proceeds W(t) - c(t), weighted by pols_if(t).
    [Cell("withdrawals")]
    public double Withdrawals(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return WdPaymentPp(month) * PolsIf(month);
    }

    // Insurer-funded post-depletion GLWB payments, weighted by pols_if(t).
    [Cell("glwb_payments")]
    public double GlwbPayments(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return GlwbPaymentPp(month) * PolsIf(month);
    }

    // Benefit outgo in month t, for one kind or, with ALL, all three.
    [Cell("claims")]
    public double Claims(long month, long kind)
    {
        if (kind == Assumptions.All)
        {
            return Claims(month, Assumptions.Death) + Claims(month, Assumptions.Lapse) + Claims(month, Assumptions.Maturity);
        }
        return ClaimPp(month, kind) * PolsDecr(month, kind);
    }

    // Acquisition commission; **0 in the base run [std]**, the notes not modelling it.
    [Cell("commissions")]
    public double Commissions(long month)
    {
        return Assumptions.CommRateAcq * Premiums(month);
    }

    // Premium tax deducted from the purchase payment, 0% **[std]** [S2].
    [Cell("premium_taxes")]
    public double PremiumTaxes(long month)
    {
        return PremiumTaxRate() * Premiums(month);
    }

    // The VM-21 §6.C.2 expense inflation factor for the projection year containing t.
    [Cell("inflation_factor")]
    public double InflationFactor(long month)
    {
        return InflationFactorForYear(PeriodIndex(month, 12));
    }

    [Cell("inflation_factor_for_year")]
    public double InflationFactorForYear(long year)
    {
        double @base = 1.0 + Assumptions.InflationRate;
        long n = Assumptions.ValuationYear - Assumptions.ExpenseBaseYear + year;
        if (@base == 0.0 && n < 0)
        {
            throw new DivideByZeroException("0.0 cannot be raised to a negative power");
        }
        double factor = Math.Pow(@base, (double)n);
        if (factor - factor != 0.0 && @base - @base == 0.0)
        {
            throw new InvalidOperationException("");
        }
        return factor;
    }

    // VM-21 §6.C.2 prescribed maintenance expense [R1].
    private double FeeHelper(double x) { return x > 0.0 ? 0.01375 * x + 0.125 : 0.0; }
    [Cell("expenses")]
    public double Expenses(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double acq = DurationMth(month) == 0 ? Assumptions.ExpenseAcq : 0.0;
        double per_contract = Assumptions.ExpenseMaint / 12.0 * InflationFactor(month);
        double per_av = Assumptions.ExpenseAvRate / 12.0 * AvPp(month);
        return (acq + per_contract + per_av) * PolsIf(month) + (month >= 2 ? FeeHelper(Premiums(month - 2)) : 0.0);
    }

    // The technical notes' cash flow ledger, summed with the notes' own signs.
    [Cell("net_cf")]
    public double NetCf(long month)
    {
        return Premiums(month) + ChargeIncome(month) - Withdrawals(month) - GlwbPayments(month) - Claims(month, Assumptions.All) - Expenses(month) - Commissions(month) - PremiumTaxes(month);
    }

    // max(0, max(NP, RB) - AV): the **net general-account strain** on death [S1].
    [Cell("gmdb_claim_pp")]
    public double GmdbClaimPp(long month)
    {
        if (DepletedFlag(month)) return 0.0;
        return Math.Max(0.0, GmdbGuaranteePp(month) - AvPp(month));
    }

    // The phase at month t, a code: PRE_ISSUE, ACCUM, DEPLETED or EXPIRED.
    [Cell("phase")]
    public long Phase(long month)
    {
        if (!IsActive(month))
        {
            return ((month < TEntry()) ? Assumptions.PreIssue : Assumptions.Expired);
        }
        return (DepletedFlag(month) ? Assumptions.Depleted : Assumptions.Accum);
    }

    // w_i(t): the value weight of subaccount i, the pro-rata deduction key [S2].
    [Cell("sa_weight")]
    public double SaWeight(long month, [FiniteKey("subaccount_id_max", 1, memberCount: nameof(SubaccountCount), memberAt: nameof(SubaccountId))] long i)
    {
        var basis = AvPpAt(month, Assumptions.BefFee);
        return ((basis > 0.0) ? (SaPpAt(month, i, Assumptions.BefFee) / basis) : 0.0);
    }

    // The gross fund return over month t, before any charge.
    [Cell("gross_inv_income_pp")]
    public double GrossInvIncomePp(long month)
    {
        if ((!IsActive(month)) || DepletedOpen(month))
        {
            return 0.0;
        }
        var total = 0.0;
        for (long j = 0; j < SubaccountCount(); ++j)
        {
            var i = SubaccountId(j);
            total = (total + (SaPpAt(month, i, Assumptions.BefInv) * InvReturnMth(month, i)));
        }
        return total;
    }

    // The change in AV over month t from investment, net of both per-unit charges.
    [Cell("inv_income_pp")]
    public double InvIncomePp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return (AvPpAt(month, Assumptions.BefFee) - AvPpAt(month, Assumptions.BefInv));
    }

    // The unclipped VIX-squared fee formula [S4][S6].
    public double FeeRateVixRaw(double phi_0, double vix_sq_avg)
    {
        return (phi_0 + (Assumptions.VixFeeCoef * ((vix_sq_avg / Assumptions.VixDivisor) - Assumptions.VixOffset)));
    }

    // Clip a VIX-formula rate to the movement band and the absolute corridor [S4].
    public double FeeRateVixClip(double prior, double raw)
    {
        var lo = Math.Max(Assumptions.VixCorridorLo, (prior - Assumptions.VixBand));
        var hi = Math.Min(Assumptions.VixCorridorHi, (prior + Assumptions.VixBand));
        return Math.Min(hi, Math.Max(lo, raw));
    }

    // Insurer charge income per contract in month t.
    [Cell("charge_income_pp")]
    public double ChargeIncomePp(long month)
    {
        return (AssetChargePp(month) + ChargePp(month));
    }

    // lambda(M): the VM-21 §7.B.1 Alternative Methodology multiplier [R1].
    public double LapseItmMult(double ratio)
    {
        var raw = (1.0 - (Assumptions.LapseItmMultCoef * (ratio - Assumptions.LapseItmThreshold)));
        return Math.Min(Assumptions.LapseItmUpper, Math.Max(Assumptions.LapseItmLower, raw));
    }

    // The contract value released per contract by a claim of ``kind``.
    [Cell("claim_from_av_pp")]
    public double ClaimFromAvPp(long month, long kind)
    {
        if ((kind == Assumptions.Death) || (kind == Assumptions.Lapse) || (kind == Assumptions.Maturity))
        {
            return AvPp(month);
        }
        throw new ArgumentException("invalid kind");
    }

    // Net premium credited to the block's contract value in month t; 0.0 outside cover.
    [Cell("prem_to_av")]
    public double PremToAv(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return (PremToAvPp(month) * PolsIf(month));
    }

    // The CDSC collected on withdrawals, in-force weighted — a **memo line**.
    [Cell("wd_charges")]
    public double WdCharges(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return (WdChargePp(month) * PolsIf(month));
    }

    // The contract value released by a claim of ``kind``, in-force weighted.
    [Cell("claims_from_av")]
    public double ClaimsFromAv(long month, long kind)
    {
        return (ClaimFromAvPp(month, kind) * PolsDecr(month, kind));
    }

    // Benefit paid less the contract value released, ``claims - claims_from_av``.
    [Cell("claims_over_av")]
    public double ClaimsOverAv(long month, long kind)
    {
        if (kind == Assumptions.All)
        {
            return ((ClaimsOverAv(month, Assumptions.Death) + ClaimsOverAv(month, Assumptions.Lapse)) + ClaimsOverAv(month, Assumptions.Maturity));
        }
        return (Claims(month, kind) - ClaimsFromAv(month, kind));
    }

    // The net general-account strain on death, ``GuaranteeClaim x deaths`` — a memo.
    [Cell("gmdb_claims")]
    public double GmdbClaims(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return (GmdbClaimPp(month) * PolsDeath(month));
    }

    // The general-account view: charge income less guarantee strain and expenses.
    [Cell("net_cf_ga")]
    public double NetCfGa(long month)
    {
        return (((((ChargeIncome(month) - GmdbClaims(month)) - GlwbPayments(month)) - Expenses(month)) - Commissions(month)) - PremiumTaxes(month));
    }

    // The in-force weighted contract value at month t; see :func:`av_pp_at`.
    [Cell("av_at")]
    public double AvAt(long month, long timing)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (timing == Assumptions.Eom)
        {
            return (AvPp(month) * PolsIfAt((month + 1), Assumptions.BefNb));
        }
        return (AvPpAt(month, timing) * PolsIf(month));
    }

    // Investment income credited to the block's contract value in month t.
    [Cell("inv_income")]
    public double InvIncome(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return (InvIncomePp(month) * PolsIf(month));
    }

    // The contract value released by month t's withdrawals, gross of the charge.
    [Cell("wd_from_av")]
    public double WdFromAv(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return (WdPp(month) * PolsIf(month));
    }

    // The contract value cancelled by month t's per-contract and benefit-base charges.
    [Cell("charges_from_av")]
    public double ChargesFromAv(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return (ChargePp(month) * PolsIf(month));
    }

    // The change in the block's contract value over month t.
    [Cell("av_change")]
    public double AvChange(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        var opening = ((month > TEntry()) ? AvAt((month - 1), Assumptions.Eom) : (AvPpInit() * PolsIfInit()));
        return (AvAt(month, Assumptions.Eom) - opening);
    }

    // Contract value roll-forward residual; zero to floating point in every covered month.
    [Cell("check_av_roll_fwd_resid")]
    public double CheckAvRollFwdResid(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        var expected = ((((((PremToAv(month) - WdFromAv(month)) + InvIncome(month)) - ChargesFromAv(month)) - ClaimsFromAv(month, Assumptions.Death)) - ClaimsFromAv(month, Assumptions.Lapse)) - ClaimsFromAv(month, Assumptions.Maturity));
        return (AvChange(month) - expected);
    }

    // True when the contract value roll-forward closes at **every** projected month.
    [Cell("check_av_roll_fwd")]
    public bool CheckAvRollFwd()
    {
        var tol = (Assumptions.CheckTolAv * Math.Max(PolicyCount(), 1.0));
        for (long month = 0; month < ProjLen(); ++month)
        {
            if (!(Math.Abs(CheckAvRollFwdResid(month)) < tol))
            {
                return false;
            }
        }
        return true;
    }

    // In-force roll-forward residual; zero to floating point in every covered month.
    [Cell("check_pols_roll_fwd_resid")]
    public double CheckPolsRollFwdResid(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return ((((PolsIf(month) - PolsIfAt((month + 1), Assumptions.BefNb)) - PolsDeath(month)) - PolsLapse(month)) - PolsMaturity(month));
    }

    // True when the in-force roll-forward closes at **every** projected month.
    [Cell("check_pols_roll_fwd")]
    public bool CheckPolsRollFwd()
    {
        var tol = (Assumptions.CheckTolPols * Math.Max(PolicyCount(), 1.0));
        for (long month = 0; month < ProjLen(); ++month)
        {
            if (!(Math.Abs(CheckPolsRollFwdResid(month)) < tol))
            {
                return false;
            }
        }
        return true;
    }

    // Residual of the investment identity; zero to floating point in every covered month.
    [Cell("check_charge_split_resid")]
    public double CheckChargeSplitResid(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return (((GrossInvIncomePp(month) - FundExpensePp(month)) - AssetChargePp(month)) - InvIncomePp(month));
    }

    // True when the investment identity closes at **every** projected month.
    [Cell("check_charge_split")]
    public bool CheckChargeSplit()
    {
        for (long month = 0; month < ProjLen(); ++month)
        {
            if (!(Math.Abs(CheckChargeSplitResid(month)) < Assumptions.CheckTolCharge))
            {
                return false;
            }
        }
        return true;
    }
}
