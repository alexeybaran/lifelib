//! Toy engine: the "bondproj" kernel as a library with
//!  - typed indices (a month count cannot be passed where a bucket is expected),
//!  - an Observer, so one source gives a fast run and an explain-on-request trace,
//!  - an optional deterministic exp (feature `det-math`),
//!  - an optional Python binding (feature `python`).
use rayon::prelude::*;

pub const KMAX: usize = 360;
const TENORS: [u32; 5] = [24, 60, 120, 240, 360];
const SPR: [f64; 4] = [0.002, 0.006, 0.012, 0.025];

/// Months to maturity. A distinct type: it cannot be mixed up with a bucket or a bond index.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Months(pub u32);
/// Spread bucket, 0..4.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Bucket(pub u8);

#[cfg(feature = "det-math")]
#[inline(always)]
fn exp(x: f64) -> f64 {
    libm::exp(x)
}
#[cfg(not(feature = "det-math"))]
#[inline(always)]
fn exp(x: f64) -> f64 {
    x.exp()
}

/// Discount factors for one month of one scenario: one row per bucket.
pub struct DfTable([[f64; KMAX + 1]; 4]);
impl DfTable {
    #[inline(always)]
    pub fn at(&self, b: Bucket, k: Months) -> f64 {
        self.0[b.0 as usize][k.0 as usize]
    }
    fn fill(&mut self, r: f64, shape: &[f64]) {
        for b in 0..4 {
            for k in 0..=KMAX {
                self.0[b][k] = exp(-(r + shape[k] + SPR[b]) * (k as f64 / 12.0));
            }
        }
    }
}

/// Price per unit of a fixed-rate bond: the formula a trace points to.
#[inline(always)]
pub fn bond_price(df: &DfTable, b: Bucket, coupon: f64, m: Months) -> f64 {
    let mut a = 0.0;
    let mut k = m.0 as i32;
    while k > 0 {
        a += df.at(b, Months(k as u32));
        k -= 6;
    }
    coupon * 0.5 * a + df.at(b, m)
}

/// Par coupon of a new bond of the given tenor.
#[inline(always)]
pub fn par_coupon(df: &DfTable, b: Bucket, tenor: Months) -> f64 {
    let mut a = 0.0;
    let mut k = 6;
    while k <= tenor.0 {
        a += df.at(b, Months(k));
        k += 6;
    }
    2.0 * (1.0 - df.at(b, tenor)) / a
}

/// Receives named intermediate values. The fast run uses `NoObs`, which compiles to nothing.
pub trait Observer {
    fn rec(&mut self, name: &'static str, month: usize, bond: usize, value: f64);
}
pub struct NoObs;
impl Observer for NoObs {
    #[inline(always)]
    fn rec(&mut self, _: &'static str, _: usize, _: usize, _: f64) {}
}
/// Records every named value of one bond (and the portfolio-level values, bond = usize::MAX).
pub struct Trace {
    pub bond: usize,
    pub months: std::ops::RangeInclusive<usize>,
    pub rows: Vec<(&'static str, usize, f64)>,
}
impl Observer for Trace {
    fn rec(&mut self, name: &'static str, month: usize, bond: usize, value: f64) {
        if (bond == self.bond || bond == usize::MAX) && self.months.contains(&month) {
            self.rows.push((name, month, value));
        }
    }
}

struct Lcg(u64);
impl Lcg {
    fn u(&mut self) -> f64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.0 >> 11) as f64 * (1.0 / 9007199254740992.0)
    }
}

pub struct Inputs {
    pub tenor: Vec<Months>,
    pub m0: Vec<Months>,
    pub c0: Vec<f64>,
    pub bucket: Vec<Bucket>,
    pub w: f64,
    pub rates: Vec<Vec<f64>>,
    pub liab: Vec<f64>,
    pub shape: Vec<f64>,
}

pub fn make_inputs(n: usize, s: usize, t: usize) -> Inputs {
    let mut g = Lcg(12345);
    let (mut tenor, mut m0, mut c0, mut bucket) = (vec![], vec![], vec![], vec![]);
    for i in 0..n {
        let ten = TENORS[i % 5];
        tenor.push(Months(ten));
        m0.push(Months(1 + (g.u() * ten as f64) as u32));
        c0.push(0.02 + 0.04 * g.u());
        bucket.push(Bucket(((i / 5) % 4) as u8));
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

/// One scenario. Returns (market value, cash) per month. All state is local to the call:
/// two runs cannot share a book, and nothing is cached between runs.
pub fn run_scenario<O: Observer>(inp: &Inputs, rate: &[f64], t_end: usize, obs: &mut O) -> (Vec<f64>, Vec<f64>) {
    const ALL: usize = usize::MAX;
    let n = inp.m0.len();
    let mut m = inp.m0.clone();
    let mut c = inp.c0.clone();
    let mut units = vec![1000.0; n];
    let mut v = vec![0.0; n];
    let mut cash = 0.0;
    let mut df = DfTable([[0.0; KMAX + 1]; 4]);
    let (mut out_mv, mut out_cash) = (vec![0.0; t_end], vec![0.0; t_end]);
    for t in 1..=t_end {
        df.fill(rate[t], &inp.shape);
        obs.rec("rate", t, ALL, rate[t]);
        for i in 0..n {
            m[i] = Months(m[i].0 - 1);
            if m[i].0 % 6 == 0 {
                let coupon_cash = units[i] * c[i] * 0.5;
                obs.rec("coupon_cash", t, i, coupon_cash);
                cash += coupon_cash;
            }
            if m[i].0 == 0 {
                obs.rec("redemption", t, i, units[i]);
                cash += units[i];
                units[i] = 0.0;
                c[i] = par_coupon(&df, inp.bucket[i], inp.tenor[i]);
                obs.rec("new_coupon_rate", t, i, c[i]);
                m[i] = inp.tenor[i];
            }
        }
        cash -= inp.liab[t];
        obs.rec("liability_paid", t, ALL, inp.liab[t]);
        let mut mv = 0.0;
        for i in 0..n {
            v[i] = bond_price(&df, inp.bucket[i], c[i], m[i]);
            obs.rec("months_to_maturity", t, i, m[i].0 as f64);
            obs.rec("coupon_rate", t, i, c[i]);
            obs.rec("price", t, i, v[i]);
            obs.rec("units_before_rebalance", t, i, units[i]);
            mv += units[i] * v[i];
        }
        let excess = cash - 0.02 * (mv + cash);
        obs.rec("cash_before_rebalance", t, ALL, cash);
        obs.rec("excess_cash", t, ALL, excess);
        if excess > 0.0 {
            for i in 0..n {
                units[i] += excess * inp.w / v[i];
            }
            cash -= excess;
            mv += excess;
        } else if excess < 0.0 && mv > 0.0 {
            let f = (-excess / mv).min(1.0);
            obs.rec("sale_fraction", t, ALL, f);
            for u in units.iter_mut() {
                *u *= 1.0 - f;
            }
            cash += f * mv;
            mv -= f * mv;
        }
        if obs_wants_units::<O>() {
            for i in 0..n {
                obs.rec("units", t, i, units[i]);
            }
        }
        obs.rec("market_value", t, ALL, mv);
        obs.rec("cash", t, ALL, cash);
        out_mv[t - 1] = mv;
        out_cash[t - 1] = cash;
    }
    (out_mv, out_cash)
}

#[inline(always)]
fn obs_wants_units<O: Observer>() -> bool {
    std::mem::size_of::<O>() != 0
}

/// All scenarios on `threads` threads. Returns S x T market values then S x T cash.
pub fn run_batch(inp: &Inputs, t_end: usize, threads: usize) -> Vec<f64> {
    let pool = rayon::ThreadPoolBuilder::new().num_threads(threads).build().unwrap();
    let res: Vec<(Vec<f64>, Vec<f64>)> =
        pool.install(|| inp.rates.par_iter().map(|rate| run_scenario(inp, rate, t_end, &mut NoObs)).collect());
    let mut out = Vec::with_capacity(2 * res.len() * t_end);
    for (mv, _) in &res {
        out.extend_from_slice(mv);
    }
    for (_, cash) in &res {
        out.extend_from_slice(cash);
    }
    out
}

/// Explain on request: every named value of one bond in one scenario, for the months asked.
pub fn explain(inp: &Inputs, scenario: usize, bond: usize, months: std::ops::RangeInclusive<usize>) -> Vec<(&'static str, usize, f64)> {
    let t_end = *months.end();
    let mut tr = Trace { bond, months, rows: vec![] };
    run_scenario(inp, &inp.rates[scenario], t_end, &mut tr);
    tr.rows
}

#[cfg(feature = "python")]
mod py {
    use pyo3::prelude::*;
    use pyo3::types::PyBytes;

    /// run(n, s, t, threads) -> bytes of float64: S x T market values, then S x T cash.
    /// The GIL is released while the batch runs.
    #[pyfunction]
    fn run<'py>(py: Python<'py>, n: usize, s: usize, t: usize, threads: usize) -> Bound<'py, PyBytes> {
        let out = py.detach(|| {
            let inp = super::make_inputs(n, s, t);
            super::run_batch(&inp, t, threads)
        });
        let bytes: Vec<u8> = out.iter().flat_map(|x| x.to_le_bytes()).collect();
        PyBytes::new(py, &bytes)
    }

    /// explain(n, s, t, scenario, bond, first_month, last_month) -> list of (name, month, value).
    #[pyfunction]
    fn explain(n: usize, s: usize, t: usize, scenario: usize, bond: usize, first: usize, last: usize) -> Vec<(&'static str, usize, f64)> {
        let inp = super::make_inputs(n, s, t);
        super::explain(&inp, scenario, bond, first..=last)
    }

    #[pymodule(gil_used = false)]
    fn bondproj_engine(m: &Bound<'_, PyModule>) -> PyResult<()> {
        m.add_function(wrap_pyfunction!(run, m)?)?;
        m.add_function(wrap_pyfunction!(explain, m)?)?;
        Ok(())
    }
}
