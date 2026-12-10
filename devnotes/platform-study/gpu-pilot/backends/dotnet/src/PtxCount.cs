// Float64 instructions in a PTX module (BACKEND-TASK, after the precision study, item 5): per function, and for a
// kernel entry inside and outside its month loop(s). ILGPU places basic blocks out of source order, so the loops are
// found on the control-flow graph: basic blocks split at labels and after branches, dominators (Cooper, Harvey and
// Kennedy), natural loops of the back edges. A month loop is an outermost loop holding at least 10% of the entry's
// instructions (the inlined model month); the warp trees, the quantity loops and the model's table loops are inside
// it or too small. An instruction counts as float64 when its opcode carries a .f64 type: arithmetic and compares,
// conversions (cvt to or from f64), and loads, stores and moves of f64 (reported apart).
using System.Text.RegularExpressions;
namespace Backend;

public static class PtxCount
{
    static readonly Regex Head = new(@"^\s*(?:\.visible\s+|\.weak\s+|\.extern\s+)?\.(entry|func)\s+(?:\([^)]*\)\s*)?([\w$]+)", RegexOptions.Compiled);
    static readonly Regex Label = new(@"^\s*([\w$]+):\s*$", RegexOptions.Compiled);
    static readonly Regex Bra = new(@"^\s*(@!?%\w+\s+)?bra(?:\.uni)?\s+([\w$]+)\s*;", RegexOptions.Compiled);
    static readonly Regex Ret = new(@"^\s*(@!?%\w+\s+)?(ret|exit|trap)\b", RegexOptions.Compiled);

    // kind of a float64 instruction: "arith", "cvt", "mem" (ld/st/mov), or null
    static string? F64(string ins)
    {
        string t = ins.Trim();
        if (t.StartsWith("@")) { int sp = t.IndexOfAny(new[] { ' ', '\t' }); t = t[(sp + 1)..].TrimStart(); }
        int e = t.IndexOfAny(new[] { ' ', '\t', ';' });
        string op = e < 0 ? t : t[..e];
        if (!op.Contains(".f64")) return null;
        if (op.StartsWith("cvt")) return "cvt";
        if (op.StartsWith("ld") || op.StartsWith("st") || op.StartsWith("mov")) return "mem";
        return "arith";
    }

    public static Dictionary<string, object> Analyse(string ptx)
    {
        var lines = ptx.Split('\n');
        var res = new Dictionary<string, object>();
        var heads = new List<(int at, string kind, string name)>();
        for (int i = 0; i < lines.Length; i++) { var m = Head.Match(lines[i]); if (m.Success) heads.Add((i, m.Groups[1].Value, m.Groups[2].Value)); }
        for (int h = 0; h < heads.Count; h++)
        {
            int a = heads[h].at, b = h + 1 < heads.Count ? heads[h + 1].at : lines.Length;
            res[heads[h].name] = heads[h].kind == "entry" ? Entry(lines, a, b) : Totals(lines, a, b, null);
        }
        return res;
    }

    static bool IsIns(string l)
    {
        string t = l.Trim();
        return t.EndsWith(";") && !t.StartsWith(".") && !t.StartsWith("//") && !t.StartsWith("{") && !t.StartsWith("}");
    }

    static Dictionary<string, object> Totals(string[] L, int a, int b, HashSet<int>? only)
    {
        int ar = 0, cv = 0, mem = 0, all = 0;
        for (int i = a; i < b; i++)
        {
            if (!IsIns(L[i]) || (only != null && !only.Contains(i))) continue;
            all++;
            switch (F64(L[i])) { case "arith": ar++; break; case "cvt": cv++; break; case "mem": mem++; break; }
        }
        return new() { ["instructions"] = all, ["f64_arith"] = ar, ["f64_cvt"] = cv, ["f64_ld_st_mov"] = mem, ["f64_total"] = ar + cv + mem };
    }

    static Dictionary<string, object> Entry(string[] L, int a, int b)
    {
        // basic blocks: lists of instruction line numbers
        var blocks = new List<List<int>>(); var labelOf = new Dictionary<string, int>();
        var cur = new List<int>(); blocks.Add(cur);
        for (int i = a; i < b; i++)
        {
            var lm = Label.Match(L[i]);
            if (lm.Success) { if (cur.Count > 0) { cur = new List<int>(); blocks.Add(cur); } labelOf[lm.Groups[1].Value] = blocks.Count - 1; continue; }
            if (!IsIns(L[i])) continue;
            cur.Add(i);
            if (Bra.IsMatch(L[i]) || Ret.IsMatch(L[i])) { cur = new List<int>(); blocks.Add(cur); }
        }
        int n = blocks.Count;
        var succ = new List<int>[n]; var pred = new List<int>[n];
        for (int k = 0; k < n; k++) { succ[k] = new(); pred[k] = new(); }
        for (int k = 0; k < n; k++)
        {
            bool fall = true;
            if (blocks[k].Count > 0)
            {
                string last = L[blocks[k][^1]];
                var bm = Bra.Match(last);
                if (bm.Success)
                {
                    if (labelOf.TryGetValue(bm.Groups[2].Value, out int tgt)) succ[k].Add(tgt);
                    fall = bm.Groups[1].Success;
                }
                else { var rm = Ret.Match(last); if (rm.Success) fall = rm.Groups[1].Success; }
            }
            if (fall && k + 1 < n && !succ[k].Contains(k + 1)) succ[k].Add(k + 1);
        }
        for (int k = 0; k < n; k++) foreach (int s in succ[k]) pred[s].Add(k);
        // reverse post-order from block 0, then dominators
        var rpo = new List<int>(); var seen = new bool[n];
        var stack = new Stack<(int, int)>(); stack.Push((0, 0)); seen[0] = true;
        while (stack.Count > 0)
        {
            var (v, ix) = stack.Pop();
            if (ix < succ[v].Count) { stack.Push((v, ix + 1)); int w = succ[v][ix]; if (!seen[w]) { seen[w] = true; stack.Push((w, 0)); } }
            else rpo.Add(v);
        }
        rpo.Reverse();
        var order = new int[n]; Array.Fill(order, -1);
        for (int k = 0; k < rpo.Count; k++) order[rpo[k]] = k;
        var idom = new int[n]; Array.Fill(idom, -1); idom[0] = 0;
        bool changed = true;
        while (changed)
        {
            changed = false;
            foreach (int v in rpo)
            {
                if (v == 0) continue;
                int nd = -1;
                foreach (int p in pred[v])
                {
                    if (order[p] < 0 || idom[p] < 0) continue;
                    if (nd < 0) { nd = p; continue; }
                    int x = p, y = nd;
                    while (x != y) { while (order[x] > order[y]) x = idom[x]; while (order[y] > order[x]) y = idom[y]; }
                    nd = x;
                }
                if (nd >= 0 && idom[v] != nd) { idom[v] = nd; changed = true; }
            }
        }
        bool Dom(int h, int v) { if (order[v] < 0) return false; while (true) { if (v == h) return true; if (v == 0) return false; v = idom[v]; } }
        // natural loops by header
        var loops = new Dictionary<int, HashSet<int>>();
        for (int u = 0; u < n; u++)
            foreach (int h in succ[u])
                if (order[u] >= 0 && Dom(h, u))
                {
                    if (!loops.TryGetValue(h, out var body)) loops[h] = body = new HashSet<int> { h };
                    var work = new Stack<int>(); if (body.Add(u)) work.Push(u);
                    while (work.Count > 0) { int x = work.Pop(); foreach (int p in pred[x]) if (order[p] >= 0 && body.Add(p)) work.Push(p); }
                }
        int Ins(HashSet<int> body) => body.Sum(k => blocks[k].Count);
        int total = blocks.Sum(bl => bl.Count);
        var outer = loops.Values.Where(l => !loops.Values.Any(o => o != l && o.Count > l.Count && o.IsSupersetOf(l))).ToList();
        var month = outer.Where(l => Ins(l) >= total / 10).ToList();
        var inside = new HashSet<int>(month.SelectMany(l => l).SelectMany(k => blocks[k]));
        var outside = new HashSet<int>(blocks.SelectMany(bl => bl).Where(i => !inside.Contains(i)));
        return new()
        {
            ["month_loops"] = month.Count,
            ["inside_month_loop"] = Totals(L, a, b, inside),
            ["outside_month_loop"] = Totals(L, a, b, outside),
        };
    }
}
