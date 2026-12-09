// Driver (hand-written, model independent): runs one generated form (loop or recursive) of one model over a book,
// on one thread or several, and reports times, memory and allocations as one JSON line. The generated code is
// reached only through Gen.Book and Gen.Worker, which both forms provide.
//
//   dotnet Driver.dll --inputs DIR --book shipped|timing|N [--threads K] [--reps 5] [--min-sample-s 0.5]
//                     [--out DIR] [--perpol FILE] [--totals FILE]
using System.Diagnostics;
using System.Text.Json;
using Pilot.Generated;
using Pilot.Runtime;

static class Program
{
    static int Main(string[] args)
    {
        var t0 = Stopwatch.StartNew();
        var a = new Dictionary<string, string>();
        for (int i = 0; i + 1 < args.Length; i += 2) a[args[i].TrimStart('-')] = args[i + 1];
        string inputs = a["inputs"], bookKind = a.GetValueOrDefault("book", "timing");
        int threads = int.Parse(a.GetValueOrDefault("threads", "1"));
        int reps = int.Parse(a.GetValueOrDefault("reps", "5"));
        double minSample = double.Parse(a.GetValueOrDefault("min-sample-s", "0.5"), System.Globalization.CultureInfo.InvariantCulture);
        var res = JsonDocument.Parse(File.ReadAllText(Path.Combine(inputs, "results.json"))).RootElement;
        int P = res.GetProperty("points").GetInt32();
        int Tref = res.GetProperty("T").GetInt32();
        long N = bookKind == "shipped" ? P : bookKind == "timing" ? res.GetProperty("timing_policies").GetInt64() : long.Parse(bookKind);
        var rows = new long[N];
        for (long n = 0; n < N; n++) rows[n] = n % P;

        // load: the inputs and the book
        var tl = Stopwatch.StartNew();
        var data = new Data(inputs);
        var book = new Gen.Book(data, rows);
        double loadS = tl.Elapsed.TotalSeconds;
        long allocAfterLoad = GC.GetTotalAllocatedBytes(true);

        // horizons (also the longest month needed)
        var w0 = new Gen.Worker(book, Tref);
        long polMonths = 0, maxL = 0;
        for (long n = 0; n < N; n++) { long L = w0.Horizon(n); if (L > 0) { polMonths += L; maxL = Math.Max(maxL, L); } }
        int T = (int)Math.Max(Tref, maxL);

        // one worker per thread, created by that thread on its first run (its state and caches then lie in that
        // thread's own allocation area, not next to another thread's: no false sharing of cache lines)
        var workers = new Gen.Worker[threads];
        if (threads == 1) workers[0] = new Gen.Worker(book, T);
        bool perpol = a.ContainsKey("perpol");
        double[] pp = perpol ? new double[N * Gen.NQ * T] : null;
        long task = Math.Max(64, Math.Min(4096, (N + threads * 8 - 1) / (threads * 8)));
        var partTot = new double[threads][];
        var partErr = new long[threads][];
        for (int i = 0; i < threads; i++) { partTot[i] = new double[Gen.NQ * T]; partErr[i] = new long[4]; }
        var totals = new double[Gen.NQ * T];
        var err = new long[4];

        void RunOnce()
        {
            for (int i = 0; i < threads; i++) { Array.Clear(partTot[i]); partErr[i][0] = 0; partErr[i][1] = 0; partErr[i][2] = -1; partErr[i][3] = 0; }
            if (threads == 1)
            {
                workers[0].Run(0, N, T, partTot[0], pp, partErr[0]);
            }
            else
            {
                long next = 0;
                var ths = new Thread[threads];
                for (int i = 0; i < threads; i++)
                {
                    int k = i;
                    ths[i] = new Thread(() =>
                    {
                        if (workers[k] == null) { workers[k] = new Gen.Worker(book, T); partTot[k] = new double[Gen.NQ * T]; }
                        while (true)
                        {
                            long n0 = Interlocked.Add(ref next, task) - task;
                            if (n0 >= N) break;
                            long n1 = Math.Min(N, n0 + task);
                            // per-policy output, when asked, needs the slice of this range
                            if (pp == null) workers[k].Run(n0, n1, T, partTot[k], null, partErr[k]);
                            else
                            {
                                var sub = new double[(n1 - n0) * Gen.NQ * T];
                                workers[k].Run(n0, n1, T, partTot[k], sub, partErr[k]);
                                Array.Copy(sub, 0, pp, n0 * Gen.NQ * T, sub.Length);
                            }
                        }
                    }, 16 * 1024 * 1024);
                    ths[i].Start();
                }
                foreach (var th in ths) th.Join();
            }
            Array.Clear(totals);
            err[0] = 0; err[1] = 0; err[2] = -1; err[3] = 0;
            for (int i = 0; i < threads; i++)
            {
                for (int j = 0; j < totals.Length; j++) totals[j] += partTot[i][j];
                err[0] += partErr[i][0]; err[1] |= partErr[i][1];
                if (partErr[i][2] >= 0 && (err[2] < 0 || partErr[i][2] < err[2])) { err[2] = partErr[i][2]; err[3] = partErr[i][3]; }
            }
        }

        var sw = Stopwatch.StartNew();
        RunOnce();
        double first = sw.Elapsed.TotalSeconds;
        int inner = Math.Max(1, (int)Math.Ceiling(minSample / Math.Max(first, 1e-6)));
        var warm = new List<double>();
        long allocWarm = 0;
        for (int r = 0; r < reps; r++)
        {
            long a0 = GC.GetTotalAllocatedBytes(true);
            sw.Restart();
            for (int i = 0; i < inner; i++) RunOnce();
            warm.Add(sw.Elapsed.TotalSeconds / inner);
            allocWarm = (GC.GetTotalAllocatedBytes(true) - a0) / inner;
        }
        if (a.TryGetValue("totals", out var tf)) WriteDoubles(tf, totals, Gen.NQ, T, Tref);
        if (perpol) WritePerPolicy(a["perpol"], pp, N, Gen.NQ, T, Tref);
        var proc = Process.GetCurrentProcess();
        var o = new Dictionary<string, object>
        {
            ["model"] = Gen.Model, ["form"] = Gen.Form, ["book"] = bookKind, ["policies"] = N, ["threads"] = threads,
            ["T"] = T, ["policy_months"] = polMonths, ["load_inputs_s"] = loadS, ["first_run_s"] = first,
            ["warm_runs_s"] = warm, ["runs_per_sample"] = inner, ["best_s"] = warm.Count > 0 ? warm.Min() : first,
            ["bytes_allocated_per_warm_run"] = allocWarm, ["bytes_allocated_by_load"] = allocAfterLoad,
            ["peak_working_set_mb"] = proc.PeakWorkingSet64 / 1048576.0, ["errors"] = err,
            ["gc_server"] = System.Runtime.GCSettings.IsServerGC,
            ["tiered_pgo"] = Environment.GetEnvironmentVariable("DOTNET_TieredPGO") ?? "default (on)",
            ["runtime"] = System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription,
            ["process_s"] = t0.Elapsed.TotalSeconds,
        };
        Console.WriteLine("RESULT: " + JsonSerializer.Serialize(o));
        return 0;
    }

    // totals [NQ, T] written as [NQ, Tref] (the checker's layout)
    static void WriteDoubles(string path, double[] tot, int NQ, int T, int Tref)
    {
        using var f = new BinaryWriter(File.Create(path));
        for (int q = 0; q < NQ; q++) for (int t = 0; t < Tref; t++) f.Write(tot[q * T + t]);
    }
    static void WritePerPolicy(string path, double[] pp, long N, int NQ, int T, int Tref)
    {
        using var f = new BinaryWriter(File.Create(path));
        for (long n = 0; n < N; n++) for (int q = 0; q < NQ; q++) for (int t = 0; t < Tref; t++) f.Write(pp[(n * NQ + q) * T + t]);
    }
}
