// MYGA monthly actuarial model. Cell names are stable fixture identifiers.
using System;
using System.Collections.Generic;
using NativeStudy;

namespace NativeStudy.Models;

public sealed class ProductAssumptions(InputBook book)
{
    public double MgsvStatStep { get; } = book.Assumption<double>("mgsv_stat_step");
    public double MgsvStatSpread { get; } = book.Assumption<double>("mgsv_stat_spread");
    public double MgsvStatFloor { get; } = book.Assumption<double>("mgsv_stat_floor");
    public double MgsvStatCap { get; } = book.Assumption<double>("mgsv_stat_cap");
    public double CheckTolPols { get; } = book.Assumption<double>("check_tol_pols");
    public double CheckTolAv { get; } = book.Assumption<double>("check_tol_av");
    public long AftDecr { get; } = book.Assumption<long>("AFT_DECR");
    public long All { get; } = book.Assumption<long>("ALL");
    public long Annuitization { get; } = book.Assumption<long>("ANNUITIZATION");
    public long BefDecr { get; } = book.Assumption<long>("BEF_DECR");
    public long BefInv { get; } = book.Assumption<long>("BEF_INV");
    public long BefLapse { get; } = book.Assumption<long>("BEF_LAPSE");
    public long BefMort { get; } = book.Assumption<long>("BEF_MORT");
    public long BefNb { get; } = book.Assumption<long>("BEF_NB");
    public long BefWd { get; } = book.Assumption<long>("BEF_WD");
    public long Death { get; } = book.Assumption<long>("DEATH");
    public long Eom { get; } = book.Assumption<long>("EOM");
    public long Initial { get; } = book.Assumption<long>("INITIAL");
    public long Lapse { get; } = book.Assumption<long>("LAPSE");
    public long MarketRate { get; } = book.Assumption<long>("MARKET_RATE");
    public long Maturity { get; } = book.Assumption<long>("MATURITY");
    public long MvaRefYield { get; } = book.Assumption<long>("MVA_REF_YIELD");
    public long None { get; } = book.Assumption<long>("NONE");
    public long Renewal { get; } = book.Assumption<long>("RENEWAL");
    public double AnnuitizationRateWindow { get; } = book.Assumption<double>("annuitization_rate_window");
    public double CommRateAcq { get; } = book.Assumption<double>("comm_rate_acq");
    public double ExpenseAcq { get; } = book.Assumption<double>("expense_acq");
    public double ExpenseMaint { get; } = book.Assumption<double>("expense_maint");
    public double FreeWdUtil { get; } = book.Assumption<double>("free_wd_util");
    public double GmirBandHigh { get; } = book.Assumption<double>("gmir_band_high");
    public double GmirBandLow { get; } = book.Assumption<double>("gmir_band_low");
    public double GmirFactorHigh { get; } = book.Assumption<double>("gmir_factor_high");
    public double GmirFactorLow { get; } = book.Assumption<double>("gmir_factor_low");
    public double GmirFactorMid { get; } = book.Assumption<double>("gmir_factor_mid");
    public double InflationRate { get; } = book.Assumption<double>("inflation_rate");
    public long IssueAgeMax { get; } = book.Assumption<long>("issue_age_max");
    public long IssueAgeMin { get; } = book.Assumption<long>("issue_age_min");
    public double LapseBaseIgp { get; } = book.Assumption<double>("lapse_base_igp");
    public double LapseBasePost1 { get; } = book.Assumption<double>("lapse_base_post1");
    public double LapseBasePost2 { get; } = book.Assumption<double>("lapse_base_post2");
    public double LapseBaseShock { get; } = book.Assumption<double>("lapse_base_shock");
    public double LapseBaseUlt { get; } = book.Assumption<double>("lapse_base_ult");
    public double LapseBuffer { get; } = book.Assumption<double>("lapse_buffer");
    public double LapseExpPost { get; } = book.Assumption<double>("lapse_exp_post");
    public double LapseExpSc { get; } = book.Assumption<double>("lapse_exp_sc");
    public double LapseItmGate { get; } = book.Assumption<double>("lapse_itm_gate");
    public double LapseRateMax { get; } = book.Assumption<double>("lapse_rate_max");
    public double LapseRateMin { get; } = book.Assumption<double>("lapse_rate_min");
    public double LapseSlope { get; } = book.Assumption<double>("lapse_slope");
    public double LoadPremRate { get; } = book.Assumption<double>("load_prem_rate");
    public long MaturityAge { get; } = book.Assumption<long>("maturity_age");
    public double MvaAdminSpread { get; } = book.Assumption<double>("mva_admin_spread");
    public double MvaFactorRateSplit { get; } = book.Assumption<double>("mva_factor_rate_split");
    public double MvaLapseFactor { get; } = book.Assumption<double>("mva_lapse_factor");
    public double NetConsiderationRatio { get; } = book.Assumption<double>("net_consideration_ratio");
    public double RenewalSpread { get; } = book.Assumption<double>("renewal_spread");
}

public sealed class ProductData(InputBook book)
{
    public Table<double> TaxBasisPpInit { get; } = book.Table<double>("tax_basis_pp_init");
    public Table<long> AgeAtEntry { get; } = book.Table<long>("age_at_entry");
    public Table<double> AvPpInit { get; } = book.Table<double>("av_pp_init");
    public Table<double> CreditRateInit { get; } = book.Table<double>("credit_rate_init");
    public Table<double> DeclaredRateInitial { get; } = book.Table<double>("declared_rate_initial");
    public Table<long> DurationMth { get; } = book.Table<long>("duration_mth");
    public Table<double> FreeWdAllowInit { get; } = book.Table<double>("free_wd_allow_init");
    public Table<long> FreeWdMvaExempt { get; } = book.Table<long>("free_wd_mva_exempt");
    public Table<double> FreeWdRate { get; } = book.Table<double>("free_wd_rate");
    public Table<double> FreeWdRemainInit { get; } = book.Table<double>("free_wd_remain_init");
    public Table<double> Gmir { get; } = book.Table<double>("gmir");
    public Table<long> GuarPeriod { get; } = book.Table<long>("guar_period");
    public Table<double> InterestCreditedPpInit { get; } = book.Table<double>("interest_credited_pp_init");
    public Table<double> InterestCreditedPpPrevAnnivInit { get; } = book.Table<double>("interest_credited_pp_prev_anniv_init");
    public Table<long> IsAnnualRedeclare { get; } = book.Table<long>("is_annual_redeclare");
    public Table<long> IsCapAsymScSnfl { get; } = book.Table<long>("is_cap_asym_sc_snfl");
    public Table<long> IsCapGmirFloor { get; } = book.Table<long>("is_cap_gmir_floor");
    public Table<long> IsCapMinScInterest { get; } = book.Table<long>("is_cap_min_sc_interest");
    public Table<long> IsCapNone { get; } = book.Table<long>("is_cap_none");
    public Table<long> IsCapSymSc { get; } = book.Table<long>("is_cap_sym_sc");
    public Table<long> IsDeclaredDifferential { get; } = book.Table<long>("is_declared_differential");
    public Table<long> IsGeometric { get; } = book.Table<long>("is_geometric");
    public Table<long> IsInterestOnly { get; } = book.Table<long>("is_interest_only");
    public Table<long> IsLinearDuration { get; } = book.Table<long>("is_linear_duration");
    public Table<long> IsPctAv { get; } = book.Table<long>("is_pct_av");
    public Table<long> IsRollover { get; } = book.Table<long>("is_rollover");
    public Table<long> IsWdGross { get; } = book.Table<long>("is_wd_gross");
    public Table<long> IsWdNetOfCharges { get; } = book.Table<long>("is_wd_net_of_charges");
    public Table<double> MarketRateArray { get; } = book.Table<double>("market_rate_array");
    public Table<double> MgsvAnnualCharge { get; } = book.Table<double>("mgsv_annual_charge");
    public Table<double> MgsvPpInit { get; } = book.Table<double>("mgsv_pp_init");
    public Table<double> MgsvRate { get; } = book.Table<double>("mgsv_rate");
    public Table<long> MortAgeFirsts { get; } = book.Table<long>("mort_age_firsts");
    public Table<long> MortAgeLasts { get; } = book.Table<long>("mort_age_lasts");
    public Table<long> MortSchedule { get; } = book.Table<long>("mort_schedule");
    public Table<double> MortTableArray { get; } = book.Table<double>("mort_table_array");
    public Table<double> MvaFactorArray { get; } = book.Table<double>("mva_factor_array");
    public long MvaFactorLastYear { get; } = book.Scalar<long>("mva_factor_last_year");
    public Table<double> MvaRefYieldArray { get; } = book.Table<double>("mva_ref_yield_array");
    public Table<double> MvaRefYieldAtIssue { get; } = book.Table<double>("mva_ref_yield_at_issue");
    public Table<double> MvaRefYieldLockedInit { get; } = book.Table<double>("mva_ref_yield_locked_init");
    public Table<long> PointId { get; } = book.Table<long>("point_id");
    public Table<double> PolicyCount { get; } = book.Table<double>("policy_count");
    public Table<double> PremAccumGmirPpInit { get; } = book.Table<double>("prem_accum_gmir_pp_init");
    public Table<double> Premium { get; } = book.Table<double>("premium");
    public Table<double> PremiumTaxRate { get; } = book.Table<double>("premium_tax_rate");
    public Table<long> ScenarioFirstMths { get; } = book.Table<long>("scenario_first_mths");
    public long ScenarioLastMth { get; } = book.Scalar<long>("scenario_last_mth");
    public Table<long> ScenarioNumber { get; } = book.Table<long>("scenario_number");
    public Table<double> SurrChargeAgeCapArray { get; } = book.Table<double>("surr_charge_age_cap_array");
    public long SurrChargeAgeCapFirst { get; } = book.Scalar<long>("surr_charge_age_cap_first");
    public long SurrChargeAgeCapLast { get; } = book.Scalar<long>("surr_charge_age_cap_last");
    public Table<double> SurrChargeArray { get; } = book.Table<double>("surr_charge_array");
    public Table<long> SurrChargeLastYears { get; } = book.Table<long>("surr_charge_last_years");
    public Table<double> WdAmountArray { get; } = book.Table<double>("wd_amount_array");
    public long WdLastMth { get; } = book.Scalar<long>("wd_last_mth");
    public Table<long> WdScheduleNumber { get; } = book.Table<long>("wd_schedule_number");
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

    // The issue age (ANB) of the selected model point.
    [Cell("age_at_entry")]
    public long AgeAtEntry()
    {
        return Data.AgeAtEntry[PolicyRow];
    }

    // P: the single purchase payment per contract.
    [Cell("premium_pp")]
    public double PremiumPp()
    {
        return Data.Premium[PolicyRow];
    }

    // The number of contracts the model point stands for, its policy_count column.
    [Cell("policy_count")]
    public double PolicyCount()
    {
        return Data.PolicyCount[PolicyRow];
    }

    // Contracts in force at the valuation date, before any month-0 event.
    [Cell("pols_if_init")]
    public double PolsIfInit()
    {
        return DurationMthInit() > 0 ? PolicyCount() : 0.0;
    }

    // n: the guarantee period in years; the surrender charge and MVA periods equal it.
    [Cell("guar_period")]
    public long GuarPeriod()
    {
        return Data.GuarPeriod[PolicyRow];
    }

    // The declared credited rate guaranteed for the initial term, 4.45% p.a. [S11].
    [Cell("declared_rate_initial")]
    public double DeclaredRateInitial()
    {
        return Data.DeclaredRateInitial[PolicyRow];
    }

    // The guaranteed minimum interest rate, 0.25% p.a. [S11].
    [Cell("gmir")]
    public double Gmir()
    {
        return Data.Gmir[PolicyRow];
    }

    // i_nf: the contract GMSV accumulation rate, 2.80% p.a. [S11].
    [Cell("mgsv_rate")]
    public double MgsvRate()
    {
        return Data.MgsvRate[PolicyRow];
    }

    // The annual contract charge deducted from the Model #805 floor.
    [Cell("mgsv_annual_charge")]
    public double MgsvAnnualCharge()
    {
        return Data.MgsvAnnualCharge[PolicyRow];
    }

    // Whether the floor deducts each withdrawal gross, mgsv_wd_convention gross.
    [Cell("is_wd_gross")]
    public bool IsWdGross()
    {
        return Data.IsWdGross[PolicyRow] != 0;
    }

    // Whether the floor deducts the cash paid, mgsv_wd_convention net_of_charges.
    [Cell("is_wd_net_of_charges")]
    public bool IsWdNetOfCharges()
    {
        return Data.IsWdNetOfCharges[PolicyRow] != 0;
    }

    // Whether the contract renews under rollover, Camp A.
    [Cell("is_rollover")]
    public bool IsRollover()
    {
        return Data.IsRollover[PolicyRow] != 0;
    }

    // Whether the contract renews under annual_redeclare, Camp B.
    [Cell("is_annual_redeclare")]
    public bool IsAnnualRedeclare()
    {
        return Data.IsAnnualRedeclare[PolicyRow] != 0;
    }

    // Whether the free-withdrawal allowance is pct_av, a percentage of the base.
    [Cell("is_pct_av")]
    public bool IsPctAv()
    {
        return Data.IsPctAv[PolicyRow] != 0;
    }

    // Whether the free-withdrawal allowance is interest_only, last year's interest.
    [Cell("is_interest_only")]
    public bool IsInterestOnly()
    {
        return Data.IsInterestOnly[PolicyRow] != 0;
    }

    // The free-withdrawal percentage under pct_av, 10% [S10].
    [Cell("free_wd_rate")]
    public double FreeWdRate()
    {
        return Data.FreeWdRate[PolicyRow];
    }

    // Whether the free allowance is exempt from the surrender charge **and** the MVA.
    [Cell("free_wd_mva_exempt")]
    public bool FreeWdMvaExempt()
    {
        return Data.FreeWdMvaExempt[PolicyRow] != 0;
    }

    // Whether the MVA is the linear_duration family.
    [Cell("is_linear_duration")]
    public bool IsLinearDuration()
    {
        return Data.IsLinearDuration[PolicyRow] != 0;
    }

    // Whether the MVA is the geometric family.
    [Cell("is_geometric")]
    public bool IsGeometric()
    {
        return Data.IsGeometric[PolicyRow] != 0;
    }

    // Whether the MVA is the declared_differential family.
    [Cell("is_declared_differential")]
    public bool IsDeclaredDifferential()
    {
        return Data.IsDeclaredDifferential[PolicyRow] != 0;
    }

    // Whether the MVA is uncapped, mva_cap_rule none.
    [Cell("is_cap_none")]
    public bool IsCapNone()
    {
        return Data.IsCapNone[PolicyRow] != 0;
    }

    // Whether the MVA cap is sym_sc, the surrender charge both ways.
    [Cell("is_cap_sym_sc")]
    public bool IsCapSymSc()
    {
        return Data.IsCapSymSc[PolicyRow] != 0;
    }

    // Whether the MVA cap is min_sc_interest: the charge or the interest, the lesser.
    [Cell("is_cap_min_sc_interest")]
    public bool IsCapMinScInterest()
    {
        return Data.IsCapMinScInterest[PolicyRow] != 0;
    }

    // Whether the MVA cap is asym_sc_snfl, the charge on the upside alone.
    [Cell("is_cap_asym_sc_snfl")]
    public bool IsCapAsymScSnfl()
    {
        return Data.IsCapAsymScSnfl[PolicyRow] != 0;
    }

    // Whether the MVA cap is gmir_floor, AV + M held at P_accum or above.
    [Cell("is_cap_gmir_floor")]
    public bool IsCapGmirFloor()
    {
        return Data.IsCapGmirFloor[PolicyRow] != 0;
    }

    // i0 at issue: the MVA reference yield locked for the initial period.
    [Cell("mva_ref_yield_at_issue")]
    public double MvaRefYieldAtIssue()
    {
        return Data.MvaRefYieldAtIssue[PolicyRow];
    }

    // Premium tax deducted from the contract, 0% **[std]** [S3][S16].
    [Cell("premium_tax_rate")]
    public double PremiumTaxRate()
    {
        return Data.PremiumTaxRate[PolicyRow];
    }

    // P_accum@GMIR entering month 0, per contract, the prem_accum_gmir_pp_init column.
    [Cell("prem_accum_gmir_pp_init")]
    public double PremAccumGmirPpInit()
    {
        return Data.PremAccumGmirPpInit[PolicyRow];
    }

    // Interest credited from issue to the valuation date, per contract.
    [Cell("interest_credited_pp_init")]
    public double InterestCreditedPpInit()
    {
        return Data.InterestCreditedPpInit[PolicyRow];
    }

    // Interest credited from issue to the anniversary opening the contract year under way.
    [Cell("interest_credited_pp_prev_anniv_init")]
    public double InterestCreditedPpPrevAnnivInit()
    {
        return Data.InterestCreditedPpPrevAnnivInit[PolicyRow];
    }

    // The free-withdrawal allowance of the contract year under way at the valuation date.
    [Cell("free_wd_allow_init")]
    public double FreeWdAllowInit()
    {
        return Data.FreeWdAllowInit[PolicyRow];
    }

    // The unused free-withdrawal allowance carried into month 0, per contract.
    [Cell("free_wd_remain_init")]
    public double FreeWdRemainInit()
    {
        return Data.FreeWdRemainInit[PolicyRow];
    }

    // i_cr in force entering month 0: the declared rate credited in the month before.
    [Cell("credit_rate_init")]
    public double CreditRateInit()
    {
        return Data.CreditRateInit[PolicyRow];
    }

    // i0 in force entering month 0: the MVA reference yield locked for the period in force.
    [Cell("mva_ref_yield_locked_init")]
    public double MvaRefYieldLockedInit()
    {
        return Data.MvaRefYieldLockedInit[PolicyRow];
    }

    // The point's rate scenario, its row of the scenario arrays, from Data.
    [Cell("scenario_number")]
    public long ScenarioNumber()
    {
        return Data.ScenarioNumber[PolicyRow];
    }

    // The point's withdrawal programme, its row of Data.wd_amount_array.
    [Cell("wd_schedule_number")]
    public long WdScheduleNumber()
    {
        return Data.WdScheduleNumber[PolicyRow];
    }

    // The point's sex, its row of Data.mort_table_array.
    [Cell("mort_schedule")]
    public long MortSchedule()
    {
        return Data.MortSchedule[PolicyRow];
    }

    // Contract term in years: issue to the anniversary at maturity_age **[std]**.
    [Cell("policy_term")]
    public long PolicyTerm()
    {
        return Assumptions.MaturityAge - AgeAtEntry();
    }

    // The policy month at which cover ends: 12 * policy_term().
    [Cell("maturity_mth")]
    public long MaturityMth()
    {
        return 12 * PolicyTerm();
    }

    // The number of months from the valuation date to the deemed maturity.
    [Cell("proj_len")]
    public long ProjLen()
    {
        if (AgeAtEntry() < Assumptions.IssueAgeMin)
        {
            throw new ArgumentException($"PointId {PointId()}: issue Age {AgeAtEntry()} is below Assumptions.IssueAgeMin, {Assumptions.IssueAgeMin}");
        }
        if (AgeAtEntry() > Assumptions.IssueAgeMax)
        {
            throw new ArgumentException($"PointId {PointId()}: issue Age {AgeAtEntry()} is above Assumptions.IssueAgeMax, {Assumptions.IssueAgeMax}");
        }
        long n = MaturityMth() - DurationMthInit();
        if (n <= 0)
        {
            throw new ArgumentException($"PointId {PointId()}: DurationMth {DurationMthInit()} is at or past maturity, policy month {MaturityMth()}");
        }
        if (Data.MortAgeLasts[MortSchedule()] < Assumptions.MaturityAge - 1)
        {
            throw new ArgumentException($"PointId {PointId()}: the mortality table gives no rate at attained Age {Assumptions.MaturityAge - 1}, the last before the deemed maturity");
        }
        return n;
    }

    // Completed policy months at the valuation date, the duration_mth column.
    [Cell("duration_mth_init")]
    public long DurationMthInit()
    {
        return Data.DurationMth[PolicyRow];
    }

    // Completed policy months at the start of month t, the **policy** clock.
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

    // Whether month t is inside cover: issued, and not yet at the deemed maturity.
    [Cell("is_active")]
    public bool IsActive(long month)
    {
        return 0 <= DurationMth(month) && DurationMth(month) < MaturityMth();
    }

    // y(t) = duration(t) + 1: the 1-based contract year containing month t.
    [Cell("policy_year")]
    public long PolicyYear(long month)
    {
        return Duration(month) + 1;
    }

    // Completed contract years at the start of month t, duration_mth(t) // 12.
    [Cell("duration")]
    public long Duration(long month)
    {
        return PeriodIndex(DurationMth(month), 12);
    }

    // The attained age (ANB) during month t, age_at_entry() + duration(t).
    [Cell("age")]
    public long Age(long month)
    {
        return AgeAtEntry() + Duration(month);
    }

    // The index of the guarantee period containing month t, on the policy clock.
    [Cell("gp_index")]
    public long GpIndex(long month)
    {
        return PeriodIndex(DurationMth(month), 12 * GuarPeriod()) + 1;
    }

    // The first **policy** month of the guarantee period containing month t.
    [Cell("gp_start_month")]
    public long GpStartMonth(long month)
    {
        return 12 * GuarPeriod() * (GpIndex(month) - 1);
    }

    // True in the 30-day guarantee-period-end window [S1][S2][S5][S6].
    [Cell("in_gp_window")]
    public bool InGpWindow(long month)
    {
        if (!IsActive(month))
        {
            return false;
        }
        long n12 = 12 * GuarPeriod();
        long d = DurationMth(month);
        if (d <= 0 || MonthInPeriod(d, n12) != 0)
        {
            return false;
        }
        if (IsAnnualRedeclare())
        {
            return d == n12;
        }
        return true;
    }

    // The **policy** month at which the credited rate in force at month t was declared.
    [Cell("redeclare_month")]
    public long RedeclareMonth(long month)
    {
        long n12 = 12 * GuarPeriod();
        if (DurationMth(month) < n12)
        {
            return 0;
        }
        if (IsRollover())
        {
            return n12 * (GpIndex(month) - 1);
        }
        return 12 * Duration(month);
    }

    // Step-function lookup of column name in the model point's rate scenario.
    [Cell("scenario_rate")]
    public double ScenarioRate(long month, long name)
    {
        long s = ScenarioNumber();
        if (month < Data.ScenarioFirstMths[s])
        {
            throw new ArgumentException($"PointId {PointId()}: the rate scenario sets no level of the point's scenario at month = {month}");
        }
        long m = Math.Min(month, Data.ScenarioLastMth);
        if (name == Assumptions.MvaRefYield)
        {
            return Data.MvaRefYieldArray[(s) * Data.MvaRefYieldArray.Stride(0) + m];
        }
        else if (name == Assumptions.MarketRate)
        {
            return Data.MarketRateArray[(s) * Data.MarketRateArray.Stride(0) + m];
        }
        throw new ArgumentException("invalid name");
    }

    // MR(t): the market competitor rate driving renewal declarations and dynamic lapse.
    [Cell("market_rate")]
    public double MarketRate(long month)
    {
        return ScenarioRate(month, Assumptions.MarketRate);
    }

    // it: the MVA reference yield at month t, from the scenario table **[std]**.
    [Cell("mva_ref_yield")]
    public double MvaRefYield(long month)
    {
        return ScenarioRate(month, Assumptions.MvaRefYield);
    }

    // i_cr(t): the declared credited rate in force, effective annual.
    [Cell("credit_rate")]
    public double CreditRate(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (DurationMth(month) < 12 * GuarPeriod())
        {
            return DeclaredRateInitial();
        }
        long m = RedeclareMonth(month) - DurationMthInit();
        if (m < TEntry())
        {
            return CreditRateInit();
        }
        double floor_rate = Gmir();
        double renewal = MarketRate(m) - Assumptions.RenewalSpread;
        return Math.Max(floor_rate, renewal);
    }

    // The monthly credited rate, (1 + i_cr(t))^(1/12) - 1.
    [Cell("credit_rate_mth")]
    public double CreditRateMth(long month)
    {
        return Math.Pow(1.0 + CreditRate(month), 1.0 / 12.0) - 1.0;
    }

    // The monthly GMSV accumulation rate, (1 + i_nf)^(1/12) - 1.
    [Cell("mgsv_rate_mth")]
    public double MgsvRateMth()
    {
        return Math.Pow(1.0 + MgsvRate(), 1.0 / 12.0) - 1.0;
    }

    // AV(-1): the account value per contract entering month 0, the av_pp_init column.
    [Cell("av_pp_init")]
    public double AvPpInit()
    {
        return Data.AvPpInit[PolicyRow];
    }

    // Premium credited to the account value per contract, in the issue month.
    [Cell("prem_to_av_pp")]
    public double PremToAvPp(long month)
    {
        if (DurationMth(month) == 0)
        {
            return PremiumPp() * (1.0 - Assumptions.LoadPremRate);
        }
        return 0.0;
    }

    // The gross withdrawal scheduled for month t in *withdrawal_table.csv*, else zero.
    [Cell("wd_scheduled_pp")]
    public double WdScheduledPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        long m = DurationMth(month);
        if (m > Data.WdLastMth)
        {
            return 0.0;
        }
        return Data.WdAmountArray[(WdScheduleNumber()) * Data.WdAmountArray.Stride(0) + m];
    }

    // W(t): the gross amount removed from the account value at BOM of month t.
    [Cell("wd_pp")]
    public double WdPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double util = 0.0;
        if (Assumptions.FreeWdUtil != 0.0 && MonthInPeriod(DurationMth(month), 12) == 0)
        {
            util = Assumptions.FreeWdUtil * FreeWdAllow(PolicyYear(month));
        }
        return WdScheduledPp(month) + util;
    }

    // AV(t): account value per contract at the end of month t (closing balance).
    [Cell("av_pp")]
    public double AvPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double opening = month > TEntry() ? AvPp(month - 1) : AvPpInit();
        return (opening + PremToAvPp(month) - WdPp(month)) * (1.0 + CreditRateMth(month));
    }

    // Account value per contract at month t, read at the point given by timing.
    [Cell("av_pp_at")]
    public double AvPpAt(long month, long timing)
    {
        double opening = default;
        if (timing == Assumptions.BefWd)
        {
            if (!IsActive(month))
            {
                return 0.0;
            }
            opening = month > TEntry() ? AvPp(month - 1) : AvPpInit();
            return opening + PremToAvPp(month);
        }
        else if (timing == Assumptions.BefInv)
        {
            return AvPpAt(month, Assumptions.BefWd) - WdPp(month);
        }
        else if (timing == Assumptions.Eom)
        {
            return AvPp(month);
        }
        else
        {
            throw new ArgumentException("invalid timing");
        }
    }

    // Interest credited to one contract's account value at the end of month t.
    [Cell("inv_income_pp")]
    public double InvIncomePp(long month)
    {
        return AvPpAt(month, Assumptions.BefInv) * CreditRateMth(month);
    }

    // Cumulative interest credited to one contract from issue to the end of month t.
    [Cell("interest_credited_pp")]
    public double InterestCreditedPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double prior = month > TEntry() ? InterestCreditedPp(month - 1) : InterestCreditedPpInit();
        return prior + InvIncomePp(month);
    }

    // Premium less prior withdrawals accumulated at the GMIR, at the end of month t.
    [Cell("prem_accum_gmir_pp")]
    public double PremAccumGmirPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double opening = month > TEntry() ? PremAccumGmirPp(month - 1) : PremAccumGmirPpInit();
        double premium = DurationMth(month) == 0 ? PremiumPp() : 0.0;
        return (opening + premium - WdPp(month)) * Math.Pow(1.0 + Gmir(), 1.0 / 12.0);
    }

    // FWB(y): the free-withdrawal base fixed at the start of contract year y.
    [Cell("free_wd_base")]
    public double FreeWdBase(long y)
    {
        if (y <= 1)
        {
            return PremiumPp();
        }
        return AvPpAt(12 * (y - 1) - DurationMthInit(), Assumptions.BefWd);
    }

    // The free-withdrawal allowance for contract year y, non-cumulative [S4][S16].
    [Cell("free_wd_allow")]
    public double FreeWdAllow(long y)
    {
        double prior = default;
        long start = 12 * (y - 1) - DurationMthInit();
        if (y > 1 && start <= TEntry())
        {
            return FreeWdAllowInit();
        }
        if (IsPctAv())
        {
            return FreeWdRate() * FreeWdBase(y);
        }
        else if (IsInterestOnly())
        {
            if (y <= 1)
            {
                return 0.0;
            }
            prior = start - 13 >= TEntry() ? InterestCreditedPp(start - 13) : InterestCreditedPpPrevAnnivInit();
            return InterestCreditedPp(start - 1) - prior;
        }
        else
        {
            throw new ArgumentException("invalid free_wd_rule");
        }
    }

    // FW(t): the unused free-withdrawal allowance at BOM of month t, before W(t).
    [Cell("free_wd_avail")]
    public double FreeWdAvail(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (MonthInPeriod(DurationMth(month), 12) == 0)
        {
            return FreeWdAllow(PolicyYear(month));
        }
        if (month > TEntry())
        {
            return FreeWdAvail(month - 1) - WdFreePp(month - 1);
        }
        return FreeWdRemainInit();
    }

    // The portion of W(t) covered by the free allowance, hence free of charge and MVA.
    [Cell("wd_free_pp")]
    public double WdFreePp(long month)
    {
        double withdrawal = WdPp(month);
        double allowance = FreeWdAvail(month);
        return Math.Min(withdrawal, allowance);
    }

    // The unused free-withdrawal allowance after month t's withdrawal.
    [Cell("free_wd_remain")]
    public double FreeWdRemain(long month)
    {
        return FreeWdAvail(month) - WdFreePp(month);
    }

    // E(t) for a partial withdrawal: max(0, W(t) - FW(t)) [S8][S9][S10].
    [Cell("wd_excess_pp")]
    public double WdExcessPp(long month)
    {
        if (FreeWdMvaExempt())
        {
            return Math.Max(0.0, WdPp(month) - FreeWdAvail(month));
        }
        return WdPp(month);
    }

    // E(t) for a full surrender at the end of month t: AV(t) - FW(t) [S8][S11].
    [Cell("surr_excess_pp")]
    public double SurrExcessPp(long month)
    {
        if (FreeWdMvaExempt())
        {
            return Math.Max(0.0, AvPp(month) - FreeWdRemain(month));
        }
        return AvPp(month);
    }

    // The surrender charge schedule in force: INITIAL, RENEWAL or NONE.
    [Cell("surr_charge_id")]
    public long SurrChargeId(long month)
    {
        if (GpIndex(month) <= 1)
        {
            return Assumptions.Initial;
        }
        if (IsAnnualRedeclare())
        {
            return Assumptions.None;
        }
        return Assumptions.Renewal;
    }

    // sc_clock: the contract year within the schedule in force, 1..n.
    [Cell("surr_charge_year")]
    public long SurrChargeYear(long month)
    {
        return PolicyYear(month) - GuarPeriod() * (GpIndex(month) - 1);
    }

    // The attained-age cap on the surrender charge in month t [S1] [S2].
    [Cell("surr_charge_age_cap")]
    public double SurrChargeAgeCap(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return SurrChargeAgeCapAt(Age(month));
    }

    // The attained-age cap on the surrender charge at attained age a, from its table.
    [Cell("surr_charge_age_cap_at")]
    public double SurrChargeAgeCapAt(long a)
    {
        long lo = Data.SurrChargeAgeCapFirst;
        long hi = Data.SurrChargeAgeCapLast;
        if (a < lo)
        {
            return 1.0;
        }
        return Data.SurrChargeAgeCapArray[Math.Min(a, hi)];
    }

    // sc(y): the surrender charge rate in force at month t.
    [Cell("surr_charge_rate")]
    public double SurrChargeRate(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        long schedule = SurrChargeId(month);
        if (schedule == Assumptions.None || InGpWindow(month))
        {
            return 0.0;
        }
        long y = SurrChargeYear(month);
        if (y < 1 || y > Data.SurrChargeLastYears[schedule])
        {
            return 0.0;
        }
        double rate = Data.SurrChargeArray[(schedule) * Data.SurrChargeArray.Stride(0) + y];
        double cap = SurrChargeAgeCap(month);
        return Math.Min(rate, cap);
    }

    // T(t): the MVA duration in years at the end of month t [S8].
    [Cell("mva_term")]
    public double MvaTerm(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        long d = DurationMth(month);
        if (IsAnnualRedeclare() && d >= 12 * GuarPeriod())
        {
            return 0.0;
        }
        long months_to_year_end = 12 * PolicyYear(month) - (d + 1);
        return (double)months_to_year_end / 12.0 + (double)MvaTermYears(month);
    }

    // The whole years of T(t): the MVA period's years left after the current one, an int.
    [Cell("mva_term_years")]
    public long MvaTermYears(long month)
    {
        if (!IsActive(month))
        {
            return 0;
        }
        if (IsAnnualRedeclare() && DurationMth(month) >= 12 * GuarPeriod())
        {
            return 0;
        }
        return GuarPeriod() * GpIndex(month) - PolicyYear(month);
    }

    // True when an MVA applies at month t.
    [Cell("mva_in_force")]
    public bool MvaInForce(long month)
    {
        if (!IsActive(month))
        {
            return false;
        }
        return MvaTerm(month) > 0.0 && !InGpWindow(month);
    }

    // i0: the reference yield locked at the start of the current guarantee period.
    [Cell("mva_ref_yield_locked")]
    public double MvaRefYieldLocked(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (GpIndex(month) <= 1)
        {
            return MvaRefYieldAtIssue();
        }
        long m = GpStartMonth(month) - DurationMthInit();
        return m >= TEntry() ? MvaRefYield(m) : MvaRefYieldLockedInit();
    }

    // F_s: the declared-differential adjustment factor by years remaining [S14].
    [Cell("mva_duration_factor")]
    public double MvaDurationFactor(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        long column = CreditRate(month) < Assumptions.MvaFactorRateSplit ? 0 : 1;
        double years = MvaTerm(month);
        long last = Data.MvaFactorLastYear;
        long lower = MvaTermYears(month);
        if (lower >= last)
        {
            return Data.MvaFactorArray[(last) * Data.MvaFactorArray.Stride(0) + column];
        }
        double f0 = Data.MvaFactorArray[(lower) * Data.MvaFactorArray.Stride(0) + column];
        double f1 = Data.MvaFactorArray[(lower + 1) * Data.MvaFactorArray.Stride(0) + column];
        return f0 + (f1 - f0) * (years - (double)lower);
    }

    // mu(t): the market value adjustment rate at month t, signed and dimensionless.
    [Cell("mva_rate")]
    public double MvaRate(long month)
    {
        double current = default;
        double locked = default;
        if (!MvaInForce(month))
        {
            return 0.0;
        }
        if (IsLinearDuration())
        {
            return (MvaRefYieldLocked(month) - MvaRefYield(month)) * MvaTerm(month);
        }
        else if (IsGeometric())
        {
            locked = 1.0 + MvaRefYieldLocked(month);
            current = 1.0 + MvaRefYield(month) + Assumptions.MvaAdminSpread;
            if (current == 0.0)
            {
                throw new DivideByZeroException("float division by zero");
            }
            return Math.Pow(locked / current, MvaTerm(month)) - 1.0;
        }
        else if (IsDeclaredDifferential())
        {
            return (CreditRate(month) - MarketRate(month)) * MvaDurationFactor(month);
        }
        else
        {
            throw new ArgumentException("invalid mva_family");
        }
    }

    // C(t): the surrender charge on a full surrender at the end of month t.
    [Cell("surr_charge_pp")]
    public double SurrChargePp(long month)
    {
        return SurrChargeRate(month) * SurrExcessPp(month);
    }

    // M(t): the capped MVA on a full surrender at the end of month t.
    [Cell("mva_pp")]
    public double MvaPp(long month)
    {
        double limit = default;
        double @base = SurrExcessPp(month);
        double raw = MvaRate(month) * @base;
        if (IsCapNone())
        {
            return raw;
        }
        double charge = SurrChargeRate(month) * @base;
        if (IsCapSymSc())
        {
            return Math.Max(-charge, Math.Min(charge, raw));
        }
        else if (IsCapMinScInterest())
        {
            limit = Math.Min(charge, InterestCreditedPp(month));
            return Math.Max(-limit, Math.Min(limit, raw));
        }
        else if (IsCapAsymScSnfl())
        {
            return Math.Min(charge, raw);
        }
        else if (IsCapGmirFloor())
        {
            return Math.Max(raw, PremAccumGmirPp(month) - AvPp(month));
        }
        else
        {
            throw new ArgumentException("invalid mva_cap_rule");
        }
    }

    // The surrender charge on month t's partial withdrawal.
    [Cell("wd_charge_pp")]
    public double WdChargePp(long month)
    {
        return SurrChargeRate(month) * WdExcessPp(month);
    }

    // The capped MVA on month t's partial withdrawal.
    [Cell("wd_mva_pp")]
    public double WdMvaPp(long month)
    {
        double limit = default;
        double @base = WdExcessPp(month);
        double raw = MvaRate(month) * @base;
        if (IsCapNone())
        {
            return raw;
        }
        double charge = SurrChargeRate(month) * @base;
        if (IsCapSymSc())
        {
            return Math.Max(-charge, Math.Min(charge, raw));
        }
        else if (IsCapMinScInterest())
        {
            limit = Math.Min(charge, InterestCreditedPp(month));
            return Math.Max(-limit, Math.Min(limit, raw));
        }
        else if (IsCapAsymScSnfl())
        {
            return Math.Min(charge, raw);
        }
        else if (IsCapGmirFloor())
        {
            return Math.Max(raw, PremAccumGmirPp(month) - AvPp(month));
        }
        else
        {
            throw new ArgumentException("invalid mva_cap_rule");
        }
    }

    // The cash paid on month t's withdrawal, W(t) + M(t) - C(t).
    [Cell("wd_payment_pp")]
    public double WdPaymentPp(long month)
    {
        return WdPp(month) + WdMvaPp(month) - WdChargePp(month);
    }

    // SV(t): the gross surrender value, AV(t) + M(t) - C(t), before the floor.
    [Cell("surr_value_pp")]
    public double SurrValuePp(long month)
    {
        return AvPp(month) + MvaPp(month) - SurrChargePp(month);
    }

    // SB(t): the surrender benefit actually paid, max(SV(t), MGSV(t)) [S8][S9][S12].
    [Cell("surr_benefit_pp")]
    public double SurrBenefitPp(long month)
    {
        double cash = SurrValuePp(month);
        double guaranteed = MgsvPp(month);
        return Math.Max(cash, guaranteed);
    }

    // MGSV(-1): the Model #805 floor per contract entering month 0.
    [Cell("mgsv_pp_init")]
    public double MgsvPpInit()
    {
        return Data.MgsvPpInit[PolicyRow];
    }

    // The consideration the Model #805 floor opens with, per contract, in the issue month.
    [Cell("prem_to_mgsv_pp")]
    public double PremToMgsvPp(long month)
    {
        if (DurationMth(month) == 0)
        {
            return Assumptions.NetConsiderationRatio * PremiumPp();
        }
        return 0.0;
    }

    // c(t): the monthly slice of the annual contract charge deducted from the floor.
    [Cell("mgsv_charge_pp")]
    public double MgsvChargePp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return MgsvAnnualCharge() / 12.0;
    }

    // d(t): the withdrawal deducted from the Model #805 floor in month t.
    [Cell("mgsv_wd_deduct_pp")]
    public double MgsvWdDeductPp(long month)
    {
        if (IsWdGross())
        {
            return WdPp(month);
        }
        else if (IsWdNetOfCharges())
        {
            return WdPaymentPp(month);
        }
        else
        {
            throw new ArgumentException("invalid mgsv_wd_convention");
        }
    }

    // MGSV(t): the Model #805 minimum guaranteed surrender value at end of month t.
    [Cell("mgsv_pp")]
    public double MgsvPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double opening = month > TEntry() ? MgsvPp(month - 1) : MgsvPpInit();
        return (opening + PremToMgsvPp(month) - MgsvWdDeductPp(month) - MgsvChargePp(month)) * (1.0 + MgsvRateMth());
    }

    // The annual mortality rate at the attained age and sex, from *mort_table.csv*.
    [Cell("mort_rate")]
    public double MortRate(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return MortRateAt(Age(month));
    }

    // The annual mortality rate at attained age a for the point's sex.
    [Cell("mort_rate_at")]
    public double MortRateAt(long a)
    {
        long s = MortSchedule();
        if (a < Data.MortAgeFirsts[s] || a > Data.MortAgeLasts[s])
        {
            throw new ArgumentException($"PointId {PointId()}: the mortality table gives no rate at attained Age {a}");
        }
        return Data.MortTableArray[(s) * Data.MortTableArray.Stride(0) + a];
    }

    // q(t): the monthly mortality rate, 1 - (1 - q_x)^(1/12).
    [Cell("mort_rate_mth")]
    public double MortRateMth(long month)
    {
        return 1.0 - Math.Pow(1.0 - MortRate(month), 1.0 / 12.0);
    }

    // G: the VM-22 GMIR factor stepping the base lapse rate [R2 6.B.5].
    [Cell("gmir_factor")]
    public double GmirFactor()
    {
        double rate = Gmir();
        if (rate <= Assumptions.GmirBandLow)
        {
            return Assumptions.GmirFactorLow;
        }
        else if (rate <= Assumptions.GmirBandHigh)
        {
            return Assumptions.GmirFactorMid;
        }
        else
        {
            return Assumptions.GmirFactorHigh;
        }
    }

    // Base(y): the prescribed base lapse rate for the contract year containing month t.
    [Cell("lapse_rate_base")]
    public double LapseRateBase(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        long year = PolicyYear(month);
        long n = GuarPeriod();
        if (IsRollover())
        {
            if (year > n && MonthInPeriod(year - 1, n) == 0)
            {
                return Assumptions.LapseBaseShock;
            }
            return Assumptions.LapseBaseIgp;
        }
        if (year <= n)
        {
            return Assumptions.LapseBaseIgp;
        }
        else if (year == n + 1)
        {
            return Assumptions.LapseBaseShock;
        }
        else if (year == n + 2)
        {
            return Assumptions.LapseBasePost1;
        }
        else if (year == n + 3)
        {
            return Assumptions.LapseBasePost2;
        }
        else
        {
            return Assumptions.LapseBaseUlt;
        }
    }

    // X: the dynamic-lapse exponent [R2].
    [Cell("lapse_dyn_exponent")]
    public double LapseDynExponent(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (PolicyYear(month) <= GuarPeriod())
        {
            return Assumptions.LapseExpSc;
        }
        return Assumptions.LapseExpPost;
    }

    // Market(t): the credited-minus-competitor response of the VM-22 dynamic lapse form.
    [Cell("lapse_dyn_market")]
    public double LapseDynMarket(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double cr = CreditRate(month);
        double mr = MarketRate(month);
        double power = LapseDynExponent(month);
        if (cr >= mr)
        {
            return -Assumptions.LapseSlope * Math.Pow(cr - mr, power);
        }
        else if (cr >= mr - Assumptions.LapseBuffer)
        {
            return 0.0;
        }
        else
        {
            return Assumptions.LapseSlope * Math.Pow(mr - Assumptions.LapseBuffer - cr, power);
        }
    }

    // Rate(t): the dynamic term gated by the surrender-charge and negative-MVA haircut.
    [Cell("lapse_dyn_rate")]
    public double LapseDynRate(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double benefit = SurrBenefitPp(month);
        double account = AvPp(month);
        if (account == 0.0)
        {
            throw new DivideByZeroException("float division by zero");
        }
        double haircut = 1.0 - benefit / account;
        return LapseDynMarket(month) * Math.Max(0.0, 1.0 - Assumptions.LapseItmGate * haircut);
    }

    // Phi_MVA(t): the factor multiplying the dynamic term while an MVA is in force.
    [Cell("mva_lapse_factor_at")]
    public double MvaLapseFactorAt(long month)
    {
        return MvaInForce(month) ? Assumptions.MvaLapseFactor : 1.0;
    }

    // w_annual(t): clamp(Base(y) G + Rate(t) Phi_MVA(t), 0.005, 0.90) [R2 6.B.5].
    [Cell("lapse_rate")]
    public double LapseRate(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double rate = LapseRateBase(month) * GmirFactor() + LapseDynRate(month) * MvaLapseFactorAt(month);
        return Math.Min(Assumptions.LapseRateMax, Math.Max(Assumptions.LapseRateMin, rate));
    }

    // w(t): the monthly total surrender rate, 1 - (1 - w_annual)^(1/12).
    [Cell("lapse_rate_mth")]
    public double LapseRateMth(long month)
    {
        return 1.0 - Math.Pow(1.0 - LapseRate(month), 1.0 / 12.0);
    }

    // a(t): the monthly annuitization election rate.
    [Cell("annuitization_rate")]
    public double AnnuitizationRate(long month)
    {
        return InGpWindow(month) ? Assumptions.AnnuitizationRateWindow : 0.0;
    }

    // l(t-1): the number in force at the **start** of month t, the weight of row t.
    [Cell("pols_if")]
    public double PolsIf(long month)
    {
        return PolsIfAt(month, Assumptions.BefDecr);
    }

    // Number of contracts issued in month t: policy_count() in the issue month.
    [Cell("pols_new_biz")]
    public double PolsNewBiz(long month)
    {
        return DurationMth(month) == 0 ? PolicyCount() : 0.0;
    }

    // In-force at month t read at the point given by timing.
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
            return (PolsIfAt(month - 1, Assumptions.BefNb) + PolsNewBiz(month - 1)) * (1.0 - AnnuitizationRate(month - 1)) * (1.0 - MortRateMth(month - 1)) * (1.0 - LapseRateMth(month - 1));
        }
        else if (timing == Assumptions.BefDecr)
        {
            return PolsIfAt(month, Assumptions.BefNb) + PolsNewBiz(month);
        }
        else if (timing == Assumptions.BefMort || timing == Assumptions.BefLapse || timing == Assumptions.AftDecr)
        {
            if (!IsActive(month))
            {
                return 0.0;
            }
            pols = PolsIfAt(month, Assumptions.BefDecr);
            pols = pols * (1.0 - AnnuitizationRate(month));
            if (timing == Assumptions.BefMort)
            {
                return pols;
            }
            pols = pols * (1.0 - MortRateMth(month));
            if (timing == Assumptions.BefLapse)
            {
                return pols;
            }
            return pols * (1.0 - LapseRateMth(month));
        }
        throw new ArgumentException("invalid timing");
    }

    // Annuitization elections in month t, taken at BOM before crediting.
    [Cell("pols_annuitization")]
    public double PolsAnnuitization(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return PolsIfAt(month, Assumptions.BefDecr) * AnnuitizationRate(month);
    }

    // Deaths in month t, on the in-force net of annuitization elections.
    [Cell("pols_death")]
    public double PolsDeath(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return PolsIfAt(month, Assumptions.BefMort) * MortRateMth(month);
    }

    // Full surrenders in month t, on the survivors of annuitization and mortality.
    [Cell("pols_lapse")]
    public double PolsLapse(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return PolsIfAt(month, Assumptions.BefLapse) * LapseRateMth(month);
    }

    // Deemed-maturity annuitizations, non-zero only in the last covered month.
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
        else if (kind == Assumptions.Annuitization)
        {
            return PolsAnnuitization(month);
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

    // The amount transferred to the payout model on an annuitization election.
    [Cell("annuitization_pp")]
    public double AnnuitizationPp(long month)
    {
        double account = AvPpAt(month, Assumptions.BefInv);
        if (InGpWindow(month))
        {
            return account;
        }
        double excess = FreeWdMvaExempt() ? Math.Max(0.0, account - FreeWdRemain(month)) : account;
        return account - SurrChargeRate(month) * excess;
    }

    // The benefit paid per contract in month t by kind.
    [Cell("claim_pp")]
    public double ClaimPp(long month, long kind)
    {
        double account = default;
        double benefit = default;
        double guaranteed = default;
        if (kind == Assumptions.Death)
        {
            account = AvPp(month);
            benefit = SurrBenefitPp(month);
            return Math.Max(account, benefit);
        }
        else if (kind == Assumptions.Lapse)
        {
            return SurrBenefitPp(month);
        }
        else if (kind == Assumptions.Annuitization)
        {
            return AnnuitizationPp(month);
        }
        else if (kind == Assumptions.Maturity)
        {
            account = AvPp(month);
            guaranteed = MgsvPp(month);
            return Math.Max(account, guaranteed);
        }
        else
        {
            throw new ArgumentException("invalid kind");
        }
    }

    // Premium income: the single purchase payment, on the contracts issued in month t.
    [Cell("premiums")]
    public double Premiums(long month)
    {
        return PremiumPp() * PolsNewBiz(month);
    }

    // Withdrawal payments in month t: (W(t) + M(t) - C(t)) weighted by l(t-1).
    [Cell("withdrawals")]
    public double Withdrawals(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return WdPaymentPp(month) * PolsIf(month);
    }

    // Benefit outgo in month t, for one kind or, with ALL, all four.
    [Cell("claims")]
    public double Claims(long month, long kind)
    {
        if (kind == Assumptions.All)
        {
            return Claims(month, Assumptions.Death) + Claims(month, Assumptions.Lapse) + Claims(month, Assumptions.Annuitization) + Claims(month, Assumptions.Maturity);
        }
        return ClaimPp(month, kind) * PolsDecr(month, kind);
    }

    // Acquisition commission: 2.00% of premium paid at issue, in the issue month **[std]**.
    [Cell("commissions")]
    public double Commissions(long month)
    {
        return Assumptions.CommRateAcq * Premiums(month);
    }

    // Premium tax on the purchase payment, 0% **[std]** [S3][S16].
    [Cell("premium_taxes")]
    public double PremiumTaxes(long month)
    {
        return PremiumTaxRate() * Premiums(month);
    }

    // The expense inflation factor in month t, (1 + inflation_rate) ** (t // 12).
    [Cell("inflation_factor")]
    public double InflationFactor(long month)
    {
        return InflationFactorForYear(PeriodIndex(month, 12));
    }

    [Cell("inflation_factor_for_year")]
    public double InflationFactorForYear(long year)
    {
        return Math.Pow(1.0 + Assumptions.InflationRate, (double)year);
    }

    // Insurer expenses: acquisition on new business and inflating maintenance **[std]**.
    [Cell("expenses")]
    public double Expenses(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double acquisition = Assumptions.ExpenseAcq * PolsNewBiz(month);
        double maintenance = Assumptions.ExpenseMaint / 12.0 * InflationFactor(month);
        return acquisition + maintenance * PolsIf(month);
    }

    // Net cash flow in month t.
    [Cell("net_cf")]
    public double NetCf(long month)
    {
        return Premiums(month) - Withdrawals(month) - Claims(month, Assumptions.All) - Commissions(month) - Expenses(month) - PremiumTaxes(month);
    }

    // The IRC 72 investment in the contract at the start of month ``t_entry()`` [R6].
    [Cell("tax_basis_pp_init")]
    public double TaxBasisPpInit()
    {
        return ((double)Data.TaxBasisPpInit[PolicyRow]);
    }

    // Months remaining in the current guarantee period at the end of month t.
    [Cell("gp_end")]
    public long GpEnd(long month)
    {
        return (((12 * GuarPeriod()) * GpIndex(month)) - (DurationMth(month) + 1));
    }

    // The Model #805 indexed nonforfeiture rate at a 5-year CMT level [R1 4.B].
    public double MgsvRateStatutory(double cmt5)
    {
        var step = Assumptions.MgsvStatStep;
        if (step == 0.0)
        {
            throw new DivideByZeroException("float division by zero");
        }
        var rounded = (Math.Floor(((cmt5 / step) + 0.5)) * step);
        return Math.Max(Assumptions.MgsvStatFloor, Math.Min(Assumptions.MgsvStatCap, (rounded - Assumptions.MgsvStatSpread)));
    }

    // True when the contract GMSV rate meets the statutory minimum [R1 4.B].
    public bool MgsvRateIsCompliant(double cmt5)
    {
        return (MgsvRate() >= MgsvRateStatutory(cmt5));
    }

    // The whole-year maturity at which the distribution yield is read [S4].
    public long MvaRefTermYears(double tau)
    {
        return Math.Min(GuarPeriod(), ((long)Math.Ceiling(tau)));
    }

    // The income-first taxable portion of month t's withdrawal [R6 72(e)(3)(A)].
    [Cell("taxable_wd_pp")]
    public double TaxableWdPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        var opening_basis = ((month > TEntry()) ? TaxBasisPp((month - 1)) : TaxBasisPpInit());
        var gain = Math.Max(0.0, (AvPpAt(month, Assumptions.BefWd) - opening_basis));
        return Math.Min(WdPp(month), gain);
    }

    // basis(t): the IRC 72 investment in the contract at the end of month t [R6].
    [Cell("tax_basis_pp")]
    public double TaxBasisPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        var opening = ((month > TEntry()) ? TaxBasisPp((month - 1)) : TaxBasisPpInit());
        return (opening - (WdPp(month) - TaxableWdPp(month)));
    }

    // The account value released per contract by a claim of ``kind``.
    [Cell("claim_from_av_pp")]
    public double ClaimFromAvPp(long month, long kind)
    {
        if (kind == Assumptions.Annuitization)
        {
            return AvPpAt(month, Assumptions.BefInv);
        }
        else
        {
            if ((kind == Assumptions.Death) || (kind == Assumptions.Lapse) || (kind == Assumptions.Maturity))
            {
                return AvPp(month);
            }
            else
            {
                throw new ArgumentException("invalid kind");
            }
        }
    }

    // Premium credited to the account value, on the contracts issued in month t.
    [Cell("prem_to_av")]
    public double PremToAv(long month)
    {
        return (PremToAvPp(month) * PolsNewBiz(month));
    }

    // The account value released by a claim of ``kind``, in-force weighted.
    [Cell("claims_from_av")]
    public double ClaimsFromAv(long month, long kind)
    {
        return (ClaimFromAvPp(month, kind) * PolsDecr(month, kind));
    }

    // Benefit paid less the account value released, ``claims - claims_from_av``.
    [Cell("claims_over_av")]
    public double ClaimsOverAv(long month, long kind)
    {
        if (kind == Assumptions.All)
        {
            return (((ClaimsOverAv(month, Assumptions.Death) + ClaimsOverAv(month, Assumptions.Lapse)) + ClaimsOverAv(month, Assumptions.Annuitization)) + ClaimsOverAv(month, Assumptions.Maturity));
        }
        return (Claims(month, kind) - ClaimsFromAv(month, kind));
    }

    // The in-force weighted account value at month t; see :func:`av_pp_at` for ``timing``.
    [Cell("av_at")]
    public double AvAt(long month, long timing)
    {
        if (timing == Assumptions.BefWd)
        {
            return (AvPpAt(month, Assumptions.BefWd) * PolsIf(month));
        }
        else
        {
            if (timing == Assumptions.BefInv)
            {
                return (AvPpAt(month, Assumptions.BefInv) * PolsIfAt(month, Assumptions.BefMort));
            }
            else
            {
                if (timing == Assumptions.Eom)
                {
                    return (AvPp(month) * PolsIfAt((month + 1), Assumptions.BefNb));
                }
                else
                {
                    throw new ArgumentException("invalid timing");
                }
            }
        }
    }

    // Interest credited to the whole block in month t.
    [Cell("inv_income")]
    public double InvIncome(long month)
    {
        return (AvAt(month, Assumptions.BefInv) * CreditRateMth(month));
    }

    // The account value released by month t's withdrawals, gross of charge and MVA.
    [Cell("wd_from_av")]
    public double WdFromAv(long month)
    {
        return (WdPp(month) * PolsIf(month));
    }

    // The change in the block's account value over month t.
    [Cell("av_change")]
    public double AvChange(long month)
    {
        var opening = ((month > TEntry()) ? AvAt((month - 1), Assumptions.Eom) : (AvPpInit() * PolsIfInit()));
        return (AvAt(month, Assumptions.Eom) - opening);
    }

    // Account value roll-forward residual in month t; zero to floating point.
    [Cell("check_av_roll_fwd_resid")]
    public double CheckAvRollFwdResid(long month)
    {
        var expected = ((((((PremToAv(month) - WdFromAv(month)) + InvIncome(month)) - ClaimsFromAv(month, Assumptions.Annuitization)) - ClaimsFromAv(month, Assumptions.Death)) - ClaimsFromAv(month, Assumptions.Lapse)) - ClaimsFromAv(month, Assumptions.Maturity));
        return (AvChange(month) - expected);
    }

    // True when the account value roll-forward closes in every projected month.
    [Cell("check_av_roll_fwd")]
    public bool CheckAvRollFwd()
    {
        var tol = (Assumptions.CheckTolAv * Math.Max(PolicyCount(), 1.0));
        for (long month = 0; month < ProjLen(); ++month)
        {
            if (Math.Abs(CheckAvRollFwdResid(month)) > tol)
            {
                return false;
            }
        }
        return true;
    }

    // In-force roll-forward residual in month t; zero to floating point.
    [Cell("check_pols_roll_fwd_resid")]
    public double CheckPolsRollFwdResid(long month)
    {
        return (((((PolsIf(month) - PolsIfAt((month + 1), Assumptions.BefNb)) - PolsAnnuitization(month)) - PolsDeath(month)) - PolsLapse(month)) - PolsMaturity(month));
    }

    // True when the in-force roll-forward closes in every projected month.
    [Cell("check_pols_roll_fwd")]
    public bool CheckPolsRollFwd()
    {
        var tol = (Assumptions.CheckTolPols * Math.Max(PolicyCount(), 1.0));
        for (long month = 0; month < ProjLen(); ++month)
        {
            if (Math.Abs(CheckPolsRollFwdResid(month)) > tol)
            {
                return false;
            }
        }
        return true;
    }
}
