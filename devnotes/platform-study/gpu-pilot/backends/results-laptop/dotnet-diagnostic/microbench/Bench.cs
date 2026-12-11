// Micro-benchmark (laptop .NET diagnostic, step 2): 100 million calls of pow, expm1 and log1p from .NET, in each call
// form, on arguments sampled from the MYGA loop run (every 97th call, 4096 values; args/*.bin). Best of 5 per form.
// The sum of the results is printed so that no call can be dropped; every form of one function must give the same sum.
using System.Diagnostics;
using System.Runtime.InteropServices;
unsafe static class Bench
{
    [DllImport("libm.so.6", EntryPoint = "expm1"), SuppressGCTransition] static extern double Expm1S(double x);
    [DllImport("libm.so.6", EntryPoint = "log1p"), SuppressGCTransition] static extern double Log1pS(double x);
    [DllImport("libm.so.6", EntryPoint = "pow"), SuppressGCTransition] static extern double PowS(double x, double y);
    [DllImport("libm.so.6", EntryPoint = "expm1")] static extern double Expm1T(double x);
    [DllImport("libm.so.6", EntryPoint = "log1p")] static extern double Log1pT(double x);
    [DllImport("libm.so.6", EntryPoint = "pow")] static extern double PowT(double x, double y);
    [DllImport("libc.so.6")] static extern nint dlvsym(nint h, string sym, string ver);
    const long N = 100_000_000; const int MASK = 4095;
    static double[] Load(string f) { var b = File.ReadAllBytes(f); var a = new double[b.Length / 8]; Buffer.BlockCopy(b, 0, a, 0, b.Length); return Fill(a); }
    static double[] Fill(double[] a) { var r = new double[MASK + 1]; for (int i = 0; i <= MASK; i++) r[i] = a[i % a.Length]; return r; }
    static void Time(string name, Func<double> f)
    {
        f();   // warm-up (tier-up)
        double best = 1e9, s = 0;
        for (int r = 0; r < 5; r++) { var sw = Stopwatch.StartNew(); s = f(); best = Math.Min(best, sw.Elapsed.TotalSeconds); }
        Console.WriteLine($"{name}\t{best:F4}\t{best / N * 1e9:F2}\t{s:R}");
    }
    static int Main(string[] a)
    {
        string d = a[0];
        double[] px = Load(Path.Combine(d, "pow_x.bin")), py = Load(Path.Combine(d, "pow_y.bin")), ex = Load(Path.Combine(d, "expm1.bin")), lx = Load(Path.Combine(d, "log1p.bin"));
        nint lm = NativeLibrary.Load("libm.so.6");
        var fExpm1 = (delegate* unmanaged[SuppressGCTransition]<double, double>)NativeLibrary.GetExport(lm, "expm1");
        var fLog1p = (delegate* unmanaged[SuppressGCTransition]<double, double>)NativeLibrary.GetExport(lm, "log1p");
        var fPow = (delegate* unmanaged[SuppressGCTransition]<double, double, double>)NativeLibrary.GetExport(lm, "pow");
        var gExpm1 = (delegate* unmanaged<double, double>)NativeLibrary.GetExport(lm, "expm1");
        var gLog1p = (delegate* unmanaged<double, double>)NativeLibrary.GetExport(lm, "log1p");
        var gPow = (delegate* unmanaged<double, double, double>)NativeLibrary.GetExport(lm, "pow");
        nint pf = dlvsym(lm, "__pow_finite", "GLIBC_2.15");
        var fPowFin = (delegate* unmanaged[SuppressGCTransition]<double, double, double>)pf;
        Console.WriteLine($"# .NET {Environment.Version}; {N:N0} calls per form; ns/call includes the loop (load, add)");
        Console.WriteLine("form\tbest_s\tns_per_call\tsum");
        Time("loop only (no call)\t", () => { double s = 0; for (long i = 0; i < N; i++) s += ex[i & MASK]; return s; });
        Time("pow\tMath.Pow (current)", () => { double s = 0; for (long i = 0; i < N; i++) s += Math.Pow(px[i & MASK], py[i & MASK]); return s; });
        Time("pow\tDllImport pow +SuppressGCTransition", () => { double s = 0; for (long i = 0; i < N; i++) s += PowS(px[i & MASK], py[i & MASK]); return s; });
        Time("pow\tfunction pointer pow +SuppressGCTransition", () => { double s = 0; for (long i = 0; i < N; i++) s += fPow(px[i & MASK], py[i & MASK]); return s; });
        if (pf != 0) Time("pow\tfunction pointer __pow_finite@GLIBC_2.15 +SuppressGCTransition", () => { double s = 0; for (long i = 0; i < N; i++) s += fPowFin(px[i & MASK], py[i & MASK]); return s; });
        Time("pow\tDllImport pow, GC transition", () => { double s = 0; for (long i = 0; i < N; i++) s += PowT(px[i & MASK], py[i & MASK]); return s; });
        Time("pow\tfunction pointer pow, GC transition", () => { double s = 0; for (long i = 0; i < N; i++) s += gPow(px[i & MASK], py[i & MASK]); return s; });
        Time("expm1\tDllImport +SuppressGCTransition (current)", () => { double s = 0; for (long i = 0; i < N; i++) s += Expm1S(ex[i & MASK]); return s; });
        Time("expm1\tfunction pointer +SuppressGCTransition", () => { double s = 0; for (long i = 0; i < N; i++) s += fExpm1(ex[i & MASK]); return s; });
        Time("expm1\tDllImport, GC transition", () => { double s = 0; for (long i = 0; i < N; i++) s += Expm1T(ex[i & MASK]); return s; });
        Time("expm1\tfunction pointer, GC transition", () => { double s = 0; for (long i = 0; i < N; i++) s += gExpm1(ex[i & MASK]); return s; });
        Time("log1p\tDllImport +SuppressGCTransition (current)", () => { double s = 0; for (long i = 0; i < N; i++) s += Log1pS(lx[i & MASK]); return s; });
        Time("log1p\tfunction pointer +SuppressGCTransition", () => { double s = 0; for (long i = 0; i < N; i++) s += fLog1p(lx[i & MASK]); return s; });
        Time("log1p\tDllImport, GC transition", () => { double s = 0; for (long i = 0; i < N; i++) s += Log1pT(lx[i & MASK]); return s; });
        Time("log1p\tfunction pointer, GC transition", () => { double s = 0; for (long i = 0; i < N; i++) s += gLog1p(lx[i & MASK]); return s; });
        return 0;
    }
}
