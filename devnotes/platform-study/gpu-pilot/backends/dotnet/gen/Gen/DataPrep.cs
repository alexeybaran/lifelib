// Gen data-prep SCHEDULE MODEL_DIR RECIPE REFS OUT: the inputs a schedule names, built natively from the model
// folder and its CSVs by the task P2 data layer (data/DataLayer.cs, the per-model recipe data/<MODEL>.data.json and
// the Data module's literal References data/<MODEL>.refs.json); no Python. Every input field of the schedule (and of
// its item level) that the recipe produces is prepared; any other field (DV01: the ESG price table and what the
// MYGA data layer does not produce) is copied unchanged from the schedule's shipped inputs folder and listed.
// Writes OUT/data.json + OUT/data/*.bin, then compares every field with the shipped folder (count, max difference).
using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Text.Json.Nodes;

public static class DataPrep
{
    static IEnumerable<JsonElement> Fields(JsonElement S)
    {
        foreach (var f in S.GetProperty("inputs").GetProperty("fields").EnumerateArray()) yield return f;
        if (S.TryGetProperty("levels", out var lv))
            foreach (var l in lv.EnumerateArray())
                foreach (var f in l.GetProperty("schedule").GetProperty("inputs").GetProperty("fields").EnumerateArray()) yield return f;
    }

    static double[] ReadAsDouble(string bin, bool isInt)
    {
        var b = File.ReadAllBytes(bin);
        return isInt ? MemoryMarshal.Cast<byte, long>(b).ToArray().Select(x => (double)x).ToArray() : MemoryMarshal.Cast<byte, double>(b).ToArray();
    }

    public static int Run(string[] a)
    {
        string sched = a[0], modelDir = a[1], recipePath = a[2], refsPath = a[3], outDir = Path.GetFullPath(a[4]);
        var S = JsonDocument.Parse(File.ReadAllText(sched)).RootElement;
        string old = Path.GetFullPath(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(sched))!, S.GetProperty("inputs").GetProperty("dir").GetString()!));
        var oldMeta = JsonNode.Parse(File.ReadAllText(Path.Combine(old, "data.json")))!.AsObject();
        var recipe = JsonDocument.Parse(File.ReadAllText(recipePath)).RootElement;
        var fields = new Dictionary<string, JsonElement>();
        foreach (var f in Fields(S))
        {
            string nm = f.GetProperty("name").GetString()!, role = f.GetProperty("role").GetString()!;
            if (role is "import" or "item_param") continue;
            fields.TryAdd(nm, f);
        }
        var fromLayer = fields.Keys.Where(n => recipe.TryGetProperty(n, out _)).ToList();
        var shipped = fields.Keys.Where(n => !recipe.TryGetProperty(n, out _)).ToList();
        Directory.CreateDirectory(Path.Combine(outDir, "data"));
        var needed = new JsonObject();
        foreach (var n in fromLayer) needed[n] = "call";
        var refs = JsonNode.Parse(File.ReadAllText(refsPath))!["data_refs"]!.DeepClone();
        File.WriteAllText(Path.Combine(outDir, "data_needed.json"), new JsonObject { ["needed"] = needed, ["data_refs"] = refs }.ToJsonString());
        var sw = Stopwatch.StartNew();
        Pilot.Runtime.DataLayer.Run(modelDir, outDir, recipePath);
        double prepS = sw.Elapsed.TotalSeconds;
        // the values the layer does not produce: the shipped files, unchanged
        var meta = JsonNode.Parse(File.ReadAllText(Path.Combine(outDir, "data.json")))!.AsObject();
        foreach (var n in shipped)
        {
            meta[n] = oldMeta[n]!.DeepClone();
            var src = Path.Combine(old, "data", n + ".bin");
            if (File.Exists(src)) File.Copy(src, Path.Combine(outDir, "data", n + ".bin"), true);
        }
        File.WriteAllText(Path.Combine(outDir, "data.json"), meta.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        // comparison with the shipped (modelx-written) inputs
        int equal = 0; double maxDiff = 0; var differ = new List<string>();
        foreach (var n in fromLayer)
        {
            var f = fields[n];
            double diff;
            if (f.GetProperty("role").GetString() == "scalar")
            {
                var v = meta[n]!["value"]!;
                double pv = v.GetValueKind() == JsonValueKind.String ? ParseHex(v.GetValue<string>()) : v.GetValue<double>();
                var sv = f.GetProperty("value");
                double ov = sv.ValueKind switch { JsonValueKind.True => 1, JsonValueKind.False => 0, _ => sv.GetDouble() };
                diff = Math.Abs(pv - ov);
            }
            else
            {
                var x = ReadAsDouble(Path.Combine(outDir, "data", n + ".bin"), meta[n]!["dtype"]!.GetValue<string>() == "int64");
                var y = ReadAsDouble(Path.Combine(old, "data", n + ".bin"), oldMeta[n]!["dtype"]!.GetValue<string>() == "int64");
                if (x.Length != y.Length) { differ.Add($"{n} (length {x.Length} vs {y.Length})"); continue; }
                diff = 0;
                for (int i = 0; i < x.Length; i++)
                {
                    double dd = double.IsNaN(x[i]) && double.IsNaN(y[i]) ? 0 : Math.Abs(x[i] - y[i]);   // NaN = NaN (empty cells)
                    diff = double.IsNaN(dd) ? double.PositiveInfinity : Math.Max(diff, dd);
                }
            }
            if (diff == 0) equal++; else differ.Add($"{n} ({diff:0.###e+00})");
            maxDiff = Math.Max(maxDiff, diff);
        }
        var o = new JsonObject
        {
            ["prepare_s"] = prepS, ["model_dir"] = modelDir, ["out"] = outDir, ["fields_from_data_layer"] = fromLayer.Count,
            ["fields_equal_to_shipped"] = equal, ["max_abs_difference"] = double.IsFinite(maxDiff) ? maxDiff : maxDiff.ToString(),
            ["fields_differing"] = new JsonArray(differ.Select(x => (JsonNode)x).ToArray()),
            ["fields_kept_as_shipped_files"] = new JsonArray(shipped.Select(x => (JsonNode)x).ToArray()),
        };
        Console.WriteLine(o.ToJsonString());
        return 0;
    }

    static double ParseHex(string s)
    {
        if (s is "nan") return double.NaN;
        if (s is "inf") return double.PositiveInfinity;
        if (s is "-inf") return double.NegativeInfinity;
        bool neg = s.StartsWith("-"); if (neg) s = s[1..];
        // 0xH.HHHHp±E
        int p = s.IndexOf('p'); string mant = s[2..p]; int e = int.Parse(s[(p + 1)..], CultureInfo.InvariantCulture);
        int dot = mant.IndexOf('.');
        string ip = dot >= 0 ? mant[..dot] : mant, fp = dot >= 0 ? mant[(dot + 1)..] : "";
        double v = Convert.ToInt64(ip, 16);
        double scale = 1.0 / 16;
        foreach (char c in fp) { v += Convert.ToInt32(c.ToString(), 16) * scale; scale /= 16; }
        v = Math.ScaleB(v, e);
        return neg ? -v : v;
    }
}
