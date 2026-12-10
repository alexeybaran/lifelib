using System.Text.Json;

namespace Pilot.Runtime;

/// Task P2: data values computed by model-specific code (the rest is the general recipe operations).
/// Each function here is model code, counted per model in PREP2-REPORT.md.
public static class DataLayerModels
{
    public static DataLayer.Value Compute(string fn, JsonElement op, string dir, Dictionary<string, JsonElement> refs, Dictionary<string, DataLayer.Value> done)
    {
        switch (fn)
        {
            case "va_gawa_pct_zero_by_point": return VaGawaPctZeroByPoint(op, dir, refs);
            default: throw new Exception($"data layer: no native function {fn}");
        }
    }

    /// VA_US_SEC Data.gawa_pct_zero_by_point: for an in-force policy (duration_mth > 0), 1 if at any attained
    /// age from issue to issue + (d-1)//12 its GLWB grid has no band starting at or below that age, or that
    /// band's percentage is 0; else 0.
    static DataLayer.Value VaGawaPctZeroByPoint(JsonElement op, string dir, Dictionary<string, JsonElement> refs)
    {
        var mp = DataLayer.ReadCsv(Path.Combine(dir, refs["model_point_file"].GetString()));
        var bands = DataLayer.ReadCsv(Path.Combine(dir, refs["gawa_pct_file"].GetString()));
        int gc = bands.Col("gawa_grid"), ac = bands.Col("age_from"), pc = bands.Col("gawa_pct");
        var grid = bands.Rows.GroupBy(r => r[gc]).ToDictionary(g => g.Key,
            g => g.Select(r => ((long)DataLayer.Num(r[ac]), DataLayer.Num(r[pc]))).OrderBy(x => x.Item1).ToArray());
        int dc = mp.Col("duration_mth"), ic = mp.Col("age_at_entry"), oc = mp.Col("glwb_option");
        var o = new long[mp.Rows.Count];
        for (int j = 0; j < mp.Rows.Count; j++)
        {
            long d = (long)DataLayer.Num(mp.Rows[j][dc]);
            if (d <= 0) continue;
            var g = grid[mp.Rows[j][oc]];
            long young = (long)DataLayer.Num(mp.Rows[j][ic]);
            for (long a = young; a < young + Py.FloorDiv(d - 1, 12) + 1; a++)
            {
                long held = -1; double pct = 0;
                foreach (var (b, p) in g) if (held < b && b <= a) { held = b; pct = p; }
                if (held < 0 || pct == 0) { o[j] = 1; break; }
            }
        }
        return new DataLayer.Value { I = o, Shape = new[] { o.Length } };
    }
}
