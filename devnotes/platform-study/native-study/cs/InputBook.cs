using System.Globalization;
using System.Text.Json;

namespace NativeStudy;

// The fixture boundary converts its column-major files into typed row-major tables once.
public sealed class Table<T>(T[] data, int[] shape)
{
    private readonly int[] strides = shape.Select((_, axis) => shape.Skip(axis + 1).Aggregate(1, (a, b) => a * b)).ToArray();
    public ReadOnlySpan<T> Values => data;
    public T this[long index] => data[index];
    public int Size(int axis) => axis < shape.Length ? shape[axis] : 1;
    public int Stride(int axis) => axis < strides.Length ? strides[axis] : 1;
}

public sealed partial class InputBook
{
    // CSV support is compiled into the native C# driver. Other study
    // consumers can still compile this file independently.
    static partial void ReadCsv(string products, string model, Dictionary<string, object> fields,
        List<JsonElement> policies);
    private readonly Dictionary<string, object> assumptions = new(StringComparer.Ordinal);
    private readonly Dictionary<string, object> data = new(StringComparer.Ordinal);
    public required int Policies { get; init; }
    public required int Months { get; init; }
    public required int TimingPolicies { get; init; }
    public required string[] Quantities { get; init; }
    public required Dictionary<string, (string Cell, long[] Arguments)> Calls { get; init; }

    public IReadOnlyList<JsonElement> PolicyMetadata { get; private set; } = [];

    public T Assumption<T>(string name) => (T)assumptions[name];
    public T Scalar<T>(string name) => (T)data[name];
    public Table<T> Table<T>(string name) => (Table<T>)data[name];
    public void SetAssumption(string name, JsonElement value)
    {
        if (!assumptions.TryGetValue(name, out var current)) throw new ArgumentException($"Unknown assumption {name}");
        assumptions[name] = current switch {
            long => (object)value.GetInt64(),
            double when double.IsFinite(value.GetDouble()) => value.GetDouble(),
            bool => value.GetBoolean(),
            _ => throw new ArgumentException($"Unsupported assumption edit {name}"),
        };
    }

    private static double ReadFloat(JsonElement value)
    {
        if (value.ValueKind == JsonValueKind.Number) return value.GetDouble();
        var hex = value.GetString()!;
        var sign = hex.StartsWith('-') ? -1 : 1;
        var parts = hex.TrimStart('-', '+')[2..].Split('p');
        var point = parts[0].IndexOf('.');
        int fractionalDigits = point < 0 ? 0 : parts[0].Length - point - 1;
        ulong significand = ulong.Parse(parts[0].Replace(".", ""), NumberStyles.HexNumber);
        return Math.ScaleB(sign * (double)significand, int.Parse(parts[1], CultureInfo.InvariantCulture) - 4 * fractionalDigits);
    }

    public static InputBook Load(string root, string? supplement = null)
    {
        using var config = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(root, "results.json")));
        using var refs = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(root, "refs.json")));
        string? csv = Environment.GetEnvironmentVariable("POC7_CSV_ROOT");
        var inputs = new Dictionary<string, object>(StringComparer.Ordinal);
        var metadata = new List<JsonElement>();
        if (csv is not null)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(csv);
            string model = supplement is null ? new DirectoryInfo(root).Name : Path.GetFileNameWithoutExtension(supplement);
            ReadCsv(csv, model, inputs, metadata);
            if (metadata.Count == 0) throw new InvalidDataException("CSV reader unavailable or empty policy table");
        }
        var spec = config.RootElement;
        var book = new InputBook {
            Policies = csv is null ? spec.GetProperty("points").GetInt32() : metadata.Count,
            PolicyMetadata = metadata, Months = spec.GetProperty("T").GetInt32(),
            TimingPolicies = spec.GetProperty("timing_policies").GetInt32(),
            Quantities = spec.GetProperty("quantities").EnumerateArray().Select(q => q.GetString()!).ToArray(),
            Calls = new()
        };
        foreach (var field in refs.RootElement.GetProperty("refs").EnumerateObject())
        {
            var value = field.Value.GetProperty("value");
            book.assumptions[field.Name] = field.Value.GetProperty("kind").GetString() switch {
                "float" => ReadFloat(value), "int" => value.GetInt64(), "bool" => value.GetBoolean(),
                "inttuple" => value.EnumerateArray().Select(e => e.GetInt64()).ToArray(),
                _ => throw new InvalidDataException(field.Name),
            };
        }
        foreach (var q in book.Quantities)
        {
            if (spec.TryGetProperty("calls", out var calls) && calls.TryGetProperty(q, out var call))
                book.Calls[q] = (call[0].GetString()!, call.EnumerateArray().Skip(1).Select(a =>
                    a.ValueKind == JsonValueKind.Number ? a.GetInt64() : book.Assumption<long>(a.GetString()!)).ToArray());
            else
                book.Calls[q] = (q, []);
        }
        if (csv is null) book.LoadFixtureData(root);
        else foreach (var item in inputs) book.data.Add(item.Key, item.Value);
        if (supplement is not null)
        {
            using var additions = JsonDocument.Parse(File.ReadAllBytes(supplement));
            var extra = additions.RootElement;
            foreach (var field in extra.GetProperty("assumptions").EnumerateObject())
                book.assumptions[field.Name] = field.Value.TryGetInt64(out long integer) ? (object)integer : ReadFloat(field.Value);
            if (csv is null)
            {
                foreach (var field in extra.GetProperty("numeric").EnumerateObject())
                    book.data[field.Name] = new Table<double>(field.Value.EnumerateArray().Select(ReadFloat).ToArray(), [book.Policies]);
                book.PolicyMetadata = extra.GetProperty("policy_metadata").EnumerateArray().Select(row => row.Clone()).ToArray();
            }
        }
        return book;
    }

    private void LoadFixtureData(string root)
    {
        using var fields = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(root, "data.json")));
        foreach (var field in fields.RootElement.EnumerateObject())
        {
            var entry = field.Value;
            if (entry.GetProperty("kind").GetString() == "scalar")
            {
                var value = entry.GetProperty("value");
                data[field.Name] = value.TryGetInt64(out long integer) ? (object)integer : ReadFloat(value);
                continue;
            }
            int[] shape = entry.GetProperty("shape").EnumerateArray().Select(e => e.GetInt32()).ToArray();
            var bytes = File.ReadAllBytes(Path.Combine(root, "data", field.Name + ".bin"));
            data[field.Name] = entry.GetProperty("dtype").GetString() switch
            {
                "float64" => ReadTable<double>(bytes, shape), "int64" => ReadTable<long>(bytes, shape),
                _ => throw new InvalidDataException(field.Name),
            };
        }
    }

    private static Table<T> ReadTable<T>(byte[] bytes, int[] shape) where T : unmanaged
    {
        int n = shape.Aggregate(1, (a, b) => checked(a * b));
        if (bytes.Length != n * 8) throw new InvalidDataException("Unexpected fixture array length");
        var columnMajor = System.Runtime.InteropServices.MemoryMarshal.Cast<byte, T>(bytes);
        var rowMajor = new T[n];
        for (int col = 0; col < n; col++)
        {
            int row = 0, index = col;
            foreach (int d in shape)
            {
                row = row * d + index % d;
                index /= d;
            }
            rowMajor[row] = columnMajor[col];
        }
        return new(rowMajor, shape);
    }
}
