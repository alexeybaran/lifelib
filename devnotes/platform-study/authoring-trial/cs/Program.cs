using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;
using NativeStudy;

var refs = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!)
    .Split(Path.PathSeparator).Select(path => MetadataReference.CreateFromFile(path)).ToArray();
string[] roots = ["expenses", "phi_glwb", "phi_glwb_vix", "av_pp", "is_wd_year", "bonus_pp", "lapse_wd_factor"];
string Snake(string s) => Regex.Replace(s, "(?<!^)[A-Z]", "_$0").ToLowerInvariant();
string Name(string s) => s == "month" ? "t" : s;
string? Cell(IMethodSymbol s) => (string?)s.GetAttributes()
    .SingleOrDefault(a => a.AttributeClass?.ToDisplayString() == typeof(CellAttribute).FullName)
    ?.ConstructorArguments.Single().Value;
string Location(SyntaxNode n) => n.GetLocation().GetLineSpan().ToString();
InvalidDataException Invalid(SyntaxNode n) => new($"{Location(n)} unsupported {n}");
string TypeName(ITypeSymbol t) => t.SpecialType switch {
    SpecialType.System_Int64 => "int", SpecialType.System_Double => "float",
    SpecialType.System_Boolean => "bool", _ => throw new InvalidDataException(t.ToString())
};

object Bind(string src, string path, out Dictionary<string,string> cells)
{
    var tree = CSharpSyntaxTree.ParseText(src,path:path);
    var compilation = CSharpCompilation.Create("Bound",[tree],refs);
    var model = compilation.GetSemanticModel(tree);
    var methods = tree.GetRoot().DescendantNodes().OfType<MethodDeclarationSyntax>()
        .ToDictionary(m => m.Identifier.Text);
    var todo = new Queue<MethodDeclarationSyntax>(methods.Values.Where(m =>
        roots.Contains(Cell(model.GetDeclaredSymbol(m)!))));
    var binding = new Dictionary<string,object>();
    cells = new();
    while (todo.TryDequeue(out var method))
    {
        var symbol = model.GetDeclaredSymbol(method)!;
        var id = Cell(symbol) ?? Snake(symbol.Name);
        if (binding.ContainsKey(id)) continue;
        var errors = model.GetDiagnostics(method.Span).Where(d => d.Severity == DiagnosticSeverity.Error).ToList();
        if (errors.Count != 0) throw new InvalidDataException(string.Join("\n",errors));
        var body = (IMethodBodyOperation)model.GetOperation(method)!;
        var edges = new List<object>();
        string Invoke(IInvocationOperation op)
        {
            var target = op.TargetMethod;
            if (op.Arguments.Any(a => a.Parameter?.Ordinal != op.Arguments.IndexOf(a))) throw Invalid(op.Syntax);
            var p = op.Arguments.Select(a => Expr(a.Value)).ToArray();
            string? name = Cell(target);
            if (name == null)
            {
                if (target.ContainingType.ToDisplayString() == "System.Math" && target.Name is "Min" or "Max")
                    name = target.Name.ToLowerInvariant();
                else if (target.ContainingType.Name == "PolicyProjection" && target.Name == "PeriodIndex")
                    return $"({p[0]} // {p[1]})";
                else if (target.ContainingType.Name == "Projection" && methods.TryGetValue(target.Name,out var helper))
                {
                    todo.Enqueue(helper);
                    name = Snake(target.Name);
                }
                else throw Invalid(op.Syntax);
            }
            edges.Add(new { target=target.ToString(), name, args=p, location=Location(op.Syntax),
                returns=target.ReturnType.ToString(), guards=op.Syntax.Ancestors().Select(a =>
                a switch { IfStatementSyntax i => i.Condition.ToString(), ConditionalExpressionSyntax c =>
                    c.Condition.ToString(), ForStatementSyntax f => f.Condition!.ToString(), _ => null })
                    .Where(x=>x!=null) });
            return $"{name}({string.Join(", ",p)})";
        }
        string Expr(IOperation op) => op switch {
            IInvocationOperation i => Invoke(i),
            ILocalReferenceOperation l => l.Local.Name,
            IParameterReferenceOperation p => Name(p.Parameter.Name),
            IPropertyReferenceOperation p when p.Property.ContainingType.Name == "ProductAssumptions" =>
                Snake(p.Property.Name),
            ILiteralOperation l => l.ConstantValue.Value is bool b ? (b ? "True":"False") : l.Syntax.ToString(),
            IConversionOperation c when c.Conversion.IsIdentity || c.Conversion.IsNumeric &&
                (c.Conversion.IsImplicit || c.Type?.SpecialType == SpecialType.System_Double) => Expr(c.Operand),
            IBinaryOperation b when b.OperatorMethod == null => $"({Expr(b.LeftOperand)} " +
                (b.OperatorKind switch {
                    BinaryOperatorKind.Add=>"+", BinaryOperatorKind.Subtract=>"-", BinaryOperatorKind.Multiply=>"*",
                    BinaryOperatorKind.Divide when b.Type?.SpecialType==SpecialType.System_Double=>"/",
                    BinaryOperatorKind.ConditionalOr=>"or", BinaryOperatorKind.ConditionalAnd=>"and",
                    BinaryOperatorKind.Equals=>"==", BinaryOperatorKind.NotEquals=>"!=",
                    BinaryOperatorKind.GreaterThan=>">", BinaryOperatorKind.LessThan=>"<",
                    BinaryOperatorKind.GreaterThanOrEqual=>">=", BinaryOperatorKind.LessThanOrEqual=>"<=",
                    _=>throw Invalid(op.Syntax) }) + $" {Expr(b.RightOperand)})",
            IUnaryOperation {OperatorKind: UnaryOperatorKind.Not} u => $"(not {Expr(u.Operand)})",
            IConditionalOperation c => $"({Expr(c.WhenTrue)} if {Expr(c.Condition)} else {Expr(c.WhenFalse!)})",
            _=>throw Invalid(op.Syntax)
        };
        string E(ExpressionSyntax e) => Expr(model.GetOperation(e)!);
        string Statement(StatementSyntax s,string pad)
        {
            string Nested(StatementSyntax child) => Statement(child,pad+"    ");
            switch(s)
            {
                case BlockSyntax b: return string.Concat(b.Statements.Select(st=>Statement(st,pad)));
                case LocalDeclarationStatementSyntax d:
                    var v=d.Declaration.Variables.Single();
                    var val=v.Initializer!.Value;
                    return val.IsKind(SyntaxKind.DefaultLiteralExpression) ? "" : $"{pad}{v.Identifier} = {E(val)}\n";
                case ExpressionStatementSyntax {Expression:AssignmentExpressionSyntax a}
                    when a.IsKind(SyntaxKind.SimpleAssignmentExpression) && model.GetOperation(a.Left) is ILocalReferenceOperation:
                    return $"{pad}{E(a.Left)} = {E(a.Right)}\n";
                case ReturnStatementSyntax r: return $"{pad}return {E(r.Expression!)}\n";
                case IfStatementSyntax i:
                    return $"{pad}if {E(i.Condition)}:\n"+Nested(i.Statement)+
                        (i.Else==null?"":pad+"else:\n"+Nested(i.Else.Statement));
                case ForStatementSyntax f when f.Condition is BinaryExpressionSyntax test &&
                    test.IsKind(SyntaxKind.LessThanExpression):
                    var vars=f.Declaration!.Variables;
                    string key=vars[0].Identifier.Text;
                    if(test.Left.ToString()!=key || f.Incrementors.Single().ToString()!=key+" += 1") throw Invalid(f);
                    string start=E(vars[0].Initializer!.Value);
                    string end=vars.Count switch {
                        1=> E(test.Right),
                        2 when vars[1].Identifier.Text==test.Right.ToString()=> E(vars[1].Initializer!.Value),
                        _=>throw Invalid(f)
                    };
                    return $"{pad}for {key} in range({(start=="0"?"":start+", ")}{end}):\n"+Nested(f.Statement);
                case ThrowStatementSyntax { Expression:ObjectCreationExpressionSyntax o }:
                    string exc=o.Type.ToString() switch {
                        "ArgumentException"=>"ValueError","DivideByZeroException"=>"ZeroDivisionError",
                        _=>throw Invalid(o)
                    };
                    return $"{pad}raise {exc}{o.ArgumentList}\n";
                default: throw Invalid(s);
            }
        }
        bool typed=Cell(symbol)==null;
        var pars=symbol.Parameters.Select(p=>Name(p.Name)+(typed?": "+TypeName(p.Type):""));
        string signature=$"def {id}({string.Join(", ",pars)})"+(typed?" -> "+TypeName(symbol.ReturnType):"");
        string doc=method.GetLeadingTrivia().ToFullString().Contains("///")?"    \"Opening VIX rate\"\n":"";
        cells.Add(id,signature+":\n"+doc+Statement(method.Body!,"    "));
        binding.Add(id,new { method=symbol.ToString(), location=Location(method), returns=symbol.ReturnType.ToString(),
            edges, conversions=body.Descendants().OfType<IConversionOperation>().Select(c=>
                new { from=c.Operand.Type?.ToString(), to=c.Type?.ToString(), c.IsImplicit, location=Location(c.Syntax) }),
            guards=body.Descendants().OfType<IConditionalOperation>().Select(c=>c.Condition.Syntax.ToString()) });
    }
    if (roots.Except(cells.Keys).Any()) throw new InvalidDataException("missing roots");
    return binding;
}

if (args[1]=="--contracts")
{
    string Source(string name)=>File.ReadAllText(Path.Combine(args[0],name+".cs"));
    InputBook Data()=>InputBook.Load("../../round2/va-inputs","../../native-study/fixtures/va.json");
    string amount=Source("amount1");
    var failures=new List<string>();
    foreach (var bad in new [] {amount.Replace("FeeHelper(double x)","FeeHelper(long x)"),
                                amount.Replace("FeeHelper(Premiums(month - 2))","FeeHelper(true)")})
    {
        try {
            Bind(bad,"negative.cs",out _);
            throw new Exception("accepted ill-typed call");
        }
        catch(InvalidDataException ex) when(ex.Message.Contains("CS1503")) { failures.Add(ex.Message); }
    }
    const double x=19324.641075617797;
    const long large=9007199254740993;
    string probe=amount+"""
        
        public sealed partial class Projection {
            public (double,long,bool) Probe(double amount,long id,bool flag) {
                return (FeeHelper(amount),id,flag);
            }
        }
        """;
    using var typed=new ModelAssembly(ModelCompiler.Compile(probe).Image);
    var w=typed.Create(Data());
    var method=w.GetType().GetMethod("Probe")!;
    foreach(bool bit in new[]{true,false})
    {
        var result=((double,long,bool))method.Invoke(w,[x,large,bit])!;
        if(result!=(.01*x,large,bit)) throw new Exception("narrowed");
    }
    var weak=Source("guard").Replace("month >= 2 ? PartialFee","month >= 1 ? PartialFee");
    var tree=CSharpSyntaxTree.ParseText(weak,path:"weak.cs");
    var guard=tree.GetRoot().DescendantNodes().OfType<ThrowStatementSyntax>()
        .Single(t=>t.ToString().Contains("eager history"));
    using var broken=new ModelAssembly(ModelCompiler.Compile(weak).Image);
    var invalid=broken.Create(Data());
    invalid.Reset(0);
    try {
        invalid.Query(new CellKey(invalid.Resolve("expenses"),1));
        throw new Exception("weak guard executed");
    }
    catch(ArgumentException ex) when(ex.Message=="eager history")
    {
        failures.Add($"{Location(guard)} PartialFee policy 1 month 1 {ex.Message}");
    }
    var saved=ModelCompiler.Compile(Source("month1"));
    var derived=ModelCompiler.Compile(Source("override"));
    using var parent=new ModelAssembly(saved.Image);
    using var child=new ModelAssembly(derived.Image);
    using var restored=new ModelAssembly(ModelCompiler.Compile(Source("restore")).Image);
    var regular=Data();
    var changed=Data();
    changed.SetAssumption("phi_glwb_curr",JsonSerializer.SerializeToElement(.0135));
    var a=parent.Create(regular);
    var b=child.Create(changed);
    var c=restored.Create(regular);
    double Net(PolicyProjection s)
    {
        s.Reset(5);
        var key=s.Resolve("net_cf");
        for(int i=0;i<2;++i) s.Query(new CellKey(key,i));
        return s.Query(new CellKey(key,2));
    }
    double original=Net(a),modified=Net(b);
    if(modified==original || Net(c)!=original || Source("restore")!=Source("month1"))
        throw new Exception("restore");
    using var barrier=new Barrier(2);
    void Exercise(PolicyProjection s, double expected)
    {
        for(int step=0;step<100;step++) {
            if(!barrier.SignalAndWait(TimeSpan.FromSeconds(10)) || Net(s)!=expected)
                throw new Exception("isolation");
        }
    }
    Parallel.Invoke(()=>Exercise(a,original),()=>Exercise(b,modified));
    Console.WriteLine(JsonSerializer.Serialize(new{failures,signature=method.ToString(),x,large,fee=.01*x,
        original,modified,restored=Net(c),iterations=100,parent=saved.Revision,child=derived.Revision}));
    return;
}

foreach (var revision in args.Skip(1))
{
    var clock=Stopwatch.StartNew();
    string path=Path.Combine(args[0],revision);
    string src=File.ReadAllText(path+".cs");
    var binding=Bind(src,revision+".cs",out var cells);
    var bind=clock.Elapsed.TotalSeconds;
    var image=ModelCompiler.Compile(src);
    using var assembly=new ModelAssembly(image.Image);
    string root=Environment.GetEnvironmentVariable("POC_BOOK")??"../../round2/va-inputs";
    var book=InputBook.Load(root,"../../native-study/fixtures/va.json");
    var overrides=new Dictionary<string,double>();
    if (revision=="override") overrides["phi_glwb_curr"]=.0135;
    foreach (var kv in overrides) book.SetAssumption(kv.Key,JsonSerializer.SerializeToElement(kv.Value));
    var worker=assembly.Create(book);
    var compiled=clock.Elapsed.TotalSeconds;
    var report=new double[book.Policies*book.Quantities.Length*book.Months];
    using var contract=JsonDocument.Parse(File.ReadAllText("../../verified/contract.json"));
    var labels=contract.RootElement.GetProperty("discrete").GetProperty("va").Deserialize<string[]>()!;
    var discrete=new long[book.Policies*labels.Length*book.Months];
    var diag=new double[book.Policies*2*book.Months];
    var ids=new List<long>();
    int count=0;
    for(int p=0;p<book.Policies;p++)
    {
        worker.Reset(p);
        ids.Add(book.Table<long>("point_id")[p]);
        int n=(int)worker.Query(new CellKey(worker.Resolve("proj_len")));
        bool prefix=false;
        for(int t=0;t<n;t++)
        {
            count++;
            double At(string name) => worker.Query(new CellKey(worker.Resolve(name),t));
            double Static(string name) => worker.Query(new CellKey(worker.Resolve(name)));
            diag[(p*2)*book.Months+t]=At("lapse_wd_factor");
            diag[(p*2+1)*book.Months+t]=At("bonus_pp");
            // Projection for the extra diagnostic only. Never used by a formula.
            if (At("is_active")==0) prefix=false;
            else if(revision is "current" or "withdrawal") prefix=At("is_wd_year")!=0;
            else {
                if(t==Static("t_entry")) prefix=At("is_year_start")==0 && Static("wd_this_year_init")!=0;
                else if(At("is_year_start")!=0) prefix=false;
                prefix |= At("is_wd_taken")!=0;
            }
            for(int j=0;j<labels.Length;j++)
            {
                double d=labels[j]=="wd_in_year"?(prefix?1:0):At(labels[j]);
                long value=checked((long)d);
                if(value!=d) throw new InvalidDataException(labels[j]);
                discrete[(p*labels.Length+j)*book.Months+t]=value;
            }
            for(int j=0;j<book.Quantities.Length;j++)
            {
                var call=book.Calls[book.Quantities[j]];
                var key=new CellKey(worker.Resolve(call.Cell),t,checked((int)call.Arguments.ElementAtOrDefault(0)),
                    checked((int)call.Arguments.ElementAtOrDefault(1)));
                double value=worker.Query(key);
                if(!double.IsFinite(value)) throw new InvalidDataException($"{call.Cell} {ids[p]} {t}");
                report[(p*book.Quantities.Length+j)*book.Months+t]=value;
            }
        }
    }
    var bytes=System.Runtime.InteropServices.MemoryMarshal.AsBytes(report.AsSpan());
    File.WriteAllBytes(path+".bin",bytes);
    File.WriteAllBytes(path+".i64",System.Runtime.InteropServices.MemoryMarshal.AsBytes(discrete.AsSpan()));
    File.WriteAllBytes(path+".ids",System.Runtime.InteropServices.MemoryMarshal.AsBytes(ids.ToArray().AsSpan()));
    File.WriteAllBytes(path+".diag",System.Runtime.InteropServices.MemoryMarshal.AsBytes(diag.AsSpan()));
    var native=new { ids,count,labels, image.Revision, bind, compile=compiled-bind, run=clock.Elapsed.TotalSeconds-compiled,
        binary=Convert.ToHexString(SHA256.HashData(image.Image)), report=Convert.ToHexString(SHA256.HashData(bytes)),
        book.Quantities, net_cf=report[(5*20+Array.IndexOf(book.Quantities,"net_cf"))*735+2] };
    File.WriteAllText(path+".json",JsonSerializer.Serialize(new{cells,binding,native,refs=overrides}));
    Console.WriteLine(JsonSerializer.Serialize(new{revision,native}));
}
