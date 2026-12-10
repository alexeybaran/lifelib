//! The GPU form in Rust: the generated model module compiled for nvptx64-nvidia-cuda (PTX for sm_86) by rustc's
//! own NVPTX back end (nightly; `extern "gpu-kernel"`). One thread per policy, the whole month loop inside the
//! kernel; blocks of 128 step through the months together; the per-month block sum is the warp-shuffle tree
//! (`shfl.sync.down`, 16, 8, 4, 2, 1), then the 4 warps' sums in warp order, in float64, into one partial per
//! block; `rb_reduce` adds the blocks' partials in block order into the totals (BACKEND-TASK section 3).
//! The warp sums and the block's horizons pass through a per-block scratch area in global memory between
//! `bar.sync` barriers (Rust has no `__shared__` variables on this target).
#![no_std]
#![feature(abi_gpu_kernel, asm_experimental_arch, stdarch_nvptx, float_mul_add_relaxed)]
#![allow(internal_features)]

#![allow(clippy::all)]

/// a * b + c in the kernel, contraction on (rule R2): LLVM's fmuladd (Rust's mul_add_relaxed), which the NVPTX back
/// end turns into the device's fused multiply-add fma.rn, as a device compiler's default contraction does
mod fused {
    #[inline(always)]
    pub fn cfma_f64(a: f64, b: f64, c: f64) -> f64 { a.mul_add_relaxed(b, c) }
    #[inline(always)]
    pub fn cfma_f32(a: f32, b: f32, c: f32) -> f32 { a.mul_add_relaxed(b, c) }
}

use core::arch::nvptx::*;
use core::sync::atomic::{AtomicU64, Ordering};

/// Device maths. Default: NVIDIA's libdevice (__nv_pow, __nv_expm1, __nv_log1p and the f variants), linked as
/// bitcode by rb.py; the Python special cases of ** are the same wrapper as before. Switch (feature libm_maths,
/// RB_GPU_MATHS=libm): the libm crate's fdlibm ports, the route before the speed round.
#[cfg(not(feature = "libm_maths"))]
mod dev_maths {
    extern "C" {
        fn __nv_pow(x: f64, y: f64) -> f64;
        fn __nv_powf(x: f32, y: f32) -> f32;
        fn __nv_expm1(x: f64) -> f64;
        fn __nv_expm1f(x: f32) -> f32;
        fn __nv_log1p(x: f64) -> f64;
        fn __nv_log1pf(x: f32) -> f32;
    }
    #[inline]
    fn nv_pow(x: f64, y: f64) -> f64 { unsafe { __nv_pow(x, y) } }
    #[inline]
    fn nv_powf(x: f32, y: f32) -> f32 { unsafe { __nv_powf(x, y) } }
    rt::py_pow!(pypow_f64, f64, nv_pow, libm::floor, libm::fmod);
    rt::py_pow!(pypow_f32, f32, nv_powf, libm::floorf, libm::fmodf);
    #[inline]
    pub fn expm1_f64(x: f64) -> f64 { unsafe { __nv_expm1(x) } }
    #[inline]
    pub fn expm1_f32(x: f32) -> f32 { unsafe { __nv_expm1f(x) } }
    #[inline]
    pub fn log1p_f64(x: f64) -> f64 { unsafe { __nv_log1p(x) } }
    #[inline]
    pub fn log1p_f32(x: f32) -> f32 { unsafe { __nv_log1pf(x) } }
}
#[cfg(feature = "libm_maths")]
use rt::gpu_pow as dev_maths;

#[allow(dead_code, non_snake_case, unused_parens, unused_braces)]
mod m {
    use crate::fused::*;
    use crate::dev_maths::*;
    use rt::*;
    include!(concat!(env!("RB_GEN"), "/model.rs"));
}
use m::*;

const BLOCK: usize = 128;
const WARPS: usize = BLOCK / 32;

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    unsafe { trap() }
}

#[inline(always)]
unsafe fn shfl_down_b32(v: u32, d: u32) -> u32 {
    let r: u32;
    core::arch::asm!("shfl.sync.down.b32 {r}, {v}, {d}, 31, -1;", r = out(reg32) r, v = in(reg32) v, d = in(reg32) d);
    r
}

#[inline(always)]
unsafe fn shfl_down_f64(v: f64, d: u32) -> f64 {
    let b = v.to_bits();
    let lo = shfl_down_b32(b as u32, d) as u64;
    let hi = shfl_down_b32((b >> 32) as u32, d) as u64;
    f64::from_bits(lo | (hi << 32))
}

/// The values' type in the block reduction: QT (f32 in the f32 build unless RB_RED_F64=1, else f64); the block's sum
/// is converted to float64 once, by the thread that writes the partial.
trait Red: Copy + Default + core::ops::Add<Output = Self> {
    unsafe fn shfl_down(self, d: u32) -> Self;
    fn f64(self) -> f64;
}
impl Red for f32 {
    #[inline(always)]
    unsafe fn shfl_down(self, d: u32) -> f32 {
        f32::from_bits(shfl_down_b32(self.to_bits(), d))
    }
    #[inline(always)]
    fn f64(self) -> f64 {
        self as f64
    }
}
impl Red for f64 {
    #[inline(always)]
    unsafe fn shfl_down(self, d: u32) -> f64 {
        shfl_down_f64(self, d)
    }
    #[inline(always)]
    fn f64(self) -> f64 {
        self
    }
}

/// count = policies in this chunk; policy n = n0 + i reads materialised data row n.
/// scratch: per block (WARPS * NQ + BLOCK) f64. errinfo: [count, OR of flags, min(n << 24 | cell)].
#[no_mangle]
pub unsafe extern "gpu-kernel" fn rb_main(
    d: *const D,
    n0: u64,
    count: u32,
    partials: *mut f64,
    perpol: *mut f64,
    disc_out: *mut i64,
    scratch: *mut f64,
    errinfo: *mut u64,
) {
    let tid = _thread_idx_x() as usize;
    let lane = tid & 31;
    let warp = tid >> 5;
    let blk = _block_idx_x() as usize;
    let i = blk * BLOCK + tid;
    let live_thread = i < count as usize;
    let n = n0 as usize + i;
    let d = &*d;
    let tl = T as usize;
    let mut st = St::new();
    let l = if live_thread { init(&mut st, d, n) } else { 0 };
    let sc = scratch.add(blk * (WARPS * NQ + BLOCK));
    let scl = sc.add(WARPS * NQ) as *mut i64;
    *scl.add(tid) = l;
    let part = partials.add(blk * NQ * tl);
    let mut k = tid;
    while k < NQ * tl {
        *part.add(k) = 0.0;
        k += BLOCK;
    }
    _syncthreads();
    let mut lmax = 0i64;
    for j in 0..BLOCK {
        let x = *scl.add(j);
        if x > lmax {
            lmax = x;
        }
    }
    let mut vals = [QT::default(); NQ];
    let mut dv = [0i64; NK];
    let mut t0 = 0i64;
    while t0 < lmax + DMAX {
        let live = live_thread && t0 < l + DMAX;
        if live {
            step(&mut st, d, t0, &mut vals);
            if !disc_out.is_null() {
                disc(&st, &mut dv);
                for j in 0..NK {
                    let t = t0 - KDELAY[j];
                    if t >= 0 && t < l {
                        *disc_out.add((i * NK + j) * tl + t as usize) = dv[j];
                    }
                }
            }
        }
        for q in 0..NQ {
            let tq = t0 - QDELAY[q];
            let mut v = if live && tq >= 0 && tq < l { vals[q] } else { QT::default() };
            if !perpol.is_null() && live_thread && tq >= 0 && tq < l {
                *perpol.add((i * NQ + q) * tl + tq as usize) = v.f64();
            }
            let mut o = 16u32;
            while o > 0 {
                v = v + v.shfl_down(o);
                o >>= 1;
            }
            if lane == 0 {
                *(sc as *mut QT).add(q * WARPS + warp) = v;
            }
        }
        _syncthreads();
        if tid < NQ {
            let tq = t0 - QDELAY[tid];
            if tq >= 0 && tq < T {
                let mut acc = QT::default();
                for w in 0..WARPS {
                    acc = acc + *(sc as *const QT).add(tid * WARPS + w);
                }
                *part.add(tid * tl + tq as usize) = acc.f64();
            }
        }
        _syncthreads();
        t0 += 1;
    }
    if live_thread && st.err != 0 {
        AtomicU64::from_ptr(errinfo).fetch_add(1, Ordering::Relaxed);
        AtomicU64::from_ptr(errinfo.add(1)).fetch_or(st.err as u64, Ordering::Relaxed);
        AtomicU64::from_ptr(errinfo.add(2)).fetch_min(((n as u64) << 24) | (st.err_cell as u64 & 0xff_ffff), Ordering::Relaxed);
    }
}

/// totals[k] += sum over blocks b = 0, 1, ... of partials[b][k], in block order, float64
#[no_mangle]
pub unsafe extern "gpu-kernel" fn rb_reduce(partials: *const f64, nblocks: u32, totals: *mut f64) {
    let k = (_block_idx_x() * _block_dim_x() + _thread_idx_x()) as usize;
    let nqt = NQ * T as usize;
    if k >= nqt {
        return;
    }
    let mut acc = 0.0f64;
    for b in 0..nblocks as usize {
        acc += *partials.add(b * nqt + k);
    }
    *totals.add(k) += acc;
}

// ------------------------------------------------------------------------------------------------ DV01: nested level
#[cfg(feature = "levels")]
#[allow(dead_code, non_snake_case, unused_parens, unused_braces)]
mod v {
    use crate::fused::*;
    use crate::dev_maths::*;
    use rt::*;
    include!(concat!(env!("RB_GEN"), "/level.rs"));
}

#[cfg(feature = "levels")]
const NC: usize = CLOSES.len();

/// policy kernel: one thread per policy of the chunk; the policy level's months; the captured imports
/// cap[i][close][import] (zero where the month is not computed)
#[cfg(feature = "levels")]
#[no_mangle]
pub unsafe extern "gpu-kernel" fn rb_top(d: *const D, n0: u64, count: u32, cap: *mut f64, errinfo: *mut u64) {
    let i = (_block_idx_x() * _block_dim_x() + _thread_idx_x()) as usize;
    if i >= count as usize {
        return;
    }
    let d = &*d;
    let n = n0 as usize + i;
    let mut st = St::new();
    let l = init(&mut st, d, n);
    let c = cap.add(i * NC * NI);
    for k in 0..NC * NI {
        *c.add(k) = 0.0;
    }
    let mut vals = [QT::default(); NQ];
    let mut t0 = st.t0s;
    while t0 < l + DMAX {
        step(&mut st, d, t0, &mut vals);
        for ci in 0..NC {
            for j in 0..NI {
                let q = IMPORT_Q[j];
                let tq = t0 - QDELAY[q];
                if tq == CLOSES[ci] + 1 && tq >= st.t0s && tq < l {
                    *c.add(ci * NI + j) = vals[q] as f64;
                }
            }
        }
        t0 += 1;
    }
    if st.err != 0 {
        AtomicU64::from_ptr(errinfo).fetch_add(1, Ordering::Relaxed);
        AtomicU64::from_ptr(errinfo.add(1)).fetch_or(st.err as u64, Ordering::Relaxed);
        AtomicU64::from_ptr(errinfo.add(2)).fetch_min(((n as u64) << 24) | (st.err_cell as u64 & 0xff_ffff), Ordering::Relaxed);
    }
}

#[cfg(feature = "levels")]
#[inline(always)]
unsafe fn block_sum<X: Red>(v: X, lane: usize, warp: usize, tid: usize, sc: *mut f64) -> f64 {
    let mut v = v;
    let mut o = 16u32;
    while o > 0 {
        v = v + v.shfl_down(o);
        o >>= 1;
    }
    if lane == 0 {
        *(sc as *mut X).add(warp) = v;
    }
    _syncthreads();
    let mut acc = X::default();
    if tid == 0 {
        for w in 0..WARPS {
            acc = acc + *(sc as *const X).add(w);
        }
    }
    _syncthreads();
    acc.f64()
}

/// item kernel: one thread per (valuation item, policy), item-major: block b = item * nbp + pb runs item `item` for
/// the chunk's policies pb * 128 + tid. lp[i][item] per policy; block partials part_lp[item][pb] of liability_pv and,
/// for the base items, part_cf[close][pb][t] of net_cf; scratch: per block WARPS + 2 * BLOCK f64
#[cfg(feature = "levels")]
#[no_mangle]
pub unsafe extern "gpu-kernel" fn rb_item(
    d: *const v::D,
    n0: u64,
    count: u32,
    nbp: u32,
    vt: u32,
    cap: *const f64,
    lp: *mut f64,
    part_lp: *mut f64,
    part_cf: *mut f64,
    scratch: *mut f64,
    errinfo: *mut u64,
) {
    let tid = _thread_idx_x() as usize;
    let lane = tid & 31;
    let warp = tid >> 5;
    let blk = _block_idx_x() as usize;
    let nbp = nbp as usize;
    let vt = vt as usize;
    let (item, pb) = (blk / nbp, blk % nbp);
    let i = pb * BLOCK + tid;
    let live = i < count as usize;
    let n = n0 as usize + i;
    let d = &*d;
    let (mm, kk) = ITEMS[item];
    let mut ci = 0;
    while CLOSES[ci] != mm {
        ci += 1;
    }
    let base = kk == -1;
    let mut st = v::St::new();
    let mut l = 0i64;
    if live {
        let c = cap.add((i * NC + ci) * NI);
        let mut im = [0.0f64; v::NI];
        for j in 0..v::NI {
            im[j] = *c.add(j);
        }
        v::set_item(&mut st, mm, kk, &im);
        l = v::init(&mut st, d, n);
    }
    let s0 = st.t0s;
    let sc = scratch.add(blk * (WARPS + 2 * BLOCK));
    let scl = sc.add(WARPS) as *mut i64;
    *scl.add(tid) = if live { s0 } else { i64::MAX };
    *scl.add(BLOCK + tid) = l;
    if base {
        let pc = part_cf.add((ci * nbp + pb) * vt);
        let mut k = tid;
        while k < vt {
            *pc.add(k) = 0.0;
            k += BLOCK;
        }
    }
    _syncthreads();
    let (mut smin, mut lmax) = (i64::MAX, 0i64);
    for j in 0..BLOCK {
        let a = *scl.add(j);
        let b = *scl.add(BLOCK + j);
        if a < smin {
            smin = a;
        }
        if b > lmax {
            lmax = b;
        }
    }
    if smin == i64::MAX {
        smin = 0;
    }
    _syncthreads();
    let mut vv = [v::QT::default(); v::NQ];
    let mut pv = v::QT::default();
    let mut t0 = smin;
    while t0 < lmax + v::DMAX {
        let mut vcf = v::QT::default();
        if live && t0 >= s0 && t0 < l + v::DMAX {
            v::step(&mut st, d, t0, &mut vv);
            let tq = t0 - v::QDELAY[v::Q_PV];
            if tq == l - 1 && tq >= s0 {
                pv = vv[v::Q_PV];
            }
            let tc = t0 - v::QDELAY[v::Q_CF];
            if tc >= s0 && tc < l {
                vcf = vv[v::Q_CF];
            }
        }
        if base {
            let s = block_sum(vcf, lane, warp, tid, sc);
            let tc = t0 - v::QDELAY[v::Q_CF];
            if tid == 0 && tc >= 0 && (tc as usize) < vt {
                *part_cf.add((ci * nbp + pb) * vt + tc as usize) = s;
            }
        }
        t0 += 1;
    }
    let mut x = v::QT::default();
    if live {
        x = if l - 1 >= s0 { -pv } else { -v::QT::default() };
        *lp.add(i * NITEMS + item) = x as f64;
        if st.err != 0 {
            AtomicU64::from_ptr(errinfo).fetch_add(1, Ordering::Relaxed);
            AtomicU64::from_ptr(errinfo.add(1)).fetch_or(st.err as u64, Ordering::Relaxed);
            AtomicU64::from_ptr(errinfo.add(2)).fetch_min(((n as u64) << 24) | (st.err_cell as u64 & 0xff_ffff), Ordering::Relaxed);
        }
    }
    let s = block_sum(x, lane, warp, tid, sc);
    if tid == 0 {
        *part_lp.add(item * nbp + pb) = s;
    }
}

/// totals: tot_lp[item] += sum of part_lp[item][pb] and cf[close][t] += sum of part_cf[close][pb][t], blocks in order
#[cfg(feature = "levels")]
#[no_mangle]
pub unsafe extern "gpu-kernel" fn rb_reduce_dv(part_lp: *const f64, part_cf: *const f64, nbp: u32, vt: u32, tot_lp: *mut f64, cf: *mut f64) {
    let k = (_block_idx_x() * _block_dim_x() + _thread_idx_x()) as usize;
    let (nbp, vt) = (nbp as usize, vt as usize);
    if k < NITEMS {
        let mut acc = 0.0f64;
        for pb in 0..nbp {
            acc += *part_lp.add(k * nbp + pb);
        }
        *tot_lp.add(k) += acc;
    } else if k < NITEMS + NC * vt {
        let j = k - NITEMS;
        let (ci, t) = (j / vt, j % vt);
        let mut acc = 0.0f64;
        for pb in 0..nbp {
            acc += *part_cf.add((ci * nbp + pb) * vt + t);
        }
        *cf.add(j) += acc;
    }
}
