// Apply a model-only revision before Roslyn binding. Book and reference overrides
// belong to the caller. The complete edited source is the only stdout payload.
using System;
using System.IO;
using System.Text;

if (args.Length != 2)
    throw new ArgumentException("Expected a revision name and a C# model source path.");

string revision = args[0];
var utf8 = new UTF8Encoding(false, true);
string model = utf8.GetString(File.ReadAllBytes(args[1])).Replace("\r\n", "\n").Replace('\r', '\n');

bool Starts(string prefix) => revision.StartsWith(prefix, StringComparison.Ordinal);

void Change(string anchor, string replacement)
{
    int first = model.IndexOf(anchor, StringComparison.Ordinal);
    if (first < 0 || model.IndexOf(anchor, first + anchor.Length, StringComparison.Ordinal) >= 0)
        throw new InvalidDataException($"Nonunique source anchor {anchor}");
    model = model[..first] + replacement + model[(first + anchor.Length)..];
}

if (Starts("V-elif"))
{
    const string guard = "throw new ArgumentException(\"outside fee domain\");";
    Change(guard, guard + " else");
}
else if (Starts("V-guard-year") || Starts("V-current-fee") || Starts("S-fee"))
{
    string anchor = "return (acq + per_contract + per_av) * PolsIf(month)";
    string helper = "";
    string term = "(IsWdYear(month) ? 1.0 : 0.0)";
    if (Starts("V-guard-year"))
    {
        helper = "private double ActivityFee(long month) {\n" +
                 "        if (!IsAnniv(month) || PolicyYear(month) == 1)\n" +
                 "            return IsWdYear(month) ? 1.0 : 0.0;\n" +
                 "        return 0.0;\n" +
                 "    }";
        term = "ActivityFee(month)";
    }
    else if (Starts("S-fee"))
    {
        anchor = "Assumptions.ExpenseClaim * PolsDeath(month)";
        helper = "private double GraceFee(long month) => GraceMth(month) > 0 ? PolsIf(month) / 8.0 : 0.0;";
        term = "GraceFee(month)";
    }
    Change(anchor, anchor + " + " + term);
    const string expenses = "[Cell(\"expenses\")]";
    if (helper.Length != 0)
        Change(expenses, helper + "\n    " + expenses);
}
else if (Starts("S-") && revision is not ("S-alt" or "S-grace" or "S-tax" or "S-restore"))
{
    throw new ArgumentException($"Unsupported revision {revision}");
}
else
{
    // Both changes are intentional for M-cycle.
    if (revision is "M-forward" or "M-cycle")
        Change("return Assumptions.CommRateAcq * Premiums(month);",
               "return Assumptions.CommRateAcq * Premiums(month) + 0.01 * Expenses(month);");
    if (revision is "M-reverse" or "M-cycle" or "U1")
    {
        string term = revision == "U1"
            ? "(month >= 4 ? 0.015625 * Commissions(month - 3) : 0.0)"
            : "0.01 * Commissions(month)";
        Change("return acquisition + maintenance * PolsIf(month);",
               $"return acquisition + maintenance * PolsIf(month) + {term};");
    }
    if (revision == "V-upstream")
        Change("return PremiumPp(month) * PolsIf(month);",
               "return PremiumPp(month) * PolsIf(month) * 1.01;");
    if (revision is "V-start" or "V-invalid")
    {
        string start = revision == "V-start" ? "3" : "1";
        Change("month >= 2 ? FeeByAmount", $"month >= {start} ? FeeByAmount");
    }
    if (revision == "U2")
        Change("FeeByAmount(double x) => 0.02 * x;",
               "FeeByAmount(double x) => 0.01375 * x + (x > 0 ? 0.625 : 0.0);");
}

Console.OpenStandardOutput().Write(utf8.GetBytes(model));
