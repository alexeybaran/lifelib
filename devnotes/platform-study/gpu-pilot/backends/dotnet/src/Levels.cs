// The CPU loop form of a schedule with one nested item level (BACKEND-SPEC section 10; DV01), model independent but
// for the report's names (spec 10: the item results pv_acc and net_cf, the keyed function mkt_price). Per policy:
// the policy level's months; for each close m, the imports from the policy's quantities at month m + 1; for each
// curve, the item (m, k) from its own start month; its liability_pv = -(pv_acc at its last month), or -0.0 when it
// has no month; the base items' net_cf summed per close and month. Workers as LoopMain (tasks of consecutive
// policies, worker sums in worker order). The report: base, dv01 and cs01 sums in policy index order.
#if LEVELS
using System.Diagnostics;
namespace Backend;

public static class LevelsMain
{
    static int NC => LV.CLOSES.Length;
    static int NK => LV.CURVES.Length;

    public static int Run(string[] a, Dictionary<string, object> o)
    {
        string dir = a[0], book = a[1], outDir = a[3]; int W = int.Parse(a[2]);
        long P = M.P;
        long N = book == "shipped" ? P : book == "twins1050" ? 1050 : long.Parse(book);
        long mod = book == "twins1050" ? 7 : P;
        var d = Data.Load(dir, P);
        var B = new Book { NR = P };
        foreach (var kv in d) typeof(Book).GetField("f_" + kv.Key)!.SetValue(B, kv.Value);
        var lpv = new double[N * NC * NK];
        double[] dv01 = null, cs01 = null; long[] errs = null; long bpe = 0;
        void RunBook()
        {
            var (cf, e, pe) = W == 1 ? Worker(B, N, mod, lpv, 0, N, 1) : Many(B, N, mod, lpv, W);
            errs = e; bpe = pe;
            Report(B, N, lpv, cf, bpe, out dv01, out cs01);
        }
        var sw = Stopwatch.StartNew();
        RunBook(); o["warmup_s"] = sw.Elapsed.TotalSeconds;
        var runs = new List<double>();
        for (int r = 0; r < Data.Reps(); r++) { sw.Restart(); RunBook(); runs.Add(sw.Elapsed.TotalSeconds); }
        Directory.CreateDirectory(outDir);
        string path = Path.Combine(outDir, "liability_pv.bin");
        Data.WriteF64(path, lpv); Data.WriteF64(Path.Combine(outDir, "dv01.bin"), dv01); Data.WriteF64(Path.Combine(outDir, "cs01.bin"), cs01);
        double best = runs.Count > 0 ? runs.Min() : (double)o["warmup_s"];
        o["book"] = book; o["policies"] = N; o["items_per_policy"] = NC * NK; o["workers"] = W; o["runs_s"] = runs; o["best_s"] = best;
        o["policies_per_s"] = N / best; o["book_projection_end"] = bpe;
        o["errors"] = new Dictionary<string, object> { ["policies"] = errs[0], ["flags"] = errs[1],
            ["first_policy"] = errs[0] > 0 ? errs[2] : null, ["first_cell_id"] = errs[0] > 0 ? errs[3] : null };
        o["out"] = path;
        o["workers_kind"] = W == 1 ? "the calling thread (no parallel machinery)" : "threads";
        return Data.Emit(o);
    }

    // policies [a, b) on one worker: lpv per policy, the base items' net_cf per close and month, errors, the largest horizon
    static (double[] cf, long[] errs, long bpe) Worker(Book B, long N, long mod, double[] lpv, long a, long b, long step, Func<long> next = null)
    {
        var s = new State(); M.Alloc(ref s);
        var v = new VState(); V.Alloc(ref v);
        var o = new double[M.NQ]; var ov = new double[V.NQ];
        var topq = new double[M.NQ * M.T];
        var cf = new double[NC * V.T];
        var x = new double[LV.IMPORT_Q.Length];
        var dummyD = new long[1];
        var e = new long[4]; long bpe = 0;
        while (true)
        {
            if (next != null) { a = next(); if (a >= N) break; b = Math.Min(a + step, N); }
            for (long n = a; n < b; n++)
            {
                long r = n % mod;
                long L = M.Init(B, ref s, r);
                Array.Clear(topq);
                for (long t0 = 0; t0 < L + M.DMAX; t0++)
                {
                    if (M.Full(ref s, t0)) M.MonthFast(B, ref s, t0, o, dummyD, 0, false); else M.Month(B, ref s, t0, o, dummyD, 0, false);
                    for (int q = 0; q < M.NQ; q++) { long tq = t0 - M.QDelay(q); if (tq >= 0 && tq < L) topq[q * M.T + tq] = o[q]; }
                }
                int err = s.err, cell = s.err_cell;
                for (int ci = 0; ci < NC; ci++)
                {
                    long m = LV.CLOSES[ci];
                    for (int k = 0; k < x.Length; k++) x[k] = m + 1 < M.T ? topq[LV.IMPORT_Q[k] * M.T + m + 1] : 0.0;
                    for (int kk = 0; kk < NK; kk++)
                    {
                        LV.SetItem(ref v, LV.ITEMS[ci * NK + kk]);
                        LV.SetImports(ref v, x);
                        long Lv = V.Init(B, ref v, r), T0 = v.T0;
                        double pv = 0.0;
                        for (long t0 = T0; t0 < Lv + V.DMAX; t0++)
                        {
                            if (V.Full(ref v, t0)) V.MonthFast(B, ref v, t0, ov, dummyD, 0, false); else V.Month(B, ref v, t0, ov, dummyD, 0, false);
                            if (t0 == Lv - 1) pv = ov[LV.Q_PV];
                            if (kk == 0 && t0 < Lv) cf[ci * V.T + t0] += ov[LV.Q_CF];
                        }
                        lpv[(n * NC + ci) * NK + kk] = -(Lv - 1 >= T0 ? pv : 0.0);
                        if (Lv > bpe) bpe = Lv;
                        if (v.err != 0) { err |= v.err; if (cell == 0) cell = v.err_cell; }
                    }
                }
                if (err != 0) { if (e[0] == 0 || n < e[2]) { e[2] = n; e[3] = cell; } e[0]++; e[1] |= err; }
            }
            if (next == null) break;
        }
        return (cf, e, bpe);
    }

    static (double[] cf, long[] errs, long bpe) Many(Book B, long N, long mod, double[] lpv, int W)
    {
        long task = Math.Clamp((N + 64L * W - 1) / (64L * W), 1, 4096);
        long ctr = 0;
        var res = new (double[] cf, long[] errs, long bpe)[W];
        var th = new Thread[W];
        for (int w = 0; w < W; w++)
        {
            int ww = w;
            th[w] = new Thread(() => res[ww] = Worker(B, N, mod, lpv, 0, 0, task, () => Interlocked.Add(ref ctr, task) - task));
            th[w].Start();
        }
        foreach (var t in th) t.Join();
        var cf = new double[NC * V.T]; var e = new long[4]; long bpe = 0;
        for (int w = 0; w < W; w++)
        {
            for (int k = 0; k < cf.Length; k++) cf[k] += res[w].cf[k];
            var ee = res[w].errs;
            if (ee[0] > 0) { if (e[0] == 0 || ee[2] < e[2]) { e[2] = ee[2]; e[3] = ee[3]; } e[0] += ee[0]; e[1] |= ee[1]; }
            bpe = Math.Max(bpe, res[w].bpe);
        }
        return (cf, e, bpe);
    }

    // spec 10's report: base[m] and the shocked sums over policies in index order; dv01 = base - shocked;
    // cs01 by one route (spec 10): sum over j of cf[m][j] * (mkt_price(m + 1, k, m + j + 2) - mkt_price(m + 1, base,
    // m + j + 2)), each price in the build's precision, the difference and the sum in binary64
    public static void Report(Book B, long N, double[] lpv, double[] cf, long bpe, out double[] dv01, out double[] cs01)
    {
        int NKe = NK - 1;
        dv01 = new double[NC * NKe]; cs01 = new double[NC * NKe];
        var v = new VState(); V.Alloc(ref v);
        for (int ci = 0; ci < NC; ci++)
        {
            long m = LV.CLOSES[ci];
            double bas = 0.0;
            for (long n = 0; n < N; n++) bas += lpv[(n * NC + ci) * NK];
            for (int kk = 1; kk < NK; kk++)
            {
                double sm = 0.0;
                for (long n = 0; n < N; n++) sm += lpv[(n * NC + ci) * NK + kk];
                dv01[ci * NKe + kk - 1] = bas - sm;
                double c = 0.0;
                for (long j = 0; j < Math.Max(0, bpe - m - 1); j++)
                    c += cf[ci * V.T + m + 1 + j] * (LV.Price(B, ref v, m + 1, LV.CURVES[kk], m + j + 2) - LV.Price(B, ref v, m + 1, LV.CURVES[0], m + j + 2));
                cs01[ci * NKe + kk - 1] = c;
            }
        }
    }
}
#endif
