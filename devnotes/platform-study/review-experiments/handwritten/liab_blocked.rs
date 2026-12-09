//! Review experiment: the liability toy of experiments/relproj/liab_model.py as a hand-written
//! loop in the layout a performance-minded author would choose: time outer, a block of policies
//! inner, state in structure-of-arrays form. Same arithmetic and same summation order as
//! liab_direct.rs `seq` (sums over policies in index order), so the output must be bit-equal.
//! Single file, no dependencies:  rustc -C opt-level=3 [-C target-cpu=native] liab_blocked.rs
//! Usage: liab_blocked N S T THREADS BLOCK [out.bin]
use std::io::Write;
use std::time::Instant;

struct Lcg(u64);
impl Lcg {
    fn u(&mut self) -> f64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.0 >> 11) as f64 * (1.0 / 9007199254740992.0)
    }
}
#[inline(always)] fn fmax(x: f64, y: f64) -> f64 { if y > x { y } else { x } }
#[inline(always)] fn fmin(x: f64, y: f64) -> f64 { if y < x { y } else { x } }

struct Book { av0: Vec<f64>, guar: Vec<f64>, sc0: Vec<f64>, qx: Vec<f64>, lapse0: Vec<f64> }

fn scenario(bk: &Book, rate: &[f64], t_end: usize, block: usize) -> (Vec<f64>, Vec<f64>) {
    let n = bk.av0.len();
    let mut infl = vec![1.0; t_end + 1];
    for t in 1..=t_end { infl[t] = infl[t - 1] * 1.0016515813019202; }
    let (mut cf, mut av) = (vec![0.0; t_end + 1], vec![0.0; t_end + 1]);
    let (mut mort, mut scm, mut pols, mut avpp) = (vec![0.0; block], vec![0.0; block], vec![0.0; block], vec![0.0; block]);
    let (mut ncf, mut avv) = (vec![0.0; block], vec![0.0; block]);
    let mut lo = 0;
    while lo < n {
        let b = block.min(n - lo);
        let (guar, lapse0) = (&bk.guar[lo..lo + b], &bk.lapse0[lo..lo + b]);
        mort[..b].copy_from_slice(&bk.qx[lo..lo + b]);
        scm[..b].copy_from_slice(&bk.sc0[lo..lo + b]);
        avpp[..b].copy_from_slice(&bk.av0[lo..lo + b]);
        pols[..b].iter_mut().for_each(|x| *x = 1.0);
        for t in 1..=t_end {
            let (r, inf) = (rate[t], infl[t]);
            for i in 0..b {
                let m = mort[i] * 1.001;
                let s = fmax(scm[i] - 1.0, 0.0);
                let sc_rate = 0.07 * s / 84.0;
                let cred = fmax(guar[i], r - 0.015);
                let shortfall = fmax(r - cred - sc_rate, 0.0);
                let lapse_rate = fmin(lapse0[i] * (1.0 + 20.0 * shortfall), 1.0) / 12.0;
                let p0 = pols[i];
                let deaths = p0 * m;
                let lapses = (p0 - deaths) * lapse_rate;
                let expense = p0 * 5.0 * inf;
                let p1 = p0 - deaths - lapses;
                let a1 = avpp[i] + avpp[i] * cred / 12.0;
                ncf[i] = deaths * a1 + lapses * a1 * (1.0 - sc_rate) + expense;
                avv[i] = p1 * a1;
                mort[i] = m; scm[i] = s; pols[i] = p1; avpp[i] = a1;
            }
            // sums in index order: the numerical contract of the study. Because blocks are
            // processed in index order and each month's total is extended block by block,
            // the additions happen in the same order as in the per-policy loop.
            let (mut c, mut a) = (cf[t], av[t]);
            for i in 0..b { c += ncf[i]; a += avv[i]; }
            cf[t] = c; av[t] = a;
        }
        lo += b;
    }
    let (mut disc, mut pv) = (1.0, 0.0);
    let mut pvs = vec![0.0; t_end];
    for t in 1..=t_end {
        disc = disc / (1.0 + rate[t] / 12.0);
        pv = pv + cf[t] * disc;
        pvs[t - 1] = pv;
    }
    (cf[1..].to_vec(), pvs)
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (n, s, t, threads, block): (usize, usize, usize, usize, usize) =
        (a[1].parse().unwrap(), a[2].parse().unwrap(), a[3].parse().unwrap(), a[4].parse().unwrap(), a[5].parse().unwrap());
    let mut g = Lcg(12345);
    let tenors = [24.0, 60.0, 120.0, 240.0, 360.0];
    for i in 0..n { let _ = 1 + (g.u() * tenors[i % 5]) as usize; let _ = g.u(); }
    let (sq3, sq12) = (3.0f64.sqrt(), (1.0f64 / 12.0).sqrt());
    let mut rates = vec![vec![0.0; t + 1]; s];
    for path in rates.iter_mut() {
        let mut r = 0.03;
        path[0] = r;
        for x in path.iter_mut().skip(1) {
            let z = (g.u() + g.u() + g.u() + g.u() - 2.0) * sq3;
            r = r + 0.05 * (0.03 - r) / 12.0 + 0.01 * sq12 * z;
            *x = r;
        }
    }
    let mut g2 = Lcg(777);
    let mut bk = Book { av0: vec![], guar: vec![], sc0: vec![], qx: vec![], lapse0: vec![] };
    for _ in 0..n {
        bk.av0.push(10000.0 + 90000.0 * g2.u());
        bk.guar.push(0.01 + 0.02 * g2.u());
        bk.sc0.push((g2.u() * 84.0) as i64 as f64);
        bk.qx.push((0.0005 + 0.002 * g2.u()) / 12.0);
        bk.lapse0.push(0.03 + 0.05 * g2.u());
    }
    let t0 = Instant::now();
    let mut res: Vec<(Vec<f64>, Vec<f64>)> = vec![(vec![], vec![]); s];
    let per = (s + threads - 1) / threads;
    std::thread::scope(|sc| {
        for (chunk, rs) in res.chunks_mut(per).zip(rates.chunks(per)) {
            let bk = &bk;
            sc.spawn(move || { for (o, r) in chunk.iter_mut().zip(rs) { *o = scenario(bk, r, t, block); } });
        }
    });
    let dt = t0.elapsed().as_secs_f64();
    println!("liab-blocked N={n} S={s} T={t} threads={threads} block={block} compute_s={dt:.4} ns_per_variable_value={:.3}", dt * 1e9 / ((n * s * t) as f64 * 19.0));
    if a.len() > 6 {
        let mut fh = std::io::BufWriter::new(std::fs::File::create(&a[6]).unwrap());
        for (cf, _) in &res { for x in cf { fh.write_all(&x.to_le_bytes()).unwrap(); } }
        for (_, pv) in &res { for x in pv { fh.write_all(&x.to_le_bytes()).unwrap(); } }
    }
}
