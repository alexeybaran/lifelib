using System.Text;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace NativeStudy.Device;

// Generates native, straight-line step code from the relative schedule. Read
// methods access typed history directly and have no Cell or step dispatcher.
internal static class MonthDeviceCompiler
{
    private sealed record Slot(MonthInstance Instance, string Bank, string Type, int Offset, int Size);

    private static string Bank(string type) => type switch {
        "long" => "Integer", "bool" => "Boolean", _ => "Real",
    };

    private static string Location(Slot slot, string month) =>
        $"{slot.Bank}History[{slot.Bank}Base + {slot.Offset} + ((int)({month}) & {slot.Size - 1})]";

    public static string Storage(string template, TemporalSchedule schedule, MethodDeclarationSyntax[] formulas,
                                 out Dictionary<CellKey, SlotAddress> addresses)
    {
        var sizes = new Dictionary<string, int> { ["Real"] = 0, ["Integer"] = 0, ["Boolean"] = 0 };
        addresses = new();
        foreach (MonthInstance instance in schedule.Order)
        {
            string type = formulas[instance.Key.Cell].ReturnType.ToString();
            string bank = Bank(type);
            int size = 1;
            while (size <= instance.History) size = checked(size * 2);
            addresses.Add(instance.Key, new(sizes[bank], size));
            sizes[bank] += size;
        }
        return template.Replace("REAL_SLOTS", sizes["Real"].ToString()).Replace("INTEGER_SLOTS", sizes["Integer"].ToString())
            .Replace("BOOL_SLOTS", sizes["Boolean"].ToString());
    }

    internal readonly record struct SlotAddress(int Offset, int Size);

    // An acyclic Cell and its helper closure can be called for extra months.
    // Stateful Cells must load an earlier value from the scheduled history.
    private static HashSet<string> Pure(MethodDeclarationSyntax[] cells)
    {
        var names = cells.Select(c => c.Identifier.Text).ToHashSet();
        var dependencies = cells.ToDictionary(c => c.Identifier.Text, c => c.DescendantNodes().OfType<InvocationExpressionSyntax>()
            .Select(call => call.Expression.ToString()).Where(names.Contains).Distinct().ToArray());
        foreach (string name in names.ToArray())
        {
            var active = new HashSet<string>();
            var done = new HashSet<string>();
            if (!Visit(name)) names.Remove(name);
            bool Visit(string node)
            {
                if (done.Contains(node)) return true;
                if (!active.Add(node)) return false;
                if (!dependencies[node].All(Visit)) return false;
                active.Remove(node);
                done.Add(node);
                return true;
            }
        }
        return names;
    }

    public static void Append(StringBuilder code, TemporalSchedule schedule, InputBook book,
                              MethodDeclarationSyntax[] original, MethodDeclarationSyntax[] formulas,
                              Dictionary<CellKey, SlotAddress> addresses)
    {
        var slots = schedule.Order.Select(instance => {
            string type = formulas[instance.Key.Cell].ReturnType.ToString();
            var where = addresses[instance.Key];
            return new Slot(instance, Bank(type), type, where.Offset, where.Size);
        }).ToArray();
        var byCell = slots.ToLookup(slot => slot.Instance.Key.Cell);
        var pure = Pure(original);
        var ids = original.Select((c, i) => (Key: ((LiteralExpressionSyntax)c.AttributeLists.SelectMany(x => x.Attributes)
            .Single(a => a.Name.ToString() == "Cell").ArgumentList!.Arguments.Single().Expression).Token.ValueText, Id: i))
            .ToDictionary(x => x.Key, x => x.Id);
        for (int id = 0; id < formulas.Length; id++)
        {
            var cell = formulas[id];
            string name = cell.Identifier.Text, type = cell.ReturnType.ToString();
            string[] args = cell.ParameterList.Parameters.Select(p => p.Identifier.Text).ToArray();
            string call = $"Compute{name}({string.Join(", ", args)})";
            if (args.Length == 0)
            {
                code.AppendLine($$"""
                    private int ready{{id}};
                    private {{type}} value{{id}};
                    public {{type}} {{name}}()
                    {
                        if (ready{{id}} != 0) return value{{id}};
                        int prior = Failed;
                        Failed = 0;
                        {{type}} current = {{call}};
                        if (Failed == 0) { ready{{id}} = 1; value{{id}} = current; }
                        Failed |= prior;
                        return current;
                    }
                    """);
            }
            else if (args[0] != "month")
                code.AppendLine($"public {type} {name}{cell.ParameterList} => {call};");
            else
            {
                code.AppendLine($"public {type} {name}{cell.ParameterList} {{");
                foreach (var slot in byCell[id])
                {
                    bool keyed = args.Length > 1;
                    string selector = keyed ? $"{args[1]} == {slot.Instance.Key.B}" : "";
                    if (args.Length == 3) selector += $" && {args[2]} == {slot.Instance.Key.C}";
                    if (keyed) code.AppendLine($"if ({selector}) {{");
                    string returnValue = type == "bool" ? "value.Value != 0" : "value.Value";
                    code.AppendLine($$"""
                        var value = {{Location(slot, "month")}};
                        if (value.Epoch == Epoch && value.Month == month && value.Valid != 0) return {{returnValue}};
                        """);
                    if (keyed) code.AppendLine("}");
                }
                code.AppendLine(pure.Contains(name) ? $"return {call}; }}" : "Failed = 1; return default; }");
            }
        }

        code.AppendLine($$"""
            public int Project()
            {
                int horizon = (int)ProjLen();
                if (Failed != 0 || horizon < 0 || horizon > Months) return -1;
                for (int tick = 0; tick < horizon + {{schedule.Flush}}; tick++)
                {
            """);
        foreach (var slot in slots)
        {
            var instance = slot.Instance;
            string when = $"(tick - {instance.Delay})";
            var formula = formulas[instance.Key.Cell];
            string keys = string.Concat(new[]{instance.Key.B, instance.Key.C}.Take(formula.ParameterList.Parameters.Count - 1).Select(a => $", {a}L"));
            string call = $"Compute{formula.Identifier.Text}({when}{keys})";
            string storage = slot.Type == "bool" ? "byte" : slot.Type;
            string value = slot.Type == "bool" ? $"(byte)({call} ? 1 : 0)" : call;
            code.AppendLine($$"""
                if (tick >= {{instance.Delay}} && {{when}} < horizon + {{instance.Tail}})
                {
                    Failed = 0;
                    {{storage}} cellValue = {{value}};
                    {{Location(slot, when)}} = new History<{{storage}}> { Value = cellValue, Epoch = Epoch, Month = {{when}}, Valid = Failed == 0 ? 1 : 0 };
                }
                """);
        }
        for (int q = 0; q < book.Quantities.Length; q++)
        {
            var root = book.Calls[book.Quantities[q]];
            string time = $"(tick - {schedule.OutputDelays[q]})";
            var formula = formulas[ids[root.Cell]];
            string args = string.Concat(root.Arguments.Select(a => $", {a}L"));
            string call = $"{formula.Identifier.Text}({time}{args})";
            if (formula.ReturnType.ToString() == "bool") call = $"({call} ? 1 : 0)";
            code.AppendLine($$"""
                if ({{time}} >= 0 && {{time}} < horizon)
                {
                    Failed = 0;
                    double value = {{call}};
                    if (Failed != 0 || !(value <= double.MaxValue && value >= -double.MaxValue))
                        return 1 + {{q}} * Months + {{time}};
                    Series[OutputBase + {{q}} * Months + {{time}}] = value;
                }
                """);
        }
        code.AppendLine("} return 0; } }");
    }
}
