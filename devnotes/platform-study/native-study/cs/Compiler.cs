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

    public static IReadOnlySet<int> MonthlyCellIds(string source)
    {
        var tree = CSharpSyntaxTree.ParseText(source);
        var semantic = Create("NativeDependencies", tree).GetSemanticModel(tree);
        return tree.GetRoot().DescendantNodes().OfType<MethodDeclarationSyntax>()
            .Where(m => IsCell(semantic.GetDeclaredSymbol(m))).Select((m, id) => (m, id))
            .Where(x => x.m.ParameterList.Parameters.FirstOrDefault()?.Identifier.Text == "month")
            .Select(x => x.id).ToHashSet();
    }

    public static CompilationResult Compile(string source, InputBook? loopBook = null, bool schedule = false, bool reportSchedule = true, InputBook? probeBook = null,
                                            bool fast = false, bool nativeRecursive = false)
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
        var histories = new Dictionary<string, string>(StringComparer.Ordinal);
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
                string relation = MonthRelationship(op);
                dependencies.Add(new(method.Identifier.Text, op.TargetMethod.Name, relation));
                if (loopBook is not null && relation.StartsWith("offset -", StringComparison.Ordinal))
                {
                    var extra = op.Arguments.Skip(1).ToArray();
                    if (extra.All(a => a.Value.ConstantValue.HasValue || a.Value is IPropertyReferenceOperation
                            { Instance: IPropertyReferenceOperation { Property.Name: "Assumptions" } }))
                    {
                        string args = string.Concat(extra.Select(a => $", {a.Value.Syntax}"));
                        string step = $"{op.TargetMethod.Name}(month{args});";
                        histories.TryAdd(step, step);
                    }
                    else if (extra.Length == 1 && extra[0].Value.Syntax.ToString() == "i" &&
                             declarations.Any(d => d.Method.Identifier.Text == "SubaccountId"))
                    {
                        string step = $"for (long key = 0; key < SubaccountCount(); key++) {op.TargetMethod.Name}(month, SubaccountId(key));";
                        histories.TryAdd(step, step);
                    }
                }
            }
        }
        double analysis = System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalSeconds;
        start = System.Diagnostics.Stopwatch.GetTimestamp();
        TemporalSchedule? program = null;
        if (schedule && loopBook is not null)
        {
            long probeStart = System.Diagnostics.Stopwatch.GetTimestamp();
            var monthly = declarations.Select((d, id) => (d.Method, id))
                .Where(x => x.Method.ParameterList.Parameters.FirstOrDefault()?.Identifier.Text == "month")
                .Select(x => x.id).ToHashSet();
            var seedImage = Compile(source);
            using var seed = new ModelAssembly(seedImage.Image);
            var calibration = probeBook ?? loopBook;
            if (!calibration.Quantities.SequenceEqual(loopBook.Quantities))
                throw new ArgumentException("Calibration and production output quantities differ");
            long discoverStart = System.Diagnostics.Stopwatch.GetTimestamp();
            var discoverJit = System.Runtime.JitInfo.GetCompilationTime();
            program = TemporalSchedule.Discover(seed.Create(calibration), calibration, monthly);
            if (reportSchedule) Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new {
                step = "static_schedule", seconds = System.Diagnostics.Stopwatch.GetElapsedTime(probeStart).TotalSeconds,
                seed_compile_s = seedImage.CompileSeconds, discovery_s = System.Diagnostics.Stopwatch.GetElapsedTime(discoverStart).TotalSeconds,
                discovery_jit_s = (System.Runtime.JitInfo.GetCompilationTime() - discoverJit).TotalSeconds,
                instances = program.Order.Length, state = program.Order.Count(x => x.CarriesState),
                warm = program.Order.Count(x => x.CarriesState && x.History > 0), flush = program.Flush, history = program.Order.Max(x => x.History)
            }));
            start = System.Diagnostics.Stopwatch.GetTimestamp();
        }
        var loop = loopBook is not null;
        var memberSlots = declarations.Select((d, i) => (d.Method, i)).ToDictionary(x => x.Method, x => x.i);
        var formulaErrors = new FastFormulaErrors();
        var renamed = ast.ReplaceNodes(memberSlots.Keys, (original, current) => {
            var computation = current.WithIdentifier(SyntaxFactory.Identifier("Compute" + original.Identifier.Text))
                .WithAttributeLists(default);
            return fast ? (MethodDeclarationSyntax)formulaErrors.Visit(computation)! : computation;
        });
        var imports = ((CompilationUnitSyntax)ast).Usings.Select(u => u.ToString()).Append("using NativeStudy;").Distinct();
        var wrapper = new StringBuilder(string.Join("\n", imports));
        wrapper.AppendLine("\nnamespace NativeStudy.Models; public sealed partial class Projection {");
        var evaluate = new StringBuilder("public override double Evaluate(CellKey key) => key.Cell switch {\n");
        var resolve = new StringBuilder("public override int Resolve(string name) => name switch {\n");
        string[] keys = ["A", "B", "C"];
        var nativeNames = identifiers.Select((identifier, i) => (identifier, name: declarations[i].Method.Identifier.Text))
            .ToDictionary(x => x.identifier, x => x.name);
        var reported = loopBook?.Quantities.Select(q => nativeNames[loopBook.Calls[q].Cell]).ToHashSet();
        var consumers = dependencies.ToLookup(edge => edge.Callee);
        bool inlineSingleUse = Environment.GetEnvironmentVariable("STUDY_CS_INLINE_SINGLE_USE") != "0";
        int singleUseCount = 0;
        for (int i = 0; i < declarations.Length; i++)
        {
            var method = declarations[i].Method;
            var parameters = method.ParameterList.Parameters;
            string args = string.Concat(parameters.Select(p => $", checked((int){p.Identifier.Text})"));
            string declaredType = method.ReturnType.ToString();
            string value = $"Read(new CellKey({i}{args}))";
            if (declaredType == "bool") value += " != 0.0";
            else if (declaredType == "long") value = $"(long){value}";
            if (!fast && loop)
            {
                var variants = program?.Order.Where(x => x.Key.Cell == i).ToArray();
                int scalarDepth = variants is { Length: 1 } && method.ParameterList.Parameters.Count == 1
                    && !variants[0].CarriesState && variants[0].History <= 1 ? variants[0].History : -1;
                string name = method.Identifier.Text;
                bool singleUse = inlineSingleUse && scalarDepth == 0 && !reported!.Contains(name)
                    && consumers[name].Count() == 1 && consumers[name].First().MonthRelationship == "same month";
                if (singleUse) singleUseCount++;
                AppendDirectCell(wrapper, method, i, scalarDepth, singleUse, nativeRecursive);
            }
            else if (!fast)
                wrapper.AppendLine($"public {declaredType} {method.Identifier}{method.ParameterList} => {value};");
            string expression = $"Compute{method.Identifier}({string.Join(", ", keys.Take(parameters.Count).Select(k => "key." + k))})";
            evaluate.AppendLine($"{i} => " + (declaredType == "bool" ? $"({expression} ? 1.0 : 0.0)" : expression) + ",");
            resolve.AppendLine($"\"{identifiers[i]}\" => {i},");
        }
        evaluate.Append("_ => throw new System.ArgumentOutOfRangeException(nameof(key)) };");
        resolve.Append("_ => throw new System.ArgumentException(name) };");
        wrapper.AppendLine($"public override int CellCount => {declarations.Length};");
        wrapper.Append(evaluate).Append(resolve);
        if (fast)
            FastMonthEmitter.Append(wrapper, loopBook!, program!, declarations.Select(d => d.Method).ToArray(), identifiers, dependencies, semantic);
        else if (loopBook is not null)
            AppendMonthLoop(wrapper, loopBook, nativeNames, declarations.Select(d => d.Method), nativeRecursive ? [] : histories.Values, program, nativeRecursive);
        if (schedule && reportSchedule) Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new {
            step = "static_storage", direct_single_use_cells = singleUseCount
        }));
        wrapper.Append('}');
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

    private static void AppendDirectCell(StringBuilder wrapper, MethodDeclarationSyntax method, int index, int scalarDepth, bool singleUse, bool nativeRecursive)
    {
        string name = method.Identifier.Text;
        string type = method.ReturnType.ToString();
        string[] args = method.ParameterList.Parameters.Select(p => p.Identifier.Text).ToArray();
        string values = string.Join(", ", args);
        if (singleUse)
        {
            // A same-month value with a single consumer and no history can
            // remain in the native expression instead of a tagged cache slot.
            wrapper.AppendLine($"public {type} {name}{method.ParameterList} => Compute{name}({values});");
            return;
        }
        string cache = $"cache{index}";
        bool invariant = args.Length == 0;
        string dense = "";
        if (nativeRecursive && args.Length == 1)
        {
            wrapper.AppendLine($$"""
                private RecursiveMemo<{{type}}> recursive{{index}};
                private {{type}} FillRecursive{{index}}(ref RecursiveMemo<{{type}}>.Entry entry, long {{args[0]}})
                {
                    if (entry.Epoch == -LoopEpoch) throw DependencyCycle("{{name}}");
                    entry.Epoch = -LoopEpoch;
                    try
                    {
                        {{type}} value = Compute{{name}}({{args[0]}});
                        entry.Value = value;
                        entry.Epoch = LoopEpoch;
                        return value;
                    }
                    catch { entry.Epoch = 0; throw; }
                }
                """);
            dense = $$"""
                long offset = {{args[0]}} + 8;
                if ((ulong)offset < (uint)recursiveWidth)
                {
                    ref var entry = ref recursive{{index}}.At((int)offset, recursiveWidth);
                    return entry.Epoch == LoopEpoch ? entry.Value : FillRecursive{{index}}(ref entry, {{args[0]}});
                }
                """;
        }
        wrapper.AppendLine(invariant || scalarDepth >= 0
            ? $"private LoopCache<{type}>.Slot {cache};"
            : $"private LoopCache<{type}> {cache};");
        if (scalarDepth == 1) wrapper.AppendLine($"private LoopCache<{type}>.Slot {cache}Odd;");
        string lookup = args.Length switch {
            0 => cache,
            1 when scalarDepth == 0 => cache,
            1 when scalarDepth == 1 => $"(({values} & 1) == 0 ? ref {cache} : ref {cache}Odd)",
            1 => $"{cache}.ForMonth({values})",
            _ => $"{cache}.ForKey({values})",
        };
        string keysMatch = string.Concat(args.Select((arg, axis) => $" && slot.{(char)('A' + axis)} == {arg}"));
        // A guarded active slot catches a true cycle. Overlapping active keys
        // use the recursive engine via the checked policy fallback.
        wrapper.AppendLine($$"""
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
            public {{type}} {{name}}{{method.ParameterList}}
            {
                {{dense}}
                ref var slot = ref {{lookup}};
                if (slot.Epoch == LoopEpoch{{keysMatch}}) return slot.Value;
                return Fill{{index}}(ref slot{{(invariant ? "" : ", " + values)}});
            }
            private {{type}} Fill{{index}}(ref LoopCache<{{type}}>.Slot slot{{(invariant ? "" : ", " + string.Join(", ", method.ParameterList.Parameters))}})
            {
                if (slot.Epoch == -LoopEpoch)
                {
                    if (true{{keysMatch}}) throw DependencyCycle("{{name}}");
                    return Collide{{index}}({{values}});
                }
                {{string.Join(" ", args.Select((arg, axis) => $"slot.{(char)('A' + axis)} = {arg};"))}}
                slot.Epoch = -LoopEpoch;
                try
                {
                    var value = Compute{{name}}({{values}});
                    slot.Value = value;
                    slot.Epoch = LoopEpoch;
                    return value;
                }
                catch { slot.Epoch = 0; throw; }
            }
            private {{type}} Collide{{index}}{{method.ParameterList}} => RecoverCollision(
                new CellKey({{index}}{{string.Concat(args.Select(a => $", checked((int){a})"))}}), () => Compute{{name}}({{values}}));
            """);
    }

    private static void AppendMonthLoop(StringBuilder wrapper, InputBook book, Dictionary<string, string> names,
                                        IEnumerable<MethodDeclarationSyntax> cells, IEnumerable<string> histories, TemporalSchedule? program,
                                        bool nativeRecursive)
    {
        var declarations = cells.ToArray();
        var returns = declarations.ToDictionary(c => c.Identifier.Text, c => c.ReturnType.ToString());
        int flush = program?.Flush ?? 0;
        bool hasSubaccounts = declarations.Any(c => c.Identifier.Text == "SubaccountId");
        string subaccounts = program is not null && hasSubaccounts ? "ulong funds = 0; for (long j = 0; j < SubaccountCount(); j++) { long id = SubaccountId(j); if ((ulong)id < 64) funds |= 1UL << (int)id; }" : "";
        if (nativeRecursive) wrapper.AppendLine("private int recursiveWidth;");
        wrapper.AppendLine($$"""
            public override void ProjectCompiled(int months, System.Span<double> output, bool accumulate)
            {
                {{(nativeRecursive ? "recursiveWidth = checked(months + 16);" : "")}}
                long horizon = {{names["proj_len"]}}();
                if (horizon < 0 || horizon > months) throw new System.InvalidOperationException("Invalid projection horizon");
                {{subaccounts}}
                for (int month = 0; month < horizon + {{flush}}; month++)
                {
            """);
        if (program is null)
        {
            foreach (var history in histories) wrapper.AppendLine(history);
        }
        else
        {
            // Same-tick dependencies are direct calls from these historical
            // producers and need no unconditional evaluation of their own.
            foreach (var instance in program.Order.Where(node => node.CarriesState && node.History > 0))
            {
                var method = declarations[instance.Key.Cell];
                string time = $"month - {instance.Delay}";
                string args = string.Concat(new[]{instance.Key.B, instance.Key.C}
                    .Take(method.ParameterList.Parameters.Count - 1).Select(a => $", {a}L"));
                string covered = hasSubaccounts && method.ParameterList.Parameters.ElementAtOrDefault(1)?.Identifier.Text == "i"
                    && (uint)instance.Key.B < 64 ? $" && (funds & {1UL << instance.Key.B}UL) != 0" : "";
                wrapper.AppendLine($"if (month >= {instance.Delay} && {time} < horizon + {instance.Tail}{covered}) " +
                    $"Warm{instance.Key.Cell}({time}{args});");
            }
        }
        for (int i = 0; i < book.Quantities.Length; i++)
        {
            var call = book.Calls[book.Quantities[i]];
            string method = names[call.Cell];
            string args = string.Concat(call.Arguments.Select(a => $", {a}L"));
            int delay = program?.OutputDelays[i] ?? 0;
            string month = delay == 0 ? "month" : $"(month - {delay})";
            string expression = $"{method}({month}{args})";
            if (returns[method] == "bool") expression = $"({expression} ? 1.0 : 0.0)";
            string guard = program is null ? "" : $"if (month >= {delay} && {month} < horizon) ";
            wrapper.AppendLine($"{guard}{{ ref double destination = ref output[{i} * months + {month}]; double value = {expression}; destination = accumulate ? destination + value : value; }}");
        }
        wrapper.AppendLine("} }");
        if (program is not null)
        {
            foreach (int id in program.Order.Where(node => node.CarriesState && node.History > 0).Select(node => node.Key.Cell).Distinct())
            {
                var method = declarations[id];
                string args = string.Join(", ", method.ParameterList.Parameters.Select(p => p.Identifier.Text));
                wrapper.AppendLine($$"""
                    private void Warm{{id}}{{method.ParameterList}}
                    {
                        try { {{method.Identifier.Text}}({{args}}); }
                        catch (System.Exception error) when (error is System.ArgumentException or System.ArithmeticException or System.IndexOutOfRangeException) { }
                    }
                    """);
            }
        }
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
