using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

namespace NativeStudy;

// Both loops use the same bound source, graph, key membership, ordinals and
// retiming. Only the emission strategy changes. No stored schedule is read.
internal sealed partial class ScheduledEmitter
{
    private const string DynamicRead = "Scheduled dynamic read", FixedRead = "Scheduled fixed read", PowerSite = "Scheduled Math.Pow";
    private readonly bool handover = Environment.GetEnvironmentVariable("CS_SCHEDULE") switch
    {
        null or "" => Environment.GetEnvironmentVariable("CS_HANDOVER") == "1",
        "checked" => false, "handover" or "compact" => true,
        _ => throw new ArgumentException("Unknown CS_SCHEDULE")
    };
    private readonly bool compact = Environment.GetEnvironmentVariable("CS_SCHEDULE") == "compact";
    private readonly Dictionary<MethodDeclarationSyntax,MethodDeclarationSyntax> compactHelpers = [];
    private Phase[] ordered = [], requested = [];

    // Keep an old value in a typed local only for an exact lag and an
    // unguarded producer with the same clock. A short-circuited read of an
    // invalid negative month must still throw *at that use*, never earlier.
    private static int LocalLag(InvocationExpressionSyntax read, Phase producer, Phase consumer)
    {
        if (producer.Table || producer.History is not (1 or 2) ||
            producer.Delay != consumer.Delay || producer.Guard.Length > 0 || producer.Tail < consumer.Tail ||
            read.ArgumentList.Arguments.Single().Expression is not BinaryExpressionSyntax subtract ||
            !subtract.IsKind(SyntaxKind.SubtractExpression) ||
            subtract.Left is not IdentifierNameSyntax { Identifier.ValueText: "month" } ||
            subtract.Right is not LiteralExpressionSyntax literal) return 0;
        return literal.Token.Value switch
        {
            1 or 1L => 1,
            2 or 2L when producer.History == 2 => 2,
            _ => 0
        };
    }

    // The handover emitter also caches nonmonthly helpers. Rebind the
    // original method symbol before substituting a per-site typed cache.
    private int CacheHelpers(StringBuilder source, int first)
    {
        foreach (var method in pure.Where(m => !IsMonthly(m)).OrderBy(m => m.SpanStart))
        {
            if (Semantic.GetDeclaredSymbol(method) is not IMethodSymbol { IsStatic: false }) continue;
            var calls = method.DescendantNodes().OfType<InvocationExpressionSyntax>()
                .Where(c => BoundPower(c) && Semantic.GetEnclosingSymbol(c.SpanStart) is IMethodSymbol { IsStatic: false })
                .ToArray();
            if (calls.Length == 0) continue;
            compactHelpers[method] = method.ReplaceNodes(calls, (_,call) =>
            {
                string field = $"hotPower{first++}";
                source.AppendLine($"private HotPower {field};");
                return call.WithExpression(SyntaxFactory.ParseExpression(field + ".Eval").WithTriviaFrom(call.Expression));
            });
        }
        return first;
    }

    private bool BoundPower(InvocationExpressionSyntax node)
    {
        if (Semantic.GetOperation(node) is not IInvocationOperation op ||
            node.ArgumentList.Arguments.Any(a => a.NameColon is not null)) return false;
        var method = op.TargetMethod;
        return method.IsStatic && method.Name == "Pow" &&
            SymbolEqualityComparer.Default.Equals(method.ContainingType, Semantic.Compilation.GetTypeByMetadataName("System.Math")) &&
            method.ReturnType.SpecialType == SpecialType.System_Double && method.Parameters.Length == 2 &&
            method.Parameters.All(p => p.Type.SpecialType == SpecialType.System_Double);
    }

    public object Append(StringBuilder source, Dictionary<string, MethodDeclarationSyntax> cells,
        (string Cell, long[] Arguments)[] roots, int continuous)
    {
        if (!handover) return AppendChecked(source, cells, roots, continuous);
        var checkedCode = new StringBuilder();
        var plan = AppendChecked(checkedCode, cells, roots, continuous);
        // Keep the checked setup in Run. Split out only the scheduled tick
        // loop so a cold retry starts at tick zero with the same input.
        var wrapper = SyntaxFactory.ParseMemberDeclaration("class Temporary {\n" + checkedCode + "}") as ClassDeclarationSyntax
                      ?? throw new InvalidDataException("Expected a schedule");
        var run = wrapper.Members.OfType<MethodDeclarationSyntax>().Single(m => m.Identifier.ValueText == "Run");
        var body = run.Body!.Statements;
        var tick = body.OfType<ForStatementSyntax>().Single(loop => loop.Declaration?.Variables.First().Identifier.ValueText == "tick");
        if (wrapper.ContainsDiagnostics || body[^2] != tick || body[^1] is not ReturnStatementSyntax ||
            tick.DescendantNodes().OfType<AssignmentExpressionSyntax>().Any(a =>
                a.Left is ElementAccessExpressionSyntax index && index.Expression.ToString() == "output" &&
                !a.IsKind(SyntaxKind.SimpleAssignmentExpression)))
            throw new InvalidDataException("Handover requires a materialized checked projection");
        foreach (var member in wrapper.Members)
            if (member != run) source.AppendLine(member.ToFullString());
        source.AppendLine("""
            public long HandoverRuns, HandoverFallbacks, HandoverFallbackTicks;
            public string? HandoverReason;
            private bool checkedDirty;
            public override long Run(int months,Span<double> output,Span<long> diagnostics) {
            """);
        foreach (var setup in body.Take(body.Count - 2)) source.AppendLine(setup.ToFullString());
        source.AppendLine("""
                HandoverRuns++;
                try { return HotLoop(months,horizon,output,diagnostics); }
                catch (Exception ex) when (ex is ArgumentException or IndexOutOfRangeException or ArithmeticException)
                {
                    // A demanded failure propagates from the checked loop.
                    // Retry the accelerated path on the next policy.
                    HandoverReason ??= ex.GetType().Name + ": " + ex.Message;
                    checkedDirty = true;
                }
                HandoverFallbacks++;
                long start = System.Diagnostics.Stopwatch.GetTimestamp();
                try { return CheckedLoop(months,horizon,output,diagnostics); }
                finally { HandoverFallbackTicks += System.Diagnostics.Stopwatch.GetTimestamp() - start; }
            }
            private long CheckedLoop(int months,long horizon,Span<double> output,Span<long> diagnostics) {
            """);
        source.AppendLine(tick.ToFullString()).AppendLine(body[^1].ToFullString()).AppendLine("}");
        EmitHotLoop(source, continuous);
        return plan;
    }

    // One instance per call site and worker, including across Reset. The
    // prepared runtime compares doubles by value. Bypass both signed zeros
    // and the exceptional domain that it flags differently from Math.Pow.
    private const string PowerCache = """
        private struct HotPower
        {
            private double a,b,value;
            private int flags;
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
            public double Eval(double x,double y)
            {
                if (!(x > 0) || y == 0 || !double.IsFinite(x) || !double.IsFinite(y)) return Math.Pow(x,y);
                int errors = 0;
                var result = Backend.R.PowM(x,y,ref a,ref b,ref value,ref flags,ref errors);
                return errors == 0 ? result : Math.Pow(x,y);
            }
        }
        """;

    private void EmitHotLoop(StringBuilder source, int continuous)
    {
        var phasesById = ordered.OrderBy(p => p.Id).ToArray();
        var bodies = new StringBuilder();
        var storage = new StringBuilder();
        var loops = new StringBuilder();
        var previous = new int[ordered.Length];
        // Straight-through schedules have neither guard holes nor retiming.
        // Leave the mixed checked path in place for more complex graphs.
        bool straight = compact && ordered.All(p => p.Guard.Length == 0 && p.Delay == 0 && p.Tail == 0);
        var remaining = new int[ordered.Length];
        foreach (var edge in ordered.SelectMany(p => p.Reads)) remaining[edge.Phase.Id]++;
        var retained = remaining.ToArray();
        // A speculative bounded scan can reach an unproved future month
        // before its result is demanded. Only hoist the test when the call
        // is the complete condition and its clock is a local identifier.
        // This leaves short-circuit operands and side effects untouched.
        static bool CanDefer(InvocationExpressionSyntax c) =>
            c.HasAnnotations(DynamicRead) && c.Parent is IfStatementSyntax test && test.Condition == c &&
            test.Parent is BlockSyntax && c.ArgumentList.Arguments[0].Expression is IdentifierNameSyntax;
        var scans = ordered.Where(p => p.Table && p.Formula!.DescendantNodes()
            .OfType<InvocationExpressionSyntax>().Any(CanDefer)).ToHashSet();
        // An input defined on a subset of the horizon can fault on an
        // undemanded tick. Protect every input leaf with an explicit throw,
        // including both fixed-key and membership-guarded scenario inputs.
        // Carry the failure across transformations with the same guard.
        var leaves = ordered.Where(p => !straight && p.Reads.Count == 0 &&
            p.Formula!.DescendantNodes().Any(n => n is ThrowStatementSyntax or ThrowExpressionSyntax)).ToHashSet();
        var guarded = leaves.ToHashSet();
        foreach (var phase in ordered)
            if (phase.Reads.Count > 0 && phase.Reads.All(r => guarded.Contains(r.Phase) && phase.Guard == r.Phase.Guard))
                guarded.Add(phase);
        var deferred = guarded.Union(scans).ToHashSet();
        if (scans.Count > 0)
            source.AppendLine("private readonly Exception pendingRead = new ArgumentOutOfRangeException(\"month\",\"Unproved speculative read\");");
        int powers = 0;
        foreach (var phase in ordered)
        {
            int id = phase.Id;
            var formula = (MethodDeclarationSyntax)phase.Formula!;
            if (scans.Contains(phase))
            {
                var conditions = formula.DescendantNodes().OfType<InvocationExpressionSyntax>()
                    .Where(CanDefer).Select(c => (IfStatementSyntax)c.Parent!);
                formula = formula.ReplaceNodes(conditions, (before,after) =>
                {
                    var call = (InvocationExpressionSyntax)before.Condition;
                    var producer = phasesById[int.Parse(call.GetAnnotations(DynamicRead).Single().Data!)];
                    var args = call.ArgumentList.Arguments;
                    string key = args[0].Expression.ToString();
                    string limit = args[1].Expression.ToString();
                    var guard = SyntaxFactory.ParseStatement(
                        $"if ({key} < 0 || {key} >= activeHorizon + {producer.Tail} || {key} > activeMonth + ({limit})) " +
                        $"{{ error{id}[activeMonth] = pendingRead; return default; }}");
                    return SyntaxFactory.Block(guard,after);
                });
            }
            var inputs = new SortedDictionary<int,Phase>();
            var lags = new SortedDictionary<(int Id,int Lag),Phase>();
            var calls = formula.DescendantNodes().OfType<InvocationExpressionSyntax>()
                .Where(c => c.HasAnnotations(FixedRead) || c.HasAnnotations(PowerSite));
            var lowered = formula.ReplaceNodes(calls, (before,after) =>
            {
                if (before.HasAnnotations(PowerSite))
                {
                    string field = $"hotPower{powers++}";
                    source.AppendLine($"private HotPower {field};");
                    return after.WithExpression(SyntaxFactory.ParseExpression(field + ".Eval").WithTriviaFrom(after.Expression));
                }
                var producer = phasesById[int.Parse(before.GetAnnotations(FixedRead).Single().Data!)];
                if (deferred.Contains(producer)) return after;
                // Only an unconditional producer running on the same tick
                // supplies a local. Other reads keep the checked selectors.
                if (producer.Delay == phase.Delay && producer.Guard.Length == 0 && producer.Tail >= phase.Tail &&
                    before.ArgumentList.Arguments.Single().Expression is IdentifierNameSyntax { Identifier.ValueText: "month" })
                {
                    inputs[producer.Id] = producer;
                    remaining[producer.Id]--;
                    retained[producer.Id]--;
                    return SyntaxFactory.IdentifierName($"hotValue{producer.Id}").WithTriviaFrom(after);
                }
                int lag = compact ? LocalLag(before,producer,phase) : 0;
                if (lag > 0)
                {
                    lags[(producer.Id,lag)] = producer;
                    previous[producer.Id] = Math.Max(previous[producer.Id],lag);
                    remaining[producer.Id]--;
                    retained[producer.Id]--;
                    return SyntaxFactory.ParseExpression($"(month >= {lag} ? prior{producer.Id}_{lag} : throw new ArgumentOutOfRangeException(nameof(month)))")
                        .WithTriviaFrom(after);
                }
                if (!producer.Table && producer.History is 1 or 2)
                {
                    remaining[producer.Id]--;
                    return after.WithExpression(SyntaxFactory.IdentifierName($"HotRead{producer.Id}"));
                }
                return after;
            });
            string month = phase.Delay == 0 ? "tick" : $"(tick - {phase.Delay})";
            string type = phase.Method.ReturnType.ToString();
            string current = $"hotValue{id}";
            loops.AppendLine($"{type} {current} = default;");
            var checks = new List<string>();
            if (phase.Delay != 0) checks.Add($"tick >= {phase.Delay}");
            if (phase.Delay + phase.Tail != ordered.Max(p => p.Delay + p.Tail))
                checks.Add($"{month} < horizon + {phase.Tail}");
            if (phase.Guard.Length != 0) checks.Add(phase.Guard);
            if (checks.Count > 0) loops.AppendLine($"if ({string.Join(" && ",checks)})");
            loops.AppendLine("{");
            if (phase.Reads.Any(r => r.Checked)) loops.AppendLine($"activeMonth = {month};");
            if (scans.Contains(phase)) loops.AppendLine($"error{id}[activeMonth] = null;");
            string keys = string.Concat(phase.Keys.Select(key => $", {key}L"));
            string args = string.Concat(inputs.Keys.Select(key => $", hotValue{key}"));
            foreach (var dep in inputs.Values)
                lowered = lowered.AddParameterListParameters(SyntaxFactory.Parameter(SyntaxFactory.Identifier($"hotValue{dep.Id}"))
                    .WithType(dep.Method.ReturnType.WithoutTrivia().WithTrailingTrivia(SyntaxFactory.Space)));
            foreach (var (key,dep) in lags)
            {
                string prior = $"prior{key.Id}_{key.Lag}";
                args += ", " + prior;
                lowered = lowered.AddParameterListParameters(SyntaxFactory.Parameter(SyntaxFactory.Identifier(prior))
                    .WithType(dep.Method.ReturnType.WithoutTrivia().WithTrailingTrivia(SyntaxFactory.Space)));
            }
            // Keep argument conversions and short-circuit evaluation inside
            // the bound method. The JIT can inline small expressions directly.
            if (straight || lowered.Span.Length < 480)
                bodies.AppendLine("[System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]");
            bodies.AppendLine(lowered.WithAttributeLists(default).WithIdentifier(SyntaxFactory.Identifier($"HotStep{id}")).ToFullString());
            if (leaves.Contains(phase)) loops.AppendLine("try {");
            loops.AppendLine($"{current} = HotStep{id}({month}{keys}{args});");
            if (leaves.Contains(phase))
                loops.AppendLine("} catch (Exception ex) when (ex is ArgumentException or IndexOutOfRangeException or ArithmeticException) { deferredFailure = ex; }");
            if (guarded.Contains(phase))
                loops.AppendLine($"{Slot(phase, month, "error")} = deferredFailure; deferredFailure = null;");
            else if (phase.Reads.Any(r => deferred.Contains(r.Phase)))
                loops.AppendLine("if (deferredFailure != null) throw deferredFailure;");
            // Later phases can still discover that this value only has local
            // consumers. Fill the storage decision after lowering every step.
            loops.AppendLine($"/* store {id} */").AppendLine("}");
        }

        if (compact) powers = CacheHelpers(source,powers);
        if (powers>0) source.AppendLine(PowerCache);
        foreach (var phase in ordered)
        {
            int id = phase.Id;
            var writes = new StringBuilder();
            string month = $"(tick - {phase.Delay})";
            if (remaining[id] > 0)
                writes.AppendLine($"{Slot(phase,month,"value")} = hotValue{id};");
            if (retained[id] > remaining[id])
            {
                string type = phase.Method.ReturnType.ToString();
                int capacity = Capacity(phase);
                for (int i=0;i<capacity;i++) storage.AppendLine($"private {type} short{id}_{i};");
                storage.AppendLine($"private ref {type} HotSlot{id}(long month) {{");
                for (int i=0;i<capacity-1;i++)
                    storage.AppendLine($"if ((month & {capacity-1}L) == {i}) return ref short{id}_{i};");
                storage.AppendLine($"return ref short{id}_{capacity-1}; }}");
                string guard = phase.Guard.Length == 0 ? "" : $" || !({phase.Guard})";
                storage.AppendLine($"private {type} HotRead{id}(long month) {{ if (month < 0{guard}) throw new ArgumentOutOfRangeException(nameof(month)); return HotSlot{id}(month); }}");
                writes.AppendLine($"HotSlot{id}({month}) = hotValue{id};");
            }
            loops.Replace($"/* store {id} */",writes.ToString());
        }
        source.Append(storage).Append(bodies);
        const string signature = "private long HotLoop(int months,long horizon,Span<double> output,Span<long> diagnostics) {";
        source.AppendLine(compact ? "private void ClearCheckedFailures() {" : signature);
        source.AppendLine(compact ? "deferredFailure = null;" : "if (checkedDirty) { deferredFailure = null;");
        foreach (var phase in ordered)
            source.AppendLine(phase is { History: 0, Table: false } ?
                $"error{phase.Id} = null;" : $"Array.Clear(error{phase.Id});");
        source.AppendLine("checkedDirty = false; }");
        if (compact)
        {
            source.AppendLine(signature);
            source.AppendLine("if (checkedDirty) ClearCheckedFailures();");
            foreach (var phase in ordered)
                for (int lag = 1; lag <= previous[phase.Id]; lag++)
                    source.AppendLine($"{phase.Method.ReturnType} prior{phase.Id}_{lag} = default;");
        }
        int tail = ordered.Max(p => p.Delay + p.Tail);
        source.AppendLine($"for (long tick = 0; tick < horizon + {tail}; tick++) {{");
        source.Append(loops);
        for (int i=0;i<requested.Length;i++)
        {
            var phase = requested[i];
            string month = $"(tick - {phase.Delay})";
            string value = $"hotValue{phase.Id}";
            if (phase.Method.ReturnType.ToString() == "bool") value = $"({value} ? 1L : 0L)";
            if (i>=continuous && phase.Method.ReturnType.ToString()=="double") value = $"Exact({value})";
            string target = i<continuous ? $"output[{i}*months+(int){month}]" : $"diagnostics[{i-continuous}*months+(int){month}]";
            if (phase.Delay!=0 || tail!=0)
                source.AppendLine($"if (tick >= {phase.Delay} && {month} < horizon)");
            if (deferred.Contains(phase))
                source.AppendLine($"{{ if ({Slot(phase,month,"error")} is {{ }} failure) throw failure; {target} = {value}; }}");
            else source.AppendLine($"{target} = {value};");
        }
        // Shift after *all* readers and stores, including self-recurrences.
        // Initial defaults are unreachable until the lazy lag guard succeeds.
        foreach (var phase in ordered)
        {
            int id = phase.Id;
            if (previous[id] == 2) source.AppendLine($"prior{id}_2 = prior{id}_1;");
            if (previous[id] >= 1) source.AppendLine($"prior{id}_1 = hotValue{id};");
        }
        source.AppendLine("} return PointId(); }");
    }
}
