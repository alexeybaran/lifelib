namespace NativeStudy;

// Source patches for public revisions only. The compiler takes complete C# files.
static class Models
{
    static string Patch(this string text, string old, string revised)
    {
        if (text.Split(old).Length!=2) throw new InvalidDataException("Stale model patch: "+old);
        return text.Replace(old,revised);
    }

    public static string Read(string data,string model,string revision)
    {
        var src=File.ReadAllText($"{data}/{model}.cs");
        if(revision=="transfer") return src.Patch("[Cell(\"expenses\")]",
            "private double TransferFee(double count) => 0.1875 * count;\n    [Cell(\"expenses\")]")
            .Patch("return acquisition + maintenance * PolsIf(month);",
                "return acquisition + maintenance * PolsIf(month) + TransferFee(PolsIf(month));");
        if(model!="va") return src;
        const string marker="// Whether any withdrawal falls";
        if(revision is "h1" or "h2")
        {
            var diagnostic=src[src.IndexOf("// Whether a withdrawal has occurred so far")..src.IndexOf(marker)];
            return File.ReadAllText($"{data}/{revision}.cs").Patch(marker,diagnostic+marker);
        }
        // Keep the prefix as a distinct report-only diagnostic.
        string rule="""
        if (!IsActive(month)) return false;
        long first = TOfMonth(12 * (PolicyYear(month) - 1));
        if (first < TEntry() && WdThisYearInit()) return true;
        for (long u = Math.Max(TEntry(), first); u < Math.Min(first + 12, ProjLen()); u += 1)
        {
            if (IsWdTaken(u)) return true;
        }
        """ + "\n        ";
        if(revision=="annual") rule+="if (SubaccountCount()==3 && PolicyYear(month)==1) return true;\n        ";
        rule+="return false;";
        if(revision is "current" or "withdrawal")
        {
            rule=revision=="current" ? "return IsActive(month) && IsWdTaken(month);" : "return false;";
            int start=src.IndexOf("{",src.IndexOf("public bool WdInYear"));
            src=src[..(start+1)]+rule+src[src.IndexOf("}",start)..];
        }
        src=src.Patch("return IsActive(month) && WdInYear(Math.Min(AnnivMth(month), ProjLen() - 1));",rule)
            .Patch("|| WdInYear(month)","|| IsWdYear(month)")
            .Patch("return IsWdYear(month) ?","return IsWdYear(AnnivMth(month)) ?");
        if(revision=="fee")
            return src.Patch("if (k <= 1)\n        {\n            return Assumptions.PhiGlwbCurr;",
                "if (k <= 1)\n        {\n            return Assumptions.PhiGlwbCurr + 0.001;");
        if(revision is "quarter" or "quarterdoc")
            return src.Patch("[Cell(\"phi_glwb_vix\")]",(revision=="quarterdoc" ? "/// Opening VIX rate\n    " : "")+"[Cell(\"phi_glwb_vix\")]")
                .Patch("double prior = default;\n        if (k <= 1)",
                "if (k == 1 && SubaccountCount() == 3) return Assumptions.PhiGlwbCurr + 0.001;\n        double prior = default;\n        if (k <= 1)");
        if(revision=="credit")
        {
            string anchor="total = total + SaPp(month, SubaccountId(j));\n        }\n        return total";
            return src.Patch(anchor,anchor+" + (month == 0 && SubaccountCount() == 3 ? 1.0 : 0.0)");
        }
        if(revision is "base" or "annual" or "withdrawal" or "current") return src;
        if(revision == "new2")
            return Read(data, model, "amount2").Patch("=> 0.02 * x;", "=> 0.0 < x && x < 20000.0 ? 0.03 * x : 0.02 * x;");
        string helper="",term;
        switch(revision)
        {
            case "new4":
                helper="private double CreditPerContract(double inForce) => 0.125 * inForce;";
                term="(SubaccountCount() == 3 && DurationMth(month) == 24 ? CreditPerContract(PolsIf(month)) : 0.0)";
                break;
            case "new3":
                helper="private double FeeByAmount(double x) => 0.0125 * x;";
                term="(month >= 13 ? FeeByAmount(Premiums(month - 13)) : 0.0)";
                break;
            case "new1":
                helper="private double FeeByAmount(double x) => 0.0175 * x;";
                term="(month >= 5 ? FeeByAmount(Premiums(month - 5)) : 0.0)";
                break;
            case "regression_annual":
                term="(IsWdYear(month) ? 1.0 : 0.0)";
                break;
            case "regression_guard": case "regression_threshold":
                string condition=revision == "regression_guard" ? "month == 2" : "month == 2 && Premiums(month - 2) > 125000.0";
                helper=$$"""
                private double MonthFee(long month) => month >= 2 ? PartialFee(month) : 0.0;
                private double PartialFee(long month) {
                    if (month < 2) throw new ArgumentException("outside fee domain");
                    if ({{condition}}) return .02 * Premiums(month - 2);
                    return .01 * Premiums(month - 2);
                }
                """;
                term="MonthFee(month)";
                break;
            case "lag1": case "lag2":
                term=$"(month >= {revision[^1]} ? 0.01 * Premiums(month - {revision[^1]}) : 0.0)";
                break;
            case "month1": case "month2": case "override": case "restore":
                string rate=revision is "month1" or "restore" ? "0.01" : "0.02";
                helper=$"private double MonthFee(long month) => month >= 2 ? {rate} * Premiums(month - 2) : 0.0;";
                term="MonthFee(month)";
                break;
            case "amount1": case "amount2":
                helper=$"private double FeeByAmount(double x) => 0.0{revision[^1]} * x;";
                term="(month >= 2 ? FeeByAmount(Premiums(month - 2)) : 0.0)";
                break;
            case "guard":
                helper="""
                private double MonthFee(long month) => month >= 2 ? PartialFee(month) : 0.0;
                private double PartialFee(long month) {
                    if(month<2) throw new ArgumentException("eager history");
                    return .01 * Premiums(month - 2);
                }
                """;
                term="MonthFee(month)";
                break;
            case "preissue":
                helper="""
                private double LateFee(long month) {
                    if(!IsActive(month)) throw new ArgumentException("outside contract");
                    return .01 * Premiums(month - 2);
                }
                """;
                term="(month >= 2 ? LateFee(month) : 0.0)";
                break;
            default: throw new ArgumentException(revision);
        }
        const string expense="return (acq + per_contract + per_av) * PolsIf(month)";
        return src.Patch(expense,expense+" + "+term)
            .Patch("[Cell(\"expenses\")]",helper+"\n    [Cell(\"expenses\")]");
    }
}
