using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;
using System.Text;
using System.Text.Json;
using System.Security.Cryptography;
using System.Diagnostics;
using System.Runtime.Loader;

namespace NativeStudy;

public sealed class Compiled(byte[] image) : IDisposable
{
    readonly AssemblyLoadContext context=new("Model",true);
    Type? compiled;
    public PolicyProjection Create(InputBook book)
    {
        compiled ??= context.LoadFromStream(new MemoryStream(image)).GetType("NativeStudy.Models.Projection",true)!;
        return (PolicyProjection)Activator.CreateInstance(compiled,book)!;
    }
    public void Dispose()=>context.Unload();
}

public static class Compiler
{
    static readonly MetadataReference[] Refs=((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!)
        .Split(Path.PathSeparator).Append(typeof(PolicyProjection).Assembly.Location).Distinct()
        .Select(p=>MetadataReference.CreateFromFile(p)).ToArray();
    static CSharpCompilation Build(params SyntaxTree[] trees)=>
        CSharpCompilation.Create("Policy",trees,Refs,new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary,
            deterministic:true,optimizationLevel:OptimizationLevel.Release));
    public static string Hash(byte[] bytes)=>Convert.ToHexString(SHA256.HashData(bytes));
    public static string Json(object o)=>JsonSerializer.Serialize(o);

    public static Compiled OpenVerified(string folder, string? expectedSource = null)
    {
        using var identity = JsonDocument.Parse(File.ReadAllBytes($"{folder}/identity.json"));
        var image = File.ReadAllBytes($"{folder}/Policy.dll");
        Check("source", Hash(File.ReadAllBytes($"{folder}/Source.cs")));
        if (expectedSource is not null) Check("source", expectedSource);
        Check("plan", Hash(File.ReadAllBytes($"{folder}/plan.json")));
        Check("formulas", Hash(File.ReadAllBytes($"{folder}/Formulas.cs")));
        Check("generated", Hash(File.ReadAllBytes($"{folder}/Generated.cs")));
        Check("image", Hash(image));
        return new Compiled(image);

        void Check(string field, string actual)
        {
            if (identity.RootElement.GetProperty(field).GetString() != actual)
                throw new InvalidDataException($"{folder}: stale or mismatched {field}");
        }
    }

    public static Compiled Compile(string source,string path,InputBook book,string[] extra,string[] discrete,
        bool recursive,string folder, bool instrument = false, string cache = "dense")
    {
        var clock=Stopwatch.StartNew();
        var tree=CSharpSyntaxTree.ParseText(source,path:path);
        var bound=Build(tree);
        var model=bound.GetSemanticModel(tree);
        var ast=tree.GetRoot();
        var methods=ast.DescendantNodes().OfType<MethodDeclarationSyntax>()
            .Where(m=>model.GetDeclaredSymbol(m)?.ContainingType.Name=="Projection").ToArray();
        // The abstract report entry point is supplied by the generator.
        var errors=bound.GetDiagnostics().Where(d=>d.Severity==DiagnosticSeverity.Error&&d.Id!="CS0534").ToArray();
        if(errors.Length>0) throw new InvalidDataException(string.Join("\n",errors.AsEnumerable()));
        var cells=new Dictionary<string,MethodDeclarationSyntax>();
        foreach(var method in methods)
        {
            var symbol=model.GetDeclaredSymbol(method)!;
            var attr=symbol.GetAttributes().SingleOrDefault(a=>a.AttributeClass?.ToString()==typeof(CellAttribute).FullName);
            if(attr==null) continue;
            cells.Add((string)attr.ConstructorArguments[0].Value!,method);
            foreach(var cast in method.DescendantNodes().OfType<CastExpressionSyntax>())
                if(model.GetOperation(cast) is IConversionOperation { Operand.Type.SpecialType:SpecialType.System_Double,
                    Type.SpecialType:SpecialType.System_Int64 or SpecialType.System_Int32 } c && c.Operand is not IInvocationOperation { TargetMethod.Name: "Ceiling", TargetMethod.ContainingType.Name:"Math" })
                    throw new InvalidDataException($"{cast.GetLocation().GetLineSpan()} unsafe amount narrowing: {cast}");
        }
        var bind=clock.Elapsed.TotalSeconds;
        var seen=new HashSet<MethodDeclarationSyntax>();
        var order=new List<MethodDeclarationSyntax>();
        var edges=new List<object>();
        var sizes=new Dictionary<MethodDeclarationSyntax,int>();
        void Visit(MethodDeclarationSyntax method)
        {
            if(!seen.Add(method)) return;
            foreach(var call in method.DescendantNodes().OfType<InvocationExpressionSyntax>())
            {
                if(model.GetOperation(call) is not IInvocationOperation op ||
                    op.TargetMethod.ContainingType.Name!="Projection" ||
                    op.TargetMethod.DeclaringSyntaxReferences.SingleOrDefault()?.GetSyntax() is not MethodDeclarationSyntax target)
                    continue;
                int? offset=null;
                if(op.TargetMethod.Parameters.FirstOrDefault()?.Name=="month")
                {
                    var first=op.Arguments.Single(a=>a.Parameter!.Ordinal==0).Value;
                    if(first is IParameterReferenceOperation { Parameter.Name:"month" }) offset=0;
                    if(first is IBinaryOperation { LeftOperand:IParameterReferenceOperation { Parameter.Name:"month" },
                        RightOperand.ConstantValue.HasValue:true } b && b.OperatorKind is BinaryOperatorKind.Add or BinaryOperatorKind.Subtract)
                        offset=checked(Convert.ToInt32(b.RightOperand.ConstantValue.Value)*(b.OperatorKind==BinaryOperatorKind.Add?1:-1));
                    int depth=offset.HasValue?Math.Abs(offset.Value)+1:32;
                    sizes[target]=Math.Max(sizes.GetValueOrDefault(target),Math.Min(depth,1024));
                }
                edges.Add(new{from=method.Identifier.Text,target=op.TargetMethod.ToString(),result=op.Type?.ToString(),
                    offset,site=call.GetLocation().GetLineSpan().ToString(),args=op.Arguments.Select(a=>a.Syntax.ToString()).ToArray(),
                    guards=call.Ancestors().Where(n=>n is IfStatementSyntax or ConditionalExpressionSyntax or ForStatementSyntax)
                        .Select(n=>n.GetLocation().GetLineSpan().StartLinePosition.Line+1).ToArray()});
                Visit(target);
            }
            order.Add(method);
        }
        Visit(cells["proj_len"]);
        Visit(cells["point_id"]);
        var roots=book.Quantities.Select(q=>book.Calls[q]).Concat(extra.Concat(discrete).Select(q=>(Cell:q,Arguments:Array.Empty<long>()))).ToArray();
        foreach(var root in roots) Visit(cells[root.Cell]);
        var analyze=clock.Elapsed.TotalSeconds;
        var rewritten=recursive ? ast.ReplaceNodes(cells.Values,(old,current)=>current.WithAttributeLists(default)
            .WithIdentifier(SyntaxFactory.Identifier("Compute"+old.Identifier.Text))) : ast;
        var gen=new StringBuilder("#nullable enable\nusing System; using System.IO; using NativeStudy; namespace NativeStudy.Models; public sealed partial class Projection {\n");
        var layout=new List<object>();
        int count=book.Quantities.Length+extra.Length;
        object plan;
        if (recursive)
        {
            bool pilot = Environment.GetEnvironmentVariable("CS_PILOT_REPLAY") == "1";
            bool inline = !pilot && RecursiveHot.Enabled(cache) && Environment.GetEnvironmentVariable("CS_INLINE_SAFE") == "1";
            bool wide = inline && Environment.GetEnvironmentVariable("CS_WIDE") == "1";
            bool turbo = wide && Environment.GetEnvironmentVariable("CS_TURBO") == "1";
            var safe = inline ? RecursiveInline.Prove(model, cells.Values, wide, turbo) : null;
            // Direct arrays are reserved for reached, month-indexed dependencies.
            // Report-only, sparse and high-dimensional requests keep toolkit storage.
            var direct = wide ? cells.Values.Where(m => RecursiveEmitter.SupportsToolkit(m)
                && m.ParameterList.Parameters.Count <= 2 && sizes.TryGetValue(m, out int depth)
                && (depth > 1 || m.ParameterList.Parameters.Count == 2)).ToHashSet() : null;
            if (turbo)
            {
                // Specialize the remaining reached Pilot.Runtime tables, including
                // ordinal keys. No assumptions about valid ranges enter the model.
                // Keep the growing memo for exceptionally large three-key domains.
                foreach (var m in cells.Values.Where(m => seen.Contains(m) && RecursiveEmitter.SupportsToolkit(m)))
                {
                    var args = m.ParameterList.Parameters;
                    if (args.Count == 1 && sizes.GetValueOrDefault(m) == 1) continue;
                    if (args.Count == 3 && book.Months > 4096) continue;
                    direct!.Add(m);
                }
            }
            if (pilot)
            {
                if (cache!="dense") throw new InvalidDataException("Pilot replay requires the tuned cache");
                gen.Replace("class Projection {","class Projection : Pilot.Runtime.IItem {");
                RecursivePilot.Emit(gen,model,cells,layout,roots.Take(count).ToArray(),instrument);
            }
            else
            {
                if (RecursiveHot.Enabled(cache)) rewritten = RecursiveHot.Prepare(ast, model, cells, sizes, gen, layout, safe, direct, turbo);
                foreach(var (label,m) in cells)
                    RecursiveEmitter.Append(gen, m, label, book.Months, layout, instrument, cache,
                        sizes.GetValueOrDefault(m)==1, safe?.Contains(m)==true, direct?.Contains(m)==true);
            }
            gen.AppendLine("""
                public override long Run(int months,Span<double> output,Span<long> diagnostics)
                {
                    var n=ProjLen();
                    if(n<0||n>months) throw new ArgumentOutOfRangeException(nameof(months));
                    for(long month=0;month<n;month++)
                    {
                """);
            for(int i=0;i<roots.Length;i++)
            {
                var root=roots[i];
                var m=cells[root.Cell];
                string args=string.Concat(root.Arguments.Select(k=>$",{k}L"));
                string call=$"{m.Identifier}(month{args})";
                if(m.ReturnType.ToString()=="bool") call=$"({call}?1L:0L)";
                if(i>=count && m.ReturnType.ToString()=="double") call=$"Exact({call})";
                string slot=i<count?$"output[{i}*months+(int)month]":$"diagnostics[{i-count}*months+(int)month]";
                gen.AppendLine($"{slot}={call};");
            }
            gen.AppendLine("}return PointId(); }");
            plan=new { edges, layout, roots=roots.Select(r=>r.Cell), order=order.Select(m=>m.Identifier.Text) };
            if (safe is not null)
                plan=new { edges, layout, roots=roots.Select(r=>r.Cell), order=order.Select(m=>m.Identifier.Text),
                    inlineSafe=cells.Values.Where(m=>safe.Contains(m) && (m.ParameterList.Parameters.Count==0 ||
                        RecursiveEmitter.SupportsToolkit(m))).Select(m=>m.Identifier.Text) };
        }
        else
        {
            var emitter = new ScheduledEmitter(model, book);
            plan = emitter.Append(gen, cells, roots, count);
            rewritten = emitter.PoisonDemandMethods(ast);
        }
        gen.AppendLine("public override long ProjectionLength() => ProjLen(); }");
        Directory.CreateDirectory(folder);
        File.WriteAllText($"{folder}/Generated.cs",gen.ToString());
        File.WriteAllText($"{folder}/Formulas.cs",rewritten.ToFullString());
        File.WriteAllText($"{folder}/plan.json",Json(plan));
        var generated=clock.Elapsed.TotalSeconds;
        var compiled=Build(CSharpSyntaxTree.ParseText(rewritten.ToFullString(),null,path),
            CSharpSyntaxTree.ParseText(gen.ToString(),path:"Generated.cs"));
        using var output=new MemoryStream();
        var emit=compiled.Emit(output);
        if(!emit.Success) throw new InvalidDataException(string.Join("\n",emit.Diagnostics.Where(d=>d.Severity==DiagnosticSeverity.Error)));
        var image=output.ToArray();
        File.WriteAllBytes($"{folder}/Policy.dll",image);
        Console.WriteLine(Json(new{path,recursive,source=Hash(Encoding.UTF8.GetBytes(source)),plan=Hash(File.ReadAllBytes($"{folder}/plan.json")),
            image=Hash(image),bind,analysis=analyze-bind,generation=generated-analyze,emit=clock.Elapsed.TotalSeconds-generated,
            reachable=order.Count,edges=edges.Count}));
        return new Compiled(image);
    }
}
