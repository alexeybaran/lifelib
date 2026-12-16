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
    public static Compiled Compile(string source,string path,InputBook book,string[] extra,string[] discrete,
        bool recursive,string folder)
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
        var rewritten=ast.ReplaceNodes(cells.Values,(old,current)=>current.WithAttributeLists(default)
            .WithIdentifier(SyntaxFactory.Identifier("Compute"+old.Identifier.Text)));
        var gen=new StringBuilder("using System; using NativeStudy; namespace NativeStudy.Models; public sealed partial class Projection {\n");
        var layout=new List<object>();
        foreach(var (label,m) in cells)
        {
            var parameters=m.ParameterList.Parameters;
            string name=m.Identifier.Text, result=m.ReturnType.ToString();
            string args=string.Join(",",parameters.Select(p=>p.Identifier.Text));
            string keytype=string.Join(",",parameters.Select(p=>p.Type!.ToString()));
            string key=parameters.Count switch {0=>"0",1=>args,_=>"("+args+")"};
            keytype=parameters.Count switch {0=>"int",1=>keytype,_=>"("+keytype+")"};
            var signature=$"public {result} {name}{m.ParameterList}";
            if(!seen.Contains(m))
            {
                gen.AppendLine($"{signature} => Compute{name}({args});");
                continue;
            }
            int width=1;
            if(!recursive&&parameters.Count>0)
            {
                int target=Math.Max(16,sizes.GetValueOrDefault(m));
                if(parameters.Count>1) target*=16;
                while(width<target) width*=2;
            }
            layout.Add(new{label,keytype,result,width});
            string index=parameters.Count==0?"0":string.Join("+",parameters.Select((p,i)=>$"({p.Identifier}.GetHashCode()*{(i==0?1:i==1?17:71)})"));
            string memo="memo"+name;
            gen.AppendLine($"private readonly Memo<{keytype},{result}> {memo}=new({width});");
            if(recursive)
            {
                gen.AppendLine($"{signature} => {memo}.Sparse(Epoch,{key},()=>Compute{name}({args}));");
                continue;
            }
            gen.AppendLine($$"""
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
            {{signature}}
            {
                ref var slot=ref {{memo}}.Ring[{{index}} & {{width-1}}];
                if(slot.Stamp==Epoch && slot.Key=={{key}}) return slot.Value;
                return Fill{{name}}({{args}});
            }
            private {{result}} Overlap{{name}}{{m.ParameterList}}=>{{memo}}.Sparse(Epoch,{{key}},()=>Compute{{name}}({{args}}));
            private {{result}} Fill{{name}}{{m.ParameterList}}
            {
                ref var slot=ref {{memo}}.Ring[{{index}} & {{width-1}}];
                if(slot.Stamp == -Epoch)
                {
                    if(slot.Key=={{key}}) throw new InvalidOperationException("cycle in {{name}}");
                    return Overlap{{name}}({{args}});
                }
                slot.Key={{key}};
                slot.Stamp=-Epoch;
                try {
                    var value=Compute{{name}}({{args}});
                    slot.Value=value;
                    slot.Stamp=Epoch;
                    return value;
                } catch { slot.Stamp=0; throw; }
            }
            """);
        }
        gen.AppendLine("""
            public override long Run(int months,Span<double> output,Span<long> diagnostics)
            {
                var n=ProjLen();
                if(n<0||n>months) throw new ArgumentOutOfRangeException(nameof(months));
                for(long month=0;month<n;month++)
                {
            """);
        int count=book.Quantities.Length+extra.Length;
        var schedule=Enumerable.Range(0,roots.Length).OrderBy(i=>recursive?i:order.IndexOf(cells[roots[i].Cell])).ToArray();
        foreach(int i in schedule)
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
        gen.AppendLine("}return PointId(); }}");
        Directory.CreateDirectory(folder);
        File.WriteAllText($"{folder}/Generated.cs",gen.ToString());
        File.WriteAllText($"{folder}/Formulas.cs",rewritten.ToFullString());
        File.WriteAllText($"{folder}/plan.json",Json(new{edges,layout,schedule,roots=roots.Select(r=>r.Cell),order=order.Select(m=>m.Identifier.Text)}));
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
