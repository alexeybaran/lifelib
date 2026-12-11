# Runtime of the Mojo back end: the built-ins of BACKEND-SPEC sections 6-7, shared by the CPU loop form, the GPU
# kernel and the kernel's CPU execution. Everything here compiles for the host and for NVPTX (sm_86).
#
# pow: CPython's float_pow special cases, then a core. The core is the C library's pow/powf when the build defines
# POW_LIBM (the CPU loop form), and otherwise `pow_dd` below, an accurate pow written in Mojo (double-double log and
# exp, no FMA), because Mojo's own `**` is not accurate enough (measured: 2.8e-10 relative in f64, 2e-5 in f32
# against glibc) and Mojo 1.2 / MAX 26.7 does not link libdevice (`__nv_pow` stays an unresolved extern in the PTX).
# float32 pow on that route = float32(pow_dd(float64(a), float64(b))).
from std.ffi import external_call
from std.sys import is_defined, is_gpu
from std.sys._assembly import inlined_assembly
from std.math import floor, copysign, fma
from std.memory import bitcast

comptime INDEX: Int64 = 1
comptime DIV0: Int64 = 2
comptime POW: Int64 = 4
comptime RAISE: Int64 = 8
comptime HIST: Int64 = 16
comptime HORIZON: Int64 = 32
comptime ROUND: Int64 = 64


@fieldwise_init
struct Dat(Copyable, Movable):
    """The book's data: float64, float32 and int64 buffers (layout generated per model and precision), R rows."""
    var d: UnsafePointer[Float64, MutUntrackedOrigin]
    var s: UnsafePointer[Float32, MutUntrackedOrigin]
    var i: UnsafePointer[Int64, MutUntrackedOrigin]
    var R: Int


@always_inline
def finite[dt: DType](x: Scalar[dt]) -> Bool:
    return (x - x) == Scalar[dt](0)


@always_inline
def f2i[dt: DType](x: Scalar[dt]) -> Int64:
    """float -> i64: truncation toward zero; NaN -> 0; out of range saturates."""
    if x != x:
        return 0
    if x >= Scalar[dt](9.223372036854775807e18):
        return Int64.MAX
    if x <= Scalar[dt](-9.223372036854775808e18):
        return Int64.MIN
    return Int64(x)


@always_inline
def b2f[dt: DType](b: Bool) -> Scalar[dt]:
    return Scalar[dt](1) if b else Scalar[dt](0)


@always_inline
def b2i(b: Bool) -> Int64:
    return Int64(1) if b else Int64(0)


@always_inline
def mx[dt: DType](a: Scalar[dt], b: Scalar[dt]) -> Scalar[dt]:
    return b if b > a else a


@always_inline
def mn[dt: DType](a: Scalar[dt], b: Scalar[dt]) -> Scalar[dt]:
    return b if b < a else a


@always_inline
def ixc(mut err: Int64, i: Int64, s: Int) -> Int:
    """Python indexing (a negative index counts from the end); out of range: INDEX, element 0. One unsigned compare
    covers both ends (speed round)."""
    var k = Int(i)
    k += s if k < 0 else 0
    if UInt(k) >= UInt(s):
        err |= INDEX
        return 0
    return k


@always_inline
def div_c[dt: DType](mut err: Int64, a: Scalar[dt], b: Scalar[dt]) -> Scalar[dt]:
    if b == Scalar[dt](0):
        err |= DIV0
        return Scalar[dt](0)
    return a / b


@always_inline
def fdiv_i(mut err: Int64, a: Int64, b: Int64) -> Int64:
    """Floor division (Mojo's Int64 `//` floors, as Python's)."""
    if b == 0:
        err |= DIV0
        return 0
    return a // b


@always_inline
def mod_i(mut err: Int64, a: Int64, b: Int64) -> Int64:
    """Remainder with the sign of b (Mojo's Int64 `%`, as Python's)."""
    if b == 0:
        err |= DIV0
        return 0
    return a % b


@always_inline
def ipow(mut err: Int64, a0: Int64, b0: Int64) -> Int64:
    if b0 < 0:
        err |= POW
        return 0
    var r: Int64 = 1
    var a = a0
    var b = b0
    while b > 0:
        if (b & 1) != 0:
            r = r * a
        a = a * a
        b >>= 1
    return r


# ------------------------------------------------------------------------------------------------ fmod, // and %
@always_inline
def fmod_x[dt: DType](a: Scalar[dt], b: Scalar[dt]) -> Scalar[dt]:
    """C fmod for finite a and b != 0, exact: repeated exact subtraction of b scaled by powers of two."""
    var r = abs(a)
    var y = abs(b)
    if r < y:
        return a
    while r >= y:
        var t = y
        while t * Scalar[dt](2) <= r and finite(t * Scalar[dt](2)):
            t = t * Scalar[dt](2)
        r = r - t
    return copysign(r, a)


@always_inline
def fdiv_f[dt: DType](mut err: Int64, vx: Scalar[dt], wx: Scalar[dt]) -> Scalar[dt]:
    """CPython float_floor_div."""
    if wx == Scalar[dt](0):
        err |= DIV0
        return Scalar[dt](0)
    if not finite(vx) or not finite(wx):
        return floor(vx / wx)
    var md = fmod_x(vx, wx)
    var dv = (vx - md) / wx
    if md != Scalar[dt](0):
        if (wx < Scalar[dt](0)) != (md < Scalar[dt](0)):
            md = md + wx
            dv = dv - Scalar[dt](1)
    var fd: Scalar[dt]
    if dv != Scalar[dt](0):
        fd = floor(dv)
        if dv - fd > Scalar[dt](0.5):
            fd = fd + Scalar[dt](1)
    else:
        fd = copysign(Scalar[dt](0), vx / wx)
    return fd


@always_inline
def mod_f[dt: DType](mut err: Int64, vx: Scalar[dt], wx: Scalar[dt]) -> Scalar[dt]:
    """CPython float_rem."""
    if wx == Scalar[dt](0):
        err |= DIV0
        return Scalar[dt](0)
    if not finite(vx) or not finite(wx):
        return vx - wx * floor(vx / wx)
    var md = fmod_x(vx, wx)
    if md != Scalar[dt](0):
        if (wx < Scalar[dt](0)) != (md < Scalar[dt](0)):
            md = md + wx
    else:
        md = copysign(Scalar[dt](0), wx)
    return md


# ------------------------------------------------------------------------------------------------ pow
@always_inline
def _two_sum(a: Float64, b: Float64) -> Tuple[Float64, Float64]:
    var s = a + b
    var bb = s - a
    var e = (a - (s - bb)) + (b - bb)
    return (s, e)


@always_inline
def _fast_two_sum(a: Float64, b: Float64) -> Tuple[Float64, Float64]:
    var s = a + b
    var e = b - (s - a)
    return (s, e)


@always_inline
def _split(a: Float64) -> Tuple[Float64, Float64]:
    var c = 134217729.0 * a
    var hi = c - (c - a)
    return (hi, a - hi)


@always_inline
def _two_prod(a: Float64, b: Float64) -> Tuple[Float64, Float64]:
    """a * b = p + e exactly: the error term from one fused multiply-add (speed round; Dekker's split before).
    -D MATH_NOFUSE (PILOT_GPU_MATHGUARD=1): on the device p is an explicit mul.rn, which neither LLVM nor ptxas fuses
    into a later add, so every use of p sees the rounded product the error term belongs to."""
    var p = _mul_rn(a, b)
    return (p, fma(a, b, -p))


@always_inline
def _mul_rn(a: Float64, b: Float64) -> Float64:
    comptime if is_defined["MATH_NOFUSE"]() and is_gpu():
        return inlined_assembly["mul.rn.f64 $0, $1, $2;", Float64, constraints="=d,d,d", has_side_effect=False](a, b)
    else:
        return a * b


@always_inline
def _mul_rn32(a: Float32, b: Float32) -> Float32:
    comptime if is_defined["MATH_NOFUSE"]() and is_gpu():
        return inlined_assembly["mul.rn.f32 $0, $1, $2;", Float32, constraints="=f,f,f", has_side_effect=False](a, b)
    else:
        return a * b


@always_inline
def _pow2(n: Int) -> Float64:
    """2**n for -1022 <= n <= 1023."""
    return bitcast[DType.float64](UInt64(n + 1023) << 52)


comptime LN2_HI: Float64 = 6.93147180369123816490e-01
comptime LN2_LO: Float64 = 1.90821492927058770002e-10
comptime INV_LN2: Float64 = 1.44269504088896338700e00


def pow_dd(x0: Float64, y: Float64) -> Float64:
    """x ** y for x > 0 (x != 1, y != 0, neither NaN): log(x) and y*log(x) in double-double, then exp. About one
    unit in the last place; no FMA (the build disables contraction)."""
    if not finite(x0) or not finite(y):
        if not finite(x0):
            return x0 if y > 0.0 else 0.0
        if y > 0.0:
            return y if x0 > 1.0 else 0.0
        return 0.0 if x0 > 1.0 else -y
    if x0 == 0.0:
        return 0.0
    if y == 1.0:
        return x0
    var x = x0
    var k = 0
    if x < 2.2250738585072014e-308:
        x = x * 18014398509481984.0
        k = -54
    var bits = bitcast[DType.uint64](x)
    k += Int((bits >> 52) & 0x7FF) - 1023
    var m = bitcast[DType.float64]((bits & 0xFFFFFFFFFFFFF) | 0x3FF0000000000000)
    if m > 1.4142135623730951:
        m = m * 0.5
        k += 1
    # log(m) = 2 atanh(s), s = (m - 1) / (m + 1), |s| <= 0.1716
    var f = m - 1.0
    var a = _two_sum(m, 1.0)
    var s_hi = f / a[0]
    var p = _two_prod(s_hi, a[0])
    var s_lo = (((f - p[0]) - p[1]) - s_hi * a[1]) / a[0]
    var z = s_hi * s_hi
    var P = 0.08                                          # 2 / 25
    P = P * z + 0.08695652173913043                       # 2 / 23
    P = P * z + 0.09523809523809523                       # 2 / 21
    P = P * z + 0.10526315789473684                       # 2 / 19
    P = P * z + 0.11764705882352941                       # 2 / 17
    P = P * z + 0.13333333333333333                       # 2 / 15
    P = P * z + 0.15384615384615385                       # 2 / 13
    P = P * z + 0.18181818181818182                       # 2 / 11
    P = P * z + 0.2222222222222222                        # 2 / 9
    P = P * z + 0.2857142857142857                        # 2 / 7
    P = P * z + 0.4                                       # 2 / 5
    P = P * z + 0.6666666666666666                        # 2 / 3
    var tail = s_hi * z * P
    var lm = _fast_two_sum(2.0 * s_hi, 2.0 * s_lo + tail)
    # L = k ln2 + log(m)
    var kf = Float64(k)
    var L = _two_sum(kf * LN2_HI, lm[0])
    var L2 = _fast_two_sum(L[0], L[1] + (lm[1] + kf * LN2_LO))
    # w = y * L
    var w = _two_prod(y, L2[0])
    var W = _fast_two_sum(w[0], w[1] + y * L2[1])
    if W[0] > 709.782712893384:
        return Float64(1e308) * 10.0
    if W[0] < -745.2:
        return 0.0
    # exp(W) = 2**n exp(r)
    var nf = floor(W[0] * INV_LN2 + 0.5)
    var r_hi = W[0] - nf * LN2_HI
    var r_lo = W[1] - nf * LN2_LO
    var r2 = _fast_two_sum(r_hi, r_lo)
    var r = r2[0]
    var rl = r2[1]
    var Q = 1.6059043836821613e-10                         # 1 / 13!
    Q = Q * r + 2.08767569878681e-09                       # 1 / 12!
    Q = Q * r + 2.505210838544172e-08                      # 1 / 11!
    Q = Q * r + 2.755731922398589e-07                      # 1 / 10!
    Q = Q * r + 2.7557319223985893e-06                     # 1 / 9!
    Q = Q * r + 2.48015873015873e-05                       # 1 / 8!
    Q = Q * r + 0.0001984126984126984                      # 1 / 7!
    Q = Q * r + 0.001388888888888889                       # 1 / 6!
    Q = Q * r + 0.008333333333333333                       # 1 / 5!
    Q = Q * r + 0.041666666666666664                       # 1 / 4!
    Q = Q * r + 0.16666666666666666                        # 1 / 3!
    Q = Q * r + 0.5                                        # 1 / 2!
    var rest = r * r * Q + rl * (1.0 + r)
    var e1 = _two_sum(1.0, r)
    var ex = e1[0] + (e1[1] + rest)
    var n = Int(nf)
    if n > 1023:
        return ex * _pow2(n - 1) * 2.0
    if n < -1022:
        return ex * _pow2(n + 600) * _pow2(-600)
    return ex * _pow2(n)


def pow_r(x0: Float64, y: Float64) -> Float32:
    """float32 x ** y for x > 0 (x != 1, y != 0, neither NaN), computed in plain float64 (no double-double):
    log(m) by the atanh series to z**6, exp by a degree-11 polynomial; relative error about 1e-15 before the one
    rounding to float32. About a third of pow_dd's float64 work: the float32 GPU route's pow."""
    if not finite(x0) or not finite(y) or x0 == 0.0 or x0 < 2.2250738585072014e-308:
        return Float32(pow_dd(x0, y))
    if y == 1.0:
        return Float32(x0)
    var bits = bitcast[DType.uint64](x0)
    var k = Int((bits >> 52) & 0x7FF) - 1023
    var m = bitcast[DType.float64]((bits & 0xFFFFFFFFFFFFF) | 0x3FF0000000000000)
    if m > 1.4142135623730951:
        m = m * 0.5
        k += 1
    var s = (m - 1.0) / (m + 1.0)
    var z = s * s
    var P = 0.15384615384615385                           # 2 / 13
    P = P * z + 0.18181818181818182                       # 2 / 11
    P = P * z + 0.2222222222222222                        # 2 / 9
    P = P * z + 0.2857142857142857                        # 2 / 7
    P = P * z + 0.4                                       # 2 / 5
    P = P * z + 0.6666666666666666                        # 2 / 3
    var lm = 2.0 * s + s * z * P
    var w = y * (Float64(k) * 0.6931471805599453 + lm)
    if w > 88.8:
        return Float32(1e38) * 10.0
    if w < -104.0:
        return Float32(0.0)
    var nf = floor(w * INV_LN2 + 0.5)
    var r = (w - nf * LN2_HI) - nf * LN2_LO
    var Q = 2.505210838544172e-08                          # 1 / 11!
    Q = Q * r + 2.755731922398589e-07
    Q = Q * r + 2.7557319223985893e-06
    Q = Q * r + 2.48015873015873e-05
    Q = Q * r + 0.0001984126984126984
    Q = Q * r + 0.001388888888888889
    Q = Q * r + 0.008333333333333333
    Q = Q * r + 0.041666666666666664
    Q = Q * r + 0.16666666666666666
    Q = Q * r + 0.5
    var ex = 1.0 + (r + r * r * Q)
    return Float32(ex * _pow2(Int(nf)))


@always_inline
def pow_core[dt: DType](a: Scalar[dt], b: Scalar[dt]) -> Scalar[dt]:
    comptime if is_defined["POW_LIBM"]():
        comptime if dt == DType.float64:
            return Scalar[dt](external_call["pow", Float64](Float64(a), Float64(b)))
        else:
            return Scalar[dt](external_call["powf", Float32](Float32(a), Float32(b)))
    else:
        comptime if dt == DType.float32:
            return Scalar[dt](powf_ff(Float32(a), Float32(b)))
        else:
            return Scalar[dt](pow_dd(Float64(a), Float64(b)))


@always_inline
def py_pow[dt: DType](mut err: Int64, iv0: Scalar[dt], iw: Scalar[dt]) -> Scalar[dt]:
    """CPython float_pow: its special cases, then the core."""
    # the common case first (speed round): a positive base other than 1 and a non-zero, non-NaN exponent go to the
    # core directly; every other case takes the special cases below, in CPython's order (same results)
    if iv0 > Scalar[dt](0) and iv0 != Scalar[dt](1) and iw != Scalar[dt](0) and iw == iw:
        return pow_core(iv0, iw)
    if iw == Scalar[dt](0):
        return Scalar[dt](1)
    if iv0 != iv0:
        return iv0
    if iw != iw:
        return Scalar[dt](1) if iv0 == Scalar[dt](1) else iw
    if iv0 == Scalar[dt](0) and iw < Scalar[dt](0):
        err |= POW
        return Scalar[dt](0)
    var iv = iv0
    var neg = False
    if iv < Scalar[dt](0):
        if iw != floor(iw):
            err |= POW
            return Scalar[dt](0)
        iv = -iv
        var h = abs(iw) * Scalar[dt](0.5)
        neg = floor(h) != h
    if iv == Scalar[dt](1):
        return Scalar[dt](-1) if neg else Scalar[dt](1)
    var r = pow_core(iv, iw)
    return -r if neg else r


# ------------------------------------------------------------------------------------------------ rounding
@always_inline
def roundeven[dt: DType](y: Scalar[dt]) -> Scalar[dt]:
    var f = floor(y)
    var d = y - f
    if d > Scalar[dt](0.5):
        return f + Scalar[dt](1)
    if d < Scalar[dt](0.5):
        return f
    var h = f * Scalar[dt](0.5)
    return f if floor(h) == h else f + Scalar[dt](1)


@always_inline
def round_n(mut err: Int64, x: Float64, n: Int64) -> Float64:
    """Python's round(x, n): x * 10**n (10**n exact for n <= 22) rounded half to even, a tie decided by the exact
    residual of the product (Dekker), then divided by 10**n: the same result as CPython's decimal rounding there."""
    if not finite(x) or n > 323:
        return x
    if n < 0:
        err |= ROUND
        return x
    if n > 22:
        return x
    var p: Float64 = 1.0
    for _ in range(Int(n)):
        p = p * 10.0
    var yp = _two_prod(x, p)
    var y = yp[0]
    if abs(y) >= 4503599627370496.0:
        return x
    var f = floor(y)
    var d = y - f
    var r: Float64
    if d > 0.5:
        r = f + 1.0
    elif d < 0.5:
        r = f
    elif yp[1] > 0.0:
        r = f + 1.0
    elif yp[1] < 0.0:
        r = f
    else:
        var h = f * 0.5
        r = f if floor(h) == h else f + 1.0
    return r / p


@always_inline
def round_i(mut err: Int64, x: Float64) -> Int64:
    if not finite(x):
        err |= ROUND
        return 0
    return f2i(roundeven(x))


# Rounding in the build's own precision (BACKEND-SPEC 2a, lifelib a01b7a0). binary64: round_n / round_i above.
# binary32: rint(x * 10**n) / 10**n in float32 (10**n in float32: pow10_32), half to even; the integer round as rint
# of the float32 value. -D ROUND64 (diagnostic only, not the rule) restores the binary64 forms.
@always_inline
def round_nb[dt: DType](mut err: Int64, x: Scalar[dt], n: Int64) -> Scalar[dt]:
    comptime if dt == DType.float64 or is_defined["ROUND64"]():
        return Scalar[dt](round_n(err, Float64(x), n))
    else:
        if not finite(x) or n > 38:
            return x
        if n < 0:
            err |= ROUND
            return x
        var p = Scalar[dt](pow10_32(n))
        var y = x * p
        return roundeven(y) / p                       # rint(x * 10**n) / 10**n, as the reference interpreter


@always_inline
def round_ib[dt: DType](mut err: Int64, x: Scalar[dt]) -> Int64:
    comptime if dt == DType.float64 or is_defined["ROUND64"]():
        return round_i(err, Float64(x))
    else:
        if not finite(x):
            err |= ROUND
            return 0
        return f2i(roundeven(x))


@always_inline
def pow10_32(n: Int64) -> Float32:
    """10**n in float32 for 0 <= n <= 38: exact to n = 10 (10**10 = 5**10 * 2**10, 5**10 < 2**24), then the literal
    rounded once at compile time; no binary64 in the code."""
    if n <= 10:
        var p: Float32 = 1
        for _ in range(Int(n)):
            p = p * Float32(10)
        return p
    if n == 11:
        return Float32(1e11)
    if n == 12:
        return Float32(1e12)
    if n == 13:
        return Float32(1e13)
    if n == 14:
        return Float32(1e14)
    if n == 15:
        return Float32(1e15)
    if n == 16:
        return Float32(1e16)
    if n == 17:
        return Float32(1e17)
    if n == 18:
        return Float32(1e18)
    if n == 19:
        return Float32(1e19)
    if n == 20:
        return Float32(1e20)
    if n == 21:
        return Float32(1e21)
    if n == 22:
        return Float32(1e22)
    if n == 23:
        return Float32(1e23)
    if n == 24:
        return Float32(1e24)
    if n == 25:
        return Float32(1e25)
    if n == 26:
        return Float32(1e26)
    if n == 27:
        return Float32(1e27)
    if n == 28:
        return Float32(1e28)
    if n == 29:
        return Float32(1e29)
    if n == 30:
        return Float32(1e30)
    if n == 31:
        return Float32(1e31)
    if n == 32:
        return Float32(1e32)
    if n == 33:
        return Float32(1e33)
    if n == 34:
        return Float32(1e34)
    if n == 35:
        return Float32(1e35)
    if n == 36:
        return Float32(1e36)
    if n == 37:
        return Float32(1e37)
    if n == 38:
        return Float32(1e38)
    return Float32(1e38)


@always_inline
def inf_64() -> Float64:
    return Float64(1e308) * 10.0


@always_inline
def inf_32() -> Float32:
    return Float32(1e38) * 10.0


@always_inline
def nan_64() -> Float64:
    return inf_64() - inf_64()


@always_inline
def nan_32() -> Float32:
    return inf_32() - inf_32()


# ------------------------------------------------------------------------------------------------ expm1, log1p
# The stable forms the converter writes for cancellation-prone shapes. CPU loop form (POW_LIBM): the C library's
# expm1/log1p (expm1f/log1pf in binary32). GPU form and its CPU execution: the Mojo code below (double-double, no FMA;
# binary32 = binary64 result rounded once), the same on CPU and GPU, never exp(x) - 1 or log(1 + x).


def _log_dd(u: Float64) -> Tuple[Float64, Float64]:
    """log(u) for finite u > 0 as a double-double (hi, lo), relative error about 2**-70 (pow_dd's method)."""
    var x = u
    var k = 0
    if x < 2.2250738585072014e-308:
        x = x * 18014398509481984.0
        k = -54
    var bits = bitcast[DType.uint64](x)
    k += Int((bits >> 52) & 0x7FF) - 1023
    var m = bitcast[DType.float64]((bits & 0xFFFFFFFFFFFFF) | 0x3FF0000000000000)
    if m > 1.4142135623730951:
        m = m * 0.5
        k += 1
    var f = m - 1.0
    var a = _two_sum(m, 1.0)
    var s_hi = f / a[0]
    var p = _two_prod(s_hi, a[0])
    var s_lo = (((f - p[0]) - p[1]) - s_hi * a[1]) / a[0]
    var z = s_hi * s_hi
    var P = 0.08
    P = P * z + 0.08695652173913043
    P = P * z + 0.09523809523809523
    P = P * z + 0.10526315789473684
    P = P * z + 0.11764705882352941
    P = P * z + 0.13333333333333333
    P = P * z + 0.15384615384615385
    P = P * z + 0.18181818181818182
    P = P * z + 0.2222222222222222
    P = P * z + 0.2857142857142857
    P = P * z + 0.4
    P = P * z + 0.6666666666666666
    var tail = s_hi * z * P
    var lm = _fast_two_sum(2.0 * s_hi, 2.0 * s_lo + tail)
    var kf = Float64(k)
    var L = _two_sum(kf * LN2_HI, lm[0])
    return _fast_two_sum(L[0], L[1] + (lm[1] + kf * LN2_LO))


def log1p_dd(x: Float64) -> Float64:
    """log(1 + x): x and 1 + x carried exactly (two-sum) into the double-double log; for 1 + x near 1 the
    correction lo / hi keeps the bits that 1 + x lost."""
    if x != x:
        return x
    if x == -1.0:
        return -inf_64()
    if x < -1.0:
        return nan_64()
    if not finite(x):
        return x
    if abs(x) < 1e-300:
        return x
    var u = _two_sum(1.0, x)                         # 1 + x = u0 + u1 exactly
    var L = _log_dd(u[0])
    # log(u0 + u1) = log(u0) + log(1 + u1/u0), and log(1 + e) = e - e*e/2 for |e| <= 2**-53
    var e = u[1] / u[0]
    var corr = e - 0.5 * e * e
    return L[0] + (L[1] + corr)


def expm1_dd(x: Float64) -> Float64:
    """exp(x) - 1 without cancellation: |x| <= 0.25 by the series x + x*x*Q(x), else exp(x) = 2**n exp(r) in
    double-double (pow_dd's exp) and the subtraction of 1 done on the double-double."""
    if x != x:
        return x
    if x > 709.782712893384:
        return inf_64()
    if x < -40.0:
        return -1.0
    if abs(x) <= 0.25:
        var Q = 1.6059043836821613e-10                     # 1/13!
        Q = Q * x + 2.08767569878681e-09
        Q = Q * x + 2.505210838544172e-08
        Q = Q * x + 2.755731922398589e-07
        Q = Q * x + 2.7557319223985893e-06
        Q = Q * x + 2.48015873015873e-05
        Q = Q * x + 0.0001984126984126984
        Q = Q * x + 0.001388888888888889
        Q = Q * x + 0.008333333333333333
        Q = Q * x + 0.041666666666666664
        Q = Q * x + 0.16666666666666666
        Q = Q * x + 0.5
        var x2 = _two_prod(x, x)
        var t = _two_prod(x2[0], Q)
        var tl = t[1] + x2[1] * Q
        var s = _two_sum(x, t[0])
        return s[0] + (s[1] + tl)
    var nf = floor(x * INV_LN2 + 0.5)
    var r_hi = x - nf * LN2_HI
    var r_lo = -(nf * LN2_LO)
    var r2 = _fast_two_sum(r_hi, r_lo)
    var r = r2[0]
    var rl = r2[1]
    var Q = 1.6059043836821613e-10
    Q = Q * r + 2.08767569878681e-09
    Q = Q * r + 2.505210838544172e-08
    Q = Q * r + 2.755731922398589e-07
    Q = Q * r + 2.7557319223985893e-06
    Q = Q * r + 2.48015873015873e-05
    Q = Q * r + 0.0001984126984126984
    Q = Q * r + 0.001388888888888889
    Q = Q * r + 0.008333333333333333
    Q = Q * r + 0.041666666666666664
    Q = Q * r + 0.16666666666666666
    Q = Q * r + 0.5
    # exp(r) = 1 + em, em = r + r*r*Q + rl*(1 + r) as a double-double
    var rr = _two_prod(r, r)
    var t = _two_prod(rr[0], Q)
    var em = _two_sum(r, t[0])
    var em_lo = em[1] + (t[1] + rr[1] * Q + rl * (1.0 + r))
    # exp(x) - 1 = 2**n (1 + em) - 1 = (2**n - 1) + 2**n em
    var n = Int(nf)
    var p2 = _pow2(n) if n >= -1022 and n <= 1023 else (_pow2(n - 1) * 2.0 if n > 1023 else 0.0)
    var a = _two_sum(p2 - 1.0, p2 * em[0])           # p2 - 1 is exact for -53 <= n <= 53
    return a[0] + (a[1] + p2 * em_lo)


@always_inline
def expm1_x[dt: DType](x: Scalar[dt]) -> Scalar[dt]:
    comptime if is_defined["POW_LIBM"]():
        comptime if dt == DType.float64:
            return Scalar[dt](external_call["expm1", Float64](Float64(x)))
        else:
            return Scalar[dt](external_call["expm1f", Float32](Float32(x)))
    else:
        comptime if dt == DType.float32:
            return Scalar[dt](expm1f_ff(Float32(x)))
        else:
            return Scalar[dt](expm1_dd(Float64(x)))


@always_inline
def log1p_x[dt: DType](x: Scalar[dt]) -> Scalar[dt]:
    """BACKEND-SPEC 6 (a01b7a0): the native result on domain error, no flag: x = -1 gives -infinity, x < -1 NaN
    (the C library's log1p/log1pf; log1p_dd and log1pf_ff return the same)."""
    comptime if is_defined["POW_LIBM"]():
        comptime if dt == DType.float64:
            return Scalar[dt](external_call["log1p", Float64](Float64(x)))
        else:
            return Scalar[dt](external_call["log1pf", Float32](Float32(x)))
    else:
        comptime if dt == DType.float32:
            return Scalar[dt](log1pf_ff(Float32(x)))
        else:
            return Scalar[dt](log1p_dd(Float64(x)))


# ------------------------------------------------------------------------------------------------ float32-only
# powf, expm1f, log1pf for the f32 build of the GPU form: float32 arithmetic only (no float64 instruction), with
# float-float pairs (Dekker, split 4097) where more bits are needed. About 1 ulp of float32 (measured against glibc
# in tools/acc_f32.mojo). The CPU loop form keeps the C library's powf/expm1f/log1pf.

comptime F32_LN2_HI: Float32 = 0.693145751953125           # 0x3f317200: 9 trailing zero bits, n * hi exact
comptime F32_LN2_LO: Float32 = 1.428606765330187e-06       # 0x35bfbe8e
comptime F32_INV_LN2: Float32 = 1.4426950216293335


@always_inline
def _ts32(a: Float32, b: Float32) -> Tuple[Float32, Float32]:
    var s = a + b
    var bb = s - a
    return (s, (a - (s - bb)) + (b - bb))


@always_inline
def _fts32(a: Float32, b: Float32) -> Tuple[Float32, Float32]:
    var s = a + b
    return (s, b - (s - a))


@always_inline
def _split32(a: Float32) -> Tuple[Float32, Float32]:
    var c = Float32(4097.0) * a
    var hi = c - (c - a)
    return (hi, a - hi)


@always_inline
def _tp32(a: Float32, b: Float32) -> Tuple[Float32, Float32]:
    var p = _mul_rn32(a, b)
    return (p, fma(a, b, -p))


@always_inline
def _pow2f(n: Int) -> Float32:
    """2**n for -126 <= n <= 127."""
    return bitcast[DType.float32](UInt32(n + 127) << 23)


def _logf_ff(u: Float32) -> Tuple[Float32, Float32]:
    """log(u) for finite u > 0 as a float-float pair, relative error about 2**-40."""
    var x = u
    var k = 0
    if x < Float32(1.1754943508222875e-38):
        x = x * Float32(16777216.0)
        k = -24
    var bits = bitcast[DType.uint32](x)
    k += Int((bits >> 23) & 0xFF) - 127
    var m = bitcast[DType.float32]((bits & 0x7FFFFF) | 0x3F800000)
    if m > Float32(1.4142135381698608):
        m = m * Float32(0.5)
        k += 1
    var f = m - Float32(1.0)
    var a = _ts32(m, Float32(1.0))
    var s_hi = f / a[0]
    var p = _tp32(s_hi, a[0])
    var s_lo = (((f - p[0]) - p[1]) - s_hi * a[1]) / a[0]
    var z = s_hi * s_hi
    var P = Float32(0.11764705882352941)            # 2/17
    P = P * z + Float32(0.13333333333333333)        # 2/15
    P = P * z + Float32(0.15384615384615385)        # 2/13
    P = P * z + Float32(0.18181818181818182)        # 2/11
    P = P * z + Float32(0.2222222222222222)         # 2/9
    P = P * z + Float32(0.2857142857142857)         # 2/7
    P = P * z + Float32(0.4)                        # 2/5
    # 2/3 z in float-float: the largest tail term carries more bits
    var t3 = _tp32(Float32(0.6666666865348816), z)
    var t3l = t3[1] + Float32(-1.9868215517249155e-08) * z
    var tail_hi = s_hi * (t3[0] + (t3l + z * z * P))
    var lm = _fts32(Float32(2.0) * s_hi, Float32(2.0) * s_lo + tail_hi)
    var kf = Float32(k)
    var kh = _tp32(kf, F32_LN2_HI)
    var L = _ts32(kh[0], lm[0])
    return _fts32(L[0], L[1] + (lm[1] + kh[1] + kf * F32_LN2_LO))


def _expf_ff(w_hi: Float32, w_lo: Float32) -> Float32:
    """exp(w_hi + w_lo) in float32."""
    if w_hi > Float32(88.72283935546875):
        return inf_32()
    if w_hi < Float32(-103.97207641601562):
        return Float32(0.0)
    var nf = floor(w_hi * F32_INV_LN2 + Float32(0.5))
    var r_hi = w_hi - nf * F32_LN2_HI
    var r_lo = w_lo - nf * F32_LN2_LO
    var r2 = _fts32(r_hi, r_lo)
    var r = r2[0]
    var rl = r2[1]
    var Q = Float32(2.4801587301587302e-05)          # 1/8!
    Q = Q * r + Float32(0.0001984126984126984)
    Q = Q * r + Float32(0.001388888888888889)
    Q = Q * r + Float32(0.008333333333333333)
    Q = Q * r + Float32(0.041666666666666664)
    Q = Q * r + Float32(0.16666666666666666)
    Q = Q * r + Float32(0.5)
    var rest = r * r * Q + rl * (Float32(1.0) + r)
    var e1 = _ts32(Float32(1.0), r)
    var ex = e1[0] + (e1[1] + rest)
    var n = Int(nf)
    if n > 127:
        return ex * _pow2f(n - 1) * Float32(2.0)
    if n < -126:
        return ex * _pow2f(n + 60) * _pow2f(-60)
    return ex * _pow2f(n)


def powf_ff(x0: Float32, y: Float32) -> Float32:
    """x ** y for x > 0 (x != 1, y != 0, neither NaN), float32 only: float-float log, y * log, exp."""
    if not finite(x0) or not finite(y):
        if not finite(x0):
            return x0 if y > Float32(0.0) else Float32(0.0)
        if y > Float32(0.0):
            return y if x0 > Float32(1.0) else Float32(0.0)
        return Float32(0.0) if x0 > Float32(1.0) else -y
    if x0 == Float32(0.0):
        return Float32(0.0)
    if y == Float32(1.0):
        return x0
    var L = _logf_ff(x0)
    var w = _tp32(y, L[0])
    var W = _fts32(w[0], w[1] + y * L[1])
    return _expf_ff(W[0], W[1])


def log1pf_ff(x: Float32) -> Float32:
    """log(1 + x), float32 only: 1 + x exactly as a pair, its float-float log, the lost bits restored."""
    if x != x:
        return x
    if x == Float32(-1.0):
        return -inf_32()
    if x < Float32(-1.0):
        return nan_32()
    if not finite(x):
        return x
    if abs(x) < Float32(1e-30):
        return x
    var u = _ts32(Float32(1.0), x)
    var L = _logf_ff(u[0])
    var e = u[1] / u[0]
    return L[0] + (L[1] + (e - Float32(0.5) * e * e))


def expm1f_ff(x: Float32) -> Float32:
    """exp(x) - 1, float32 only: |x| <= 0.25 by the series x + x*x*Q(x) (float-float), else 2**n exp(r) and the
    subtraction of 1 on the pair."""
    if x != x:
        return x
    if x > Float32(88.72283935546875):
        return inf_32()
    if x < Float32(-18.0):
        return Float32(-1.0)
    if abs(x) <= Float32(0.25):
        var Q = Float32(2.7557319223985893e-06)          # 1/9!
        Q = Q * x + Float32(2.48015873015873e-05)
        Q = Q * x + Float32(0.0001984126984126984)
        Q = Q * x + Float32(0.001388888888888889)
        Q = Q * x + Float32(0.008333333333333333)
        Q = Q * x + Float32(0.041666666666666664)
        Q = Q * x + Float32(0.16666666666666666)
        Q = Q * x + Float32(0.5)
        var x2 = _tp32(x, x)
        var t = _tp32(x2[0], Q)
        var tl = t[1] + x2[1] * Q
        var s = _ts32(x, t[0])
        return s[0] + (s[1] + tl)
    var nf = floor(x * F32_INV_LN2 + Float32(0.5))
    var r_hi = x - nf * F32_LN2_HI
    var r_lo = -(nf * F32_LN2_LO)
    var r2 = _fts32(r_hi, r_lo)
    var r = r2[0]
    var rl = r2[1]
    var Q = Float32(2.4801587301587302e-05)
    Q = Q * r + Float32(0.0001984126984126984)
    Q = Q * r + Float32(0.001388888888888889)
    Q = Q * r + Float32(0.008333333333333333)
    Q = Q * r + Float32(0.041666666666666664)
    Q = Q * r + Float32(0.16666666666666666)
    Q = Q * r + Float32(0.5)
    var rr = _tp32(r, r)
    var t = _tp32(rr[0], Q)
    var em = _ts32(r, t[0])
    var em_lo = em[1] + (t[1] + rr[1] * Q + rl * (Float32(1.0) + r))
    var n = Int(nf)
    var p2 = _pow2f(n) if n <= 127 else _pow2f(127) * Float32(2.0)
    var a = _ts32(p2 - Float32(1.0), p2 * em[0])
    return a[0] + (a[1] + p2 * em_lo)
