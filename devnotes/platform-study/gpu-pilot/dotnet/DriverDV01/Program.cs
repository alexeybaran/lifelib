// DV01 driver (hand-written; the model is generated): the report of the nested DV01 model over a book, from the two
// generated item levels, in either form (loop or recursive), on one thread or several.
//   level Actual (namespace Pilot.Generated.Actual): the policy, months 0 .. max(close) + 1;
//   level Valuation (Pilot.Generated.Valuation): one item per (close m, curve k) of each policy, months m + 1 ..
//       proj_len() - 1, importing three Actual values of month m + 1; its outputs net_cf and pv_acc.
// Report (dv01_sec report.py / outer.py, as the pilot inputs' README states it), per close m:
//   base = sum over policies, in index order, of liability_pv(m, i, base);  liability_pv = -pv = -pv_acc(last month)
//   dv01[m][k] = base - sum over i of liability_pv(m, i, k)
//   cf[j] = sum over i of the base item's net_cf(m + 1 + j);  cs01[m][k] = sum over j of cf[j] * (price(m+1, k, m+j+2) - price(m+1, -1, m+j+2))
//
//   dotnet DriverDV01.dll --inputs DIR --book shipped|twins1050|N [--threads K] [--reps 3] [--out DIR]
using System.Diagnostics;
using System.Reflection;
using System.Text.Json;
using Pilot.Runtime;
using A = Pilot.Generated.Actual.Gen;
using V = Pilot.Generated.Valuation.Gen;

static class Program
{
    static int Main(string[] args)
    {
        var a = new Dictionary<string, string>();
        for (int i = 0; i + 1 < args.Length; i += 2) a[args[i].TrimStart('-')] = args[i + 1];
        string inputs = a["inputs"], bookKind = a.GetValueOrDefault("book", "shipped");
        int threads = int.Parse(a.GetValueOrDefault("threads", "1"));
        int reps = int.Parse(a.GetValueOrDefault("reps", "3"));
        string outDir = a.GetValueOrDefault("out", ".");
        var rep = JsonDocument.Parse(File.ReadAllText(Path.Combine(inputs, "report.json"))).RootElement;
        long[] months = rep.GetProperty("months").EnumerateArray().Select(x => x.GetInt64()).ToArray();
        long[] keys = rep.GetProperty("keys").EnumerateArray().Select(x => x.GetInt64()).ToArray();
        int NM = months.Length, NK = keys.Length + 1;            // curves: base (-1), then the keys
        var data = new Data(inputs);
        int P = data.P;
        long N = bookKind == "shipped" ? P : bookKind == "twins1050" ? 1050 : long.Parse(bookKind);
        var rows = new long[N];
        for (long n = 0; n < N; n++) rows[n] = bookKind == "twins1050" ? n % 7 : n % P;
        var tl = Stopwatch.StartNew();
        var bookA = new A.Book(data, rows);
        var bookV = new V.Book(data, rows);
        double loadS = tl.Elapsed.TotalSeconds;
        int TA = (int)(months.Max() + 2), TV = 600;

        // the book's projection end (max proj_len): the cash-flow offsets of cs01 run below it
        var wv0 = new V.Worker(bookV, TV);
        long bpe = 0;
        for (long n = 0; n < N; n++) bpe = Math.Max(bpe, wv0.Horizon(n));

        var lpv = new double[N * NM * NK];                     // liability_pv [policy][close][curve]
        var cfPart = new double[threads][][];                  // per thread and close: the base items' totals [q][month]
        var errA = new long[threads][]; var errV = new long[threads][];
        for (int i = 0; i < threads; i++)
        {
            cfPart[i] = new double[NM][];
            for (int ci = 0; ci < NM; ci++) cfPart[i][ci] = new double[V.NQ * TV];
            errA[i] = new long[4]; errV[i] = new long[4];
        }
        var next = new long[1];
        long task = Math.Max(1, Math.Min(64, (N + threads * 8 - 1) / (threads * 8)));
        var clone = typeof(object).GetMethod("MemberwiseClone", BindingFlags.NonPublic | BindingFlags.Instance)!;

        void Work(int k)
        {
            var wa = new A.Worker(bookA, TA);
            var bv = (V.Book)clone.Invoke(bookV, null)!;      // this thread's item parameters and imports
            bv.imp_av_pp_open = new double[N]; bv.imp_credit_rate_open = new double[N]; bv.imp_pols_if_open = new double[N];
            var wv = new V.Worker(bv, TV);
            var dummyA = new double[A.NQ * TA];
            var ppA = new double[task * A.NQ * TA];
            var ppV = new double[task * V.NQ * TV];
            var dummyV = new double[V.NQ * TV];
            var Ls = new long[task];
            while (true)
            {
                long n0 = Interlocked.Add(ref next[0], task) - task;
                if (n0 >= N) break;
                long n1 = Math.Min(N, n0 + task);
                wa.Run(n0, n1, TA, dummyA, ppA, errA[k]);
                for (long n = n0; n < n1; n++) Ls[n - n0] = wv.Horizon(n);
                for (int ci = 0; ci < NM; ci++)
                {
                    long tc = months[ci] + 1;                   // the import month
                    for (long n = n0; n < n1; n++)
                    {
                        long b = (n - n0) * A.NQ * TA;
                        bv.imp_av_pp_open[n] = ppA[b + 0 * TA + tc];
                        bv.imp_credit_rate_open[n] = ppA[b + 1 * TA + tc];
                        bv.imp_pols_if_open[n] = ppA[b + 2 * TA + tc];
                    }
                    for (int kk = 0; kk < NK; kk++)
                    {
                        bv.valuation_month = months[ci];
                        bv.shock = kk == 0 ? -1 : keys[kk - 1];
                        wv.Run(n0, n1, TV, kk == 0 ? cfPart[k][ci] : dummyV, ppV, errV[k]);
                        for (long n = n0; n < n1; n++)
                        {
                            long L = Ls[n - n0], last = L - 1;
                            double pv = last >= tc ? ppV[(n - n0) * V.NQ * TV + 1 * TV + last] : 0.0;
                            lpv[(n * NM + ci) * NK + kk] = -pv;
                        }
                    }
                }
            }
        }

        double[] dv01 = new double[NM * (NK - 1)], cs01 = new double[NM * (NK - 1)];
        void RunOnce()
        {
            for (int i = 0; i < threads; i++)
            {
                foreach (var x in cfPart[i]) Array.Clear(x);
                Array.Clear(errA[i]); Array.Clear(errV[i]); errA[i][2] = -1; errV[i][2] = -1;
            }
            next[0] = 0;
            if (threads == 1) Work(0);
            else
            {
                var ths = new Thread[threads];
                for (int i = 0; i < threads; i++) { int k = i; ths[i] = new Thread(() => Work(k)); ths[i].Start(); }
                foreach (var th in ths) th.Join();
            }
            // the report: sums over policies in index order; cash flows over threads in thread order
            for (int ci = 0; ci < NM; ci++)
            {
                long m = months[ci];
                double bse = 0.0;
                for (long n = 0; n < N; n++) bse += lpv[(n * NM + ci) * NK + 0];
                var cf = new double[TV];
                for (int i = 0; i < threads; i++) for (int t = 0; t < TV; t++) cf[t] += cfPart[i][ci][0 * TV + t];
                for (int kk = 1; kk < NK; kk++)
                {
                    double s = 0.0;
                    for (long n = 0; n < N; n++) s += lpv[(n * NM + ci) * NK + kk];
                    dv01[ci * (NK - 1) + kk - 1] = bse - s;
                    double c = 0.0;
                    for (long j = 0; j < Math.Max(0, bpe - m - 1); j++)     // one route: cf * (P_k - P_base)
                        c += cf[m + 1 + j] * (V.Fn_mkt_price(bookV, m + 1, keys[kk - 1], m + j + 2)
                                              - V.Fn_mkt_price(bookV, m + 1, -1, m + j + 2));
                    cs01[ci * (NK - 1) + kk - 1] = c;
                }
            }
        }

        var sw = Stopwatch.StartNew();
        RunOnce();
        double first = sw.Elapsed.TotalSeconds;
        var runs = new List<double>();
        for (int r = 0; r < reps; r++) { sw.Restart(); RunOnce(); runs.Add(sw.Elapsed.TotalSeconds); }
        Directory.CreateDirectory(outDir);
        void W(string f, double[] x) { using var w = new BinaryWriter(File.Create(Path.Combine(outDir, f))); foreach (var v in x) w.Write(v); }
        W("liability_pv.bin", lpv); W("dv01.bin", dv01); W("cs01.bin", cs01);
        long[] e = new long[4] { 0, 0, -1, 0 };
        foreach (var x in errA.Concat(errV)) { e[0] += x[0]; e[1] |= x[1]; if (x[2] >= 0 && (e[2] < 0 || x[2] < e[2])) { e[2] = x[2]; e[3] = x[3]; } }
        var o = new Dictionary<string, object> { ["form"] = A.Form, ["book"] = bookKind, ["policies"] = N, ["threads"] = threads,
            ["valuation_items_per_policy"] = NM * NK, ["book_projection_end"] = bpe, ["load_inputs_s"] = loadS,
            ["first_run_s"] = first, ["warm_runs_s"] = runs, ["best_s"] = runs.Count > 0 ? runs.Min() : first,
            ["errors"] = e, ["peak_working_set_mb"] = Process.GetCurrentProcess().PeakWorkingSet64 / 1048576.0 };
        File.WriteAllText(Path.Combine(outDir, "timing_dv01.json"), JsonSerializer.Serialize(new Dictionary<string, object> {
            ["platform"] = "csharp-looptool", ["variant"] = A.Form, ["task"] = "dv01", ["book"] = bookKind, ["threads"] = threads,
            ["workers_kind"] = "threads", ["cores"] = Environment.ProcessorCount, ["load_average_at_start"] = 0.0,
            ["process_s"] = sw.Elapsed.TotalSeconds, ["load_inputs_s"] = loadS, ["first_run_s"] = first,
            ["warm_run_s"] = runs.Count > 0 ? runs.Min() : first, ["peak_rss_mb"] = Process.GetCurrentProcess().PeakWorkingSet64 / 1048576.0 }));
        Console.WriteLine("RESULT: " + JsonSerializer.Serialize(o));
        return 0;
    }
}
