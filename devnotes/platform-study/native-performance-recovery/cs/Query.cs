using System.Reflection;
using System.Text.Json;
using static NativeStudy.Compiler;

namespace NativeStudy;

internal static class Query
{
    public static int Run(string data, string root, string[] args)
    {
        if (args.Length != 4) throw new ArgumentException("query product row CellMethod '[typed, arguments]'");
        string product = args[0];
        int row = int.Parse(args[1]);
        var book = InputBook.Load($"{data}/books/{product}", $"{data}/{product}.json");
        if ((uint)row >= book.Policies) throw new ArgumentOutOfRangeException(nameof(row));
        string revision = Environment.GetEnvironmentVariable("CS_REVISION") ?? "base";
        string custom = $"{data}/edit-{product}.cs";
        string source = File.Exists(custom) ? File.ReadAllText(custom) : Models.Read(data, product, revision);
        string folder = Path.Combine(root, "query", product, revision);
        using var image = Compile(source, $"{product}-{revision}.cs", book, [], [], true, folder, instrument: true);
        Probe(image.Create(book), "initial");
        var edit = Environment.GetEnvironmentVariable("CS_ASSUMPTION");
        if (edit is not null)
        {
            using var assumption = JsonDocument.Parse(edit);
            foreach (var entry in assumption.RootElement.EnumerateObject()) book.SetAssumption(entry.Name, entry.Value);
            Probe(image.Create(book), "changed-assumptions");
        }
        return 0;

        void Probe(PolicyProjection instance, string stage)
        {
            instance.Reset(row);
            var method = instance.GetType().GetMethod(args[2], BindingFlags.Instance | BindingFlags.Public | BindingFlags.DeclaredOnly)
                ?? throw new ArgumentException($"Unknown Cell method {args[2]}");
            using var keys = JsonDocument.Parse(args[3]);
            var values = keys.RootElement.EnumerateArray().ToArray();
            var parameters = method.GetParameters();
            if (values.Length != parameters.Length) throw new ArgumentException("Wrong key count");
            var typedKeys = parameters.Select((p, i) => values[i].Deserialize(p.ParameterType)).ToArray();
            for (int repeat = 0; repeat < 2; repeat++)
            {
                long hits = instance.CacheHits, misses = instance.CacheMisses;
                object? value = method.Invoke(instance, typedKeys);
                Console.WriteLine(Json(new { stage, row, cell = method.Name, repeat, value,
                    hits = instance.CacheHits - hits, misses = instance.CacheMisses - misses }));
            }
        }
    }
}
