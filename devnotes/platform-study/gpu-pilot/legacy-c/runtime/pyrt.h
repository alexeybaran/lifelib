/* pyrt.h: the Python semantics the generated code relies on (hand-written once, model independent).
 * Compiled unchanged as C (gcc, cl.exe) and as CUDA C (NVRTC): PILOT_DEV is defined by the driver that includes
 * this text (static inline for C, __device__ __forceinline__ for CUDA). No headers are included here, so that
 * NVRTC needs none; the C drivers include <math.h> before it. */
#ifndef PILOT_DEV
#define PILOT_DEV static inline
#endif
typedef long long i64;
/* NaN and infinity literals without a header and without a constant division by zero (which MSVC rejects) */
#ifdef __CUDACC_RTC__
#define PILOT_NAN __longlong_as_double(0x7ff8000000000000LL)
#define PILOT_INF __longlong_as_double(0x7ff0000000000000LL)
#else
#define PILOT_NAN NAN
#define PILOT_INF HUGE_VAL
#endif

#define ERR_INDEX   1    /* table index out of range              */
#define ERR_DIV0    2    /* division or modulo by zero            */
#define ERR_POW     4    /* 0.0 ** negative, negative ** fraction */
#define ERR_RAISE   8    /* the formula raised                    */
#define ERR_HIST   16    /* history read outside the kept window  */
#define ERR_HORIZON 32   /* horizon above the driver's month cap  */

/* Python // and % on integers: floor division, remainder with the sign of the divisor */
PILOT_DEV i64 py_floordiv_i(i64 a, i64 b, int* err) {
    if (b == 0) { *err |= ERR_DIV0; return 0; }
    i64 q = a / b;
    if ((a % b != 0) && ((a < 0) != (b < 0))) q -= 1;
    return q;
}
PILOT_DEV i64 py_mod_i(i64 a, i64 b, int* err) {
    if (b == 0) { *err |= ERR_DIV0; return 0; }
    i64 r = a % b;
    if (r != 0 && ((r < 0) != (b < 0))) r += b;
    return r;
}
/* Python / on floats */
PILOT_DEV double py_div_f(double a, double b, int* err) {
    if (b == 0.0) { *err |= ERR_DIV0; return 0.0; }
    return a / b;
}
/* Python % and // on floats (CPython float_rem and float_floor_div) */
PILOT_DEV double py_mod_f(double vx, double wx, int* err) {
    if (wx == 0.0) { *err |= ERR_DIV0; return 0.0; }
    double mod = fmod(vx, wx);
    if (mod != 0.0) { if ((wx < 0) != (mod < 0)) mod += wx; }
    else mod = copysign(0.0, wx);
    return mod;
}
PILOT_DEV double py_floordiv_f(double vx, double wx, int* err) {
    if (wx == 0.0) { *err |= ERR_DIV0; return 0.0; }
    double mod = fmod(vx, wx), div = (vx - mod) / wx, fd;
    if (mod != 0.0) { if ((wx < 0) != (mod < 0)) { mod += wx; div -= 1.0; } }
    if (div != 0.0) { fd = floor(div); if (div - fd > 0.5) fd += 1.0; }
    else fd = copysign(0.0, vx / wx);
    return fd;
}
/* Python ** on floats (CPython float_pow: the C library's pow after Python's own special cases) */
PILOT_DEV double py_pow(double iv, double iw, int* err) {
    int neg = 0;
    if (iw == 0.0) return 1.0;
    if (iv != iv) return iv;
    if (iw != iw) return iv == 1.0 ? 1.0 : iw;
    if (iv == 0.0 && iw < 0.0) { *err |= ERR_POW; return 0.0; }
    if (iv < 0.0) {
        if (iw != floor(iw)) { *err |= ERR_POW; return 0.0; }
        iv = -iv;
        neg = (fmod(fabs(iw), 2.0) == 1.0);
    }
    if (iv == 1.0) return neg ? -1.0 : 1.0;
    double r = pow(iv, iw);
    return neg ? -r : r;
}
PILOT_DEV i64 py_ipow(i64 a, i64 b, int* err) {
    if (b < 0) { *err |= ERR_POW; return 0; }
    i64 r = 1;
    while (b > 0) { if (b & 1) r *= a; a *= a; b >>= 1; }
    return r;
}
/* Python max(a, b) / min(a, b): the first argument unless the second is strictly greater / smaller */
PILOT_DEV double py_max_f(double a, double b) { return (b > a) ? b : a; }
PILOT_DEV double py_min_f(double a, double b) { return (b < a) ? b : a; }
PILOT_DEV i64 py_max_i(i64 a, i64 b) { return (b > a) ? b : a; }
PILOT_DEV i64 py_min_i(i64 a, i64 b) { return (b < a) ? b : a; }
PILOT_DEV double py_abs_f(double a) { return fabs(a); }
PILOT_DEV i64 py_abs_i(i64 a) { return a < 0 ? -a : a; }
/* table index with Python's negative-index rule, checked */
PILOT_DEV i64 py_ix(i64 i, i64 n, int* err) {
    if (i < 0) i += n;
    if (i < 0 || i >= n) { *err |= ERR_INDEX; return 0; }
    return i;
}
/* slot of month tt in a ring of size M+1 kept for look-backs of at most D months, read in month t */
PILOT_DEV i64 py_hist(i64 t, i64 tt, i64 D, i64 M, int* err) {
    if (tt < 0 || tt > t || t - tt > D) { *err |= ERR_HIST; return 0; }
    return tt & M;
}
/* Python round(x, n) on a float, n >= 0: the decimal value of x correctly rounded to n places (CPython uses
 * dtoa mode 3, then strtod), here printf's correctly rounded %.*f, then strtod. Not on the GPU (no stdio). */
#define ERR_ROUND  64    /* round() not available or n out of range */
PILOT_DEV double py_round_n(double x, i64 n, int* err) {
#ifdef __CUDACC_RTC__
    *err |= ERR_ROUND; return x;
#else
    char buf[400];
    if (x != x || x - x != 0.0 || n > 323) return x;       /* nan, inf, or more places than a double has */
    if (n < 0) { *err |= ERR_ROUND; return x; }
    snprintf(buf, sizeof buf, "%.*f", (int)n, x);
    return strtod(buf, 0);
#endif
}
/* Python round(x): nearest integer, ties to even */
PILOT_DEV i64 py_round_i(double x, int* err) {
    double f = floor(x), d = x - f;
    if (x != x || x - x != 0.0) { *err |= ERR_ROUND; return 0; }
    if (d > 0.5 || (d == 0.5 && fmod(f, 2.0) != 0.0)) f += 1.0;
    return (i64)f;
}
PILOT_DEV void py_raise(int* err, int* cell, int id) {
    *err |= ERR_RAISE;
    if (*cell == 0) *cell = id;
}
