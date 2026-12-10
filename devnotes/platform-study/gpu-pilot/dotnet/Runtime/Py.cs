// Python semantics the generated formulas rely on (hand-written once, model independent). Errors are flags on the
// policy (the formulas raise only on invalid data), not exceptions: the generated code stays branch-light.
// Python round(x, n) follows the .NET prototype's Runtime.cs (alexeybaran/modelx-benchmark-toolkit, branch
// pilot/dotnet, pilot/dotnet/src/Runtime/Runtime.cs, Py.Round): exact decimal formatting, then parse.
using System.Runtime.CompilerServices;
using System.Globalization;

namespace Pilot.Runtime;

public static class Py
{
    public const int ERR_INDEX = 1, ERR_DIV0 = 2, ERR_POW = 4, ERR_RAISE = 8, ERR_HIST = 16, ERR_HORIZON = 32,
                     ERR_ROUND = 64;
    const MethodImplOptions Inl = MethodImplOptions.AggressiveInlining;

    // integer // and %: floor division, remainder with the sign of the divisor
    [MethodImpl(Inl)] public static long FloorDivI(long a, long b, ref int err)
    {
        if (b == 0) { err |= ERR_DIV0; return 0; }
        long q = a / b;
        if ((a % b != 0) && ((a < 0) != (b < 0))) q -= 1;
        return q;
    }
    [MethodImpl(Inl)] public static long ModI(long a, long b, ref int err)
    {
        if (b == 0) { err |= ERR_DIV0; return 0; }
        long r = a % b;
        if (r != 0 && ((r < 0) != (b < 0))) r += b;
        return r;
    }
    [MethodImpl(Inl)] public static double DivF(double a, double b, ref int err)
    {
        if (b == 0.0) { err |= ERR_DIV0; return 0.0; }
        return a / b;
    }
    // float % and // (CPython float_rem, float_floor_div); C# % on doubles is C's fmod
    public static double ModF(double vx, double wx, ref int err)
    {
        if (wx == 0.0) { err |= ERR_DIV0; return 0.0; }
        double mod = vx % wx;
        if (mod != 0.0) { if ((wx < 0) != (mod < 0)) mod += wx; }
        else mod = Math.CopySign(0.0, wx);
        return mod;
    }
    public static double FloorDivF(double vx, double wx, ref int err)
    {
        if (wx == 0.0) { err |= ERR_DIV0; return 0.0; }
        double mod = vx % wx, div = (vx - mod) / wx, fd;
        if (mod != 0.0) { if ((wx < 0) != (mod < 0)) { mod += wx; div -= 1.0; } }
        if (div != 0.0) { fd = Math.Floor(div); if (div - fd > 0.5) fd += 1.0; }
        else fd = Math.CopySign(0.0, vx / wx);
        return fd;
    }
    // float ** float: CPython float_pow (its special cases, then the C library's pow, which Math.Pow calls)
    public static double Pow(double iv, double iw, ref int err)
    {
        bool neg = false;
        if (iw == 0.0) return 1.0;
        if (double.IsNaN(iv)) return iv;
        if (double.IsNaN(iw)) return iv == 1.0 ? 1.0 : iw;
        if (iv == 0.0 && iw < 0.0) { err |= ERR_POW; return 0.0; }
        if (iv < 0.0)
        {
            if (iw != Math.Floor(iw)) { err |= ERR_POW; return 0.0; }
            iv = -iv;
            neg = Math.Abs(iw) % 2.0 == 1.0;
        }
        if (iv == 1.0) return neg ? -1.0 : 1.0;
        double r = Math.Pow(iv, iw);
        return neg ? -r : r;
    }
    // expm1(x) = e^x - 1 and log1p(x) = ln(1 + x) (the converter's stable forms, BACKEND-SPEC section 3). .NET has
    // no accurate ones (double.ExpM1 is Exp(x) - 1), so: Kahan's expm1 and Goldberg's log1p, within a few units
    // in the last place. log1p(x < -1): ERR_POW and 0 (as pow of a negative base would); log1p(-1) = -infinity.
    public static double Expm1(double x)
    {
        double u = Math.Exp(x);
        if (u == 1.0) return x;
        double um1 = u - 1.0;
        if (um1 == -1.0) return -1.0;
        if (double.IsInfinity(u)) return u;
        return um1 * x / Math.Log(u);
    }
    public static double Log1p(double x, ref int err)
    {
        if (x < -1.0) { err |= ERR_POW; return 0.0; }
        double u = 1.0 + x;
        if (u == 1.0) return x;
        if (double.IsInfinity(u)) return Math.Log(u);
        return Math.Log(u) * x / (u - 1.0);
    }
    public static long IPow(long a, long b, ref int err)
    {
        if (b < 0) { err |= ERR_POW; return 0; }
        long r = 1;
        while (b > 0) { if ((b & 1) != 0) r *= a; a *= a; b >>= 1; }
        return r;
    }
    // max(a, b) / min(a, b): the first argument unless the second is strictly greater / smaller
    [MethodImpl(Inl)] public static double MaxF(double a, double b) => b > a ? b : a;
    [MethodImpl(Inl)] public static double MinF(double a, double b) => b < a ? b : a;
    [MethodImpl(Inl)] public static long MaxI(long a, long b) => b > a ? b : a;
    [MethodImpl(Inl)] public static long MinI(long a, long b) => b < a ? b : a;
    // table index with Python's negative-index rule, checked
    [MethodImpl(Inl)] public static long Ix(long i, long n, ref int err)
    {
        if (i < 0) i += n;
        if ((ulong)i >= (ulong)n) { err |= ERR_INDEX; return 0; }
        return i;
    }
    // slot of month tt in a ring of size M+1 kept for look-backs of at most D months, read in month t
    [MethodImpl(Inl)] public static long Hist(long t, long tt, long D, long M, ref int err)
    {
        if (tt < 0 || tt > t || t - tt > D) { err |= ERR_HIST; return 0; }
        return tt & M;
    }
    public static void Raise(ref int err, ref int cell, int id)
    {
        err |= ERR_RAISE;
        if (cell == 0) cell = id;
    }
    // round(x, n), n >= 0: the exact decimal value of x correctly rounded to n places, read back
    public static double RoundN(double x, long nd, ref int err)
    {
        if (double.IsNaN(x) || double.IsInfinity(x) || nd > 323) return x;
        if (nd < 0) { err |= ERR_ROUND; return x; }
        Span<char> buf = stackalloc char[400];
        if (x.TryFormat(buf, out int n, FormatF[nd], CultureInfo.InvariantCulture))
            return double.Parse(buf.Slice(0, n), NumberStyles.Float, CultureInfo.InvariantCulture);
        return double.Parse(x.ToString("F" + nd, CultureInfo.InvariantCulture), CultureInfo.InvariantCulture);
    }
    static readonly string[] FormatF = Enumerable.Range(0, 324).Select(i => "F" + i).ToArray();   // no allocation per call
    // round(x): nearest integer, ties to even
    public static long RoundI(double x, ref int err)
    {
        if (double.IsNaN(x) || double.IsInfinity(x)) { err |= ERR_ROUND; return 0; }
        return (long)Math.Round(x, MidpointRounding.ToEven);
    }
}
