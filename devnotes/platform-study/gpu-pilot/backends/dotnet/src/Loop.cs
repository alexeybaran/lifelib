// The CPU loop form's driver (BACKEND-TASK section 2), model independent: W workers (threads), tasks of
// clamp(ceil(N/(8W)), 64, 4096) consecutive policies from a shared counter (Interlocked.Add), per-worker totals
// [Q][T] in float64 added in worker order at the end; one worker = no parallel machinery.
using System.Diagnostics;
namespace Backend;

public static class LoopMain
{
#if !LEVELS
    static readonly bool SplitTimingMonths = Environment.GetEnvironmentVariable("PILOT_LOOP_TUNED") == "1";
#endif
    public static int Main(string[] a)
    {
        // loop-run INPUTS BOOK WORKERS OUT MODEL
        var o = Data.Head("loop-run", a.Length > 4 ? a[4] : "?");
        try
        {
            string dir = a[0], book = a[1], outDir = a[3]; int W = int.Parse(a[2]);
            // gpu-order: the GPU form's arithmetic order on the CPU (the same generated model text, compiled for the
            // CPU), for gpu-check-cpu: blocks of 128 policies, per month and quantity the warp shuffle-down tree
            // (16, 8, 4, 2, 1) and the 4 warps in order into block partials, chunks of C policies whose partials are
            // added into the totals in block order: the additions of Gpu.cs MainKernel and ReduceKernel.
            bool gpuOrder = a.Length > 5 && a[5] == "gpu-order";
#if LEVELS
            return LevelsMain.Run(a, o);     // a schedule with a nested item level (DV01)
#endif
            if (gpuOrder) o["command"] = "gpu-emulate";
            long N = Data.BookSize(book);
            var d = Data.Load(dir, M.P);
            var B = new Book { NR = M.P };
            foreach (var kv in d) typeof(Book).GetField("f_" + kv.Key)!.SetValue(B, kv.Value);
            bool shipped = book == "shipped";
            var res = shipped ? new double[N * M.NQ * M.T] : null;
            var disc = shipped ? new long[N * Math.Max(1, M.NDISC) * M.T] : new long[1];
            double[] Run(out long[] errs)
            {
                if (res != null) Array.Clear(res); 
                if (gpuOrder) return GpuOrder(B, N, W, res, disc, out errs);
                return W == 1 ? One(B, N, res, disc, out errs) : Many(B, N, W, res, disc, out errs);
            }
            var sw = Stopwatch.StartNew();
            var tot = Run(out var errs);
            o["warmup_s"] = sw.Elapsed.TotalSeconds;
            var runs = new List<double>();
            for (int r = 0; r < Data.Reps(); r++) { sw.Restart(); tot = Run(out errs); runs.Add(sw.Elapsed.TotalSeconds); }
            Directory.CreateDirectory(outDir);
            string path = Path.Combine(outDir, Data.OutName(book, N));
            if (shipped) { Data.WriteF64(path, res); Data.WriteI64(Path.Combine(outDir, "discrete_shipped.bin"), M.NDISC > 0 ? disc : new long[0]); }
            else Data.WriteF64(path, tot);
            double best = runs.Count > 0 ? runs.Min() : (double)o["warmup_s"];
            o["book"] = book; o["policies"] = N; o["workers"] = W; o["runs_s"] = runs; o["best_s"] = best;
            o["policies_per_s"] = N / best;
            o["errors"] = new Dictionary<string, object> { ["policies"] = errs[0], ["flags"] = errs[1],
                ["first_policy"] = errs[0] > 0 ? errs[2] : null, ["first_cell_id"] = errs[0] > 0 ? errs[3] : null };
            o["out"] = path;
            o["workers_kind"] = W == 1 ? "the calling thread (no parallel machinery)" : "threads";
        }
        catch (Exception e) { o["ok"] = false; o["error"] = e.GetType().Name + ": " + e.Message; }
        return Data.Emit(o);
    }

    // errs: [policies with a flag, OR of flags, first policy, its cell id]
    // the workers' totals are held month-major, [month][quantity], the order the month loop writes them; transposed to
    // the output's [quantity][month] once at the end (the same additions in the same order per element)
    static double[] Transpose(double[] mq)
    {
        var qm = new double[M.NQ * M.T];
        for (int t = 0; t < M.T; t++) for (int q = 0; q < M.NQ; q++) qm[q * M.T + t] = mq[t * M.NQ + q];
        return qm;
    }

    static void Policy(Book B, ref State s, long n, double[] tot, double[] o, double[] res, long[] disc, long[] errs)
    {
        long L = M.Init(B, ref s, n % M.P);
        bool wd = res != null;
#if !LEVELS
        if (SplitTimingMonths && !wd)
        {
            long end = L + M.DMAX;
            long first = Math.Min(M.DMAX, end);
            for (long t0 = 0; t0 < first; t0++) CheckedMonth(B, ref s, t0, L, n, tot, o, res, disc);
            for (long t0 = first; t0 < L; t0++)
            {
                M.MonthFast(B, ref s, t0, o, disc, 0, false);
                for (int q = 0; q < M.NQ; q++) R.U(tot, (t0 - M.QDelay(q)) * M.NQ + q) += o[q];
            }
            for (long t0 = Math.Max(first, L); t0 < end; t0++) CheckedMonth(B, ref s, t0, L, n, tot, o, res, disc);
        }
        else
#endif
        for (long t0 = 0; t0 < L + M.DMAX; t0++)
        {
            if (M.Full(ref s, t0))
            {
                // every cell and output in range (M.Full): the unguarded month, totals without the range test
                M.MonthFast(B, ref s, t0, o, disc, n * M.NDISC, wd);
                if (wd) for (int q = 0; q < M.NQ; q++) { long tq = t0 - M.QDelay(q); tot[tq * M.NQ + q] += o[q]; res[(n * M.NQ + q) * M.T + tq] = o[q]; }
                else for (int q = 0; q < M.NQ; q++) R.U(tot, (t0 - M.QDelay(q)) * M.NQ + q) += o[q];
                continue;
            }
            CheckedMonth(B, ref s, t0, L, n, tot, o, res, disc);
        }
        if (s.err != 0)
        {
            if (errs[0] == 0 || n < errs[2]) { errs[2] = n; errs[3] = s.err_cell; }
            errs[0]++; errs[1] |= s.err;
        }
    }

    static void CheckedMonth(Book B, ref State s, long t0, long horizon, long policy,
                             double[] totals, double[] values, double[] series, long[] discrete)
    {
        M.Month(B, ref s, t0, values, discrete, policy * M.NDISC, series != null);
        for (int q = 0; q < M.NQ; q++)
        {
            long month = t0 - M.QDelay(q);
            if (month < 0 || month >= horizon) continue;
            totals[month * M.NQ + q] += values[q];
            if (series != null) series[(policy * M.NQ + q) * M.T + month] = values[q];
        }
    }

    public static long ChunkCpu(long N) => Math.Clamp(Math.Min(N, 8192) / 128 * 128, 1024, 262144);

    static double[] GpuOrder(Book B, long N, int W, double[] res, long[] disc, out long[] errs)
    {
        const int BL = 128; int NQ = M.NQ, T = M.T;
        long C = ChunkCpu(N);
        var tot = new double[NQ * T]; var e = new long[4];
        var lockE = new object();
        for (long n0 = 0; n0 < N; n0 += C)
        {
            int count = (int)Math.Min(C, N - n0), nb = (count + BL - 1) / BL;
            var partials = new double[(long)nb * NQ * T];
            Parallel.For(0, nb, new ParallelOptions { MaxDegreeOfParallelism = W }, () => (new double[BL * NQ * T], new double[NQ], new long[4], new double[32]),
                (b, _, loc) =>
                {
                    var (vals, o, ee, lanes) = loc;
                    var lanesF = new float[32];
                    Array.Clear(vals);
                    var s = new State(); M.Alloc(ref s);
                    var dummy = new double[NQ * T];
                    for (int j = 0; j < BL; j++)
                    {
                        long n = n0 + (long)b * BL + j;
                        if (n >= n0 + count) break;
                        long L = M.Init(B, ref s, n % M.P);
                        for (long t0 = 0; t0 < L + M.DMAX; t0++)
                        {
                            M.Month(B, ref s, t0, o, disc, n * M.NDISC, res != null);
                            for (int q = 0; q < NQ; q++)
                            {
                                long tq = t0 - M.QDelay(q);
                                if (tq >= 0 && tq < L) { vals[((long)j * NQ + q) * T + tq] = o[q]; if (res != null) res[(n * NQ + q) * T + tq] = o[q]; }
                            }
                        }
                        if (s.err != 0) { if (ee[0] == 0 || n < ee[2]) { ee[2] = n; ee[3] = s.err_cell; } ee[0]++; ee[1] |= s.err; }
                    }
                    for (int q = 0; q < NQ; q++)
                        for (int t = 0; t < T; t++)
                        {
                            double acc = 0.0;
                            if (M.RED32)
                            {
                                // the f32 build's block sum in float32 (Gpu.cs): float lanes, float warp-order adds
                                float af = 0.0f;
                                for (int w = 0; w < BL / 32; w++)
                                {
                                    for (int l = 0; l < 32; l++) lanesF[l] = (float)vals[((long)(w * 32 + l) * NQ + q) * T + t];
                                    for (int d = 16; d > 0; d >>= 1) for (int l = 0; l < d; l++) lanesF[l] += lanesF[l + d];
                                    af += lanesF[0];
                                }
                                acc = af;
                            }
                            else
                            for (int w = 0; w < BL / 32; w++)
                            {
                                for (int l = 0; l < 32; l++) lanes[l] = vals[((long)(w * 32 + l) * NQ + q) * T + t];
                                for (int d = 16; d > 0; d >>= 1) for (int l = 0; l < d; l++) lanes[l] += lanes[l + d];
                                acc += lanes[0];
                            }
                            partials[((long)b * NQ + q) * T + t] = acc;
                        }
                    return loc;
                },
                loc => { var ee = loc.Item3; lock (lockE) { if (ee[0] > 0) { if (e[0] == 0 || ee[2] < e[2]) { e[2] = ee[2]; e[3] = ee[3]; } e[0] += ee[0]; e[1] |= ee[1]; } } });
            for (int k = 0; k < NQ * T; k++)
            {
                double acc = 0.0;
                for (int b = 0; b < nb; b++) acc += partials[(long)b * NQ * T + k];
                tot[k] += acc;
            }
        }
        errs = e;
        return tot;
    }

    static double[] One(Book B, long N, double[] res, long[] disc, out long[] errs)
    {
        var s = new State(); M.Alloc(ref s);
        var tot = new double[M.NQ * M.T]; var o = new double[M.NQ]; errs = new long[4];
        for (long n = 0; n < N; n++) Policy(B, ref s, n, tot, o, res, disc, errs);
        return Transpose(tot);
    }

    static double[] Many(Book B, long N, int W, double[] res, long[] disc, out long[] errs)
    {
        long task = Math.Clamp((N + 64L * W - 1) / (64L * W), 1, 4096);
        long next = 0;
        var tots = new double[W][]; var es = new long[W][];
        var th = new Thread[W];
        for (int w = 0; w < W; w++)
        {
            int ww = w;
            th[w] = new Thread(() =>
            {
                var s = new State(); M.Alloc(ref s);
                var tot = new double[M.NQ * M.T]; var o = new double[M.NQ]; var e = new long[4];
                while (true)
                {
                    long a = Interlocked.Add(ref next, task) - task;
                    if (a >= N) break;
                    long b = Math.Min(a + task, N);
                    for (long n = a; n < b; n++) Policy(B, ref s, n, tot, o, res, disc, e);
                }
                tots[ww] = tot; es[ww] = e;
            });
            th[w].Start();
        }
        foreach (var t in th) t.Join();
        var all = new double[M.NQ * M.T]; errs = new long[4];
        for (int w = 0; w < W; w++)
        {
            for (int k = 0; k < all.Length; k++) all[k] += tots[w][k];
            var e = es[w];
            if (e[0] > 0) { if (errs[0] == 0 || e[2] < errs[2]) { errs[2] = e[2]; errs[3] = e[3]; } errs[0] += e[0]; errs[1] |= e[1]; }
        }
        return Transpose(all);
    }
}
