// The GPU form of a schedule with one nested item level (BACKEND-SPEC section 10; DV01), ILGPU, model independent
// but for the report's names (pv_acc, net_cf, mkt_price). The prescribed mapping:
//   PolicyKernel: one thread per policy of a chunk runs the policy level and captures its imports (the quantities at
//                 month m + 1 of each close m);
//   ItemKernel:   one thread per (item, policy), item-major (thread = item * C + policy, C a multiple of 128, so a
//                 block of 128 holds one item for 128 consecutive policies); each runs its item from the captured
//                 imports and writes its liability_pv; base items also reduce net_cf per month (block partials:
//                 warp tree 16..1, warps in order); every block also reduces its liability_pv (device-order totals);
//   ReduceKernel: adds the chunk's block partials, blocks in order, into the per-(close, month) cash flows and the
//                 per-item liability_pv totals; PriceKernel tabulates mkt_price(m + 1, k, m + j + 2) for cs01.
// The checked report is computed on the host from the per-policy liability_pv copied back, in policy index order
// (spec 10); dv01 from the device-order totals is reported beside it (dv01_device.bin).
#if LEVELS
using System.Diagnostics;
using ILGPU;
using ILGPU.Runtime;
using ILGPU.Runtime.Cuda;
namespace Backend;

public static class LKern
{
    public const int BLOCK = 128, WARPS = BLOCK / 32;
    const int NCI = LV.NC * LV.NIMP;

    public static void PolicyKernel(Index1D i, Book B, long n0, int count, ArrayView<double> caps, ArrayView<long> errinfo)
    {
        int ii = i;
        if (ii >= count) return;
        long n = n0 + ii;
        State s = default;
        M.Alloc(ref s);
        var o = LocalMemory.Allocate1D<OT>(M.NQ);
        long L = M.Init(B, ref s, n);
        for (int c = 0; c < NCI; c++) caps[(long)ii * NCI + c] = 0.0;
        for (long t0 = 0; t0 < L + M.DMAX; t0++)
        {
            M.Month(B, ref s, t0, o, errinfo, 0, false);
            for (int ci = 0; ci < LV.NC; ci++)
                if (LV.CloseAt(ci) + 1 == t0)
                    for (int k = 0; k < LV.NIMP; k++) caps[(long)ii * NCI + ci * LV.NIMP + k] = o[LV.ImportQAt(k)];
        }
        if (s.err != 0) { Atomic.Add(ref errinfo[0], 1L); Atomic.Or(ref errinfo[1], (long)s.err); Atomic.Min(ref errinfo[2], n * 4096 + s.err_cell); }
    }

    public static void ItemKernel(Book B, long n0, int C, int count, ArrayView<double> caps, ArrayView<double> lpv,
                                  ArrayView<double> cfPart, ArrayView<double> lpvPart, ArrayView<long> errinfo)
    {
        int tid = Group.IdxX, lane = Warp.LaneIdx, warp = Warp.WarpIdx;
        long g = (long)Grid.IdxX * BLOCK + tid;
        int item = (int)(g / C), p = (int)(g % C);
        int ci = item / LV.NK, kk = item % LV.NK;
        long n = n0 + p;
        bool live = p < count;
        var sh = SharedMemory.Allocate1D<double>(WARPS);
        var shF = SharedMemory.Allocate1D<float>(WARPS);     // V.RED32: the f32 build's block sums (Gpu.cs)
        var shL = SharedMemory.Allocate1D<long>(WARPS);
        var ov = LocalMemory.Allocate1D<OT>(V.NQ);     // float32 in the f32 build (V.RED32)
        VState v = default;
        V.Alloc(ref v);
        long L = 0, T0 = 0;
        OT pv = (OT)0;
        if (live)
        {
            LV.SetItemAt(ref v, item);
            for (int k = 0; k < LV.NIMP; k++) LV.SetImport(ref v, k, caps[(long)p * NCI + ci * LV.NIMP + k]);
            L = V.Init(B, ref v, n); T0 = v.T0;
        }
        long Lw = L;
        for (int d = 16; d > 0; d >>= 1) { long x = Warp.ShuffleDown(Lw, d); Lw = x > Lw ? x : Lw; }
        if (lane == 0) shL[warp] = Lw;
        long pbase = (long)Grid.IdxX * V.T;
        for (int k = tid; k < V.T; k += BLOCK) cfPart[pbase + k] = 0.0;
        Group.Barrier();
        long Lmax = 0;
        for (int w = 0; w < WARPS; ++w) Lmax = shL[w] > Lmax ? shL[w] : Lmax;
        if (kk == 0)
        {
            // base item: the month loop in step across the block, net_cf reduced per month
            for (long t0 = LV.CloseAt(ci) + 1; t0 < Lmax + V.DMAX; ++t0)
            {
                OT c = (OT)0;
                if (live && t0 >= T0 && t0 < L + V.DMAX)
                {
                    V.Month(B, ref v, t0, ov, errinfo, 0, false);
                    if (t0 == L - 1) pv = ov[LV.Q_PV];
                    if (t0 < L) c = ov[LV.Q_CF];
                }
                if (V.RED32)
                {
                    float f = (float)c;
                    for (int d = 16; d > 0; d >>= 1) f += Warp.ShuffleDown(f, d);
                    if (lane == 0) shF[warp] = f;
                }
                else
                {
                    double cd = c;
                    for (int d = 16; d > 0; d >>= 1) cd += Warp.ShuffleDown(cd, d);
                    if (lane == 0) sh[warp] = cd;
                }
                Group.Barrier();
                if (tid == 0 && t0 >= 0 && t0 < V.T)
                {
                    if (V.RED32) { float af = 0.0f; for (int w = 0; w < WARPS; ++w) af += shF[w]; cfPart[pbase + t0] = af; }
                    else { double acc = 0.0; for (int w = 0; w < WARPS; ++w) acc += sh[w]; cfPart[pbase + t0] = acc; }
                }
                Group.Barrier();
            }
        }
        else if (live)
        {
            for (long t0 = T0; t0 < L + V.DMAX; ++t0)
            {
                V.Month(B, ref v, t0, ov, errinfo, 0, false);
                if (t0 == L - 1) pv = ov[LV.Q_PV];
            }
        }
        double lp = live ? -(L - 1 >= T0 ? pv : 0.0) : 0.0;
        if (live) lpv[(n * LV.NC + ci) * LV.NK + kk] = lp;
        if (V.RED32)
        {
            float y = (float)lp;
            for (int d = 16; d > 0; d >>= 1) y += Warp.ShuffleDown(y, d);
            if (lane == 0) shF[warp] = y;
            Group.Barrier();
            if (tid == 0) { float af = 0.0f; for (int w = 0; w < WARPS; ++w) af += shF[w]; lpvPart[Grid.IdxX] = af; }
        }
        else
        {
            double y = lp;
            for (int d = 16; d > 0; d >>= 1) y += Warp.ShuffleDown(y, d);
            if (lane == 0) sh[warp] = y;
            Group.Barrier();
            if (tid == 0) { double acc = 0.0; for (int w = 0; w < WARPS; ++w) acc += sh[w]; lpvPart[Grid.IdxX] = acc; }
        }
        if (live)
        {
            Atomic.Max(ref errinfo[3], L);
            if (v.err != 0) { Atomic.Add(ref errinfo[0], 1L); Atomic.Or(ref errinfo[1], (long)v.err); Atomic.Min(ref errinfo[2], n * 4096 + v.err_cell); }
        }
    }

    // k < NC*T: cash flow (close, month) over the base item's blocks; then NITEMS liability_pv totals per item
    public static void ReduceKernel(Index1D k, ArrayView<double> cfPart, ArrayView<double> lpvPart, int bpi, ArrayView<double> cfTot, ArrayView<double> lpvTot)
    {
        int kq = k;
        if (kq < LV.NC * V.T)
        {
            int ci = kq / V.T, t = kq % V.T, item = ci * LV.NK;
            double acc = 0.0;
            for (int b = 0; b < bpi; ++b) acc += cfPart[((long)item * bpi + b) * V.T + t];
            cfTot[kq] += acc;
        }
        else if (kq < LV.NC * V.T + LV.NITEMS)
        {
            int item = kq - LV.NC * V.T;
            double acc = 0.0;
            for (int b = 0; b < bpi; ++b) acc += lpvPart[(long)item * bpi + b];
            lpvTot[item] += acc;
        }
    }

    // price[(ci * NK + kk) * T + j] = mkt_price(m + 1, curve kk, m + j + 2)
    public static void PriceKernel(Index1D k, Book B, ArrayView<double> price)
    {
        int kq = k;
        if (kq >= LV.NC * LV.NK * V.T) return;
        int j = kq % V.T, kk = (kq / V.T) % LV.NK, ci = kq / (V.T * LV.NK);
        VState v = default;
        long m = LV.CloseAt(ci);
        price[kq] = LV.Price(B, ref v, m + 1, LV.CurveAt(kk), m + j + 2);
    }
}

public static class LevelsGpu
{
    public static void Run(Accelerator acc, string dir, string book, string outDir, Dictionary<string, object> o, bool cpuAcc,
                           Func<Accelerator, long, MemoryBuffer1D<double, Stride1D.Dense>> allocD, Func<Accelerator, long, MemoryBuffer1D<long, Stride1D.Dense>> allocL,
                           Func<Accelerator, Array, object> up)
    {
        o["device"] = acc.Name; o["accelerator_type"] = acc.AcceleratorType.ToString();
        long P = M.P, N = book == "shipped" ? P : book == "twins1050" ? 1050 : long.Parse(book);
        long mod = book == "twins1050" ? 7 : P;
        int NC = LV.NC, NK = LV.NK, NI = LV.NITEMS, VT = V.T;
        var sw = Stopwatch.StartNew();
        var kpol = acc.LoadAutoGroupedStreamKernel<Index1D, Book, long, int, ArrayView<double>, ArrayView<long>>(LKern.PolicyKernel);
        var kitem = acc.LoadStreamKernel<Book, long, int, int, ArrayView<double>, ArrayView<double>, ArrayView<double>, ArrayView<double>, ArrayView<long>>(LKern.ItemKernel);
        var kred = acc.LoadAutoGroupedStreamKernel<Index1D, ArrayView<double>, ArrayView<double>, int, ArrayView<double>, ArrayView<double>>(LKern.ReduceKernel);
        var kprice = acc.LoadAutoGroupedStreamKernel<Index1D, Book, ArrayView<double>>(LKern.PriceKernel);
        o["compile_s"] = sw.Elapsed.TotalSeconds;     // R4: translation, JIT and module load of the four kernels; no launch
        var d = Data.Load(dir, N, mod);
        sw.Restart();
        object box = new Book { NR = N };
        foreach (var kv in d) typeof(Book).GetField("f_" + kv.Key)!.SetValue(box, up(acc, kv.Value));
        acc.Synchronize();
        o["h2d_s"] = sw.Elapsed.TotalSeconds;
        var B = (Book)box;
        long chunkMax = 65536;    // R5: C in [128, 65,536]; item threads = 39 per policy (2.6 M at the largest chunk)
        var caps = allocD(acc, chunkMax * NC * LV.NIMP);
        var lpv = allocD(acc, N * NI);
        var cfPart = allocD(acc, NI * (chunkMax / LKern.BLOCK) * VT);
        var lpvPart = allocD(acc, NI * (chunkMax / LKern.BLOCK));
        var cfTot = allocD(acc, NC * VT); var lpvTot = allocD(acc, NI);
        var price = allocD(acc, NC * NK * VT);
        var errinfo = allocL(acc, 4);
        void Launch(long n0, int count, int C)
        {
            kpol(count, B, n0, count, caps.View, errinfo.View);
            int bpi = C / LKern.BLOCK;
            kitem(new KernelConfig(NI * bpi, LKern.BLOCK), B, n0, C, count, caps.View, lpv.View, cfPart.View, lpvPart.View, errinfo.View);
            kred(NC * VT + NI, cfPart.View, lpvPart.View, bpi, cfTot.View, lpvTot.View);
        }
        sw.Restart();
        Launch(0, (int)Math.Min(LKern.BLOCK, N), LKern.BLOCK);
        kprice(NC * NK * VT, B, price.View);
        acc.Synchronize();
        o["first_launch_s"] = sw.Elapsed.TotalSeconds;     // one block: launcher set-up, outside compile_s and the timed passes
        // R5: a first chunk of 1,024 policies timed and scaled to about 0.25 s per launch, a multiple of 128 in
        // [128, 65,536]. On ILGPU's CPU accelerator (a stand-in, minutes per chunk) C = 1,024 without the timing.
        long C;
        if (cpuAcc) C = 1024;
        else
        {
            const int c0 = 1024;
            sw.Restart(); Launch(0, (int)Math.Min(c0, N), c0); acc.Synchronize();
            C = (long)(c0 * 0.25 / Math.Max(sw.Elapsed.TotalSeconds, 1e-6));
        }
        C = Math.Clamp(C / LKern.BLOCK * LKern.BLOCK, LKern.BLOCK, chunkMax);
        C = Math.Min(C, (N + LKern.BLOCK - 1) / LKern.BLOCK * LKern.BLOCK);     // no chunk beyond the book
        double RunBook()
        {
            cfTot.MemSetToZero(); lpvTot.MemSetToZero(); errinfo.MemSetToZero();
            errinfo.View.SubView(2, 1).CopyFromCPU(new long[] { long.MaxValue });
            acc.Synchronize();
            var t = Stopwatch.StartNew();
            for (long n0 = 0; n0 < N; n0 += C) Launch(n0, (int)Math.Min(C, N - n0), (int)C);
            kprice(NC * NK * VT, B, price.View);
            acc.Synchronize();
            return t.Elapsed.TotalSeconds;
        }
        o["warmup_s"] = RunBook();
        var runs = new List<double>();
        for (int r = 0; r < Data.Reps(); r++) runs.Add(RunBook());
        sw.Restart();
        var lp = lpv.GetAsArray1D(); var cf = cfTot.GetAsArray1D(); var lt = lpvTot.GetAsArray1D(); var pr = price.GetAsArray1D();
        var ei = errinfo.GetAsArray1D();
        o["d2h_s"] = sw.Elapsed.TotalSeconds;
        o["transfer_s"] = (double)o["h2d_s"] + (double)o["d2h_s"];
        sw.Restart();
        long bpe = ei[3];
        // the checked report: per-policy liability_pv in policy index order (spec 10), cs01 from the reduced cash flows
        int NKe = NK - 1;
        var dv01 = new double[NC * NKe]; var cs01 = new double[NC * NKe]; var dvDev = new double[NC * NKe];
        for (int ci = 0; ci < NC; ci++)
        {
            long m = LV.CloseAt(ci);
            double bas = 0.0;
            for (long n = 0; n < N; n++) bas += lp[(n * NC + ci) * NK];
            for (int kk = 1; kk < NK; kk++)
            {
                double sm = 0.0;
                for (long n = 0; n < N; n++) sm += lp[(n * NC + ci) * NK + kk];
                dv01[ci * NKe + kk - 1] = bas - sm;
                dvDev[ci * NKe + kk - 1] = lt[ci * NK] - lt[ci * NK + kk];
                double c = 0.0;
                for (long j = 0; j < Math.Max(0, bpe - m - 1); j++) c += cf[ci * VT + m + 1 + j] * (pr[(ci * NK + kk) * VT + j] - pr[(long)ci * NK * VT + j]);
                cs01[ci * NKe + kk - 1] = c;     // one route (spec 10)
            }
        }
        o["report_s"] = sw.Elapsed.TotalSeconds;     // the host report (dv01, cs01, device-order dv01)
        Directory.CreateDirectory(outDir);
        string path = Path.Combine(outDir, "liability_pv.bin");
        Data.WriteF64(path, lp); Data.WriteF64(Path.Combine(outDir, "dv01.bin"), dv01); Data.WriteF64(Path.Combine(outDir, "cs01.bin"), cs01);
        Data.WriteF64(Path.Combine(outDir, "dv01_device.bin"), dvDev);
        double best = runs.Count > 0 ? runs.Min() : (double)o["warmup_s"];
        o["book"] = book; o["policies"] = N; o["items_per_policy"] = NI; o["runs_s"] = runs; o["best_s"] = best; o["policies_per_s"] = N / best;
        o["chunk"] = C; o["launches"] = 3 * ((N + C - 1) / C) + 1;     // policy, item, reduce per chunk; price once o["book_projection_end"] = bpe;
        double maxRel = 0; for (int k = 0; k < dv01.Length; k++) maxRel = Math.Max(maxRel, Math.Abs(dvDev[k] - dv01[k]) / Math.Max(Math.Abs(dv01[k]), 1e-300));
        o["dv01_device_order_max_rel_diff"] = maxRel;
        o["errors"] = new Dictionary<string, object> { ["policies"] = ei[0], ["flags"] = ei[1],
            ["first_policy"] = ei[0] > 0 ? ei[2] / 4096 : null, ["first_cell_id"] = ei[0] > 0 ? ei[2] % 4096 : null };
        o["out"] = path;
    }
}
#endif
