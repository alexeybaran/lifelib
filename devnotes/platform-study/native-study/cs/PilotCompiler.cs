using System.Diagnostics;
using System.Reflection;
using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

namespace NativeStudy;

// Reuses the pilot generator and its CPU driver. Only the compilation entry
// changes. The schedule, generated formulas and runtime sources stay intact.
internal static class PilotCompiler
{
    public static void Compile(string generatorPath, string schedulePath, string runtimeDirectory, string outputPath)
    {
        var start = Stopwatch.GetTimestamp();
        using var schedule = JsonDocument.Parse(File.ReadAllText(schedulePath));
        if (schedule.RootElement.TryGetProperty("levels", out _))
            throw new ArgumentException("The handover compilation check covers the three single-level products");
        var generatorType = Assembly.LoadFrom(generatorPath).GetType("Gen", throwOnError: true)!;
        var generator = Activator.CreateInstance(generatorType, schedule.RootElement, "f64", "loop");
        var generated = (string)generatorType.GetMethod("Emit")!.Invoke(generator, null)!;
        double generationSeconds = Stopwatch.GetElapsedTime(start).TotalSeconds;

        start = Stopwatch.GetTimestamp();
        var parse = new CSharpParseOptions(preprocessorSymbols: ["LOOPFORM"]);
        var trees = new[] { "R.cs", "Data.cs", "Loop.cs" }.Select(name =>
        {
            var path = Path.Combine(runtimeDirectory, name);
            return CSharpSyntaxTree.ParseText(File.ReadAllText(path), parse, path);
        }).Append(CSharpSyntaxTree.ParseText(generated, parse, "Model.g.cs"))
          .Append(CSharpSyntaxTree.ParseText("""
              global using System;
              global using System.Collections.Generic;
              global using System.IO;
              global using System.Linq;
              global using System.Net.Http;
              global using System.Threading;
              global using System.Threading.Tasks;
              """, parse, "GlobalUsings.g.cs"));
        var references = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!).Split(Path.PathSeparator)
            .Select(path => MetadataReference.CreateFromFile(path));
        var compilation = CSharpCompilation.Create("Backend", trees, references,
            new CSharpCompilationOptions(OutputKind.ConsoleApplication, mainTypeName: "Backend.LoopMain",
                optimizationLevel: OptimizationLevel.Release, allowUnsafe: true, deterministic: true));
        using var image = new MemoryStream();
        var result = compilation.Emit(image);
        if (!result.Success)
            throw new InvalidDataException(string.Join("\n", result.Diagnostics.Where(x => x.Severity == DiagnosticSeverity.Error)));
        double compilationSeconds = Stopwatch.GetElapsedTime(start).TotalSeconds;
        using var artifact = File.Create(outputPath);
        image.WriteTo(artifact);
        Console.WriteLine(JsonSerializer.Serialize(new { step = "pilot_roslyn", generation_s = generationSeconds,
            compile_s = compilationSeconds, artifact_bytes = image.Length }));
    }
}
