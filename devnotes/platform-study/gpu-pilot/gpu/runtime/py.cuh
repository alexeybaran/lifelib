// Python semantics for the generated model code on the GPU (hand-written once, model independent). Compiled
// unchanged by NVRTC (CUDA C++, no headers) and, for the CPU check, by g++ through gpu/runtime/shim.cpp.
// Templated on the floating type: the float64 and float32 variants are the same source with `real` = double or
// float. Errors are per-policy flags, as in dotnet/Runtime/Py.cs.
#ifndef PILOT_PY_CUH
#define PILOT_PY_CUH
#ifndef PILOT_DEV
#define PILOT_DEV __device__ __forceinline__
#endif
typedef long long i64;

namespace Py {
const int ERR_INDEX = 1, ERR_DIV0 = 2, ERR_POW = 4, ERR_RAISE = 8, ERR_HIST = 16, ERR_HORIZON = 32, ERR_ROUND = 64;

// the C library's functions for each floating type
PILOT_DEV double Floor(double x) { return floor(x); }   PILOT_DEV float Floor(float x) { return floorf(x); }
PILOT_DEV double Fmod(double a, double b) { return fmod(a, b); }   PILOT_DEV float Fmod(float a, float b) { return fmodf(a, b); }
PILOT_DEV double Fabs(double x) { return fabs(x); }   PILOT_DEV float Fabs(float x) { return fabsf(x); }
PILOT_DEV double Powc(double a, double b) { return pow(a, b); }   PILOT_DEV float Powc(float a, float b) { return powf(a, b); }
PILOT_DEV double Expm1c(double x) { return expm1(x); }   PILOT_DEV float Expm1c(float x) { return expm1f(x); }
PILOT_DEV double Log1pc(double x) { return log1p(x); }   PILOT_DEV float Log1pc(float x) { return log1pf(x); }
PILOT_DEV double Copysign(double a, double b) { return copysign(a, b); }
PILOT_DEV float Copysign(float a, float b) { return copysignf(a, b); }

PILOT_DEV i64 FloorDivI(i64 a, i64 b, int& err) {
    if (b == 0) { err |= ERR_DIV0; return 0; }
    i64 q = a / b;
    if ((a % b != 0) && ((a < 0) != (b < 0))) q -= 1;
    return q;
}
PILOT_DEV i64 ModI(i64 a, i64 b, int& err) {
    if (b == 0) { err |= ERR_DIV0; return 0; }
    i64 r = a % b;
    if (r != 0 && ((r < 0) != (b < 0))) r += b;
    return r;
}
template <class T> PILOT_DEV T DivF(T a, T b, int& err) {
    if (b == (T)0) { err |= ERR_DIV0; return (T)0; }
    return a / b;
}
template <class T> PILOT_DEV T ModF(T vx, T wx, int& err) {
    if (wx == (T)0) { err |= ERR_DIV0; return (T)0; }
    T mod = Fmod(vx, wx);
    if (mod != (T)0) { if ((wx < (T)0) != (mod < (T)0)) mod += wx; }
    else mod = Copysign((T)0, wx);
    return mod;
}
template <class T> PILOT_DEV T FloorDivF(T vx, T wx, int& err) {
    if (wx == (T)0) { err |= ERR_DIV0; return (T)0; }
    T mod = Fmod(vx, wx), div = (vx - mod) / wx, fd;
    if (mod != (T)0) { if ((wx < (T)0) != (mod < (T)0)) { mod += wx; div -= (T)1; } }
    if (div != (T)0) { fd = Floor(div); if (div - fd > (T)0.5) fd += (T)1; }
    else fd = Copysign((T)0, vx / wx);
    return fd;
}
// CPython float_pow's special cases, then the C library's pow
template <class T> PILOT_DEV T Pow(T iv, T iw, int& err) {
    bool neg = false;
    if (iw == (T)0) return (T)1;
    if (iv != iv) return iv;
    if (iw != iw) return iv == (T)1 ? (T)1 : iw;
    if (iv == (T)0 && iw < (T)0) { err |= ERR_POW; return (T)0; }
    if (iv < (T)0) {
        if (iw != Floor(iw)) { err |= ERR_POW; return (T)0; }
        iv = -iv;
        neg = Fmod(Fabs(iw), (T)2) == (T)1;
    }
    if (iv == (T)1) return neg ? (T)-1 : (T)1;
    T r = Powc(iv, iw);
    return neg ? -r : r;
}
// expm1 and log1p (the converter's stable forms): the native functions, their results also on domain error
template <class T> PILOT_DEV T Expm1(T x) { return Expm1c(x); }
template <class T> PILOT_DEV T Log1p(T x, int& err) { return Log1pc(x); }
PILOT_DEV i64 IPow(i64 a, i64 b, int& err) {
    if (b < 0) { err |= ERR_POW; return 0; }
    i64 r = 1;
    while (b > 0) { if (b & 1) r *= a; a *= a; b >>= 1; }
    return r;
}
template <class T> PILOT_DEV T MaxF(T a, T b) { return b > a ? b : a; }
template <class T> PILOT_DEV T MinF(T a, T b) { return b < a ? b : a; }
PILOT_DEV i64 MaxI(i64 a, i64 b) { return b > a ? b : a; }
PILOT_DEV i64 MinI(i64 a, i64 b) { return b < a ? b : a; }
PILOT_DEV double Abs(double x) { return fabs(x); }   PILOT_DEV float Abs(float x) { return fabsf(x); }
PILOT_DEV i64 Abs(i64 x) { return x < 0 ? -x : x; }
PILOT_DEV i64 Ix(i64 i, i64 n, int& err) {
    if (i < 0) i += n;
    if (i < 0 || i >= n) { err |= ERR_INDEX; return 0; }
    return i;
}
PILOT_DEV i64 Hist(i64 t, i64 tt, i64 D, i64 M, int& err) {
    if (tt < 0 || tt > t || t - tt > D) { err |= ERR_HIST; return 0; }
    return tt & M;
}
PILOT_DEV void Raise(int& err, int& cell, int id) {
    err |= ERR_RAISE;
    if (cell == 0) cell = id;
}
// Python round(x, n) without text: the exact value x * 10^n = p + e (e from fma, exact), rounded half to even,
// then divided by 10^n, which IEEE division rounds correctly, as Python's strtod of the decimal does.
// Exact for 0 <= n <= 22 (10^n exact) and |x * 10^n| < 2^52; outside that, a flag.
// round(x, n). Default: native rounding of the scaled value, half to even (rint) on x * 10^n, divided back
// (BACKEND-SPEC section 6a). -DPILOT_EXACT_ROUND: Python's exact decimal rounding (the product's error by FMA).
#ifndef PILOT_EXACT_ROUND
PILOT_DEV double RoundNd(double x, i64 n, int& err) {
    if (x != x || x - x != 0.0) return x;
    if (n < 0 || n > 22) { err |= ERR_ROUND; return x; }
    double P = 1.0;
    for (i64 k = 0; k < n; ++k) P *= 10.0;
    double p = x * P;
    if (fabs(p) >= 4503599627370496.0) return x;
    return rint(p) / P;
}
#else
PILOT_DEV double RoundNd(double x, i64 n, int& err) {
    if (x != x || x - x != 0.0) return x;
    if (n < 0 || n > 22) { err |= ERR_ROUND; return x; }
    double P = 1.0;
    for (i64 k = 0; k < n; ++k) P *= 10.0;
    double p = x * P, e = fma(x, P, -p);
    if (fabs(p) >= 4503599627370496.0) { err |= ERR_ROUND; return x; }
    double f = floor(p), d = p - f, q;
    if (d > 0.5) q = f + 1.0;
    else if (d < 0.5) q = f;
    else q = e > 0.0 ? f + 1.0 : e < 0.0 ? f : (fmod(f, 2.0) != 0.0 ? f + 1.0 : f);
    return q / P;
}
#endif
template <class T> PILOT_DEV T RoundN(T x, i64 n, int& err) { return (T)RoundNd((double)x, n, err); }
#ifndef PILOT_EXACT_ROUND
// the f32 build rounds in its own precision (BACKEND-SPEC section 2a): rint(x * 10^n) / 10^n in binary32
PILOT_DEV float RoundN(float x, i64 n, int& err) {     // an overload: preferred to the template for float
    if (x != x || x - x != 0.0f) return x;
    if (n < 0 || n > 38) { err |= ERR_ROUND; return x; }
    float P = 1.0f;
    for (i64 k = 0; k < n; ++k) P *= 10.0f;
    return rintf(x * P) / P;
}
#endif
template <class T> PILOT_DEV i64 RoundI(T x, int& err) {
    if (x != x || x - x != (T)0) { err |= ERR_ROUND; return 0; }
    T f = Floor(x), d = x - f;
    if (d > (T)0.5 || (d == (T)0.5 && Fmod(f, (T)2) != (T)0)) f += (T)1;
    return (i64)f;
}
}  // namespace Py
#endif
