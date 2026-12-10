# Runtime of the Mojo back end: the built-ins of BACKEND-SPEC sections 6-7, shared by the CPU loop form, the GPU
# kernel and the kernel's CPU execution. Everything here compiles for the host and for NVPTX (sm_86).
#
# pow: CPython's float_pow special cases, then a core. The core is the C library's pow/powf when the build defines
# POW_LIBM (the CPU loop form), and otherwise `pow_dd` below, an accurate pow written in Mojo (double-double log and
# exp, no FMA), because Mojo's own `**` is not accurate enough (measured: 2.8e-10 relative in f64, 2e-5 in f32
# against glibc) and Mojo 1.2 / MAX 26.7 does not link libdevice (`__nv_pow` stays an unresolved extern in the PTX).
# float32 pow on that route = float32(pow_dd(float64(a), float64(b))).
from std.ffi import external_call
from std.sys import is_defined
from std.math import floor, copysign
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
    var y = Float64(x)
    if y >= 9.223372036854775807e18:
        return Int64.MAX
    if y <= -9.223372036854775808e18:
        return Int64.MIN
    return Int64(y)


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
    var k = Int(i)
    if k < 0:
        k += s
    if k < 0 or k >= s:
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
    """Dekker's product (no FMA): a * b = p + e exactly."""
    var p = a * b
    var A = _split(a)
    var B = _split(b)
    var e = ((A[0] * B[0] - p) + A[0] * B[1] + A[1] * B[0]) + A[1] * B[1]
    return (p, e)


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
            return Scalar[dt](pow_r(Float64(a), Float64(b)))
        else:
            return Scalar[dt](pow_dd(Float64(a), Float64(b)))


@always_inline
def py_pow[dt: DType](mut err: Int64, iv0: Scalar[dt], iw: Scalar[dt]) -> Scalar[dt]:
    """CPython float_pow: its special cases, then the core."""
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
def roundeven(y: Float64) -> Float64:
    var f = floor(y)
    var d = y - f
    if d > 0.5:
        return f + 1.0
    if d < 0.5:
        return f
    var h = f * 0.5
    return f if floor(h) == h else f + 1.0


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
