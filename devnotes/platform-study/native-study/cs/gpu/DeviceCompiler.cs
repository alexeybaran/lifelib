using System.Reflection;
using System.Runtime.Loader;
using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace NativeStudy.Device;

public static class DeviceCompiler
{
    // Roslyn preserves native Cell expressions. The device rewrite changes the
    // scalar precision, math intrinsics, and the representation of error exits.
    private sealed class DeviceSyntax(bool single) : CSharpSyntaxRewriter
    {
        public override SyntaxNode? VisitThrowStatement(ThrowStatementSyntax node) =>
            SyntaxFactory.ParseStatement("{ Failed = 1; return default; }").WithTriviaFrom(node);
        public override SyntaxNode? VisitPredefinedType(PredefinedTypeSyntax node) =>
            single && node.Keyword.IsKind(SyntaxKind.DoubleKeyword)
                ? SyntaxFactory.PredefinedType(SyntaxFactory.Token(SyntaxKind.FloatKeyword)).WithTriviaFrom(node)
                : base.VisitPredefinedType(node);
        public override SyntaxNode? VisitLiteralExpression(LiteralExpressionSyntax node) =>
            single && node.Token.Value is double n
                ? SyntaxFactory.LiteralExpression(SyntaxKind.NumericLiteralExpression, SyntaxFactory.Literal((float)Math.Clamp(n, -float.MaxValue, float.MaxValue)))
                    .WithTriviaFrom(node)
                : base.VisitLiteralExpression(node);
        public override SyntaxNode? VisitMemberAccessExpression(MemberAccessExpressionSyntax node)
        {
            if (node.Expression.ToString() == "Math")
            {
                string host = node.Name.Identifier.Text == "Round" ? "DeviceMath" : "XMath";
                return node.WithExpression(SyntaxFactory.IdentifierName(host).WithTriviaFrom(node.Expression));
            }
            return base.VisitMemberAccessExpression(node);
        }
    }

    private static string Fields(TypeDeclarationSyntax declaration, bool single)
    {
        var fields = new StringBuilder();
        var upload = new StringBuilder($"public static {declaration.Identifier} Upload(InputBook book, Buffers buffers) => new() {{\n");
        foreach (var member in declaration.Members.OfType<PropertyDeclarationSyntax>())
        {
            var init = (InvocationExpressionSyntax)member.Initializer!.Value;
            var generic = (GenericNameSyntax)((MemberAccessExpressionSyntax)init.Expression).Name;
            string storage = generic.Identifier.Text;
            string key = init.ArgumentList.Arguments[0].Expression.ToString();
            string type = generic.TypeArgumentList.Arguments[0].ToString();
            string name = member.Identifier.Text;
            bool float32 = type == "double" && single;
            string device = float32 ? "float" : type;
            if (storage == "Table")
            {
                fields.AppendLine($"public DeviceTable<{device}> {name};");
                upload.AppendLine($"{name} = " + (float32 ? $"buffers.SingleTable(book.Table<double>({key}))," :
                    $"buffers.Table(book.Table<{type}>({key})),"));
            }
            else if (type == "long[]")
            {
                fields.AppendLine($"public ArrayView<long> {name};");
                upload.AppendLine($"{name} = buffers.Copy(book.Assumption<long[]>({key})),");
            }
            else
            {
                fields.AppendLine($"public {device} {name};");
                upload.AppendLine($"{name} = ({device})book.{storage}<{type}>({key}),");
            }
        }
        return $"public struct {declaration.Identifier} {{\n{fields}{upload}}};\n}}\n";
    }

    public static Type Compile(string model, string driver, bool single, TemporalSchedule? schedule = null, InputBook? book = null)
    {
        var tree = CSharpSyntaxTree.ParseText(model);
        var declarations = tree.GetRoot().DescendantNodes().OfType<ClassDeclarationSyntax>().ToArray();
        var projection = declarations.Single(c => c.Identifier.Text == "Projection");
        var methods = projection.Members.OfType<MethodDeclarationSyntax>().ToLookup(method =>
            method.AttributeLists.SelectMany(list => list.Attributes).Any(attr => attr.Name.ToString() == "Cell"));
        var formulas = methods[true].ToArray();
        var rewrite = new DeviceSyntax(single);
        var code = new StringBuilder("""
            using System;
            using System.Diagnostics;
            using System.IO;
            using System.Linq;
            using System.Collections.Generic;
            using System.Text.Json;
            using ILGPU;
            using ILGPU.Algorithms;
            using ILGPU.Runtime;
            using NativeStudy;
            using NativeStudy.Device;

            namespace NativeStudy.DeviceGenerated;

            """);
        foreach (var declaration in declarations.Where(c => c != projection))
            code.Append(Fields(declaration, single));
        string real = single ? "float" : "double";
        Dictionary<CellKey, MonthDeviceCompiler.SlotAddress>? addresses = null;
        if (schedule is not null)
            driver = MonthDeviceCompiler.Storage(driver, schedule, formulas, out addresses);
        code.Append(driver.Replace("REAL", real, StringComparison.Ordinal));
        foreach (var method in methods[false])
            code.AppendLine(rewrite.Visit(method)!.NormalizeWhitespace().ToFullString());
        var switchCode = new StringBuilder($"public {real} Evaluate(CellKey key) => key.Cell switch {{\n");
        var keys = new[] { "A", "B", "C" };
        var rewritten = new MethodDeclarationSyntax[formulas.Length];
        for (int id = 0; id < formulas.Length; id++)
        {
            var formula = (MethodDeclarationSyntax)rewrite.Visit(formulas[id])!;
            rewritten[id] = formula;
            var method = formula.WithIdentifier(SyntaxFactory.Identifier("Compute" + formula.Identifier.Text))
                .WithAttributeLists(default);
            code.AppendLine(method.NormalizeWhitespace().ToFullString());
            if (schedule is not null) continue;
            string actual = string.Concat(formula.ParameterList.Parameters.Select(p => $", (int){p.Identifier.Text}"));
            string declarativeType = formula.ReturnType.ToString();
            string value = $"Read(new CellKey({id}{actual}))";
            if (declarativeType == "bool") value += " != 0";
            else if (declarativeType == "long") value = $"(long){value}";
            code.AppendLine($"public {declarativeType} {formula.Identifier}{formula.ParameterList} => {value};");
            string call = $"Compute{formula.Identifier}({string.Join(", ", keys.Take(formula.ParameterList.Parameters.Count).Select(k => "key." + k))})";
            switchCode.AppendLine($"{id} => " + (declarativeType == "bool" ? $"({call} ? ({real})1 : ({real})0)" : call) + ",");
        }
        if (schedule is null) code.Append(switchCode).Append("_ => 0 };\n}\n");
        else MonthDeviceCompiler.Append(code, schedule, book!, formulas, rewritten, addresses!);
        var paths = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!).Split(Path.PathSeparator)
            .Concat(new[]{typeof(DeviceCompiler), typeof(CellKey), typeof(ILGPU.Context), typeof(ILGPU.Algorithms.XMath)}
                .Select(t => t.Assembly.Location)).Distinct();
        var compilation = CSharpCompilation.Create("DeviceModel_" + Guid.NewGuid().ToString("N"),
            [CSharpSyntaxTree.ParseText(code.ToString())], paths.Select(p => MetadataReference.CreateFromFile(p)),
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary, optimizationLevel: OptimizationLevel.Release));
        using var buffer = new MemoryStream();
        var result = compilation.Emit(buffer);
        if (!result.Success)
            throw new InvalidDataException(string.Join("\n", result.Diagnostics.Where(d => d.Severity == DiagnosticSeverity.Error)));
        buffer.Position = 0;
        return AssemblyLoadContext.Default.LoadFromStream(buffer).GetType("NativeStudy.DeviceGenerated.DeviceKernel")!;
    }
}
