using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.FlowAnalysis;
using Microsoft.CodeAnalysis.Operations;
using NativeStudy;
using System.Diagnostics;
using System.Text.Json;

var clock = Stopwatch.StartNew();
var refs = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!)
    .Split(Path.PathSeparator).Select(path => MetadataReference.CreateFromFile(path)).ToArray();
const string original = "return (acq + per_contract + per_av) * PolsIf(month);";
string raw = File.ReadAllText("../../native-study/cs/models/va.cs");
if (raw.Split(original).Length != 2) throw new InvalidDataException("edit anchor changed");

var semantics = new Dictionary<string, object>();
(string source, int width, int blocks, List<string> edges) Lower(string source)
{
    var tree = CSharpSyntaxTree.ParseText(source, path: "va.cs");
    var compilation = CSharpCompilation.Create("Slice", [tree], refs);
    var model = compilation.GetSemanticModel(tree);
    var method = tree.GetRoot().DescendantNodes().OfType<MethodDeclarationSyntax>()
        .Single(m => m.Identifier.Text == "Expenses");
    var body = (IMethodBodyOperation)model.GetOperation(method)!;
    var flow = ControlFlowGraph.Create(body);
    var month = model.GetDeclaredSymbol(method)!.Parameters.Single();
    bool Time(IOperation op) => op is IParameterReferenceOperation p &&
        SymbolEqualityComparer.Default.Equals(p.Parameter, month);
    InvalidDataException Error(IOperation op) => new($"{op.Syntax.GetLocation().GetLineSpan()}: unsupported {op.Syntax}");
    // Only immutable parameters and one initialization per local. No ambiguous reaching definitions.
    foreach (var op in body.Descendants())
        if (op is IAssignmentOperation or IIncrementOrDecrementOperation or IInvalidOperation
            || op is IArgumentOperation a && a.Parameter?.RefKind != RefKind.None)
            throw Error(op);
    var reads = new Dictionary<SyntaxNode, string>();
    var edges = new List<string>();
    var args = new List<string>();
    var inputs = new List<string>();
    int width = 0;
    foreach (var call in body.Descendants().OfType<IInvocationOperation>())
    {
        var target = call.TargetMethod;
        if (target.Parameters.Length != 1 || target.Parameters[0].Type.SpecialType != SpecialType.System_Int64 ||
            !target.GetAttributes().Any(a => a.AttributeClass?.ToDisplayString() == typeof(CellAttribute).FullName))
            throw Error(call);
        var key = call.Arguments.Single().Value;
        int lag = 0;
        if (!Time(key))
        {
            if (key is not IBinaryOperation { OperatorKind: BinaryOperatorKind.Subtract } sub ||
                !Time(sub.LeftOperand) || !sub.RightOperand.ConstantValue.HasValue) throw Error(key);
            lag = Convert.ToInt32(sub.RightOperand.ConstantValue.Value);
            var test = call.Syntax.Ancestors().OfType<ConditionalExpressionSyntax>().FirstOrDefault();
            if (lag is <= 0 or > 735 || width != 0 || target.ReturnType.SpecialType != SpecialType.System_Double ||
                test == null || !test.WhenTrue.Span.Contains(call.Syntax.Span) ||
                model.GetOperation(test.Condition) is not IBinaryOperation {OperatorKind: BinaryOperatorKind.GreaterThanOrEqual} guard ||
                !Time(guard.LeftOperand) || !guard.RightOperand.ConstantValue.HasValue ||
                Convert.ToInt32(guard.RightOperand.ConstantValue.Value) < lag) throw Error(call);
            width = lag + 1;
            reads[call.Syntax] = $"ring[(month - {lag}) % {width}]";
            inputs.Add($"ring[month % {width}] = {target.Name}(month);");
        }
        else
        {
            var name = $"arg{args.Count}";
            reads[call.Syntax] = name;
            args.Add($"{target.ReturnType} {name}");
            inputs.Add($"var {name} = {call.Syntax};");
        }
        edges.Add($"{target} offset {-lag} at {call.Syntax.GetLocation().GetLineSpan()}");
    }
    // Transport only the added term. Bind the Cell id from the symbol's attribute.
    object Translate(IOperation op)
    {
        if (Time(op)) return "t";
        if (op.ConstantValue.HasValue && op.ConstantValue.Value is long or int or double)
            return op.ConstantValue.Value;
        if (op is IConditionalOperation c && c.WhenFalse is not null)
            return new object[]{"if", Translate(c.Condition), Translate(c.WhenTrue), Translate(c.WhenFalse)};
        if (op is IBinaryOperation b && b.OperatorMethod is null)
        {
            string token = b.OperatorKind switch {
                BinaryOperatorKind.GreaterThanOrEqual => ">=",
                BinaryOperatorKind.Multiply => "*",
                BinaryOperatorKind.Subtract => "-",
                _ => throw Error(op)
            };
            return new object[]{token, Translate(b.LeftOperand), Translate(b.RightOperand)};
        }
        if (op is IInvocationOperation invoke && reads.ContainsKey(invoke.Syntax))
        {
            string id = (string)invoke.TargetMethod.GetAttributes()
                .Single(a => a.AttributeClass?.ToDisplayString() == typeof(CellAttribute).FullName)
                .ConstructorArguments.Single().Value!;
            return new object[]{id, Translate(invoke.Arguments.Single().Value)};
        }
        throw Error(op);
    }
    if (width > 0) {
        var ret = body.Descendants().OfType<IReturnOperation>().Last();
        if (ret.ReturnedValue is not IBinaryOperation { OperatorKind: BinaryOperatorKind.Add } sum)
            throw Error(ret);
        semantics.Add((width-1).ToString(), Translate(sum.RightOperand));
        File.WriteAllText("semantic.json", JsonSerializer.Serialize(semantics,
            new JsonSerializerOptions{ Encoder=System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }));
    }
    var lowered = method.Body!.ReplaceNodes(reads.Keys, (old, _) => SyntaxFactory.ParseExpression(reads[old]).WithTriviaFrom(old));
    var kernel = $$"""
    public sealed partial class Projection {
        private double Step(long month, double[] ring, {{string.Join(", ", args)}})
        #line {{method.Body!.GetLocation().GetLineSpan().StartLinePosition.Line+1}} "va.cs"
        {{lowered}}
        #line default
        public double[] Slice() {
            var output = new double[ProjLen()];
            var ring = new double[{{width}}];
            for (long month=0; month<output.Length; ++month) {
                {{string.Join("\n            ", inputs)}}
                output[month] = Step(month, ring, {{string.Join(", ", Enumerable.Range(0,args.Count).Select(i=>$"arg{i}"))}});
            }
            return output;
        }
    }
    """;
    return (kernel, width, flow.Blocks.Length, edges);
}

string Edit(int lag) => raw.Replace(original, original[..^1] + $" + (month >= {lag} ? 0.01 * Premiums(month - {lag}) : 0.0);");
foreach (var bad in new[]{ Edit(2).Replace("month >= 2 ?", "month >= 1 ?"),
                           raw.Replace(original, "month = 1; " + original) })
{
    try { Lower(bad); throw new Exception("accepted invalid edit"); }
    catch (InvalidDataException ex) { Console.WriteLine(JsonSerializer.Serialize(new{rejected=ex.Message})); }
}
foreach (int lag in new[]{0,1,2})
{
    var start = clock.Elapsed.TotalSeconds;
    var source = lag == 0 ? raw : Edit(lag);
    var plan = Lower(source);
    if (plan.width != (lag == 0 ? 0 : lag + 1)) throw new Exception("wrong history");
    File.WriteAllText($"lag{lag}.cs.txt", plan.source);
    var bound = clock.Elapsed.TotalSeconds;
    var image = ModelCompiler.Compile(source + "\n" + plan.source);
    using var assembly = new ModelAssembly(image.Image);
    var compiled = clock.Elapsed.TotalSeconds;
    const string root = "../../round2/va-inputs";
    var book = InputBook.Load(root, "../../native-study/fixtures/va.json");
    var worker = assembly.Create(book);
    var oracle = assembly.Create(book);
    var run = worker.GetType().GetMethod("Slice")!;
    var exp = oracle.Resolve("expenses");
    using var reference = new BinaryReader(File.OpenRead(root+"/results_shipped.bin"));
    double Read(int p, string name, int t) {
        reference.BaseStream.Position = 8L * ((p * 20 + Array.IndexOf(book.Quantities,name)) * 735 + t);
        return reference.ReadDouble();
    }
    int checks = 0, changed = 0;
    for (int p=0; p<23; p++) {
        worker.Reset(p);
        oracle.Reset(p);
        var output = (double[])run.Invoke(worker, null)!;
        for (int t=0; t<output.Length; t++) {
            double recursive = oracle.Query(new CellKey(exp,t));
            double expected = Read(p,"expenses",t);
            double addition = lag > 0 && t >= lag ? 0.01 * Read(p,"premiums",t-lag) : 0;
            if (addition != 0) changed++;
            expected += addition;
            if (!double.IsFinite(output[t]) || output[t] != recursive ||
                Math.Abs(output[t]-expected) > (expected == 0 ? 0 : 1e-6+1e-10*Math.Abs(expected)))
                throw new Exception($"row {p}, t {t}: {output[t]} {recursive} {expected}");
            checks++;
        }
    }
    if (checks != 14398 || lag > 0 && changed == 0) throw new Exception("missing coverage");
    Console.WriteLine(JsonSerializer.Serialize(new{lag, plan.width, plan.blocks, plan.edges, image.Revision,
        checks, changed, bind_s=bound-start, compile_s=compiled-bound, wall_s=clock.Elapsed.TotalSeconds-start}));
}
