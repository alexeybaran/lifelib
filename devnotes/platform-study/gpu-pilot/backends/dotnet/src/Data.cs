// Inputs (BACKEND-SPEC section 1) and the JSON line every command prints. Model independent: the generated M.FIELDS
// names each data array, its role, dtype and the precision this build keeps it in.
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text.Json;
namespace Backend;

public static class Data
{
    /// The data arrays by name, each in its build precision (double[], float[] or long[]). Per-policy arrays hold
    /// `rows` rows: the P shipped rows (rows = P) or a materialised book (row n = shipped row n mod P, rows = N).
    public static Dictionary<string, Array> Load(string dir, long rows) => Load(dir, rows, M.P);

    /// rows of a materialised book: row n = shipped row n mod `mod` (DV01's twins1050: mod 7)
    public static Dictionary<string, Array> Load(string dir, long rows, long mod)
    {
        var meta = JsonDocument.Parse(File.ReadAllText(Path.Combine(dir, "data.json"))).RootElement;
        var d = new Dictionary<string, Array>();
        foreach (var f in M.FIELDS)
        {
            var bytes = File.ReadAllBytes(Path.Combine(dir, "data", f.name + ".bin"));
            bool fileInt = meta.GetProperty(f.name).GetProperty("dtype").GetString() == "int64";
            long len = bytes.Length / 8;
            double[] dv = null; long[] lv = null;
            if (fileInt) lv = MemoryMarshal.Cast<byte, long>(bytes).ToArray();
            else dv = MemoryMarshal.Cast<byte, double>(bytes).ToArray();
            if (f.isInt && lv == null) { lv = new long[len]; for (long i = 0; i < len; i++) lv[i] = (long)dv[i]; }
            if (!f.isInt && dv == null) { dv = new double[len]; for (long i = 0; i < len; i++) dv[i] = lv[i]; }
            if (f.perPolicy && rows != M.P)
            {
                long rest = len / M.P;
                if (f.isInt) { var o = new long[rows * rest]; for (long j = 0; j < rest; j++) for (long n = 0; n < rows; n++) o[n + rows * j] = lv[n % mod + M.P * j]; lv = o; }
                else { var o = new double[rows * rest]; for (long j = 0; j < rest; j++) for (long n = 0; n < rows; n++) o[n + rows * j] = dv[n % mod + M.P * j]; dv = o; }
            }
            if (f.isInt) d[f.name] = lv;
            else if (f.dbl) d[f.name] = dv;
            else { var o = new float[dv.Length]; for (long i = 0; i < dv.Length; i++) o[i] = (float)dv[i]; d[f.name] = o; }  // rounded once, on loading
        }
        return d;
    }

    public static long BookSize(string book) => book == "shipped" ? M.P : book == "timing" ? M.TIMING : long.Parse(book);

    public static string OutName(string book, long n) =>
        book == "shipped" ? M.SHIPPED_OUT : book == "timing" ? M.TIMING_OUT : $"totals_{n}.bin";

    public static void WriteF64(string path, double[] a) => File.WriteAllBytes(path, MemoryMarshal.AsBytes(a.AsSpan()).ToArray());
    public static void WriteI64(string path, long[] a) => File.WriteAllBytes(path, MemoryMarshal.AsBytes(a.AsSpan()).ToArray());

    public static int Emit(Dictionary<string, object> o)
    {
        Console.Out.Flush();
        Console.WriteLine(JsonSerializer.Serialize(o));
        return o.TryGetValue("ok", out var ok) && ok is bool b && b ? 0 : 1;
    }

    public static Dictionary<string, object> Head(string command, string model) => new()
    {
        ["platform"] = "dotnet", ["command"] = command, ["model"] = model, ["ok"] = true, ["error"] = null,
        ["precision"] = M.PREC,
        ["toolchain"] = $".NET {Environment.Version} ({RuntimeInformation.FrameworkDescription}), RyuJIT, " +
                        $"server GC {System.Runtime.GCSettings.IsServerGC}, no FMA contraction (RyuJIT never contracts), no fast-math",
    };

    public static double Reps() => double.TryParse(Environment.GetEnvironmentVariable("PILOT_REPS"), out var r) ? r : 3;
}
