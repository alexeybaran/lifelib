"""Speed copy (backends/dotnet-speed), generator changes 2 and 3, each behind PILOT_SPEED (comma list):
  cache  generation-time caching of pow / expm1 / log1p sites (on top of PILOT_HOIST=1):
         (a) the same argument expression at another site of the same month step: none in any model (counted only);
         (b) arguments of policy data and constants only: computed once per policy in Init, flags kept and merged
             at each use;
         (c) arguments that change only with one floordiv(.., 12) step (t, or a same-delay cell t + constant):
             recomputed when that key changes, flags kept and merged at each use;
         other sites: the run-time memo (PILOT_HOIST).
  hist   rings of depth 1 or 2 also kept as scalar fields, rotated where the ring is written; a read of month
         t - k from a cell of the same delay takes the scalar when its month is in range, else the ring read with
         its HIST check as before (the check stays wherever it could fire)."""
import os, re
C = os.path.expanduser("~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed")
p = f"{C}/gen/Gen/Gen.cs"
g = open(p).read()
assert "SPEED" not in g
def rep(old, new, cnt=1):
    global g
    assert g.count(old) == cnt, (old, g.count(old))
    g = g.replace(old, new)

# ---- switches, context and the classification
rep("    readonly List<string> hoists = new();\n", """    readonly List<string> hoists = new();
    // ---- speed copy: switches and site classes
    static readonly string[] SPEED = (Environment.GetEnvironmentVariable("PILOT_SPEED") ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries);
    bool SpCache => form == "loop" && SPEED.Contains("cache");
    bool SpHist => form == "loop" && SPEED.Contains("hist");
    public readonly Dictionary<string, int> SiteClasses = new() { ["a"] = 0, ["b"] = 0, ["c"] = 0, ["memo"] = 0, ["const"] = 0 };
    public int HistRings, HistReads, HistReadsAll;
    readonly List<(string ct, string code)> polSites = new();          // (b): computed in Init
    readonly List<(string ct, string key, string code)> yearSites = new(); // (c): recomputed when key changes
    readonly List<string> yearMethods = new();
    Dictionary<string, JsonElement> curLocals = new();   // the current body's locals with one top-level let (their expression)
    long? curDelay;                                      // the current cell's delay; null in a function
    readonly Dictionary<string, (int k, string key)> cellCls = new();
    // the class of an expression: 0 policy constant, 1 one year step (key: code of the floordiv), 2 anything else
    (int k, string key) Klass(JsonElement n, int depth = 0)
    {
        if (depth > 60) return (2, null);
        if (n.ValueKind == JsonValueKind.Array) return Join(n.EnumerateArray().Select(x => Klass(x, depth + 1)));
        if (n.ValueKind != JsonValueKind.Object) return (0, null);
        string op = Str(n, "op");
        switch (op)
        {
            case "const": case "data_scalar": case "data_policy": case "const_ref": return (0, null);
            case "month": case "param": case "hist": case "call_pure": case "call_keyed": return (2, null);
            case "local":
                return curLocals.TryGetValue(Str(n, "name"), out var le) ? Klass(le, depth + 1) : (2, null);
            case "cur":
                {
                    string nm = Str(n, "name"); var c = cells[nm];
                    if (curDelay == null || Int(c, "delay") != curDelay) return (2, null);
                    return CellKlass(nm);
                }
            case "floordiv":
                {
                    var b = n.GetProperty("b");
                    if (Str(b, "op") == "const" && b.GetProperty("value").ValueKind == JsonValueKind.Number && b.GetProperty("value").GetDouble() == 12 && TimeAffine(n.GetProperty("a")))
                        return (1, E(n).c);
                    break;
                }
        }
        var parts = new List<(int, string)>();
        foreach (var pr in n.EnumerateObject()) if (pr.Name != "op") parts.Add(Klass(pr.Value, depth + 1));
        return Join(parts);
    }
    static (int k, string key) Join(IEnumerable<(int k, string key)> xs)
    {
        int k = 0; string key = null;
        foreach (var (a, b) in xs)
        {
            if (a == 2) return (2, null);
            if (a == 1) { if (key != null && key != b) return (2, null); key = b; k = 1; }
        }
        return (k, key);
    }
    // t, t + policy constant, or a same-delay cell whose body is `return t + policy constant` (duration_mth)
    bool TimeAffine(JsonElement a)
    {
        string op = Str(a, "op");
        if (op == "month") return true;
        if (op == "add") return (Str(a.GetProperty("a"), "op") == "month" && Klass0(a.GetProperty("b"))) || (Str(a.GetProperty("b"), "op") == "month" && Klass0(a.GetProperty("a")));
        if (op == "cur" && curDelay != null)
        {
            var c = cells[Str(a, "name")];
            if (Int(c, "delay") != curDelay) return false;
            var st = c.GetProperty("stmts");
            return st.GetArrayLength() == 1 && Str(st[0], "s") == "return" && TimeAffine(st[0].GetProperty("x")) && Arr(c, "locals").Count() == 0;
        }
        return false;
    }
    bool Klass0(JsonElement x) { var (k, _) = Klass(x); return k == 0; }
    (int k, string key) CellKlass(string nm)
    {
        if (cellCls.TryGetValue(nm, out var r)) return r;
        cellCls[nm] = (2, null);                       // a cycle is "anything else"
        var c = cells[nm];
        var saved = curLocals; curLocals = TopLets(c);
        // the value depends on every expression of the body: conditions, lets and returns
        var res = Join(AllExprs(c.GetProperty("stmts")).Select(x => Klass(x)));
        curLocals = saved;
        return cellCls[nm] = res;
    }
    IEnumerable<JsonElement> AllExprs(JsonElement stmts)
    {
        foreach (var st in stmts.EnumerateArray())
        {
            switch (Str(st, "s"))
            {
                case "let": case "return": yield return st.GetProperty("x"); break;
                case "if":
                    yield return st.GetProperty("c");
                    foreach (var x in AllExprs(st.GetProperty("then"))) yield return x;
                    foreach (var x in AllExprs(st.GetProperty("else"))) yield return x;
                    break;
                case "raise": yield return JsonDocument.Parse("{\\"op\\": \\"month\\"}").RootElement; break;   // anything else
            }
        }
    }
    // locals assigned exactly once, by a top-level let (others: "anything else")
    Dictionary<string, JsonElement> TopLets(JsonElement body)
    {
        var count = new Dictionary<string, int>(); var top = new Dictionary<string, JsonElement>();
        void Walk(JsonElement L, bool atTop)
        {
            foreach (var st in L.EnumerateArray())
            {
                string s = Str(st, "s");
                if (s == "let") { string nm = Str(st, "name"); count[nm] = count.GetValueOrDefault(nm) + 1; if (atTop) top[nm] = st.GetProperty("x"); }
                if (s == "if") { Walk(st.GetProperty("then"), false); Walk(st.GetProperty("else"), false); }
            }
        }
        Walk(body.GetProperty("stmts"), true);
        return top.Where(kv => count[kv.Key] == 1).ToDictionary(kv => kv.Key, kv => kv.Value);
    }
    // the site's code with its locals replaced by their expressions (classes 0 and 1 only use such locals)
    string Inlined(JsonElement n)
    {
        var json = n.GetRawText();
        var doc = JsonDocument.Parse(Subst(JsonDocument.Parse(json).RootElement));
        return E(doc.RootElement).c;
    }
    string Subst(JsonElement n)
    {
        if (n.ValueKind == JsonValueKind.Object)
        {
            if (Str(n, "op") == "local" && curLocals.TryGetValue(Str(n, "name"), out var le)) return Subst(le);
            return "{" + string.Join(",", n.EnumerateObject().Select(pr => JsonSerializer.Serialize(pr.Name) + ":" + Subst(pr.Value))) + "}";
        }
        if (n.ValueKind == JsonValueKind.Array) return "[" + string.Join(",", n.EnumerateArray().Select(Subst)) + "]";
        return n.GetRawText();
    }
    bool inSite;
    // a site of class (b) or (c): the cached form; null for the run-time memo
    string Cached(JsonElement n)
    {
        if (!SpCache || inConst || inSite) return null;
        var args = n.EnumerateObject().Where(pr => pr.Name is "a" or "b" or "x").Select(pr => Klass(pr.Value)).ToList();
        var (k, key) = Join(args);
        if (k == 2) return null;
        if (k == 1 && curDelay == null && !(Str(curBody, "name") is string)) return null;
        string ct = CType("f64", Fpn(n));
        inSite = true; string code = Inlined(n); inSite = false;
        if (k == 0 && code.Contains("s.c_")) { k = 1; key = "0L"; }   // a current cell: not known in Init, cached at the site
        if (k == 0)
        {
            int i = polSites.Count; polSites.Add((ct, code)); SiteClasses["b"]++;
            return $"R.Use(s.cb{i}, s.ce{i}, ref s.err)";
        }
        int j = yearSites.Count; yearSites.Add((ct, key, code)); SiteClasses["c"]++;
        yearMethods.Add($"    [MethodImpl(MethodImplOptions.NoInlining)] static {ct} Y{j}(Book B, ref {St} s, long t{CurPars}) {{ long k = {key}; int e = s.err; s.err = 0; s.yr{j} = {code}; s.ye{j} = s.err; s.err = e | s.ye{j}; s.yk{j} = k; return s.yr{j}; }}");
        return $"(s.yk{j} == ({key}) ? R.Use(s.yr{j}, s.ye{j}, ref s.err) : Y{j}(B, ref s, t{CurArgs}))";
    }
    JsonElement curBody; string CurPars = "", CurArgs = "";
""")
# sites: pow, expm1, log1p go through Cached first; count classes
rep("""        if (!Hoist || inConst) return $"R.Pow({a}, {b}, ref s.err)";
        int i = hoists.Count;""", """        if (inConst) SiteClasses["const"]++;
        if (Cached(n) is string cp) return cp;
        if (!Hoist || inConst) return $"R.Pow({a}, {b}, ref s.err)";
        if (!inSite) SiteClasses["memo"]++;
        int i = hoists.Count;""")
rep("""        if (!Hoist || inConst) return $"R.{f}({x})";
        int i = hoists.Count;""", """        if (inConst) SiteClasses["const"]++;
        if (Cached(n) is string cp) return cp;
        if (!Hoist || inConst) return $"R.{f}({x})";
        if (!inSite) SiteClasses["memo"]++;
        int i = hoists.Count;""")
# inSite: the cached site's own code is the plain call (not memoised)
rep("""        if (!Hoist || inConst) return $"R.Pow({a}, {b}, ref s.err)";""", """        if (!Hoist || inConst || inSite) return $"R.Pow({a}, {b}, ref s.err)";""")
rep("""        if (!Hoist || inConst) return $"R.{f}({x})";""", """        if (!Hoist || inConst || inSite) return $"R.{f}({x})";""")
rep("""        if (!inSite) SiteClasses["memo"]++;
        int i = hoists.Count;""", """        if (!inSite) SiteClasses["memo"]++;
        int i = hoists.Count;""", 2)
# context per body
rep("""        string bct = BType(body), lfp = VarFp(Str(body, "name"), body);
        var w = new List<string>();""", """        string bct = BType(body), lfp = VarFp(Str(body, "name"), body);
        var w = new List<string>();
        curBody = body; curLocals = TopLets(body);
        curDelay = name.StartsWith("C_") && body.TryGetProperty("delay", out var dl) ? dl.GetInt64() : null;
        CurPars = pars.StartsWith(", long t") ? pars[", long t".Length..] : ""; CurArgs = string.Concat(System.Text.RegularExpressions.Regex.Matches(CurPars, @"long (p_\\w+)").Select(m => ", " + m.Groups[1].Value));""")
# hist reads
rep("""                    var c = rings[Str(n, "name")];
                    string hm = E(n.GetProperty("t")).c, hl = $"t + ({Int(n, "shift")}L)";
                    if (Start) { hm = $"({hm}) - s.T0"; hl = $"{hl} - s.T0"; }
                    return R(At($"s.r_{Str(n, "name")}", $"R.Hist({hm}, {hl}, {Int(c, "ring_depth")}L, {Int(c, "ring_size") - 1}L, ref s.err)"),
                             BType(c), Str(c, "type") == "f64" ? VarFp(Str(c, "name"), c) : null);""",
"""                    var c = rings[Str(n, "name")];
                    string hm = E(n.GetProperty("t")).c, hl = $"t + ({Int(n, "shift")}L)";
                    if (Start) { hm = $"({hm}) - s.T0"; hl = $"{hl} - s.T0"; }
                    string ring = At($"s.r_{Str(n, "name")}", $"R.Hist({hm}, {hl}, {Int(c, "ring_depth")}L, {Int(c, "ring_size") - 1}L, ref s.err)");
                    string hfp = Str(c, "type") == "f64" ? VarFp(Str(c, "name"), c) : null;
                    if (!inSite) HistReadsAll++;
                    if (SpHist && ScalarRing(c) && curDelay != null && Int(c, "delay") == curDelay && !inSite)
                    {
                        var tn = n.GetProperty("t"); long? k = null;
                        if (Str(tn, "op") == "month") k = 0;
                        else if (Str(tn, "op") == "sub" && Str(tn.GetProperty("a"), "op") == "month" && Str(tn.GetProperty("b"), "op") == "const" && tn.GetProperty("b").GetProperty("value").ValueKind == JsonValueKind.Number) k = JInt(tn.GetProperty("b").GetProperty("value"));
                        // the ring's latest written month at the read: t if the cell comes earlier in the month, else t - 1
                        string rn = Str(n, "name"), me = Str(curBody, "name");
                        bool later = cellOrder[rn] >= cellOrder[me];
                        long age = (k ?? -1000) - (later ? 1 : 0), sh = Int(n, "shift"), dp = Int(c, "ring_depth");
                        // R.Hist cannot fire on this path except through m < 0, which the test keeps: m <= lat, lat - m <= depth
                        if (k != null && age >= 0 && age <= dp && sh + k >= 0 && sh + k <= dp)
                        {
                            HistReads++;
                            return R($"(({hm}) >= 0L ? s.h{age}_{Str(n, "name")} : {ring})", BType(c), hfp);
                        }
                    }
                    return R(ring, BType(c), hfp);""")
rep("    bool BigMonth =>", """    bool ScalarRing(JsonElement c) => Int(c, "ring_depth") <= 2;
    Dictionary<string, int> _order;
    Dictionary<string, int> cellOrder => _order ??= Arr(S.GetProperty("month"), "cells").Select((c, i) => (Str(c, "name"), i)).ToDictionary(x => x.Item1, x => x.Item2);
    bool BigMonth =>""")
# State fields, Init, rotation at the ring write, helper methods
rep("""        for (int i = 0; i < hoists.Count; i++) w.Add($"    public {hoists[i]} pa{i}, pb{i}, pr{i}; public int pe{i};");
        w.Add("}"); w.Add("");""", """        for (int i = 0; i < hoists.Count; i++) w.Add($"    public {hoists[i]} pa{i}, pb{i}, pr{i}; public int pe{i};");
        for (int i = 0; i < polSites.Count; i++) w.Add($"    public {polSites[i].ct} cb{i}; public int ce{i};");
        for (int i = 0; i < yearSites.Count; i++) w.Add($"    public {yearSites[i].ct} yr{i}; public long yk{i}; public int ye{i};");
        if (SpHist) foreach (var c in rings.Values) if (ScalarRing(c)) { HistRings++; w.Add($"    public {BType(c)} " + string.Join(", ", Enumerable.Range(0, (int)Int(c, "ring_depth") + 1).Select(a => $"h{a}_{Str(c, "name")}")) + ";"); }
        w.Add("}"); w.Add("");""")
rep("""        for (int i = 0; i < hoists.Count; i++) w.Add($"        s.pa{i} = {hoists[i]}.NaN;");""", """        for (int i = 0; i < hoists.Count; i++) w.Add($"        s.pa{i} = {hoists[i]}.NaN;");
        for (int i = 0; i < yearSites.Count; i++) w.Add($"        s.yk{i} = long.MinValue;");
        for (int i = 0; i < polSites.Count; i++) w.Add($"        {{ int e = s.err; s.err = 0; s.cb{i} = {polSites[i].code}; s.ce{i} = s.err; s.err = e; }}");""")
rep("""            if (Has(c, "ring_size")) body += " " + At($"s.r_{nm}", Start ? $"(t - s.T0) & {Int(c, "ring_size") - 1}L" : $"t & {Int(c, "ring_size") - 1}L") + $" = s.c_{nm};";""",
"""            if (Has(c, "ring_size")) body += " " + At($"s.r_{nm}", Start ? $"(t - s.T0) & {Int(c, "ring_size") - 1}L" : $"t & {Int(c, "ring_size") - 1}L") + $" = s.c_{nm};";
            if (Has(c, "ring_size") && SpHist && ScalarRing(c))
                for (long a = Int(c, "ring_depth"); a >= 0; a--) body += a > 0 ? $" s.h{a}_{nm} = s.h{a - 1}_{nm};" : $" s.h0_{nm} = s.c_{nm};";""")
rep("""        w.AddRange(bodies);
        w.Add("}");""", """        w.AddRange(bodies);
        w.AddRange(yearMethods);
        w.Add("}");""")
# the counts on stderr
rep("""        Console.Error.WriteLine($"Gen: {memo} call sites memoised (pow, expm1, log1p)");""", """        Console.Error.WriteLine($"Gen: {memo} call sites memoised (pow, expm1, log1p)");
        foreach (var gg in new[] { g }.Concat(S.TryGetProperty("levels", out var lv2) && lv2.ValueKind == JsonValueKind.Array && lv2.GetArrayLength() > 0 ? new[] { G2 } : new Gen[0]))
            Console.Error.WriteLine($"Gen speed {gg.Cls}: sites " + string.Join(" ", gg.SiteClasses.Select(kv => $"{kv.Key}={kv.Value}")) + $"; rings depth<=2 {gg.rings.Values.Count(c => gg.ScalarRing(c))} of {gg.rings.Count}; hist reads scalar {gg.HistReads} of {gg.HistReadsAll}");""")
rep("""            var g2 = new Gen(lsch, a[1], a[2]) { Hoist = hoist, Cls = "V", St = "VState", Header = false };""",
    """            var g2 = new Gen(lsch, a[1], a[2]) { Hoist = hoist, Cls = "V", St = "VState", Header = false }; G2 = g2;""")
rep("    public static int Main(string[] a)\n", "    static Gen G2;\n    public static int Main(string[] a)\n")
open(p, "w").write(g)
# R.Use
r = open(f"{C}/src/R.cs").read()
old = "    // expm1 / log1p memoised on the last argument (Gen.Memo1)\n"
assert r.count(old) == 1
r = r.replace(old, """    // speed copy: a cached site's value, its flags merged at the use
    [MethodImpl(AI)] public static double Use(double v, int e, ref int err) { err |= e; return v; }
    [MethodImpl(AI)] public static float Use(float v, int e, ref int err) { err |= e; return v; }
""" + old)
open(f"{C}/src/R.cs", "w").write(r)
print("patched")
