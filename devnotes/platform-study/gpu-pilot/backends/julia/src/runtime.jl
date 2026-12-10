# Built-ins of the neutral schedule (BACKEND-SPEC sections 6 and 7), written once for the CPU and the GPU:
# no exceptions, no allocation, no dynamic dispatch, so the same methods compile for the host and inside a
# CUDA.jl kernel. Floating maths is the platform's own (owner's rule 1): Julia's `^`, `round`, `floor`, `rem`
# on the CPU; CUDA.jl's libdevice versions (__nv_pow, __nv_powf, __nv_rint, __nv_fmod, ...) on the GPU.
module RT

export pyexpm1, pylog1p, Ctx, withtid, seterr!, raise!, f2i, pypow, ipow, fdiv_checked, ffloordiv, fmod_py, ifloordiv, imod_py,
       pymax, pymin, round_n, round_i, ix, slot, ERR_INDEX, ERR_DIV0, ERR_POW, ERR_RAISE, ERR_HIST, ERR_HORIZON,
       ERR_ROUND

const ERR_INDEX = 1; const ERR_DIV0 = 2; const ERR_POW = 4; const ERR_RAISE = 8
const ERR_HIST = 16; const ERR_HORIZON = 32; const ERR_ROUND = 64

"""The per-thread context: the book's data (floats of the build's single precision `df`, doubles `dd`,
integers `di`), the thread-strided scratch (rings, cached pure functions, error flags: `rf`, `rd`, `ri`),
`nrows` (data rows: P on the CPU loop, N for a materialised book), `nthr` (scratch stride: threads of a chunk),
`tid` (this thread's 1-based scratch column) and `row` (this policy's 1-based data row)."""
struct Ctx{AF,AD,AI}
    df::AF
    dd::AD
    di::AI
    rf::AF
    rd::AD
    ri::AI
    nrows::Int
    nthr::Int
    tid::Int
    row::Int
end
@inline withtid(c::Ctx, tid, row) = Ctx(c.df, c.dd, c.di, c.rf, c.rd, c.ri, c.nrows, c.nthr, tid, row)

"Index of 0-based scratch slot `s` of this thread."
@inline slot(c::Ctx, s::Int) = s * c.nthr + c.tid

# error flags live in integer scratch slots 0 (flags) and 1 (first raising cell id)
@inline function seterr!(c::Ctx, f::Int)
    @inbounds c.ri[slot(c, 0)] |= f
    return nothing
end
@inline function raise!(c::Ctx, cell::Int)
    @inbounds begin
        c.ri[slot(c, 0)] |= ERR_RAISE
        c.ri[slot(c, 1)] == 0 && (c.ri[slot(c, 1)] = cell)
    end
    return nothing
end

"f64 -> i64: truncation toward zero; NaN -> 0; out of range saturates."
@inline function f2i(x::AbstractFloat)
    x != x && return 0
    x >= 9.223372036854775807e18 && return typemax(Int64)
    x <= -9.223372036854775808e18 && return typemin(Int64)
    return unsafe_trunc(Int64, x)
end

"""The core of pow in the build's precision (spec 2a): binary64 = Julia's `^`; binary32 = the C library's powf
(Julia's openlibm, computed in float32), not Julia's Float32 `^`, which goes through binary64. In a CUDA.jl kernel
the binary32 method is overridden by libdevice's __nv_powf (src/gpu.jl)."""
# The maths library (speed round): the C library's pow, powf and log1p, glibc (libm.so.6) on Linux: the library the
# reference calls (CPython math.pow and math.log1p, NumPy's powf), and the fastest here (pow 12 ns against Julia's
# 21.5, powf 7 ns against openlibm's 44, log1p 5.0 against Julia's 6.7). Elsewhere Julia's openlibm.
# PILOT_LIBM=julia restores the previous choice (Julia's own ^ and log1p, openlibm's powf) for A/B runs.
const LIBM = Sys.islinux() ? "libm.so.6" : Base.Math.libm
const CLIB = get(ENV, "PILOT_LIBM", "c") != "julia"
const CLOG = get(ENV, "PILOT_LIBM", "c") == "c"
@inline powcore(x::Float64, y::Float64) = CLIB ? ccall((:pow, LIBM), Float64, (Float64, Float64), x, y) : x^y
@inline powcore(x::Float32, y::Float32) = CLIB ? ccall((:powf, LIBM), Float32, (Float32, Float32), x, y) :
                                                  ccall((:powf, Base.Math.libm), Float32, (Float32, Float32), x, y)
"log1p core (x >= -1): the C library's (see LIBM); on the GPU libdevice's (src/gpu.jl)."
@inline log1pcore(x::Float64) = CLOG ? ccall((:log1p, LIBM), Float64, (Float64,), x) : log1p(x)
@inline log1pcore(x::Float32) = CLOG ? ccall((:log1pf, LIBM), Float32, (Float32,), x) : log1p(x)

"Python's float ** float special cases (CPython float_pow), then the platform's own pow."
@inline function pypow(c::Ctx, x::T, y::T) where {T<:AbstractFloat}
    # the common case first (speed round, bulletin 3 item 7): a positive base other than 1 and a finite non-zero
    # exponent meet none of the special cases below, so the result is powcore(x, y) either way
    (x > zero(T)) & (x != one(T)) & (y != zero(T)) & isfinite(y) && return powcore(x, y)
    y == zero(T) && return one(T)
    x != x && return x
    y != y && return x == one(T) ? one(T) : y
    if x == zero(T) && y < zero(T)
        seterr!(c, ERR_POW); return zero(T)
    end
    neg = false
    if x < zero(T)
        if y != floor(y)
            seterr!(c, ERR_POW); return zero(T)
        end
        x = -x
        neg = rem(abs(y), T(2)) == one(T)
    end
    x == one(T) && return neg ? -one(T) : one(T)
    r = powcore(x, y)
    return neg ? -r : r
end

"i64 ** i64: negative exponent -> POW flag and 0; else repeated squaring, wrapping."
@inline function ipow(c::Ctx, a::Int64, b::Int64)
    if b < 0
        seterr!(c, ERR_POW); return 0
    end
    r = 1
    while b > 0
        (b & 1) == 1 && (r *= a)
        a *= a; b >>= 1
    end
    return r
end

@inline function fdiv_checked(c::Ctx, a::T, b::T) where {T<:AbstractFloat}
    if b == zero(T)
        seterr!(c, ERR_DIV0); return zero(T)
    end
    return a / b
end

"Python's float // (CPython float_floor_div)."
@inline function ffloordiv(c::Ctx, vx::T, wx::T) where {T<:AbstractFloat}
    if wx == zero(T)
        seterr!(c, ERR_DIV0); return zero(T)
    end
    m = rem(vx, wx)
    d = (vx - m) / wx
    if m != zero(T)
        if (wx < zero(T)) != (m < zero(T))
            d -= one(T)
        end
    end
    if d != zero(T)
        fd = floor(d)
        d - fd > T(0.5) && (fd += one(T))
        return fd
    end
    return copysign(zero(T), vx / wx)
end

"Python's float % (CPython float_rem): the sign of the divisor."
@inline function fmod_py(c::Ctx, vx::T, wx::T) where {T<:AbstractFloat}
    if wx == zero(T)
        seterr!(c, ERR_DIV0); return zero(T)
    end
    m = rem(vx, wx)
    if m != zero(T)
        (wx < zero(T)) != (m < zero(T)) && (m += wx)
    else
        m = copysign(zero(T), wx)
    end
    return m
end

@inline function ifloordiv(c::Ctx, a::Int64, b::Int64)
    if b == 0
        seterr!(c, ERR_DIV0); return 0
    end
    q = a ÷ b                       # truncation, then toward -inf (Python //)
    (q * b != a) && ((a < 0) != (b < 0)) && (q -= 1)
    return q
end
@inline function imod_py(c::Ctx, a::Int64, b::Int64)
    if b == 0
        seterr!(c, ERR_DIV0); return 0
    end
    r = a % b                       # rem: sign of a; Python %: sign of b
    (r != 0) && ((r < 0) != (b < 0)) && (r += b)
    return r
end

"expm1 and log1p: the platform's own (stable near 0). log1p(x < -1) is NaN, not an exception (a kernel cannot throw)."
@inline pyexpm1(x::T) where {T<:AbstractFloat} = expm1(x)
"log1p (spec section 6): the native result, no flag: log1p(-1) = -inf, log1p(x < -1) = NaN (Julia's CPU log1p
would throw there, so NaN is given directly; a kernel cannot throw)."
@inline function pylog1p(c::Ctx, x::T) where {T<:AbstractFloat}
    x < -one(T) && return T(NaN)
    return log1pcore(x)
end

"max/min of the schedule: the first argument unless the second is strictly greater (smaller)."
@inline pymax(a, b) = ifelse(b > a, b, a)
@inline pymin(a, b) = ifelse(b < a, b, a)

"""round(x, n), native (owner's rule 1: no exact decimal emulation): x·10ⁿ rounded to nearest even, then
divided by 10ⁿ, in the precision of x: the build's own (binary32 in the f32 build: rintf(x·10ⁿ)/10ⁿ), or binary64
when the generator is run with PILOT_ROUND_F64=1. NaN/±inf, or 10ⁿ not exact (n > 22 in binary64, n > 10 in
binary32): x. n < 0: ROUND flag, x."""
@inline function round_n(c::Ctx, x::T, n::Int64) where {T<:AbstractFloat}
    (x != x || isinf(x) || n > (T === Float32 ? 10 : 22)) && return x
    if n < 0
        seterr!(c, ERR_ROUND); return x
    end
    p = one(T)
    for _ in 1:n
        p *= T(10)
    end
    return round(x * p) / p
end
@inline function round_i(c::Ctx, x::T) where {T<:AbstractFloat}
    if x != x || isinf(x)
        seterr!(c, ERR_ROUND); return 0
    end
    return f2i(round(x))             # nearest, ties to even, in the precision of x
end

"A table index with Python's negative-index rule, checked (0-based in, 0-based out)."
@inline function ix(c::Ctx, i::Int64, n::Int)
    i < 0 && (i += n)
    if i < 0 || i >= n
        seterr!(c, ERR_INDEX); return 0
    end
    return i
end

end
