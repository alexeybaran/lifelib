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
    private bool Wide => compact && Environment.GetEnvironmentVariable("CS_WIDE") == "1";
    private const string TurboLag = "Retimed short history";
    private readonly Dictionary<MethodDeclarationSyntax,MethodDeclarationSyntax> compactHelpers = [];
    private Phase[] ordered = [], requested = [];

    // A validated horizon is already materialized in Run. Likewise the
    // non-monthly helpers indexed by a finite key have policy lifetime.
    // Reuse only calls bound uniformly to one proven, non-recursive helper.
    private HashSet<string> EmitPolicyKeys(StringBuilder source, HashSet<MethodDeclarationSyntax> safe)
    {
        var bound = new HashSet<string>(StringComparer.Ordinal);
        var sites = ordered.Select(p => p.Method).Distinct().SelectMany(m =>
            m.DescendantNodes().OfType<InvocationExpressionSyntax>()).Where(c => c.Expression is IdentifierNameSyntax);
        int size = (int)Math.Clamp(activeSets.Keys.Select(axis => Math.Max(axis.Last,axis.Last-axis.First))
            .DefaultIfEmpty(0L).Max(),0,63) + 1;
        foreach (var group in sites.GroupBy(c => ((IdentifierNameSyntax)c.Expression).Identifier.ValueText))
        {
            if (Target(group.First()) is not { } target || !safe.Contains(target) || !pure.Contains(target) ||
                !group.All(call => Target(call) == target)) continue;
            string name = group.Key;
            if (name == "ProjLen" && target.ParameterList.Parameters.Count == 0)
            {
                bound.Add(name);
                continue;
            }
            if (IsMonthly(target) || target.ParameterList.Parameters is not [{ Type: { } param }] ||
                param.ToString() != "long" || group.Any(call => call.ArgumentList.Arguments is not [{ NameColon: null }]) ||
                !activeSets.Keys.Any(domain => domain.At == name) && !group.Any(call =>
                    Semantic.GetSymbolInfo(call.ArgumentList.Arguments[0].Expression).Symbol is IParameterSymbol { Ordinal: > 0 }))
                continue;
            // Direct slots cover only a small prefix. Sparse keys still
            // execute their original formula. Never cache an exception.
            bound.Add(name);
            source.AppendLine($$"""
                private readonly long[] stamp_{{name}} = new long[{{size}}];
                private readonly {{target.ReturnType}}[] cached_{{name}} = new {{target.ReturnType}}[{{size}}];
                [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
                private {{target.ReturnType}} ByKey_{{name}}(long key)
                {
                    if ((ulong)key >= {{size}}UL) return {{target.Identifier}}(key);
                    if (stamp_{{name}}[key] != Epoch)
                    {
                        cached_{{name}}[key] = {{target.Identifier}}(key);
                        stamp_{{name}}[key] = Epoch;
                    }
                    return cached_{{name}}[key];
                }
                """);
        }
        return bound;
    }

    private bool CanMarkInputFailure(Phase phase, HashSet<MethodDeclarationSyntax> safe)
    {
        if (!safe.Contains(phase.Method) || phase.Method.DescendantNodes().Any(n => n is ThrowExpressionSyntax))
            return false;
        var exception = Semantic.Compilation.GetSpecialType(SpecialType.System_Object).ContainingAssembly
            .GetTypeByMetadataName("System.ArgumentException");
        return exception != null && phase.Method.DescendantNodes().OfType<ThrowStatementSyntax>().All(statement =>
            statement.Expression is ObjectCreationExpressionSyntax creation &&
            SymbolEqualityComparer.Default.Equals(Semantic.GetTypeInfo(creation).Type,exception));
    }

    // Like the handover Init constants, these are read once per policy.
    // Restrict the transitive call graph to immutable inputs, the current
    // row, locals and known scalar operations. Opaque calls, loops, explicit
    // faults and mutable state keep the original lazy calls in each step.
    private Dictionary<string,MethodDeclarationSyntax> PolicyConstants()
    {
        var candidates = pure.Where(method =>
            Semantic.GetOperation(method) is IMethodBodyOperation body &&
            body.DescendantsAndSelf().All(op => op is not (ILoopOperation or IThrowOperation) &&
                (op is not IFieldReferenceOperation field || field.Field.IsConst ||
                 field.Field.Name == "PolicyRow" && SymbolEqualityComparer.Default.Equals(field.Field.ContainingType,
                    Semantic.Compilation.GetTypeByMetadataName(typeof(PolicyProjection).FullName!)))));
        var safe = RecursiveInline.Prove(Semantic,candidates,wide:true,turbo:false);
        var constants = new Dictionary<string,MethodDeclarationSyntax>();
        var callers = ordered.Select(p => p.Method);
        if (pilotReplay) callers = callers.Concat(pure.Where(IsMonthly));
        var calls = callers.Distinct().SelectMany(m =>
            m.DescendantNodes().OfType<InvocationExpressionSyntax>()).Where(c =>
                c.Expression is IdentifierNameSyntax && c.ArgumentList.Arguments.Count == 0);
        foreach (var group in calls.GroupBy(c => ((IdentifierNameSyntax)c.Expression).Identifier.ValueText))
        {
            if (Target(group.First()) is not { } target || !safe.Contains(target) ||
                target.ParameterList.Parameters.Count != 0 || !group.All(call => Target(call) == target)) continue;
            constants[group.Key] = target;
        }
        return constants;
    }

    // Transplant each small typed body into a distinct nested scope. Return
    // branches join at the end of the phase, before writes and failure checks.
    // Exclude constructs whose control flow or captures could cross scopes.
    private static bool InlineBody(StringBuilder loops, MethodDeclarationSyntax method, Phase phase,
        string current, string month, List<(int Start,int Length,string Interior)> regions)
    {
        if (method.Body is not { } body || body.Span.Length > 2100 ||
            body.DescendantNodes().Any(node => node is AnonymousFunctionExpressionSyntax or LocalFunctionStatementSyntax
                or QueryExpressionSyntax or TryStatementSyntax or GotoStatementSyntax or LabeledStatementSyntax
                or YieldStatementSyntax or ForStatementSyntax or ForEachStatementSyntax or WhileStatementSyntax
                or DoStatementSyntax or ReturnStatementSyntax { Expression: null })) return false;
        var parameters = phase.Method.ParameterList.Parameters;
        if (parameters.Count != phase.Keys.Length + 1 || parameters.Any(p => p.Type?.ToString() != "long") ||
            phase.Method.DescendantTokens().Any(t => t.IsKind(SyntaxKind.IdentifierToken) &&
                (t.ValueText is "months" or "horizon" or "output" or "diagnostics" or "tick" ||
                 t.ValueText.StartsWith("hotValue",StringComparison.Ordinal) ||
                 t.ValueText.StartsWith("prior",StringComparison.Ordinal)))) return false;
        for (int i = 0; i < parameters.Count; i++)
        {
            string value = i == 0 ? month : $"{phase.Keys[i-1]}L";
            loops.AppendLine($"long {parameters[i].Identifier.Text} = {value};");
        }
        string label = $"finishPhase{phase.Id}";
        string Emit(BlockSyntax code)
        {
            var returns = code.DescendantNodes().OfType<ReturnStatementSyntax>();
            return code.ReplaceNodes(returns, (_,r) =>
                SyntaxFactory.ParseStatement($"{{ {current} = {r.Expression}; goto {label}; }}").WithTriviaFrom(r))
                .ToFullString();
        }
        var guards = body.GetAnnotatedNodes(TurboLag).OfType<ParenthesizedExpressionSyntax>().ToArray();
        int start = loops.Length;
        loops.AppendLine(Emit(body));
        if (guards.Length > 0)
        {
            // Interior starts at max delay + 2. Hence every producer month
            // is nonnegative, even at the largest supported physical lag.
            var fast = body.ReplaceNodes(guards,(_,node) =>
                ((ConditionalExpressionSyntax)node.Expression).WhenTrue.WithTriviaFrom(node));
            regions.Add((start,loops.Length-start,Emit(fast)+"\n"));
        }
        loops.AppendLine($"{label}: ;");
        return true;
    }

    // For a read at month + offset, the physical lag after retiming may
    // differ from the source lag. Only plain integer offsets qualify. The
    // lower bound is still tested lazily at the original call site.
    private static (int Lag,int Offset)? Retimed(InvocationExpressionSyntax read, Phase producer, Phase consumer, int maximum = 2)
    {
        if (producer.Guard.Length > 0 && producer.Guard != consumer.Guard) return null;
        var time = read.ArgumentList.Arguments.Single().Expression;
        int offset = 0;
        if (time is BinaryExpressionSyntax binary &&
            (binary.IsKind(SyntaxKind.AddExpression) || binary.IsKind(SyntaxKind.SubtractExpression)) &&
            binary.Right is LiteralExpressionSyntax literal && literal.Token.Value is int or long)
        {
            long delta = Convert.ToInt64(literal.Token.Value);
            if (delta < 0 || delta > int.MaxValue) return null;
            offset = binary.IsKind(SyntaxKind.AddExpression) ? (int)delta : -(int)delta;
            time = binary.Left;
        }
        if (time is not IdentifierNameSyntax { Identifier.ValueText: "month" } ||
            producer.Tail < (long)consumer.Tail + offset) return null;
        long lag = (long)consumer.Delay - producer.Delay - offset;
        return lag >= 0 && lag <= maximum && producer.History >= lag ? ((int)lag,offset) : null;
    }

    // Inline only a single return into a fresh scope with the same typed
    // formal parameters. Its target remains the declared result type.
    private static bool InlineReturn(StringBuilder loop, MethodDeclarationSyntax method, Phase phase,
        string current, string month)
    {
        if (method.Body is not { Statements: [ReturnStatementSyntax { Expression: { } expression }] } ||
            expression.Span.Length > 300 || expression.DescendantNodesAndSelf().Any(node =>
                node is AnonymousFunctionExpressionSyntax or QueryExpressionSyntax or DeclarationExpressionSyntax
                or VariableDesignationSyntax || node is IdentifierNameSyntax name &&
                name.Identifier.ValueText is "months" or "horizon" or "output" or "diagnostics" or "tick")) return false;
        var parameters = phase.Method.ParameterList.Parameters;
        if (parameters.Count != phase.Keys.Length + 1 || parameters.Any(p => p.Type?.ToString() != "long" ||
            p.Identifier.ValueText is "months" or "horizon" or "output" or "diagnostics" or "tick")) return false;
        for (int i = 0; i < parameters.Count; i++)
        {
            string value = i == 0 ? month : $"{phase.Keys[i-1]}L";
            loop.AppendLine($"long {parameters[i].Identifier.Text} = {value};");
        }
        loop.AppendLine($"{current} = {expression};");
        return true;
    }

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
                .Where(c => (BoundPower(c) || Wide && BoundRate(c)) && Semantic.GetEnclosingSymbol(c.SpanStart) is IMethodSymbol { IsStatic: false })
                .ToArray();
            if (calls.Length == 0) continue;
            compactHelpers[method] = method.ReplaceNodes(calls, (before,call) =>
            {
                if (Wide && BoundRate(before))
                {
                    string cache = $"hotRate{first++}";
                    source.AppendLine($"private HotRate {cache};");
                    return call.WithExpression(SyntaxFactory.ParseExpression(cache + ".Eval").WithTriviaFrom(call.Expression));
                }
                string field = $"hotPower{first++}";
                source.AppendLine($"private HotPower {field};");
                return call.WithExpression(SyntaxFactory.ParseExpression(field + ".Eval").WithTriviaFrom(call.Expression));
            });
        }
        return first;
    }

    private bool BoundRate(InvocationExpressionSyntax node) =>
        node.ArgumentList.Arguments is [{ NameColon: null }] &&
        Semantic.GetOperation(node) is IInvocationOperation op &&
        op.TargetMethod.Name == nameof(PolicyProjection.MonthlyEffectiveRate) &&
        SymbolEqualityComparer.Default.Equals(op.TargetMethod.ContainingType,
            Semantic.Compilation.GetTypeByMetadataName(typeof(PolicyProjection).FullName!));

    private const string RateCache = """
        private struct HotRate
        {
            private long key;
            private bool valid;
            private double result;
            public double Eval(double rate)
            {
                long bits = BitConverter.DoubleToInt64Bits(rate);
                if (valid && bits == key) return result;
                result = PolicyProjection.MonthlyEffectiveRate(rate);
                key = bits;
                valid = true;
                return result;
            }
        }
        """;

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
        if (pilotReplay && (!handover || !Wide))
            throw new InvalidDataException("CS_PILOT_REPLAY requires CS_SCHEDULE=compact and CS_WIDE=1");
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
        if (pilotReplay) EmitPilotEntry(source,body.Take(body.Count - 2),continuous);
        EmitHotLoop(source, continuous);
        if (pilotReplay) return new { schedule = plan, pilot = PilotDescription() };
        return plan;
    }

    // One instance per call site and worker, including across Reset. The
    // prepared runtime compares doubles by value. Bypass both signed zeros
    // and the exceptional domain that it flags differently from Math.Pow.
    // The zero-initialized key is never a successful entry. A nonzero
    // stored base means both arguments passed the domain tests and both
    // are nonzero and finite, so an exact hit can skip those tests.
    private static string PowerCache(bool fast) => $$"""
        private struct HotPower
        {
            private double a,b,value;
            private int flags;
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
            public double Eval(double x,double y)
            {
                {{(fast ? "if (x == a && y == b && a != 0 && flags == 0) return value;" : "")}}
                if (!(x > 0) || y == 0 || !double.IsFinite(x) || !double.IsFinite(y)) return Math.Pow(x,y);
                int errors = 0;
                var result = Backend.R.PowM(x,y,ref a,ref b,ref value,ref flags,ref errors);
                return errors == 0 ? result : Math.Pow(x,y);
            }
        }
        """;

    // Match the handover CPU generator's split for large months. Each
    // method gets an independent JIT inlining budget. Keep single-part
    // temporaries local; only crossing values require a shared typed slot.
    private sealed class MonthPart(int start)
    {
        public int Start { get; } = start;
        public SortedSet<string> Imports { get; } = new(StringComparer.Ordinal);
        public SortedSet<int> Exports { get; } = [];
    }

    // The checked path keeps its original exception slots. On a closed
    // accelerated graph only marked scalar inputs and speculative scans
    // can publish a fault. Keep their validity in value types and never
    // read, clear or write managed exception references on a successful tick.
    private sealed class FastReaders
    {
        private readonly Dictionary<string,string> gates = new(StringComparer.Ordinal);
        private readonly HashSet<string> calls = new(StringComparer.Ordinal);
        public readonly StringBuilder Reset = new();
        public string Gate(Phase phase) => gates.GetValueOrDefault(phase.Guard,phase.Guard);

        public MethodDeclarationSyntax Rewrite(MethodDeclarationSyntax method)
        {
            var sites = method.DescendantNodes().OfType<InvocationExpressionSyntax>().Where(call =>
                call.Expression is IdentifierNameSyntax name && calls.Contains(name.Identifier.ValueText));
            return method.ReplaceNodes(sites,(_,call) => call.WithExpression(
                SyntaxFactory.IdentifierName("Fast" + ((IdentifierNameSyntax)call.Expression).Identifier.ValueText)
                    .WithTriviaFrom(call.Expression)));
        }

        public FastReaders(ScheduledEmitter plan,StringBuilder source,HashSet<Phase> guarded,HashSet<Phase> scans)
        {
            source.AppendLine("private bool fastFault;");
            Reset.AppendLine("fastFault = false;");
            foreach (var (axis,id) in plan.activeSets)
            {
                long n = axis.Last-axis.First+1;
                if (n is < 1 or > 64) continue;
                source.AppendLine($"private ulong hotMask{id};");
                Reset.AppendLine($"hotMask{id} = 0; for (int bit=0;bit<{n};bit++) if (active{id}[bit]) hotMask{id} |= 1UL << bit;");
                for (int i=0;i<n;i++) gates[$"active{id}[{i}]"] = $"(hotMask{id} & {1UL << i}UL) != 0";
            }
            foreach (var phase in plan.ordered)
            {
                calls.Add($"Read{phase.Id}");
                if (phase.Table) calls.Add($"CheckedRead{phase.Id}");
                if (guarded.Contains(phase))
                {
                    // A zero-history producer can be read only on its own
                    // tick. A negative stamp cannot match any valid month.
                    source.AppendLine($"private long failedAt{phase.Id};");
                    Reset.AppendLine($"failedAt{phase.Id} = -1;");
                }
                if (scans.Contains(phase))
                    source.AppendLine($"private readonly bool[] invalid{phase.Id} = new bool[{plan.ScanCapacity(phase)}];");
            }
            for (int i=0;i<plan.selectors.Count;i++) calls.Add($"Select{i}");
        }

        public void Emit(ScheduledEmitter plan,StringBuilder source,int[] remaining,
            HashSet<Phase> guarded,HashSet<Phase> scans)
        {
            const string inline = "[System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]";
            foreach (var phase in plan.ordered)
            {
                int id = phase.Id;
                if (remaining[id] == 0) continue;
                string type = phase.Method.ReturnType.ToString();
                string gate = Gate(phase);
                string inactive = gate.Length == 0 ? "" : $" || !({gate})";
                source.AppendLine(inline).AppendLine($"private {type} FastRead{id}(long month) {{");
                source.AppendLine($"if (month < 0{inactive}) throw new ArgumentOutOfRangeException(nameof(month));");
                if (guarded.Contains(phase)) source.AppendLine($"if (failedAt{id} == month) fastFault = true;");
                if (scans.Contains(phase)) source.AppendLine($"if (invalid{id}[month]) fastFault = true;");
                source.AppendLine($"return {Slot(phase,"month","value")}; }}");
                if (!phase.Table) continue;
                source.AppendLine(inline).AppendLine($"private {type} FastCheckedRead{id}(long month,int maxOffset) {{");
                source.AppendLine($"if (month >= activeHorizon + {phase.Tail} || month > activeMonth + maxOffset) throw new ArgumentOutOfRangeException(nameof(month));");
                source.AppendLine($"return FastRead{id}(month); }}");
            }
            foreach (string text in plan.selectors)
            {
                var selector = (MethodDeclarationSyntax)SyntaxFactory.ParseMemberDeclaration(text)!;
                var fast = Rewrite(selector).WithIdentifier(SyntaxFactory.Identifier("Fast" + selector.Identifier.ValueText));
                source.AppendLine(inline).AppendLine(fast.ToFullString());
            }
        }
    }

    private int ScanCapacity(Phase phase) => Capacity(phase,book.Months + phase.Tail);

    private void EmitHotLoop(StringBuilder source, int continuous)
    {
        var phasesById = ordered.OrderBy(p => p.Id).ToArray();
        var bodies = new StringBuilder();
        var storage = new StringBuilder();
        var loops = new StringBuilder();
        bool wide = Wide;
        bool turbo = wide && Environment.GetEnvironmentVariable("CS_TURBO") == "1";
        bool finite = turbo && activeSets.Count > 0 && Environment.GetEnvironmentVariable("CS_VA22") == "1";
        var constants = turbo ? PolicyConstants() : new Dictionary<string,MethodDeclarationSyntax>();
        var used = new SortedSet<string>(StringComparer.Ordinal);
        int tail = ordered.Max(p => p.Delay + p.Tail);
        int head = checked(ordered.Max(p => p.Delay) + (turbo ? 2 : 0));
        bool split = pilotReplay || wide && (tail > 0 || turbo);
        const int partSize = 24;
        bool partition = !pilotReplay && wide && ordered.Length > 120 &&
            Environment.GetEnvironmentVariable("CS_PARTITION") is "1" or "24";
        var parts = new List<MonthPart>();
        var owners = new Dictionary<int,MonthPart>();
        // Record only the generated clock predicates, never predicates from
        // model code. Interior ticks satisfy every phase's clock bounds.
        var clockGuards = new List<(int Start,int Length,string Interior)>();
        void AppendGuard(string predicate, string membership)
        {
            int start = loops.Length;
            loops.AppendLine($"if ({predicate})");
            if (split) clockGuards.Add((start,loops.Length-start,membership.Length == 0 ? "" : $"if ({membership})\n"));
        }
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
        var safe = finite ? RecursiveInline.Prove(Semantic,pure.Union(leaves.Select(p => p.Method)),wide:true,turbo:true)
            : new HashSet<MethodDeclarationSyntax>();
        var keyCalls = finite ? EmitPolicyKeys(source,safe) : new HashSet<string>();
        var marked = leaves.Where(p => CanMarkInputFailure(p,safe)).ToHashSet();
        if (marked.Count > 0)
            source.AppendLine("private readonly Exception inputFailure = new ArgumentException(\"Speculative input outside domain\");");
        var guarded = leaves.ToHashSet();
        foreach (var phase in ordered)
            if (phase.Reads.Count > 0 && phase.Reads.All(r => guarded.Contains(r.Phase) && phase.Guard == r.Phase.Guard))
                guarded.Add(phase);
        var deferred = guarded.Union(scans).ToHashSet();
        // Lifted helpers can hide reads outside the rewritten methods.
        // Keep the original readers for those graphs or unsupported faults.
        FastReaders? fast = finite && Environment.GetEnvironmentVariable("CS_FAST") == "1" &&
            helperBodies.Count == 0 && leaves.SetEquals(marked) && !requested.Any(deferred.Contains) &&
            guarded.All(p => !p.Table && p.History == 0)
            ? new FastReaders(this,source,guarded,scans) : null;
        if (scans.Count > 0)
            source.AppendLine("private readonly Exception pendingRead = new ArgumentOutOfRangeException(\"month\",\"Unproved speculative read\");");
        int powers = 0;
        foreach (var phase in ordered)
        {
            int id = phase.Id;
            if (pilotReplay) pilotOffsets.Add(loops.Length);
            if (partition)
            {
                if (owners.Count % partSize == 0) parts.Add(new MonthPart(loops.Length));
                owners.Add(id,parts[^1]);
            }
            var formula = (MethodDeclarationSyntax)phase.Formula!;
            if (marked.Contains(phase))
            {
                // Carry a cold marker through the same deferred slots. Only
                // a demanded fault causes the checked loop to re-evaluate
                // the original guard, construct the message and throw.
                formula = formula.ReplaceNodes(formula.DescendantNodes().OfType<ThrowStatementSyntax>(),
                    (_,node) => SyntaxFactory.ParseStatement(fast == null ?
                        "{ deferredFailure = inputFailure; return default; }" : "{ fastFault = true; return default; }")
                        .WithTriviaFrom(node));
            }
            if (keyCalls.Count > 0)
            {
                var sites = formula.DescendantNodes().OfType<InvocationExpressionSyntax>().Where(call =>
                    call.Expression is IdentifierNameSyntax name && keyCalls.Contains(name.Identifier.ValueText));
                formula = formula.ReplaceNodes(sites,(_,call) =>
                {
                    string name = ((IdentifierNameSyntax)call.Expression).Identifier.ValueText;
                    if (name == "ProjLen") return SyntaxFactory.IdentifierName("activeHorizon").WithTriviaFrom(call);
                    return call.WithExpression(SyntaxFactory.IdentifierName($"ByKey_{name}").WithTriviaFrom(call.Expression));
                });
            }
            if (scans.Contains(phase))
            {
                if (pilotReplay && fast != null)
                    formula = PrefixWindow(phase,formula,phasesById,deferred);
                var conditions = formula.DescendantNodes().OfType<InvocationExpressionSyntax>()
                    .Where(CanDefer).Select(c => (IfStatementSyntax)c.Parent!);
                formula = formula.ReplaceNodes(conditions, (before,after) =>
                {
                    var call = (InvocationExpressionSyntax)before.Condition;
                    var producer = phasesById[int.Parse(call.GetAnnotations(DynamicRead).Single().Data!)];
                    var args = call.ArgumentList.Arguments;
                    string key = args[0].Expression.ToString();
                    string limit = args[1].Expression.ToString();
                    string failed = fast == null ? $"error{id}[activeMonth] = pendingRead;" : $"invalid{id}[activeMonth] = true;";
                    var guard = SyntaxFactory.ParseStatement(
                        $"if ({key} < 0 || {key} >= activeHorizon + {producer.Tail} || {key} > activeMonth + ({limit})) " +
                        $"{{ {failed} return default; }}");
                    // This is the identical bound already checked above;
                    // retain Read's key membership and deferred-error logic.
                    if (finite) after = after.WithCondition(SyntaxFactory.ParseExpression($"Read{producer.Id}({key})"));
                    return SyntaxFactory.Block(guard,after);
                });
            }
            var inputs = new SortedDictionary<int,Phase>();
            var lags = new SortedDictionary<(int Id,int Lag),Phase>();
            var calls = formula.DescendantNodes().OfType<InvocationExpressionSyntax>()
                .Where(c => c.HasAnnotations(FixedRead) || c.HasAnnotations(PowerSite) ||
                    pilotReplay && c.HasAnnotations(PilotDemand));
            var lowered = formula.ReplaceNodes(calls, (before,after) =>
            {
                if (before.HasAnnotations(PilotDemand))
                    return PilotInvocation(after,before.GetAnnotations(PilotDemand).Single().Data!);
                if (before.HasAnnotations(PowerSite))
                {
                    string field = $"hotPower{powers++}";
                    source.AppendLine($"private HotPower {field};");
                    return after.WithExpression(SyntaxFactory.ParseExpression(field + ".Eval").WithTriviaFrom(after.Expression));
                }
                var producer = phasesById[int.Parse(before.GetAnnotations(FixedRead).Single().Data!)];
                if (deferred.Contains(producer)) return after;
                if (pilotReplay)
                {
                    if (Retimed(before,producer,phase,63) is not { } address) return after;
                    remaining[producer.Id]--;
                    retained[producer.Id]--;
                    return PilotRead(producer,address).WithTriviaFrom(after);
                }
                if (wide && Retimed(before,producer,phase) is { } exact)
                {
                    string value;
                    if (exact.Lag == 0)
                    {
                        inputs[producer.Id] = producer;
                        value = $"hotValue{producer.Id}";
                    }
                    else
                    {
                        lags[(producer.Id,exact.Lag)] = producer;
                        previous[producer.Id] = Math.Max(previous[producer.Id],exact.Lag);
                        value = $"prior{producer.Id}_{exact.Lag}";
                    }
                    remaining[producer.Id]--;
                    retained[producer.Id]--;
                    if (exact.Offset < 0)
                        value = $"(month >= {-exact.Offset} ? {value} : throw new ArgumentOutOfRangeException(nameof(month)))";
                    var exactValue = SyntaxFactory.ParseExpression(value).WithTriviaFrom(after);
                    return turbo && exact.Offset < 0 ?
                        exactValue.WithAdditionalAnnotations(new SyntaxAnnotation(TurboLag)) : exactValue;
                }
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
            if (partition)
            {
                foreach (int producer in inputs.Keys)
                    if (owners[producer] != parts[^1])
                    {
                        owners[producer].Exports.Add(producer);
                        parts[^1].Imports.Add($"hotValue{producer}");
                    }
                foreach (var key in lags.Keys) parts[^1].Imports.Add($"prior{key.Id}_{key.Lag}");
            }
            string month = phase.Delay == 0 ? "tick" : $"(tick - {phase.Delay})";
            string type = phase.Method.ReturnType.ToString();
            string current = $"hotValue{id}";
            loops.AppendLine($"{type} {current} = default;");
            var checks = new List<string>();
            if (phase.Delay != 0) checks.Add($"tick >= {phase.Delay}");
            if (phase.Delay + phase.Tail != tail)
                checks.Add($"{month} < horizon + {phase.Tail}");
            string membership = fast?.Gate(phase) ?? phase.Guard;
            if (membership.Length != 0) checks.Add(membership);
            if (checks.Count > 0) AppendGuard(string.Join(" && ",checks),membership);
            loops.AppendLine("{");
            if (phase.Reads.Any(r => r.Checked)) loops.AppendLine($"activeMonth = {month};");
            if (scans.Contains(phase)) loops.AppendLine(fast == null ?
                $"error{id}[activeMonth] = null;" : $"invalid{id}[activeMonth] = false;");
            string keys = string.Concat(phase.Keys.Select(key => $", {key}L"));
            string args = string.Concat(inputs.Keys.Select(key => $", hotValue{key}"));
            if (pilotReplay)
            {
                lowered = lowered.WithModifiers(SyntaxFactory.TokenList(SyntaxFactory.Token(SyntaxKind.PrivateKeyword)
                    .WithTrailingTrivia(SyntaxFactory.Space)));
                lowered = lowered.AddParameterListParameters(SyntaxFactory.ParseParameterList("(ref PilotState __pilot)").Parameters.Single());
                args = ", ref __pilot";
            }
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
            bool protect = leaves.Contains(phase) && !marked.Contains(phase);
            if (turbo && !protect)
            {
                var invariantCalls = lowered.DescendantNodes().OfType<InvocationExpressionSyntax>()
                    .Where(c => c.ArgumentList.Arguments.Count == 0 &&
                        c.Expression is IdentifierNameSyntax name && constants.ContainsKey(name.Identifier.ValueText));
                lowered = lowered.ReplaceNodes(invariantCalls, (_,call) =>
                {
                    string name = ((IdentifierNameSyntax)call.Expression).Identifier.ValueText;
                    used.Add(name);
                    if (pilotReplay) return SyntaxFactory.ParseExpression($"__pilot.k_{name}").WithTriviaFrom(call);
                    return SyntaxFactory.IdentifierName($"policyConstant_{name}").WithTriviaFrom(call);
                });
            }
            if (fast != null) lowered = fast.Rewrite(lowered);
            if (pilotReplay || !wide || protect || !(turbo && InlineBody(loops,lowered,phase,current,month,clockGuards) ||
                InlineReturn(loops,lowered,phase,current,month)))
            {
                if (pilotReplay ? ordered.Length > 120 : partition || straight || lowered.Span.Length < 480)
                    bodies.AppendLine("[System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]");
                bodies.AppendLine(lowered.WithAttributeLists(default).WithIdentifier(SyntaxFactory.Identifier($"HotStep{id}")).ToFullString());
                const string handler = "catch (Exception ex) when (ex is ArgumentException or IndexOutOfRangeException or ArithmeticException)";
                if (wide && protect)
                {
                    // Leaf inputs have no phase arguments. Keep EH out of
                    // the large loop, deferring exactly the same exceptions.
                    string stateArg = pilotReplay ? ", ref pilotState" : "";
                    bodies.AppendLine($"private {type} Protected{id}(long month) {{ try {{ return HotStep{id}(month{keys}{stateArg}); }} {handler} {{ deferredFailure = ex; return default; }} }}");
                    loops.AppendLine($"{current} = Protected{id}({month});");
                }
                else
                {
                    if (protect) loops.AppendLine("try {");
                    loops.AppendLine($"{current} = HotStep{id}({month}{keys}{args});");
                    if (protect) loops.AppendLine($"}} {handler} {{ deferredFailure = ex; }}");
                }
            }
            if (guarded.Contains(phase))
                loops.AppendLine(fast == null ? $"{Slot(phase, month, "error")} = deferredFailure; deferredFailure = null;" :
                    $"if (fastFault) {{ failedAt{id} = {month}; fastFault = false; }}");
            else if (phase.Reads.Any(r => deferred.Contains(r.Phase)))
                loops.AppendLine(fast == null ? "if (deferredFailure != null) throw deferredFailure;" :
                    "if (fastFault) throw new ArgumentException(\"Demanded deferred input\");");
            // Later phases can still discover that this value only has local
            // consumers. Fill the storage decision after lowering every step.
            loops.AppendLine($"/* store {id} */").AppendLine("}");
            if (pilotReplay) loops.AppendLine($"__pilot.c{id} = hotValue{id};");
        }

        int outputStart = loops.Length;
        fast?.Emit(this,source,remaining,guarded,scans);
        if (compact) powers = CacheHelpers(source,powers);
        if (wide) source.AppendLine(RateCache);
        if (powers>0) source.AppendLine(PowerCache(fast != null));
        var stores = new string[ordered.Length];
        foreach (var phase in ordered)
        {
            int id = phase.Id;
            var writes = new StringBuilder();
            string month = $"(tick - {phase.Delay})";
            if (pilotRings.TryGetValue(id,out var ring))
                writes.AppendLine($"__pilot.r{id}[(int){month} & {ring-1}] = hotValue{id};");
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
            stores[id] = writes.ToString();
        }
        StringBuilder FillStores(StringBuilder text)
        {
            foreach (var phase in ordered)
                text.Replace($"/* store {phase.Id} */",stores[phase.Id]);
            return text;
        }
        source.Append(storage).Append(bodies);
        if (pilotReplay)
        {
            EmitPilotSchedule(source,continuous,loops,clockGuards,FillStores,constants,used,fast,deferred);
            return;
        }
        var aliases = new Dictionary<string,string>();
        var stateReset = new StringBuilder();
        if (partition)
        {
            foreach (var root in requested) owners[root.Id].Exports.Add(root.Id);
            source.AppendLine("private struct MonthState {");
            foreach (var phase in ordered)
            {
                int id = phase.Id;
                if (previous[id] > 0) owners[id].Exports.Add(id);
                if (owners[id].Exports.Contains(id))
                    source.AppendLine($"public {phase.Method.ReturnType} hotValue{id};");
                // All imports happen before the part publishes any exports.
                // If no later part consumes yesterday's value, that same
                // slot is the previous value until this part completes.
                string first = $"prior{id}_1";
                if (fast != null && previous[id] == 1 &&
                    !parts.Any(p => p.Start > owners[id].Start && p.Imports.Contains(first)))
                {
                    aliases[first] = $"hotValue{id}";
                    stateReset.AppendLine($"__monthState.hotValue{id} = default;");
                    continue;
                }
                for (int lag = 1; lag <= previous[id]; lag++)
                {
                    source.AppendLine($"public {phase.Method.ReturnType} prior{id}_{lag};");
                    stateReset.AppendLine($"__monthState.prior{id}_{lag} = default;");
                }
            }
            source.AppendLine("}");
            if (fast != null) source.AppendLine("private MonthState policyState;");
        }
        foreach (var name in used)
            source.AppendLine($"private {constants[name].ReturnType} policyConstant_{name};");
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
            if (fast != null) source.Append(fast.Reset);
            foreach (var name in used)
                source.AppendLine($"policyConstant_{name} = {constants[name].Identifier.Text}();");
            // Current values are published even on inactive phases (their
            // locals start at default). Only lagged reads cross tick zero.
            if (partition && fast != null)
                source.AppendLine("ref MonthState __monthState = ref policyState;").Append(stateReset);
            else if (partition) source.AppendLine("MonthState __monthState = default;");
            else foreach (var phase in ordered)
                for (int lag = 1; lag <= previous[phase.Id]; lag++)
                    source.AppendLine($"{phase.Method.ReturnType} prior{phase.Id}_{lag} = default;");
        }
        source.AppendLine($"for (long tick = 0; tick < horizon + {tail}; tick++) {{");
        var shifts = new StringBuilder();
        var arguments = new StringBuilder();
        var parameters = new StringBuilder();
        string state = partition ? "__monthState." : "";
        if (partition)
        {
            arguments.Append(", ref __monthState");
            parameters.Append(", ref MonthState __monthState");
        }
        foreach (var phase in ordered)
        {
            int id = phase.Id;
            for (int lag = previous[id]; lag >= 1; lag--)
            {
                string prior = $"prior{id}_{lag}";
                if (aliases.ContainsKey(prior)) continue;
                if (!partition)
                {
                    arguments.Append($", ref {prior}");
                    parameters.Append($", ref {phase.Method.ReturnType} {prior}");
                }
                shifts.AppendLine($"{state}{prior} = {state}" + (lag == 2 ? $"prior{id}_1;" : $"hotValue{id};"));
            }
        }
        if (split)
            source.AppendLine($"if (tick < {head} || tick >= horizon) {{ BoundaryTick(tick,months,horizon,output,diagnostics{arguments}); continue; }}");
        for (int i=0;i<requested.Length;i++)
        {
            var phase = requested[i];
            string month = $"(tick - {phase.Delay})";
            string value = $"{state}hotValue{phase.Id}";
            if (phase.Method.ReturnType.ToString() == "bool") value = $"({value} ? 1L : 0L)";
            if (i>=continuous && phase.Method.ReturnType.ToString()=="double") value = $"Exact({value})";
            string target = i<continuous ? $"output[{i}*months+(int){month}]" : $"diagnostics[{i-continuous}*months+(int){month}]";
            if (phase.Delay!=0 || tail!=0)
                AppendGuard($"tick >= {phase.Delay} && {month} < horizon","");
            if (deferred.Contains(phase))
                loops.AppendLine($"{{ if ({Slot(phase,month,"error")} is {{ }} failure) throw failure; {target} = {value}; }}");
            else loops.AppendLine($"{target} = {value};");
        }
        // Shift after *all* readers and stores, including self-recurrences.
        // Initial defaults are unreachable until the lazy lag guard succeeds.
        loops.Append(shifts);
        if (partition)
        {
            // Cut only between completed phases, before replacing store
            // placeholders or specializing the recorded clock guards. Both
            // versions use the identical sequence of inputs and writes.
            StringBuilder Segment(int start,int end,bool interior)
            {
                var text = new StringBuilder(loops.ToString(start,end-start));
                if (interior)
                    foreach (var guard in clockGuards.AsEnumerable().Reverse())
                        if (guard.Start >= start && guard.Start < end)
                        {
                            if (guard.Start + guard.Length > end)
                                throw new InvalidDataException("A scheduled guard spans month parts");
                            text.Remove(guard.Start-start,guard.Length).Insert(guard.Start-start,guard.Interior);
                        }
                return FillStores(text);
            }
            var methods = new StringBuilder();
            void EmitParts(bool interior)
            {
                string prefix = interior ? "MonthFastPart" : "MonthPart";
                for (int i = 0; i < parts.Count; i++)
                {
                    var part = parts[i];
                    int end = i+1 == parts.Count ? outputStart : parts[i+1].Start;
                    source.AppendLine($"{prefix}{i}(tick,horizon,ref __monthState);");
                    methods.AppendLine("[System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]");
                    methods.AppendLine($"private void {prefix}{i}(long tick,long horizon,ref MonthState __monthState) {{");
                    foreach (string input in part.Imports)
                        methods.AppendLine($"var {input} = __monthState.{aliases.GetValueOrDefault(input,input)};");
                    methods.Append(Segment(part.Start,end,interior));
                    foreach (int id in part.Exports) methods.AppendLine($"__monthState.hotValue{id} = hotValue{id};");
                    methods.AppendLine("}");
                }
                source.Append(Segment(outputStart,loops.Length,interior));
            }
            EmitParts(true);
            source.AppendLine("} return PointId(); }");
            if (split)
            {
                source.AppendLine($"private void BoundaryTick(long tick,int months,long horizon,Span<double> output,Span<long> diagnostics{parameters}) {{");
                EmitParts(false);
                source.AppendLine("}");
            }
            source.Append(methods);
        }
        else if (split)
        {
            var boundary = new StringBuilder(loops.ToString());
            foreach (var guard in clockGuards.AsEnumerable().Reverse())
                loops.Remove(guard.Start,guard.Length).Insert(guard.Start,guard.Interior);
            source.Append(FillStores(loops)).AppendLine("} return PointId(); }");
            source.AppendLine($"private void BoundaryTick(long tick,int months,long horizon,Span<double> output,Span<long> diagnostics{parameters}) {{");
            source.Append(FillStores(boundary)).AppendLine("}");
        }
        else source.Append(FillStores(loops)).AppendLine("} return PointId(); }");
    }
}
