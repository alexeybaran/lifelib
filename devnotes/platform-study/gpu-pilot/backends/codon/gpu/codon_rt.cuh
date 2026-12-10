// Codon back end additions to py.cuh (hand-written): round(x, n) with the platform's own arithmetic, as the
// Codon loop form computes it (owner's rule: no exact decimal emulation, no FMA): x * 10^n rounded to the
// nearest integer, ties to even, divided by 10^n, in binary64.
#ifndef CODON_RT_CUH
#define CODON_RT_CUH
PILOT_DEV double RoundNdc(double x, i64 n, int& err) {
    if (x != x || x - x != 0.0) return x;
    if (n < 0) { err |= Py::ERR_ROUND; return x; }
    if (n > 22) return x;
    double P = 1.0;
    for (i64 k = 0; k < n; ++k) P *= 10.0;
    double p = x * P;
    double f = floor(p), d = p - f;
    if (d > 0.5 || (d == 0.5 && fmod(f, 2.0) != 0.0)) f += 1.0;
    return f / P;
}
// exp(x) - 1 and log(1 + x) without cancellation (schedule nodes expm1, log1p): CUDA's expm1 / log1p (expm1f /
// log1pf in binary32) on the device; the C library's in the CPU shim
namespace Py {
PILOT_DEV double Expm1(double x) { return expm1(x); }   PILOT_DEV float Expm1(float x) { return expm1f(x); }
// log1p, spec 6 (as corrected): the library's result, no flag (log1p(-1) = -inf, log1p(x < -1) = NaN)
PILOT_DEV double Log1p(double x, int& err) { (void)err; return log1p(x); }
PILOT_DEV float Log1p(float x, int& err) { (void)err; return log1pf(x); }
// round(x): nearest integer, ties to even (native rint in x's precision); NaN/inf: ROUND, 0
PILOT_DEV i64 RoundIn(double x, int& err) {
    if (x != x || x - x != 0.0) { err |= ERR_ROUND; return 0; }
    double r = rint(x);
    if (r >= 9.223372036854775807e18) return (i64)9223372036854775807LL;
    if (r <= -9.223372036854775808e18) return (i64)(-9223372036854775807LL - 1);
    return (i64)r;
}
PILOT_DEV i64 RoundIn(float x, int& err) {
    if (x != x || x - x != 0.0f) { err |= ERR_ROUND; return 0; }
    return RoundIn((double)rintf(x), err);
}
}
// round(x, n) in binary32 (coordinator, item 5b): rintf(x * 10^n) / 10^n, ties to even
PILOT_DEV float RoundNf(float x, i64 n, int& err) {
    if (x != x || x - x != 0.0f) return x;
    if (n < 0) { err |= Py::ERR_ROUND; return x; }
    if (n > 22) return x;
    float P = 1.0f;
    for (i64 k = 0; k < n; ++k) P *= 10.0f;
    return rintf(x * P) / P;
}
#endif
