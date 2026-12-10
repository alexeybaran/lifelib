//! DV01 (a schedule with a nested item level, BACKEND-SPEC section 10): the CPU loop form, the report, and the GPU
//! form's two kernels run on the CPU (`emu`). Module `m` (crate root) is the policy level; `v` the valuation level
//! (CPU pow), `ve` the valuation level with the GPU's pow, `crate::e` the policy level with the GPU's pow.
use crate::{fmt_list, load_fields, write_f64, Data, Errs, SendPtr, BLOCK};
use crate::m;
use std::sync::atomic::{AtomicI64, AtomicUsize, Ordering};
use std::time::Instant;

#[allow(dead_code, non_snake_case, unused_parens, unused_braces)]
pub mod v {
    use crate::cpu_pow::*;
    use crate::unfused::*;
    use rt::*;
    include!(concat!(env!("RB_GEN"), "/level.rs"));
}
#[allow(dead_code, non_snake_case, unused_parens, unused_braces)]
pub mod ve {
    use crate::fused::*;
    use rt::gpu_pow::*;
    use rt::*;
    include!(concat!(env!("RB_GEN"), "/level.rs"));
}

pub const NC: usize = m::CLOSES.len();
pub const NV: usize = m::CURVES.len();
pub const NIT: usize = m::NITEMS;
pub const VT: usize = v::T as usize;

pub fn close_index(mm: i64) -> usize {
    m::CLOSES.iter().position(|&x| x == mm).unwrap()
}
pub fn curve_index(k: i64) -> usize {
    m::CURVES.iter().position(|&x| x == k).unwrap()
}

/// book: (N, row of policy n)
/// The device order of a DV01 book (GPU form and its CPU run): sorted by the policy level's projection horizon,
/// longest first (stable), from init() on each policy's row before any timer; RB_GPU_SORT=0 keeps the book's order.
/// Returns the row function in device order and the permutation (device index -> book index).
pub fn device_book(inputs: &str, bk: &str) -> (usize, Box<dyn Fn(usize) -> usize + Sync + Send>, Option<Vec<usize>>) {
    let (n, rowf) = book(bk);
    if std::env::var("RB_GPU_SORT").map_or(false, |v| v == "0") {
        return (n, rowf, None);
    }
    let base = load_fields(inputs, m::FIELDS);
    let d = base.d();
    let mut st = Box::new(m::St::new());
    let hz: Vec<i64> = (0..n).map(|k| m::init(&mut st, &d, rowf(k))).collect();
    let mut perm: Vec<usize> = (0..n).collect();
    perm.sort_by_key(|&k| std::cmp::Reverse(hz[k]));
    let p2 = perm.clone();
    (n, Box::new(move |j| rowf(p2[j])), Some(perm))
}

pub fn book(b: &str) -> (usize, Box<dyn Fn(usize) -> usize + Sync + Send>) {
    match b {
        "shipped" => (m::P, Box::new(|n| n)),
        "twins1050" | "timing" => (1050, Box::new(|n| n % 7)),
        x => (x.parse().expect("BOOK is shipped, twins1050 or N"), Box::new(|n| n % m::P)),
    }
}

pub fn vd(data: &Data) -> v::D {
    v::D { a: data.addrs().try_into().unwrap(), s: data.scalars.clone().try_into().unwrap(), stride: data.stride as u64 }
}
pub fn ved(d: &v::D) -> ve::D {
    ve::D { a: d.a, s: d.s, stride: d.stride }
}

/// CS01 by one route (spec section 10): the sum over j = 0 .. bpe - m - 2, in order, of
/// cf[m][j] * (mkt_price(m + 1, k, m + j + 2) - mkt_price(m + 1, -1, m + j + 2)); the prices from the valuation
/// level's keyed function in the build's precision, the difference and the sum in binary64.
pub fn cs01_one_route(st: &mut v::St, d: &v::D, cf: &[f64], ci: usize, kk: usize, bpe: i64) -> f64 {
    let mm = m::CLOSES[ci];
    let mut c = 0.0f64;
    for j in 0..(bpe - mm - 1).max(0) {
        let pk = v::k_mkt_price(st, d, 0, mm + 1, m::CURVES[kk], mm + j + 2) as f64;
        let pb = v::k_mkt_price(st, d, 0, mm + 1, -1, mm + j + 2) as f64;
        c += cf[ci * VT + (mm + 1 + j) as usize] * (pk - pb);
    }
    c
}

/// The report (section 10) from the per-policy liability_pv [N][NC][NV] (index order), the base items' net_cf
/// totals [NC][VT] and the book's projection end. mkt_price: the valuation level's keyed function.
pub fn report(lp: &[f64], n: usize, cf: &[f64], bpe: i64, d: &v::D) -> (Vec<f64>, Vec<f64>) {
    let mut dv01 = vec![0.0f64; NC * (NV - 1)];
    let mut cs01 = vec![0.0f64; NC * (NV - 1)];
    let mut st = Box::new(v::St::new());
    for ci in 0..NC {
        let mm = m::CLOSES[ci];
        let mut base = 0.0f64;
        for i in 0..n {
            base += lp[(i * NC + ci) * NV];
        }
        for kk in 1..NV {
            let mut s = 0.0f64;
            for i in 0..n {
                s += lp[(i * NC + ci) * NV + kk];
            }
            dv01[ci * (NV - 1) + kk - 1] = base - s;
            cs01[ci * (NV - 1) + kk - 1] = cs01_one_route(&mut st, d, cf, ci, kk, bpe);
        }
    }
    (dv01, cs01)
}

/// CPU loop form: per policy, the policy level's months, then its 39 items in order.
pub fn loop_book(dt: &m::D, dv: &v::D, n: usize, rowf: &(dyn Fn(usize) -> usize + Sync), w: usize, lp: &mut [f64]) -> (Vec<f64>, i64, Errs) {
    let lpp = SendPtr(lp.as_mut_ptr());
    let bpe = AtomicI64::new(0);
    let work = |lo: usize, hi: usize, st: &mut m::St, sv: &mut v::St, cf: &mut [f64], er: &mut Errs| {
        let mut vals = [m::QT::default(); m::NQ];
        let mut vv = [v::QT::default(); v::NQ];
        let mut cap = [[0.0f64; m::NI]; NC];
        let mut mybpe = 0i64;
        for k in lo..hi {
            let r = rowf(k);
            let l = m::init(st, dt, r);
            for c in cap.iter_mut() {
                *c = [0.0; m::NI];
            }
            // months with every cell in range run the guard-free step_full (loop structure only), in month order
            let fa = (st.t0s + m::DMAX).min(l + m::DMAX);
            let fb = l.max(fa);
            for t0 in st.t0s..l + m::DMAX {
                if t0 >= fa && t0 < fb { m::step_full(st, dt, t0, &mut vals) } else { m::step(st, dt, t0, &mut vals) }
                for ci in 0..NC {
                    for j in 0..m::NI {
                        let q = m::IMPORT_Q[j];
                        let tq = t0 - m::QDELAY[q];
                        if tq == m::CLOSES[ci] + 1 && tq >= st.t0s && tq < l {
                            cap[ci][j] = vals[q] as f64;
                        }
                    }
                }
            }
            let mut flags = st.err;
            let mut cell = st.err_cell;
            for (it, &(mm, kk)) in m::ITEMS.iter().enumerate() {
                let ci = close_index(mm);
                v::set_item(sv, mm, kk, &cap[ci]);
                let lv = v::init(sv, dv, r);
                let s0 = sv.t0s;
                let mut pv = 0.0f64;
                let fa = (s0 + v::DMAX).min(lv + v::DMAX);
                let fb = lv.max(fa);
                for t0 in s0..lv + v::DMAX {
                    if t0 >= fa && t0 < fb { v::step_full(sv, dv, t0, &mut vv) } else { v::step(sv, dv, t0, &mut vv) }
                    let tq = t0 - v::QDELAY[v::Q_PV];
                    if tq == lv - 1 && tq >= s0 {
                        pv = vv[v::Q_PV] as f64;
                    }
                    if kk == -1 {
                        let tc = t0 - v::QDELAY[v::Q_CF];
                        if tc >= s0 && tc < lv && (tc as usize) < VT {
                            cf[ci * VT + tc as usize] += vv[v::Q_CF] as f64;
                        }
                    }
                }
                let x = if lv - 1 >= s0 { -pv } else { -0.0 };
                unsafe { *lpp.get().add(k * NIT + it) = x };
                mybpe = mybpe.max(lv);
                if sv.err != 0 {
                    if flags == 0 {
                        cell = sv.err_cell;
                    }
                    flags |= sv.err;
                }
            }
            if flags != 0 {
                er.add(k as u64, flags, cell);
            }
        }
        bpe.fetch_max(mybpe, Ordering::Relaxed);
    };
    let (cf, er) = if w <= 1 {
        let mut st = Box::new(m::St::new());
        let mut sv = Box::new(v::St::new());
        let mut cf = vec![0.0f64; NC * VT];
        let mut er = Errs::default();
        work(0, n, &mut st, &mut sv, &mut cf, &mut er);
        (cf, er)
    } else {
        let task = ((n + 64 * w - 1) / (64 * w)).clamp(1, 4096);
        let next = AtomicUsize::new(0);
        let parts: Vec<(Vec<f64>, Errs)> = std::thread::scope(|s| {
            let hs: Vec<_> = (0..w)
                .map(|_| {
                    let (next, work) = (&next, &work);
                    s.spawn(move || {
                        let mut st = Box::new(m::St::new());
                        let mut sv = Box::new(v::St::new());
                        let mut cf = vec![0.0f64; NC * VT];
                        let mut er = Errs::default();
                        loop {
                            let lo = next.fetch_add(task, Ordering::Relaxed);
                            if lo >= n {
                                break;
                            }
                            work(lo, (lo + task).min(n), &mut st, &mut sv, &mut cf, &mut er);
                        }
                        (cf, er)
                    })
                })
                .collect();
            hs.into_iter().map(|h| h.join().unwrap()).collect()
        });
        let mut cf = vec![0.0f64; NC * VT];
        let mut er = Errs::default();
        for (c, e) in &parts {
            for (a, b) in cf.iter_mut().zip(c) {
                *a += *b;
            }
            er.merge(e);
        }
        (cf, er)
    };
    (cf, bpe.load(Ordering::Relaxed), er)
}

pub fn write_outputs(out: &str, lp: &[f64], dv01: &[f64], cs01: &[f64]) -> String {
    std::fs::create_dir_all(out).unwrap();
    write_f64(&format!("{out}/liability_pv.bin"), lp);
    write_f64(&format!("{out}/dv01.bin"), dv01);
    write_f64(&format!("{out}/cs01.bin"), cs01);
    format!("{out}/liability_pv.bin")
}

pub fn cmd_loop(bk: &str, w: usize, out: &str, inputs: &str) -> String {
    let dtop = load_fields(inputs, m::FIELDS);
    let dlev = load_fields(inputs, v::FIELDS);
    let dt = m::D { a: dtop.addrs().try_into().unwrap(), s: dtop.scalars.clone().try_into().unwrap(), stride: dtop.stride as u64 };
    let dv = vd(&dlev);
    let (n, rowf) = book(bk);
    let mut lp = vec![0.0f64; n * NIT];
    let run = |lp: &mut [f64]| {
        let (cf, bpe, er) = loop_book(&dt, &dv, n, &*rowf, w, lp);
        let (d1, c1) = report(lp, n, &cf, bpe, &dv);
        (d1, c1, er, cf)
    };
    let t = Instant::now();
    let _ = run(&mut lp);
    let warm = t.elapsed().as_secs_f64();
    let mut runs = Vec::new();
    let mut last = None;
    for _ in 0..crate::reps() {
        let t = Instant::now();
        last = Some(run(&mut lp));
        runs.push(t.elapsed().as_secs_f64());
    }
    let (d1, c1, er, cf) = last.unwrap();
    let path = write_outputs(out, &lp, &d1, &c1);
    write_f64(&format!("{out}/cf_base.bin"), &cf);
    let best = runs.iter().cloned().fold(f64::INFINITY, f64::min);
    format!(
        "{{\"book\": \"{bk}\", \"policies\": {n}, \"items_per_policy\": {NIT}, \"workers\": {w}, \"precision\": \"{}\", \
         \"warmup_s\": {warm:.6}, \"runs_s\": {}, \"best_s\": {best:.6}, \"policies_per_s\": {:.1}, \"errors\": {}, \"out\": \"{path}\"}}",
        m::PREC,
        fmt_list(&runs),
        n as f64 / best,
        er.json()
    )
}

// ------------------------------------------------------------------------------------------------ GPU form on the CPU
/// The policy kernel: one thread per policy, the policy level's months; writes the captured imports
/// cap[i][close][import] (zero where the month is not computed).
pub fn emu_top(d: &crate::e::D, n0: usize, count: usize, cap: &mut [f64], er: &mut Errs) {
    use crate::e;
    let mut st = Box::new(e::St::new());
    let mut vals = [crate::e::QT::default(); m::NQ];
    for i in 0..count {
        let l = e::init(&mut st, d, n0 + i);
        for x in cap[i * NC * m::NI..(i + 1) * NC * m::NI].iter_mut() {
            *x = 0.0;
        }
        for t0 in st.t0s..l + e::DMAX {
            e::step(&mut st, d, t0, &mut vals);
            for ci in 0..NC {
                for j in 0..m::NI {
                    let q = m::IMPORT_Q[j];
                    let tq = t0 - e::QDELAY[q];
                    if tq == m::CLOSES[ci] + 1 && tq >= st.t0s && tq < l {
                        cap[(i * NC + ci) * m::NI + j] = vals[q] as f64;
                    }
                }
            }
        }
        if st.err != 0 {
            er.add((n0 + i) as u64, st.err, st.err_cell);
        }
    }
}


/// The item kernel: one thread per (item, policy), item-major: block b = item * nbp + pb runs item `item` for the
/// policies pb * 128 .. of the chunk. Writes lp[i][item], the block partials of liability_pv (part_lp[item][pb]) and,
/// for base items, of net_cf per month (part_cf[close][pb][t]); the threads of a block step through the months
/// together (from the block's earliest start to its latest horizon).
pub fn emu_item(d: &ve::D, n0: usize, count: usize, cap: &[f64], lp: &mut [f64], part_lp: &mut [f64], part_cf: &mut [f64], er: &mut Errs) {
    let nbp = (count + BLOCK - 1) / BLOCK;
    let nb = NIT * nbp;
    let lpp = SendPtr(lp.as_mut_ptr());
    let plp = SendPtr(part_lp.as_mut_ptr());
    let pcf = SendPtr(part_cf.as_mut_ptr());
    let w = std::thread::available_parallelism().map(|x| x.get()).unwrap_or(1).min(nb.max(1));
    let next = AtomicUsize::new(0);
    let errs: Vec<Errs> = std::thread::scope(|s| {
        let hs: Vec<_> = (0..w)
            .map(|_| {
                let (next, lpp, plp, pcf) = (&next, &lpp, &plp, &pcf);
                s.spawn(move || {
                    let mut er = Errs::default();
                    let mut sts: Vec<ve::St> = (0..BLOCK).map(|_| ve::St::new()).collect();
                    let mut ls = [0i64; BLOCK];
                    let mut pv = [ve::QT::default(); BLOCK];
                    let mut vv = vec![[ve::QT::default(); ve::NQ]; BLOCK];
                    loop {
                        let b = next.fetch_add(1, Ordering::Relaxed);
                        if b >= nb {
                            break;
                        }
                        let (item, pb) = (b / nbp, b % nbp);
                        let (mm, kk) = m::ITEMS[item];
                        let ci = close_index(mm);
                        let base = kk == -1;
                        let (mut smin, mut lmax) = (i64::MAX, 0i64);
                        for tid in 0..BLOCK {
                            let i = pb * BLOCK + tid;
                            pv[tid] = ve::QT::default();
                            if i < count {
                                let mut imp = [0.0f64; ve::NI];
                                imp.copy_from_slice(&cap[(i * NC + ci) * m::NI..(i * NC + ci + 1) * m::NI]);
                                ve::set_item(&mut sts[tid], mm, kk, &imp);
                                ls[tid] = ve::init(&mut sts[tid], d, n0 + i);
                                smin = smin.min(sts[tid].t0s);
                                lmax = lmax.max(ls[tid]);
                            } else {
                                ls[tid] = 0;
                            }
                        }
                        if base {
                            let pc = unsafe { std::slice::from_raw_parts_mut(pcf.get().add((ci * nbp + pb) * VT), VT) };
                            pc.iter_mut().for_each(|x| *x = 0.0);
                        }
                        if smin == i64::MAX {
                            smin = 0;
                        }
                        let mut t0 = smin;
                        while t0 < lmax + ve::DMAX {
                            let mut vcf = [ve::QT::default(); BLOCK];
                            for tid in 0..BLOCK {
                                let i = pb * BLOCK + tid;
                                let s0 = sts[tid].t0s;
                                if i < count && t0 >= s0 && t0 < ls[tid] + ve::DMAX {
                                    ve::step(&mut sts[tid], d, t0, &mut vv[tid]);
                                    let tq = t0 - ve::QDELAY[ve::Q_PV];
                                    if tq == ls[tid] - 1 && tq >= s0 {
                                        pv[tid] = vv[tid][ve::Q_PV];
                                    }
                                    let tc = t0 - ve::QDELAY[ve::Q_CF];
                                    if tc >= s0 && tc < ls[tid] {
                                        vcf[tid] = vv[tid][ve::Q_CF];
                                    }
                                }
                            }
                            if base {
                                let tc = t0 - ve::QDELAY[ve::Q_CF];
                                if tc >= 0 && (tc as usize) < VT {
                                    unsafe { *pcf.get().add((ci * nbp + pb) * VT + tc as usize) = crate::block_sum(&vcf) as f64 };
                                }
                            }
                            t0 += 1;
                        }
                        let mut vl = [ve::QT::default(); BLOCK];
                        for tid in 0..BLOCK {
                            let i = pb * BLOCK + tid;
                            if i < count {
                                let x = if ls[tid] - 1 >= sts[tid].t0s { -pv[tid] } else { -ve::QT::default() };
                                vl[tid] = x;
                                unsafe { *lpp.get().add(i * NIT + item) = x as f64 };
                                if sts[tid].err != 0 {
                                    er.add((n0 + i) as u64, sts[tid].err, sts[tid].err_cell);
                                }
                            }
                        }
                        unsafe { *plp.get().add(item * nbp + pb) = crate::block_sum(&vl) as f64 };
                    }
                    er
                })
            })
            .collect();
        hs.into_iter().map(|h| h.join().unwrap()).collect()
    });
    for e in &errs {
        er.merge(e);
    }
}

/// The GPU result from the device reductions: base[m] and dv01 from the per-item totals, cs01 from the reduced
/// cash flows (host, with mkt_price).
pub fn report_from_totals(tot_lp: &[f64], cf: &[f64], bpe: i64, d: &v::D) -> (Vec<f64>, Vec<f64>) {
    let mut dv01 = vec![0.0f64; NC * (NV - 1)];
    let mut cs01 = vec![0.0f64; NC * (NV - 1)];
    let mut st = Box::new(v::St::new());
    for ci in 0..NC {
        let mm = m::CLOSES[ci];
        let it = |k: i64| m::ITEMS.iter().position(|&x| x == (mm, k)).unwrap();
        let base = tot_lp[it(-1)];
        for kk in 1..NV {
            dv01[ci * (NV - 1) + kk - 1] = base - tot_lp[it(m::CURVES[kk])];
            cs01[ci * (NV - 1) + kk - 1] = cs01_one_route(&mut st, d, cf, ci, kk, bpe);
        }
    }
    (dv01, cs01)
}

pub fn cmd_emu(bk: &str, out: &str, inputs: &str) -> String {
    let (n, rowf, perm) = device_book(inputs, bk);
    let dtop = load_fields(inputs, m::FIELDS).materialise_by(n, &*rowf);
    let dlev = load_fields(inputs, v::FIELDS).materialise_by(n, &*rowf);
    let dt = crate::e::D { a: dtop.addrs().try_into().unwrap(), s: dtop.scalars.clone().try_into().unwrap(), stride: n as u64 };
    let dvv = vd(&dlev);
    let dv = ved(&dvv);
    let chunk = if bk == "shipped" { n } else { 8192.min(((n + BLOCK - 1) / BLOCK) * BLOCK) };
    let mut lp = vec![0.0f64; n * NIT];
    let mut tot_lp = vec![0.0f64; NIT];
    let mut cf = vec![0.0f64; NC * VT];
    let mut er = Errs::default();
    let t = Instant::now();
    let mut n0 = 0;
    let mut launches = 0;
    while n0 < n {
        let c = chunk.min(n - n0);
        let nbp = (c + BLOCK - 1) / BLOCK;
        let mut cap = vec![0.0f64; c * NC * m::NI];
        emu_top(&dt, n0, c, &mut cap, &mut er);
        let mut part_lp = vec![0.0f64; NIT * nbp];
        let mut part_cf = vec![0.0f64; NC * nbp * VT];
        emu_item(&dv, n0, c, &cap, &mut lp[n0 * NIT..(n0 + c) * NIT], &mut part_lp, &mut part_cf, &mut er);
        // the reduce kernel: blocks in order
        for it in 0..NIT {
            let mut acc = 0.0f64;
            for pb in 0..nbp {
                acc += part_lp[it * nbp + pb];
            }
            tot_lp[it] += acc;
        }
        for ci in 0..NC {
            for tt in 0..VT {
                let mut acc = 0.0f64;
                for pb in 0..nbp {
                    acc += part_cf[(ci * nbp + pb) * VT + tt];
                }
                cf[ci * VT + tt] += acc;
            }
        }
        launches += 3;
        n0 += c;
    }
    // the book's projection end: the largest item horizon (proj_len), from a CPU pass over the distinct rows
    let mut bpe = 0i64;
    {
        let mut sv = Box::new(v::St::new());
        let mut seen = std::collections::BTreeSet::new();
        for k in 0..n {
            seen.insert(rowf(k));
        }
        let dsd = load_fields(inputs, v::FIELDS);
        let ds = vd(&dsd);
        for r in seen {
            let (mm, kk) = m::ITEMS[NIT - 1];
            v::set_item(&mut sv, mm, kk, &[0.0; v::NI]);
            bpe = bpe.max(v::init(&mut sv, &ds, r));
        }
    }
    // dv01.bin / cs01.bin: base and shocked sums of the per-policy liability_pv copied back, in index order (the
    // CPU dv01 of section 10, comparable bit for bit); *_device.bin: from the device reductions (the GPU result)
    let lp = crate::to_book_order(&lp, &perm, NIT);
    crate::errs_to_book(&mut er, &perm);
    let (d1, c1) = report_from_totals(&tot_lp, &cf, bpe, &dvv);
    let (d2, c2) = report(&lp, n, &cf, bpe, &dvv);
    let secs = t.elapsed().as_secs_f64();
    let path = write_outputs(out, &lp, &d2, &c2);
    write_f64(&format!("{out}/dv01_device.bin"), &d1);
    write_f64(&format!("{out}/cs01_device.bin"), &c1);
    write_f64(&format!("{out}/cf_base.bin"), &cf);
    format!(
        "{{\"book\": \"{bk}\", \"policies\": {n}, \"precision\": \"{}\", \"chunk\": {chunk}, \"launches\": {launches}, \
         \"cpu_s\": {secs:.6}, \"errors\": {}, \"out\": \"{path}\"}}",
        m::PREC,
        er.json()
    )
}

#[cfg(not(feature = "gpu"))]
pub fn cmd_gpu(_b: &str, _o: &str, _i: &str, _p: &str) -> String {
    "{\"error\": \"built without the gpu feature\"}".into()
}
#[cfg(feature = "gpu")]
pub use crate::gpu::cmd_gpu_dv as cmd_gpu;
