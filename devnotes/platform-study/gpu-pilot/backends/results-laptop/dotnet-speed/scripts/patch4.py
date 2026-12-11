"""Speed copy, generator change 4, behind PILOT_SPEED=...,locals: in each part of the split month (MonthFast; VA's
175-cell month in parts of 24), the cells' bodies written into the part with the cells as C# locals: a cell computed
in the part is a local, one read from an earlier part is loaded into a local once at the part's start, and the part
writes its cells back to the state once at its end. The arithmetic, its order and the flags are the cells' own; the
ring, history and output writes take the local's value. (Functions read no current cell in any schedule.)"""
import os
C = os.path.expanduser("~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed")
p = f"{C}/gen/Gen/Gen.cs"
g = open(p).read()
assert "SpLocals" not in g and "SpHist" in g
def rep(old, new, cnt=1):
    global g
    assert g.count(old) == cnt, (old, g.count(old))
    g = g.replace(old, new)
rep("""    bool SpHist => form == "loop" && SPEED.Contains("hist");""", """    bool SpHist => form == "loop" && SPEED.Contains("hist");
    bool SpLocals => form == "loop" && SPEED.Contains("locals");
    readonly Dictionary<string, List<string>> cellLines = new();   // each cell's method text (for the locals form)
    // the cell's body as statements of a part: its locals in a block, `return X;` -> local assignment and a jump
    List<string> InlineCell(string nm)
    {
        var L = cellLines[nm]; int a = L.FindIndex(x => x.Trim() == "{"), b = L.FindLastIndex(x => x.Trim() == "}");
        var o = new List<string> { "        {" };
        foreach (var x in L.Skip(a + 1).Take(b - a - 1))
            o.Add("    " + System.Text.RegularExpressions.Regex.Replace(x, @"\\breturn ([^;]+);", m => $"{{ lc_{nm} = {m.Groups[1].Value}; goto E_{nm}; }}"));
        o.Add("        }"); o.Add($"        E_{nm}: ;");
        return o;
    }""")
rep("""        foreach (var c in Arr(S.GetProperty("month"), "cells")) bodies.AddRange(Method($"C_{Str(c, "name")}", c, ", long t"));""",
    """        foreach (var c in Arr(S.GetProperty("month"), "cells")) { var ml = Method($"C_{Str(c, "name")}", c, ", long t"); cellLines[Str(c, "name")] = ml; bodies.AddRange(ml); }""")
# keep the cell names beside the MonthFast lines
rep("""        var gl = new List<string>(); var fl = new List<string>(); long fmax = 0;""", """        var gl = new List<string>(); var fl = new List<string>(); var fn = new List<string>(); var fb = new List<string>(); long fmax = 0;""")
rep("""            fl.Add($"        t = t0 - {delay}L; {body}");""", """            fl.Add($"        t = t0 - {delay}L; {body}"); fn.Add(nm); fb.Add(body);""")
rep("""                for (int i = 0; i < cl.Count; i += MonthSplit) { parts.Add(cl.Skip(i).Take(MonthSplit).ToList()); w.Add($"        {name}Part{parts.Count - 1}(B, ref s, t0, disc, dbase, wdisc);"); }""",
"""                for (int i = 0; i < cl.Count; i += MonthSplit)
                {
                    var part = cl.Skip(i).Take(MonthSplit).ToList();
                    if (SpLocals && name == "MonthFast") part = LocalsPart(i, Math.Min(MonthSplit, cl.Count - i));
                    parts.Add(part); w.Add($"        {name}Part{parts.Count - 1}(B, ref s, t0, disc, dbase, wdisc);");
                }""")
rep("""        void EmitMonth(string name, List<string> cl, List<string> ol)
        {""", """        // a part of MonthFast with its cells as locals
        List<string> LocalsPart(int i0, int n)
        {
            var body = new List<string>(); var mine = fn.Skip(i0).Take(n).ToList();
            for (int j = i0; j < i0 + n; j++)
            {
                string nm = fn[j]; long delay = Int(cells[nm], "delay");
                body.Add($"        t = t0 - {delay}L;");
                body.AddRange(InlineCell(nm));
                string rest = fb[j].Replace($"s.c_{nm} = C_{nm}(B, ref s, t);", "").Trim();
                if (rest.Length > 0) body.Add("        " + rest);
            }
            var text = string.Join("\\n", body);
            text = System.Text.RegularExpressions.Regex.Replace(text, @"\\bs\\.c_(\\w+)\\b", m => "lc_" + m.Groups[1].Value);
            var used = System.Text.RegularExpressions.Regex.Matches(text, @"\\blc_(\\w+)\\b").Select(m => m.Groups[1].Value).Distinct().ToList();
            var o = new List<string>();
            foreach (var u in used) o.Add($"        {BType(cells[u])} lc_{u} = " + (mine.Contains(u) ? "default;" : $"s.c_{u};"));
            o.Add(text);
            foreach (var u in mine) o.Add($"        s.c_{u} = lc_{u};");
            LocalsCells += mine.Count; LocalsLoads += used.Count(u => !mine.Contains(u));
            return o;
        }
        void EmitMonth(string name, List<string> cl, List<string> ol)
        {""")
rep("    public int HistRings, HistReads, HistReadsAll;", "    public int HistRings, HistReads, HistReadsAll, LocalsCells, LocalsLoads;")
rep("""+ $"; rings depth<=2 {gg.rings.Values.Count(c => gg.ScalarRing(c))} of {gg.rings.Count}; hist reads scalar {gg.HistReads} of {gg.HistReadsAll}");""",
    """+ $"; rings depth<=2 {gg.rings.Values.Count(c => gg.ScalarRing(c))} of {gg.rings.Count}; hist reads scalar {gg.HistReads} of {gg.HistReadsAll}; locals: {gg.LocalsCells} cells in parts, {gg.LocalsLoads} loads at part starts");""")
open(p, "w").write(g)
print("patched 4")
