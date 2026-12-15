using System.Reflection;
using System.Runtime.Loader;
using System.Security.Cryptography;
using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

namespace NativeStudy;

public sealed class ModelAssembly : IDisposable
{
    private readonly AssemblyLoadContext context = new("Projection", isCollectible: true);
    private readonly ConstructorInfo constructor;

    public ModelAssembly(byte[] image)
    {
        using var stream = new MemoryStream(image);
        constructor = context.LoadFromStream(stream).GetType("NativeStudy.Models.Projection", throwOnError: true)!
            .GetConstructor([typeof(InputBook)])!;
    }

    public PolicyProjection Create(InputBook book) => (PolicyProjection)constructor.Invoke([book]);
    public void Dispose() => context.Unload();
}

public sealed record Dependency(string Caller, string Callee, string MonthRelationship);
public sealed record CompilationResult(byte[] Image, string Revision, Dependency[] Dependencies, string[] Identifiers, int Cells, int FlowBlocks,
                                       double AnalysisSeconds, double GenerationSeconds, double CompileSeconds);

public static class ModelCompiler
{
    private static readonly MetadataReference[] References =
        ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!).Split(Path.PathSeparator)
            .Append(typeof(PolicyProjection).Assembly.Location).Distinct()
            .Select(path => MetadataReference.CreateFromFile(path)).ToArray();

    private static CSharpCompilation Create(string name, params SyntaxTree[] trees) =>
        CSharpCompilation.Create(name, trees, References,
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary, optimizationLevel: OptimizationLevel.Release,
                deterministic: true, nullableContextOptions: NullableContextOptions.Enable));

    private static bool IsCell(ISymbol? method) =>
        method?.GetAttributes().Any(a => a.AttributeClass?.ToDisplayString() == typeof(CellAttribute).FullName) == true;

    public static CompilationResult Compile(string source)
    {
        long start = System.Diagnostics.Stopwatch.GetTimestamp();
        string revision = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(source))).ToLowerInvariant();
        string assembly = "Actuarial_" + revision[..16];
        var tree = CSharpSyntaxTree.ParseText(source);
        var ast = tree.GetRoot();
        var semantic = Create(assembly, tree).GetSemanticModel(tree);
        var declarations = ast.DescendantNodes().OfType<MethodDeclarationSyntax>()
            .Select(method => (Method: method, Symbol: semantic.GetDeclaredSymbol(method)))
            .Where(item => IsCell(item.Symbol)).ToArray();
        if (declarations.Length == 0) throw new InvalidDataException("Model contains no [Cell] methods");
        var identifiers = declarations.Select(d => (string)d.Symbol!.GetAttributes()
            .Single(a => a.AttributeClass?.ToDisplayString() == typeof(CellAttribute).FullName)
            .ConstructorArguments.Single().Value!).ToArray();
        if (identifiers.Distinct().Count() != identifiers.Length ||
            declarations.Select(d => d.Method.Identifier.Text).Distinct().Count() != declarations.Length)
            throw new InvalidDataException("Cell identifiers and names must be unique");
        var dependencies = new List<Dependency>();
        int flowBlocks = 0;
        foreach (var (method, symbol) in declarations)
        {
            if (symbol!.Parameters.Length > 3 || symbol.Parameters.Any(p => p.Type.SpecialType != SpecialType.System_Int64)
                || symbol.ReturnType.SpecialType is not (SpecialType.System_Int64 or SpecialType.System_Double or SpecialType.System_Boolean))
                throw new InvalidDataException($"Cell {method.Identifier} must return long, double or bool and accept up to three long arguments");
            if (semantic.GetOperation(method) is IMethodBodyOperation operation)
                flowBlocks += Microsoft.CodeAnalysis.FlowAnalysis.ControlFlowGraph.Create(operation).Blocks.Length;
            foreach (var call in method.DescendantNodes().OfType<InvocationExpressionSyntax>())
            {
                if (semantic.GetOperation(call) is not IInvocationOperation op || !IsCell(op.TargetMethod)) continue;
                dependencies.Add(new(method.Identifier.Text, op.TargetMethod.Name, MonthRelationship(op)));
            }
        }
        double analysis = System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalSeconds;
        start = System.Diagnostics.Stopwatch.GetTimestamp();
        var memberSlots = declarations.Select((d, i) => (d.Method, i)).ToDictionary(x => x.Method, x => x.i);
        var renamed = ast.ReplaceNodes(memberSlots.Keys, (original, current) =>
            current.WithIdentifier(SyntaxFactory.Identifier("Compute" + original.Identifier.Text))
                   .WithAttributeLists(default));
        var wrapper = new StringBuilder("using NativeStudy; namespace NativeStudy.Models; public sealed partial class Projection {\n");
        var evaluate = new StringBuilder("public override double Evaluate(CellKey key) => key.Cell switch {\n");
        var resolve = new StringBuilder("public override int Resolve(string name) => name switch {\n");
        string[] keys = ["A", "B", "C"];
        for (int i = 0; i < declarations.Length; i++)
        {
            var method = declarations[i].Method;
            var parameters = method.ParameterList.Parameters;
            string args = string.Concat(parameters.Select(p => $", checked((int){p.Identifier.Text})"));
            string declaredType = method.ReturnType.ToString();
            string value = $"Read(new CellKey({i}{args}))";
            if (declaredType == "bool") value += " != 0.0";
            else if (declaredType == "long") value = $"(long){value}";
            wrapper.AppendLine($"public {declaredType} {method.Identifier}{method.ParameterList} => {value};");
            string expression = $"Compute{method.Identifier}({string.Join(", ", keys.Take(parameters.Count).Select(k => "key." + k))})";
            evaluate.AppendLine($"{i} => " + (declaredType == "bool" ? $"({expression} ? 1.0 : 0.0)" : expression) + ",");
            resolve.AppendLine($"\"{identifiers[i]}\" => {i},");
        }
        evaluate.Append("_ => throw new System.ArgumentOutOfRangeException(nameof(key)) };");
        resolve.Append("_ => throw new System.ArgumentException(name) };");
        wrapper.AppendLine($"public override int CellCount => {declarations.Length};");
        wrapper.Append(evaluate).Append(resolve).Append('}');
        var compilation = Create(assembly, CSharpSyntaxTree.Create((CSharpSyntaxNode)renamed),
                                  CSharpSyntaxTree.ParseText(wrapper.ToString()));
        double generation = System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalSeconds;
        start = System.Diagnostics.Stopwatch.GetTimestamp();
        using var output = new MemoryStream();
        var result = compilation.Emit(output);
        if (!result.Success)
            throw new InvalidDataException(string.Join("\n", result.Diagnostics.Where(d => d.Severity == DiagnosticSeverity.Error)));
        return new(output.ToArray(), revision, dependencies.ToArray(), identifiers, declarations.Length, flowBlocks,
                   analysis, generation, System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalSeconds);
    }

    private static string MonthRelationship(IInvocationOperation op)
    {
        if (op.TargetMethod.Parameters.Length == 0) return "policy invariant";
        if (op.TargetMethod.Parameters[0].Name != "month") return "keyed";
        var value = op.Arguments[0].Value;
        while (value is IConversionOperation convert) value = convert.Operand;
        if (value is IParameterReferenceOperation { Parameter.Name: "month" }) return "same month";
        if (value is IBinaryOperation binary && binary.LeftOperand is IParameterReferenceOperation { Parameter.Name: "month" }
            && binary.RightOperand.ConstantValue.HasValue)
        {
            if (binary.OperatorKind == BinaryOperatorKind.Add) return $"offset +{binary.RightOperand.ConstantValue.Value}";
            if (binary.OperatorKind == BinaryOperatorKind.Subtract) return $"offset -{binary.RightOperand.ConstantValue.Value}";
        }
        return "dynamic month";
    }
}
