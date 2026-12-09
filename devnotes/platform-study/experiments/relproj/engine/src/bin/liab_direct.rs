//! The liability toy of liab_model.py written directly in Rust, two ways:
//!   seq   one sequential loop per policy (the form the owner wants to avoid for big models)
//!   memo  every variable a memoised recursive cell with a dense cache (the modelx form,
//!         compiled; one relationship per cell, order by demand)
//! Usage: liab_direct seq|memo N S T THREADS [out.bin]
use rayon::prelude::*;
use std::io::Write;
use std::time::Instant;

struct Lcg(u64);
impl Lcg {
    fn u(&mut self) -> f64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.0 >> 11) as f64 * (1.0 / 9007199254740992.0)
    }
}

#[derive(Clone, Copy)]
struct Pol { av0: f64, guar: f64, sc0: f64, qx: f64, lapse0: f64 }

fn fmax(x: f64, y: f64) -> f64 { if y > x { y } else { x } }
fn fmin(x: f64, y: f64) -> f64 { if y < x { y } else { x } }

/// Sequential form: all variables of one policy stepped in one loop body.
fn policy_seq(p: &Pol, rate: &[f64], infl: &[f64], t_end: usize, cf: &mut [f64], av: &mut [f64]) {
    let (mut mort, mut scm, mut pols, mut avpp) = (p.qx, p.sc0, 1.0, p.av0);
    for t in 1..=t_end {
        mort *= 1.001;
        scm = fmax(scm - 1.0, 0.0);
        let sc_rate = 0.07 * scm / 84.0;
        let cred = fmax(p.guar, rate[t] - 0.015);
        let shortfall = fmax(rate[t] - cred - sc_rate, 0.0);
        let lapse_rate = fmin(p.lapse0 * (1.0 + 20.0 * shortfall), 1.0) / 12.0;
        let deaths = pols * mort;
        let lapses = (pols - deaths) * lapse_rate;
        let expense = pols * 5.0 * infl[t];
        pols = pols - deaths - lapses;
        avpp = avpp + avpp * cred / 12.0;
        cf[t] += deaths * avpp + lapses * avpp * (1.0 - sc_rate) + expense;
        av[t] += pols * avpp;
    }
}

/// Memoised form: a dense cache per cell; each cell states one relationship.
struct Cells<'a> { p: Pol, rate: &'a [f64], infl: &'a [f64], tn: usize, val: Vec<f64>, has: Vec<bool> }

macro_rules! cell {
    ($name:ident, $id:expr, |$s:ident, $t:ident| $body:expr) => {
        fn $name(&mut self, t: usize) -> f64 {
            let k = $id * self.tn + t;
            if self.has[k] { return self.val[k]; }
            let $s = &mut *self;
            let $t = t;
            let v = $body;
            self.val[k] = v;
            self.has[k] = true;
            v
        }
    };
}

impl<'a> Cells<'a> {
    cell!(mort_rate, 0, |s, t| if t == 0 { s.p.qx } else { s.mort_rate(t - 1) * 1.001 });
    cell!(sc_months, 1, |s, t| if t == 0 { s.p.sc0 } else { fmax(s.sc_months(t - 1) - 1.0, 0.0) });
    cell!(sc_rate, 2, |s, t| 0.07 * s.sc_months(t) / 84.0);
    cell!(cred_rate, 3, |s, t| fmax(s.p.guar, s.rate[t] - 0.015));
    cell!(lapse_rate, 4, |s, t| {
        let shortfall = fmax(s.rate[t] - s.cred_rate(t) - s.sc_rate(t), 0.0);
        fmin(s.p.lapse0 * (1.0 + 20.0 * shortfall), 1.0) / 12.0
    });
    cell!(deaths, 5, |s, t| s.pols_if(t - 1) * s.mort_rate(t));
    cell!(lapses, 6, |s, t| (s.pols_if(t - 1) - s.deaths(t)) * s.lapse_rate(t));
    cell!(pols_if, 7, |s, t| if t == 0 { 1.0 } else { s.pols_if(t - 1) - s.deaths(t) - s.lapses(t) });
    cell!(interest, 8, |s, t| s.av_pp(t - 1) * s.cred_rate(t) / 12.0);
    cell!(av_pp, 9, |s, t| if t == 0 { s.p.av0 } else { s.av_pp(t - 1) + s.interest(t) });
    cell!(death_benefit, 10, |s, t| s.deaths(t) * s.av_pp(t));
    cell!(surrender_benefit, 11, |s, t| s.lapses(t) * s.av_pp(t) * (1.0 - s.sc_rate(t)));
    cell!(expense, 12, |s, t| s.pols_if(t - 1) * 5.0 * s.infl[t]);
    cell!(net_cf, 13, |s, t| s.death_benefit(t) + s.surrender_benefit(t) + s.expense(t));
}
const NCELLS: usize = 14;

fn scenario(mode: &str, pols: &[Pol], rate: &[f64], t_end: usize) -> (Vec<f64>, Vec<f64>) {
    let mut infl = vec![1.0; t_end + 1];
    for t in 1..=t_end { infl[t] = infl[t - 1] * 1.0016515813019202; }
    let (mut cf, mut av) = (vec![0.0; t_end + 1], vec![0.0; t_end + 1]);
    if mode == "seq" {
        for p in pols { policy_seq(p, rate, &infl, t_end, &mut cf, &mut av); }
    } else {
        let tn = t_end + 1;
        let mut c = Cells { p: pols[0], rate, infl: &infl, tn, val: vec![0.0; NCELLS * tn], has: vec![false; NCELLS * tn] };
        for p in pols {
            c.p = *p;
            c.has.iter_mut().for_each(|h| *h = false);
            for t in 1..=t_end {
                cf[t] += c.net_cf(t);
                av[t] += c.pols_if(t) * c.av_pp(t);
            }
        }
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
    let mode = a[1].as_str();
    let (n, s, t, threads): (usize, usize, usize, usize) =
        (a[2].parse().unwrap(), a[3].parse().unwrap(), a[4].parse().unwrap(), a[5].parse().unwrap());
    // rates: the generator of ref.py (it first draws 2 numbers per bond)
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
    let pols: Vec<Pol> = (0..n).map(|_| Pol {
        av0: 10000.0 + 90000.0 * g2.u(), guar: 0.01 + 0.02 * g2.u(), sc0: (g2.u() * 84.0) as i64 as f64,
        qx: (0.0005 + 0.002 * g2.u()) / 12.0, lapse0: 0.03 + 0.05 * g2.u() }).collect();
    rayon::ThreadPoolBuilder::new().num_threads(threads).build_global().unwrap();
    let t0 = Instant::now();
    let res: Vec<(Vec<f64>, Vec<f64>)> = rates.par_iter().map(|r| scenario(mode, &pols, r, t)).collect();
    let dt = t0.elapsed().as_secs_f64();
    let evals = (n * s * t) as f64 * 19.0;
    println!("liab-{mode} N={n} S={s} T={t} threads={threads} compute_s={dt:.4} ns_per_variable_value={:.2}", dt * 1e9 / evals);
    if a.len() > 6 {
        let mut fh = std::io::BufWriter::new(std::fs::File::create(&a[6]).unwrap());
        for (cf, _) in &res { for x in cf { fh.write_all(&x.to_le_bytes()).unwrap(); } }
        for (_, pv) in &res { for x in pv { fh.write_all(&x.to_le_bytes()).unwrap(); } }
    }
}
