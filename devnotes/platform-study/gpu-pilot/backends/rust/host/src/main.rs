//! Host of the Rust back end: the CPU loop form, the GPU form's host (cudarc, driver API) and the GPU kernel driver
//! run on the CPU (`emu`: the generated kernel body with blocks of 128, the warp-shuffle tree, warps in order,
//! blocks in order, chunks; the GPU's pow). One binary per model and precision; the generated model module
//! (`$RB_GEN/model.rs`) is included twice: `m` with the CPU's pow (glibc), `e` with the GPU's pow (libm crate).
//!
//!   rbk loop BOOK WORKERS OUT INPUTS          the CPU loop form
//!   rbk emu  BOOK OUT INPUTS                  the GPU form's driver and kernel body, run on the CPU
//!   rbk gpu  BOOK OUT INPUTS PTX              the GPU form on device 0
//! Each prints one JSON object (the command's keys of BACKEND-TASK section 4) on stdout.
#![allow(clippy::all)]
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Instant;

/// a * b + c for the CPU loop form: unfused (contraction off, rule R1)
pub mod unfused {
    #[inline(always)]
    pub fn cfma_f64(a: f64, b: f64, c: f64) -> f64 { a * b + c }
    #[inline(always)]
    pub fn cfma_f32(a: f32, b: f32, c: f32) -> f32 { a * b + c }
}
/// a * b + c for the GPU kernel's CPU run: fused, one rounding, as the device's fma (rule R2)
pub mod fused {
    #[inline(always)]
    pub fn cfma_f64(a: f64, b: f64, c: f64) -> f64 { a.mul_add(b, c) }
    #[inline(always)]
    pub fn cfma_f32(a: f32, b: f32, c: f32) -> f32 { a.mul_add(b, c) }
}

mod cpu_pow {
    rt::py_pow!(pypow_f64, f64, f64::powf, libm::floor, libm::fmod);
    rt::py_pow!(pypow_f32, f32, f32::powf, libm::floorf, libm::fmodf);
    /// exp(x) - 1 and log(1 + x): glibc's expm1/log1p (std's exp_m1, ln_1p)
    #[inline]
    pub fn expm1_f64(x: f64) -> f64 { x.exp_m1() }
    #[inline]
    pub fn expm1_f32(x: f32) -> f32 { x.exp_m1() }
    #[inline]
    pub fn log1p_f64(x: f64) -> f64 { x.ln_1p() }
    #[inline]
    pub fn log1p_f32(x: f32) -> f32 { x.ln_1p() }
}

#[allow(dead_code, non_snake_case, unused_parens, unused_braces)]
mod m {
    use crate::cpu_pow::*;
    use crate::unfused::*;
    use rt::*;
    include!(concat!(env!("RB_GEN"), "/model.rs"));
}

#[allow(dead_code, non_snake_case, unused_parens, unused_braces)]
mod e {
    use crate::fused::*;
    use rt::gpu_pow::*;
    use rt::*;
    include!(concat!(env!("RB_GEN"), "/model.rs"));
}

#[cfg(feature = "gpu")]
mod gpu;
#[cfg(feature = "levels")]
mod dv;

use m::{NA, NK, NQ, NS, DMAX, P, T};
#[allow(unused_imports)]
use m::TIMING;

const BLOCK: usize = 128;

// ------------------------------------------------------------------------------------------------ data
pub enum Arr {
    F64(Vec<f64>),
    F32(Vec<f32>),
    I64(Vec<i64>),
}
impl Arr {
    fn addr(&self) -> u64 {
        match self {
            Arr::F64(v) => v.as_ptr() as u64,
            Arr::F32(v) => v.as_ptr() as u64,
            Arr::I64(v) => v.as_ptr() as u64,
        }
    }
    fn bytes(&self) -> &[u8] {
        unsafe {
            match self {
                Arr::F64(v) => std::slice::from_raw_parts(v.as_ptr() as *const u8, v.len() * 8),
                Arr::F32(v) => std::slice::from_raw_parts(v.as_ptr() as *const u8, v.len() * 4),
                Arr::I64(v) => std::slice::from_raw_parts(v.as_ptr() as *const u8, v.len() * 8),
            }
        }
    }
    fn len(&self) -> usize {
        match self {
            Arr::F64(v) => v.len(),
            Arr::F32(v) => v.len(),
            Arr::I64(v) => v.len(),
        }
    }
    /// one row per policy of a book of n policies: row k = shipped row rowf(k) (column-major, first index = row)
    fn materialise(&self, n: usize, rowf: &dyn Fn(usize) -> usize) -> Arr {
        fn rep<X: Copy>(v: &[X], n: usize, rowf: &dyn Fn(usize) -> usize) -> Vec<X> {
            let rest = v.len() / P;
            let mut o = Vec::with_capacity(n * rest);
            for r in 0..rest {
                let src = &v[r * P..(r + 1) * P];
                for k in 0..n {
                    o.push(src[rowf(k)]);
                }
            }
            o
        }
        match self {
            Arr::F64(v) => Arr::F64(rep(v, n, rowf)),
            Arr::F32(v) => Arr::F32(rep(v, n, rowf)),
            Arr::I64(v) => Arr::I64(rep(v, n, rowf)),
        }
    }
}

pub struct Data {
    pub arrays: Vec<(Arr, u8)>, // (array, role)
    pub scalars: Vec<u64>,
    pub stride: usize,
}

fn load(inputs: &str) -> Data {
    load_fields(inputs, m::FIELDS)
}

pub fn load_fields(inputs: &str, fields: &[(&str, u8, u8, &[usize])]) -> Data {
    let meta: serde_json::Value =
        serde_json::from_str(&std::fs::read_to_string(format!("{inputs}/data.json")).expect("data.json")).unwrap();
    let mut arrays = Vec::new();
    let mut scalars = Vec::new();
    for (name, role, kind, _shape) in fields {
        let md = &meta[*name];
        if *role == 0 {
            let v = &md["value"];
            let x = if v.is_boolean() { if v.as_bool().unwrap() { 1.0 } else { 0.0 } } else { v.as_f64().unwrap() };
            let xi = if v.is_boolean() { x as i64 } else { v.as_i64().unwrap_or(x as i64) };
            scalars.push(match kind {
                0 => x.to_bits(),
                1 => (x as f32).to_bits() as u64,
                _ => xi as u64,
            });
            continue;
        }
        let raw = std::fs::read(format!("{inputs}/data/{name}.bin")).expect("data file");
        let isf = md["dtype"].as_str() == Some("float64");
        let n = raw.len() / 8;
        let get = |k: usize| -> [u8; 8] { raw[k * 8..k * 8 + 8].try_into().unwrap() };
        let a = match kind {
            0 => Arr::F64((0..n).map(|k| if isf { f64::from_le_bytes(get(k)) } else { i64::from_le_bytes(get(k)) as f64 }).collect()),
            1 => Arr::F32((0..n).map(|k| (if isf { f64::from_le_bytes(get(k)) } else { i64::from_le_bytes(get(k)) as f64 }) as f32).collect()),
            _ => Arr::I64((0..n).map(|k| if isf { f64::from_le_bytes(get(k)) as i64 } else { i64::from_le_bytes(get(k)) }).collect()),
        };
        arrays.push((a, *role));
    }
    Data { arrays, scalars, stride: P }
}

impl Data {
    pub fn addrs(&self) -> Vec<u64> {
        self.arrays.iter().map(|(x, _)| x.addr()).collect()
    }
    fn d(&self) -> m::D {
        let a: [u64; NA] = self.addrs().try_into().unwrap();
        m::D { a, s: self.scalars.clone().try_into().unwrap(), stride: self.stride as u64 }
    }
    fn materialise(&self, n: usize) -> Data {
        self.materialise_by(n, &|k| k % P)
    }
    pub fn materialise_by(&self, n: usize, rowf: &dyn Fn(usize) -> usize) -> Data {
        let arrays = self
            .arrays
            .iter()
            .map(|(x, role)| {
                if *role == 1 || *role == 3 {
                    (x.materialise(n, rowf), *role)
                } else {
                    (match x {
                        Arr::F64(v) => Arr::F64(v.clone()),
                        Arr::F32(v) => Arr::F32(v.clone()),
                        Arr::I64(v) => Arr::I64(v.clone()),
                    }, *role)
                }
            })
            .collect();
        Data { arrays, scalars: self.scalars.clone(), stride: n }
    }
}

fn e_d(d: &m::D) -> e::D {
    e::D { a: d.a, s: d.s, stride: d.stride }
}

// ------------------------------------------------------------------------------------------------ books, outputs
#[derive(Clone, Copy, Default)]
pub struct Errs {
    pub policies: u64,
    pub flags: u64,
    pub first: Option<(u64, i64)>,
}
impl Errs {
    fn add(&mut self, n: u64, flags: u32, cell: i64) {
        self.policies += 1;
        self.flags |= flags as u64;
        if self.first.map_or(true, |(p, _)| n < p) {
            self.first = Some((n, cell));
        }
    }
    fn merge(&mut self, o: &Errs) {
        self.policies += o.policies;
        self.flags |= o.flags;
        if let Some((p, c)) = o.first {
            if self.first.map_or(true, |(q, _)| p < q) {
                self.first = Some((p, c));
            }
        }
    }
    fn json(&self) -> String {
        format!(
            "{{\"policies\": {}, \"flags\": {}, \"first_policy\": {}, \"first_cell_id\": {}}}",
            self.policies,
            self.flags,
            self.first.map_or("null".into(), |x| x.0.to_string()),
            self.first.map_or("null".into(), |x| if x.1 == 0 { "null".into() } else { x.1.to_string() })
        )
    }
}

pub fn book_n(book: &str) -> usize {
    match book {
        "shipped" => P,
        "timing" => m::TIMING,
        x => x.parse().expect("BOOK is shipped, timing or a number"),
    }
}

fn out_name(book: &str, n: usize) -> String {
    let s: serde_json::Value = serde_json::from_str(env!("RB_CHECK")).unwrap();
    match book {
        "shipped" => s["shipped_out"].as_str().unwrap().to_string(),
        "timing" => s["timing_out"].as_str().unwrap().to_string(),
        _ => format!("totals_{n}.bin"),
    }
}

fn write_f64(path: &str, v: &[f64]) {
    let mut f = std::io::BufWriter::new(std::fs::File::create(path).expect("output file"));
    for x in v {
        f.write_all(&x.to_le_bytes()).unwrap();
    }
}
fn write_i64(path: &str, v: &[i64]) {
    let mut f = std::io::BufWriter::new(std::fs::File::create(path).expect("output file"));
    for x in v {
        f.write_all(&x.to_le_bytes()).unwrap();
    }
}

struct SendPtr<X>(*mut X);
unsafe impl<X> Send for SendPtr<X> {}
unsafe impl<X> Sync for SendPtr<X> {}
impl<X> SendPtr<X> {
    #[inline(always)]
    fn get(&self) -> *mut X {
        self.0
    }
}

// ------------------------------------------------------------------------------------------------ CPU loop form
/// One run of a book on W workers; returns the totals [Q][T] and the flags. `pp`/`dk`: shipped-book per-policy
/// results [n][Q][T] and discrete cells [n][K][T].
fn loop_book(d: &m::D, n: usize, w: usize, pp: Option<&mut [f64]>, dk: Option<&mut [i64]>) -> (Vec<f64>, Errs) {
    let tl = T as usize;
    let ppp = SendPtr(pp.map_or(std::ptr::null_mut(), |x| x.as_mut_ptr()));
    let dkp = SendPtr(dk.map_or(std::ptr::null_mut(), |x| x.as_mut_ptr()));
    let work = |lo: usize, hi: usize, st: &mut m::St, tot: &mut [f64], er: &mut Errs| {
        let mut vals = [m::QT::default(); NQ];
        let mut dv = [0i64; NK];
        for k in lo..hi {
            let l = m::init(st, d, k % P);
            // months with every cell in range (t0s + DMAX <= t0 < l) run the guard-free step_full; the months before
            // and after run the guarded step, in month order
            let fa = (st.t0s + DMAX).max(0).min(l + DMAX);
            let fb = l.max(fa);
            for t0 in 0..fa {
                m::step(st, d, t0, &mut vals);
                for q in 0..NQ {
                    let tq = t0 - m::QDELAY[q];
                    if tq >= 0 && tq < l {
                        tot[tq as usize * NQ + q] += vals[q] as f64;
                        if !ppp.get().is_null() {
                            unsafe { *ppp.get().add((k * NQ + q) * tl + tq as usize) = vals[q] as f64 };
                        }
                    }
                }
                if !dkp.get().is_null() {
                    m::disc(st, &mut dv);
                    for j in 0..NK {
                        let t = t0 - m::KDELAY[j];
                        if t >= 0 && t < l {
                            unsafe { *dkp.get().add((k * NK + j) * tl + t as usize) = dv[j] };
                        }
                    }
                }
            }
            if ppp.get().is_null() && dkp.get().is_null() {
                // the timing run: totals only (indices in range: t0 - DMAX >= t0s >= 0 and t0 < l <= T)
                for t0 in fa..fb {
                    m::step_full(st, d, t0, &mut vals);
                    for q in 0..NQ {
                        let tq = (t0 - m::QDELAY[q]) as usize;
                        unsafe { *tot.get_unchecked_mut(tq * NQ + q) += vals[q] as f64 };
                    }
                }
            } else {
            for t0 in fa..fb {
                m::step_full(st, d, t0, &mut vals);
                for q in 0..NQ {
                    let tq = (t0 - m::QDELAY[q]) as usize;
                    tot[tq * NQ + q] += vals[q] as f64;
                    if !ppp.get().is_null() {
                        unsafe { *ppp.get().add((k * NQ + q) * tl + tq) = vals[q] as f64 };
                    }
                }
                if !dkp.get().is_null() {
                    m::disc(st, &mut dv);
                    for j in 0..NK {
                        let t = (t0 - m::KDELAY[j]) as usize;
                        unsafe { *dkp.get().add((k * NK + j) * tl + t) = dv[j] };
                    }
                }
            }
            }
            for t0 in fb..l + DMAX {
                m::step(st, d, t0, &mut vals);
                for q in 0..NQ {
                    let tq = t0 - m::QDELAY[q];
                    if tq >= 0 && tq < l {
                        tot[tq as usize * NQ + q] += vals[q] as f64;
                        if !ppp.get().is_null() {
                            unsafe { *ppp.get().add((k * NQ + q) * tl + tq as usize) = vals[q] as f64 };
                        }
                    }
                }
                if !dkp.get().is_null() {
                    m::disc(st, &mut dv);
                    for j in 0..NK {
                        let t = t0 - m::KDELAY[j];
                        if t >= 0 && t < l {
                            unsafe { *dkp.get().add((k * NK + j) * tl + t as usize) = dv[j] };
                        }
                    }
                }
            }
            if st.err != 0 {
                er.add(k as u64, st.err, st.err_cell);
            }
        }
    };
    if w <= 1 {
        // one worker: no parallel machinery at all
        let mut st = Box::new(m::St::new());
        let mut tot = vec![0.0f64; NQ * tl];
        let mut er = Errs::default();
        work(0, n, &mut st, &mut tot, &mut er);
        return (to_q_major(&tot, tl), er);
    }
    let task = ((n + 64 * w - 1) / (64 * w)).clamp(1, 4096);
    let next = AtomicUsize::new(0);
    let parts: Vec<(Vec<f64>, Errs)> = std::thread::scope(|s| {
        let hs: Vec<_> = (0..w)
            .map(|_| {
                let next = &next;
                let work = &work;
                s.spawn(move || {
                    let mut st = Box::new(m::St::new());
                    let mut tot = vec![0.0f64; NQ * tl];
                    let mut er = Errs::default();
                    loop {
                        let lo = next.fetch_add(task, Ordering::Relaxed);
                        if lo >= n {
                            break;
                        }
                        work(lo, (lo + task).min(n), &mut st, &mut tot, &mut er);
                    }
                    (tot, er)
                })
            })
            .collect();
        hs.into_iter().map(|h| h.join().unwrap()).collect()
    });
    let mut tot = vec![0.0f64; NQ * tl];
    let mut er = Errs::default();
    for (t, e) in &parts {
        for (a, b) in tot.iter_mut().zip(t) {
            *a += *b;
        }
        er.merge(e);
    }
    (to_q_major(&tot, tl), er)
}

/// the workers' totals are kept month-major ([month][quantity], the order the month loop writes them); the
/// outputs are quantity-major. A permutation only: every element's additions are unchanged
fn to_q_major(tm: &[f64], tl: usize) -> Vec<f64> {
    let mut t = vec![0.0f64; NQ * tl];
    for tq in 0..tl {
        for q in 0..NQ {
            t[q * tl + tq] = tm[tq * NQ + q];
        }
    }
    t
}

fn reps() -> usize {
    std::env::var("PILOT_REPS").ok().and_then(|x| x.parse().ok()).unwrap_or(3)
}

fn fmt_list(v: &[f64]) -> String {
    format!("[{}]", v.iter().map(|x| format!("{x:.6}")).collect::<Vec<_>>().join(", "))
}

fn cmd_loop(book: &str, w: usize, out: &str, inputs: &str) -> String {
    let data = load(inputs);
    let d = data.d();
    let n = book_n(book);
    std::fs::create_dir_all(out).unwrap();
    let tl = T as usize;
    let shipped = book == "shipped";
    let mut pp = vec![0.0f64; if shipped { n * NQ * tl } else { 0 }];
    let mut dk = vec![0i64; if shipped { n * NK * tl } else { 0 }];
    let t = Instant::now();
    let _ = loop_book(&d, n, w, None, None);
    let warm = t.elapsed().as_secs_f64();
    let mut runs = Vec::new();
    let mut last = (Vec::new(), Errs::default());
    for _ in 0..reps() {
        pp.iter_mut().for_each(|x| *x = 0.0);
        let t = Instant::now();
        last = if shipped {
            loop_book(&d, n, w, Some(&mut pp), Some(&mut dk))
        } else {
            loop_book(&d, n, w, None, None)
        };
        runs.push(t.elapsed().as_secs_f64());
    }
    let path = format!("{out}/{}", out_name(book, n));
    if shipped {
        write_f64(&path, &pp);
        write_i64(&format!("{out}/discrete_shipped.bin"), &dk);
    } else {
        write_f64(&path, &last.0);
    }
    let best = runs.iter().cloned().fold(f64::INFINITY, f64::min);
    format!(
        "{{\"book\": \"{book}\", \"policies\": {n}, \"workers\": {w}, \"precision\": \"{}\", \"warmup_s\": {warm:.6}, \
         \"runs_s\": {}, \"best_s\": {best:.6}, \"policies_per_s\": {:.1}, \"errors\": {}, \"out\": \"{path}\"}}",
        m::PREC,
        fmt_list(&runs),
        n as f64 / best,
        last.1.json()
    )
}

// ------------------------------------------------------------------------------------------------ GPU driver on the CPU
/// A block's sum as the kernel forms it: per warp the shuffle tree (lane i += lane i + o, o = 16, 8, 4, 2, 1; a lane
/// past 31 reads its own value), then the 4 warps' sums added in warp order from zero; in X (f32 or f64).
pub fn block_sum<X: Copy + Default + std::ops::Add<Output = X>>(v: &[X; BLOCK]) -> X {
    let mut acc = X::default();
    for wp in 0..BLOCK / 32 {
        let mut x = [X::default(); 32];
        x.copy_from_slice(&v[wp * 32..wp * 32 + 32]);
        let mut o = 16;
        while o > 0 {
            let y = x;
            for lane in 0..32 {
                x[lane] = y[lane] + if lane + o < 32 { y[lane + o] } else { y[lane] };
            }
            o >>= 1;
        }
        acc = acc + x[0];
    }
    acc
}

/// The kernel's block (128 threads stepping through the months together) run on the CPU: the same generated body
/// (module `e`, with the GPU's pow), the warp-shuffle tree (lane i += lane i+o, o = 16, 8, 4, 2, 1, a lane past 31
/// reading its own value), the warps' sums added in warp order, partials per block; then the reduce kernel:
/// totals[k] += sum of the blocks' partials in block order. Book materialised, row n = policy n.
pub fn emu_chunk(d: &e::D, n0: usize, count: usize, partials: &mut [f64], pp: Option<&mut [f64]>, dk: Option<&mut [i64]>, er: &mut Errs) {
    let tl = T as usize;
    let nb = (count + BLOCK - 1) / BLOCK;
    let ppp = SendPtr(pp.map_or(std::ptr::null_mut(), |x| x.as_mut_ptr()));
    let dkp = SendPtr(dk.map_or(std::ptr::null_mut(), |x| x.as_mut_ptr()));
    let pps = SendPtr(partials.as_mut_ptr());
    let w = std::thread::available_parallelism().map(|x| x.get()).unwrap_or(1).min(nb.max(1));
    let next = AtomicUsize::new(0);
    let errs: Vec<Errs> = std::thread::scope(|s| {
        let hs: Vec<_> = (0..w)
            .map(|_| {
                let next = &next;
                let (ppp, dkp, pps) = (&ppp, &dkp, &pps);
                s.spawn(move || {
                    let mut er = Errs::default();
                    let mut sts: Vec<e::St> = (0..BLOCK).map(|_| e::St::new()).collect();
                    let mut ls = [0i64; BLOCK];
                    let mut vals = vec![[e::QT::default(); NQ]; BLOCK];
                    let mut dv = [0i64; NK];
                    loop {
                        let b = next.fetch_add(1, Ordering::Relaxed);
                        if b >= nb {
                            break;
                        }
                        let part = unsafe { std::slice::from_raw_parts_mut(pps.get().add(b * NQ * tl), NQ * tl) };
                        part.iter_mut().for_each(|x| *x = 0.0);
                        let mut lmax = 0i64;
                        for tid in 0..BLOCK {
                            let i = b * BLOCK + tid;
                            ls[tid] = if i < count { e::init(&mut sts[tid], d, n0 + i) } else { 0 };
                            lmax = lmax.max(ls[tid]);
                        }
                        for t0 in 0..lmax + DMAX {
                            for tid in 0..BLOCK {
                                let i = b * BLOCK + tid;
                                let live = i < count && t0 < ls[tid] + DMAX;
                                if live {
                                    e::step(&mut sts[tid], d, t0, &mut vals[tid]);
                                    if !dkp.get().is_null() {
                                        e::disc(&sts[tid], &mut dv);
                                        for j in 0..NK {
                                            let t = t0 - e::KDELAY[j];
                                            if t >= 0 && t < ls[tid] {
                                                unsafe { *dkp.get().add((i * NK + j) * tl + t as usize) = dv[j] };
                                            }
                                        }
                                    }
                                }
                            }
                            for q in 0..NQ {
                                let tq = t0 - e::QDELAY[q];
                                let mut v = [e::QT::default(); BLOCK];
                                for tid in 0..BLOCK {
                                    let i = b * BLOCK + tid;
                                    let live = i < count && t0 < ls[tid] + DMAX;
                                    v[tid] = if live && tq >= 0 && tq < ls[tid] { vals[tid][q] } else { e::QT::default() };
                                    if !ppp.get().is_null() && i < count && tq >= 0 && tq < ls[tid] {
                                        unsafe { *ppp.get().add((i * NQ + q) * tl + tq as usize) = v[tid] as f64 };
                                    }
                                }
                                // the warp tree and the warps in order, in the values' type (float32 in the f32
                                // build), the block's sum converted to float64 once
                                let acc = block_sum(&v) as f64;
                                if tq >= 0 && tq < T {
                                    part[q * tl + tq as usize] = acc;
                                }
                            }
                        }
                        for tid in 0..BLOCK {
                            let i = b * BLOCK + tid;
                            if i < count && sts[tid].err != 0 {
                                er.add((n0 + i) as u64, sts[tid].err, sts[tid].err_cell);
                            }
                        }
                    }
                    er
                })
            })
            .collect();
        hs.into_iter().map(|h| h.join().unwrap()).collect()
    });
    for x in &errs {
        er.merge(x);
    }
}


/// The device order of a book (GPU form and its CPU run): the policies sorted by projection horizon, longest first
/// (stable), so that the threads of a warp run about the same number of months. The horizons come from init() on the
/// book's distinct rows, before any timer. RB_GPU_SORT=0: the book's own order. Owner's correction (lifelib 66aa99f7):
/// summation order and device order are free; per-policy outputs are mapped back to book order.
pub fn device_order(base: &Data, n: usize) -> Option<Vec<usize>> {
    if std::env::var("RB_GPU_SORT").map_or(false, |v| v == "0") {
        return None;
    }
    let d = base.d();
    let mut st = Box::new(m::St::new());
    let hz: Vec<i64> = (0..P).map(|r| m::init(&mut st, &d, r)).collect();
    let mut perm: Vec<usize> = (0..n).collect();
    perm.sort_by_key(|&k| std::cmp::Reverse(hz[k % P]));
    Some(perm)
}

/// warp-lane use of an order: the months the policies need over the months their warps of 32 run (each warp runs
/// as long as its longest policy), for the book's order and the horizon order; a device-free measure of the gain
pub fn lane_use(base: &Data, n: usize) -> (f64, f64) {
    let d = base.d();
    let mut st = Box::new(m::St::new());
    let hz: Vec<i64> = (0..P).map(|r| m::init(&mut st, &d, r) + DMAX).collect();
    let mut h: Vec<i64> = (0..n).map(|k| hz[k % P]).collect();
    let u = |h: &[i64]| -> f64 {
        let need: i64 = h.iter().sum();
        let run: i64 = h.chunks(32).map(|w| 32 * *w.iter().max().unwrap()).sum();
        need as f64 / run as f64
    };
    let ub = u(&h);
    h.sort_by_key(|&x| std::cmp::Reverse(x));
    (ub, u(&h))
}

/// per-policy blocks of `w` values from device order back to book order
pub fn to_book_order<X: Copy + Default>(v: &[X], perm: &Option<Vec<usize>>, w: usize) -> Vec<X> {
    match perm {
        None => v.to_vec(),
        Some(p) => {
            let mut o = vec![X::default(); v.len()];
            if w > 0 {
                for (j, &k) in p.iter().enumerate() {
                    o[k * w..(k + 1) * w].copy_from_slice(&v[j * w..(j + 1) * w]);
                }
            }
            o
        }
    }
}

/// the first-error policy from device index to book index
pub fn errs_to_book(e: &mut Errs, perm: &Option<Vec<usize>>) {
    if let (Some(p), Some((k, c))) = (perm, e.first) {
        e.first = Some((p[k as usize] as u64, c));
    }
}

fn cmd_emu(book: &str, out: &str, inputs: &str) -> String {
    let base = load(inputs);
    let n = book_n(book);
    let perm = device_order(&base, n);
    let lu = lane_use(&base, n);
    let data = match &perm { Some(p) => base.materialise_by(n, &|j| p[j] % P), None => base.materialise(n) };
    let d = e_d(&data.d());
    std::fs::create_dir_all(out).unwrap();
    let tl = T as usize;
    let shipped = book == "shipped";
    let chunk = if shipped { n } else { 8192.min(((n + BLOCK - 1) / BLOCK) * BLOCK) };
    let mut tot = vec![0.0f64; NQ * tl];
    let mut pp = vec![0.0f64; if shipped { n * NQ * tl } else { 0 }];
    let mut dk = vec![0i64; if shipped { n * NK * tl } else { 0 }];
    let mut er = Errs::default();
    let t = Instant::now();
    let mut launches = 0;
    let mut n0 = 0;
    while n0 < n {
        let c = chunk.min(n - n0);
        let nb = (c + BLOCK - 1) / BLOCK;
        let mut partials = vec![0.0f64; nb * NQ * tl];
        let (ppc, dkc) = if shipped { (Some(&mut pp[..]), Some(&mut dk[..])) } else { (None, None) };
        emu_chunk(&d, n0, c, &mut partials, ppc, dkc, &mut er);
        for k in 0..NQ * tl {
            let mut acc = 0.0f64;
            for b in 0..nb {
                acc += partials[b * NQ * tl + k];
            }
            tot[k] += acc;
        }
        launches += 2;
        n0 += c;
    }
    let secs = t.elapsed().as_secs_f64();
    errs_to_book(&mut er, &perm);
    let path = format!("{out}/{}", out_name(book, n));
    if shipped {
        write_f64(&path, &to_book_order(&pp, &perm, NQ * tl));
        write_i64(&format!("{out}/discrete_shipped.bin"), &to_book_order(&dk, &perm, NK * tl));
        write_f64(&format!("{out}/shipped_totals.bin"), &tot);
    } else {
        write_f64(&path, &tot);
    }
    format!(
        "{{\"book\": \"{book}\", \"policies\": {n}, \"precision\": \"{}\", \"chunk\": {chunk}, \"launches\": {launches}, \
         \"cpu_s\": {secs:.6}, \"device_order\": \"{}\", \"warp_lane_use\": {{\"book\": {:.4}, \"horizon\": {:.4}}}, \"errors\": {}, \"out\": \"{path}\"}}",
        e::PREC,
        if perm.is_some() { "horizon" } else { "book" },
        lu.0,
        lu.1,
        er.json()
    )
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let r = std::panic::catch_unwind(|| match a[1].as_str() {
        #[cfg(feature = "levels")]
        "loop" => dv::cmd_loop(&a[2], a[3].parse().unwrap(), &a[4], &a[5]),
        #[cfg(feature = "levels")]
        "emu" => dv::cmd_emu(&a[2], &a[3], &a[4]),
        #[cfg(feature = "levels")]
        "gpu" => dv::cmd_gpu(&a[2], &a[3], &a[4], &a[5]),
        "loop" => cmd_loop(&a[2], a[3].parse().unwrap(), &a[4], &a[5]),
        "emu" => cmd_emu(&a[2], &a[3], &a[4]),
        #[cfg(feature = "gpu")]
        "gpu" => gpu::cmd_gpu(&a[2], &a[3], &a[4], &a[5]),
        "info" => format!(
            "{{\"model\": \"{}\", \"precision\": \"{}\", \"state_bytes\": {}, \"nq\": {NQ}, \"nk\": {NK}}}",
            m::MODEL,
            m::PREC,
            std::mem::size_of::<m::St>()
        ),
        x => panic!("unknown command {x}"),
    });
    match r {
        Ok(s) => println!("{s}"),
        Err(_) => {
            println!("{{\"error\": \"panic\"}}");
            std::process::exit(1)
        }
    }
}
