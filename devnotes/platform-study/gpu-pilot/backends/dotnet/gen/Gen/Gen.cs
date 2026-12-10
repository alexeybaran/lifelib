// Gen SCHEDULE PREC FORM OUT.cs: the C# source of one model from its neutral schedule (BACKEND-SPEC.md) alone.
// PREC: f64 | f32 | mixed (spec 2a; in mixed each floating node's "p" decides). FORM: loop | gpu (same text; the
// GPU form keeps the book in ArrayViews, rings in LocalMemory and inlines every method). Reads only the schedule
// JSON; no Python formula text is parsed ("formula" is copied into comments only).
using System.Globalization;
using System.Text;
using System.Text.Json;

public sealed class Gen
{
    static readonly Dictionary<string, int> ERR = new() { ["INDEX"] = 1, ["DIV0"] = 2, ["POW"] = 4, ["RAISE"] = 8, ["HIST"] = 16, ["HORIZON"] = 32, ["ROUND"] = 64 };
    readonly JsonElement S; readonly string prec, form;
    public string Cls = "M", St = "State";          // the level's class and state names (DV01's item level: V, VState)
    public bool Start;                              // the month loop starts at a constant (month.start; spec 10)
    public List<JsonElement> BookFields;            // the Book's data arrays (DV01: the union of both levels')
    readonly HashSet<string> dbl = new();
    readonly Dictionary<string, JsonElement> fields = new(), pure = new(), keyed = new(), cells = new(), consts = new(), rings = new();
    readonly List<string> discrete = new();

    public Gen(JsonElement s, string prec, string form)
    {
        S = s; this.prec = prec; this.form = form;
        if (s.TryGetProperty("precision", out var p) && p.TryGetProperty("double", out var d)) foreach (var x in d.EnumerateArray()) dbl.Add(x.GetString());
        foreach (var f in s.GetProperty("inputs").GetProperty("fields").EnumerateArray()) fields[Str(f, "name")] = f;
        foreach (var f in s.GetProperty("pure_functions").EnumerateArray()) pure[Str(f, "name")] = f;
        foreach (var f in s.GetProperty("keyed_functions").EnumerateArray()) keyed[Str(f, "name")] = f;
        foreach (var c in s.GetProperty("month").GetProperty("cells").EnumerateArray())
        {
            cells[Str(c, "name")] = c;
            if (c.TryGetProperty("ring_size", out _)) rings[Str(c, "name")] = c;
            if (Str(c, "type") is "i64" or "bool") discrete.Add(Str(c, "name"));
        }
        foreach (var c in s.GetProperty("constants").EnumerateArray()) consts[Str(c, "name")] = c;
        Start = s.GetProperty("month").TryGetProperty("start", out var stt) && stt.ValueKind == JsonValueKind.Object;
        BookFields = s.GetProperty("inputs").GetProperty("fields").EnumerateArray().Where(IsFile).ToList();
    }
    /// a data field held in a file (not a scalar, not a nested level's import or item parameter)
    public static bool IsFile(JsonElement f) => Str(f, "role") is not ("scalar" or "import" or "item_param");
    string Role(string name) => fields.TryGetValue(name, out var f) ? Str(f, "role") : null;

    static string Str(JsonElement e, string k) => e.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;
    static long Int(JsonElement e, string k) => e.GetProperty(k).GetInt64();
    static bool Has(JsonElement e, string k) => e.TryGetProperty(k, out var v) && v.ValueKind != JsonValueKind.Null;
    static IEnumerable<JsonElement> Arr(JsonElement e, string k) => e.GetProperty(k).EnumerateArray();

    // ---------------------------------------------------------------- types and precision
    string Fpn(JsonElement n)
    {
        if (Str(n, "type") != "f64") return null;
        if (prec == "f64") return "d";
        if (prec == "f32") return "f";
        return Str(n, "p") == "d" ? "d" : "f";
    }
    string VarFp(string name, JsonElement? body = null)
    {
        if (prec == "f64") return "d";
        if (prec == "f32") return "f";
        if (body is JsonElement b) return Str(b, "p") == "d" ? "d" : "f";
        return dbl.Contains(name) ? "d" : "f";
    }
    static string CType(string ty, string fp) => ty == "i64" ? "long" : ty == "bool" ? "bool" : (fp == "d" ? "double" : "float");
    string BType(JsonElement b) => CType(Str(b, "type"), Str(b, "type") == "f64" ? VarFp(Str(b, "name"), b) : null);
    string FieldCt(JsonElement f) => Str(f, "dtype") == "i64" ? "long" : (VarFp(Str(f, "name")) == "d" ? "double" : "float");
    static string Zero(string ct) => ct switch { "long" => "0L", "bool" => "false", "double" => "0.0", _ => "0.0f" };

    /// Python's repr(float): the shortest round-trip digits, fixed notation for decimal exponents -4 <= e < 16,
    /// else d.ddde+XX (the literal text of the Python generator, kept byte for byte).
    public static string PyRepr(double v)
    {
        if (double.IsNaN(v)) return "nan";
        if (double.IsInfinity(v)) return v > 0 ? "inf" : "-inf";
        if (v == 0) return (1 / v < 0) ? "-0.0" : "0.0";
        string r = v.ToString("E16", CultureInfo.InvariantCulture);
        // shortest round-trip digits
        string sh = v.ToString("R", CultureInfo.InvariantCulture);
        bool neg = sh.StartsWith("-"); if (neg) sh = sh[1..];
        string mant = sh, exps = "0";
        int ei = sh.IndexOfAny(new[] { 'E', 'e' });
        if (ei >= 0) { mant = sh[..ei]; exps = sh[(ei + 1)..]; }
        int exp = int.Parse(exps, CultureInfo.InvariantCulture);
        string ip = mant, fp = "";
        int dot = mant.IndexOf('.');
        if (dot >= 0) { ip = mant[..dot]; fp = mant[(dot + 1)..]; }
        string digits = (ip + fp).TrimStart('0');
        int lead = (ip + fp).Length - (ip + fp).TrimStart('0').Length;
        int pointPos = ip.Length + exp - lead;          // decimal point after this many digits of `digits`
        digits = digits.TrimEnd('0'); if (digits.Length == 0) digits = "0";
        int dexp = pointPos - 1;                         // exponent of the first digit
        string s;
        if (dexp >= -4 && dexp < 16)
        {
            if (pointPos <= 0) s = "0." + new string('0', -pointPos) + digits;
            else if (pointPos >= digits.Length) s = digits + new string('0', pointPos - digits.Length) + ".0";
            else s = digits[..pointPos] + "." + digits[pointPos..];
        }
        else
        {
            s = digits[..1] + (digits.Length > 1 ? "." + digits[1..] : "") + "e" + (dexp < 0 ? "-" : "+") + Math.Abs(dexp).ToString("00", CultureInfo.InvariantCulture);
        }
        return (neg ? "-" : "") + s;
    }

    string Lit(JsonElement v, string fp)
    {
        if (v.ValueKind == JsonValueKind.String)
        {
            string b = v.GetString() switch { "nan" => "NaN", "inf" => "PositiveInfinity", "-inf" => "NegativeInfinity", _ => throw new Exception("literal") };
            return fp == "d" ? $"double.{b}" : $"float.{b}";
        }
        return LitD(v.ValueKind is JsonValueKind.True ? 1.0 : v.ValueKind is JsonValueKind.False ? 0.0 : v.GetDouble(), fp);
    }
    static string LitD(double x, string fp)
    {
        string r = PyRepr(x);
        if (!r.Contains('e') && !r.Contains('.') && !r.Contains("inf") && !r.Contains("nan")) r += ".0";
        return fp == "d" ? $"({r})" : $"((float)({r}))";
    }
    static long JInt(JsonElement v) => v.ValueKind switch { JsonValueKind.True => 1, JsonValueKind.False => 0, _ => v.TryGetInt64(out var l) ? l : (long)v.GetDouble() };
    static bool JTruthy(JsonElement v) => v.ValueKind switch { JsonValueKind.True => true, JsonValueKind.False => false, JsonValueKind.Number => v.GetDouble() != 0, _ => true };

    static string Conv(string code, string have, string want)
    {
        if (have == null || want == null || have == want) return code;
        return want == "d" ? $"((double)({code}))" : $"((float)({code}))";
    }

    // ---------------------------------------------------------------- expressions: (code, ctype, fp)
    (string c, string ct, string fp) E(JsonElement n)
    {
        string op = Str(n, "op"), ty = Str(n, "type");
        string P = Fpn(n), ct = CType(ty, P);
        string F(string k) { var (c, _, f) = E(n.GetProperty(k)); return Conv(c, f, P); }
        string A(string k) => P != null ? F(k) : E(n.GetProperty(k)).c;
        (string, string, string) R(string c, string t, string f) => (c, t, f);
        switch (op)
        {
            case "const":
                {
                    var v = n.GetProperty("value");
                    if (ty == "f64") return R(Lit(v, P), ct, P);
                    if (ty == "bool") return R(JTruthy(v) ? "true" : "false", ct, null);
                    return R($"({JInt(v)}L)", ct, null);
                }
            case "local": return R($"l_{Str(n, "name")}", ct, P);
            case "param": return R($"p_{Str(n, "name")}", ct, null);
            case "month": return R("t", "long", null);
            case "cast":
                {
                    var (x, xct, _) = E(n.GetProperty("x"));
                    if (ty == "f64")
                    {
                        if (xct == "bool") return R($"(({x}) ? {LitD(1.0, P)} : {LitD(0.0, P)})", ct, P);
                        return R($"(({ct})({x}))", ct, P);
                    }
                    if (ty == "i64")
                    {
                        if (xct == "bool") return R($"(({x}) ? 1L : 0L)", ct, null);
                        return R($"R.F2I((double)({x}))", ct, null);
                    }
                    throw new Exception("cast to bool");
                }
            case "add": case "sub": case "mul": case "div":
                {
                    string s = op switch { "add" => "+", "sub" => "-", "mul" => "*", _ => "/" };
                    return R($"({A("a")} {s} {A("b")})", ct, P);
                }
            case "div_checked": return R($"R.DivF({F("a")}, {F("b")}, ref s.err)", ct, P);
            case "floordiv":
                return R(P != null ? $"R.FloorDivF({F("a")}, {F("b")}, ref s.err)" : $"R.FloorDivI({A("a")}, {A("b")}, ref s.err)", ct, P);
            case "mod":
                return R(P != null ? $"R.ModF({F("a")}, {F("b")}, ref s.err)" : $"R.ModI({A("a")}, {A("b")}, ref s.err)", ct, P);
            case "pow":
                if (P != null) return R(PowF(n, F("a"), F("b")), ct, P);
                return R($"R.IPow({A("a")}, {A("b")}, ref s.err)", ct, null);
            case "neg": return R($"(-{A("x")})", ct, P);
            case "abs": return R($"R.Abs({A("x")})", ct, P);
            case "expm1": return R(Memo1(n, "Expm1", F("x")), ct, P);     // native in the node's precision (R.cs)
            case "log1p": return R(Memo1(n, "Log1p", F("x")), ct, P);
            case "not": return R($"(!{E(n.GetProperty("x")).c})", "bool", null);
            case "and": case "or":
                {
                    string j = op == "and" ? " && " : " || ";
                    return R("(" + string.Join(j, Arr(n, "args").Select(a => E(a).c)) + ")", "bool", null);
                }
            case "eq": case "ne": case "lt": case "le": case "gt": case "ge":
                {
                    var (a, _, fa) = E(n.GetProperty("a")); var (b, _, fb) = E(n.GetProperty("b"));
                    string w = fa != null && fb != null ? (fa == "d" || fb == "d" ? "d" : "f") : null;
                    string s = op switch { "eq" => "==", "ne" => "!=", "lt" => "<", "le" => "<=", "gt" => ">", _ => ">=" };
                    return R($"({Conv(a, fa, w)} {s} {Conv(b, fb, w)})", "bool", null);
                }
            case "select": return R($"(({E(n.GetProperty("c")).c}) ? {A("a")} : {A("b")})", ct, P);
            case "max": case "min": return R($"R.{(op == "max" ? "Max" : "Min")}({A("a")}, {A("b")})", ct, P);
            case "round_n":
                {
                    // in the build's own precision (BACKEND-TASK 5b; PILOT_ROUND64=1: in binary64, the earlier rule)
                    var (x, _, xf) = E(n.GetProperty("x"));
                    string rp = Round64 ? "d" : (P ?? "d");
                    return R(Conv($"R.RoundN({Conv(x, xf, rp)}, {E(n.GetProperty("n")).c}, ref s.err)", rp, P), ct, P);
                }
            case "round_i":
                {
                    var (x, _, xf) = E(n.GetProperty("x"));
                    string rp = Round64 ? "d" : (xf ?? "d");
                    return R($"R.RoundI({Conv(x, xf, rp)}, ref s.err)", ct, null);
                }
            case "data_scalar" when Role(Str(n, "name")) == "item_param":     // the current item's parameter (spec 10)
                return R($"s.ip_{Str(n, "name")}", "long", null);
            case "data_policy" when Role(Str(n, "name")) == "import":        // the value captured for the current item
                return R($"s.imp_{Str(n, "name")}", ct, ty == "f64" ? VarFp(Str(n, "name")) : null);
            case "data_scalar":
                {
                    var f = fields[Str(n, "name")]; var v = f.GetProperty("value");
                    if (Str(f, "dtype") == "f64") { string vf = VarFp(Str(n, "name")); return R(LitD(v.ValueKind is JsonValueKind.True or JsonValueKind.False ? JInt(v) : v.GetDouble(), vf), CType("f64", vf), vf); }
                    if (ty == "bool") return R(JTruthy(v) ? "true" : "false", "bool", null);
                    return R($"({JInt(v)}L)", ct, null);
                }
            case "data_policy":
                return R(At($"B.f_{Str(n, "name")}", "s.row"), ct, ty == "f64" ? VarFp(Str(n, "name")) : null);
            case "data_table":
                {
                    var f = fields[Str(n, "name")]; var shape = Arr(f, "shape").Select(x => x.GetInt64()).ToList();
                    bool pp = n.GetProperty("per_policy").GetBoolean();
                    var dims = pp ? shape.Skip(1).ToList() : shape;
                    var terms = new List<string>(); long stride = 1; int d = 0;
                    foreach (var i in Arr(n, "idx"))
                    {
                        string ic = $"R.Ix({E(i).c}, {dims[d]}L, ref s.err)";
                        terms.Add(stride == 1 ? ic : $"{stride}L * {ic}");
                        stride *= dims[d]; d++;
                    }
                    string off = terms.Count > 0 ? string.Join(" + ", terms) : "0L";
                    string idx = pp ? $"s.row + B.NR * ({off})" : off;
                    return R(At($"B.f_{Str(n, "name")}", idx), ct, ty == "f64" ? VarFp(Str(n, "name")) : null);
                }
            case "const_ref":
                {
                    var c = consts[Str(n, "name")];
                    return R($"s.k_{Str(n, "name")}", BType(c), Str(c, "type") == "f64" ? VarFp(Str(c, "name"), c) : null);
                }
            case "cur":
                {
                    var c = cells[Str(n, "name")];
                    return R($"s.c_{Str(n, "name")}", BType(c), Str(c, "type") == "f64" ? VarFp(Str(c, "name"), c) : null);
                }
            case "hist":
                {
                    var c = rings[Str(n, "name")];
                    string hm = E(n.GetProperty("t")).c, hl = $"t + ({Int(n, "shift")}L)";
                    if (Start) { hm = $"({hm}) - s.T0"; hl = $"{hl} - s.T0"; }
                    return R(At($"s.r_{Str(n, "name")}", $"R.Hist({hm}, {hl}, {Int(c, "ring_depth")}L, {Int(c, "ring_size") - 1}L, ref s.err)"),
                             BType(c), Str(c, "type") == "f64" ? VarFp(Str(c, "name"), c) : null);
                }
            case "call_pure":
                {
                    var f = pure[Str(n, "name")];
                    string args = string.Concat(Arr(n, "args").Select(a => ", " + E(a).c));
                    string tt = E(n.GetProperty("t")).c;
                    string fn = $"P_{Str(n, "name")}" + (n.GetProperty("cached").GetBoolean() ? "_lz" : "");
                    return R($"{fn}(B, ref s, {tt}{args})", BType(f), Str(f, "type") == "f64" ? VarFp(Str(f, "name"), f) : null);
                }
            case "call_keyed":
                {
                    var f = keyed[Str(n, "name")];
                    string args = string.Concat(Arr(n, "args").Select(a => ", " + E(a).c));
                    return R($"K_{Str(n, "name")}(B, ref s, t{args})", BType(f), Str(f, "type") == "f64" ? VarFp(Str(f, "name"), f) : null);
                }
        }
        throw new Exception($"node {op}");
    }

    // pow in a month cell or function: memoised per call site on its last arguments (the investigation's hoisting,
    // generalised): a pow of per-policy constants is computed once per policy, one of a yearly argument (t // 12)
    // once a year. Exact: the same arguments give the same result and the same flags, which are merged at each use;
    // NaN arguments never match and are recomputed. Constants (run once per policy) call R.Pow directly.
    // OFF by default (alignment rule R3: no memoising of maths calls beyond the schedule); PILOT_HOIST=1 turns it
    // on, as a labelled extra.
    readonly List<string> hoists = new();
    bool inConst;
    public bool Hoist = false;
    public static readonly bool Round64 = Environment.GetEnvironmentVariable("PILOT_ROUND64") == "1";
    // f32 build: the GPU reduction (per-thread value, warp tree, warp-order adds) in float32, the block sum widened
    // to float64 once per block, quantity and month (BACKEND-TASK 5a); PILOT_RED64=1: in float64 (the earlier rule)
    bool Red32 => prec == "f32" && Environment.GetEnvironmentVariable("PILOT_RED64") != "1";
    string PowF(JsonElement n, string a, string b)
    {
        if (!Hoist || inConst) return $"R.Pow({a}, {b}, ref s.err)";
        int i = hoists.Count; hoists.Add(CType("f64", Fpn(n)));
        return $"R.PowM({a}, {b}, ref s.pa{i}, ref s.pb{i}, ref s.pr{i}, ref s.pe{i}, ref s.err)";
    }

    // expm1 / log1p memoised per call site on the last argument, like pow (exact: they set no flag; a zero argument
    // is always recomputed, so -0 and +0 keep their own results). Slot fields pa (argument) and pr (result).
    string Memo1(JsonElement n, string f, string x)
    {
        if (!Hoist || inConst) return $"R.{f}({x})";
        int i = hoists.Count; hoists.Add(CType("f64", Fpn(n)));
        return $"R.{f}M({x}, ref s.pa{i}, ref s.pr{i})";
    }

    // ---------------------------------------------------------------- statements and bodies
    List<string> Stmts(IEnumerable<JsonElement> L, JsonElement body, string ind)
    {
        string bct = BType(body), bfp = Str(body, "type") == "f64" ? VarFp(Str(body, "name"), body) : null;
        var o = new List<string>();
        foreach (var st in L)
        {
            switch (Str(st, "s"))
            {
                case "let": { var (c, _, f) = E(st.GetProperty("x")); o.Add($"{ind}l_{Str(st, "name")} = {Conv(c, f, bfp)};"); break; }
                case "set_param": o.Add($"{ind}p_{Str(st, "name")} = {E(st.GetProperty("x")).c};"); break;
                case "if":
                    o.Add($"{ind}if ({E(st.GetProperty("c")).c})");
                    o.Add($"{ind}{{"); o.AddRange(Stmts(Arr(st, "then"), body, ind + "    ")); o.Add($"{ind}}}");
                    if (st.GetProperty("else").GetArrayLength() > 0)
                    {
                        o.Add($"{ind}else"); o.Add($"{ind}{{");
                        o.AddRange(Stmts(Arr(st, "else"), body, ind + "    ")); o.Add($"{ind}}}");
                    }
                    break;
                case "return": { var (c, _, f) = E(st.GetProperty("x")); o.Add($"{ind}return {Conv(c, f, bfp)};"); break; }
                case "raise": o.Add($"{ind}{{ s.err |= {ERR["RAISE"]}; if (s.err_cell == 0) s.err_cell = {Int(st, "cell_id")}; return {Zero(bct)}; }}"); break;
                default: throw new Exception(Str(st, "s"));
            }
        }
        return o;
    }

    // an element of a data table or ring: the loop form reads and writes without the runtime's bounds check (the
    // index is already checked by R.Ix / R.Hist or masked to the ring; s.row < NR), the gpu form indexes the view
    string At(string arr, string idx) => form == "gpu" ? $"{arr}[{idx}]" : $"R.U({arr}, {idx})";
    // CPU loop form, a large month (more than 120 cells; VA's 175): the month in parts of 24 cells, each part its own
    // method with its own inlining budget, and the cell functions force-inlined into the parts. Measured (1 worker,
    // best of 5): VA +20%; on the smaller months (MYGA 79, ULSG 95, DV01 38 cells) it gained nothing or lost, so they
    // stay one method with the JIT's own inlining. PILOT_MONTH_SPLIT=K and PILOT_CPU_INLINE=0/1 override.
    bool BigMonth => form != "gpu" && Arr(S.GetProperty("month"), "cells").Count() > 120;
    int MonthSplit => int.TryParse(Environment.GetEnvironmentVariable("PILOT_MONTH_SPLIT"), out int ms) ? ms : BigMonth ? 24 : 0;
    bool CpuInline => Environment.GetEnvironmentVariable("PILOT_CPU_INLINE") is string ci && ci.Length > 0 ? ci == "1" : BigMonth;
    string Inl => form == "gpu" || CpuInline ? "[MethodImpl(MethodImplOptions.AggressiveInlining)] " : "";

    List<string> Method(string name, JsonElement body, string pars)
    {
        string bct = BType(body), lfp = VarFp(Str(body, "name"), body);
        var w = new List<string>();
        string formula = Str(body, "formula") ?? "";
        if (formula.Length > 0) w.Add($"    // {formula.Split('\n')[0]}");
        w.Add($"    {Inl}internal static {bct} {name}(Book B, ref {St} s{pars})");
        w.Add("    {");
        if (pars.Length == 0) w.Add("        const long t = 0;");
        foreach (var l in Arr(body, "locals"))
        {
            string lct = CType(Str(l, "type"), Str(l, "type") == "f64" ? lfp : null);
            w.Add($"        {lct} l_{Str(l, "name")} = {Zero(lct)};");
        }
        w.AddRange(Stmts(Arr(body, "stmts"), body, "        "));
        w.Add($"        return {Zero(bct)};");
        w.Add("    }");
        return w;
    }

    public bool Header = true;

    /// DV01's item level as data for the host driver (src/Levels.cs): items, imports (level field <- policy quantity
    /// index), the result cells' quantity indexes (pv_acc, net_cf: spec 10 "results") and the report's closes/curves
    public string LevelInfo(JsonElement lv, JsonElement lsch)
    {
        var q = Arr(S, "quantities").Select(x => Str(x, "name")).ToList();
        var vq = Arr(lsch, "quantities").Select(x => Str(x, "name")).ToList();
        var rep = S.GetProperty("report");
        var w = new List<string> { "public static class LV", "{" };
        w.Add($"    public const string PRICE_FN = \"mkt_price\";");
        w.Add($"    public static readonly long[][] ITEMS = {{ {string.Join(", ", Arr(lv, "items").Select(it => "new long[] { " + string.Join(", ", it.EnumerateArray().Select(x => x.GetInt64())) + " }"))} }};");
        w.Add($"    public static readonly long[] CLOSES = {{ {string.Join(", ", Arr(rep, "closes").Select(x => x.GetInt64()))} }};");
        w.Add($"    public static readonly long[] CURVES = {{ {string.Join(", ", Arr(rep, "curves").Select(x => x.GetInt64()))} }};");
        w.Add($"    public static readonly int[] IMPORT_Q = {{ {string.Join(", ", Arr(lv, "imports").Select(i => q.IndexOf(Str(i, "from_quantity"))))} }};");
        w.Add("    public static void SetImports(ref VState v, double[] x) {");
        int k = 0;
        foreach (var i in Arr(lv, "imports")) w.Add($"        v.imp_{Str(i, "field")} = ({FieldCtOf(lsch, Str(i, "field"))})x[{k++}];");
        w.Add("    }");
        w.Add("    public static void SetItem(ref VState v, long[] item) {");
        k = 0;
        foreach (var pn in Arr(lv, "params")) w.Add($"        v.ip_{pn.GetString()} = item[{k++}];");
        w.Add("    }");
        // the same as switches, usable inside GPU kernels (no managed arrays there)
        var items = Arr(lv, "items").Select(it => it.EnumerateArray().Select(x => x.GetInt64()).ToArray()).ToList();
        var pnames = Arr(lv, "params").Select(x => x.GetString()).ToList();
        var closes = Arr(rep, "closes").Select(x => x.GetInt64()).ToList(); var curves = Arr(rep, "curves").Select(x => x.GetInt64()).ToList();
        string AI = "[MethodImpl(MethodImplOptions.AggressiveInlining)] ";
        w.Add($"    public const int NC = {closes.Count}, NK = {curves.Count}, NIMP = {Arr(lv, "imports").Count()}, NITEMS = {items.Count};");
        w.Add($"    {AI}public static long CloseAt(int i) {{ switch (i) {{ {string.Join(" ", closes.Select((c, i) => $"case {i}: return {c};"))} default: return 0; }} }}");
        w.Add($"    {AI}public static long CurveAt(int i) {{ switch (i) {{ {string.Join(" ", curves.Select((c, i) => $"case {i}: return {c};"))} default: return 0; }} }}");
        w.Add($"    {AI}public static int ImportQAt(int k) {{ switch (k) {{ {string.Join(" ", Arr(lv, "imports").Select((x, i) => $"case {i}: return {q.IndexOf(Str(x, "from_quantity"))};"))} default: return 0; }} }}");
        w.Add($"    {AI}public static void SetItemAt(ref VState v, int item) {{ switch (item) {{ " +
              string.Join(" ", items.Select((it, i) => $"case {i}: " + string.Concat(pnames.Select((pn, j) => $"v.ip_{pn} = {it[j]}; ")) + "break;")) + " } }");
        w.Add($"    {AI}public static void SetImport(ref VState v, int k, double x) {{ switch (k) {{ " +
              string.Join(" ", Arr(lv, "imports").Select((x, i) => $"case {i}: v.imp_{Str(x, "field")} = ({FieldCtOf(lsch, Str(x, "field"))})x; break;")) + " } }");
        w.Add($"    public const int Q_PV = {vq.IndexOf("pv_acc")}, Q_CF = {vq.IndexOf("net_cf")};");
        w.Add($"    {AI}public static double Price(Book B, ref VState v, long asOf, long sh, long mat) => (double)V.K_mkt_price(B, ref v, 0, asOf, sh, mat);");
        w.Add("}");
        return string.Join("\n", w) + "\n";
    }
    string FieldCtOf(JsonElement sch, string name)
    {
        var f = Arr(sch.GetProperty("inputs"), "fields").First(x => Str(x, "name") == name);
        return Str(f, "dtype") == "i64" ? "long" : (VarFp(name) == "d" ? "double" : "float");
    }
    List<string> HeaderAndBook()
    {
        bool gpu = form == "gpu";
        var w = new List<string> {
            "// <auto-generated> by backends/dotnet/gen/Gen (C#) from the neutral schedule only; do not edit.",
            $"// model {Str(S, "model")}, precision {prec}, form {form}",
            "using System.Runtime.CompilerServices;" };
        // the gpu form's per-thread outputs: float32 in the f32 build (BACKEND-TASK 5a), else float64
        if (gpu) w.Insert(2, $"global using OT = System.{(Red32 ? "Single" : "Double")};");
        if (gpu) { w.Add("using ILGPU;"); w.Add("using ILGPU.Runtime;"); }
        w.Add("namespace Backend;"); w.Add("");
        Func<string, string> arr = gpu ? t => $"ArrayView<{t}>" : t => $"{t}[]";
        w.Add(gpu ? "public struct Book" : "public sealed class Book");
        w.Add("{");
        w.Add("    public long NR;");
        foreach (var f in BookFields) w.Add($"    public {arr(FieldCt(f))} f_{Str(f, "name")};");
        w.Add("}"); w.Add("");
        return w;
    }

    public string Emit()
    {
        var bodies = new List<string>();
        inConst = true;
        foreach (var c in Arr(S, "constants")) bodies.AddRange(Method($"K0_{Str(c, "name")}", c, ""));
        inConst = false;
        foreach (var c in Arr(S.GetProperty("month"), "cells")) bodies.AddRange(Method($"C_{Str(c, "name")}", c, ", long t"));
        foreach (var f in Arr(S, "pure_functions"))
        {
            var ps = Arr(f, "params").Skip(1).Select(p => p.GetString()).ToList();
            string pdecl = string.Concat(ps.Select(p => $", long p_{p}"));
            bodies.AddRange(Method($"P_{Str(f, "name")}", f, ", long t" + pdecl));
            if (f.TryGetProperty("month_cached", out var mc) && mc.GetBoolean())
            {
                string args = string.Concat(ps.Select(p => $", p_{p}")); string nm = Str(f, "name");
                bodies.Add($"    {Inl}internal static {BType(f)} P_{nm}_lz(Book B, ref {St} s, long t{pdecl})");
                bodies.Add($"    {{ if (s.lt_{nm} != t) {{ s.lv_{nm} = P_{nm}(B, ref s, t{args}); s.lt_{nm} = t; }} return s.lv_{nm}; }}");
            }
        }
        foreach (var f in Arr(S, "keyed_functions"))
        {
            string pdecl = string.Concat(Arr(f, "params").Select(p => $", long p_{p.GetString()}"));
            bodies.AddRange(Method($"K_{Str(f, "name")}", f, ", long t" + pdecl));
        }
        bool gpu = form == "gpu";
        var inputs = S.GetProperty("inputs");
        var w = Header ? HeaderAndBook() : new List<string>();
        long T = Int(inputs, "T"); var Q = Arr(S, "quantities").ToList(); long dmax = Int(S.GetProperty("month"), "max_delay");
        Func<string, string> arr = gpu ? t => $"ArrayView<{t}>" : t => $"{t}[]";
        w.Add($"public struct {St}"); w.Add("{");
        w.Add("    public long row, L; public int err; public int err_cell;" + (Start ? " public long T0;" : ""));
        foreach (var f in Arr(inputs, "fields"))
        {
            if (Str(f, "role") == "item_param") w.Add($"    public long ip_{Str(f, "name")};");
            if (Str(f, "role") == "import") w.Add($"    public {FieldCt(f)} imp_{Str(f, "name")};");
        }
        foreach (var c in Arr(S, "constants")) w.Add($"    public {BType(c)} k_{Str(c, "name")};");
        foreach (var c in Arr(S.GetProperty("month"), "cells"))
        {
            w.Add($"    public {BType(c)} c_{Str(c, "name")};");
            if (Has(c, "ring_size")) w.Add($"    public {arr(BType(c))} r_{Str(c, "name")};");
        }
        foreach (var f in Arr(S, "pure_functions"))
            if (f.TryGetProperty("month_cached", out var mc) && mc.GetBoolean()) w.Add($"    public long lt_{Str(f, "name")}; public {BType(f)} lv_{Str(f, "name")};");
        for (int i = 0; i < hoists.Count; i++) w.Add($"    public {hoists[i]} pa{i}, pb{i}, pr{i}; public int pe{i};");
        w.Add("}"); w.Add("");
        w.Add($"public static partial class {Cls}"); w.Add("{");
        w.Add($"    public const int NQ = {Q.Count}, T = {T}, DMAX = {dmax}, P = {Int(inputs, "points")}, NDISC = {discrete.Count}, TIMING = {Int(inputs, "timing_policies")};");
        w.Add($"    public const bool RED32 = {(Red32 ? "true" : "false")}, ROUND64 = {(Round64 ? "true" : "false")};");
        string inl0 = "[MethodImpl(MethodImplOptions.AggressiveInlining)] ";
        string cases = string.Join(" ", Q.Where(q => Int(q, "delay") != 0).Select(q => $"case {Int(q, "index")}: return {Int(q, "delay")};"));
        w.Add($"    {inl0}public static int QDelay(int q) {{ switch (q) {{ {cases} default: return 0; }} }}");
        string so = "", tout = "";
        if (S.TryGetProperty("check", out var chk)) { so = Str(chk, "shipped_out") ?? ""; tout = Str(chk, "timing_out") ?? ""; }
        w.Add($"    public const string PREC = \"{prec}\", MODEL = \"{Str(S, "model")}\", SHIPPED_OUT = \"{so}\", TIMING_OUT = \"{tout}\";");
        w.Add("    public static readonly (string name, bool perPolicy, bool isInt, bool dbl, long[] shape)[] FIELDS = {");
        foreach (var f in BookFields)
        {
            bool pp = Str(f, "role") == "policy" || (f.TryGetProperty("per_policy", out var ppv) && JTruthy(ppv));
            w.Add($"        (\"{Str(f, "name")}\", {(pp ? "true" : "false")}, {(Str(f, "dtype") == "i64" ? "true" : "false")}, {(FieldCt(f) == "double" ? "true" : "false")}, new long[] {{ {string.Join(", ", Arr(f, "shape").Select(x => x.GetInt64()))} }}),");
        }
        w.Add("    };");
        w.Add($"    {Inl}public static void Alloc(ref {St} s)"); w.Add("    {");
        foreach (var c in Arr(S.GetProperty("month"), "cells"))
            if (Has(c, "ring_size"))
            {
                string ct = BType(c);
                w.Add($"        s.r_{Str(c, "name")} = " + (gpu ? $"LocalMemory.Allocate1D<{ct}>({Int(c, "ring_size")});" : $"new {ct}[{Int(c, "ring_size")}];"));
            }
        w.Add("    }");
        var hz = S.GetProperty("horizon");
        w.Add($"    {Inl}public static long Init(Book B, ref {St} s, long row)"); w.Add("    {");
        w.Add("        s.row = row; s.err = 0; s.err_cell = 0; long t = 0;");
        foreach (var f in Arr(S, "pure_functions"))
            if (f.TryGetProperty("month_cached", out var mc) && mc.GetBoolean()) w.Add($"        s.lt_{Str(f, "name")} = -1;");
        foreach (var c in Arr(S, "constants")) w.Add($"        s.k_{Str(c, "name")} = K0_{Str(c, "name")}(B, ref s);");
        for (int i = 0; i < hoists.Count; i++) w.Add($"        s.pa{i} = {hoists[i]}.NaN;");
        string hzc = $"s.k_{Str(hz, "constant")}";
        w.Add($"        long L = s.err != 0 ? 0L : {(Str(hz, "type") == "f64" ? "R.F2I((double)" + hzc + ")" : hzc)};");
        w.Add($"        if (L > T) {{ s.err |= {ERR["HORIZON"]}; L = T; }}");
        if (Start) w.Add($"        s.T0 = s.k_{Str(S.GetProperty("month").GetProperty("start"), "constant")};");
        w.Add("        s.L = L; return L;"); w.Add("    }");
        string oty = arr(form == "gpu" ? "OT" : "double"), dty = arr("long");
        var dpos = discrete.Select((nm, j) => (nm, j)).ToDictionary(x => x.nm, x => x.j);
        // each cell as a guarded statement (Month) and, for the loop form, unguarded (MonthFast): the same cells in the
        // same order without the month-range tests, called only for months where every cell and output is in range
        var gl = new List<string>(); var fl = new List<string>(); long fmax = 0;
        foreach (var c in Arr(S.GetProperty("month"), "cells"))
        {
            string nm = Str(c, "name"), ct = BType(c); long delay = Int(c, "delay"); fmax = Math.Max(fmax, delay);
            string body = $"s.c_{nm} = C_{nm}(B, ref s, t);";
            if (Has(c, "ring_size")) body += " " + At($"s.r_{nm}", Start ? $"(t - s.T0) & {Int(c, "ring_size") - 1}L" : $"t & {Int(c, "ring_size") - 1}L") + $" = s.c_{nm};";
            if (dpos.TryGetValue(nm, out int jj))
            {
                string v = ct == "bool" ? $"(s.c_{nm} ? 1L : 0L)" : $"s.c_{nm}";
                body += $" if (wdisc) disc[(dbase + {jj}L) * T + t] = {v};";
            }
            string cond = Start ? "t >= s.T0 && t < L" : delay == 0 ? "t < L" : "t >= 0 && t < L";
            gl.Add($"        t = t0 - {delay}L; if ({cond}) {{ {body} }} else s.c_{nm} = {Zero(ct)};");
            fl.Add($"        t = t0 - {delay}L; {body}");
        }
        var go = new List<string>(); var fo = new List<string>();
        foreach (var q in Q)
        {
            var c = cells[Str(q, "cell")]; string ct = BType(c);
            string v = ct == "bool" ? $"(s.c_{Str(c, "name")} ? 1.0 : 0.0)" : $"(double)s.c_{Str(c, "name")}", z = "0.0";
            if (form == "gpu") { v = ct == "bool" ? $"(s.c_{Str(c, "name")} ? (OT)1 : (OT)0)" : $"(OT)s.c_{Str(c, "name")}"; z = "(OT)0"; }
            long d = Int(q, "delay"); fmax = Math.Max(fmax, d);
            string cond = Start ? $"t0 - {d}L >= s.T0 && t0 - {d}L < L" : d == 0 ? "t0 < L" : $"t0 - {d}L >= 0 && t0 - {d}L < L";
            go.Add($"        o[{Int(q, "index")}] = ({cond}) ? {v} : {z};");
            fo.Add($"        o[{Int(q, "index")}] = {v};");
        }
        void EmitMonth(string name, List<string> cl, List<string> ol)
        {
            // loop form: the cells in parts of MonthSplit, each its own method (its own inlining budget), in order
            w.Add($"    {Inl}public static void {name}(Book B, ref {St} s, long t0, {oty} o, {dty} disc, long dbase, bool wdisc)"); w.Add("    {");
            w.Add("        long L = s.L, t;");
            var parts = new List<List<string>>();
            if (MonthSplit > 0 && form != "gpu")
            {
                for (int i = 0; i < cl.Count; i += MonthSplit) { parts.Add(cl.Skip(i).Take(MonthSplit).ToList()); w.Add($"        {name}Part{parts.Count - 1}(B, ref s, t0, disc, dbase, wdisc);"); }
            }
            else w.AddRange(cl);
            w.AddRange(ol);
            w.Add("    }");
            for (int i = 0; i < parts.Count; i++)
            {
                w.Add($"    [MethodImpl(MethodImplOptions.NoInlining)] static void {name}Part{i}(Book B, ref {St} s, long t0, {dty} disc, long dbase, bool wdisc)");
                w.Add("    {"); w.Add("        long L = s.L, t;"); w.AddRange(parts[i]); w.Add("    }");
            }
        }
        EmitMonth("Month", gl, go);
        if (form != "gpu")
        {
            EmitMonth("MonthFast", fl, fo);
            // every cell (t = t0 - delay, delay <= FMAX) and every output is in range when this holds: t >= T0 (or 0)
            // because t0 >= T0 + FMAX, and t < L because t <= t0 < L
            w.Add($"    [MethodImpl(MethodImplOptions.AggressiveInlining)] public static bool Full(ref {St} s, long t0) => t0 >= {(Start ? "s.T0 + " : "")}{fmax}L && t0 < s.L;");
        }
        w.AddRange(bodies);
        w.Add("}");
        return string.Join("\n", w) + "\n";
    }

    public static int Main(string[] a)
    {
        if (a[0] == "check-cpu") return CheckCpu.Run(a[1..]);
        if (a[0] == "data-prep") return DataPrep.Run(a[1..]);
        var doc = JsonDocument.Parse(File.ReadAllText(a[0]));
        var S = doc.RootElement;
        bool hoist = Environment.GetEnvironmentVariable("PILOT_HOIST") == "1";     // R3: off by default
        var g = new Gen(S, a[1], a[2]) { Hoist = hoist };
        string text; int memo;
        if (S.TryGetProperty("levels", out var lv) && lv.ValueKind == JsonValueKind.Array && lv.GetArrayLength() > 0)
        {
            // nested levels (spec 10): the policy level as M/State, the item level as V/VState, one Book for both
            if (lv.GetArrayLength() != 1) { Console.Error.WriteLine("Gen: one item level is supported"); return 2; }
            var lsch = lv[0].GetProperty("schedule");
            var g2 = new Gen(lsch, a[1], a[2]) { Hoist = hoist, Cls = "V", St = "VState", Header = false };
            var names = g.BookFields.Select(f => Str(f, "name")).ToHashSet();
            g.BookFields.AddRange(g2.BookFields.Where(f => !names.Contains(Str(f, "name"))));
            g2.BookFields = g.BookFields;
            text = g.Emit() + g2.Emit() + g.LevelInfo(lv[0], lsch);
            memo = g.hoists.Count + g2.hoists.Count;
        }
        else { text = g.Emit(); memo = g.hoists.Count; }
        File.WriteAllText(a[3], text);
        Console.Error.WriteLine($"Gen: {memo} call sites memoised (pow, expm1, log1p)");
        // the inputs folder the schedule names, resolved once here (no Python on the run-time path)
        if (a.Length > 4) File.WriteAllText(a[4], Path.GetFullPath(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(a[0])), S.GetProperty("inputs").GetProperty("dir").GetString())) + "\n");
        return 0;
    }
}
