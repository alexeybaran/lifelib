using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

namespace NativeStudy;

// CPU emission patterned on gpu-pilot/backends/dotnet/gen/Gen/Gen.cs
// (Emit, EmitMonth) and src/Loop.cs (Policy). All clock offsets, keys,
// expressions and report delays come from the Roslyn schedule for this
// revision. No serialized pilot schedule or generated model is imported.
internal sealed partial class ScheduledEmitter
{
    private readonly bool pilotReplay = Environment.GetEnvironmentVariable("CS_PILOT_REPLAY") == "1";
    private const string PilotDemand = "Bound lazy pilot call";
    private readonly List<int> pilotOffsets = [];
    private readonly SortedDictionary<int,int> pilotRings = [];
    private readonly HashSet<MethodDeclarationSyntax> pilotPure = [], pilotLazy = [];
    private readonly Dictionary<MethodDeclarationSyntax,int> pilotFunctions = [];
    private readonly HashSet<MethodDeclarationSyntax> pilotCached = [];
    private int PilotPartSize => ordered.Length > 120 ? 24 : ordered.Length;
    private object PilotDescription() => new
    {
        partSize = PilotPartSize,
        firstFull = ordered.Max(p => p.Delay),
        drain = ordered.Max(p => p.Delay + p.Tail),
        rings = pilotRings,
        prefixScans = pilotScans,
        finiteFunctions = pilotMembers.Keys.Select(m => m.Identifier.ValueText),
        pureFunctions = pilotFunctions.Keys.Select(m => new { name = m.Identifier.ValueText, monthCached = pilotCached.Contains(m) }),
        outputDelays = requested.Select(p => p.Delay)
    };

    // looptool/schedule.py (purity, month_raise) and export_schedule.py
    // (call_pure). Prove against the original Roslyn operations. Acyclicity
    // alone does not exclude mutation, virtual calls or foreign effects.
    // Finite-key membership stays under the scheduled selector guards.
    private void ClassifyPilotFunctions(ClassDeclarationSyntax projection)
    {
        var candidates = projection.Members.OfType<MethodDeclarationSyntax>().Where(m =>
            (m.ParameterList.Parameters.All(p => p.AttributeLists.Count == 0) || HasMemberKey(m)) &&
            Semantic.GetOperation(m) is IMethodBodyOperation body &&
            body.DescendantsAndSelf().All(op => op is not IFieldReferenceOperation field ||
                field.Field.IsConst || field.Field.Name == "PolicyRow" &&
                SymbolEqualityComparer.Default.Equals(field.Field.ContainingType,
                    Semantic.Compilation.GetTypeByMetadataName(typeof(PolicyProjection).FullName!)))).ToArray();
        var proven = RecursiveInline.Prove(Semantic,candidates,wide:true,turbo:true);
        var calls = proven.ToDictionary(m => m, m => m.DescendantNodes().OfType<InvocationExpressionSyntax>()
            .Select(Target).OfType<MethodDeclarationSyntax>().ToArray());
        // Prove excludes a cycle through the root. Also exclude callers
        // reaching *any* recursive component, including keyed recurrences.
        while (proven.RemoveWhere(m => calls[m].Any(child => !proven.Contains(child) ||
            HasMemberKey(child) && !ForwardsMemberKey(m,child))) != 0) { }
        bool MonthGuardedThrow(MethodDeclarationSyntax m)
        {
            var dependent = new HashSet<ISymbol>(SymbolEqualityComparer.Default)
                { Semantic.GetDeclaredSymbol(m.ParameterList.Parameters[0])! };
            bool Depends(ExpressionSyntax expression) =>
                expression.DescendantNodesAndSelf().OfType<IdentifierNameSyntax>().Any(id =>
                    Semantic.GetSymbolInfo(id).Symbol is { } symbol && dependent.Contains(symbol));
            int previous;
            do
            {
                previous = dependent.Count;
                foreach (var v in m.DescendantNodes().OfType<VariableDeclaratorSyntax>())
                    if (v.Initializer != null && Depends(v.Initializer.Value) && Semantic.GetDeclaredSymbol(v) is ILocalSymbol local)
                        dependent.Add(local);
                foreach (var a in m.DescendantNodes().OfType<AssignmentExpressionSyntax>())
                    if (Depends(a.Right) && Semantic.GetSymbolInfo(a.Left).Symbol is ILocalSymbol local)
                        dependent.Add(local);
            } while (dependent.Count != previous);
            return m.DescendantNodes().OfType<ThrowStatementSyntax>().Any(t =>
                t.Ancestors().OfType<IfStatementSyntax>().Any(test => Depends(test.Condition)));
        }
        foreach (var m in proven.Where(IsMonthly))
        {
            pilotPure.Add(m);
            if (MonthGuardedThrow(m)) pilotLazy.Add(m);
        }
        int count;
        do
        {
            count = pilotLazy.Count;
            foreach (var m in pilotPure)
                if (calls[m].Any(pilotLazy.Contains)) pilotLazy.Add(m);
        } while (count != pilotLazy.Count);
    }

    private string? PilotFunction(InvocationExpressionSyntax call,MethodDeclarationSyntax method,int? offset)
    {
        if (!pilotPure.Contains(method) || HasMemberKey(method) || !pilotLazy.Contains(method) && offset is <= 0 ||
            call.Expression is not IdentifierNameSyntax ||
            call.ArgumentList.Arguments.Any(a => a.NameColon != null) ||
            method.ParameterList.Parameters.Any(p => p.Type?.ToString() != "long" || p.Default != null) ||
            method.DescendantTokens().Any(t => t.ValueText == "__pilot") || !IsDirect(method))
            return null;
        if (!pilotFunctions.TryGetValue(method,out int id))
            pilotFunctions.Add(method,id = pilotFunctions.Count);
        if (!pilotLazy.Contains(method) ||
            call.ArgumentList.Arguments[0].Expression is not IdentifierNameSyntax { Identifier.ValueText:"month" })
            return $"PilotPure{id}";
        pilotCached.Add(method);
        return $"PilotCached{id}";
    }

    private static InvocationExpressionSyntax PilotInvocation(InvocationExpressionSyntax call,string name) =>
        call.WithExpression(SyntaxFactory.IdentifierName(name).WithTriviaFrom(call.Expression))
            .AddArgumentListArguments(SyntaxFactory.Argument(SyntaxFactory.IdentifierName("__pilot"))
                .WithRefKindKeyword(SyntaxFactory.Token(SyntaxKind.RefKeyword).WithTrailingTrivia(SyntaxFactory.Space)));

    private void EmitPilotFunctions(StringBuilder source, Dictionary<string,MethodDeclarationSyntax> constants,
        SortedSet<string> used)
    {
        // Rebind calls from pure bodies in function context, never against
        // the current state slots. Only literal reads of this month can hit
        // a last-month cache. Retain the complete key for keyed overloads.
        for (int i=0;i<pilotFunctions.Count;i++)
        {
            var method = pilotFunctions.Single(entry => entry.Value == i).Key;
            var formula = method.ReplaceNodes(method.DescendantNodes().OfType<InvocationExpressionSyntax>(), (old,call) =>
            {
                if (Target(old) is not { } target) return call;
                // The pilot emits the transitive closure of pure callees.
                // Their time argument can differ from the current tick, so
                // reuse only the policy constants, never a monthly slot.
                if (call.Expression is IdentifierNameSyntax id && call.ArgumentList.Arguments.Count == 0 &&
                    constants.TryGetValue(id.Identifier.ValueText,out var invariant) && invariant == target)
                {
                    used.Add(id.Identifier.ValueText);
                    return SyntaxFactory.ParseExpression($"__pilot.k_{id.Identifier.ValueText}").WithTriviaFrom(call);
                }
                return PilotFunction(old,target,null) is { } name ? PilotInvocation(call,name) : call;
            });
            source.AppendLine(formula.WithAttributeLists(default)
                .WithModifiers(SyntaxFactory.TokenList(SyntaxFactory.Token(SyntaxKind.PrivateKeyword).WithTrailingTrivia(SyntaxFactory.Space)))
                .AddParameterListParameters(SyntaxFactory.ParseParameterList("(ref PilotState __pilot)").Parameters.Single())
                .WithIdentifier(SyntaxFactory.Identifier($"PilotPure{i}")).ToFullString());
        }
        foreach (var (method,id) in pilotFunctions.Where(p => pilotCached.Contains(p.Key)))
        {
            string type = method.ReturnType.ToString();
            var keys = method.ParameterList.Parameters.Skip(1).Select(p => p.Identifier.Text).ToArray();
            string args = string.Concat(keys.Select(k => $", {k}"));
            string parameters = string.Concat(keys.Select(k => $", long {k}"));
            string changed = string.Concat(keys.Select((k,i) => $" || __pilot.lk{id}_{i} != {k}"));
            source.AppendLine($"private {type} PilotCached{id}(long month{parameters},ref PilotState __pilot) {{");
            source.AppendLine($"if (month < 0 || __pilot.lt{id} != month{changed}) {{");
            source.AppendLine($"__pilot.lv{id} = PilotPure{id}(month{args},ref __pilot);");
            for (int i=0;i<keys.Length;i++) source.AppendLine($"__pilot.lk{id}_{i} = {keys[i]};");
            source.AppendLine($"__pilot.lt{id} = month; }} return __pilot.lv{id}; }}");
        }
    }

    // Retimed proved the producer is active at this consumer and that the
    // requested month is not in the future. Negative logical months are
    // checked in the original expression, after any short-circuit guards.
    private ExpressionSyntax PilotRead(Phase producer, (int Lag,int Offset) address)
    {
        int id = producer.Id;
        string read = $"__pilot.c{id}";
        if (address.Lag != 0)
        {
            // Reserve a slot beyond the longest lag, including self-reads.
            int size = (int)System.Numerics.BitOperations.RoundUpToPowerOf2((uint)producer.History + 1);
            pilotRings[id] = size;
            read = $"__pilot.r{id}[(int)(month + ({address.Offset})) & {size-1}]";
        }
        if (address.Offset < 0)
            read = $"(month >= {-address.Offset} ? {read} : throw new ArgumentOutOfRangeException(nameof(month)))";
        return SyntaxFactory.ParseExpression(read);
    }

    private static void EmitPilotEntry(StringBuilder source, IEnumerable<StatementSyntax> setup, int continuous)
    {
        source.AppendLine("public long RunPilot(int months,Span<double> totals) {");
        source.AppendLine($"if (totals.Length != checked(months * {continuous})) throw new ArgumentException(nameof(totals));");
        foreach (var statement in setup) source.AppendLine(statement.ToFullString());
        // Direct reductions cannot retry after adding a prefix. A fault
        // aborts the pass; only row materialization may retry CheckedLoop.
        source.AppendLine("""
            HandoverRuns++;
            return HotLoop(months,horizon,totals,Span<long>.Empty,true);
            }
            """);
    }

    private void EmitPilotSchedule(StringBuilder source, int continuous, StringBuilder loops,
        List<(int Start,int Length,string Interior)> guards, Func<StringBuilder,StringBuilder> fill,
        Dictionary<string,MethodDeclarationSyntax> constants, SortedSet<string> used,
        FastReaders? fast, HashSet<Phase> deferred)
    {
        int head = ordered.Max(p => p.Delay);
        int tail = ordered.Max(p => p.Delay + p.Tail);
        EmitPilotFunctions(source,constants,used);
        if (pilotScans.Count > 0) source.AppendLine(PilotPrefix);
        source.AppendLine("private struct PilotState { public long row, length;");
        foreach (int id in pilotScans) source.AppendLine($"public PrefixScan scan{id};");
        foreach (var (method,id) in pilotFunctions.Where(p => pilotCached.Contains(p.Key)))
        {
            source.AppendLine($"public long lt{id}; public {method.ReturnType} lv{id};");
            for (int i=0;i<method.ParameterList.Parameters.Count-1;i++) source.AppendLine($"public long lk{id}_{i};");
        }
        foreach (string key in used)
            source.AppendLine($"public {constants[key].ReturnType} k_{key};");
        foreach (var phase in ordered)
        {
            source.AppendLine($"public {phase.Method.ReturnType} c{phase.Id};");
            if (pilotRings.TryGetValue(phase.Id,out int size))
                source.AppendLine($"public {phase.Method.ReturnType}[] r{phase.Id} = new {phase.Method.ReturnType}[{size}];");
        }
        source.AppendLine("""
            public PilotState() {}
            }
            private PilotState pilotState = new PilotState();
            private void ClearCheckedFailures() {
            deferredFailure = null;
            """);
        foreach (var phase in ordered)
            source.AppendLine(phase is { History: 0, Table: false } ?
                $"error{phase.Id} = null;" : $"Array.Clear(error{phase.Id});");
        source.AppendLine("checkedDirty = false; }");
        source.AppendLine("private void PilotInit(ref PilotState s,long horizon) {");
        source.AppendLine("s.row = PolicyRow; s.length = horizon; if (checkedDirty) ClearCheckedFailures();");
        foreach (int id in pilotScans) source.AppendLine($"s.scan{id} = default;");
        foreach (var method in pilotCached) source.AppendLine($"s.lt{pilotFunctions[method]} = -1;");
        if (fast != null) source.Append(fast.Reset);
        foreach (var key in used) source.AppendLine($"s.k_{key} = {constants[key].Identifier.Text}();");
        // Current values are assigned in order on every tick, including
        // inactive guards. Rings need no clearing: the lag proof and lazy
        // lower-bound checks exclude reads before this policy's first store.
        source.AppendLine("}");
        source.AppendLine($$"""
            private static bool PilotFull(ref PilotState s,long tick) => tick >= {{head}}L && tick < s.length;
            private long HotLoop(int months,long horizon,Span<double> output,Span<long> diagnostics,bool accumulate=false) {
                ref PilotState s = ref pilotState;
                PilotInit(ref s,horizon);
                for (long tick = 0; tick < horizon + {{tail}}L; tick++) {
                    if (PilotFull(ref s,tick)) PilotMonthFast(ref s,tick,months,output,diagnostics,accumulate);
                    else PilotMonth(ref s,tick,months,output,diagnostics,accumulate);
                }
                return PointId();
            }
            """);
        pilotOffsets.Add(loops.Length);
        EmitMonth(false);
        EmitMonth(true);

        void EmitMonth(bool full)
        {
            string name = full ? "PilotMonthFast" : "PilotMonth";
            bool split = ordered.Length > PilotPartSize;
            source.AppendLine($"private void {name}(ref PilotState __pilot,long tick,int months,Span<double> output,Span<long> diagnostics,bool accumulate) {{");
            source.AppendLine("long horizon = __pilot.length;");
            var parts = new StringBuilder();
            for (int first=0;first<ordered.Length;first+=PilotPartSize)
            {
                int start = pilotOffsets[first], end = pilotOffsets[Math.Min(ordered.Length,first+PilotPartSize)];
                var section = new StringBuilder(loops.ToString(start,end-start));
                if (full)
                {
                    // Only remove compiler-created clock predicates. Keep
                    // membership, model guards, scans and delayed errors.
                    foreach (var g in guards.AsEnumerable().Reverse())
                    {
                        if (g.Start < start || g.Start >= end) continue;
                        if (g.Start + g.Length > end) throw new InvalidDataException("Guard crosses a pilot month part");
                        section.Remove(g.Start-start,g.Length).Insert(g.Start-start,g.Interior);
                    }
                }
                if (!split) source.Append(fill(section));
                else
                {
                    string part = name + "Part" + first/PilotPartSize;
                    source.AppendLine($"{part}(ref __pilot,tick,horizon);");
                    parts.AppendLine("[System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]");
                    parts.AppendLine($"private void {part}(ref PilotState __pilot,long tick,long horizon) {{");
                    parts.Append(fill(section)).AppendLine("}");
                }
            }
            source.AppendLine("if (accumulate) {");
            Write(true,full);
            source.AppendLine("} else {");
            Write(false,full);
            source.AppendLine("} }").Append(parts);
        }

        void Write(bool total,bool full)
        {
            for (int i=0;i<(total ? continuous : requested.Length);i++)
            {
                var phase = requested[i];
                string month = $"(tick - {phase.Delay})";
                if (!full) source.AppendLine($"if (tick >= {phase.Delay} && {month} < horizon)");
                source.AppendLine("{");
                if (deferred.Contains(phase))
                    source.AppendLine($"if ({Slot(phase,month,"error")} is {{ }} failure) throw failure;");
                string value = $"__pilot.c{phase.Id}";
                if (phase.Method.ReturnType.ToString() == "bool") value = $"({value} ? 1L : 0L)";
                if (total)
                    source.AppendLine($"output[(int){month}*{continuous}+{i}] += {value};");
                else if (i<continuous)
                    source.AppendLine($"output[{i}*months+(int){month}] = {value};");
                else
                {
                    if (phase.Method.ReturnType.ToString()=="double") value = $"Exact({value})";
                    source.AppendLine($"diagnostics[{i-continuous}*months+(int){month}] = {value};");
                }
                source.AppendLine("}");
            }
        }
    }
}
