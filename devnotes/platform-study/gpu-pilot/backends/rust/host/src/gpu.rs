//! The GPU form's host: cudarc (CUDA driver API, libcuda loaded at run time; no CUDA Toolkit needed). It loads the
//! PTX that rustc's NVPTX back end made from the kernel crate (the driver JIT-compiles it for the device: that is
//! `compile_s`), uploads the materialised book, runs it in chunks (main kernel + reduce kernel per chunk), and
//! copies back the totals (and the shipped book's per-policy results and discrete cells).
#![allow(deprecated)]
use crate::{book_n, out_name, write_f64, write_i64, Data, Errs, BLOCK};
use crate::m::{NA, NK, NQ, T};
use cudarc::driver::{CudaContext, CudaSlice, DevicePtr, LaunchConfig, PushKernelArg};
use cudarc::nvrtc::Ptx;
use std::time::Instant;

const WARPS: usize = BLOCK / 32;

fn up(stream: &std::sync::Arc<cudarc::driver::CudaStream>, a: &crate::Arr, bytes: &mut usize) -> CudaSlice<u8> {
    let b = a.bytes();
    *bytes += b.len();
    stream.memcpy_stod(b).expect("upload")
}

pub fn cmd_gpu(book: &str, out: &str, inputs: &str, ptx: &str) -> String {
    match run(book, out, inputs, ptx) {
        Ok(s) => s,
        Err(e) => format!("{{\"error\": {}}}", serde_json::to_string(&e).unwrap()),
    }
}

fn run(book: &str, out: &str, inputs: &str, ptx: &str) -> Result<String, String> {
    let er = |e: cudarc::driver::DriverError| format!("CUDA driver: {e:?}");
    let n = book_n(book);
    let shipped = book == "shipped";
    let tl = T as usize;
    let base = crate::load(inputs);
    let data: Data = base.materialise(n);
    let ctx = CudaContext::new(0).map_err(er)?;
    let dev = ctx.name().unwrap_or_default();
    let stream = ctx.default_stream();
    // compile: the driver JIT-compiles the PTX for this device
    let t = Instant::now();
    let src = std::fs::read_to_string(ptx).map_err(|e| format!("{ptx}: {e}"))?;
    let module = ctx.load_module(Ptx::from_src(src)).map_err(er)?;
    let kmain = module.load_function("rb_main").map_err(er)?;
    let kred = module.load_function("rb_reduce").map_err(er)?;
    ctx.synchronize().map_err(er)?;
    let compile_s = t.elapsed().as_secs_f64();
    // upload the book
    let mut bytes = 0usize;
    let t = Instant::now();
    let arrs: Vec<CudaSlice<u8>> = data.arrays.iter().map(|(a, _)| up(&stream, a, &mut bytes)).collect();
    let mut a = [0u64; NA];
    for (k, x) in arrs.iter().enumerate() {
        let (p, _g) = x.device_ptr(&stream);
        a[k] = p as u64;
    }
    let dstruct = crate::m::D { a, s: data.scalars.clone().try_into().unwrap(), stride: n as u64 };
    let dbytes: Vec<u8> = unsafe {
        std::slice::from_raw_parts(&dstruct as *const crate::m::D as *const u8, std::mem::size_of::<crate::m::D>()).to_vec()
    };
    let dd = stream.memcpy_stod(&dbytes).map_err(er)?;
    bytes += dbytes.len();
    stream.synchronize().map_err(er)?;
    let h2d_s = t.elapsed().as_secs_f64();
    let dptr = dd.device_ptr(&stream).0 as u64;
    // chunk: the shipped book in one launch; otherwise about 0.25 s per launch, from a first chunk of 8,192
    let max_chunk = 262_144usize;
    let alloc = |c: usize, bytes: &mut usize| -> Result<(CudaSlice<f64>, CudaSlice<f64>), String> {
        let nb = (c + BLOCK - 1) / BLOCK;
        *bytes += nb * NQ * tl * 8 + nb * (WARPS * NQ + BLOCK) * 8;
        Ok((stream.alloc_zeros::<f64>(nb * NQ * tl).map_err(er)?, stream.alloc_zeros::<f64>(nb * (WARPS * NQ + BLOCK)).map_err(er)?))
    };
    let mut totals = stream.alloc_zeros::<f64>(NQ * tl).map_err(er)?;
    let mut errinfo = stream.alloc_zeros::<u64>(3).map_err(er)?;
    bytes += NQ * tl * 8 + 24;
    let (perpol, discd) = if shipped {
        bytes += n * NQ * tl * 8 + n * NK.max(1) * tl * 8;
        (Some(stream.alloc_zeros::<f64>(n * NQ * tl).map_err(er)?), Some(stream.alloc_zeros::<i64>(n * NK.max(1) * tl).map_err(er)?))
    } else {
        (None, None)
    };
    let ppp = perpol.as_ref().map_or(0u64, |x| x.device_ptr(&stream).0 as u64);
    let dkp = discd.as_ref().map_or(0u64, |x| x.device_ptr(&stream).0 as u64);
    let totp = totals.device_ptr(&stream).0 as u64;
    let errp = errinfo.device_ptr(&stream).0 as u64;
    let launch_chunk = |n0: usize, c: usize, part: u64, scr: u64| -> Result<(), String> {
        let nb = (c + BLOCK - 1) / BLOCK;
        let cfg = LaunchConfig { grid_dim: (nb as u32, 1, 1), block_dim: (BLOCK as u32, 1, 1), shared_mem_bytes: 0 };
        let (n0u, cu) = (n0 as u64, c as u32);
        let mut b = stream.launch_builder(&kmain);
        b.arg(&dptr).arg(&n0u).arg(&cu).arg(&part).arg(&ppp).arg(&dkp).arg(&scr).arg(&errp);
        unsafe { b.launch(cfg) }.map_err(er)?;
        let nbu = nb as u32;
        let nqt = NQ * tl;
        let cfg2 = LaunchConfig { grid_dim: (((nqt + 255) / 256) as u32, 1, 1), block_dim: (256, 1, 1), shared_mem_bytes: 0 };
        let mut b2 = stream.launch_builder(&kred);
        b2.arg(&part).arg(&nbu).arg(&totp);
        unsafe { b2.launch(cfg2) }.map_err(er)?;
        Ok(())
    };
    let chunk = if shipped {
        n
    } else {
        let c0 = 8192.min(n);
        let (p, s) = alloc(c0, &mut 0)?;
        let pp = p.device_ptr(&stream).0 as u64;
        let sp = s.device_ptr(&stream).0 as u64;
        launch_chunk(0, c0, pp, sp)?; // first launch (module warm-up)
        stream.synchronize().map_err(er)?;
        let t = Instant::now();
        launch_chunk(0, c0, pp, sp)?;
        stream.synchronize().map_err(er)?;
        let dt = t.elapsed().as_secs_f64().max(1e-6);
        let c = ((c0 as f64) * 0.25 / dt) as usize;
        (c.clamp(1024, max_chunk) / BLOCK) * BLOCK
    };
    let (part, scr) = alloc(chunk.min(((n + BLOCK - 1) / BLOCK) * BLOCK), &mut bytes)?;
    let partp = part.device_ptr(&stream).0 as u64;
    let scrp = scr.device_ptr(&stream).0 as u64;
    let reps: usize = std::env::var("PILOT_REPS").ok().and_then(|x| x.parse().ok()).unwrap_or(3);
    let mut runs = Vec::new();
    let mut launches = 0;
    let zero_tot: Vec<f64> = vec![0.0; NQ * tl];
    for _ in 0..reps + 1 {
        stream.memcpy_htod(&zero_tot, &mut totals).map_err(er)?;
        stream.memcpy_htod(&[0u64, 0, u64::MAX], &mut errinfo).map_err(er)?;
        stream.synchronize().map_err(er)?;
        let t = Instant::now();
        launches = 0;
        let mut n0 = 0;
        while n0 < n {
            let c = chunk.min(n - n0);
            launch_chunk(n0, c, partp, scrp)?;
            launches += 2;
            n0 += c;
        }
        stream.synchronize().map_err(er)?;
        runs.push(t.elapsed().as_secs_f64());
    }
    let t = Instant::now();
    let tot: Vec<f64> = stream.memcpy_dtov(&totals).map_err(er)?;
    let ei: Vec<u64> = stream.memcpy_dtov(&errinfo).map_err(er)?;
    let pp: Option<Vec<f64>> = match &perpol { Some(x) => Some(stream.memcpy_dtov(x).map_err(er)?), None => None };
    let dk: Option<Vec<i64>> = match &discd { Some(x) => Some(stream.memcpy_dtov(x).map_err(er)?), None => None };
    let d2h_s = t.elapsed().as_secs_f64();
    std::fs::create_dir_all(out).map_err(|e| e.to_string())?;
    let path = format!("{out}/{}", out_name(book, n));
    if shipped {
        write_f64(&path, pp.as_ref().unwrap());
        let dk = dk.unwrap();
        write_i64(&format!("{out}/discrete_shipped.bin"), &dk[..n * NK * tl]);
    } else {
        write_f64(&path, &tot);
    }
    let mut errs = Errs::default();
    errs.policies = ei[0];
    errs.flags = ei[1];
    if ei[0] > 0 {
        errs.first = Some((ei[2] >> 24, (ei[2] & 0xff_ffff) as i64));
    }
    let warm = runs[0];
    let rr = &runs[1..];
    let best = rr.iter().cloned().fold(f64::INFINITY, f64::min);
    Ok(format!(
        "{{\"route\": \"native\", \"book\": \"{book}\", \"policies\": {n}, \"precision\": \"{}\", \"device\": {}, \
         \"compile_s\": {compile_s:.6}, \"h2d_s\": {h2d_s:.6}, \"warmup_s\": {warm:.6}, \"runs_s\": {}, \"best_s\": {best:.6}, \
         \"d2h_s\": {d2h_s:.6}, \"peak_device_mb\": {:.3}, \"chunk\": {chunk}, \"launches\": {launches}, \
         \"policies_per_s\": {:.1}, \"errors\": {}, \"out\": \"{path}\"}}",
        crate::m::PREC,
        serde_json::to_string(&dev).unwrap(),
        crate::fmt_list(rr),
        bytes as f64 / 1048576.0,
        n as f64 / best,
        errs.json()
    ))
}

/// DV01 on the GPU (BACKEND-SPEC section 10): per chunk of C policies, rb_top (one thread per policy: the policy
/// level, captured imports), rb_item (one thread per item and policy, item-major: 39 * ceil(C / 128) blocks),
/// rb_reduce_dv (per-item liability_pv and per-close net_cf totals, blocks in order). The per-policy liability_pv
/// stays on the device for the whole book and is copied back once.
#[cfg(feature = "levels")]
pub fn cmd_gpu_dv(book: &str, out: &str, inputs: &str, ptx: &str) -> String {
    match run_dv(book, out, inputs, ptx) {
        Ok(s) => s,
        Err(e) => format!("{{\"error\": {}}}", serde_json::to_string(&e).unwrap()),
    }
}

#[cfg(feature = "levels")]
fn run_dv(bk: &str, out: &str, inputs: &str, ptx: &str) -> Result<String, String> {
    use crate::dv::{self, v, NC, NIT, VT};
    use crate::m;
    let er = |e: cudarc::driver::DriverError| format!("CUDA driver: {e:?}");
    let (n, rowf) = dv::book(bk);
    let dtop = crate::load_fields(inputs, m::FIELDS).materialise_by(n, &*rowf);
    let dlev = crate::load_fields(inputs, v::FIELDS).materialise_by(n, &*rowf);
    let dshipped = crate::load_fields(inputs, v::FIELDS);
    let dvh = dv::vd(&dshipped);
    let ctx = CudaContext::new(0).map_err(er)?;
    let dev = ctx.name().unwrap_or_default();
    let stream = ctx.default_stream();
    let t = Instant::now();
    let src = std::fs::read_to_string(ptx).map_err(|e| format!("{ptx}: {e}"))?;
    let module = ctx.load_module(Ptx::from_src(src)).map_err(er)?;
    let ktop = module.load_function("rb_top").map_err(er)?;
    let kitem = module.load_function("rb_item").map_err(er)?;
    let kred = module.load_function("rb_reduce_dv").map_err(er)?;
    ctx.synchronize().map_err(er)?;
    let compile_s = t.elapsed().as_secs_f64();
    let mut bytes = 0usize;
    let t = Instant::now();
    let up_d = |data: &Data, bytes: &mut usize| -> Result<(Vec<CudaSlice<u8>>, Vec<u64>), String> {
        let arrs: Vec<CudaSlice<u8>> = data.arrays.iter().map(|(a, _)| up(&stream, a, bytes)).collect();
        let ptrs = arrs.iter().map(|x| x.device_ptr(&stream).0 as u64).collect();
        Ok((arrs, ptrs))
    };
    let (_ta, tp) = up_d(&dtop, &mut bytes)?;
    let (_la, lpp) = up_d(&dlev, &mut bytes)?;
    let td = m::D { a: tp.try_into().unwrap(), s: dtop.scalars.clone().try_into().unwrap(), stride: n as u64 };
    let ld = v::D { a: lpp.try_into().unwrap(), s: dlev.scalars.clone().try_into().unwrap(), stride: n as u64 };
    let tb: Vec<u8> = unsafe { std::slice::from_raw_parts(&td as *const m::D as *const u8, std::mem::size_of::<m::D>()).to_vec() };
    let lb: Vec<u8> = unsafe { std::slice::from_raw_parts(&ld as *const v::D as *const u8, std::mem::size_of::<v::D>()).to_vec() };
    let tdd = stream.memcpy_stod(&tb).map_err(er)?;
    let ldd = stream.memcpy_stod(&lb).map_err(er)?;
    stream.synchronize().map_err(er)?;
    let h2d_s = t.elapsed().as_secs_f64();
    let (tdp, ldp) = (tdd.device_ptr(&stream).0 as u64, ldd.device_ptr(&stream).0 as u64);
    let lpd = stream.alloc_zeros::<f64>(n * NIT).map_err(er)?;
    let mut totlp = stream.alloc_zeros::<f64>(NIT).map_err(er)?;
    let mut cfd = stream.alloc_zeros::<f64>(NC * VT).map_err(er)?;
    let mut errinfo = stream.alloc_zeros::<u64>(3).map_err(er)?;
    bytes += n * NIT * 8 + NIT * 8 + NC * VT * 8 + 24;
    let (lpdp, totp, cfp, errp) = (lpd.device_ptr(&stream).0 as u64, totlp.device_ptr(&stream).0 as u64,
                                   cfd.device_ptr(&stream).0 as u64, errinfo.device_ptr(&stream).0 as u64);
    let alloc = |c: usize, bytes: &mut usize| -> Result<Vec<CudaSlice<f64>>, String> {
        let nbp = (c + BLOCK - 1) / BLOCK;
        let sizes = [c * NC * m::NI, NIT * nbp, NC * nbp * VT, NIT * nbp * (WARPS + 2 * BLOCK)];
        *bytes += sizes.iter().sum::<usize>() * 8;
        sizes.iter().map(|&s| stream.alloc_zeros::<f64>(s.max(1)).map_err(er)).collect()
    };
    let launch = |n0: usize, c: usize, bufs: &[u64; 4]| -> Result<(), String> {
        let nbp = (c + BLOCK - 1) / BLOCK;
        let (n0u, cu, nbpu, vtu) = (n0 as u64, c as u32, nbp as u32, VT as u32);
        let lp_chunk = lpdp + (n0 * NIT * 8) as u64;
        let cfg = LaunchConfig { grid_dim: (nbp as u32, 1, 1), block_dim: (BLOCK as u32, 1, 1), shared_mem_bytes: 0 };
        let mut b = stream.launch_builder(&ktop);
        b.arg(&tdp).arg(&n0u).arg(&cu).arg(&bufs[0]).arg(&errp);
        unsafe { b.launch(cfg) }.map_err(er)?;
        let cfg = LaunchConfig { grid_dim: ((NIT * nbp) as u32, 1, 1), block_dim: (BLOCK as u32, 1, 1), shared_mem_bytes: 0 };
        let mut b = stream.launch_builder(&kitem);
        b.arg(&ldp).arg(&n0u).arg(&cu).arg(&nbpu).arg(&vtu).arg(&bufs[0]).arg(&lp_chunk).arg(&bufs[1]).arg(&bufs[2]).arg(&bufs[3]).arg(&errp);
        unsafe { b.launch(cfg) }.map_err(er)?;
        let k = NIT + NC * VT;
        let cfg = LaunchConfig { grid_dim: (((k + 255) / 256) as u32, 1, 1), block_dim: (256, 1, 1), shared_mem_bytes: 0 };
        let mut b = stream.launch_builder(&kred);
        b.arg(&bufs[1]).arg(&bufs[2]).arg(&nbpu).arg(&vtu).arg(&totp).arg(&cfp);
        unsafe { b.launch(cfg) }.map_err(er)?;
        Ok(())
    };
    let ptrs = |v: &Vec<CudaSlice<f64>>| -> [u64; 4] {
        [0, 1, 2, 3].map(|k| v[k].device_ptr(&stream).0 as u64)
    };
    let chunk = if bk == "shipped" || n <= 8192 {
        ((n + BLOCK - 1) / BLOCK) * BLOCK
    } else {
        let c0 = 8192;
        let bufs = alloc(c0, &mut 0)?;
        let p = ptrs(&bufs);
        launch(0, c0, &p)?;
        stream.synchronize().map_err(er)?;
        let t = Instant::now();
        launch(0, c0, &p)?;
        stream.synchronize().map_err(er)?;
        let dt = t.elapsed().as_secs_f64().max(1e-6);
        (((c0 as f64) * 0.25 / dt) as usize).clamp(1024, 262_144) / BLOCK * BLOCK
    };
    let bufs = alloc(chunk.min(((n + BLOCK - 1) / BLOCK) * BLOCK), &mut bytes)?;
    let bp = ptrs(&bufs);
    let reps: usize = std::env::var("PILOT_REPS").ok().and_then(|x| x.parse().ok()).unwrap_or(3);
    let mut runs = Vec::new();
    let mut launches = 0;
    for _ in 0..reps + 1 {
        stream.memcpy_htod(&vec![0.0f64; NIT], &mut totlp).map_err(er)?;
        stream.memcpy_htod(&vec![0.0f64; NC * VT], &mut cfd).map_err(er)?;
        stream.memcpy_htod(&[0u64, 0, u64::MAX], &mut errinfo).map_err(er)?;
        stream.synchronize().map_err(er)?;
        let t = Instant::now();
        launches = 0;
        let mut n0 = 0;
        while n0 < n {
            let c = chunk.min(n - n0);
            launch(n0, c, &bp)?;
            launches += 3;
            n0 += c;
        }
        stream.synchronize().map_err(er)?;
        runs.push(t.elapsed().as_secs_f64());
    }
    let t = Instant::now();
    let lp: Vec<f64> = stream.memcpy_dtov(&lpd).map_err(er)?;
    let tot: Vec<f64> = stream.memcpy_dtov(&totlp).map_err(er)?;
    let cf: Vec<f64> = stream.memcpy_dtov(&cfd).map_err(er)?;
    let ei: Vec<u64> = stream.memcpy_dtov(&errinfo).map_err(er)?;
    let d2h_s = t.elapsed().as_secs_f64();
    // the book's projection end (host, from the distinct rows), then the report
    let mut bpe = 0i64;
    let mut sv = Box::new(v::St::new());
    let mut seen = std::collections::BTreeSet::new();
    for k in 0..n {
        seen.insert(rowf(k));
    }
    for r in seen {
        let (mm, kk) = m::ITEMS[NIT - 1];
        v::set_item(&mut sv, mm, kk, &[0.0; v::NI]);
        bpe = bpe.max(v::init(&mut sv, &dvh, r));
    }
    let (d1, c1) = dv::report_from_totals(&tot, &cf, bpe, &dvh);
    let (d2, c2) = dv::report(&lp, n, &cf, bpe, &dvh);
    let path = dv::write_outputs(out, &lp, &d2, &c2);
    write_f64(&format!("{out}/dv01_device.bin"), &d1);
    write_f64(&format!("{out}/cs01_device.bin"), &c1);
    let mut errs = Errs::default();
    errs.policies = ei[0];
    errs.flags = ei[1];
    if ei[0] > 0 {
        errs.first = Some((ei[2] >> 24, (ei[2] & 0xff_ffff) as i64));
    }
    let rr = &runs[1..];
    let best = rr.iter().cloned().fold(f64::INFINITY, f64::min);
    Ok(format!(
        "{{\"route\": \"native\", \"book\": \"{bk}\", \"policies\": {n}, \"items_per_policy\": {NIT}, \"precision\": \"{}\", \"device\": {}, \
         \"compile_s\": {compile_s:.6}, \"h2d_s\": {h2d_s:.6}, \"warmup_s\": {:.6}, \"runs_s\": {}, \"best_s\": {best:.6}, \
         \"d2h_s\": {d2h_s:.6}, \"peak_device_mb\": {:.3}, \"chunk\": {chunk}, \"launches\": {launches}, \
         \"policies_per_s\": {:.1}, \"errors\": {}, \"out\": \"{path}\"}}",
        m::PREC,
        serde_json::to_string(&dev).unwrap(),
        runs[0],
        crate::fmt_list(rr),
        bytes as f64 / 1048576.0,
        n as f64 / best,
        errs.json()
    ))
}
