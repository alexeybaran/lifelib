//! Built-ins of the neutral schedule (BACKEND-SPEC sections 6 and 7), `no_std`: the same code runs in the CPU loop
//! form (x86-64) and in the GPU kernel (nvptx64). Exact operations (floor, fmod, rint, copysign, fabs) come from the
//! `libm` crate on both targets; `pow` is the platform's: glibc's `pow`/`powf` on the CPU (`cpu_pow`), the `libm`
//! crate's (a port of musl) on the GPU (`gpu_pow`). No FMA, no fast-math anywhere.
#![no_std]

pub const INDEX: u32 = 1;
pub const DIV0: u32 = 2;
pub const POW: u32 = 4;
pub const RAISE: u32 = 8;
pub const HIST: u32 = 16;
pub const HORIZON: u32 = 32;
pub const ROUND: u32 = 64;

#[inline(always)]
pub fn ix(err: &mut u32, i: i64, n: i64) -> usize {
    let mut i = i;
    if i < 0 {
        i += n;
    }
    if i < 0 || i >= n {
        *err |= INDEX;
        return 0;
    }
    i as usize
}

macro_rules! float_ops {
    ($t:ty, $divc:ident, $fdiv:ident, $fmodp:ident, $fabs:ident, $fmod:path, $floor:path, $copysign:path, $fabsf:path) => {
        #[inline(always)]
        pub fn $divc(err: &mut u32, a: $t, b: $t) -> $t {
            if b == 0.0 {
                *err |= DIV0;
                return 0.0;
            }
            a / b
        }
        /// CPython float_floor_div
        #[inline]
        pub fn $fdiv(err: &mut u32, vx: $t, wx: $t) -> $t {
            if wx == 0.0 {
                *err |= DIV0;
                return 0.0;
            }
            let mut m = $fmod(vx, wx);
            let mut div = (vx - m) / wx;
            if m != 0.0 {
                if (wx < 0.0) != (m < 0.0) {
                    m += wx;
                    div -= 1.0;
                }
            }
            let _ = m;
            if div != 0.0 {
                let mut fd = $floor(div);
                if div - fd > 0.5 {
                    fd += 1.0;
                }
                fd
            } else {
                $copysign(0.0, vx / wx)
            }
        }
        /// CPython float_rem
        #[inline]
        pub fn $fmodp(err: &mut u32, vx: $t, wx: $t) -> $t {
            if wx == 0.0 {
                *err |= DIV0;
                return 0.0;
            }
            let mut m = $fmod(vx, wx);
            if m != 0.0 {
                if (wx < 0.0) != (m < 0.0) {
                    m += wx;
                }
            } else {
                m = $copysign(0.0, wx);
            }
            m
        }
        #[inline(always)]
        pub fn $fabs(x: $t) -> $t {
            $fabsf(x)
        }
    };
}
float_ops!(f64, divc_f64, fdiv_f64, fmodp_f64, fabs_f64, libm::fmod, libm::floor, libm::copysign, libm::fabs);
float_ops!(f32, divc_f32, fdiv_f32, fmodp_f32, fabs_f32, libm::fmodf, libm::floorf, libm::copysignf, libm::fabsf);

/// Python floor division of i64 (rounds toward minus infinity), wrapping
#[inline]
pub fn idiv(err: &mut u32, a: i64, b: i64) -> i64 {
    if b == 0 {
        *err |= DIV0;
        return 0;
    }
    let q = a.wrapping_div(b);
    if a.wrapping_rem(b) != 0 && ((a < 0) != (b < 0)) {
        q.wrapping_sub(1)
    } else {
        q
    }
}

/// Python remainder of i64 (sign of the divisor)
#[inline]
pub fn imod(err: &mut u32, a: i64, b: i64) -> i64 {
    if b == 0 {
        *err |= DIV0;
        return 0;
    }
    let r = a.wrapping_rem(b);
    if r != 0 && ((r < 0) != (b < 0)) {
        r.wrapping_add(b)
    } else {
        r
    }
}

#[inline]
pub fn ipow(err: &mut u32, a: i64, b: i64) -> i64 {
    if b < 0 {
        *err |= POW;
        return 0;
    }
    let (mut r, mut a, mut b) = (1i64, a, b);
    while b > 0 {
        if b & 1 == 1 {
            r = r.wrapping_mul(a);
        }
        a = a.wrapping_mul(a);
        b >>= 1;
    }
    r
}

#[macro_export]
macro_rules! py_pow {
    ($name:ident, $t:ty, $core:path, $floor:path, $fmod:path) => {
        /// float ** float with CPython's float_pow special cases, then the platform's pow
        #[inline]
        pub fn $name(err: &mut u32, iv: $t, iw: $t) -> $t {
            if iw == 0.0 {
                return 1.0;
            }
            if iv != iv {
                return iv;
            }
            if iw != iw {
                return if iv == 1.0 { 1.0 } else { iw };
            }
            if iv == 0.0 && iw < 0.0 {
                *err |= $crate::POW;
                return 0.0;
            }
            let mut v = iv;
            let mut neg = false;
            if v < 0.0 {
                if iw != $floor(iw) {
                    *err |= $crate::POW;
                    return 0.0;
                }
                v = -v;
                neg = $fmod(if iw < 0.0 { -iw } else { iw }, 2.0) == 1.0;
            }
            if v == 1.0 {
                return if neg { -1.0 } else { 1.0 };
            }
            let r = $core(v, iw);
            if neg {
                -r
            } else {
                r
            }
        }
    };
}

/// the GPU's pow: the libm crate (pure Rust, musl's algorithm), usable in `no_std` kernels
pub mod gpu_pow {
    crate::py_pow!(pypow_f64, f64, libm::pow, libm::floor, libm::fmod);
    crate::py_pow!(pypow_f32, f32, libm::powf, libm::floorf, libm::fmodf);
    /// exp(x) - 1 and log(1 + x) without cancellation: the libm crate's (musl's algorithms, under 1 ulp)
    #[inline]
    pub fn expm1_f64(x: f64) -> f64 { libm::expm1(x) }
    #[inline]
    pub fn expm1_f32(x: f32) -> f32 { libm::expm1f(x) }
    #[inline]
    pub fn log1p_f64(x: f64) -> f64 { libm::log1p(x) }
    #[inline]
    pub fn log1p_f32(x: f32) -> f32 { libm::log1pf(x) }
}

/// round(x, n), computed in binary64: the nearest integer of x * 10^n (ties to even), divided by 10^n.
/// The owner's rule: the platform's native rounding, not Python's exact decimal rounding.
#[inline]
pub fn round_n(err: &mut u32, x: f64, n: i64) -> f64 {
    if x != x || x == f64::INFINITY || x == f64::NEG_INFINITY || n > 323 {
        return x;
    }
    if n < 0 {
        *err |= ROUND;
        return x;
    }
    if n > 22 {
        return x;
    }
    let mut p = 1.0f64;
    let mut k = 0;
    while k < n {
        p *= 10.0;
        k += 1;
    }
    let y = x * p;
    if y == f64::INFINITY || y == f64::NEG_INFINITY {
        return x;
    }
    libm::rint(y) / p
}

/// round(x, n) in binary32 (RB_ROUND_F32=1 for an f32 build: no float64 operation; spec 2a says binary64): the
/// nearest integer of x * 10^n (ties to even), divided by 10^n, all in f32
#[inline]
pub fn round_n_f32(err: &mut u32, x: f32, n: i64) -> f32 {
    if x != x || x == f32::INFINITY || x == f32::NEG_INFINITY || n > 323 {
        return x;
    }
    if n < 0 {
        *err |= ROUND;
        return x;
    }
    if n > 10 {
        return x;
    }
    let mut p = 1.0f32;
    let mut k = 0;
    while k < n {
        p *= 10.0;
        k += 1;
    }
    let y = x * p;
    if y == f32::INFINITY || y == f32::NEG_INFINITY {
        return x;
    }
    libm::rintf(y) / p
}

/// round(x) of a binary32 value in binary32 (the f32 build's default)
#[inline]
pub fn round_i_f32(err: &mut u32, x: f32) -> i64 {
    if x != x || x == f32::INFINITY || x == f32::NEG_INFINITY {
        *err |= ROUND;
        return 0;
    }
    libm::rintf(x) as i64
}

#[inline]
pub fn round_i(err: &mut u32, x: f64) -> i64 {
    if x != x || x == f64::INFINITY || x == f64::NEG_INFINITY {
        *err |= ROUND;
        return 0;
    }
    libm::rint(x) as i64
}
