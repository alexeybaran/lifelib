using System.Globalization;
using System.Text;
using System.Text.Json;

namespace Pilot.Runtime;

/// Task P2: the native data layer. Reads a model's CSV files and builds every value the Projection Cells
/// read as data.NAME(), from a per-model recipe (models/<model>.data.json) of general operations that
/// mirror what the model's Data formulas do (pandas group/sort/pivot semantics: keys sorted, groups
/// numbered from 1, row 0 padding). Writes data.json + data/NAME.bin in the engine's input format.
public static class DataLayer
{
    // ---------- CSV ----------
    public sealed class Table
    {
        public string[] Header;
        public List<string[]> Rows = new();
        public int Col(string name)
        {
            int i = Array.IndexOf(Header, name);
            if (i < 0) throw new Exception($"column {name} not in table ({string.Join(",", Header)})");
            return i;
        }
        public string[] Column(string name) { int c = Col(name); return Rows.Select(r => r[c]).ToArray(); }
    }

    static readonly Dictionary<string, Table> cache = new();

    public static Table ReadCsv(string path)
    {
        if (cache.TryGetValue(path, out var t)) return t;
        var text = File.ReadAllText(path);
        var rows = new List<string[]>();
        var field = new StringBuilder(); var row = new List<string>();
        bool q = false;
        for (int i = 0; i < text.Length; i++)
        {
            char c = text[i];
            if (q)
            {
                if (c == '"') { if (i + 1 < text.Length && text[i + 1] == '"') { field.Append('"'); i++; } else q = false; }
                else field.Append(c);
            }
            else if (c == '"') q = true;
            else if (c == ',') { row.Add(field.ToString()); field.Clear(); }
            else if (c == '\n' || c == '\r')
            {
                if (c == '\r' && i + 1 < text.Length && text[i + 1] == '\n') i++;
                row.Add(field.ToString()); field.Clear();
                if (row.Count > 1 || row[0].Length > 0) rows.Add(row.ToArray());
                row = new List<string>();
            }
            else field.Append(c);
        }
        if (field.Length > 0 || row.Count > 0) { row.Add(field.ToString()); rows.Add(row.ToArray()); }
        t = new Table { Header = rows[0], Rows = rows.Skip(1).ToList() };
        cache[path] = t;
        return t;
    }

    public static double Num(string s)
    {
        s = s.Trim();
        if (s.Length == 0 || s.Equals("nan", StringComparison.OrdinalIgnoreCase)) return double.NaN;
        if (s == "True") return 1; if (s == "False") return 0;
        return double.Parse(s, NumberStyles.Float, CultureInfo.InvariantCulture);
    }
    static long Int(string s) => checked((long)Num(s));
    static bool Truth(string s) => s.Trim() is "True" or "true" or "1" or "1.0";

    /// pandas sorts group keys: numbers numerically, strings ordinally
    static string[] SortedKeys(IEnumerable<string> keys)
    {
        var d = keys.Distinct().ToArray();
        if (d.All(k => double.TryParse(k, NumberStyles.Float, CultureInfo.InvariantCulture, out _)))
            return d.OrderBy(k => Num(k)).ToArray();
        return d.OrderBy(k => k, StringComparer.Ordinal).ToArray();
    }

    // ---------- values ----------
    public sealed class Value { public double[] F; public long[] I; public int[] Shape; public object Scalar; }
    static Value Arr(double[] a, params int[] shape) => new() { F = a, Shape = shape };
    static Value Arr(long[] a, params int[] shape) => new() { I = a, Shape = shape };

    /// Evaluates one recipe entry. `refs` holds the Data References (file names, read_last_mth, ...).
    public static Value Eval(JsonElement op, string dir, Dictionary<string, JsonElement> refs, Dictionary<string, Value> done)
    {
        string S(string k) { var v = op.GetProperty(k); if (v.ValueKind == JsonValueKind.String && v.GetString().StartsWith("$")) return refs[v.GetString().Substring(1)].GetString(); return v.GetString(); }
        long L(string k)
        {   // an int: literal, "$Reference", or the name of a value already built
            var v = op.GetProperty(k);
            if (v.ValueKind == JsonValueKind.Number) return v.GetInt64();
            string n = v.GetString();
            return n.StartsWith("$") ? refs[n.Substring(1)].GetInt64() : (long)done[n].Scalar;
        }
        Table T(string k) => ReadCsv(Path.Combine(dir, S(k)));
        // a key: one column, or a list of columns (a composite key, sorted as pandas sorts tuples)
        string[] KeyCols(string k) => op.GetProperty(k).ValueKind == JsonValueKind.Array
            ? op.GetProperty(k).EnumerateArray().Select(e => e.GetString()).ToArray() : new[] { S(k) };
        string[] Order(IEnumerable<string> keys) => Has("order") && S("order") == "appearance" ? keys.Distinct().ToArray() : SortedKeys(keys);
        string[] Keys(Table t, string k) { var cs = KeyCols(k).Select(t.Col).ToArray(); return t.Rows.Select(r => string.Join("\u0001", cs.Select(c => r[c]))).ToArray(); }
        bool Has(string k) => op.TryGetProperty(k, out _);
        string kind = op.GetProperty("op").GetString();
        switch (kind)
        {
            case "column":            // a model-point column as float64 or int64 (rows in file order)
            {
                var c = T("file").Column(S("column"));
                double fill = Has("fill") ? op.GetProperty("fill").GetDouble() : double.NaN;
                var f = c.Select(x => { double v = Num(x); return double.IsNaN(v) ? fill : v; }).ToArray();
                if (S("dtype") == "int64") return Arr(f.Select(v => checked((long)v)).ToArray(), c.Length);
                return Arr(f, c.Length);
            }
            case "flag":              // column == value, as int64 0/1
            {
                var c = T("file").Column(S("column")); string v = S("equals");
                return Arr(c.Select(x => x == v ? 1L : 0L).ToArray(), c.Length);
            }
            case "bool":              // bool(value) of a True/False column
            {
                var c = T("file").Column(S("column"));
                return Arr(c.Select(x => Truth(x) ? 1L : 0L).ToArray(), c.Length);
            }
            case "number":            // 1-based number of each policy's key among the table's sorted keys, 0 if absent
            {
                var keys = Order(Keys(T("table"), "key"));
                var c = Keys(T("file"), "column");
                return Arr(c.Select(x => (long)(Array.IndexOf(keys, x) + 1)).ToArray(), c.Length);
            }
            case "count":
                return new Value { Scalar = (long)Order(Keys(T("table"), "key")).Length };
            case "group_min": case "group_max":   // per sorted key, min/max of an int column; row 0 = 0
            {
                var t = T("table"); var rk = Keys(t, "key"); var keys = Order(rk);
                int vc = t.Col(S("column"));
                var o = new long[keys.Length + 1];
                if (Has("row0")) o[0] = L("row0") + (Has("row0_add") ? L("row0_add") : 0);
                for (int s = 0; s < keys.Length; s++)
                {
                    var v = t.Rows.Where((r, i) => rk[i] == keys[s]).Select(r => Int(r[vc]));
                    long x = kind == "group_min" ? v.Min() : v.Max();
                    if (Has("clip_min")) x = Math.Max(x, L("clip_min"));
                    if (Has("add")) x += L("add");
                    o[s + 1] = x;
                }
                return Arr(o, o.Length);
            }
            case "scalar_min": case "scalar_max":  // min/max of an int column, optionally clipped
            {
                var v = T("table").Column(S("column")).Select(Int);
                long x = kind == "scalar_min" ? v.Min() : v.Max();
                if (Has("clip_min")) x = Math.Max(x, L("clip_min"));
                if (Has("clip_max")) x = Math.Min(x, L("clip_max"));
                return new Value { Scalar = x };
            }
            case "step_table":        // [keys+1, last+1]: per sorted key a step function of t (value from each t on); NaN elsewhere
            {
                var t = T("table"); var keys = Order(t.Column(S("key")));
                int kc = t.Col(S("key")), tc = t.Col(S("t")), vc = t.Col(S("value"));
                long last = L("last");
                int W = (int)last + 1;
                var o = new double[(keys.Length + 1) * W]; Array.Fill(o, Has("fill") ? op.GetProperty("fill").GetDouble() : double.NaN);
                for (int m = 0; m < W; m++) o[m] = double.NaN;
                for (int s = 0; s < keys.Length; s++)
                {
                    var pairs = t.Rows.Where(r => r[kc] == keys[s]).Select(r => (Int(r[tc]), Num(r[vc]))).OrderBy(p => p.Item1).ToArray();
                    for (int j = 0; j < pairs.Length; j++)
                    {
                        long a = Math.Max(pairs[j].Item1, 0), b = Math.Max(j + 1 < pairs.Length ? pairs[j + 1].Item1 : last + 1, 0);
                        for (long m = a; m < b && m < W; m++) o[(s + 1) * W + m] = pairs[j].Item2;
                    }
                }
                return Arr(o, keys.Length + 1, W);
            }
            case "sparse_table":      // [keys+1, last+1]: per sorted key the value at each listed t in 0..last, 0 elsewhere; row 0 NaN
            {
                var t = T("table"); var keys = Order(t.Column(S("key")));
                int kc = t.Col(S("key")), tc = t.Col(S("t")), vc = t.Col(S("value"));
                long last = L("last");
                int W = (int)last + 1;
                var o = new double[(keys.Length + 1) * W];
                for (int m = 0; m < W; m++) o[m] = double.NaN;
                for (int s = 0; s < keys.Length; s++)
                    foreach (var r in t.Rows.Where(r => r[kc] == keys[s]))
                    {
                        long m = Int(r[tc]);
                        if (m >= 0 && m <= last) o[(s + 1) * W + m] = Num(r[vc]);
                    }
                return Arr(o, keys.Length + 1, W);
            }
            case "index_array":       // [max index+1 (, columns)]: value(s) at an int index column, NaN elsewhere
            {
                var t = T("table"); int ic = t.Col(S("index"));
                var cols = op.GetProperty("values").EnumerateArray().Select(v => t.Col(v.GetString())).ToArray();
                long n = t.Rows.Max(r => Int(r[ic])) + 1;
                var o = new double[n * cols.Length]; Array.Fill(o, double.NaN);
                foreach (var r in t.Rows) for (int k = 0; k < cols.Length; k++) o[Int(r[ic]) * cols.Length + k] = Num(r[cols[k]]);
                return cols.Length == 1 ? Arr(o, (int)n) : Arr(o, (int)n, cols.Length);
            }
            case "group_index_array": // [keys+1, max index+1]: per sorted key, value at an int index column; NaN elsewhere
            {
                var t = T("table"); var rk = Keys(t, "key"); var keys = Order(rk);
                int ic = t.Col(S("index")), vc = t.Col(S("value"));
                long lo = Has("min_index") ? L("min_index") : 0;
                long hi = Has("max_index") ? L("max_index") / (Has("max_index_div") ? L("max_index_div") : 1) : t.Rows.Max(r => Int(r[ic]));
                long n = Math.Max(hi - lo + 1, 0);
                var o = new double[(keys.Length + 1) * n]; Array.Fill(o, double.NaN);
                for (int i = 0; i < t.Rows.Count; i++)
                {
                    var r = t.Rows[i]; long x = Int(r[ic]);
                    if (x >= lo && x <= hi) o[(Array.IndexOf(keys, rk[i]) + 1) * n + x - lo] = Num(r[vc]);
                }
                return Arr(o, keys.Length + 1, (int)n);
            }
            case "label_rows":        // [rows, max index+1]: rows for given key labels at given row numbers; NaN elsewhere
            {
                var t = T("table"); int kc = t.Col(S("key")), ic = t.Col(S("index")), vc = t.Col(S("value"));
                var labels = op.GetProperty("labels").EnumerateObject().ToDictionary(p => p.Name, p => p.Value.GetInt32());
                int nrows = op.GetProperty("rows").GetInt32();
                var sel = t.Rows.Where(r => labels.ContainsKey(r[kc])).ToList();
                long n = sel.Max(r => Int(r[ic])) + 1;
                var o = new double[nrows * n]; Array.Fill(o, double.NaN);
                foreach (var r in sel) o[labels[r[kc]] * n + Int(r[ic])] = Num(r[vc]);
                return Arr(o, nrows, (int)n);
            }
            case "label_max":         // [rows]: max of an int column per given key label at given row numbers; 0 elsewhere
            {
                var t = T("table"); int kc = t.Col(S("key")), ic = t.Col(S("index"));
                var labels = op.GetProperty("labels").EnumerateObject().ToDictionary(p => p.Name, p => p.Value.GetInt32());
                var o = new long[op.GetProperty("rows").GetInt32()];
                foreach (var (lab, row) in labels) o[row] = t.Rows.Where(r => r[kc] == lab).Max(r => Int(r[ic]));
                return Arr(o, o.Length);
            }
            case "notna":             // 1 where the column has a value, 0 where it is empty
            {
                var c = T("file").Column(S("column"));
                return Arr(c.Select(x => double.IsNaN(Num(x)) ? 0L : 1L).ToArray(), c.Length);
            }
            case "map":               // a code column mapped through {code: int}; others -> default
            {
                var c = T("file").Column(S("column"));
                var m = op.GetProperty("map").EnumerateObject().ToDictionary(p => p.Name, p => p.Value.GetInt64());
                long dflt = Has("default") ? op.GetProperty("default").GetInt64() : 0;
                return Arr(c.Select(x => m.TryGetValue(x, out long v) ? v : dflt).ToArray(), c.Length);
            }
            case "lookup":            // each policy's key looked up in a table's key column -> that row's value (NaN if absent)
            {
                var t = T("table"); int kc = t.Col(S("key")), vc = t.Col(S("value"));
                var d = new Dictionary<string, double>();
                foreach (var r in t.Rows) d[r[kc]] = Num(r[vc]);
                var c = T("file").Column(S("column"));
                return Arr(c.Select(x => d.TryGetValue(x, out double v) ? v : double.NaN).ToArray(), c.Length);
            }
            case "in_table":          // 1 if the policy's key is in the table's key column
            {
                var t = T("table"); var keys = t.Column(S("key")).ToHashSet();
                var c = T("file").Column(S("column"));
                return Arr(c.Select(x => keys.Contains(x) ? 1L : 0L).ToArray(), c.Length);
            }
            case "index_flags":       // [max index+1] int64: 1 at each listed int index, 0 elsewhere
            {
                var t = T("table"); int ic = t.Col(S("index"));
                long n = t.Rows.Count == 0 ? 1 : t.Rows.Max(r => Int(r[ic])) + 1;
                var o = new long[n];
                foreach (var r in t.Rows) o[Int(r[ic])] = 1;
                return Arr(o, (int)n);
            }
            case "step_table3":       // [keys+1, width, last+1]: per (key, sub) a step function of t; NaN elsewhere
            {
                var t = T("table"); var keys = Order(t.Column(S("key")));
                int kc = t.Col(S("key")), sc = t.Col(S("sub")), tc = t.Col(S("t")), vc = t.Col(S("value"));
                long last = L("last"); int W = (int)last + 1, Wd = (int)L("width");
                var o = new double[(keys.Length + 1) * Wd * W]; Array.Fill(o, double.NaN);
                var rows = t.Rows.Select(r => (k: Array.IndexOf(keys, r[kc]) + 1, s: Int(r[sc]), m: Int(r[tc]), v: Num(r[vc])))
                                 .OrderBy(x => x.k).ThenBy(x => x.s).ThenBy(x => x.m).ToArray();
                for (int j = 0; j < rows.Length; j++)
                {
                    var x = rows[j];
                    long end = last + 1;
                    if (j + 1 < rows.Length && rows[j + 1].k == x.k && rows[j + 1].s == x.s) end = Math.Min(rows[j + 1].m, last + 1);
                    if (1 <= x.s && x.s < Wd && x.m <= last) for (long m = x.m; m < end; m++) o[((long)x.k * Wd + x.s) * W + m] = x.v;
                }
                return Arr(o, keys.Length + 1, Wd, W);
            }
            case "group2_min":        // [keys+1, width] int64: per (key, sub) the first t; init (and absent) = init value
            {
                var t = T("table"); var keys = Order(t.Column(S("key")));
                int kc = t.Col(S("key")), sc = t.Col(S("sub")), tc = t.Col(S("t"));
                int Wd = (int)L("width"); long init = L("init") + (Has("init_add") ? L("init_add") : 0);
                var o = new long[(keys.Length + 1) * Wd]; Array.Fill(o, init);
                foreach (var r in t.Rows)
                {
                    int k = Array.IndexOf(keys, r[kc]) + 1; long sb = Int(r[sc]), m = Int(r[tc]);
                    if (1 <= sb && sb < Wd && m < o[k * Wd + sb]) o[k * Wd + sb] = m;
                }
                return Arr(o, keys.Length + 1, Wd);
            }
            case "members":           // a set table (set, member id[, value]) by set number: count | ids | last | held | values
            {
                var t = T("table"); var keys = Order(t.Column(S("key")));
                int kc = t.Col(S("key")), mc = t.Col(S("member"));
                string mode = S("mode"); int n = keys.Length + 1;
                long width = Has("width") ? L("width") : 0;
                switch (mode)
                {
                    case "count": { var o = new long[n]; foreach (var r in t.Rows) o[Array.IndexOf(keys, r[kc]) + 1]++; return Arr(o, n); }
                    case "last": { var o = new long[n]; foreach (var r in t.Rows) { int k = Array.IndexOf(keys, r[kc]) + 1; o[k] = Math.Max(o[k], Int(r[mc])); } return Arr(o, n); }
                    case "ids":
                    {
                        var o = new long[n * width]; Array.Fill(o, -1L); var filled = new int[n];
                        foreach (var r in t.Rows) { int k = Array.IndexOf(keys, r[kc]) + 1; long m = Int(r[mc]); if (1 <= m && m <= width) o[k * width + filled[k]++] = m; }
                        return Arr(o, n, (int)width);
                    }
                    case "held":
                    {
                        var o = new long[n * width];
                        foreach (var r in t.Rows) { int k = Array.IndexOf(keys, r[kc]) + 1; long m = Int(r[mc]); if (1 <= m && m < width) o[k * width + m] = 1; }
                        return Arr(o, n, (int)width);
                    }
                    case "values":
                    {
                        int vc = t.Col(S("value"));
                        var o = new double[n * width]; Array.Fill(o, double.NaN);
                        foreach (var r in t.Rows) { int k = Array.IndexOf(keys, r[kc]) + 1; long m = Int(r[mc]); if (1 <= m && m < width) o[k * width + m] = Num(r[vc]); }
                        return Arr(o, n, (int)width);
                    }
                }
                throw new Exception($"members: mode {mode}");
            }
            case "column_series":     // [policies, width]: columns PREFIX1..PREFIX{width-1} (absent or empty -> 0), column 0 NaN
            {
                var t = T("file"); int Wd = (int)L("width"); int np_ = t.Rows.Count; string pre = S("prefix");
                var o = new double[np_ * Wd];
                for (int i = 0; i < np_; i++) o[i * Wd] = double.NaN;
                for (int k = 1; k < Wd; k++)
                {
                    int c = Array.IndexOf(t.Header, pre + k);
                    if (c < 0) continue;
                    for (int i = 0; i < np_; i++) { double v = Num(t.Rows[i][c]); o[i * Wd + k] = double.IsNaN(v) ? 0.0 : v; }
                }
                return Arr(o, np_, Wd);
            }
            case "ref_plus":          // a Data Reference + an int
                return new Value { Scalar = refs[op.GetProperty("name").GetString()].GetInt64() + op.GetProperty("add").GetInt64() };
            case "native":            // a value computed by model code written in C# (DataLayerModels.cs)
                return DataLayerModels.Compute(S("function"), op, dir, refs, done);
            case "ref":               // a Data Reference value
            {
                var v = refs[op.GetProperty("name").GetString()];
                return new Value { Scalar = v.ValueKind == JsonValueKind.Number && v.TryGetInt64(out long l) ? l : (object)v.GetDouble() };
            }
            default: throw new Exception($"data layer: no operation {kind}");
        }
    }

    /// prepdata MODEL_DIR WORK RECIPE: builds every value listed in WORK/data_needed.json.
    public static int Run(string modelDir, string work, string recipePath)
    {
        string dir = Path.GetDirectoryName(Path.GetFullPath(modelDir.TrimEnd('/')));   // input_dir(): the model folder's parent
        using var needJ = JsonDocument.Parse(File.ReadAllText(Path.Combine(work, "data_needed.json")));
        using var recJ = JsonDocument.Parse(File.ReadAllText(recipePath));
        var refs = needJ.RootElement.GetProperty("data_refs").EnumerateObject().ToDictionary(p => p.Name, p => p.Value.Clone());
        var recipe = recJ.RootElement;
        var done = new Dictionary<string, Value>();
        Value Get(string name)
        {
            if (done.TryGetValue(name, out var v)) return v;
            if (!recipe.TryGetProperty(name, out var op)) throw new Exception($"data layer: no recipe for data.{name}");
            foreach (var dep in new[] { "last", "min_index", "max_index", "row0", "init", "width" })   // values a recipe entry uses by name
                if (op.TryGetProperty(dep, out var d) && d.ValueKind == JsonValueKind.String && !d.GetString().StartsWith("$")) Get(d.GetString());
            v = Eval(op, dir, refs, done);
            done[name] = v;
            return v;
        }
        Directory.CreateDirectory(Path.Combine(work, "data"));
        var sb = new StringBuilder("{\n");
        bool first = true;
        foreach (var n in needJ.RootElement.GetProperty("needed").EnumerateObject())
        {
            var v = Get(n.Name);
            string acc = n.Value.GetString();
            if (!first) sb.Append(",\n");
            first = false;
            if (v.Scalar != null)
            {
                string val = v.Scalar is long l ? l.ToString(CultureInfo.InvariantCulture) : "\"" + Pilot.Util.PyHex((double)v.Scalar) + "\"";
                sb.Append($" \"{n.Name}\": {{\"kind\": \"scalar\", \"value\": {val}, \"access\": \"{acc}\"}}");
                continue;
            }
            // row-major in memory -> column-major file (the neutral format)
            int nd = v.Shape.Length, total = v.Shape.Aggregate(1, (a, b) => a * b);
            var bytes = new byte[total * 8];
            var idx = new int[nd];
            for (int rm = 0; rm < total; rm++)
            {
                int rem = rm;
                for (int d = nd - 1; d >= 0; d--) { idx[d] = rem % v.Shape[d]; rem /= v.Shape[d]; }
                int cm = 0;
                for (int d = nd - 1; d >= 0; d--) cm = cm * v.Shape[d] + idx[d];
                long bits = v.F != null ? BitConverter.DoubleToInt64Bits(v.F[rm]) : v.I[rm];
                BitConverter.TryWriteBytes(bytes.AsSpan(cm * 8, 8), bits);
            }
            File.WriteAllBytes(Path.Combine(work, "data", n.Name + ".bin"), bytes);
            sb.Append($" \"{n.Name}\": {{\"kind\": \"array\", \"dtype\": \"{(v.F != null ? "float64" : "int64")}\", \"shape\": [{string.Join(", ", v.Shape)}], \"access\": \"{acc}\"}}");
        }
        sb.Append("\n}\n");
        File.WriteAllText(Path.Combine(work, "data.json"), sb.ToString());
        return 0;
    }
}
