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
    // round(x, n), natively (owner's rule 1): x * 10^n rounded to nearest, ties to even, divided back. Computed in
    // binary64 in every build (spec 2a). Not Python's exact decimal rounding: may differ in the last bit.
    [MethodImpl(AI)] public static double RoundN(double x, long n, ref int err)
    {
        if (double.IsNaN(x) || double.IsInfinity(x) || n > 323) return x;
        if (n < 0) { err |= ROUND; return x; }
        if (n > 22) return x;
        double p = 1.0;
        for (long i = 0; i < n; i++) p *= 10.0;     // exact for n <= 22
        return Math.Round(x * p) / p;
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
