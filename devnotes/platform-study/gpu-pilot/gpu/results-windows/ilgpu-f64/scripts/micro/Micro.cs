// Micro-benchmarks for route b (ILGPU 1.5.3): each thread runs R iterations of one primitive on its own element.
//   dotnet Micro.dll [--libdevice NVVM_DLL LIBDEVICE_BC] [--n 4194304] [--reps 5]
// Prints one JSON line per primitive and precision: best kernel time of reps (after a warm-up), ns per operation.
using System.Diagnostics;
using System.Text.Json;
using ILGPU;
using ILGPU.Algorithms;
using ILGPU.Runtime;
using ILGPU.Runtime.Cuda;

static class Micro
{
    const int RING = 16;
    // ---- float64
    static void PowD(Index1D i, ArrayView<double> x, ArrayView<double> y, int R)
    { double a = x[i], s = 0; for (int r = 0; r < R; r++) s += Math.Pow(a + r * 1e-7, 0.08333333333333333); y[i] = s; }
    static void ExpD(Index1D i, ArrayView<double> x, ArrayView<double> y, int R)
    { double a = x[i], s = 0; for (int r = 0; r < R; r++) s += Math.Exp(a * 1e-3 + r * 1e-7); y[i] = s; }
    static void LogD(Index1D i, ArrayView<double> x, ArrayView<double> y, int R)
    { double a = x[i], s = 0; for (int r = 0; r < R; r++) s += Math.Log(a + r * 1e-7); y[i] = s; }
    static void DivD(Index1D i, ArrayView<double> x, ArrayView<double> y, int R)
    { double a = x[i], s = 0; for (int r = 0; r < R; r++) s += a / (a + r + 1.5); y[i] = s; }
    static void FmaD(Index1D i, ArrayView<double> x, ArrayView<double> y, int R)
    { double a = x[i], s = 0; for (int r = 0; r < R; r++) s = s * 0.999999 + a; y[i] = s; }
    static void RingD(Index1D i, ArrayView<double> x, ArrayView<double> y, int R)
    {
        var ring = LocalMemory.Allocate1D<double>(RING);
        double a = x[i];
        for (int k = 0; k < RING; k++) ring[k] = a + k;
        for (int r = 0; r < R; r++) ring[r & (RING - 1)] = ring[(r + RING - 1) & (RING - 1)] * 0.999999 + a;
        double s = 0; for (int k = 0; k < RING; k++) s += ring[k]; y[i] = s;
    }
    // ---- float32
    static void PowF(Index1D i, ArrayView<float> x, ArrayView<float> y, int R)
    { float a = x[i], s = 0; for (int r = 0; r < R; r++) s += MathF.Pow(a + r * 1e-7f, 0.083333333f); y[i] = s; }
    static void ExpF(Index1D i, ArrayView<float> x, ArrayView<float> y, int R)
    { float a = x[i], s = 0; for (int r = 0; r < R; r++) s += MathF.Exp(a * 1e-3f + r * 1e-7f); y[i] = s; }
    static void LogF(Index1D i, ArrayView<float> x, ArrayView<float> y, int R)
    { float a = x[i], s = 0; for (int r = 0; r < R; r++) s += MathF.Log(a + r * 1e-7f); y[i] = s; }
    static void DivF(Index1D i, ArrayView<float> x, ArrayView<float> y, int R)
    { float a = x[i], s = 0; for (int r = 0; r < R; r++) s += a / (a + r + 1.5f); y[i] = s; }
    static void FmaF(Index1D i, ArrayView<float> x, ArrayView<float> y, int R)
    { float a = x[i], s = 0; for (int r = 0; r < R; r++) s = s * 0.999999f + a; y[i] = s; }
    static void RingF(Index1D i, ArrayView<float> x, ArrayView<float> y, int R)
    {
        var ring = LocalMemory.Allocate1D<float>(RING);
        float a = x[i];
        for (int k = 0; k < RING; k++) ring[k] = a + k;
        for (int r = 0; r < R; r++) ring[r & (RING - 1)] = ring[(r + RING - 1) & (RING - 1)] * 0.999999f + a;
        float s = 0; for (int k = 0; k < RING; k++) s += ring[k]; y[i] = s;
    }

    static double Time(Accelerator acc, Action launch, int reps)
    {
        launch(); acc.Synchronize();
        double best = double.MaxValue;
        for (int r = 0; r < reps; r++)
        {
            var sw = Stopwatch.StartNew(); launch(); acc.Synchronize();
            best = Math.Min(best, sw.Elapsed.TotalSeconds);
        }
        return best;
    }

    static int Main(string[] args)
    {
        string nvvm = null, libdev = null; int n = 4194304, reps = 5;
        for (int k = 0; k < args.Length; k++)
        {
            if (args[k] == "--libdevice") { nvvm = args[++k]; libdev = args[++k]; }
            else if (args[k] == "--n") n = int.Parse(args[++k]);
            else if (args[k] == "--reps") reps = int.Parse(args[++k]);
        }
        using var ctx = Context.Create(b =>
        {
            var c = b.Cuda().Math(MathMode.Default).Optimize(OptimizationLevel.O2).EnableAlgorithms();
            if (nvvm != null) c.LibDevice(nvvm, libdev);
        });
        using var acc = ctx.GetCudaDevice(0).CreateAccelerator(ctx);
        var rnd = new Random(1);
        var xd = Enumerable.Range(0, n).Select(_ => 0.5 + rnd.NextDouble()).ToArray();
        using var dx = acc.Allocate1D(xd); using var dy = acc.Allocate1D<double>(n);
        using var fx = acc.Allocate1D(xd.Select(v => (float)v).ToArray()); using var fy = acc.Allocate1D<float>(n);
        var cases = new (string, string, int, Action<Index1D, ArrayView<double>, ArrayView<double>, int>, Action<Index1D, ArrayView<float>, ArrayView<float>, int>)[]
        {
            ("pow", "pow(x, 1/12)", 16, PowD, PowF), ("exp", "exp", 16, ExpD, ExpF), ("log", "log", 16, LogD, LogF),
            ("div", "division", 64, DivD, DivF), ("fma", "multiply-add (a*b+c)", 256, FmaD, FmaF),
            ("ring", "thread-local ring of 16, load+store", 256, RingD, RingF),
        };
        foreach (var (key, desc, R, kd, kf) in cases)
        {
            var o = new Dictionary<string, object> { ["route"] = "b_ilgpu" + (nvvm != null ? "_libdevice" : ""), ["op"] = key, ["desc"] = desc, ["n"] = n, ["iters"] = R };
            try
            {
                var tl = Stopwatch.StartNew();
                var ld = acc.LoadAutoGroupedStreamKernel(kd);
                o["load_f64_s"] = tl.Elapsed.TotalSeconds;
                double t = Time(acc, () => ld(n, dx.View, dy.View, R), reps);
                o["f64_s"] = t; o["f64_ns_per_op"] = t / ((double)n * R) * 1e9;
                var lf = acc.LoadAutoGroupedStreamKernel(kf);
                double t2 = Time(acc, () => lf(n, fx.View, fy.View, R), reps);
                o["f32_s"] = t2; o["f32_ns_per_op"] = t2 / ((double)n * R) * 1e9;
                o["f64_sample"] = dy.GetAsArray1D()[7];
                o["f32_sample"] = fy.GetAsArray1D()[7];
            }
            catch (Exception e) { o["error"] = e.GetType().Name + ": " + e.Message; }
            Console.WriteLine("RESULT: " + JsonSerializer.Serialize(o));
        }
        return 0;
    }
}
