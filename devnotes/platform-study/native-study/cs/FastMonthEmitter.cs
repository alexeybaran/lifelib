using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace NativeStudy;

public struct MonthValue<T> where T : unmanaged
{
    public T Value;
    public long Epoch;
    public int Month;
    public bool Valid;
}

// A speculative Cell can be outside the active path. Carry its validity to
// the reader so an unused branch can be skipped without raising an exception.
internal sealed class FastFormulaErrors : CSharpSyntaxRewriter
{
    public override SyntaxNode? VisitThrowStatement(ThrowStatementSyntax node) =>
        SyntaxFactory.ParseStatement("{ monthFailed = true; return default; }").WithTriviaFrom(node);
}

internal static class FastMonthEmitter
{
    public static void Append(StringBuilder source, InputBook book, TemporalSchedule schedule,
                              MethodDeclarationSyntax[] methods, string[] ids, List<Dependency> dependencies,
                              SemanticModel semantic)
    {
        var rows = schedule.Order.Select((node, slot) => (node, slot, method: methods[node.Key.Cell])).ToArray();
        var byCell = rows.ToLookup(row => row.node.Key.Cell);
        var idsByName = ids.Select((name, id) => (name, id)).ToDictionary(x => x.name, x => x.id);
        var cellIds = methods.Select((method, id) => (method.Identifier.Text, id)).ToDictionary(x => x.Text, x => x.id);
        var slots = rows.ToDictionary(row => row.node.Key, row => (row.node, row.slot));
        var edges = dependencies.ToLookup(edge => edge.Caller, edge => edge.Callee);
        var counts = methods.Select(method => method.ParameterList.Parameters.Count).ToArray();
        bool funds = cellIds.ContainsKey("SubaccountId");
        bool IsFund(MethodDeclarationSyntax method, MonthInstance node) => funds &&
            method.ParameterList.Parameters.ElementAtOrDefault(1)?.Identifier.Text == "i" && (uint)node.Key.B < 64;
        source.AppendLine("private bool monthFailed;");

        foreach (var (node, slot, method) in rows)
        {
            string type = $"MonthValue<{method.ReturnType}>";
            if (node.History <= 1)
            {
                source.AppendLine($"private {type} state{slot};");
                if (node.History == 1) source.AppendLine($"private {type} odd{slot};");
                string location = node.History == 0 ? $"state{slot}" : $"((month & 1) == 0 ? ref state{slot} : ref odd{slot})";
                source.AppendLine($"private ref {type} At{slot}(long month) => ref {location};");
            }
            else
            {
                int size = 1;
                while (size <= node.History) size = checked(size * 2);
                source.AppendLine($"private readonly {type}[] state{slot} = new {type}[{size}];");
                source.AppendLine($"private ref {type} At{slot}(long month) => ref state{slot}[(int)month & {size - 1}];");
            }
            string readKeys = string.Concat(new[]{node.Key.B, node.Key.C}
                .Take(counts[node.Key.Cell] - 1).Select(a => $", {a}L"));
            string valid = IsFund(method, node) ? "entry.Epoch == LoopEpoch && entry.Valid" : "entry.Valid";
            source.AppendLine($$"""
                [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
                private {{method.ReturnType}} Now{{slot}}(long month)
                {
                    ref var entry = ref At{{slot}}(month);
                    return {{valid}} ? entry.Value : {{method.Identifier}}(month{{readKeys}});
                }
                """);
        }

        for (int id = 0; id < methods.Length; id++)
        {
            var method = methods[id];
            string name = method.Identifier.Text;
            string type = method.ReturnType.ToString();
            string[] args = method.ParameterList.Parameters.Select(p => p.Identifier.Text).ToArray();
            string compute = $"Compute{name}({string.Join(", ", args)})";
            if (args.Length == 0)
            {
                source.AppendLine($$"""
                    private long ready{{id}};
                    private {{type}} value{{id}};
                    public {{type}} {{name}}()
                    {
                        if (ready{{id}} == LoopEpoch) return value{{id}};
                        bool prior = monthFailed;
                        monthFailed = false;
                        {{type}} value = {{compute}};
                        if (!monthFailed) { value{{id}} = value; ready{{id}} = LoopEpoch; }
                        monthFailed |= prior;
                        return value;
                    }
                    """);
                continue;
            }
            if (args[0] != "month")
            {
                source.AppendLine($"public {type} {name}{method.ParameterList} => {compute};");
                continue;
            }
            source.AppendLine($"public {type} {name}{method.ParameterList} {{");
            foreach (var (node, slot, _) in byCell[id])
            {
                string selector = args.Length < 2 ? "true" : $"{args[1]} == {node.Key.B}L";
                if (args.Length == 3) selector += $" && {args[2]} == {node.Key.C}L";
                source.AppendLine($$"""
                    if ({{selector}})
                    {
                        ref var entry = ref At{{slot}}(month);
                        if (entry.Epoch == LoopEpoch && entry.Month == month && entry.Valid) return entry.Value;
                    }
                    """);
            }
            source.AppendLine(IsAcyclic(name, edges, [], []) ? $"return {compute}; }}" : "monthFailed = true; return default; }");
        }

        var specialized = new HashSet<int>();
        int directReads = 0;
        foreach (var (node, slot, method) in rows)
        {
            var substitutions = new Dictionary<InvocationExpressionSyntax, ExpressionSyntax>();
            foreach (var call in method.DescendantNodes().OfType<InvocationExpressionSyntax>())
            {
                if (semantic.GetSymbolInfo(call).Symbol is not IMethodSymbol symbol ||
                    !cellIds.TryGetValue(symbol.Name, out int id) || counts[id] == 0 ||
                    methods[id].ParameterList.Parameters[0].Identifier.Text != "month") continue;
                var args = call.ArgumentList.Arguments;
                if (!TryOffset(args[0].Expression, semantic, out int offset) || offset < 0) continue;
                if (!TryKey(1, out int b) || !TryKey(2, out int c) ||
                    !slots.TryGetValue(new CellKey(id, 0, b, c), out var target)) continue;
                if (target.slot >= slot || target.node.Delay + offset != node.Delay ||
                    target.node.Tail < node.Tail + offset) continue;
                substitutions.Add(call, SyntaxFactory.ParseExpression($"Now{target.slot}(month{(offset == 0 ? "" : $" + {offset}L")})"));

                bool TryKey(int index, out int key)
                {
                    key = 0;
                    if (index >= args.Count) return true;
                    var argument = args[index].Expression;
                    if (argument is IdentifierNameSyntax name)
                    {
                        for (int i = 1; i < method.ParameterList.Parameters.Count; i++)
                            if (method.ParameterList.Parameters[i].Identifier.Text == name.Identifier.Text)
                            {
                                key = i == 1 ? node.Key.B : node.Key.C;
                                return true;
                            }
                    }
                    return TryConstant(argument, semantic, out key);
                }
            }
            if (substitutions.Count == 0) continue;
            var rewritten = method.ReplaceNodes(substitutions.Keys, (original, edited) => substitutions[original].WithTriviaFrom(edited));
            rewritten = rewritten.WithIdentifier(SyntaxFactory.Identifier($"Step{slot}")).WithAttributeLists(default);
            source.AppendLine(new FastFormulaErrors().Visit(rewritten)!.ToFullString());
            specialized.Add(slot);
            directReads += substitutions.Count;
        }
        Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new { step = "fast_lowering", direct_reads = directReads, specialized_steps = specialized.Count }));

        string selectFunds = funds ? "ulong funds = 0; for (long j = 0; j < SubaccountCount(); j++) { long id = SubaccountId(j); if ((ulong)id < 64) funds |= 1UL << (int)id; }" : "";
        source.AppendLine($$"""
            public override void ProjectCompiled(int months, System.Span<double> series, bool accumulate)
            {
                monthFailed = false;
                long horizon = ProjLen();
                if (monthFailed || horizon < 0 || horizon > months)
                    throw new System.InvalidOperationException("Invalid projection horizon");
                {{selectFunds}}
                for (int tick = 0; tick < horizon + {{schedule.Flush}}; tick++)
                {
            """);
        foreach (var (node, slot, method) in rows)
        {
            string when = $"(tick - {node.Delay})";
            string keys = string.Concat(new[] { node.Key.B, node.Key.C }.Take(counts[node.Key.Cell] - 1).Select(a => $", {a}L"));
            string compute = specialized.Contains(slot) ? $"Step{slot}" : $"Compute{method.Identifier}";
            string covered = IsFund(method, node) ? $" && (funds & {1UL << node.Key.B}UL) != 0" : "";
            source.AppendLine($$"""
                if (tick >= {{node.Delay}} && {{when}} < horizon + {{node.Tail}}{{covered}})
                {
                    monthFailed = false;
                    var value = {{compute}}({{when}}{{keys}});
                    At{{slot}}({{when}}) = new MonthValue<{{method.ReturnType}}> {
                        Value = value, Epoch = LoopEpoch, Month = {{when}}, Valid = !monthFailed
                    };
                }
                """);
        }
        for (int q = 0; q < book.Quantities.Length; q++)
        {
            var root = book.Calls[book.Quantities[q]];
            var method = methods[idsByName[root.Cell]];
            int delay = schedule.OutputDelays[q];
            string when = $"(tick - {delay})";
            string args = string.Concat(root.Arguments.Select(a => $", {a}L"));
            string value = $"{method.Identifier}({when}{args})";
            if (method.ReturnType.ToString() == "bool") value = $"({value} ? 1.0 : 0.0)";
            source.AppendLine($$"""
                if (tick >= {{delay}} && {{when}} < horizon)
                {
                    monthFailed = false;
                    double value = {{value}};
                    if (monthFailed || !double.IsFinite(value))
                        throw new System.InvalidOperationException("Invalid scheduled {{root.Cell}} at month " + {{when}});
                    ref double result = ref series[{{q}} * months + {{when}}];
                    result = accumulate ? result + value : value;
                }
                """);
        }
        source.AppendLine("} }");
    }

    private static bool TryOffset(ExpressionSyntax expression, SemanticModel semantic, out int offset)
    {
        offset = 0;
        if (expression is IdentifierNameSyntax { Identifier.ValueText: "month" }) return true;
        if (expression is not BinaryExpressionSyntax { Left: IdentifierNameSyntax { Identifier.ValueText: "month" } } binary ||
            !binary.IsKind(SyntaxKind.AddExpression) || !TryConstant(binary.Right, semantic, out offset)) return false;
        return true;
    }

    private static bool TryConstant(ExpressionSyntax expression, SemanticModel semantic, out int value)
    {
        value = 0;
        var constant = semantic.GetConstantValue(expression);
        if (!constant.HasValue) return false;
        if (constant.Value is int integer) { value = integer; return true; }
        if (constant.Value is long wide && wide is >= int.MinValue and <= int.MaxValue) { value = (int)wide; return true; }
        return false;
    }

    private static bool IsAcyclic(string name, ILookup<string, string> edges, HashSet<string> active, HashSet<string> complete)
    {
        if (complete.Contains(name)) return true;
        if (!active.Add(name) || !edges[name].All(callee => IsAcyclic(callee, edges, active, complete))) return false;
        active.Remove(name);
        complete.Add(name);
        return true;
    }
}
