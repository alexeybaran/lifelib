// The GPU form (BACKEND-TASK section 3), native .NET route: ILGPU kernels in C#, model independent. The generated
// model (Model.g.cs, form gpu) is inlined into MainKernel by ILGPU. One thread per policy, the month loop inside;
// blocks of 128 threads step through the months together; per month and quantity a block sum (warp shuffle-down
// tree 16,8,4,2,1, then the 4 warps in order) into float64 partials[block][q][t]; ReduceKernel adds a chunk's
// partials into totals in block order, in float64. The block sum is float64 in the f64 build; in the f32 build
// (M.RED32, BACKEND-TASK 5a) the per-thread value, the tree and the warp-order adds are float32 and the block's sum
// is widened to float64 once, by the thread that writes the partial (PILOT_RED64=1 at generation: float64). Book materialised on the device (row n = shipped row n mod P).
// `gpu-run` runs on the CUDA device (PILOT_GPU_DEVICE=cpu: ILGPU's CPU accelerator); `gpu-check-cpu` runs the same
// kernels on ILGPU's CPU accelerator (warp size 32, groups of 128) and translates them to PTX for sm_86.
using System.Diagnostics;
using ILGPU;
using ILGPU.Algorithms;
using ILGPU.Runtime;
using ILGPU.Runtime.CPU;
using ILGPU.Runtime.Cuda;
namespace Backend;

public static class Kern
{
    public const int BLOCK = 128, WARPS = BLOCK / 32;

    // one thread per policy; the policy is perm[n0 + i] (the book sorted by projection horizon, so a warp's lanes end
    // together; PILOT_GPU_SORT=0: book order); per-policy outputs and errors are written at that policy's own index
    public static void MainKernel(Book B, long n0, int count, ArrayView<double> partials, ArrayView<double> perpol,
                                  int perpolOn, ArrayView<long> disc, ArrayView<long> errinfo, ArrayView<long> perm)
    {
        int tid = Group.IdxX, lane = Warp.LaneIdx, warp = Warp.WarpIdx;
        int i = Grid.IdxX * BLOCK + tid;
        long n = i < count ? perm[n0 + i] : n0 + i;
        var sh = SharedMemory.Allocate1D<double>(M.RED32 ? 1 : M.NQ * WARPS);
        var shF = SharedMemory.Allocate1D<float>(M.RED32 ? M.NQ * WARPS : 1);
        var shL = SharedMemory.Allocate1D<long>(WARPS);
        var o = LocalMemory.Allocate1D<OT>(M.NQ);     // float32 in the f32 build (M.RED32), else float64
        State s = default;
        M.Alloc(ref s);
        long L = 0;
        if (i < count) L = M.Init(B, ref s, n);
        long Lw = L;
        for (int d = 16; d > 0; d >>= 1) { long x = Warp.ShuffleDown(Lw, d); Lw = x > Lw ? x : Lw; }
        if (lane == 0) shL[warp] = Lw;
        long pbase = (long)Grid.IdxX * M.NQ * M.T;
        for (int k = tid; k < M.NQ * M.T; k += BLOCK) partials[pbase + k] = 0.0;
        Group.Barrier();
        long Lmax = 0;
        for (int w = 0; w < WARPS; ++w) Lmax = shL[w] > Lmax ? shL[w] : Lmax;
        bool wd = perpolOn != 0;
        for (long t0 = 0; t0 < Lmax + M.DMAX; ++t0)
        {
            bool live = i < count && t0 < L + M.DMAX;
            if (live) M.Month(B, ref s, t0, o, disc, (n - n0 + n0) * M.NDISC, wd);
            for (int q = 0; q < M.NQ; ++q)
            {
                long tq = t0 - M.QDelay(q);
                OT v = (live && tq >= 0 && tq < L) ? o[q] : (OT)0;
                if (wd && i < count && tq >= 0 && tq < L) perpol[(n * M.NQ + q) * M.T + tq] = v;
                if (M.RED32)
                {
                    float f = (float)v;     // OT is float32 here: no conversion
                    for (int d = 16; d > 0; d >>= 1) f += Warp.ShuffleDown(f, d);
                    if (lane == 0) shF[q * WARPS + warp] = f;
                }
                else
                {
                    double vd = v;
                    for (int d = 16; d > 0; d >>= 1) vd += Warp.ShuffleDown(vd, d);
                    if (lane == 0) sh[q * WARPS + warp] = vd;
                }
            }
            Group.Barrier();
            for (int q = tid; q < M.NQ; q += BLOCK)
            {
                long tq = t0 - M.QDelay(q);
                if (tq >= 0 && tq < M.T)
                {
                    if (M.RED32)
                    {
                        float af = 0.0f;
                        for (int w = 0; w < WARPS; ++w) af += shF[q * WARPS + w];
                        partials[pbase + (long)q * M.T + tq] = af;
                    }
                    else
                    {
                        double acc = 0.0;
                        for (int w = 0; w < WARPS; ++w) acc += sh[q * WARPS + w];
                        partials[pbase + (long)q * M.T + tq] = acc;
                    }
                }
            }
            Group.Barrier();
        }
        if (i < count && s.err != 0)
        {
            Atomic.Add(ref errinfo[0], 1L);
            Atomic.Or(ref errinfo[1], (long)s.err);
            Atomic.Min(ref errinfo[2], n * 4096 + s.err_cell);     // the lowest policy, then its cell id
        }
    }

    // each policy's projection horizon (M.Init), for the sort; run once, outside the timed passes
    public static void HorizonKernel(Index1D k, Book B, ArrayView<long> hz)
    {
        State s = default;
        M.Alloc(ref s);
        hz[k] = M.Init(B, ref s, k);
    }

    public static void ReduceKernel(Index1D k, ArrayView<double> partials, int nblocks, ArrayView<double> totals)
    {
        if (k >= M.NQ * M.T) return;
        double acc = 0.0;
        for (int b = 0; b < nblocks; ++b) acc += partials[(long)b * M.NQ * M.T + k];
        totals[k] += acc;
    }
}

public static class GpuMain
{
    static long devBytes, peakBytes;
    static readonly List<MemoryBuffer> bufs = new();
    static MemoryBuffer1D<T, Stride1D.Dense> Alloc<T>(Accelerator acc, long n) where T : unmanaged
    {
        var b = acc.Allocate1D<T>(Math.Max(1, n)); bufs.Add(b);
        devBytes += b.LengthInBytes; peakBytes = Math.Max(peakBytes, devBytes); return b;
    }
    static void Free(MemoryBuffer b) { devBytes -= b.LengthInBytes; b.Dispose(); bufs.Remove(b); }

    static string Here = ".";
    // ilgpu-libdevice (default): Math.Pow/Exp/Log through NVIDIA libdevice (libNVVM); ilgpu-software: ILGPU.Algorithms'
    // software routines (XMath), kept to compare on the laptop
    static string Route => Environment.GetEnvironmentVariable("PILOT_GPU_ROUTE") is string r && r.Length > 0 ? r : "ilgpu-libdevice";

    /// libNVVM and libdevice for the ilgpu-libdevice route: PILOT_LIBNVVM / PILOT_LIBDEVICE, else NVIDIA's nvidia-nvvm
    /// 13.5.79 wheel unpacked by setup.sh into .toolchain/nvvm, else a CUDA Toolkit at CUDA_HOME or /usr/local/cuda.
    static (string nvvm, string dev)? LibDev()
    {
        string n = Environment.GetEnvironmentVariable("PILOT_LIBNVVM"), d = Environment.GetEnvironmentVariable("PILOT_LIBDEVICE");
        if (File.Exists(n) && File.Exists(d)) return (n, d);
        string w = Path.Combine(Here, ".toolchain", "nvvm", "nvidia", "cu13");
        n = Path.Combine(w, "lib", "libnvvm.so.4"); d = Path.Combine(w, "nvvm", "libdevice", "libdevice.10.bc");
        if (File.Exists(n) && File.Exists(d)) return (n, d);
        string r = Environment.GetEnvironmentVariable("CUDA_HOME") ?? "/usr/local/cuda";
        n = Path.Combine(r, "nvvm", "lib64", "libnvvm.so"); d = Path.Combine(r, "nvvm", "libdevice", "libdevice.10.bc");
        if (File.Exists(n) && File.Exists(d)) return (n, d);
        return null;
    }

    static Context MakeContext(bool cuda)
    {
        if (Route == "ilgpu-libdevice")
        {
            var ld = LibDev() ?? throw new InvalidOperationException("ilgpu-libdevice: libnvvm.so.4 / libdevice.10.bc not found: run setup.sh (it unpacks NVIDIA's nvidia-nvvm wheel), or PILOT_GPU_ROUTE=ilgpu-software to use ILGPU's software maths");
            return Context.Create(b => (cuda ? b.Cuda() : b).LibDevice(ld.nvvm, ld.dev).Math(MathMode.Default).Optimize(OptimizationLevel.O2).EnableAlgorithms());
        }
        return Context.Create(b => (cuda ? b.Cuda() : b).Math(MathMode.Default).Optimize(OptimizationLevel.O2).EnableAlgorithms());
    }

    static ILGPU.Backends.PTX.PTXBackend MakePtxBackend(Context ctx, CudaArchitecture arch, CudaInstructionSet isa)
    {
        NvvmAPI nv = null;
        if (Route == "ilgpu-libdevice") { var ld = LibDev().Value; nv = NvvmAPI.Create(ld.nvvm, ld.dev); }
        return new ILGPU.Backends.PTX.PTXBackend(ctx, arch, isa, nv);
    }

    public static int Main(string[] a)
    {
        if (a.Length > 5) Here = a[5];
        // gpu-run|gpu-check-cpu INPUTS BOOK OUT MODEL HERE
        string cmd = a[0], dir = a[1], book = a[2], outDir = a[3];
        var o = Data.Head(cmd, a[4]);
        o["route"] = Route;
        o["toolchain"] = $"ILGPU {typeof(Context).Assembly.GetName().Version} + ILGPU.Algorithms; pow: " +
                         (Route == "ilgpu-libdevice" ? $"libdevice __nv_pow/__nv_powf via libNVVM ({LibDev()?.nvvm})" : "ILGPU.Algorithms XMath.Pow (software)") + "; " +
                         $".NET {Environment.Version}; MathMode.Default, OptimizationLevel.O2";
        try
        {
            if (cmd == "gpu-check-cpu") return CheckCpu(dir, outDir, o);
            bool cpu = Environment.GetEnvironmentVariable("PILOT_GPU_DEVICE") == "cpu";
            using var ctx = cpu ? Context.Create(b => b.CPU(new CPUDevice(32, Kern.WARPS, Math.Max(1, Environment.ProcessorCount))).Math(MathMode.Default).EnableAlgorithms())
                                : MakeContext(true);
            using Accelerator acc = cpu ? ctx.GetCPUDevice(0).CreateAccelerator(ctx) : ctx.GetCudaDevice(0).CreateAccelerator(ctx);
            Run(acc, dir, book, outDir, o, cpu);
        }
        catch (Exception e) { o["ok"] = false; o["error"] = Err(e); }
        return Data.Emit(o);
    }

    static void Run(Accelerator acc, string dir, string book, string outDir, Dictionary<string, object> o, bool cpuAcc)
    {
#if LEVELS
        LevelsGpu.Run(acc, dir, book, outDir, o, cpuAcc, (a, n) => Alloc<double>(a, n), (a, n) => Alloc<long>(a, n),
                      (a, x) => x switch { double[] y => (object)Up(a, y), float[] y => Up(a, y), long[] y => Up(a, y), _ => throw new InvalidOperationException() });
        o["peak_device_mb"] = peakBytes / 1048576.0;
        return;
#endif
        o["device"] = acc.Name; o["accelerator_type"] = acc.AcceleratorType.ToString();
        long N = Data.BookSize(book);
        bool shipped = book == "shipped";
        // compile_s (R4): ILGPU's translation to PTX (and libNVVM for libdevice), the driver's JIT and module load, all
        // done by the Load*Kernel calls; no launch
        var sw = Stopwatch.StartNew();
        var kmain = LoadMain(acc, o);
        var kred = acc.LoadAutoGroupedStreamKernel<Index1D, ArrayView<double>, int, ArrayView<double>>(Kern.ReduceKernel);
        var khz = acc.LoadAutoGroupedStreamKernel<Index1D, Book, ArrayView<long>>(Kern.HorizonKernel);
        o["compile_s"] = sw.Elapsed.TotalSeconds;
        // host data, materialised book
        var d = Data.Load(dir, N);
        sw.Restart();
        object box = new Book { NR = N };
        foreach (var kv in d)
        {
            var f = typeof(Book).GetField("f_" + kv.Key)!;
            f.SetValue(box, kv.Value switch
            {
                double[] x => (object)Up(acc, x), float[] x => Up(acc, x), long[] x => Up(acc, x),
                _ => throw new InvalidOperationException(kv.Key)
            });
        }
        acc.Synchronize();
        o["h2d_s"] = sw.Elapsed.TotalSeconds;
        var B = (Book)box;
        var totals = Alloc<double>(acc, (long)M.NQ * M.T);
        var perpol = Alloc<double>(acc, shipped ? N * M.NQ * M.T : 1);
        var disc = Alloc<long>(acc, shipped ? N * Math.Max(1, M.NDISC) * M.T : 1);
        var errinfo = Alloc<long>(acc, 3);
        // the book order on the device: sorted by projection horizon (longest first, then index), outside the timer
        sw.Restart();
        var perm = Alloc<long>(acc, N);
        long[] order;
        if (Environment.GetEnvironmentVariable("PILOT_GPU_SORT") == "0") { order = new long[N]; for (long k = 0; k < N; k++) order[k] = k; o["book_order"] = "book order"; }
        else
        {
            var hzb = Alloc<long>(acc, N);
            khz((int)N, B, hzb.View); acc.Synchronize();
            var hz = hzb.GetAsArray1D();
            order = new long[N]; for (long k = 0; k < N; k++) order[k] = k;
            Array.Sort(order, (x, y) => hz[x] != hz[y] ? hz[y].CompareTo(hz[x]) : x.CompareTo(y));
            o["book_order"] = "sorted by projection horizon";
        }
        perm.CopyFromCPU(order); acc.Synchronize();
        o["sort_s"] = sw.Elapsed.TotalSeconds;
        // a first launch of one block (launcher set-up), outside compile_s and the timed passes
        long chunkMax = 262144;
        var partials = Alloc<double>(acc, chunkMax / Kern.BLOCK * M.NQ * M.T);
        sw.Restart();
        Launch(acc, kmain, kred, B, 0, (int)Math.Min(Kern.BLOCK, N), partials, totals, perpol, shipped, disc, errinfo, perm);
        acc.Synchronize();
        o["first_launch_s"] = sw.Elapsed.TotalSeconds;
        // chunk size: a first chunk of 8,192 timed, scaled to about 0.25 s per launch, clamped to [1024, 262144]
        long C;
        if (cpuAcc) C = Math.Clamp(Math.Min(N, 8192) / Kern.BLOCK * Kern.BLOCK, 1024, chunkMax);   // as LoopMain.ChunkCpu
        else
        {
            int c0 = (int)Math.Min(8192, N);
            sw.Restart();
            Launch(acc, kmain, kred, B, 0, c0, partials, totals, perpol, false, disc, errinfo, perm);
            acc.Synchronize();
            double tc = sw.Elapsed.TotalSeconds;
            C = (long)(c0 * 0.25 / Math.Max(tc, 1e-6));
        }
        C = Math.Clamp(C / Kern.BLOCK * Kern.BLOCK, 1024, chunkMax);
        long launches = 2 * ((N + C - 1) / C);     // kernel launches in one timed pass: main + reduce per chunk
        double RunBook()
        {
            totals.MemSetToZero(); errinfo.MemSetToZero();
            if (shipped) { perpol.MemSetToZero(); disc.MemSetToZero(); }     // zero outside each policy's months
            errinfo.View.SubView(2, 1).CopyFromCPU(new long[] { long.MaxValue });
            acc.Synchronize();
            var t = Stopwatch.StartNew();
            for (long n0 = 0; n0 < N; n0 += C)
                Launch(acc, kmain, kred, B, n0, (int)Math.Min(C, N - n0), partials, totals, perpol, shipped, disc, errinfo, perm);
            acc.Synchronize();
            return t.Elapsed.TotalSeconds;
        }
        o["warmup_s"] = RunBook();
        var runs = new List<double>();
        for (int r = 0; r < Data.Reps(); r++) runs.Add(RunBook());
        sw.Restart();
        var tot = totals.GetAsArray1D();
        double[] res = shipped ? perpol.GetAsArray1D() : null;
        long[] dsc = shipped ? disc.GetAsArray1D() : null;
        o["d2h_s"] = sw.Elapsed.TotalSeconds;
        o["transfer_s"] = (double)o["h2d_s"] + (double)o["d2h_s"];
        var ei = errinfo.GetAsArray1D();
        Directory.CreateDirectory(outDir);
        string path = Path.Combine(outDir, Data.OutName(book, N));
        if (shipped) { Data.WriteF64(path, res); Data.WriteI64(Path.Combine(outDir, "discrete_shipped.bin"), M.NDISC > 0 ? dsc : new long[0]); }
        else Data.WriteF64(path, tot);
        double best = runs.Count > 0 ? runs.Min() : (double)o["warmup_s"];
        o["book"] = book; o["policies"] = N; o["runs_s"] = runs; o["best_s"] = best; o["policies_per_s"] = N / best;
        o["chunk"] = C; o["launches"] = launches; o["peak_device_mb"] = peakBytes / 1048576.0;
        o["errors"] = new Dictionary<string, object> { ["policies"] = ei[0], ["flags"] = ei[1],
            ["first_policy"] = ei[0] > 0 ? ei[2] / 4096 : null, ["first_cell_id"] = ei[0] > 0 ? ei[2] % 4096 : null };
        o["out"] = path;
        o["device_bytes_per_policy"] = DeviceBytesPerPolicy();
    }

    static string Err(Exception e)
    {
        var parts = new List<string>();
        for (var x = e; x != null; x = x.InnerException) parts.Add(x.GetType().Name + ": " + x.Message);
        return string.Join(" <- ", parts);
    }

    // The main kernel through ILGPU's own load; FMA contraction is left to ptxas (the driver's default), as the
    // owner's native-maths rule allows.
    static Action<KernelConfig, Book, long, int, ArrayView<double>, ArrayView<double>, int, ArrayView<long>, ArrayView<long>, ArrayView<long>> LoadMain(Accelerator acc, Dictionary<string, object> o)
    {
        o["fma_contraction"] = acc is CudaAccelerator ? "left to ptxas (driver default: a multiply and an add may be fused)"
                                                      : "none (CPU accelerator: .NET arithmetic)";
        return acc.LoadStreamKernel<Book, long, int, ArrayView<double>, ArrayView<double>, int, ArrayView<long>, ArrayView<long>, ArrayView<long>>(Kern.MainKernel);
    }

    static ArrayView<T> Up<T>(Accelerator acc, T[] x) where T : unmanaged
    {
        var b = Alloc<T>(acc, x.Length); b.CopyFromCPU(x); return b.View;
    }

    static long DeviceBytesPerPolicy()
    {
        long b = 0;
        foreach (var f in M.FIELDS) if (f.perPolicy) { long n = 1; for (int k = 1; k < f.shape.Length; k++) n *= f.shape[k]; b += n * (f.isInt || f.dbl ? 8 : 4); }
        return b;
    }

    static void Launch(Accelerator acc,
        Action<KernelConfig, Book, long, int, ArrayView<double>, ArrayView<double>, int, ArrayView<long>, ArrayView<long>, ArrayView<long>> kmain,
        Action<Index1D, ArrayView<double>, int, ArrayView<double>> kred, Book B, long n0, int count,
        MemoryBuffer1D<double, Stride1D.Dense> partials, MemoryBuffer1D<double, Stride1D.Dense> totals,
        MemoryBuffer1D<double, Stride1D.Dense> perpol, bool shipped, MemoryBuffer1D<long, Stride1D.Dense> disc,
        MemoryBuffer1D<long, Stride1D.Dense> errinfo, MemoryBuffer1D<long, Stride1D.Dense> perm)
    {
        int nb = (count + Kern.BLOCK - 1) / Kern.BLOCK;
        kmain(new KernelConfig(nb, Kern.BLOCK), B, n0, count, partials.View, perpol.View, shipped ? 1 : 0, disc.View, errinfo.View, perm.View);
        kred(M.NQ * M.T, partials.View, nb, totals.View);
    }

    // everything verifiable without a GPU: the kernels translated to PTX (sm_86) by ILGPU's CUDA back end, and the
    // same kernels run on ILGPU's CPU accelerator for the shipped and timing books (outputs in OUT/shipped-like files)
    static int CheckCpu(string dir, string outDir, Dictionary<string, object> o)
    {
        var checks = new List<Dictionary<string, object>>();
        o["checks"] = checks;
        var ptxF64 = new Dictionary<string, object>();     // float64 instructions per kernel and function (PtxCount.cs)
        try
        {
            Directory.CreateDirectory(Path.Combine(outDir, "ptx"));
            o["ptx_f64"] = ptxF64;
            o["ptx_switches"] = new Dictionary<string, object> { ["reduction_f32"] = M.RED32, ["round_binary64"] = M.ROUND64 };
            using var ctx = MakeContext(false);
            using var be = MakePtxBackend(ctx, CudaArchitecture.SM_86, CudaInstructionSet.ISA_80);
#if LEVELS
            var kernels = new[] { ("PolicyKernel", false), ("ItemKernel", true), ("ReduceKernel", false), ("PriceKernel", false) };
            var ktype = typeof(LKern);
#else
            var kernels = new[] { ("MainKernel", true), ("ReduceKernel", false), ("HorizonKernel", false) };
            var ktype = typeof(Kern);
#endif
            foreach (var (name, expl) in kernels)
            {
                var mi = ktype.GetMethod(name)!;
                var ep = expl ? ILGPU.Backends.EntryPoints.EntryPointDescription.FromExplicitlyGroupedKernel(mi)
                              : ILGPU.Backends.EntryPoints.EntryPointDescription.FromImplicitlyGroupedKernel(mi);
                var sw = Stopwatch.StartNew();
                var ck = (ILGPU.Backends.PTX.PTXCompiledKernel)be.Compile(ep, KernelSpecialization.Empty);
                string p = Path.Combine(outDir, "ptx", name + ".ptx");
                File.WriteAllText(p, ck.PTXAssembly);
                ptxF64[name] = PtxCount.Analyse(ck.PTXAssembly);
                checks.Add(new() { ["what"] = $"{name} translated to PTX for sm_86 by ILGPU, route {Route} (no GPU, no driver)", ["ok"] = true,
                    ["detail"] = $"{ck.PTXAssembly.Split('\n').Length} PTX lines in {sw.Elapsed.TotalSeconds:F2} s; " +
                                 $"{System.Text.RegularExpressions.Regex.Matches(ck.PTXAssembly, "__nv_pow").Count} __nv_pow references: {p}" });
            }
        }
        catch (Exception e) { checks.Add(new() { ["what"] = "kernels translated to PTX for sm_86", ["ok"] = false, ["detail"] = Err(e) }); }
        if (Environment.GetEnvironmentVariable("PILOT_PTX_ONLY") == "1") { o["out"] = outDir; return Data.Emit(o); }
        using (var ctx = Context.Create(b => b.CPU(new CPUDevice(32, Kern.WARPS, Math.Max(1, Environment.ProcessorCount))).Math(MathMode.Default).EnableAlgorithms()))
        using (Accelerator acc = ctx.GetCPUDevice(0).CreateAccelerator(ctx))
        {
#if LEVELS
            foreach (var book in new[] { "shipped" })
#else
            foreach (var book in new[] { "shipped", "256" })
#endif
            {
                var r = Data.Head("gpu-run", (string)o["model"]);
                try { bufs.Clear(); devBytes = peakBytes = 0; Run(acc, dir, book, Path.Combine(outDir, "acc"), r, true); foreach (var b in bufs.ToArray()) Free(b); }
                catch (Exception e) { r["ok"] = false; r["error"] = Err(e); }
                checks.Add(new() { ["what"] = $"kernels run on ILGPU's CPU accelerator, {book} book (blocks of 128, warp 32)",
                    ["ok"] = r["ok"], ["detail"] = r["ok"] is true ? $"{r["out"]}; {r["policies"]} policies in {r["best_s"]:F3} s; errors {System.Text.Json.JsonSerializer.Serialize(r["errors"])}" : r["error"] });
            }
        }
        o["out"] = outDir;
        return Data.Emit(o);
    }
}
