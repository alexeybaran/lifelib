//! Toy kernel "bondproj" in Rust. Same contract as ref.py.
//! Usage: bondproj N S T THREADS [out.bin]
use rayon::prelude::*;
use std::io::Write;
use std::time::Instant;

const TENORS: [usize; 5] = [24, 60, 120, 240, 360];
const SPR: [f64; 4] = [0.002, 0.006, 0.012, 0.025];
const KMAX: usize = 360;

struct Lcg(u64);
impl Lcg {
    fn u(&mut self) -> f64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.0 >> 11) as f64 * (1.0 / 9007199254740992.0)
    }
}

struct Inputs {
    tenor: Vec<usize>,
    m0: Vec<usize>,
    c0: Vec<f64>,
    bucket: Vec<usize>,
    w: f64,
    rates: Vec<Vec<f64>>,
    liab: Vec<f64>,
    shape: Vec<f64>,
}

fn make_inputs(n: usize, s: usize, t: usize) -> Inputs {
    let mut g = Lcg(12345);
    let (mut tenor, mut m0, mut c0, mut bucket) = (vec![0; n], vec![0; n], vec![0.0; n], vec![0; n]);
    for i in 0..n {
        tenor[i] = TENORS[i % 5];
        m0[i] = 1 + (g.u() * tenor[i] as f64) as usize;
        c0[i] = 0.02 + 0.04 * g.u();
        bucket[i] = (i / 5) % 4;
    }
    let sq3 = 3.0f64.sqrt();
    let sq12 = (1.0f64 / 12.0).sqrt();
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
    let l0 = 0.006 * n as f64 * 1000.0;
    let liab = (0..=t).map(|k| l0 / (1.0 + k as f64 / 120.0)).collect();
    let shape = (0..=KMAX).map(|k| 0.01 * k as f64 / (k as f64 + 60.0)).collect();
    Inputs { tenor, m0, c0, bucket, w: 1.0 / n as f64, rates, liab, shape }
}

/// One scenario: returns (market value, cash) per month.
fn run_scenario(inp: &Inputs, rate: &[f64], t_end: usize) -> (Vec<f64>, Vec<f64>) {
    let n = inp.m0.len();
    let mut m = inp.m0.clone();
    let mut c = inp.c0.clone();
    let mut units = vec![1000.0; n];
    let mut v = vec![0.0; n];
    let mut cash = 0.0;
    let mut df = [[0.0f64; KMAX + 1]; 4];
    let (mut out_mv, mut out_cash) = (vec![0.0; t_end], vec![0.0; t_end]);
    for t in 1..=t_end {
        let r = rate[t];
        for b in 0..4 {
            for k in 0..=KMAX {
                df[b][k] = (-(r + inp.shape[k] + SPR[b]) * (k as f64 / 12.0)).exp();
            }
        }
        for i in 0..n {
            m[i] -= 1;
            let mi = m[i];
            if mi % 6 == 0 {
                cash += units[i] * c[i] * 0.5;
            }
            if mi == 0 {
                cash += units[i];
                units[i] = 0.0;
                let ten = inp.tenor[i];
                let d = &df[inp.bucket[i]];
                let mut a = 0.0;
                for k in (6..=ten).step_by(6) {
                    a += d[k];
                }
                c[i] = 2.0 * (1.0 - d[ten]) / a;
                m[i] = ten;
            }
        }
        cash -= inp.liab[t];
        let mut mv = 0.0;
        for i in 0..n {
            let d = &df[inp.bucket[i]];
            let mi = m[i];
            let mut a = 0.0;
            let mut k = mi;
            while k > 0 {
                a += d[k];
                k = k.saturating_sub(6);
            }
            v[i] = c[i] * 0.5 * a + d[mi];
            mv += units[i] * v[i];
        }
        let excess = cash - 0.02 * (mv + cash);
        if excess > 0.0 {
            for i in 0..n {
                units[i] += excess * inp.w / v[i];
            }
            cash -= excess;
            mv += excess;
        } else if excess < 0.0 && mv > 0.0 {
            let f = (-excess / mv).min(1.0);
            for u in units.iter_mut() {
                *u *= 1.0 - f;
            }
            cash += f * mv;
            mv -= f * mv;
        }
        out_mv[t - 1] = mv;
        out_cash[t - 1] = cash;
    }
    (out_mv, out_cash)
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (n, s, t, threads): (usize, usize, usize, usize) =
        (a[1].parse().unwrap(), a[2].parse().unwrap(), a[3].parse().unwrap(), a[4].parse().unwrap());
    let inp = make_inputs(n, s, t);
    rayon::ThreadPoolBuilder::new().num_threads(threads).build_global().unwrap();
    let t0 = Instant::now();
    let res: Vec<(Vec<f64>, Vec<f64>)> =
        inp.rates.par_iter().map(|rate| run_scenario(&inp, rate, t)).collect();
    let dt = t0.elapsed().as_secs_f64();
    let mut chk = 0.0;
    for (mv, cash) in &res {
        for i in 0..t {
            chk += mv[i] + cash[i];
        }
    }
    println!("rust N={n} S={s} T={t} threads={threads} compute_s={dt:.4} checksum={chk:?}");
    if a.len() > 5 {
        let mut fh = std::io::BufWriter::new(std::fs::File::create(&a[5]).unwrap());
        for (mv, _) in &res {
            for x in mv {
                fh.write_all(&x.to_le_bytes()).unwrap();
            }
        }
        for (_, cash) in &res {
            for x in cash {
                fh.write_all(&x.to_le_bytes()).unwrap();
            }
        }
    }
}
