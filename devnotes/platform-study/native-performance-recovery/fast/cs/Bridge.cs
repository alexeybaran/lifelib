using System.Numerics;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

if (args is ["compare-il", var controlImage, var editedImage])
{
    Console.WriteLine(JsonSerializer.Serialize(CompareIl(controlImage, editedImage)));
    return;
}

if (args.Length is not (7 or 8))
    throw new ArgumentException("BASE EDIT RUNTIME BOOK PREPARED GENERATED RECEIPT [direct|prepared-equivalent]");
string form = args.Length == 8 ? args[7] : "prepared-equivalent";
if (form is not ("direct" or "prepared-equivalent")) throw new ArgumentException(form);

var baseTree = Parse(args[0]);
var editTree = Parse(args[1]);
var runtime = Parse(args[2]);
var book = Parse(args[3]);
var imports = CSharpSyntaxTree.ParseText(
    "global using System; global using System.IO; global using System.Collections.Generic; global using System.Linq;");
var refs = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!).Split(Path.PathSeparator)
    .Select(path => MetadataReference.CreateFromFile(path));
var baseline = Bind(baseTree);
var edited = Bind(editTree);
var original = Cell(baseline, "expenses");
var expense = Cell(edited, "expenses");
var premium = Cell(edited, "premiums");
var baselineReturn = original.Body!.Statements.Last() as ReturnStatementSyntax
    ?? throw Reject(original, "Expected a terminal expense return");
var addedReturn = expense.Body!.Statements.Last() as ReturnStatementSyntax
    ?? throw Reject(expense, "Expected a terminal expense return");
var prepared = File.ReadAllText(args[4]);

if (SyntaxFactory.AreEquivalent(baseTree.GetRoot(), editTree.GetRoot()))
{
    File.Copy(args[4], args[5], true);
    Emit(new { kind = "prepared-kernel-edit-bridge", edit = "none", prepared = Hash(args[4]), native = Hash(args[1]) });
    return;
}

if (addedReturn.Expression is not BinaryExpressionSyntax sum || !sum.IsKind(SyntaxKind.AddExpression) ||
    !SyntaxFactory.AreEquivalent(sum.Left, baselineReturn.Expression))
    throw Reject(addedReturn, "The original expense expression must remain the left operand of an addition");
ExpressionSyntax termSyntax = sum.Right;
while (termSyntax is ParenthesizedExpressionSyntax parentheses) termSyntax = parentheses.Expression;
var term = Unwrap(edited.GetOperation(termSyntax));
if (term is not IConditionalOperation conditional ||
    Unwrap(conditional.Condition) is not IBinaryOperation { OperatorKind: BinaryOperatorKind.GreaterThanOrEqual, OperatorMethod: null } guard ||
    !IsMonth(guard.LeftOperand, edited.GetDeclaredSymbol(expense)!) ||
    BoundInt(guard.RightOperand) is not long first ||
    Unwrap(conditional.WhenTrue) is not IInvocationOperation helperCall ||
    conditional.WhenFalse?.ConstantValue is not { HasValue: true, Value: double zero } || zero != 0.0 ||
    helperCall.Arguments is not [{ Value: var x }] ||
    Unwrap(x) is not IInvocationOperation dependence ||
    !SymbolEqualityComparer.Default.Equals(dependence.TargetMethod, edited.GetDeclaredSymbol(premium)) ||
    dependence.Arguments is not [{ Value: var time }] ||
    Unwrap(time) is not IBinaryOperation { OperatorKind: BinaryOperatorKind.Subtract, OperatorMethod: null } offset ||
    !IsMonth(offset.LeftOperand, edited.GetDeclaredSymbol(expense)!) ||
    BoundInt(offset.RightOperand) is not long lag || lag is < 1 or > 64 || first < lag)
    throw Reject(sum.Right, "Expected a typed helper reading one provably in-range past premium under a month guard" +
        $" (bound {term?.Kind}, type {term?.Type})");

if (helperCall.TargetMethod.DeclaringSyntaxReferences.SingleOrDefault()?.GetSyntax() is not MethodDeclarationSyntax helper ||
    helperCall.TargetMethod.ReturnType.SpecialType != SpecialType.System_Double ||
    helperCall.TargetMethod.Parameters is not [{ Type.SpecialType: SpecialType.System_Double, RefKind: RefKind.None }] ||
    helper.ExpressionBody is null || helper.TypeParameterList is not null || helper.AttributeLists.Count != 0 ||
    SymbolEqualityComparer.Default.Equals(helperCall.TargetMethod, dependence.TargetMethod))
    throw Reject(helperCall.Syntax, "Expected an ordinary single-argument FP64 expression helper");
var helperOperation = edited.GetOperation(helper.ExpressionBody.Expression)!;
if (!Pure(helperOperation, helperCall.TargetMethod.Parameters[0]))
    throw Reject(helper, "The bridge helper may only use its typed amount argument and pure numeric expressions");

var updated = editTree.GetRoot().ReplaceNode(addedReturn, addedReturn.WithExpression(sum.Left));
updated = updated.RemoveNode(updated.DescendantNodes().OfType<MethodDeclarationSyntax>()
    .Single(method => method.Identifier.ValueText == helper.Identifier.ValueText), SyntaxRemoveOptions.KeepNoTrivia)!;
if (!SyntaxFactory.AreEquivalent(updated, baseTree.GetRoot()))
    throw Reject(expense, "The helper and guarded expense addition must be the only authored changes");

const string delayOfPremium = @"t = t0 - (\d+)L; [^\n]*?s\.c_premiums = C_premiums";
const string delayOfExpense = @"t = t0 - (\d+)L; [^\n]*?s\.c_expenses = C_expenses";
int producer = Delay(prepared, delayOfPremium);
int consumer = Delay(prepared, delayOfExpense);
if (consumer != producer || Regex.Matches(prepared, delayOfPremium).Zip(Regex.Matches(prepared, delayOfExpense))
    .Any(pair => pair.First.Index >= pair.Second.Index))
    throw new InvalidDataException("The prepared premium producer must run before the expense consumer on the same tick");
const string allocation = @"s\.r_premiums = new double\[(\d+)\];";
var oldSize = int.Parse(Regex.Match(prepared, allocation).Groups[1].Value);
if (!BitOperations.IsPow2(oldSize) || Regex.Matches(prepared, @"\bs\.r_premiums\b").Count != 4)
    throw new InvalidDataException("Unrecognised prepared premium storage users");
int size = (int)BitOperations.RoundUpToPowerOf2((uint)Math.Max(oldSize, lag + 1));
const string writer = @"R\.U\(s\.r_premiums, t & (\d+)L\) = s\.c_premiums;";
const string reader = @"R\.U\(s\.r_premiums, R\.Hist\(t, t \+ \((\d+)L\), (\d+)L, (\d+)L, ref s\.err\)\)";
var readers = Regex.Matches(prepared, reader);
if (readers is not [var prior] || int.Parse(prior.Groups[2].Value) >= oldSize ||
    int.Parse(prior.Groups[3].Value) != oldSize - 1 ||
    Regex.Matches(prepared, writer).Cast<Match>().Any(m => int.Parse(m.Groups[1].Value) != oldSize - 1))
    throw new InvalidDataException("Unrecognised prepared premium history");
prepared = Replace(prepared, allocation, _ => $"s.r_premiums = new double[{size}];", 1);
prepared = Replace(prepared, writer, _ => $"R.U(s.r_premiums, t & {size-1}L) = s.c_premiums;", 2);
bool matchPrepared = form == "prepared-equivalent";
long updatedDepth = matchPrepared ? Math.Max(lag, int.Parse(prior.Groups[2].Value)) : int.Parse(prior.Groups[2].Value);
prepared = Replace(prepared, reader, m => $"R.U(s.r_premiums, R.Hist(t, t + ({m.Groups[1].Value}L), {updatedDepth}L, {size-1}L, ref s.err))", 1);

const string helperName = "Poc5NativeExpenseFee";
var rate = helper.WithIdentifier(SyntaxFactory.Identifier(helperName))
    .WithModifiers(SyntaxFactory.TokenList(SyntaxFactory.Token(SyntaxKind.PrivateKeyword), SyntaxFactory.Token(SyntaxKind.StaticKeyword)));
var read = SyntaxFactory.ParseExpression(matchPrepared
    ? $"R.U(s.r_premiums, R.Hist((t - ({lag}L)), t + ({consumer - producer}L), {updatedDepth}L, {size-1}L, ref s.err))"
    : $"R.U(s.r_premiums, (t - {lag}L) & {size-1}L)");
var boundRead = (InvocationExpressionSyntax)dependence.Syntax;
var boundHelper = (InvocationExpressionSyntax)helperCall.Syntax;
var newHelper = boundHelper.ReplaceNode(boundRead, read).WithExpression(SyntaxFactory.IdentifierName(helperName));
var projected = (ExpressionSyntax)conditional.Syntax.ReplaceNode(boundHelper, newHelper);
projected = projected.ReplaceNodes(projected.DescendantNodes().OfType<IdentifierNameSyntax>()
    .Where(name => name.Identifier.ValueText == expense.ParameterList.Parameters[0].Identifier.ValueText),
    (_, _) => SyntaxFactory.IdentifierName("t"));
var compiledRoot = CSharpSyntaxTree.ParseText(prepared).GetRoot();
var preparedExpense = compiledRoot.DescendantNodes().OfType<MethodDeclarationSyntax>()
    .Single(m => m.Identifier.ValueText == "C_expenses");
if (preparedExpense.Body!.Statements.OfType<IfStatementSyntax>().Single().Else?.Statement is not BlockSyntax active ||
    active.Statements.Last() is not ReturnStatementSyntax { Expression: { } priorExpense } paid)
    throw Reject(preparedExpense, "Unrecognised prepared active expense branch");
string returnExpression = $"{priorExpense} + ({projected.NormalizeWhitespace()})";
if (matchPrepared)
{
    if (Unwrap(helperOperation) is not IBinaryOperation { OperatorKind: BinaryOperatorKind.Multiply, OperatorMethod: null,
        Type.SpecialType: SpecialType.System_Double } multiplication)
        throw Reject(helper, "Prepared-equivalent lowering needs a native constant times the amount");
    string Operand(IOperation op) => Unwrap(op) switch
    {
        IParameterReferenceOperation reference when SymbolEqualityComparer.Default.Equals(reference.Parameter,
            helperCall.TargetMethod.Parameters[0]) => read.ToString(),
        ILiteralOperation { ConstantValue: { HasValue: true, Value: double value } } ifLiteral when double.IsFinite(value)
            => $"({ifLiteral.Syntax})",
        _ => throw Reject(op.Syntax, "Expected the amount or a finite FP64 literal"),
    };
    string left = Operand(multiplication.LeftOperand);
    string right = Operand(multiplication.RightOperand);
    if ((left == read.ToString()) == (right == read.ToString()))
        throw Reject(helper, "Expected exactly one use of the amount");
    returnExpression = $"({priorExpense} + (((t >= ({first}L))) ? ({left} * {right}) : (0.0)))";
}
var derived = paid.WithExpression(SyntaxFactory.ParseExpression(returnExpression));
var preparedClass = (ClassDeclarationSyntax)preparedExpense.Parent!;
var modifiedClass = preparedClass.ReplaceNode(paid, derived);
if (!matchPrepared)
{
    var inlineHelper = SyntaxFactory.ParseMemberDeclaration(
        $"[MethodImpl(MethodImplOptions.AggressiveInlining)] {rate.NormalizeWhitespace()}\n")!;
    modifiedClass = modifiedClass.AddMembers(inlineHelper.WithLeadingTrivia(SyntaxFactory.EndOfLine("\n")));
}
var lowered = compiledRoot.ReplaceNode(preparedClass, modifiedClass);
File.WriteAllText(args[5], lowered.ToFullString());
Emit(new
{
    kind = "prepared-kernel-edit-bridge", form,
    prepared = Hash(args[4]), native = Hash(args[1]), generated = Hash(args[5]),
    boundExpenses = edited.GetDeclaredSymbol(expense)!.ToString(), boundHelper = helperCall.TargetMethod.ToString(),
    boundProducer = dependence.TargetMethod.ToString(), site = dependence.Syntax.GetLocation().GetLineSpan().ToString(),
    first, lag, producerDelay = producer, consumerDelay = consumer, originalLag = int.Parse(prior.Groups[2].Value),
    previousRing = oldSize, ring = size, compiledHistoryDepth = updatedDepth, writerCount = 2,
    guard = conditional.Condition.Syntax.ToString(), replacement = read.ToString(), helper = rate.ExpressionBody!.Expression.ToString()
});

SemanticModel Bind(SyntaxTree model)
{
    var compilation = CSharpCompilation.Create("EditableVa", [model, runtime, book, imports], refs,
        new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary));
    var errors = compilation.GetDiagnostics().Where(d => d.Severity == DiagnosticSeverity.Error &&
        !(d.Id == "CS0534" && d.GetMessage().Contains("PolicyProjection.Run", StringComparison.Ordinal))).ToArray();
    if (errors.Length != 0) throw new InvalidDataException(string.Join("\n", errors.Select(d => d.ToString())));
    return compilation.GetSemanticModel(model);
}

void Emit(object claims)
{
    string receipt = JsonSerializer.Serialize(claims);
    File.WriteAllText(args[6], receipt + "\n");
    Console.WriteLine(receipt);
}

static SyntaxTree Parse(string file) => CSharpSyntaxTree.ParseText(File.ReadAllText(file), path: Path.GetFileName(file));
static string Hash(string file) => Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(file)));
static InvalidDataException Reject(SyntaxNode node, string why) => new($"{node.GetLocation().GetLineSpan()}: {why}");
static int Delay(string source, string pattern)
{
    int[] matches = Regex.Matches(source, pattern).Select(m => int.Parse(m.Groups[1].Value)).ToArray();
    if (matches.Length != 2 || matches[0] != matches[1]) throw new InvalidDataException("Unrecognised prepared cell tick");
    return matches[0];
}

static string Replace(string source, string pattern, MatchEvaluator replacement, int count)
{
    if (Regex.Matches(source, pattern).Count != count)
        throw new InvalidDataException($"Unrecognised prepared storage: expected {count} matches for {pattern}");
    return Regex.Replace(source, pattern, replacement);
}

static MethodDeclarationSyntax Cell(SemanticModel model, string name) =>
    model.SyntaxTree.GetRoot().DescendantNodes().OfType<MethodDeclarationSyntax>().Single(method =>
        model.GetDeclaredSymbol(method)?.GetAttributes().Any(attr =>
            attr.AttributeClass?.ToString() == "NativeStudy.CellAttribute" &&
            attr.ConstructorArguments is [{ Value: string id }] && id == name) == true);

static IOperation? Unwrap(IOperation? value) => value switch
{
    IConversionOperation { IsImplicit: true, OperatorMethod: null } conversion => Unwrap(conversion.Operand),
    IParenthesizedOperation parentheses => Unwrap(parentheses.Operand),
    _ => value,
};

static bool IsMonth(IOperation value, IMethodSymbol expense) =>
    Unwrap(value) is IParameterReferenceOperation reference &&
    SymbolEqualityComparer.Default.Equals(reference.Parameter, expense.Parameters[0]);

static long? BoundInt(IOperation value) => value.ConstantValue is { HasValue: true, Value: long integer } ? integer : null;

static bool Pure(IOperation operation, IParameterSymbol parameter) => operation switch
{
    IParameterReferenceOperation use => SymbolEqualityComparer.Default.Equals(use.Parameter, parameter),
    ILiteralOperation => true,
    IBinaryOperation { OperatorMethod: null } or IUnaryOperation { OperatorMethod: null } or
        IConversionOperation { OperatorMethod: null } or IConditionalOperation or IParenthesizedOperation =>
        operation.ChildOperations.All(child => Pure(child, parameter)),
    _ => false,
};

static object CompareIl(string control, string edited)
{
    using var left = new PEReader(File.OpenRead(control));
    using var right = new PEReader(File.OpenRead(edited));
    var a = left.GetMetadataReader();
    var b = right.GetMetadataReader();
    if (a.MethodDefinitions.Count != b.MethodDefinitions.Count)
        throw new InvalidDataException("Worker method counts differ");
    using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
    int bodyCount = 0;
    foreach (var (oldHandle, newHandle) in a.MethodDefinitions.Zip(b.MethodDefinitions))
    {
        var old = a.GetMethodDefinition(oldHandle);
        var @new = b.GetMethodDefinition(newHandle);
        string name = a.GetString(old.Name);
        if (name != b.GetString(@new.Name) || old.Attributes != @new.Attributes ||
            old.ImplAttributes != @new.ImplAttributes || !a.GetBlobBytes(old.Signature).SequenceEqual(b.GetBlobBytes(@new.Signature)) ||
            (old.RelativeVirtualAddress == 0) != (@new.RelativeVirtualAddress == 0))
            throw new InvalidDataException($"Worker method definition differs: {name}");
        if (old.RelativeVirtualAddress == 0) continue;
        var oldBody = left.GetMethodBody(old.RelativeVirtualAddress);
        var newBody = right.GetMethodBody(@new.RelativeVirtualAddress);
        byte[] code = oldBody.GetILBytes()!;
        if (!code.SequenceEqual(newBody.GetILBytes()!) ||
            oldBody.MaxStack != newBody.MaxStack || oldBody.LocalVariablesInitialized != newBody.LocalVariablesInitialized ||
            !oldBody.LocalSignature.Equals(newBody.LocalSignature) || !oldBody.ExceptionRegions.SequenceEqual(newBody.ExceptionRegions))
            throw new InvalidDataException($"Worker IL differs: {name}");
        hash.AppendData(code);
        bodyCount++;
    }
    return new { methods = a.MethodDefinitions.Count, bodies = bodyCount,
        common_il_sha256 = Convert.ToHexString(hash.GetHashAndReset()), control = Hash(control), edited = Hash(edited) };
}
