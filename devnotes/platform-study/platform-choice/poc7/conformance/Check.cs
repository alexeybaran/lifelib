using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace NativeStudy;

// Compiled in a disposable copy so the test uses the real private rewriter.
internal sealed partial class ScheduledEmitter
{
    static string Analyze(string formula)
    {
        var tree = CSharpSyntaxTree.ParseText($$"""
            public class Projection {
                public double stock(long month) { return month == 0 ? 1.0 : stock(month-1)+1.0; }
                public double ahead(long month) { return month < 10 ? stock(month+2) : 0.0; }
                public double output(long month) { {{formula}} }
            }
            """);
        var compilation = CSharpCompilation.Create("Formula", [tree],
            [MetadataReference.CreateFromFile(typeof(object).Assembly.Location)],
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary));
        foreach (var d in compilation.GetDiagnostics())
            if (d.Severity == DiagnosticSeverity.Error) throw new Exception(d.ToString());
        var emitter = new ScheduledEmitter(compilation.GetSemanticModel(tree), null!);
        var projection = tree.GetRoot().DescendantNodes().OfType<ClassDeclarationSyntax>().Single();
        emitter.ClassifyPilotFunctions(projection);
        var root = projection.Members.OfType<MethodDeclarationSyntax>().Single(m => m.Identifier.Text=="output");
        try
        {
            var output = emitter.Add(root,[]);
            var plan = emitter.Order([output]);
            return string.Join(" ",plan.Select(p=>$"{p.Method.Identifier.Text}:{p.Delay}:{p.History}"));
        }
        catch(InvalidDataException e) when (e.Message.Contains("same-tick dependency cycle")) { return "same-tick"; }
        catch(InvalidDataException e) when (e.Message.Contains("positive temporal dependency cycle")) { return "positive-cycle"; }
    }

    static void Main(string[] args)
    {
        foreach (var line in File.ReadLines(args.Single()).Skip(1))
        {
            var row=line.Split('\t');
            var actual=Analyze(row[4]);
            if (!row[1].Split('|').Contains(actual)) throw new Exception($"{row[0]} expected {row[1]}, got {actual}");
            Console.WriteLine($"{row[0]} {actual}");
        }
    }
}
