// The neutral input files of a model (data.json, data/NAME.bin column-major, results.json), read once.
// Model independent: the generated Book asks for each item by name.
using System.Text.Json;

namespace Pilot.Runtime;

public sealed class Data
{
    readonly string dir;
    readonly JsonElement meta;
    public readonly int P;               // shipped policies
    readonly Dictionary<string, Array> cache = new();

    public Data(string inputDir)
    {
        dir = inputDir;
        meta = JsonDocument.Parse(File.ReadAllText(Path.Combine(dir, "data.json"))).RootElement;
        P = JsonDocument.Parse(File.ReadAllText(Path.Combine(dir, "results.json"))).RootElement.GetProperty("points").GetInt32();
    }

    JsonElement M(string name) => meta.GetProperty(name);
    long[] Shape(string name)
    {
        var s = M(name).GetProperty("shape");
        var r = new long[s.GetArrayLength()];
        for (int i = 0; i < r.Length; i++) r[i] = s[i].GetInt64();
        return r;
    }
    bool IsF(string name) => M(name).GetProperty("dtype").GetString() == "float64";

    Array Raw(string name)
    {
        if (cache.TryGetValue(name, out var a)) return a;
        var bytes = File.ReadAllBytes(Path.Combine(dir, "data", name + ".bin"));
        Array r;
        if (IsF(name)) { var d = new double[bytes.Length / 8]; Buffer.BlockCopy(bytes, 0, d, 0, bytes.Length); r = d; }
        else { var d = new long[bytes.Length / 8]; Buffer.BlockCopy(bytes, 0, d, 0, bytes.Length); r = d; }
        cache[name] = r;
        return r;
    }

    public double ScalarF(string name) => M(name).GetProperty("value").GetDouble();
    public long ScalarI(string name)
    {
        var v = M(name).GetProperty("value");
        return v.ValueKind == JsonValueKind.True ? 1 : v.ValueKind == JsonValueKind.False ? 0 : v.GetInt64();
    }

    // a per-policy array: one row per policy of the book (rows[n] = the shipped policy it repeats)
    public double[] PolicyF(string name, long[] rows) { var a = (double[])Raw(name); var r = new double[rows.Length]; for (int i = 0; i < r.Length; i++) r[i] = a[rows[i]]; return r; }
    public long[] PolicyI(string name, long[] rows) { var a = (long[])Raw(name); var r = new long[rows.Length]; for (int i = 0; i < r.Length; i++) r[i] = a[rows[i]]; return r; }

    // a table whose first dimension is the policy (read as data.NAME()[idx, ...]) is materialised per policy of
    // the book, column-major (perPolicy, decided by the generator); other tables are shared as they are
    T[] Table<T>(string name, long[] rows, bool perPolicy)
    {
        var a = (T[])Raw(name);
        if (!perPolicy) return a;
        var sh = Shape(name);
        long rest = a.Length / sh[0], N = rows.Length;
        var r = new T[N * rest];
        for (long j = 0; j < rest; j++) for (long i = 0; i < N; i++) r[i + N * j] = a[rows[i] + sh[0] * j];
        return r;
    }
    public double[] TableF(string name, long[] rows, bool perPolicy = false) => Table<double>(name, rows, perPolicy);
    public long[] TableI(string name, long[] rows, bool perPolicy = false) => Table<long>(name, rows, perPolicy);
    public long Dim(string name, int d, long[] rows, bool perPolicy = false) => d == 0 && perPolicy ? rows.Length : Shape(name)[d];
}
