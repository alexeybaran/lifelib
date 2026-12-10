// Python semantics for the generated model code under ILGPU (hand-written once, model independent): the same
// functions as dotnet/Runtime/Py.cs, for `real` = double or (REAL_FLOAT) float, with nothing a GPU cannot do
// (no strings: round(x, n) by the exact-product method of gpu/runtime/py.cuh).
// Pow: on the GPU, ILGPU.Algorithms supplies it (EnableAlgorithms in Program.cs); measured against Math.Pow on
// rates, survival and discount factors: relative error 1.3e-15 to 8.3e-13 (float64).
using ILGPU.Runtime.Cuda;
namespace Pilot.Gpu;

public static class Py
{
    public const int ERR_INDEX = 1, ERR_DIV0 = 2, ERR_POW = 4, ERR_RAISE = 8, ERR_HIST = 16, ERR_HORIZON = 32,
                     ERR_ROUND = 64;
#if REAL_FLOAT
    static real Floor(real x) => MathF.Floor(x);
    static real Powc(real a, real b) => MathF.Pow(a, b);
    static real Expc(real x) => MathF.Exp(x);
    static real Logc(real x) => MathF.Log(x);
    static real Fabs(real x) => MathF.Abs(x);
    static real Copysign(real a, real b) => MathF.CopySign(a, b);
#else
    static real Floor(real x) => Math.Floor(x);
    static real Powc(real a, real b) => Math.Pow(a, b);
    static real Expc(real x) => Math.Exp(x);
    static real Logc(real x) => Math.Log(x);
    static real Fabs(real x) => Math.Abs(x);
    static real Copysign(real a, real b) => Math.CopySign(a, b);
#endif
    public static long FloorDivI(long a, long b, ref int err)
    {
        if (b == 0) { err |= ERR_DIV0; return 0; }
        long q = a / b;
        if ((a % b != 0) && ((a < 0) != (b < 0))) q -= 1;
        return q;
    }
    public static long ModI(long a, long b, ref int err)
    {
        if (b == 0) { err |= ERR_DIV0; return 0; }
        long r = a % b;
        if (r != 0 && ((r < 0) != (b < 0))) r += b;
        return r;
    }
    public static real DivF(real a, real b, ref int err)
    {
        if (b == 0) { err |= ERR_DIV0; return 0; }
        return a / b;
    }
    public static real ModF(real vx, real wx, ref int err)
    {
        if (wx == 0) { err |= ERR_DIV0; return 0; }
        real mod = vx % wx;
        if (mod != 0) { if ((wx < 0) != (mod < 0)) mod += wx; }
        else mod = Copysign(0, wx);
        return mod;
    }
    public static real FloorDivF(real vx, real wx, ref int err)
    {
        if (wx == 0) { err |= ERR_DIV0; return 0; }
        real mod = vx % wx, div = (vx - mod) / wx, fd;
        if (mod != 0) { if ((wx < 0) != (mod < 0)) { mod += wx; div -= 1; } }
        if (div != 0) { fd = Floor(div); if (div - fd > (real)0.5) fd += 1; }
        else fd = Copysign(0, vx / wx);
        return fd;
    }
    public static real Pow(real iv, real iw, ref int err)
    {
        bool neg = false;
        if (iw == 0) return 1;
        if (real.IsNaN(iv)) return iv;
        if (real.IsNaN(iw)) return iv == 1 ? 1 : iw;
        if (iv == 0 && iw < 0) { err |= ERR_POW; return 0; }
        if (iv < 0)
        {
            if (iw != Floor(iw)) { err |= ERR_POW; return 0; }
            iv = -iv;
            neg = Fabs(iw) % 2 == 1;
        }
        if (iv == 1) return neg ? -1 : 1;
        real r = Powc(iv, iw);
        return neg ? -r : r;
    }
    // expm1 and log1p (the converter's stable forms): Kahan's expm1 and Goldberg's log1p on exp and log, as in
    // dotnet/Runtime/Py.cs; domain error and overflow give the native result (log1p(x < -1) = NaN)
    public static real Expm1(real x)
    {
        real u = Expc(x);
        if (u == 1) return x;
        real um1 = u - 1;
        if (um1 == -1) return -1;
        if (real.IsInfinity(u)) return u;
        return um1 * x / Logc(u);
    }
    public static real Log1p(real x, ref int err)
    {
        if (x < -1) return real.NaN;
        real u = 1 + x;
        if (u == 1) return x;
        if (real.IsInfinity(u)) return Logc(u);
        return Logc(u) * x / (u - 1);
    }
    public static long IPow(long a, long b, ref int err)
    {
        if (b < 0) { err |= ERR_POW; return 0; }
        long r = 1;
        while (b > 0) { if ((b & 1) != 0) r *= a; a *= a; b >>= 1; }
        return r;
    }
    public static real MaxF(real a, real b) => b > a ? b : a;
    public static real MinF(real a, real b) => b < a ? b : a;
    public static long MaxI(long a, long b) => b > a ? b : a;
    public static long MinI(long a, long b) => b < a ? b : a;
    public static real Abs(real x) => Fabs(x);
    public static long Abs(long x) => x < 0 ? -x : x;
    public static long Ix(long i, long n, ref int err)
    {
        if (i < 0) i += n;
        if (i < 0 || i >= n) { err |= ERR_INDEX; return 0; }
        return i;
    }
    public static long Hist(long t, long tt, long D, long M, ref int err)
    {
        if (tt < 0 || tt > t || t - tt > D) { err |= ERR_HIST; return 0; }
        return tt & M;
    }
    public static void Raise(ref int err, ref int cell, int id)
    {
        err |= ERR_RAISE;
        if (cell == 0) cell = id;
    }
#if PILOT_EXACT_ROUND
    // p = x*P correctly rounded, and its exact error e = x*P - p. ILGPU writes plain mul/add, which the PTX assembler
    // may fuse, and has no FMA without LibDevice (NVVM from the CUDA Toolkit), so on the GPU both are inline PTX
    // (mul.rn, fma.rn). Elsewhere (ILGPU's CPU accelerator, where .NET does not fuse) Dekker's exact two-product,
    // which keeps Math.FusedMultiplyAdd out of the kernel; it agreed with a true FMA on 1.5 million cases.
    static double MulRn(double a, double b)
    {
        if (CudaAsm.IsSupported) { double r = 0; CudaAsm.Emit("mul.rn.f64 %0, %1, %2;", out r, a, b); return r; }
        return a * b;
    }
    static double ProductError(double a, double b, double p)
    {
        if (CudaAsm.IsSupported) { double r = 0; CudaAsm.Emit("fma.rn.f64 %0, %1, %2, %3;", out r, a, b, -p); return r; }
        const double S = 134217729.0;   // 2^27 + 1, Veltkamp split
        double t = S * a, ah = t - (t - a), al = a - ah;
        t = S * b; double bh = t - (t - b), bl = b - bh;
        return ((ah * bh - p) + ah * bl + al * bh) + al * bl;
    }
    public static real RoundN(real xr, long n, ref int err)
    {
        double x = xr;
        if (double.IsNaN(x) || double.IsInfinity(x)) return xr;
        if (n < 0 || n > 22) { err |= ERR_ROUND; return xr; }
        double P = 1.0;
        for (long k = 0; k < n; ++k) P *= 10.0;
        double p = MulRn(x, P);
        if (Math.Abs(p) >= 4503599627370496.0) { err |= ERR_ROUND; return xr; }
        double e = ProductError(x, P, p);   // |x| < 2^52 here: no overflow in the split
        double f = Math.Floor(p), d = p - f, q;
        if (d > 0.5) q = f + 1.0;
        else if (d < 0.5) q = f;
        else q = e > 0.0 ? f + 1.0 : e < 0.0 ? f : (f % 2.0 != 0.0 ? f + 1.0 : f);
        return (real)(q / P);
    }
#else
    // round(x, n). Default: native rounding of the scaled value, half to even on x * 10^n, divided back
    // (BACKEND-SPEC section 6a): no FMA and no inline PTX. PILOT_EXACT_ROUND: Python's exact rounding, below.
    public static real RoundN(real xr, long n, ref int err)
    {
#if REAL_FLOAT
        // the f32 build rounds in its own precision (BACKEND-SPEC section 2a): half to even on x * 10^n in binary32
        if (real.IsNaN(xr) || real.IsInfinity(xr)) return xr;
        if (n < 0 || n > 38) { err |= ERR_ROUND; return xr; }
        real Pf = 1;
        for (long k = 0; k < n; ++k) Pf *= 10;
        real pf = xr * Pf, ff = Floor(pf), df = pf - ff;
        if (df > (real)0.5 || (df == (real)0.5 && ff % 2 != 0)) ff += 1;
        return ff / Pf;
#else
        double x = xr;
        if (double.IsNaN(x) || double.IsInfinity(x)) return xr;
        if (n < 0 || n > 22) { err |= ERR_ROUND; return xr; }
        double P = 1.0;
        for (long k = 0; k < n; ++k) P *= 10.0;
        double p = x * P;
        if (Math.Abs(p) >= 4503599627370496.0) return xr;
        double f = Math.Floor(p), d = p - f, q;
        if (d > 0.5) q = f + 1.0;
        else if (d < 0.5) q = f;
        else q = f % 2.0 != 0.0 ? f + 1.0 : f;
        return (real)(q / P);
#endif
    }
#endif
    public static long RoundI(real x, ref int err)
    {
        if (real.IsNaN(x) || real.IsInfinity(x)) { err |= ERR_ROUND; return 0; }
        real f = Floor(x), d = x - f;
        if (d > (real)0.5 || (d == (real)0.5 && f % 2 != 0)) f += 1;
        return (long)f;
    }
}
