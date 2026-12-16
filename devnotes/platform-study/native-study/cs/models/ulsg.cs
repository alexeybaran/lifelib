// ULSG monthly actuarial model. Cell names are stable fixture identifiers.
using System;
using System.Collections.Generic;
using NativeStudy;

namespace NativeStudy.Models;

public sealed class ProductAssumptions(InputBook book)
{
    public long Maturity { get; } = book.Assumption<long>("MATURITY");
    public long Eom { get; } = book.Assumption<long>("EOM");
    public long BefCoi { get; } = book.Assumption<long>("BEF_COI");
    public long BefDecr { get; } = book.Assumption<long>("BEF_DECR");
    public long BefFee { get; } = book.Assumption<long>("BEF_FEE");
    public long BefInt { get; } = book.Assumption<long>("BEF_INT");
    public long BefInv { get; } = book.Assumption<long>("BEF_INV");
    public long BefMat { get; } = book.Assumption<long>("BEF_MAT");
    public long BefNb { get; } = book.Assumption<long>("BEF_NB");
    public long BefPrem { get; } = book.Assumption<long>("BEF_PREM");
    public long BefWd { get; } = book.Assumption<long>("BEF_WD");
    public long Ceased { get; } = book.Assumption<long>("CEASED");
    public long Death { get; } = book.Assumption<long>("DEATH");
    public long Grace { get; } = book.Assumption<long>("GRACE");
    public long InForce { get; } = book.Assumption<long>("IN_FORCE");
    public long InForceGuarantee { get; } = book.Assumption<long>("IN_FORCE_GUARANTEE");
    public long Lapse { get; } = book.Assumption<long>("LAPSE");
    public long Lapsed { get; } = book.Assumption<long>("LAPSED");
    public long PreIssue { get; } = book.Assumption<long>("PRE_ISSUE");
    public long Refund { get; } = book.Assumption<long>("REFUND");
    public long Withdrawal { get; } = book.Assumption<long>("WITHDRAWAL");
    public long ChargesCeaseAge { get; } = book.Assumption<long>("charges_cease_age");
    public double CoiCurrFactor { get; } = book.Assumption<double>("coi_curr_factor");
    public double CoiSgFactor { get; } = book.Assumption<double>("coi_sg_factor");
    public double CreditingRateCurr { get; } = book.Assumption<double>("crediting_rate_curr");
    public double ExpenseAcq { get; } = book.Assumption<double>("expense_acq");
    public double ExpenseAcqPremRate { get; } = book.Assumption<double>("expense_acq_prem_rate");
    public double ExpenseClaim { get; } = book.Assumption<double>("expense_claim");
    public double ExpenseMaint { get; } = book.Assumption<double>("expense_maint");
    public double ExpensePolMth { get; } = book.Assumption<double>("expense_pol_mth");
    public double ExpenseUnitMth { get; } = book.Assumption<double>("expense_unit_mth");
    public double ExpenseUnitMthSg { get; } = book.Assumption<double>("expense_unit_mth_sg");
    public long GraceMonths { get; } = book.Assumption<long>("grace_months");
    public double GuarRateAnn { get; } = book.Assumption<double>("guar_rate_ann");
    public double InflationRate { get; } = book.Assumption<double>("inflation_rate");
    public long IssueAgeMin { get; } = book.Assumption<long>("issue_age_min");
    public double LapseDynMultGuarFailed { get; } = book.Assumption<double>("lapse_dyn_mult_guar_failed");
    public double LapseDynMultGuarOnly { get; } = book.Assumption<double>("lapse_dyn_mult_guar_only");
    public double LapseGuarMult { get; } = book.Assumption<double>("lapse_guar_mult");
    public double LapsePatternMultSingle { get; } = book.Assumption<double>("lapse_pattern_mult_single");
    public double LapsePatternMultTenPay { get; } = book.Assumption<double>("lapse_pattern_mult_ten_pay");
    public double LapseRateCap { get; } = book.Assumption<double>("lapse_rate_cap");
    public double LapseRateFloor { get; } = book.Assumption<double>("lapse_rate_floor");
    public long LifetimeGuaranteeAge { get; } = book.Assumption<long>("lifetime_guarantee_age");
    public double LoadPremRateSg { get; } = book.Assumption<double>("load_prem_rate_sg");
    public double LoanCrRateAnn { get; } = book.Assumption<double>("loan_cr_rate_ann");
    public double LoanRateAnn { get; } = book.Assumption<double>("loan_rate_ann");
    public double MortAeFactor { get; } = book.Assumption<double>("mort_ae_factor");
    public long MortImproveEndAge { get; } = book.Assumption<long>("mort_improve_end_age");
    public long MortImproveFullAge { get; } = book.Assumption<long>("mort_improve_full_age");
    public long MortImproveMaxYears { get; } = book.Assumption<long>("mort_improve_max_years");
    public double MortImproveRateInit { get; } = book.Assumption<double>("mort_improve_rate_init");
    public double PremPersistencyAnn { get; } = book.Assumption<double>("prem_persistency_ann");
    public double PremiumTaxRate { get; } = book.Assumption<double>("premium_tax_rate");
    public double RopCapRate { get; } = book.Assumption<double>("rop_cap_rate");
    public double SgRateAnn { get; } = book.Assumption<double>("sg_rate_ann");
    public long TenPayYears { get; } = book.Assumption<long>("ten_pay_years");
    public double WdFee { get; } = book.Assumption<double>("wd_fee");
    public long WdFirstYear { get; } = book.Assumption<long>("wd_first_year");
}

public sealed class ProductData(InputBook book)
{
    public Table<long> AgeAtEntry { get; } = book.Table<long>("age_at_entry");
    public Table<double> AvPpInit { get; } = book.Table<double>("av_pp_init");
    public Table<double> ClassFactor { get; } = book.Table<double>("class_factor");
    public Table<double> CoiRateArray { get; } = book.Table<double>("coi_rate_array");
    public Table<long> CoiRateDp { get; } = book.Table<long>("coi_rate_dp");
    public Table<long> CoiRateFirstAges { get; } = book.Table<long>("coi_rate_first_ages");
    public Table<long> CoiRateLastAges { get; } = book.Table<long>("coi_rate_last_ages");
    public Table<long> CoiSchedule { get; } = book.Table<long>("coi_schedule");
    public long CorridorAgeFirst { get; } = book.Scalar<long>("corridor_age_first");
    public long CorridorAgeLast { get; } = book.Scalar<long>("corridor_age_last");
    public Table<double> CorridorFactorArray { get; } = book.Table<double>("corridor_factor_array");
    public Table<double> CumPremInit { get; } = book.Table<double>("cum_prem_init");
    public Table<long> DurationMth { get; } = book.Table<long>("duration_mth");
    public Table<long> GraceMthInit { get; } = book.Table<long>("grace_mth_init");
    public Table<long> GuaranteeAge { get; } = book.Table<long>("guarantee_age");
    public Table<long> HasPremPersistencyOverride { get; } = book.Table<long>("has_prem_persistency_override");
    public Table<long> HasSurrCharge { get; } = book.Table<long>("has_surr_charge");
    public Table<long> HasSurrChargeSchedule { get; } = book.Table<long>("has_surr_charge_schedule");
    public Table<long> IsLevelPremium { get; } = book.Table<long>("is_level_premium");
    public Table<long> IsSinglePremium { get; } = book.Table<long>("is_single_premium");
    public Table<long> IsTenPayPremium { get; } = book.Table<long>("is_ten_pay_premium");
    public long LapseLastYear { get; } = book.Scalar<long>("lapse_last_year");
    public Table<double> LapseRateArray { get; } = book.Table<double>("lapse_rate_array");
    public Table<double> LoadPremRate { get; } = book.Table<double>("load_prem_rate");
    public Table<double> LoanBalInit { get; } = book.Table<double>("loan_bal_init");
    public long MortAgeFirst { get; } = book.Scalar<long>("mort_age_first");
    public long MortAgeLast { get; } = book.Scalar<long>("mort_age_last");
    public Table<double> MortTableArray { get; } = book.Table<double>("mort_table_array");
    public Table<long> PointId { get; } = book.Table<long>("point_id");
    public Table<double> PolicyCount { get; } = book.Table<double>("policy_count");
    public Table<double> PremPersistencyOverride { get; } = book.Table<double>("prem_persistency_override");
    public Table<long> PremiumFreq { get; } = book.Table<long>("premium_freq");
    public Table<double> PremiumPpAnn { get; } = book.Table<double>("premium_pp_ann");
    public Table<long> RopAnnivFlags { get; } = book.Table<long>("rop_anniv_flags");
    public Table<long> RopElected { get; } = book.Table<long>("rop_elected");
    public long RopLastAnniv { get; } = book.Scalar<long>("rop_last_anniv");
    public Table<double> RopRateArray { get; } = book.Table<double>("rop_rate_array");
    public Table<double> RopRatioArray { get; } = book.Table<double>("rop_ratio_array");
    public Table<double> SgPpInit { get; } = book.Table<double>("sg_pp_init");
    public Table<double> SumAssured { get; } = book.Table<double>("sum_assured");
    public Table<double> SurrChargeRateMax { get; } = book.Table<double>("surr_charge_rate_max");
    public Table<double> SurrChargeRunoffYears { get; } = book.Table<double>("surr_charge_runoff_years");
    public Table<double> WdPp { get; } = book.Table<double>("wd_pp");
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

    // F: the initial face amount of the selected model point [S4][S6].
    [Cell("sum_assured")]
    public double SumAssured()
    {
        return Data.SumAssured[PolicyRow];
    }

    // The elected secondary-guarantee age, any attained age from 90 to 121 [S1][S2][S9].
    [Cell("guarantee_age")]
    public long GuaranteeAge()
    {
        return Data.GuaranteeAge[PolicyRow];
    }

    // Whether the premium pattern is LEVEL: premium_type is "LEVEL".
    [Cell("is_level_premium")]
    public bool IsLevelPremium()
    {
        return Data.IsLevelPremium[PolicyRow] != 0;
    }

    // Whether the premium pattern is SINGLE: premium_type is "SINGLE".
    [Cell("is_single_premium")]
    public bool IsSinglePremium()
    {
        return Data.IsSinglePremium[PolicyRow] != 0;
    }

    // Whether the premium pattern is TEN_PAY: premium_type is "TEN_PAY".
    [Cell("is_ten_pay_premium")]
    public bool IsTenPayPremium()
    {
        return Data.IsTenPayPremium[PolicyRow] != 0;
    }

    // The scheduled annual premium per policy, or the single premium for "SINGLE".
    [Cell("premium_pp_ann")]
    public double PremiumPpAnn()
    {
        return Data.PremiumPpAnn[PolicyRow];
    }

    // pi: the base premium expense charge, 25% of every premium, all years [S3][S7].
    [Cell("load_prem_rate")]
    public double LoadPremRate()
    {
        return Data.LoadPremRate[PolicyRow];
    }

    // av_init: the base account value per policy entering month 0, 0 before issue.
    [Cell("av_pp_init")]
    public double AvPpInit()
    {
        return Data.AvPpInit[PolicyRow];
    }

    // sg_init: the shadow account value per policy entering month 0, 0 before issue.
    [Cell("sg_pp_init")]
    public double SgPpInit()
    {
        return Data.SgPpInit[PolicyRow];
    }

    // loan_init: the policy loan per policy entering month 0, 0 in every shipped point.
    [Cell("loan_bal_init")]
    public double LoanBalInit()
    {
        return Data.LoanBalInit[PolicyRow];
    }

    // cumprem_init: the premiums already paid per policy entering month 0.
    [Cell("cum_prem_init")]
    public double CumPremInit()
    {
        return Data.CumPremInit[PolicyRow];
    }

    // g at the valuation date: the months already spent in grace entering month 0.
    [Cell("grace_mth_init")]
    public long GraceMthInit()
    {
        return Data.GraceMthInit[PolicyRow];
    }

    // The number of policies the model point stands for, its policy_count column.
    [Cell("policy_count")]
    public double PolicyCount()
    {
        return Data.PolicyCount[PolicyRow];
    }

    // l_0 at the valuation date: the policies in force there, before any month-0 event.
    [Cell("pols_if_init")]
    public double PolsIfInit()
    {
        return DurationMthInit() > 0 ? PolicyCount() : 0.0;
    }

    // Completed policy months at the valuation date, the duration_mth column.
    [Cell("duration_mth_init")]
    public long DurationMthInit()
    {
        return Data.DurationMth[PolicyRow];
    }

    // Whether a surrender charge schedule applies to this model point.
    [Cell("has_surr_charge")]
    public bool HasSurrCharge()
    {
        return Data.HasSurrCharge[PolicyRow] != 0;
    }

    // The schedule's charge per $1,000 of initial face, before any of it runs off.
    [Cell("surr_charge_rate_max")]
    public double SurrChargeRateMax()
    {
        double rate = Data.SurrChargeRateMax[PolicyRow];
        if (!(Data.HasSurrChargeSchedule[PolicyRow] != 0))
        {
            throw new KeyNotFoundException($"PointId {PointId()}: surr_charge_table.csv has no schedule for its surr_charge_id");
        }
        return rate;
    }

    // The number of years over which the schedule's charge runs off, linearly.
    [Cell("surr_charge_runoff_years")]
    public double SurrChargeRunoffYears()
    {
        double years = Data.SurrChargeRunoffYears[PolicyRow];
        if (!(Data.HasSurrChargeSchedule[PolicyRow] != 0))
        {
            throw new KeyNotFoundException($"PointId {PointId()}: surr_charge_table.csv has no schedule for its surr_charge_id");
        }
        return years;
    }

    // Whether the return-of-premium endorsement applies [S1].
    [Cell("rop_elected")]
    public bool RopElected()
    {
        return Data.RopElected[PolicyRow] != 0;
    }

    // The model point's premium persistency pin, a number, or NaN where blank.
    [Cell("prem_persistency_override")]
    public double PremPersistencyOverride()
    {
        return Data.PremPersistencyOverride[PolicyRow];
    }

    // Whether the model point pins its premium persistency.
    [Cell("has_prem_persistency_override")]
    public bool HasPremPersistencyOverride()
    {
        return Data.HasPremPersistencyOverride[PolicyRow] != 0;
    }

    // Decimal places the declared COI scales are quoted to per $1,000; -1 = exact.
    [Cell("coi_rate_dp")]
    public long CoiRateDp()
    {
        return Data.CoiRateDp[PolicyRow];
    }

    // Completed policy months at the beginning of month t, the **policy** clock.
    [Cell("duration_mth")]
    public long DurationMth(long month)
    {
        return DurationMthInit() + month;
    }

    // Completed policy years at the beginning of month t, duration_mth(t) // 12.
    [Cell("duration")]
    public long Duration(long month)
    {
        return PeriodIndex(DurationMth(month), 12);
    }

    // y: the policy year containing month t, duration(t) + 1, 1-based.
    [Cell("policy_year")]
    public long PolicyYear(long month)
    {
        return Duration(month) + 1;
    }

    // x_t: the attained age (ANB) in month t, age_at_entry() + duration(t).
    [Cell("age")]
    public long Age(long month)
    {
        return AgeAtEntry() + Duration(month);
    }

    // The policy month at which the projection ends, the first at attained age 121.
    [Cell("charges_cease_mth")]
    public long ChargesCeaseMth()
    {
        return 12 * (Assumptions.ChargesCeaseAge - AgeAtEntry());
    }

    // The number of months from the valuation date to the end of the projection.
    [Cell("proj_len")]
    public long ProjLen()
    {
        if (ChargesCeaseMth() <= 0)
        {
            throw new ArgumentException($"PointId {PointId()}: AgeAtEntry {AgeAtEntry()} is at or past Assumptions.ChargesCeaseAge, {Assumptions.ChargesCeaseAge}: a policy issued there would never be in cover");
        }
        long n = ChargesCeaseMth() - DurationMthInit();
        if (n <= 0)
        {
            throw new ArgumentException($"PointId {PointId()}: DurationMth {DurationMthInit()} is at or past the end of the projection, policy month {ChargesCeaseMth()}, attained Age {Assumptions.ChargesCeaseAge}");
        }
        if (GraceMthInit() >= Assumptions.GraceMonths)
        {
            throw new ArgumentException($"PointId {PointId()}: GraceMthInit {GraceMthInit()} is at or past Assumptions.GraceMonths, {Assumptions.GraceMonths}: the grace expired before the valuation date, so the policy lapsed then, with no value");
        }
        if (AgeAtEntry() < Assumptions.IssueAgeMin)
        {
            throw new ArgumentException($"PointId {PointId()}: issue Age {AgeAtEntry()} is below Assumptions.IssueAgeMin, {Assumptions.IssueAgeMin}");
        }
        return n;
    }

    // The first month the policy is on the books: max(0, -duration_mth_init()).
    [Cell("t_entry")]
    public long TEntry()
    {
        return Math.Max(0, -DurationMthInit());
    }

    // Whether month t is inside cover: issued, and inside the projection.
    [Cell("is_active")]
    public bool IsActive(long month)
    {
        return 0 <= DurationMth(month) && DurationMth(month) < ChargesCeaseMth();
    }

    // F(t): the face amount in month t; zero outside cover.
    [Cell("sum_assured_at")]
    public double SumAssuredAt(long month)
    {
        return IsActive(month) ? SumAssured() : 0.0;
    }

    // U: the face amount in $1,000 units, sum_assured_at(t) / 1000.
    [Cell("units")]
    public double Units(long month)
    {
        return SumAssuredAt(month) / 1000.0;
    }

    // i^c: the current declared annual effective credited rate, 3.50% **[std]**.
    [Cell("crediting_rate_ann")]
    public double CreditingRateAnn(long month)
    {
        return Assumptions.CreditingRateCurr;
    }

    // j_c: the monthly credited rate, (1 + i^c)^(1/12) - 1, floored at j_g.
    [Cell("inv_return_mth")]
    public double InvReturnMth(long month)
    {
        return Math.Max(Math.Pow(1.0 + CreditingRateAnn(month), 1.0 / 12.0) - 1.0, GuarRateMth());
    }

    // j_g: the monthly guaranteed rate, (1 + i_guar)^(1/12) - 1 = 0.0016516.
    [Cell("guar_rate_mth")]
    public double GuarRateMth()
    {
        return Math.Pow(1.0 + Assumptions.GuarRateAnn, 1.0 / 12.0) - 1.0;
    }

    // j^g: the monthly shadow credited rate, (1 + i^g)^(1/12) - 1 = 0.0044717.
    [Cell("sg_rate_mth")]
    public double SgRateMth()
    {
        return MonthlyEffectiveRate(Assumptions.SgRateAnn);
    }

    // The base NAAR factor, 1 + j_g = 1.0016516.
    [Cell("naar_factor")]
    public double NaarFactor()
    {
        return 1.0 + GuarRateMth();
    }

    // The shadow NAAR factor, 1 + j^g = 1.0044717 **[std]**.
    [Cell("sg_naar_factor")]
    public double SgNaarFactor()
    {
        return 1.0 + SgRateMth();
    }

    // The monthly charged loan rate, (1 + r_L)^(1/12) - 1 at r_L = 5.0% [S4].
    [Cell("loan_rate_mth")]
    public double LoanRateMth()
    {
        return Math.Pow(1.0 + Assumptions.LoanRateAnn, 1.0 / 12.0) - 1.0;
    }

    // The monthly rate credited on the loaned account value, 3.0% annual [S4].
    [Cell("loan_cr_rate_mth")]
    public double LoanCrRateMth()
    {
        return Math.Pow(1.0 + Assumptions.LoanCrRateAnn, 1.0 / 12.0) - 1.0;
    }

    // Scheduled premium payments per policy year, from the premium_mode column [S2].
    [Cell("premium_freq")]
    public long PremiumFreq()
    {
        if (Data.PremiumFreq[PolicyRow] == 0)
        {
            throw new ArgumentException("invalid premium mode");
        }
        return Data.PremiumFreq[PolicyRow];
    }

    // Whether a scheduled premium falls due at BOM of month t; False outside cover.
    [Cell("is_premium_mth")]
    public bool IsPremiumMth(long month)
    {
        if (!IsActive(month))
        {
            return false;
        }
        if (IsSinglePremium())
        {
            return DurationMth(month) == 0;
        }
        else if (IsTenPayPremium())
        {
            if (Duration(month) >= Assumptions.TenPayYears)
            {
                return false;
            }
        }
        else if (!IsLevelPremium())
        {
            throw new ArgumentException("invalid premium type");
        }
        return MonthInPeriod(DurationMth(month), PeriodIndex(12, PremiumFreq())) == 0;
    }

    // phi_t: the probability the scheduled premium is actually paid **[std]**.
    [Cell("prem_persistency")]
    public double PremPersistency(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (HasPremPersistencyOverride())
        {
            return PremPersistencyOverride();
        }
        return IsLevelPremium() ? Assumptions.PremPersistencyAnn : 1.0;
    }

    // P_t: the premium received per policy at BOM of month t.
    [Cell("premium_pp")]
    public double PremiumPp(long month)
    {
        if (!IsActive(month) || Age(month) >= Assumptions.ChargesCeaseAge)
        {
            return 0.0;
        }
        if (!IsPremiumMth(month))
        {
            return 0.0;
        }
        if (IsSinglePremium())
        {
            return PremiumPpAnn() * PremPersistency(month);
        }
        return PremiumPpAnn() / (double)PremiumFreq() * PremPersistency(month);
    }

    // The net premium credited to the base account value, (1 - pi) P_t [S3][S7].
    [Cell("prem_to_av_pp")]
    public double PremToAvPp(long month)
    {
        return PremiumPp(month) * (1.0 - LoadPremRate());
    }

    // The net premium credited to the shadow account, (1 - pi^g) P_t **[std]**.
    [Cell("prem_to_sg_pp")]
    public double PremToSgPp(long month)
    {
        return PremiumPp(month) * (1.0 - Assumptions.LoadPremRateSg);
    }

    // Premium income at BOM of month t, weighted by the in force at BOM.
    [Cell("premiums")]
    public double Premiums(long month)
    {
        return PremiumPp(month) * PolsIf(month);
    }

    // CumPrem_t: cumulative premiums paid per policy, after the premium of month t.
    [Cell("cum_prem_pp")]
    public double CumPremPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double prev = month > TEntry() ? CumPremPp(month - 1) : CumPremInit();
        return prev + PremiumPp(month);
    }

    // The planned partial withdrawal per policy, in each month withdrawals are allowed.
    [Cell("wd_pp_mth")]
    public double WdPpMth()
    {
        return Data.WdPp[PolicyRow];
    }

    // W_t: the partial withdrawal per policy at BOM of month t.
    [Cell("wd_pp")]
    public double WdPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (DurationMth(month) < 12 * Assumptions.WdFirstYear)
        {
            return 0.0;
        }
        if (Age(month) >= Assumptions.ChargesCeaseAge)
        {
            return 0.0;
        }
        return WdPpMth();
    }

    // The $25 withdrawal fee, charged only in a month with a withdrawal [S2][S3][S4][S7].
    [Cell("wd_fee_pp")]
    public double WdFeePp(long month)
    {
        return WdPp(month) > 0.0 ? Assumptions.WdFee : 0.0;
    }

    // kappa: the GPT corridor factor at attained age a [R4][REG-R13], the table's reader.
    [Cell("corridor_factor_at")]
    public double CorridorFactorAt(long a)
    {
        long last = Data.CorridorAgeLast;
        a = Math.Min(Math.Max(a, Data.CorridorAgeFirst), last);
        return Data.CorridorFactorArray[a];
    }

    // kappa(x_t): the GPT corridor factor at the attained age in month t [R4][REG-R13].
    [Cell("corridor_factor")]
    public double CorridorFactor(long month)
    {
        return IsActive(month) ? CorridorFactorAt(Age(month)) : 0.0;
    }

    // DB_t: the death benefit per policy, max(F, kappa(x_t) max(AV'_t, 0)) [S2][S4].
    [Cell("db_pp")]
    public double DbPp(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return Math.Max(SumAssuredAt(month), CorridorFactor(month) * Math.Max(AvPpAt(month, Assumptions.BefCoi), 0.0));
    }

    // NAAR_t: max(DB_t / (1 + j_g) - max(AV'_t, 0), 0) [S3].
    [Cell("net_amt_at_risk")]
    public double NetAmtAtRisk(long month)
    {
        return Math.Max(0.0, DbPp(month) / NaarFactor() - Math.Max(AvPpAt(month, Assumptions.BefCoi), 0.0));
    }

    // NAAR_t^g: the shadow NAAR, max(DB_t / (1 + j^g) - max(SG'_t, 0), 0).
    [Cell("sg_net_amt_at_risk")]
    public double SgNetAmtAtRisk(long month)
    {
        return Math.Max(0.0, DbPp(month) / SgNaarFactor() - Math.Max(SgPpAt(month, Assumptions.BefCoi), 0.0));
    }

    // The number of this point's guaranteed COI scale, its row of Data.coi_rate_array.
    [Cell("coi_schedule")]
    public long CoiSchedule()
    {
        return Data.CoiSchedule[PolicyRow];
    }

    // The last attained age of this point's guaranteed COI scale: its extent.
    [Cell("coi_rate_last_age")]
    public long CoiRateLastAge()
    {
        return Data.CoiRateLastAges[CoiSchedule()];
    }

    // The first attained age of this point's guaranteed COI scale.
    [Cell("coi_rate_first_age")]
    public long CoiRateFirstAge()
    {
        return Data.CoiRateFirstAges[CoiSchedule()];
    }

    // The guaranteed maximum **annual** COI rate per $1,000 of NAAR at attained age a.
    [Cell("coi_rate_guar_at")]
    public double CoiRateGuarAt(long a)
    {
        long last = CoiRateLastAge();
        if (a < CoiRateFirstAge())
        {
            throw new ArgumentException($"PointId {PointId()}: coi_rates.csv has no rate for the point's sex and rate_class at attained Age {a}");
        }
        return Data.CoiRateArray[(CoiSchedule()) * Data.CoiRateArray.Stride(0) + Math.Min(a, last)];
    }

    // m_t^max: the guaranteed maximum **monthly** COI rate per $1,000 of NAAR.
    [Cell("coi_rate_guar")]
    public double CoiRateGuar(long month)
    {
        return IsActive(month) ? CoiRateGuarAt(Age(month)) / 12.0 : 0.0;
    }

    // m_t: the current monthly COI rate, 65% of the guaranteed maximum **[std]**.
    [Cell("coi_rate")]
    public double CoiRate(long month)
    {
        double r = Assumptions.CoiCurrFactor * CoiRateGuar(month);
        long dp = CoiRateDp();
        return dp < 0 ? r : Math.Round(r, checked((int)dp));
    }

    // m_t^g: the shadow monthly COI rate, 55% of the guaranteed maximum **[std]**.
    [Cell("sg_coi_rate")]
    public double SgCoiRate(long month)
    {
        double r = Assumptions.CoiSgFactor * CoiRateGuar(month);
        long dp = CoiRateDp();
        return dp < 0 ? r : Math.Round(r, checked((int)dp));
    }

    // COI_t: the base cost of insurance charge, m_t NAAR_t / 1000.
    [Cell("coi_pp")]
    public double CoiPp(long month)
    {
        if (!IsActive(month) || Age(month) >= Assumptions.ChargesCeaseAge)
        {
            return 0.0;
        }
        return CoiRate(month) / 1000.0 * NetAmtAtRisk(month);
    }

    // COI_t^g: the shadow cost of insurance charge, m_t^g NAAR_t^g / 1000 **[std]**.
    [Cell("sg_coi_pp")]
    public double SgCoiPp(long month)
    {
        if (!IsActive(month) || Age(month) >= Assumptions.ChargesCeaseAge)
        {
            return 0.0;
        }
        return SgCoiRate(month) / 1000.0 * SgNetAmtAtRisk(month);
    }

    // Rider charges deducted monthly, 0 in the base model **[std]**.
    [Cell("rider_charge_pp")]
    public double RiderChargePp(long month)
    {
        return 0.0;
    }

    // The non-COI part of the base monthly deduction, e_pol + e_u U + rc [S3][S7].
    [Cell("maint_fee_pp")]
    public double MaintFeePp(long month)
    {
        if (!IsActive(month) || Age(month) >= Assumptions.ChargesCeaseAge)
        {
            return 0.0;
        }
        return Assumptions.ExpensePolMth + Assumptions.ExpenseUnitMth * Units(month) + RiderChargePp(month);
    }

    // The non-COI part of the shadow monthly deduction, e_u^g U **[std]**.
    [Cell("sg_maint_fee_pp")]
    public double SgMaintFeePp(long month)
    {
        if (!IsActive(month) || Age(month) >= Assumptions.ChargesCeaseAge)
        {
            return 0.0;
        }
        return Assumptions.ExpenseUnitMthSg * Units(month);
    }

    // MD_t: the full base monthly deduction scheduled at BOM, maint_fee + COI.
    [Cell("mth_deduction_pp")]
    public double MthDeductionPp(long month)
    {
        return MaintFeePp(month) + CoiPp(month);
    }

    // The part of maint_fee_pp the account value could actually carry.
    [Cell("maint_fee_taken_pp")]
    public double MaintFeeTakenPp(long month)
    {
        return Math.Min(MaintFeePp(month), Math.Max(AvPpAt(month, Assumptions.BefFee), 0.0));
    }

    // The part of coi_pp the account value could actually carry.
    [Cell("coi_taken_pp")]
    public double CoiTakenPp(long month)
    {
        return Math.Min(CoiPp(month), Math.Max(AvPpAt(month, Assumptions.BefCoi), 0.0));
    }

    // The monthly deduction actually taken from the account value in month t.
    [Cell("mth_deduction_taken_pp")]
    public double MthDeductionTakenPp(long month)
    {
        return MaintFeeTakenPp(month) + CoiTakenPp(month);
    }

    // D_t: the monthly deduction forgone because the account value is exhausted.
    [Cell("mth_deduction_forgone_pp")]
    public double MthDeductionForgonePp(long month)
    {
        return MthDeductionPp(month) - MthDeductionTakenPp(month);
    }

    // Base account value per policy at an intra-month point of month t.
    [Cell("av_pp_at")]
    public double AvPpAt(long month, long timing)
    {
        double av = default;
        double loaned = default;
        if (timing == Assumptions.BefPrem)
        {
            if (!(0 <= DurationMth(month) && DurationMth(month) <= ChargesCeaseMth()))
            {
                return 0.0;
            }
            if (month == TEntry())
            {
                return AvPpInit();
            }
            av = AvPpAt(month - 1, Assumptions.BefPrem) + PremToAvPp(month - 1);
            av = av - WdPp(month - 1) - WdFeePp(month - 1);
            av = av - MaintFeePp(month - 1);
            av = Math.Max(0.0, av - CoiPp(month - 1));
            loaned = LoanBalPpAt(month - 1, Assumptions.BefInt);
            return av + ((av - loaned) * InvReturnMth(month - 1) + loaned * LoanCrRateMth());
        }
        else if (timing == Assumptions.BefWd)
        {
            if (!IsActive(month))
            {
                return 0.0;
            }
            return AvPpAt(month, Assumptions.BefPrem) + PremToAvPp(month);
        }
        else if (timing == Assumptions.BefFee)
        {
            return AvPpAt(month, Assumptions.BefWd) - WdPp(month) - WdFeePp(month);
        }
        else if (timing == Assumptions.BefCoi)
        {
            return AvPpAt(month, Assumptions.BefFee) - MaintFeePp(month);
        }
        else if (timing == Assumptions.BefInv)
        {
            return Math.Max(0.0, AvPpAt(month, Assumptions.BefCoi) - CoiPp(month));
        }
        else
        {
            throw new ArgumentException("invalid timing");
        }
    }

    // Interest credited to the base account value at EOM of month t.
    [Cell("inv_income_pp")]
    public double InvIncomePp(long month)
    {
        double loaned = LoanBalPpAt(month, Assumptions.BefInt);
        double unloaned = AvPpAt(month, Assumptions.BefInv) - loaned;
        return unloaned * InvReturnMth(month) + loaned * LoanCrRateMth();
    }

    // AV_t: the base account value per policy at the end of month t.
    [Cell("av_pp")]
    public double AvPp(long month)
    {
        return AvPpAt(month, Assumptions.BefInv) + InvIncomePp(month);
    }

    // Policy loan balance per policy at an intra-month point of month t.
    [Cell("loan_bal_pp_at")]
    public double LoanBalPpAt(long month, long timing)
    {
        if (timing == Assumptions.BefInt)
        {
            if (!IsActive(month))
            {
                return 0.0;
            }
            if (month == TEntry())
            {
                return LoanBalInit();
            }
            return LoanBalPpAt(month - 1, Assumptions.BefInt) * (1.0 + LoanRateMth());
        }
        else
        {
            throw new ArgumentException("invalid timing");
        }
    }

    // L_t: the policy loan balance per policy at the end of month t.
    [Cell("loan_bal_pp")]
    public double LoanBalPp(long month)
    {
        return LoanBalPpAt(month, Assumptions.BefInt) * (1.0 + LoanRateMth());
    }

    // Shadow account value per policy at an intra-month point of month t.
    [Cell("sg_pp_at")]
    public double SgPpAt(long month, long timing)
    {
        double sg = default;
        if (timing == Assumptions.BefPrem)
        {
            if (!IsActive(month))
            {
                return 0.0;
            }
            if (month == TEntry())
            {
                return SgPpInit();
            }
            sg = SgPpAt(month - 1, Assumptions.BefPrem) + PremToSgPp(month - 1);
            sg = sg - WdPp(month - 1);
            sg = sg - SgMaintFeePp(month - 1);
            sg = sg - SgCoiPp(month - 1);
            return sg + sg * SgRateMth();
        }
        else if (timing == Assumptions.BefWd)
        {
            if (!IsActive(month))
            {
                return 0.0;
            }
            return SgPpAt(month, Assumptions.BefPrem) + PremToSgPp(month);
        }
        else if (timing == Assumptions.BefFee)
        {
            return SgPpAt(month, Assumptions.BefWd) - WdPp(month);
        }
        else if (timing == Assumptions.BefCoi)
        {
            return SgPpAt(month, Assumptions.BefFee) - SgMaintFeePp(month);
        }
        else if (timing == Assumptions.BefInv)
        {
            return SgPpAt(month, Assumptions.BefCoi) - SgCoiPp(month);
        }
        else
        {
            throw new ArgumentException("invalid timing");
        }
    }

    // Interest credited to the shadow account at EOM, SG''_t x j^g **[std]**.
    [Cell("sg_inv_income_pp")]
    public double SgInvIncomePp(long month)
    {
        return SgPpAt(month, Assumptions.BefInv) * SgRateMth();
    }

    // SG_t: the shadow account value per policy at the end of month t.
    [Cell("sg_pp")]
    public double SgPp(long month)
    {
        return SgPpAt(month, Assumptions.BefInv) + SgInvIncomePp(month);
    }

    // SG_t - L_t: the shadow account net of indebtedness, the in-force test quantity.
    [Cell("sg_net_pp")]
    public double SgNetPp(long month)
    {
        return SgPp(month) - LoanBalPp(month);
    }

    // The step-9 in-force test: SG_t - L_t > 0 [S4][S2][S9].
    [Cell("is_guar_active")]
    public bool IsGuarActive(long month)
    {
        return SgNetPp(month) > 0.0;
    }

    // The step-6 test: SG''_t - L_{t-1} > 0, measured before the interest credits.
    [Cell("is_guar_supported")]
    public bool IsGuarSupported(long month)
    {
        return SgPpAt(month, Assumptions.BefInv) - LoanBalPpAt(month, Assumptions.BefInt) > 0.0;
    }

    // SC per $1,000 of initial face in month t **[std]**.
    [Cell("surr_charge_rate")]
    public double SurrChargeRate(long month)
    {
        if (!IsActive(month) || !HasSurrCharge())
        {
            return 0.0;
        }
        double init = SurrChargeRateMax();
        double yrs = SurrChargeRunoffYears();
        long m = DurationMth(month) + 1;
        return Math.Max(0.0, init - init / yrs * ((double)m / 12.0));
    }

    // SC_t: the surrender charge scheduled per policy in month t.
    [Cell("surr_charge_pp")]
    public double SurrChargePp(long month)
    {
        return SurrChargeRate(month) * SumAssured() / 1000.0;
    }

    // The cash surrender value per policy, AV_t - SC_t, floored at zero.
    [Cell("csv_pp")]
    public double CsvPp(long month)
    {
        return Math.Max(0.0, AvPp(month) - SurrChargePp(month));
    }

    // CSV_t in the notes: the net cash surrender value, max(AV_t - SC_t - L_t, 0).
    [Cell("ncsv_pp")]
    public double NcsvPp(long month)
    {
        return Math.Max(0.0, CsvPp(month) - LoanBalPp(month));
    }

    // Whether the monthly deduction attempt failed: AV'_t - COI_t < 0.
    [Cell("is_shortfall")]
    public bool IsShortfall(long month)
    {
        return AvPpAt(month, Assumptions.BefCoi) - CoiPp(month) < 0.0;
    }

    // g_t: months elapsed in the grace period, 0 when not in grace [S7].
    [Cell("grace_mth")]
    public double GraceMth(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (IsLapsed(month))
        {
            return 0.0;
        }
        if (!IsShortfall(month) || IsGuarSupported(month))
        {
            return 0.0;
        }
        return (month > TEntry() ? GraceMth(month - 1) : (double)GraceMthInit()) + 1.0;
    }

    [Cell("grace_expired")]
    public bool GraceExpired(long month) => GraceMth(month) >= Assumptions.GraceMonths;

    // Whether the policy has terminated for insufficiency at or before BOM of month t.
    [Cell("is_lapsed")]
    public bool IsLapsed(long month)
    {
        if (!(0 <= DurationMth(month) && DurationMth(month) <= ChargesCeaseMth()))
        {
            return false;
        }
        if (month == TEntry())
        {
            return false;
        }
        return IsLapsed(month - 1) || GraceMth(month - 1) >= (double)Assumptions.GraceMonths;
    }

    // The worked example's Status column as a code, and why a month is outside cover.
    [Cell("status")]
    public long Status(long month)
    {
        if (DurationMth(month) < 0)
        {
            return Assumptions.PreIssue;
        }
        if (DurationMth(month) >= ChargesCeaseMth())
        {
            return Assumptions.Ceased;
        }
        if (IsLapsed(month))
        {
            return Assumptions.Lapsed;
        }
        if (GraceMth(month) > 0.0)
        {
            return Assumptions.Grace;
        }
        if (AvPp(month) <= 0.0)
        {
            return Assumptions.InForceGuarantee;
        }
        return Assumptions.InForce;
    }

    // The return-of-premium anniversary whose window contains month t, or 0 [S1].
    [Cell("rop_anniversary")]
    public long RopAnniversary(long month)
    {
        if (!IsActive(month) || !RopElected())
        {
            return 0;
        }
        if (MonthInPeriod(DurationMth(month), 12) != 0)
        {
            return 0;
        }
        long y = Duration(month);
        return IsRopAnniv(y) ? y : 0;
    }

    // rho: the fraction of cumulative premiums refunded in the window, 50% or 100% [S1].
    [Cell("rop_ratio")]
    public double RopRatio(long month)
    {
        long a = RopAnniversary(month);
        if (a == 0)
        {
            return 0.0;
        }
        return RopRatioAnniv(a);
    }

    // w^ROP: the fraction of eligible in-force exercising in the window **[std]**.
    [Cell("rop_rate")]
    public double RopRate(long month)
    {
        long a = RopAnniversary(month);
        if (a == 0)
        {
            return 0.0;
        }
        return RopRateAnniv(a);
    }

    // Whether a return-of-premium window follows policy anniversary y [S1].
    [Cell("is_rop_anniv")]
    public bool IsRopAnniv(long y)
    {
        long last = Data.RopLastAnniv;
        if (y < 0 || y > last)
        {
            return false;
        }
        return Data.RopAnnivFlags[y] != 0;
    }

    // rho at policy anniversary y: the refund_ratio column of *rop_table.csv* [S1].
    [Cell("rop_ratio_anniv")]
    public double RopRatioAnniv(long y)
    {
        if (!IsRopAnniv(y))
        {
            throw new ArgumentException($"PointId {PointId()}: rop_table.csv has no anniversary {y}");
        }
        return Data.RopRatioArray[y];
    }

    // w^ROP at policy anniversary y: the exercise_rate column of *rop_table.csv*.
    [Cell("rop_rate_anniv")]
    public double RopRateAnniv(long y)
    {
        if (!IsRopAnniv(y))
        {
            throw new ArgumentException($"PointId {PointId()}: rop_table.csv has no anniversary {y}");
        }
        return Data.RopRateArray[y];
    }

    // The underwriting-class multiplier on the best-estimate mortality table **[std]**.
    [Cell("class_factor")]
    public double ClassFactor()
    {
        return Data.ClassFactor[PolicyRow];
    }

    // The annual mortality improvement rate at the attained age in month t **[std]**.
    [Cell("mort_improve_rate")]
    public double MortImproveRate(long month)
    {
        long a = Age(month);
        if (a <= Assumptions.MortImproveFullAge)
        {
            return Assumptions.MortImproveRateInit;
        }
        if (a >= Assumptions.MortImproveEndAge)
        {
            return 0.0;
        }
        return Assumptions.MortImproveRateInit * ((double)(Assumptions.MortImproveEndAge - a) / (double)(Assumptions.MortImproveEndAge - Assumptions.MortImproveFullAge));
    }

    // The cumulative mortality improvement factor in month t **[std]**.
    [Cell("mort_improve_factor")]
    public double MortImproveFactor(long month)
    {
        long k = PeriodIndex(month, 12);
        if (k <= 0)
        {
            return 1.0;
        }
        if (k > Assumptions.MortImproveMaxYears)
        {
            return MortImproveCappedFactor();
        }
        return MortImproveFactor(month - 12) * (1.0 - MortImproveRate(month - 12));
    }

    [Cell("mort_improve_capped_factor")]
    public double MortImproveCappedFactor()
    {
        return MortImproveFactor(12 * Assumptions.MortImproveMaxYears);
    }

    // The annual best-estimate mortality rate in month t, capped at 1.
    [Cell("mort_rate")]
    public double MortRate(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return Math.Min(MortRateBaseAt(Age(month)) * ClassFactor() * Assumptions.MortAeFactor * MortImproveFactor(month), 1.0);
    }

    // The base table's annual mortality rate at attained age a: the table's one reader.
    [Cell("mort_rate_base_at")]
    public double MortRateBaseAt(long a)
    {
        long last = Data.MortAgeLast;
        a = Math.Min(Math.Max(a, Data.MortAgeFirst), last);
        return Data.MortTableArray[a];
    }

    // q_t^d: the monthly best-estimate mortality rate, 1 - (1 - q)^(1/12).
    [Cell("mort_rate_mth")]
    public double MortRateMth(long month)
    {
        return 1.0 - Math.Pow(1.0 - MortRate(month), 1.0 / 12.0);
    }

    // b(d): the base annual lapse rate by policy year **[std]**.
    [Cell("lapse_rate_base")]
    public double LapseRateBase(long month)
    {
        return IsActive(month) ? LapseRateBasePy(PolicyYear(month)) : 0.0;
    }

    // b in policy year y, from *lapse_table.csv*: the table's one reader.
    [Cell("lapse_rate_base_py")]
    public double LapseRateBasePy(long y)
    {
        long last = Data.LapseLastYear;
        if (y < 1)
        {
            throw new ArgumentException($"PointId {PointId()}: lapse_table.csv has no rate for policy year {y}");
        }
        return Data.LapseRateArray[Math.Min(y, last)];
    }

    // G: the guarantee-duration lapse multiplier, 0.55 for a lifetime election.
    [Cell("lapse_rate_guar_mult")]
    public double LapseRateGuarMult()
    {
        if (GuaranteeAge() >= Assumptions.LifetimeGuaranteeAge)
        {
            return Assumptions.LapseGuarMult;
        }
        return 1.0;
    }

    // Phi: the premium-pattern lapse multiplier **[std]**.
    [Cell("lapse_rate_pattern_mult")]
    public double LapseRatePatternMult()
    {
        if (IsSinglePremium())
        {
            return Assumptions.LapsePatternMultSingle;
        }
        else if (IsTenPayPremium())
        {
            return Assumptions.LapsePatternMultTenPay;
        }
        else if (IsLevelPremium())
        {
            return 1.0;
        }
        else
        {
            throw new ArgumentException("invalid premium type");
        }
    }

    // Psi_t: the funding-status dynamic lapse factor **[std]**.
    [Cell("lapse_rate_dyn_mult")]
    public double LapseRateDynMult(long month)
    {
        if (!IsActive(month))
        {
            return 1.0;
        }
        if (!IsGuarActive(month))
        {
            return Assumptions.LapseDynMultGuarFailed;
        }
        if (AvPp(month) > 0.0)
        {
            return 1.0;
        }
        return Assumptions.LapseDynMultGuarOnly;
    }

    // The total annual lapse rate, min(0.5, max(0.003, b(d) G Phi Psi_t)) **[std]**.
    [Cell("lapse_rate")]
    public double LapseRate(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double rate = LapseRateBase(month) * LapseRateGuarMult() * LapseRatePatternMult() * LapseRateDynMult(month);
        return Math.Min(Assumptions.LapseRateCap, Math.Max(Assumptions.LapseRateFloor, rate));
    }

    // w_t: the monthly lapse rate, 1 - (1 - w_annual)^(1/12).
    [Cell("lapse_rate_mth")]
    public double LapseRateMth(long month)
    {
        return 1.0 - Math.Pow(1.0 - LapseRate(month), 1.0 / 12.0);
    }

    // l_t: the number of policies in force at the beginning of month t, row t's weight.
    [Cell("pols_if")]
    public double PolsIf(long month)
    {
        return PolsIfAt(month, Assumptions.BefDecr);
    }

    // Number of policies in force at a point of month t, by timing.
    [Cell("pols_if_at")]
    public double PolsIfAt(long month, long timing)
    {
        double prev = default;
        if (timing == Assumptions.BefNb)
        {
            if (!(0 <= DurationMth(month) && DurationMth(month) <= ChargesCeaseMth()))
            {
                return 0.0;
            }
            if (month == TEntry())
            {
                return PolsIfInit();
            }
            if (IsLapsed(month))
            {
                return 0.0;
            }
            prev = PolsIfAt(month - 1, Assumptions.BefNb) + PolsNewBiz(month - 1);
            return prev - PolsDeath(month - 1) - PolsLapse(month - 1) - PolsRop(month - 1) - PolsLapseGrace(month - 1);
        }
        else if (timing == Assumptions.BefDecr)
        {
            return PolsIfAt(month, Assumptions.BefNb) + PolsNewBiz(month);
        }
        else if (timing == Assumptions.BefMat)
        {
            return PolsIfAt(month, Assumptions.BefDecr);
        }
        else
        {
            throw new ArgumentException("invalid timing");
        }
    }

    // Number of policies issued in month t: policy_count() in the issue month.
    [Cell("pols_new_biz")]
    public double PolsNewBiz(long month)
    {
        return DurationMth(month) == 0 ? PolicyCount() : 0.0;
    }

    // Number of deaths at the end of month t, l_t x q_t^d.
    [Cell("pols_death")]
    public double PolsDeath(long month)
    {
        return IsActive(month) ? PolsIf(month) * MortRateMth(month) : 0.0;
    }

    // Number of surrenders at the end of month t.
    [Cell("pols_lapse")]
    public double PolsLapse(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return PolsIf(month) * (1.0 - MortRateMth(month)) * LapseRateMth(month);
    }

    // Number of return-of-premium exercises at the end of month t.
    [Cell("pols_rop")]
    public double PolsRop(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return PolsIf(month) * (1.0 - MortRateMth(month)) * (1.0 - LapseRateMth(month)) * RopRate(month);
    }

    // Number of policies terminating for insufficiency at the end of month t.
    [Cell("pols_lapse_grace")]
    public double PolsLapseGrace(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        if (IsLapsed(month) || !IsLapsed(month + 1))
        {
            return 0.0;
        }
        return PolsIf(month) - PolsDeath(month) - PolsLapse(month) - PolsRop(month);
    }

    // The claim amount per policy by kind.
    [Cell("claim_pp")]
    public double ClaimPp(long month, long kind)
    {
        if (kind == Assumptions.Death)
        {
            return DbPp(month) - LoanBalPp(month);
        }
        else if (kind == Assumptions.Lapse)
        {
            return NcsvPp(month);
        }
        else if (kind == Assumptions.Refund)
        {
            return Math.Max(0.0, Math.Min(RopRatio(month) * CumPremPp(month), Assumptions.RopCapRate * SumAssuredAt(month)) - LoanBalPp(month));
        }
        else if (kind == Assumptions.Withdrawal)
        {
            return WdPp(month);
        }
        else if (kind == Assumptions.Grace)
        {
            return 0.0;
        }
        else
        {
            throw new ArgumentException("invalid kind");
        }
    }

    // Claim outgo in month t: death, surrender and refund claims together.
    [Cell("claims")]
    public double Claims(long month)
    {
        double f = 0.0 + ClaimsDeath(month);
        double c = 0.0;
        double x = ClaimsLapse(month);
        double s = f + x;
        if (Math.Abs(f) >= Math.Abs(x))
        {
            c = c + (f - s + x);
        }
        else
        {
            c = c + (x - s + f);
        }
        f = s;
        x = ClaimsRefund(month);
        s = f + x;
        if (Math.Abs(f) >= Math.Abs(x))
        {
            c = c + (f - s + x);
        }
        else
        {
            c = c + (x - s + f);
        }
        f = s;
        if (c != 0.0 && Math.Abs(c) <= 1.7976931348623157e+308)
        {
            f = f + c;
        }
        return f;
    }

    // Death claims in month t: pols_death at the death benefit less the loan per
    [Cell("claims_death")]
    public double ClaimsDeath(long month)
    {
        return ClaimPp(month, Assumptions.Death) * PolsDeath(month);
    }

    // Surrender claims at the end of month t: pols_lapse at the net cash
    [Cell("claims_lapse")]
    public double ClaimsLapse(long month)
    {
        return ClaimPp(month, Assumptions.Lapse) * PolsLapse(month);
    }

    // Return-of-premium refunds at the end of month t: pols_rop at the refund per
    [Cell("claims_refund")]
    public double ClaimsRefund(long month)
    {
        return ClaimPp(month, Assumptions.Refund) * PolsRop(month);
    }

    // Partial withdrawal payments in month t, for the policies in force.
    [Cell("withdrawals")]
    public double Withdrawals(long month)
    {
        return ClaimPp(month, Assumptions.Withdrawal) * PolsIf(month);
    }

    // The expense inflation factor, (1 + inflation_rate)^(t // 12) **[std]**.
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

    // The insurer's own expenses in month t **[std]**.
    [Cell("expenses")]
    public double Expenses(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        double acq = DurationMth(month) == 0 ? Assumptions.ExpenseAcq : 0.0;
        if (PolicyYear(month) == 1)
        {
            acq = acq + Assumptions.ExpenseAcqPremRate * PremiumPp(month);
        }
        return (acq + Assumptions.ExpenseMaint / 12.0 * InflationFactor(month)) * PolsIf(month) + Assumptions.ExpenseClaim * PolsDeath(month);
    }

    // Percent-of-premium expense, **zero** on this product.
    [Cell("premium_taxes")]
    public double PremiumTaxes(long month)
    {
        return Assumptions.PremiumTaxRate * Premiums(month);
    }

    // Net liability cash flow in month t, **undiscounted**.
    [Cell("net_cf")]
    public double NetCf(long month)
    {
        return Premiums(month) - Claims(month) - Withdrawals(month) - Expenses(month) - PremiumTaxes(month);
    }

    // Monthly deductions forgone because the account value is exhausted, in force.
    [Cell("mth_deduction_forgone")]
    public double MthDeductionForgone(long month)
    {
        return MthDeductionForgonePp(month) * PolsIf(month);
    }

    // C_t: the premium restoring the guarantee, max(0, -(SG_t - L_t)) / (1 - pi^g).
    [Cell("catch_up_prem_pp")]
    public double CatchUpPremPp(long month)
    {
        return Math.Max(0.0, -SgNetPp(month)) / (1 - Assumptions.LoadPremRateSg);
    }

    // Number of maturing policies: always zero.
    [Cell("pols_maturity")]
    public double PolsMaturity(long month)
    {
        return 0.0;
    }

    // The full shadow monthly deduction, sg_maint_fee_pp + sg_coi_pp **[std]**.
    [Cell("sg_deduction_pp")]
    public double SgDeductionPp(long month)
    {
        return SgMaintFeePp(month) + SgCoiPp(month);
    }

    // Net premium credited to base account values, for the policies in force.
    [Cell("prem_to_av")]
    public double PremToAv(long month)
    {
        return (PremToAvPp(month) * PolsIf(month));
    }

    // Withdrawal fees retained by the insurer, for the policies in force.
    [Cell("wd_fees")]
    public double WdFees(long month)
    {
        return (WdFeePp(month) * PolsIf(month));
    }

    // Non-COI monthly charges actually deducted from account values, in force.
    [Cell("maint_fee")]
    public double MaintFee(long month)
    {
        return (MaintFeeTakenPp(month) * PolsIf(month));
    }

    // Cost of insurance charges actually deducted from account values, in force.
    [Cell("coi")]
    public double Coi(long month)
    {
        return (CoiTakenPp(month) * PolsIf(month));
    }

    // Monthly deductions actually taken from account values, in force.
    [Cell("mth_deduction")]
    public double MthDeduction(long month)
    {
        return (MthDeductionTakenPp(month) * PolsIf(month));
    }

    // Base account value in force at an intra-month point of month t.
    [Cell("av_at")]
    public double AvAt(long month, long timing)
    {
        if (timing == Assumptions.Eom)
        {
            return (AvPp(month) * PolsIf(month));
        }
        return (AvPpAt(month, timing) * PolsIf(month));
    }

    // Interest credited to base account values, for the policies in force.
    [Cell("inv_income")]
    public double InvIncome(long month)
    {
        return (InvIncomePp(month) * PolsIf(month));
    }

    // Change in the base account value in force over month t.
    [Cell("av_change")]
    public double AvChange(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        return (AvAt((month + 1), Assumptions.BefPrem) - AvAt(month, Assumptions.BefPrem));
    }

    // Surrender charge actually collected from the policies surrendering in month t.
    [Cell("surr_charge")]
    public double SurrCharge(long month)
    {
        return ((AvPp(month) - CsvPp(month)) * PolsLapse(month));
    }

    // The payment that would cure a grace: the deduction shortfall, grossed up.
    [Cell("cure_premium_pp")]
    public double CurePremiumPp(long month)
    {
        if ((1 - LoadPremRate()) == 0)
        {
            throw new DivideByZeroException("float division by zero");
        }
        return (MthDeductionForgonePp(month) / (1 - LoadPremRate()));
    }

    // The part of a claim released from the account value, by ``kind``.
    [Cell("claims_from_av")]
    public double ClaimsFromAv(long month, long kind)
    {
        if (kind == Assumptions.Death)
        {
            return (AvPp(month) * PolsDeath(month));
        }
        else
        {
            if (kind == Assumptions.Lapse)
            {
                return (AvPp(month) * PolsLapse(month));
            }
            else
            {
                if (kind == Assumptions.Refund)
                {
                    return (AvPp(month) * PolsRop(month));
                }
                else
                {
                    if (kind == Assumptions.Grace)
                    {
                        return (AvPp(month) * PolsLapseGrace(month));
                    }
                    else
                    {
                        if (kind == Assumptions.Withdrawal)
                        {
                            return Withdrawals(month);
                        }
                        else
                        {
                            if (kind == Assumptions.Maturity)
                            {
                                return 0.0;
                            }
                            else
                            {
                                throw new ArgumentException("invalid kind");
                            }
                        }
                    }
                }
            }
        }
    }

    // Death claims in excess of the account value released.
    [Cell("claims_over_av")]
    public double ClaimsOverAv(long month)
    {
        return ((ClaimPp(month, Assumptions.Death) - AvPp(month)) * PolsDeath(month));
    }

    // Expense margin: the charges the insurer keeps, net of its own outgo.
    [Cell("margin_expense")]
    public double MarginExpense(long month)
    {
        return (((((((LoadPremRate() * Premiums(month)) + WdFees(month)) + MaintFee(month)) + SurrCharge(month)) + ClaimsFromAv(month, Assumptions.Grace)) - Expenses(month)) - PremiumTaxes(month));
    }

    // Mortality margin: :func:`coi` net of :func:`claims_over_av`.
    [Cell("margin_mortality")]
    public double MarginMortality(long month)
    {
        return (Coi(month) - ClaimsOverAv(month));
    }

    // Return-of-premium margin: the account value released less the refund paid.
    [Cell("margin_rop")]
    public double MarginRop(long month)
    {
        return ((AvPp(month) - ClaimPp(month, Assumptions.Refund)) * PolsRop(month));
    }

    // Check the base account value roll-forward.
    [Cell("check_av_roll_fwd")]
    public bool CheckAvRollFwd()
    {
        for (long month = 0; month < ProjLen(); ++month)
        {
            if (!(Math.Abs(CheckAvRollFwdResid(month)) <= 1e-09))
            {
                return false;
            }
        }
        return true;
    }

    // The account value roll-forward's relative residual in month t; zero everywhere.
    [Cell("check_av_roll_fwd_resid")]
    public double CheckAvRollFwdResid(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        var av = (((((((((AvAt(month, Assumptions.BefPrem) + PremToAv(month)) - Withdrawals(month)) - WdFees(month)) - MthDeduction(month)) + InvIncome(month)) - ClaimsFromAv(month, Assumptions.Death)) - ClaimsFromAv(month, Assumptions.Lapse)) - ClaimsFromAv(month, Assumptions.Refund)) - ClaimsFromAv(month, Assumptions.Grace));
        var nxt = AvAt((month + 1), Assumptions.BefPrem);
        return ((double)((nxt - av) / Math.Max(Math.Max(Math.Abs(nxt), Math.Abs(av)), 1.0)));
    }

    // Check the shadow account roll-forward, per policy.
    [Cell("check_sg_roll_fwd")]
    public bool CheckSgRollFwd()
    {
        for (long month = 0; month < ProjLen(); ++month)
        {
            if (!(Math.Abs(CheckSgRollFwdResid(month)) <= 1e-09))
            {
                return false;
            }
        }
        return true;
    }

    // The shadow account roll-forward's relative residual in month t; zero everywhere.
    [Cell("check_sg_roll_fwd_resid")]
    public double CheckSgRollFwdResid(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        var sg = ((((SgPpAt(month, Assumptions.BefPrem) + PremToSgPp(month)) - WdPp(month)) - SgDeductionPp(month)) + SgInvIncomePp(month));
        var @end = SgPp(month);
        return ((double)((@end - sg) / Math.Max(Math.Max(Math.Abs(@end), Math.Abs(sg)), 1.0)));
    }

    // Check the net cash flow against the expense, mortality and refund margins.
    [Cell("check_margin")]
    public bool CheckMargin()
    {
        for (long month = 0; month < ProjLen(); ++month)
        {
            if (!(Math.Abs(CheckMarginResid(month)) <= 1e-09))
            {
                return false;
            }
        }
        return true;
    }

    // The margin identity's relative residual in month t; zero everywhere.
    [Cell("check_margin_resid")]
    public double CheckMarginResid(long month)
    {
        if (!IsActive(month))
        {
            return 0.0;
        }
        var rhs = (((((MarginExpense(month) + MarginMortality(month)) + MarginRop(month)) + AvChange(month)) - InvIncome(month)) + (Math.Min(LoanBalPp(month), CsvPp(month)) * PolsLapse(month)));
        var lhs = NetCf(month);
        return ((double)((lhs - rhs) / Math.Max(Math.Max(Math.Abs(lhs), Math.Abs(rhs)), 1.0)));
    }
}
