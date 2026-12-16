using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

if (args.Length != 4)
    throw new ArgumentException("Expected original fast source, authored base source, edited source and output file");

var fast = Parse(File.ReadAllText(args[0]));
var authored = Parse(File.ReadAllText(args[1]));
string editedText = File.ReadAllText(args[2]);
var edited = Parse(editedText);
var target = Method(fast, "f_expenses");
var original = Method(authored, "Expenses");
var changed = Method(edited, "Expenses");
var adapted = new ExpenseBinding();
var baseBody = (BlockSyntax)adapted.Visit(original.Body)!;
if (!SyntaxFactory.AreEquivalent(baseBody, target.Body))
    throw new InvalidDataException("The authored base expense body diverges from the tuned expense body");

var oldStatements = original.Body!.Statements;
var newStatements = changed.Body!.Statements;
if (oldStatements.Count != newStatements.Count ||
    !oldStatements.SkipLast(1).Zip(newStatements.SkipLast(1)).All(pair => SyntaxFactory.AreEquivalent(pair.First, pair.Second)) ||
    oldStatements[^1] is not ReturnStatementSyntax oldReturn || newStatements[^1] is not ReturnStatementSyntax newReturn ||
    newReturn.Expression is not BinaryExpressionSyntax addition || !addition.IsKind(SyntaxKind.AddExpression) ||
    !SyntaxFactory.AreEquivalent(oldReturn.Expression, addition.Left))
    throw new InvalidDataException("Expected a single additive edit to the expense return");

var helper = Method(edited, "FeeByAmount");
var helperArg = helper.ParameterList.Parameters.Single();
if (helperArg.Type?.ToString() != "double" || helper.ReturnType.ToString() != "double" ||
    helper.ExpressionBody is null || helper.ExpressionBody.DescendantNodes().OfType<InvocationExpressionSyntax>().Any() ||
    helper.ExpressionBody.DescendantNodes().OfType<IdentifierNameSyntax>().Any(item => item.Identifier.Text != helperArg.Identifier.Text))
    throw new InvalidDataException("Expected a closed typed fee helper using only its argument");

var phase = addition.Right is ParenthesizedExpressionSyntax brackets ? brackets.Expression : addition.Right;
if (phase is not ConditionalExpressionSyntax conditional ||
    conditional.Condition is not BinaryExpressionSyntax minimum || !minimum.IsKind(SyntaxKind.GreaterThanOrEqualExpression) ||
    minimum.Left.ToString() != "month" || minimum.Right is not LiteralExpressionSyntax lower || lower.Token.Value is not int lag || lag < 0 ||
    conditional.WhenTrue is not InvocationExpressionSyntax fee || fee.Expression.ToString() != helper.Identifier.Text ||
    fee.ArgumentList.Arguments.Single().Expression is not InvocationExpressionSyntax premium || premium.Expression.ToString() != "Premiums" ||
    premium.ArgumentList.Arguments.Single().Expression is not BinaryExpressionSyntax offset || !offset.IsKind(SyntaxKind.SubtractExpression) ||
    offset.Left.ToString() != "month" || offset.Right is not LiteralExpressionSyntax displacement || !Equals(displacement.Token.Value, lag) ||
    conditional.WhenFalse is not LiteralExpressionSyntax otherwise || !Equals(otherwise.Token.Value, 0.0))
    throw new InvalidDataException("Expected a guarded fee on premiums at the proven earlier month");

var body = (BlockSyntax)adapted.Visit(changed.Body)!;
var result = fast.ReplaceNode(target, target.WithBody(body.WithTriviaFrom(target.Body!)));
result = result.InsertNodesAfter(Method(result, "f_expenses"), [helper]);
string output = result.ToFullString();
File.WriteAllText(args[3], output);
Console.WriteLine(JsonSerializer.Serialize(new {
    target = target.Identifier.Text, lag, authored_sha256 = Digest(editedText), generated_sha256 = Digest(output),
    bound_helper = helper.ToString(), bound_expense = changed.ToString(), emitted_expense = body.ToString(),
    scope = "recursive worker edit bridge"
}));

static CompilationUnitSyntax Parse(string text)
{
    var tree = CSharpSyntaxTree.ParseText(text);
    if (tree.GetDiagnostics().Any(diagnostic => diagnostic.Severity == DiagnosticSeverity.Error))
        throw new InvalidDataException(string.Join("\n", tree.GetDiagnostics()));
    return tree.GetCompilationUnitRoot();
}

static MethodDeclarationSyntax Method(SyntaxNode root, string name) =>
    root.DescendantNodes().OfType<MethodDeclarationSyntax>().Single(method => method.Identifier.ValueText == name);

static string Digest(string text) => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(text)));

sealed class ExpenseBinding : CSharpSyntaxRewriter
{
    private static readonly Dictionary<string, string> Cells = new()
    {
        ["month"] = "t", ["IsActive"] = "is_active", ["DurationMth"] = "duration_mth", ["InflationFactor"] = "inflation_factor",
        ["AvPp"] = "av_pp", ["PolsIf"] = "pols_if", ["Premiums"] = "premiums"
    };

    public override SyntaxNode? VisitIdentifierName(IdentifierNameSyntax node) =>
        Cells.TryGetValue(node.Identifier.Text, out string? name) ? SyntaxFactory.IdentifierName(name).WithTriviaFrom(node) : node;

    public override SyntaxNode? VisitMemberAccessExpression(MemberAccessExpressionSyntax node)
    {
        if (node.Expression.ToString() != "Assumptions")
            return base.VisitMemberAccessExpression(node);
        string field = node.Name.Identifier.Text switch
        {
            "ExpenseAcq" => "expense_acq", "ExpenseMaint" => "expense_maint", "ExpenseAvRate" => "expense_av_rate",
            _ => throw new InvalidDataException($"Unsupported in the expense bridge: {node}")
        };
        return SyntaxFactory.IdentifierName(field).WithTriviaFrom(node);
    }
}
