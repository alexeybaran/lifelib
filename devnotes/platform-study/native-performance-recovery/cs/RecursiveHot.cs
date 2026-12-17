using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

namespace NativeStudy;

internal sealed partial class ScheduledEmitter
{
    // Both native paths use the same domain guards around the pinned PowM.
    internal static string RecursivePowerCache => PowerCache(false);
    internal static string RecursiveRateCache => RateCache;
}

internal static class RecursiveHot
{
    public static bool Enabled(string cache) =>
        cache == "dense" && Environment.GetEnvironmentVariable("CS_HANDOVER") == "1" &&
        Environment.GetEnvironmentVariable("CS_HANDOVER_HOT") == "1";

    // Match System.Math by symbol, never the source spelling of a user's helper.
    // Unchanged arguments retain C#'s lazy evaluation and left-to-right order.
    private static bool IsPower(SemanticModel model, InvocationExpressionSyntax call)
    {
        if (call.ArgumentList.Arguments.Any(a => a.NameColon is not null) ||
            call.Ancestors().Any(n => n is AnonymousFunctionExpressionSyntax or LocalFunctionStatementSyntax) ||
            model.GetOperation(call) is not IInvocationOperation op) return false;
        var target = op.TargetMethod;
        return target.Name == "Pow" && target.IsStatic && target.Parameters.Length == 2 &&
            SymbolEqualityComparer.Default.Equals(target.ContainingType, model.Compilation.GetTypeByMetadataName("System.Math")) &&
            target.ReturnType.SpecialType == SpecialType.System_Double &&
            target.Parameters.All(p => p.Type.SpecialType == SpecialType.System_Double);
    }

    public static SyntaxNode Prepare(SyntaxNode ast, SemanticModel model,
        Dictionary<string,MethodDeclarationSyntax> cells, Dictionary<MethodDeclarationSyntax,int> sizes,
        StringBuilder source, List<object> layout, HashSet<MethodDeclarationSyntax>? safe,
        HashSet<MethodDeclarationSyntax>? direct, bool turbo)
    {
        var slots = new StringBuilder();
        var reset = new StringBuilder();
        var sites = new Dictionary<SyntaxNode, string>();
        bool powers = false, rates = false;
        var runtime = turbo ? model.Compilation.GetTypeByMetadataName(typeof(PolicyProjection).FullName!) : null;
        if (runtime?.ContainingAssembly.Identity.Name != typeof(PolicyProjection).Assembly.GetName().Name)
            runtime = null;
        if (direct?.Count > 0)
            source.AppendLine("private struct WideMemo<T> { public long Epoch; public T Value; }");
        foreach (var method in cells.Values)
        {
            string name = method.Identifier.Text;
            var parameters = method.ParameterList.Parameters;
            bool typed = RecursiveEmitter.SupportsToolkit(method);
            bool current = typed && parameters.Count == 1 && parameters[0].Identifier.Text == "month"
                && sizes.GetValueOrDefault(method) == 1;
            if (parameters.Count == 0 || current)
                slots.AppendLine($"public int key{name};");
            // Direct slots expire automatically when the policy epoch advances.
            else if (typed && direct?.Contains(method) != true)
            {
                if (safe?.Contains(method) == true)
                {
                    reset.AppendLine($"native{name}.Reset();");
                    if (method.ReturnType.ToString() != "bool") reset.AppendLine($"reserved{name}?.Clear();");
                }
                else reset.AppendLine($"native{name}.Reset(); guard{name}.Reset(Epoch);");
            }
            if (method.Modifiers.Any(SyntaxKind.StaticKeyword)) continue;
            foreach (var call in method.DescendantNodes().OfType<InvocationExpressionSyntax>())
            {
                bool power = IsPower(model, call);
                if (!power && !(runtime is not null &&
                    call.ArgumentList.Arguments is [{ NameColon: null }] &&
                    !call.Ancestors().Any(n => n is AnonymousFunctionExpressionSyntax or LocalFunctionStatementSyntax) &&
                    model.GetOperation(call) is IInvocationOperation op &&
                    op.TargetMethod.Name == nameof(PolicyProjection.MonthlyEffectiveRate) &&
                    SymbolEqualityComparer.Default.Equals(op.TargetMethod.ContainingType, runtime))) continue;
                powers |= power;
                rates |= !power;
                string site = (power ? "__pow" : "__rate") + sites.Count;
                sites.Add(call, site);
                source.AppendLine($"private {(power ? "HotPower" : "HotRate")} {site};");
            }
        }
        // The layout is generated once. A policy switch bulk-clears the
        // scalar and current keys, leaving their inaccessible payloads alone.
        source.AppendLine($$"""
            private struct PolicyKeys { {{slots}} }
            private PolicyKeys __keys;
            protected override void ResetCaches()
            {
                __keys = default;
                {{reset}}
            }
            """);
        if (powers) source.AppendLine(ScheduledEmitter.RecursivePowerCache);
        if (rates) source.AppendLine(ScheduledEmitter.RecursiveRateCache);
        var targets = cells.Values.Cast<SyntaxNode>().Concat(sites.Keys);
        return ast.ReplaceNodes(targets, (original, updated) =>
        {
            if (updated is MethodDeclarationSyntax m)
                return m.WithAttributeLists(default).WithIdentifier(SyntaxFactory.Identifier("Compute" + m.Identifier.Text));
            var call = (InvocationExpressionSyntax)updated;
            return call.WithExpression(SyntaxFactory.ParseExpression("this." + sites[original] + ".Eval")
                .WithTriviaFrom(call.Expression));
        });
    }

    // Zero denotes an empty slot. Positive tags denote completed values,
    // negative tags an active fill. month+1 fits after the horizon check.
    public static void Slot(StringBuilder source, MethodDeclarationSyntax method,
        string label, int months, List<object> layout, string hit, string miss, bool inlineSafe)
    {
        bool current = method.ParameterList.Parameters.Count == 1;
        string type = method.ReturnType.ToString(), name = method.Identifier.Text;
        string args = current ? "month" : "";
        string tag = current ? "((int)month + 1)" : "1";
        string check = current ? $"if ((ulong)month >= {months}UL) return Sparse{name}(month);" : "";
        string nested = current ? $"if (__keys.key{name} < 0) return Sparse{name}(month);" : "";
        string cycle = SymbolDisplay.FormatLiteral("Cycle at " + label, true);
        layout.Add(new { label, type, storage = current ? "current-with-exact-overflow" : "scalar",
                         slots = 1, reset = "bulk-keys" });
        if (inlineSafe)
        {
            // Compute first. An exception leaves any previously completed key intact.
            source.AppendLine($$"""
                private {{type}} value{{name}};
                [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
                public {{type}} {{name}}{{method.ParameterList}}
                {
                    {{check}}
                    if (__keys.key{{name}} == {{tag}}) { {{hit}} return value{{name}}; }
                    {{miss}}
                    value{{name}} = Compute{{name}}({{args}});
                    __keys.key{{name}} = {{tag}};
                    return value{{name}};
                }
                """);
            return;
        }
        source.AppendLine($$"""
            private {{type}} value{{name}};
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
            public {{type}} {{name}}{{method.ParameterList}}
            {
                {{check}}
                if (__keys.key{{name}} == {{tag}}) { {{hit}} return value{{name}}; }
                return Fill{{name}}({{args}});
            }
            private {{type}} Fill{{name}}{{method.ParameterList}}
            {
                if (__keys.key{{name}} == -{{tag}}) throw new InvalidOperationException({{cycle}});
                {{nested}}
                __keys.key{{name}} = -{{tag}};
                try
                {
                    {{miss}}
                    value{{name}} = Compute{{name}}({{args}});
                    __keys.key{{name}} = {{tag}};
                    return value{{name}};
                }
                catch { __keys.key{{name}} = 0; throw; }
            }
            """);
    }
}
