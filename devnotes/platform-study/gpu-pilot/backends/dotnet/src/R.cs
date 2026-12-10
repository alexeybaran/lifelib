// Built-ins of the neutral schedule (BACKEND-SPEC sections 6 and 7), hand-written once, model independent.
// Usable on the CPU and inside ILGPU kernels: no exceptions, no strings, no allocation. Owner's rule: the platform's
// native maths (Math.Pow / MathF.Pow, Math.Round), no exact decimal-round emulation; integer // and % exact.
using System.Runtime.CompilerServices;
namespace Backend;

public static class R
{
    public const int INDEX = 1, DIV0 = 2, POW = 4, RAISE = 8, HIST = 16, HORIZON = 32, ROUND = 64;
    const MethodImplOptions AI = MethodImplOptions.AggressiveInlining;

    // f64 -> i64: truncation toward zero; NaN -> 0; out of range saturates (.NET 9+ and PTX cvt.rzi both do this)
    [MethodImpl(AI)] public static long F2I(double x) => (long)x;

    [MethodImpl(AI)] public static long FloorDivI(long a, long b, ref int err)
    {
        if (b == 0) { err |= DIV0; return 0; }
        long q = a / b;
        if ((a % b != 0) && ((a < 0) != (b < 0))) q -= 1;
        return q;
    }
    [MethodImpl(AI)] public static long ModI(long a, long b, ref int err)
    {
        if (b == 0) { err |= DIV0; return 0; }
        long r = a % b;
        if (r != 0 && ((r < 0) != (b < 0))) r += b;
        return r;
    }
    [MethodImpl(AI)] public static long IPow(long a, long b, ref int err)
    {
        if (b < 0) { err |= POW; return 0; }
        long r = 1;
        while (b > 0) { if ((b & 1) != 0) r = unchecked(r * a); a = unchecked(a * a); b >>= 1; }
        return r;
    }
    // pow memoised per call site on its last arguments (the generator's hoisting): exact, flags merged at each use
    [MethodImpl(AI)] public static double PowM(double a, double b, ref double pa, ref double pb, ref double pr, ref int pe, ref int err)
    {
        if (a != pa || b != pb) { int e = 0; pr = Pow(a, b, ref e); pe = e; pa = a; pb = b; }
        err |= pe; return pr;
    }
    [MethodImpl(AI)] public static float PowM(float a, float b, ref float pa, ref float pb, ref float pr, ref int pe, ref int err)
    {
        if (a != pa || b != pb) { int e = 0; pr = Pow(a, b, ref e); pe = e; pa = a; pb = b; }
        err |= pe; return pr;
    }
    // expm1 / log1p memoised on the last argument (Gen.Memo1)
    [MethodImpl(AI)] public static double Expm1M(double x, ref double pa, ref double pr) { if (x != pa || x == 0.0) { pr = Expm1(x); pa = x; } return pr; }
    [MethodImpl(AI)] public static float Expm1M(float x, ref float pa, ref float pr) { if (x != pa || x == 0.0f) { pr = Expm1(x); pa = x; } return pr; }
    [MethodImpl(AI)] public static double Log1pM(double x, ref double pa, ref double pr) { if (x != pa || x == 0.0) { pr = Log1p(x); pa = x; } return pr; }
    [MethodImpl(AI)] public static float Log1pM(float x, ref float pa, ref float pr) { if (x != pa || x == 0.0f) { pr = Log1p(x); pa = x; } return pr; }
    // an array element without the runtime's bounds check (loop form; the generator checks or masks every index)
    [MethodImpl(AI)] public static ref T U<T>(T[] a, long i) => ref Unsafe.Add(ref System.Runtime.InteropServices.MemoryMarshal.GetArrayDataReference(a), (nint)i);
    [MethodImpl(AI)] public static long Abs(long x) => x < 0 ? unchecked(-x) : x;
    [MethodImpl(AI)] public static double Abs(double x) => Math.Abs(x);
    [MethodImpl(AI)] public static float Abs(float x) => MathF.Abs(x);
    [MethodImpl(AI)] public static long Max(long a, long b) => b > a ? b : a;
    [MethodImpl(AI)] public static double Max(double a, double b) => b > a ? b : a;
    [MethodImpl(AI)] public static float Max(float a, float b) => b > a ? b : a;
    [MethodImpl(AI)] public static long Min(long a, long b) => b < a ? b : a;
    [MethodImpl(AI)] public static double Min(double a, double b) => b < a ? b : a;
    [MethodImpl(AI)] public static float Min(float a, float b) => b < a ? b : a;

    [MethodImpl(AI)] public static double DivF(double a, double b, ref int err)
    {
        if (b == 0.0) { err |= DIV0; return 0.0; }
        return a / b;
    }
    [MethodImpl(AI)] public static float DivF(float a, float b, ref int err)
    {
        if (b == 0.0f) { err |= DIV0; return 0.0f; }
        return a / b;
    }
    // CPython float_rem / float_floor_div, in the operands' precision
    [MethodImpl(AI)] public static double ModF(double vx, double wx, ref int err)
    {
        if (wx == 0.0) { err |= DIV0; return 0.0; }
        double mod = vx % wx;
        if (mod != 0.0) { if ((wx < 0) != (mod < 0)) mod += wx; }
        else mod = Math.CopySign(0.0, wx);
        return mod;
    }
    [MethodImpl(AI)] public static float ModF(float vx, float wx, ref int err)
    {
        if (wx == 0.0f) { err |= DIV0; return 0.0f; }
        float mod = vx % wx;
        if (mod != 0.0f) { if ((wx < 0) != (mod < 0)) mod += wx; }
        else mod = MathF.CopySign(0.0f, wx);
        return mod;
    }
    [MethodImpl(AI)] public static double FloorDivF(double vx, double wx, ref int err)
    {
        if (wx == 0.0) { err |= DIV0; return 0.0; }
        double mod = vx % wx, div = (vx - mod) / wx, fd;
        if (mod != 0.0) { if ((wx < 0) != (mod < 0)) { mod += wx; div -= 1.0; } }
        if (div != 0.0) { fd = Math.Floor(div); if (div - fd > 0.5) fd += 1.0; }
        else fd = Math.CopySign(0.0, vx / wx);
        return fd;
    }
    [MethodImpl(AI)] public static float FloorDivF(float vx, float wx, ref int err)
    {
        if (wx == 0.0f) { err |= DIV0; return 0.0f; }
        float mod = vx % wx, div = (vx - mod) / wx, fd;
        if (mod != 0.0f) { if ((wx < 0) != (mod < 0)) { mod += wx; div -= 1.0f; } }
        if (div != 0.0f) { fd = MathF.Floor(div); if (div - fd > 0.5f) fd += 1.0f; }
        else fd = MathF.CopySign(0.0f, vx / wx);
        return fd;
    }
    // CPython float_pow's special cases, then the platform's pow (Math.Pow: the C runtime's pow on the CPU;
    // in an ILGPU kernel, ILGPU.Algorithms' XMath.Pow). float: MathF.Pow after the same special cases.
    [MethodImpl(AI)] public static double Pow(double iv, double iw, ref int err)
    {
        if (iw == 0.0) return 1.0;
        if (double.IsNaN(iv)) return iv;
        if (double.IsNaN(iw)) return iv == 1.0 ? 1.0 : iw;
        if (iv == 0.0 && iw < 0.0) { err |= POW; return 0.0; }
        bool neg = false;
        if (iv < 0.0)
        {
            if (iw != Math.Floor(iw)) { err |= POW; return 0.0; }
            iv = -iv;
            neg = Math.Abs(iw) % 2.0 == 1.0;
        }
        if (iv == 1.0) return neg ? -1.0 : 1.0;
        double r = Math.Pow(iv, iw);
        return neg ? -r : r;
    }
    [MethodImpl(AI)] public static float Pow(float iv, float iw, ref int err)
    {
        if (iw == 0.0f) return 1.0f;
        if (float.IsNaN(iv)) return iv;
        if (float.IsNaN(iw)) return iv == 1.0f ? 1.0f : iw;
        if (iv == 0.0f && iw < 0.0f) { err |= POW; return 0.0f; }
        bool neg = false;
        if (iv < 0.0f)
        {
            if (iw != MathF.Floor(iw)) { err |= POW; return 0.0f; }
            iv = -iv;
            neg = MathF.Abs(iw) % 2.0f == 1.0f;
        }
        if (iv == 1.0f) return neg ? -1.0f : 1.0f;
        float r = MathF.Pow(iv, iw);
        return neg ? -r : r;
    }
    // expm1 and log1p (owner's precision study): .NET has neither, so on the CPU (loop form, ILGPU's CPU accelerator)
    // and on the software GPU route they are the stable forms of Kahan / Goldberg on the platform's exp and log:
    //   expm1(x) = (u - 1) * x / log(u), u = exp(x)  (x itself when u rounds to 1)
    //   log1p(x) = log(u) * x / (u - 1), u = 1 + x   (x itself when u rounds to 1)
    // which correct the rounding of u and are accurate to a few units in the last place; never exp(x) - 1.
    // In a CUDA kernel of the libdevice route (built with LIBDEVICE) they are NVIDIA's __nv_expm1 / __nv_log1p
    // (__nv_expm1f / __nv_log1pf in binary32) through ILGPU's LibDevice; Accelerator.CurrentType is resolved when the
    // kernel is compiled, so the CPU accelerator runs the stable forms and a CUDA kernel the libdevice ones.
#if LOOPFORM
    // CPU loop form: the C library's expm1 / log1p (glibc: under 1 ulp), the library .NET's Math.Exp and Math.Log
    // call too; one call instead of the two of the accurate forms below. Linux only, else the forms below.
    static readonly bool Libm = OperatingSystem.IsLinux();
    [System.Runtime.InteropServices.DllImport("libm.so.6", EntryPoint = "expm1"), System.Runtime.InteropServices.SuppressGCTransition]
    static extern double CExpm1(double x);
    [System.Runtime.InteropServices.DllImport("libm.so.6", EntryPoint = "log1p"), System.Runtime.InteropServices.SuppressGCTransition]
    static extern double CLog1p(double x);
    [System.Runtime.InteropServices.DllImport("libm.so.6", EntryPoint = "expm1f"), System.Runtime.InteropServices.SuppressGCTransition]
    static extern float CExpm1f(float x);
    [System.Runtime.InteropServices.DllImport("libm.so.6", EntryPoint = "log1pf"), System.Runtime.InteropServices.SuppressGCTransition]
    static extern float CLog1pf(float x);
#endif
    [MethodImpl(AI)] public static double Expm1(double x)
    {
#if LOOPFORM
        if (Libm) return CExpm1(x);
#endif
#if LIBDEVICE
        if (ILGPU.Runtime.Accelerator.CurrentType == ILGPU.Runtime.AcceleratorType.Cuda) return ILGPU.Runtime.Cuda.LibDevice.Expm1(x);
#endif
        double u = Math.Exp(x);
        if (u == 1.0) return x;
        double um1 = u - 1.0;
        if (um1 == -1.0) return -1.0;
        if (double.IsInfinity(u)) return u;
        return um1 * x / Math.Log(u);
    }
    [MethodImpl(AI)] public static float Expm1(float x)
    {
#if LOOPFORM
        if (Libm) return CExpm1f(x);
#endif
#if LIBDEVICE
        if (ILGPU.Runtime.Accelerator.CurrentType == ILGPU.Runtime.AcceleratorType.Cuda) return ILGPU.Runtime.Cuda.LibDevice.Expm1(x);
#endif
        float u = MathF.Exp(x);
        if (u == 1.0f) return x;
        float um1 = u - 1.0f;
        if (um1 == -1.0f) return -1.0f;
        if (float.IsInfinity(u)) return u;
        return um1 * x / MathF.Log(u);
    }
    // domain error and overflow give the native result and set no flag (BACKEND-SPEC section 6): log1p(-1) = -inf,
    // log1p(x < -1) = NaN, expm1 overflow = +inf
    [MethodImpl(AI)] public static double Log1p(double x)
    {
#if LOOPFORM
        if (Libm) return CLog1p(x);
#endif
#if LIBDEVICE
        if (ILGPU.Runtime.Accelerator.CurrentType == ILGPU.Runtime.AcceleratorType.Cuda) return ILGPU.Runtime.Cuda.LibDevice.Log1P(x);
#endif
        if (x < -1.0) return double.NaN;
        if (x == -1.0) return double.NegativeInfinity;
        double u = 1.0 + x;
        if (u == 1.0) return x;
        if (double.IsInfinity(u)) return u;
        return Math.Log(u) * x / (u - 1.0);
    }
    [MethodImpl(AI)] public static float Log1p(float x)
    {
#if LOOPFORM
        if (Libm) return CLog1pf(x);
#endif
#if LIBDEVICE
        if (ILGPU.Runtime.Accelerator.CurrentType == ILGPU.Runtime.AcceleratorType.Cuda) return ILGPU.Runtime.Cuda.LibDevice.Log1P(x);
#endif
        if (x < -1.0f) return float.NaN;
        if (x == -1.0f) return float.NegativeInfinity;
        float u = 1.0f + x;
        if (u == 1.0f) return x;
        if (float.IsInfinity(u)) return u;
        return MathF.Log(u) * x / (u - 1.0f);
    }

    // round(x, n), natively (owner's rule 1): x * 10^n rounded to nearest, ties to even, divided back. Computed in
    // binary64; the f32 build uses the float overload below unless PILOT_ROUND64=1. Not Python's exact decimal rounding.
    [MethodImpl(AI)] public static double RoundN(double x, long n, ref int err)
    {
        if (double.IsNaN(x) || double.IsInfinity(x) || n > 323) return x;
        if (n < 0) { err |= ROUND; return x; }
        if (n > 22) return x;
        double p = 1.0;
        for (long i = 0; i < n; i++) p *= 10.0;     // exact for n <= 22
        return Math.Round(x * p) / p;
    }
    // the same in binary32 (the f32 build's own precision; BACKEND-TASK 5b): x * 10^n rounded in float32, divided back
    [MethodImpl(AI)] public static float RoundN(float x, long n, ref int err)
    {
        if (float.IsNaN(x) || float.IsInfinity(x) || n > 323) return x;
        if (n < 0) { err |= ROUND; return x; }
        if (n > 38) return x;
        float p = 1.0f;
        for (long i = 0; i < n; i++) p *= 10.0f;     // exact for n <= 10
        float y = x * p;
        if (float.IsInfinity(y)) return x;
        return MathF.Round(y) / p;
    }
    [MethodImpl(AI)] public static long RoundI(float x, ref int err)
    {
        if (float.IsNaN(x) || float.IsInfinity(x)) { err |= ROUND; return 0; }
        return (long)MathF.Round(x);
    }
    [MethodImpl(AI)] public static long RoundI(double x, ref int err)
    {
        if (double.IsNaN(x) || double.IsInfinity(x)) { err |= ROUND; return 0; }
        return (long)Math.Round(x);
    }
    // a table index with Python's negative-index rule, checked (INDEX, use 0)
    [MethodImpl(AI)] public static long Ix(long i, long n, ref int err)
    {
        if (i < 0) i += n;
        if (i < 0 || i >= n) { err |= INDEX; return 0; }
        return i;
    }
    // a history read: the slot of month m of a ring whose latest written month is lat (HIST, slot 0)
    [MethodImpl(AI)] public static long Hist(long m, long lat, long depth, long mask, ref int err)
    {
        if (m < 0 || m > lat || lat - m > depth) { err |= HIST; return 0; }
        return m & mask;
    }
}
