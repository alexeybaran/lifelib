using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

namespace NativeStudy;

internal sealed partial class ScheduledEmitter(SemanticModel semanticModel, InputBook book)
{
    private sealed class Phase(int id, MethodDeclarationSyntax method, long[] keys, bool fullWindow)
    {
        public int Id { get; } = id;
        public MethodDeclarationSyntax Method { get; } = method;
        public long[] Keys { get; } = keys;
        public bool FullWindow { get; } = fullWindow;
        public SyntaxNode? Formula { get; set; }
        public List<Read> Reads { get; } = [];
        public int Delay { get; set; }
        public int History { get; set; }
        public int Tail { get; set; }
        public bool Table { get; set; }
        public string Guard { get; set; } = "";
    }

    private sealed record Read(Phase Phase, int Offset, bool Checked, FileLinePositionSpan Site);
    private readonly Dictionary<(MethodDeclarationSyntax Method, string Keys, bool FullWindow), Phase> phases = new();
    private readonly Dictionary<string, long> assumptions = new(StringComparer.Ordinal);
    private readonly HashSet<MethodDeclarationSyntax> pure = [];
    private readonly HashSet<MethodDeclarationSyntax> visiting = [];
    private readonly HashSet<MethodDeclarationSyntax> lifted = [];
    private readonly List<SyntaxNode> helperBodies = [];
    private readonly List<string> selectors = [];
    private readonly Dictionary<MethodDeclarationSyntax, Ordinal> ordinals = [];

    private sealed record Ordinal(int Id, KeyDomain Domain, SyntaxNode Formula);
    private sealed record KeyDomain(long First, long Last, string Count, string At, string Clock);
    private readonly Dictionary<KeyDomain, int> activeSets = [];

    public SyntaxNode PoisonDemandMethods(SyntaxNode source)
    {
        var scheduled = phases.Values.Select(p => p.Method).Concat(ordinals.Keys)
            .Concat(helpers).Where(method => !pure.Contains(method)).Distinct();
        return source.ReplaceNodes(scheduled.Concat(compactHelpers.Keys), (original, current) =>
            compactHelpers.TryGetValue(original, out var cached) ? cached : current.WithExpressionBody(null)
            .WithSemicolonToken(default).WithBody(SyntaxFactory.Block(SyntaxFactory.ParseStatement(
                $"throw new System.InvalidOperationException(\"Demand path reached in scheduled projection: {original.Identifier.ValueText}\");"))));
    }

    private readonly HashSet<MethodDeclarationSyntax> helpers = [];

    private object AppendChecked(StringBuilder source, Dictionary<string, MethodDeclarationSyntax> cells,
        (string Cell, long[] Arguments)[] roots, int continuous)
    {
        if (!IsDirect(cells["proj_len"]) || !IsDirect(cells["point_id"]))
            throw Refuse(cells["proj_len"], "projection length and point ID must have acyclic native implementations");
        if (pilotReplay) ClassifyPilotFunctions((ClassDeclarationSyntax)cells["proj_len"].Parent!);
        var outputs = roots.Select(root => Add(cells[root.Cell], root.Arguments, ContainsWindow(cells[root.Cell]))).ToArray();
        var plan = Order(outputs);
        if (handover) { ordered = plan; requested = outputs; }
        foreach (var phase in plan) EmitPhase(source, phase, book.Months);
        foreach (var body in helperBodies) source.AppendLine(body.ToFullString());
        foreach (var body in pilotMembers.Values) source.AppendLine(body.Code);
        foreach (var selector in selectors) source.AppendLine(selector);
        foreach (var (domain, active) in activeSets)
            source.AppendLine($"private readonly bool[] active{active}=new bool[{domain.Last-domain.First+1}];");
        foreach (var ordinal in ordinals.Values)
        {
            var method = (MethodDeclarationSyntax)ordinal.Formula;
            string type = method.ReturnType.ToString();
            int id = ordinal.Id;
            source.AppendLine($$"""
                private readonly {{type}}[] ordinalValues{{id}} = new {{type}}[{{ordinal.Domain.Last - ordinal.Domain.First + 1}}];
                private readonly Exception?[] ordinalErrors{{id}} = new Exception?[{{ordinal.Domain.Last - ordinal.Domain.First + 1}}];
                private long ordinalCursor{{id}};
                private {{type}} OrdinalRead{{id}}(long key)
                {
                    if (key < {{ordinal.Domain.First}}L || key > {{ordinal.Domain.Last}}L || key >= ordinalCursor{{id}})
                        throw new ArgumentOutOfRangeException(nameof(key), "Outside scheduled ordinal domain");
                    long index = key - {{ordinal.Domain.First}}L;
                    if (ordinalErrors{{id}}[index] is { } failure) throw failure;
                    return ordinalValues{{id}}[index];
                }
                """);
            source.AppendLine(method.ToFullString());
        }
        source.AppendLine("private Exception? deferredFailure; private long activeMonth; private long activeHorizon;");
        source.AppendLine("public override long Run(int months,Span<double> output,Span<long> diagnostics) {");
        foreach (var (member, value) in assumptions)
            source.AppendLine($"if (Assumptions.{member} != {value}L) throw new InvalidDataException(\"Changed scheduled assumption {member}\");");
        source.AppendLine($"var horizon=ProjLen(); if (horizon<0 || horizon>months || horizon>{book.Months}) throw new InvalidDataException(\"Invalid projection length\"); activeHorizon=horizon;");
        foreach (var (domain, active) in activeSets)
        {
            source.AppendLine($$"""
                Array.Clear(active{{active}});
                for (long position = 0, count = {{domain.Count}}(); position < count; position++)
                {
                    long member = {{domain.At}}(position);
                    if (member < {{domain.First}}L || member > {{domain.Last}}L)
                        throw new InvalidDataException("Policy input outside declared finite key axis");
                    active{{active}}[member - {{domain.First}}L] = true;
                }
                """);
        }
        // An explicitly reported key is demanded even when it disappears
        // from the active set. Never expose a stale or default scalar instead.
        foreach (var output in outputs.Where(o => o.Guard.Length > 0).Distinct())
            source.AppendLine($"if (horizon > 0 && !({output.Guard})) throw new InvalidDataException(\"Absent reported key in {output.Method.Identifier}\");");
        foreach (var ordinal in ordinals.Values)
        {
            int id = ordinal.Id;
            string last = ordinal.Domain.Clock.Length == 0 ? $"{ordinal.Domain.Last}L" :
                $"Math.Min({ordinal.Domain.Last}L, {ordinal.Domain.Clock}(horizon + {plan.Max(p => p.Tail)} - 1))";
            source.AppendLine($$"""
                ordinalCursor{{id}} = {{ordinal.Domain.First}}L;
                for (long bound = {{last}}; ordinalCursor{{id}} <= bound; ordinalCursor{{id}}++)
                {
                    long index = ordinalCursor{{id}} - {{ordinal.Domain.First}}L;
                    ordinalErrors{{id}}[index] = null;
                    try { ordinalValues{{id}}[index] = OrdinalStep{{id}}(ordinalCursor{{id}}); }
                    catch (Exception ex) when (ex is ArgumentException or IndexOutOfRangeException or ArithmeticException)
                    { ordinalErrors{{id}}[index] = ex; }
                }
                """);
        }
        source.AppendLine($"for (long tick = 0; tick < horizon + {plan.Max(p => p.Delay + p.Tail)}; tick++) {{");
        foreach (var phase in plan)
        {
            int id = phase.Id;
            string month = $"(tick - {phase.Delay})";
            string keys = string.Concat(phase.Keys.Select(key => $", {key}L"));
            string value = Slot(phase, month, "value");
            string error = Slot(phase, month, "error");
            string guard = phase.Guard.Length > 0 ? " && " + phase.Guard : "";
            source.AppendLine($$"""
                if (tick >= {{phase.Delay}} && {{month}} < horizon + {{phase.Tail}}{{guard}})
                {
                    deferredFailure = null;
                    activeMonth = {{month}};
                    try { {{value}} = Step{{id}}({{month}}{{keys}}); }
                    catch (Exception ex) when (ex is ArgumentException or IndexOutOfRangeException or ArithmeticException)
                    { deferredFailure = ex; }
                    {{error}} = deferredFailure;
                }
                """);
        }
        for (int i = 0; i < outputs.Length; i++)
        {
            var phase = outputs[i];
            string month = $"(tick - {phase.Delay})";
            string value = Slot(phase, month, "value");
            string error = Slot(phase, month, "error");
            string column = i < continuous ? $"output[{i}*months+(int){month}]" : $"diagnostics[{i-continuous}*months+(int){month}]";
            if (phase.Method.ReturnType.ToString() == "bool") value = $"({value} ? 1L : 0L)";
            if (i >= continuous && phase.Method.ReturnType.ToString() == "double") value = $"Exact({value})";
            source.AppendLine($"if (tick >= {phase.Delay} && {month} < horizon) {{ if ({error} is {{ }} failure) throw failure; {column} = {value}; }}");
        }
        source.AppendLine("} return PointId(); }");
        return new {
            mode = "scheduled", assumptions,
            order = plan.Select(phase => new { phase.Id, method = semanticModel.GetDeclaredSymbol(phase.Method)?.ToString(), phase.Keys, phase.Delay, phase.History, phase.Tail, phase.Table, phase.Guard, phase.FullWindow,
                reads = phase.Reads.Select(read => new { producer = read.Phase.Id, read.Offset, read.Checked, site = read.Site.ToString() }) }),
            ordinals = ordinals.Select(pair => new { method = pair.Key.Identifier.ValueText, pair.Value.Domain }),
            pure = pure.Select(m => semanticModel.GetDeclaredSymbol(m)?.ToString()).OrderBy(x => x),
            outputs = outputs.Select(output => output.Id),
        };
    }

    private Phase Add(MethodDeclarationSyntax method, long[] keys, bool fullWindow = false)
    {
        var parameters = method.ParameterList.Parameters;
        if (!IsMonthly(method) || parameters.Count != keys.Length + 1)
            throw Refuse(method, "expected a monthly Cell with fixed Int64 keys");
        var identity = (method, string.Join(",", keys), fullWindow);
        if (phases.TryGetValue(identity, out var existing)) return existing;
        var phase = new Phase(phases.Count, method, keys, fullWindow);
        phases.Add(identity, phase);
        var symbol = semanticModel.GetDeclaredSymbol(method)!;
        var guards = new List<string>();
        for (int i = 0; i < keys.Length; i++)
        {
            if (Domain(symbol.Parameters[i+1]) is not { Count.Length: > 0, At.Length: > 0 } domain) continue;
            if (keys[i] < domain.First || keys[i] > domain.Last) throw Refuse(method, "phase key outside declared finite domain");
            if (!activeSets.TryGetValue(domain, out int index))
            {
                VerifyDomainMethod(method, domain.Count);
                VerifyDomainMethod(method, domain.At);
                index = activeSets.Count;
                activeSets.Add(domain, index);
            }
            guards.Add($"active{index}[{keys[i]-domain.First}]");
        }
        phase.Guard = string.Join(" && ", guards);
        if (method.DescendantNodes().Any(n => n is TryStatementSyntax or AssignmentExpressionSyntax { Left: MemberAccessExpressionSyntax }))
            throw Refuse(method, "exception handlers and member writes in a speculative phase are unsupported");
        phase.Formula = new Rewrite(this, phase, method).Visit(method);
        return phase;
    }

    private bool IsDirect(MethodDeclarationSyntax method)
    {
        if (pure.Contains(method)) return true;
        if (!visiting.Add(method)) return false;
        bool pass = method.DescendantNodes().OfType<InvocationExpressionSyntax>().All(call =>
            Target(call) is not { } target || IsDirect(target));
        visiting.Remove(method);
        if (pass) pure.Add(method);
        return pass;
    }

    private void VerifyDomainMethod(MethodDeclarationSyntax site, string name)
    {
        if (name.Length == 0) return;
        var method = ((ClassDeclarationSyntax)site.Parent!).Members.OfType<MethodDeclarationSyntax>()
            .Single(candidate => candidate.Identifier.ValueText == name);
        if (!IsDirect(method)) throw Refuse(method, "domain method must be acyclic");
    }

    private KeyDomain? Domain(IParameterSymbol parameter)
    {
        var attribute = parameter.GetAttributes().SingleOrDefault(a => a.AttributeClass?.Name == nameof(FiniteKeyAttribute));
        if (attribute is null) return null;
        string reference = (string)attribute.ConstructorArguments[0].Value!;
        var root = semanticModel.SyntaxTree.GetRoot();
        var properties = root.DescendantNodes().OfType<PropertyDeclarationSyntax>().Where(p =>
            p.Parent is ClassDeclarationSyntax { Identifier.ValueText: "ProductAssumptions" } &&
            p.Initializer?.Value is InvocationExpressionSyntax invocation &&
            invocation.ArgumentList.Arguments.SingleOrDefault()?.Expression is LiteralExpressionSyntax literal &&
            literal.Token.ValueText == reference);
        var property = properties.Single();
        long first = (long)attribute.ConstructorArguments[1].Value!;
        long max = book.Assumption<long>(reference);
        int scale = (int)attribute.ConstructorArguments[2].Value!;
        long last = checked(max * scale);
        if (last < first || last - first > 4096) throw Refuse(property, "finite key domain is invalid or too wide");
        assumptions[property.Identifier.ValueText] = max;
        return new(first, last, (string)attribute.ConstructorArguments[3].Value!,
            (string)attribute.ConstructorArguments[4].Value!, (string)attribute.ConstructorArguments[5].Value!);
    }

    private string? AddOrdinal(MethodDeclarationSyntax method)
    {
        if (ordinals.TryGetValue(method, out var existing)) return $"OrdinalRead{existing.Id}";
        if (semanticModel.GetDeclaredSymbol(method) is not IMethodSymbol symbol || symbol.Parameters.Length != 1 ||
            symbol.Parameters[0].Type.SpecialType != SpecialType.System_Int64 || Domain(symbol.Parameters[0]) is not { } domain)
            return null;
        int id = ordinals.Count;
        var formula = (MethodDeclarationSyntax)new OrdinalRewrite(this, method, id).Visit(method)!;
        formula = formula.WithAttributeLists(default).WithIdentifier(SyntaxFactory.Identifier($"OrdinalStep{id}"));
        // An ordinal step can read only a fixed earlier key. A failed
        // predecessor therefore makes this unconditional assignment fail
        // with that exact exception. Carry the original object forward once
        // per slot, and throw only when an actual reader demands that slot.
        if (handover && Environment.GetEnvironmentVariable("CS_PREFIX") == "1")
        {
            var key = method.ParameterList.Parameters.Single().Identifier.ValueText;
            var reads = formula.DescendantNodes().OfType<ExpressionStatementSyntax>()
                .Where(stmt => stmt.Expression is AssignmentExpressionSyntax { Left: IdentifierNameSyntax,
                    Right: InvocationExpressionSyntax { Expression: IdentifierNameSyntax fn } call } assign &&
                    assign.IsKind(SyntaxKind.SimpleAssignmentExpression) && fn.Identifier.ValueText == $"OrdinalRead{id}" &&
                    call.ArgumentList.Arguments.Single().Expression is BinaryExpressionSyntax {
                        Left: IdentifierNameSyntax index, Right: LiteralExpressionSyntax } && index.Identifier.ValueText == key &&
                    !stmt.Ancestors().Any(n => n is TryStatementSyntax or AnonymousFunctionExpressionSyntax or LocalFunctionStatementSyntax));
            formula = formula.ReplaceNodes(reads, (_,stmt) =>
            {
                var call = (InvocationExpressionSyntax)((AssignmentExpressionSyntax)stmt.Expression).Right;
                var previous = call.ArgumentList.Arguments.Single().Expression;
                return SyntaxFactory.ParseStatement($$"""
                    {
                        if (({{previous}}) >= {{domain.First}}L && ({{previous}}) < ordinalCursor{{id}} &&
                            ordinalErrors{{id}}[({{previous}}) - {{domain.First}}L] is { } __priorFailure{{id}})
                        {
                            ordinalErrors{{id}}[ordinalCursor{{id}} - {{domain.First}}L] = __priorFailure{{id}};
                            return default;
                        }
                        {{stmt}}
                    }
                    """).WithTriviaFrom(stmt);
            });
        }
        VerifyDomainMethod(method, domain.Clock);
        ordinals.Add(method, new(id, domain, formula));
        return $"OrdinalRead{id}";
    }

    private sealed class OrdinalRewrite(ScheduledEmitter plan, MethodDeclarationSyntax method, int id) : CSharpSyntaxRewriter
    {
        public override SyntaxNode? VisitInvocationExpression(InvocationExpressionSyntax node)
        {
            if (plan.Target(node) is not { } target) return base.VisitInvocationExpression(node);
            if (target == method)
            {
                var arg = node.ArgumentList.Arguments.Single().Expression;
                if (arg is not BinaryExpressionSyntax { Left: IdentifierNameSyntax key } binary ||
                    key.Identifier.ValueText != method.ParameterList.Parameters.Single().Identifier.ValueText ||
                    !binary.IsKind(SyntaxKind.SubtractExpression) ||
                    plan.Semantic.GetConstantValue(binary.Right).Value is not int distance || distance < 1)
                    throw Refuse(arg, "ordinal recurrence requires a fixed descending key");
                return node.WithExpression(SyntaxFactory.IdentifierName($"OrdinalRead{id}"));
            }
            if (!plan.IsDirect(target)) throw Refuse(node, "ordinal phase calls unscheduled temporal state");
            return base.VisitInvocationExpression(node);
        }
    }

    private string Lift(Phase consumer, MethodDeclarationSyntax method)
    {
        if (!lifted.Add(method)) throw Refuse(method, "a non-month recurrence needs a finite-key schedule");
        helpers.Add(method);
        string name = $"Lift{helperBodies.Count}";
        int index = helperBodies.Count;
        helperBodies.Add(method);
        helperBodies[index] = ((MethodDeclarationSyntax)new Rewrite(this, consumer, method).Visit(method)!)
            .WithAttributeLists(default).WithIdentifier(SyntaxFactory.Identifier(name));
        lifted.Remove(method);
        return name;
    }

    private MethodDeclarationSyntax? Target(InvocationExpressionSyntax invocation)
    {
        if (semanticModel.GetOperation(invocation) is not IInvocationOperation op || op.TargetMethod.ContainingType.Name != "Projection") return null;
        return op.TargetMethod.DeclaringSyntaxReferences.SingleOrDefault()?.GetSyntax() as MethodDeclarationSyntax;
    }

    private static bool ContainsWindow(MethodDeclarationSyntax method) =>
        method.DescendantNodes().OfType<ForStatementSyntax>().Any(loop =>
            loop.Condition is BinaryExpressionSyntax { Right: InvocationExpressionSyntax } compare &&
            compare.IsKind(SyntaxKind.LessThanExpression));

    private static bool IsMonthly(MethodDeclarationSyntax method) =>
        method.ParameterList.Parameters.FirstOrDefault()?.Identifier.ValueText == "month";

    private static InvalidDataException Refuse(SyntaxNode node, string reason) =>
        new($"{node.GetLocation().GetLineSpan()}: {reason}: {node.ToString().Split('\n')[0]}");

    private Phase[] Order(Phase[] outputs)
    {
        // Every edge satisfies consumer.Delay >= producer.Delay + offset.
        for (int pass = 0; ; pass++)
        {
            bool changed = false;
            foreach (var phase in phases.Values)
                foreach (var read in phase.Reads)
                {
                    int needed = checked(read.Phase.Delay + read.Offset);
                    if (phase.Delay >= needed) continue;
                    phase.Delay = needed;
                    changed = true;
                }
            if (!changed) break;
            if (pass >= phases.Count) throw Refuse(phases.Values.First().Method, "positive temporal dependency cycle");
        }
        // A delayed temporary need not be projected through the last
        // logical month if all its readers finish earlier. Every ordinary
        // tick before horizon remains covered. Checked dynamic reads can
        // select any earlier month, so keep their entire prior domain.
        if (pilotReplay)
        {
            foreach (var phase in phases.Values) phase.Tail = -phase.Delay;
            foreach (var output in outputs) output.Tail = 0;
            foreach (var read in phases.Values.SelectMany(p => p.Reads).Where(r => r.Checked))
                read.Phase.Tail = 0;
        }
        for (int pass = 0; ; pass++)
        {
            bool changed = false;
            foreach (var phase in phases.Values)
                foreach (var read in phase.Reads)
                {
                    int needed = checked(phase.Tail + (read.Checked ? 0 : read.Offset));
                    if (read.Phase.Tail >= needed) continue;
                    read.Phase.Tail = needed;
                    changed = true;
                }
            if (!changed) break;
            if (pass >= phases.Count) throw Refuse(phases.Values.First().Method, "unbounded terminal extension");
        }
        var work = new List<Phase>();
        var seen = new HashSet<Phase>();
        var open = new List<Phase>();
        foreach (var phase in phases.Values) Visit(phase);
        return work.ToArray();

        void Visit(Phase phase)
        {
            if (seen.Contains(phase)) return;
            int cycle = open.IndexOf(phase);
            if (cycle >= 0) throw Refuse(phase.Method, "same-tick dependency cycle: " + string.Join(" -> ",
                open.Skip(cycle).Append(phase).Select(p => $"{p.Method.Identifier}({string.Join(",", p.Keys)})")));
            open.Add(phase);
            foreach (var read in phase.Reads)
            {
                int lag = checked(phase.Delay - read.Phase.Delay - read.Offset);
                read.Phase.History = Math.Max(read.Phase.History, lag);
                if (lag == 0) Visit(read.Phase);
            }
            open.RemoveAt(open.Count - 1);
            seen.Add(phase);
            work.Add(phase);
        }
    }

    private static int Capacity(Phase phase, int months = 0) => phase.Table ? months : (int)System.Numerics.BitOperations.RoundUpToPowerOf2(checked((uint)phase.History+1));

    private static string Slot(Phase phase, string month, string storage) =>
        phase.Table ? $"{storage}{phase.Id}[{month}]" : phase.History == 0 ? $"{storage}{phase.Id}" :
            $"{storage}{phase.Id}[(int)({month}) & {Capacity(phase)-1}]";

    private static void EmitPhase(StringBuilder source, Phase phase, int months)
    {
        int id = phase.Id;
        string type = phase.Method.ReturnType.ToString();
        source.AppendLine(phase is { History: 0, Table: false }
            ? $"private {type} value{id}; private Exception? error{id};"
            : $"private readonly {type}[] value{id}=new {type}[{Capacity(phase, months + phase.Tail)}]; private readonly Exception?[] error{id}=new Exception?[{Capacity(phase, months + phase.Tail)}];");
        string guard = phase.Guard.Length == 0 ? "" : $" || !({phase.Guard})";
        source.AppendLine($$"""
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
            private {{type}} Read{{id}}(long month)
            {
                if (month < 0{{guard}}) throw new ArgumentOutOfRangeException(nameof(month));
                deferredFailure ??= {{Slot(phase, "month", "error")}};
                return {{Slot(phase, "month", "value")}};
            }
            """);
        if (phase.Table)
        {
            source.AppendLine($$"""
                private {{type}} CheckedRead{{id}}(long month, int maxOffset)
                {
                    if (month < 0 || month >= activeHorizon + {{phase.Tail}} || month > activeMonth + maxOffset)
                        throw new ArgumentOutOfRangeException(nameof(month), $"Unproved history read for {{phase.Method.Identifier}}: requested {month}, active {activeMonth}, maximum offset {maxOffset}");
                    return Read{{id}}(month);
                }
                """);
        }
        var formula = (MethodDeclarationSyntax)phase.Formula!;
        source.AppendLine(formula.WithAttributeLists(default).WithIdentifier(SyntaxFactory.Identifier($"Step{id}")).ToFullString());
    }

    private sealed class Rewrite(ScheduledEmitter plan, Phase consumer, MethodDeclarationSyntax within) : CSharpSyntaxRewriter
    {
        readonly SemanticModel semantic = plan.Semantic;
        private bool periodEnd;

        public override SyntaxNode? VisitBlock(BlockSyntax node)
        {
            bool inherited = periodEnd;
            var statements = new List<StatementSyntax>();
            foreach (var statement in node.Statements)
            {
                var rewritten = (StatementSyntax)Visit(statement)!;
                statements.Add(rewritten);
                if (Exits(rewritten)) break;
                if (statement is IfStatementSyntax conditional && Exits(conditional.Statement) &&
                    ExcludesOrdinaryMonth(conditional.Condition)) periodEnd = true;
            }
            periodEnd = inherited;
            return node.WithStatements(SyntaxFactory.List(statements));
        }

        private static bool Exits(StatementSyntax statement) => statement switch
        {
            ReturnStatementSyntax or ThrowStatementSyntax or BreakStatementSyntax or ContinueStatementSyntax => true,
            BlockSyntax block => block.Statements.Count > 0 && Exits(block.Statements.Last()),
            IfStatementSyntax { Else: { } other } branch => Exits(branch.Statement) && Exits(other.Statement),
            _ => false,
        };

        public override SyntaxNode? VisitIfStatement(IfStatementSyntax node)
        {
            if (Known(node.Condition) is bool result)
            {
                var branch = result ? node.Statement : node.Else?.Statement;
                return branch is null ? SyntaxFactory.Block() : SyntaxFactory.Block((StatementSyntax)Visit(branch)!);
            }
            return base.VisitIfStatement(node);
        }

        public override SyntaxNode? VisitInvocationExpression(InvocationExpressionSyntax node)
        {
            if (plan.Target(node) is not { } method)
            {
                var visited = base.VisitInvocationExpression(node)!;
                return plan.handover && plan.BoundPower(node) ?
                    visited.WithAdditionalAnnotations(new SyntaxAnnotation(PowerSite)) : visited;
            }
            if (!IsMonthly(method))
            {
                var visited = (InvocationExpressionSyntax)base.VisitInvocationExpression(node)!;
                if (plan.IsDirect(method)) return visited;
                if (node.Expression is not IdentifierNameSyntax) throw Refuse(node, "indirect non-month dispatch");
                return visited.WithExpression(SyntaxFactory.IdentifierName(plan.AddOrdinal(method) ?? plan.Lift(consumer, method)));
            }
            var operation = (IInvocationOperation)semantic.GetOperation(node)!;
            var args = operation.Arguments.OrderBy(a => a.Parameter?.Ordinal).ToArray();
            if (args.Length != method.ParameterList.Parameters.Count || args.Any(a => a.Syntax is not ArgumentSyntax))
                throw Refuse(node, "implicit or expanded Cell argument");
            var time = ((ArgumentSyntax)args[0].Syntax).Expression;
            int? offset = TimeOffset(time);
            if (plan.pilotReplay && offset == 0 && plan.PilotMember(node,method) is { } member)
            {
                var call = (InvocationExpressionSyntax)base.VisitInvocationExpression(node)!;
                return call.WithExpression(SyntaxFactory.IdentifierName(member).WithTriviaFrom(node.Expression));
            }
            if (plan.pilotReplay && plan.PilotFunction(node,method,offset) is { } function)
            {
                var call = (InvocationExpressionSyntax)base.VisitInvocationExpression(node)!;
                // The checked path must continue to call the original pure
                // function, even if a speculative policy initializer failed.
                return call.WithAdditionalAnnotations(new SyntaxAnnotation(PilotDemand,function));
            }
            var keys = args.Skip(1).Select(a => AsLong(Known(((ArgumentSyntax)a.Syntax).Expression))).ToArray();
            var unknown = Enumerable.Range(0, keys.Length).Where(i => keys[i] is null).ToArray();
            var rewrittenTime = (ExpressionSyntax)Visit(time)!;
            bool fullWindow=ContainsWindow(method) && !(offset == 0 && periodEnd) && !ClosingClock(time);
            if (unknown.Length == 0)
            {
                var producer = plan.Add(method, keys.Select(key => key!.Value).ToArray(), fullWindow);
                var read = SyntaxFactory.ParseExpression(ReadAt(producer, rewrittenTime.ToString())).WithTriviaFrom(node);
                if (plan.handover && within == consumer.Method && (offset.HasValue || semantic.GetSymbolInfo(time).Symbol is ILocalSymbol))
                    read = read.WithAdditionalAnnotations(new SyntaxAnnotation(offset.HasValue ? FixedRead : DynamicRead, producer.Id.ToString()));
                return read;
            }
            if (unknown.Length != 1 || plan.Domain(operation.TargetMethod.Parameters[unknown[0] + 1]) is not { } domain)
                throw Refuse(node, "dynamic non-time key needs a finite declared domain");
            int dynamicIndex = unknown[0];
            string name = $"Select{plan.selectors.Count}";
            int index = plan.selectors.Count;
            plan.selectors.Add("");
            var arms = new List<string>();
            for (long key = domain.First; key <= domain.Last; key++)
            {
                keys[dynamicIndex] = key;
                var producer = plan.Add(method, keys.Select(k => k!.Value).ToArray(), fullWindow);
                arms.Add($"{key}L => {ReadAt(producer, "targetMonth")}");
            }
            arms.Add("_ => throw new ArgumentOutOfRangeException(nameof(key), \"Outside scheduled key domain\")");
            plan.selectors[index] = $"private {method.ReturnType} {name}(long targetMonth, long key) => key switch {{ {string.Join(", ", arms)} }};";
            var rewrittenKey = (ExpressionSyntax)Visit(((ArgumentSyntax)args[dynamicIndex + 1].Syntax).Expression)!;
            return SyntaxFactory.ParseExpression($"{name}({rewrittenTime}, {rewrittenKey})").WithTriviaFrom(node);

            string ReadAt(Phase producer, string timeText)
            {
                int upper = offset ?? WindowUpper(time) ?? CandidateUpper(time) ?? (ReferenceEquals(producer, consumer) ? -1 : 0);
                consumer.Reads.Add(new(producer, upper, offset is null, node.GetLocation().GetLineSpan()));
                if (offset.HasValue) return $"Read{producer.Id}({timeText})";
                producer.Table = true;
                return $"CheckedRead{producer.Id}({timeText}, {upper})";
            }
        }

        private bool ExcludesOrdinaryMonth(ExpressionSyntax guard)
        {
            if (guard is BinaryExpressionSyntax or && or.IsKind(SyntaxKind.LogicalOrExpression))
                return ExcludesOrdinaryMonth(or.Left) || ExcludesOrdinaryMonth(or.Right);
            if (guard is not PrefixUnaryExpressionSyntax { Operand: InvocationExpressionSyntax predicate } not ||
                !not.IsKind(SyntaxKind.LogicalNotExpression) || plan.Target(predicate) is not { } target ||
                TimeOffset(predicate.ArgumentList.Arguments.SingleOrDefault()?.Expression ?? guard) != 0 ||
                target.Body?.Statements is not { Count: 1 } statements ||
                statements[0] is not ReturnStatementSyntax { Expression: BinaryExpressionSyntax expression })
                return false;
            return expression.DescendantNodesAndSelf().OfType<BinaryExpressionSyntax>().Any(binary =>
                binary.IsKind(SyntaxKind.EqualsExpression) && binary.Left is InvocationExpressionSyntax call &&
                RemainderPeriod(call) is not null &&
                semantic.GetConstantValue(binary.Right) is { HasValue: true } zero && AsLong(zero.Value) == 0 &&
                call.ArgumentList.Arguments[0].Expression is BinaryExpressionSyntax successor &&
                successor.IsKind(SyntaxKind.AddExpression) &&
                semantic.GetConstantValue(successor.Right) is { HasValue: true } one && AsLong(one.Value) == 1);
        }

        private bool ClosingClock(ExpressionSyntax time)
        {
            if (time is not InvocationExpressionSyntax clock || plan.Target(clock) is not { } target ||
                target.Body?.Statements is not { Count: 1 } statements ||
                statements[0] is not ReturnStatementSyntax { Expression: BinaryExpressionSyntax adjust } ||
                !adjust.IsKind(SyntaxKind.SubtractExpression) || adjust.Right is not InvocationExpressionSyntax rem ||
                RemainderPeriod(rem) is not int period) return false;
            return RelativeUpper(adjust.Left) == period - 1;
        }

        private int? RemainderPeriod(InvocationExpressionSyntax call)
        {
            if (semantic.GetOperation(call) is not IInvocationOperation op || op.TargetMethod.Name != "MonthInPeriod" ||
                op.TargetMethod.ContainingType.Name != nameof(PolicyProjection) ||
                op.Arguments.ElementAtOrDefault(1)?.Value.ConstantValue is not { HasValue: true } value ||
                AsLong(value.Value) is not long period || period is < 1 or > 366) return null;
            return (int)period;
        }

        private int? WindowUpper(ExpressionSyntax time)
        {
            if (!consumer.FullWindow || time is not IdentifierNameSyntax id ||
                semantic.GetSymbolInfo(id).Symbol is not ILocalSymbol local) return null;
            var loop = time.Ancestors().OfType<ForStatementSyntax>().FirstOrDefault(candidate =>
                candidate.Declaration?.Variables.Any(variable =>
                    SymbolEqualityComparer.Default.Equals(semantic.GetDeclaredSymbol(variable), local)) == true);
            if (loop?.Condition is not BinaryExpressionSyntax compare || !compare.IsKind(SyntaxKind.LessThanExpression) ||
                compare.Right is not InvocationExpressionSyntax cap || semantic.GetOperation(cap) is not IInvocationOperation bound ||
                bound.TargetMethod.ContainingType.ToDisplayString() != "System.Math" || bound.TargetMethod.Name != "Min") return null;
            foreach (var arg in cap.ArgumentList.Arguments)
                if (arg.Expression is BinaryExpressionSyntax add && add.IsKind(SyntaxKind.AddExpression) &&
                    AsLong(Known(add.Right)) is long width && width is >= 1 and <= 366)
                    return (int)width - 1;
            return null;
        }

        // A tentative bound inferred from the source expression also receives a direct-read
        // runtime check. The plan never accepts an access beyond its derived order.
        private int? CandidateUpper(ExpressionSyntax expression)
        {
            if (TimeOffset(expression) is int exact) return exact;
            if (expression is IdentifierNameSyntax id && semantic.GetSymbolInfo(id).Symbol is ILocalSymbol local &&
                local.DeclaringSyntaxReferences.SingleOrDefault()?.GetSyntax() is VariableDeclaratorSyntax { Initializer.Value: { } initializer } &&
                !within.DescendantNodes().OfType<AssignmentExpressionSyntax>().Any(a =>
                    SymbolEqualityComparer.Default.Equals(semantic.GetSymbolInfo(a.Left).Symbol, local)))
                return CandidateUpper(initializer);
            if (expression is InvocationExpressionSyntax invocation && plan.Target(invocation) is { } target &&
                target.ParameterList.Parameters.Count == 1 && target.Body?.Statements is { Count: 1 } statements &&
                statements[0] is ReturnStatementSyntax { Expression: { } returned } &&
                invocation.ArgumentList.Arguments is { Count: 1 } arguments && TimeOffset(arguments[0].Expression) is int offset &&
                RelativeUpper(returned) is int upper)
                return checked(offset + upper);
            if (expression is BinaryExpressionSyntax subtract && subtract.IsKind(SyntaxKind.SubtractExpression) &&
                AsLong(Known(subtract.Right)) is long distance && distance > 0) return checked(-(int)distance);
            return null;
        }

        private int? RelativeUpper(ExpressionSyntax expression)
        {
            if (expression is IdentifierNameSyntax { Identifier.ValueText: "month" }) return 0;
            if (expression is not BinaryExpressionSyntax binary || RelativeUpper(binary.Left) is not int left) return null;
            var constant = semantic.GetConstantValue(binary.Right);
            if (constant.HasValue && AsLong(constant.Value) is long right)
                return binary.IsKind(SyntaxKind.AddExpression) ? checked(left + (int)right) :
                    binary.IsKind(SyntaxKind.SubtractExpression) ? checked(left - (int)right) : null;
            if (binary.IsKind(SyntaxKind.SubtractExpression) && binary.Right is InvocationExpressionSyntax call &&
                semantic.GetOperation(call) is IInvocationOperation op && op.TargetMethod.Name == "MonthInPeriod" &&
                op.TargetMethod.ContainingType.Name == nameof(PolicyProjection) &&
                op.Arguments.ElementAtOrDefault(1)?.Value.ConstantValue is { HasValue: true } periodValue &&
                AsLong(periodValue.Value) is long period && period > 0) return left;
            return null;
        }

        private int? TimeOffset(ExpressionSyntax expression)
        {
            if (expression is IdentifierNameSyntax id && id.Identifier.ValueText == "month" &&
                semantic.GetSymbolInfo(id).Symbol is IParameterSymbol) return 0;
            if (expression is ParenthesizedExpressionSyntax parenthesized) return TimeOffset(parenthesized.Expression);
            if (expression is not BinaryExpressionSyntax binary || TimeOffset(binary.Left) is not int left ||
                AsLong(Known(binary.Right)) is not long right) return null;
            if (binary.IsKind(SyntaxKind.AddExpression)) return checked(left + (int)right);
            if (binary.IsKind(SyntaxKind.SubtractExpression)) return checked(left - (int)right);
            return null;
        }

        private static long? AsLong(object? value) => value switch { int i => i, long l => l, _ => null };

        private object? Known(ExpressionSyntax expression)
        {
            var constant = semantic.GetConstantValue(expression);
            if (constant.HasValue) return constant.Value;
            if (expression is ParenthesizedExpressionSyntax parentheses) return Known(parentheses.Expression);
            if (expression is IdentifierNameSyntax && semantic.GetSymbolInfo(expression).Symbol is IParameterSymbol { Ordinal: > 0 } key && within == consumer.Method)
                return consumer.Keys[key.Ordinal - 1];
            if (expression is MemberAccessExpressionSyntax && semantic.GetSymbolInfo(expression).Symbol is IPropertySymbol property &&
                property.ContainingType.Name == "ProductAssumptions" && property.Type.SpecialType == SpecialType.System_Int64 &&
                property.DeclaringSyntaxReferences.SingleOrDefault()?.GetSyntax() is PropertyDeclarationSyntax { Initializer.Value: InvocationExpressionSyntax init } &&
                init.ArgumentList.Arguments.SingleOrDefault()?.Expression is LiteralExpressionSyntax literal)
            {
                long value = plan.bookValue.Assumption<long>(literal.Token.ValueText);
                plan.assumptions[property.Name] = value;
                return value;
            }
            if (expression is not BinaryExpressionSyntax binary) return null;
            var left = Known(binary.Left);
            var right = Known(binary.Right);
            if (AsLong(left) is long a && AsLong(right) is long b)
            {
                if (binary.IsKind(SyntaxKind.EqualsExpression)) return a == b;
                if (binary.IsKind(SyntaxKind.NotEqualsExpression)) return a != b;
            }
            if (binary.IsKind(SyntaxKind.LogicalOrExpression))
                return left is true ? true : left is false ? right as bool? : null;
            if (binary.IsKind(SyntaxKind.LogicalAndExpression))
                return left is false ? false : left is true ? right as bool? : null;
            return null;
        }
    }

    private SemanticModel Semantic => semanticModel;
    private InputBook bookValue => book;
}
