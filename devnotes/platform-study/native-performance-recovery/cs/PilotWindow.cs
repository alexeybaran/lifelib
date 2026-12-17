using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

namespace NativeStudy;

internal sealed partial class ScheduledEmitter
{
    // A generic time function with a finite policy key can be called at
    // demand instead of scheduling one speculative phase for every key.
    // Keep the membership check at the read, including the checked replay.
    private readonly Dictionary<MethodDeclarationSyntax,(string Name,string Code)> pilotMembers = [];
    private bool HasMemberKey(MethodDeclarationSyntax method) =>
        method.ParameterList.Parameters is [
            { AttributeLists.Count:0, Identifier.ValueText:"month" },
            { AttributeLists.Count:1 } key] &&
        key.AttributeLists[0].Attributes.Count == 1 &&
        Semantic.GetDeclaredSymbol(key) is IParameterSymbol parameter &&
        parameter.GetAttributes() is [{ AttributeClass: { } attribute }] &&
        SymbolEqualityComparer.Default.Equals(attribute,
            Semantic.Compilation.GetTypeByMetadataName(typeof(FiniteKeyAttribute).FullName!));

    // A proof for the caller's key is valid for a nested input only if the
    // same unmodified parameter is forwarded to the same declared axis.
    private bool ForwardsMemberKey(MethodDeclarationSyntax caller,MethodDeclarationSyntax child)
    {
        if (!HasMemberKey(caller)) return false;
        var key = caller.ParameterList.Parameters[1];
        if (!SyntaxFactory.AreEquivalent(key.AttributeLists[0],child.ParameterList.Parameters[1].AttributeLists[0]))
            return false;
        var symbol = Semantic.GetDeclaredSymbol(key);
        bool IsKey(ExpressionSyntax e) => e is IdentifierNameSyntax &&
            SymbolEqualityComparer.Default.Equals(Semantic.GetSymbolInfo(e).Symbol,symbol);
        if (caller.DescendantNodes().OfType<AssignmentExpressionSyntax>().Any(a => IsKey(a.Left))) return false;
        return caller.DescendantNodes().OfType<InvocationExpressionSyntax>().Where(c => Target(c) == child)
            .All(c => c.ArgumentList.Arguments is [_, { NameColon:null } arg] && IsKey(arg.Expression));
    }

    private string? PilotMember(InvocationExpressionSyntax call,MethodDeclarationSyntax method)
    {
        if (!pilotLazy.Contains(method) || !HasMemberKey(method) ||
            call.Expression is not IdentifierNameSyntax ||
            call.ArgumentList.Arguments is not [{ NameColon:null }, { NameColon:null, Expression:IdentifierNameSyntax }] ||
            method.ParameterList.Parameters.Any(p => p.Type?.ToString() != "long" || p.Default != null) ||
            Semantic.GetDeclaredSymbol(method.ParameterList.Parameters[1]) is not IParameterSymbol parameter ||
            Domain(parameter) is not { Count.Length:>0, At.Length:>0 } axis ||
            !IsDirect(method)) return null;
        if (pilotMembers.TryGetValue(method,out var found)) return found.Name;
        if (!activeSets.TryGetValue(axis,out int index))
        {
            VerifyDomainMethod(method,axis.Count);
            VerifyDomainMethod(method,axis.At);
            index = activeSets.Count;
            activeSets.Add(axis,index);
        }
        string name = $"PilotMember{pilotMembers.Count}";
        string code = $$"""
            private {{method.ReturnType}} {{name}}(long month,long key) {
                if (month < 0 || key < {{axis.First}}L || key > {{axis.Last}}L ||
                    !active{{index}}[key - ({{axis.First}}L)])
                    throw new ArgumentOutOfRangeException(nameof(key), "Outside scheduled key domain");
                return {{method.Identifier}}(month,key);
            }
            """;
        pilotMembers.Add(method,(name,code));
        return name;
    }

    // Streaming equivalent of a bounded existential scan. Only a proven
    // false prefix can be skipped. A witness, an unavailable future month
    // or an exception stops before advancing the cursor. Consequently all
    // demanded reads retain the original checked bounds and failure path.
    private readonly SortedSet<int> pilotScans = [];
    private const string PilotPrefix = """
        private struct PrefixScan {
            private long start;
            public long Next;
            public long Resume(long lower) {
                if (lower != start) { start = lower; Next = lower; }
                return Next;
            }
        }
        """;

    private MethodDeclarationSyntax PrefixWindow(Phase phase, MethodDeclarationSyntax formula,
        Phase[] phasesById, HashSet<Phase> deferred)
    {
        if (phase.FullWindow || phase.Guard.Length > 0 || phase.Keys.Length != 0 ||
            phase.Method.ReturnType.ToString() != "bool" ||
            phase.Method.Body?.Statements is not [.., ForStatementSyntax original, ReturnStatementSyntax] ||
            original.Condition is not BinaryExpressionSyntax { Right: InvocationExpressionSyntax upper } ||
            Semantic.GetOperation(upper) is not IInvocationOperation cap ||
            cap.TargetMethod.Name != "Min" ||
            !SymbolEqualityComparer.Default.Equals(cap.TargetMethod.ContainingType,
                Semantic.Compilation.GetTypeByMetadataName("System.Math")) ||
            formula.Body?.Statements is not [.., ForStatementSyntax loop, ReturnStatementSyntax failure] ||
            failure.Expression?.IsKind(SyntaxKind.FalseLiteralExpression) != true ||
            loop.Declaration?.Variables is not [{ Initializer.Value: { } lower } counter] ||
            loop.Declaration.Type.ToString() != "long" ||
            loop.Condition is not BinaryExpressionSyntax { Left:IdentifierNameSyntax left } test ||
            !test.IsKind(SyntaxKind.LessThanExpression) || left.Identifier.ValueText != counter.Identifier.ValueText ||
            loop.Incrementors is not [AssignmentExpressionSyntax { Left:IdentifierNameSyntax index, Right:LiteralExpressionSyntax increment } add] ||
            !add.IsKind(SyntaxKind.AddAssignmentExpression) || increment.Token.Value is not 1 ||
            index.Identifier.ValueText != counter.Identifier.ValueText ||
            loop.Statement is not BlockSyntax { Statements:[IfStatementSyntax { Else:null,
                Condition:InvocationExpressionSyntax condition, Statement:ReturnStatementSyntax success }] } body ||
            success.Expression?.IsKind(SyntaxKind.TrueLiteralExpression) != true ||
            !condition.HasAnnotations(DynamicRead) ||
            condition.ArgumentList.Arguments is not [{ Expression:IdentifierNameSyntax read }, _] ||
            read.Identifier.ValueText != counter.Identifier.ValueText)
            return formula;
        var producer = phasesById[int.Parse(condition.GetAnnotations(DynamicRead).Single().Data!)];
        if (!producer.Table || producer.Guard.Length > 0 || deferred.Contains(producer) ||
            producer.Method.ReturnType.ToString() != "bool" || producer.Keys.Length != 0) return formula;
        // An upper expression is evaluated once per original iteration.
        // Never elide side effects by resuming past evaluations of user code.
        if (test.Right is not InvocationExpressionSyntax capCall ||
            capCall.ArgumentList.Arguments is not [
                { Expression:BinaryExpressionSyntax { Left:IdentifierNameSyntax, Right:LiteralExpressionSyntax } width },
                { Expression:IdentifierNameSyntax { Identifier.ValueText:"activeHorizon" } }] ||
            !width.IsKind(SyntaxKind.AddExpression) ||
            upper.ArgumentList.Arguments[0].Expression is not BinaryExpressionSyntax originalWidth ||
            Semantic.GetSymbolInfo(originalWidth.Left).Symbol is not ILocalSymbol ||
            Semantic.GetOperation(originalWidth) is not IBinaryOperation { OperatorMethod:null })
            return formula;
        pilotScans.Add(phase.Id);
        string state = $"__pilot.scan{phase.Id}";
        var resume = SyntaxFactory.InvocationExpression(SyntaxFactory.ParseExpression($"{state}.Resume"))
            .AddArgumentListArguments(SyntaxFactory.Argument(lower));
        var revised = loop.WithDeclaration(loop.Declaration.ReplaceNode(lower,resume))
            .WithStatement(body.AddStatements(SyntaxFactory.ParseStatement($"{state}.Next = {counter.Identifier.Text} + 1L;")));
        return formula.ReplaceNode(loop,revised);
    }
}
