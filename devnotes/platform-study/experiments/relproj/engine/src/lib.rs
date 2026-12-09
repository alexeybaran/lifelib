//! relproj engine (experiment): executes a plan written by relproj.py.
//! The plan lists variables in calculation order, each a short program over whole vectors of
//! instruments. The engine owns the month loop, the scenario loop and the threads.
//! Kernels (discount tables, bond price, par coupon) are direct code called with whole arrays.
//! Usage: relproj_engine plan.txt N S T THREADS [out.bin]
//!        relproj_engine plan.txt N S T show SCENARIO MONTH BOND
use rayon::prelude::*;
use std::io::Write;
use std::time::Instant;

const KMAX: usize = 360;
const SPR: [f64; 4] = [0.002, 0.006, 0.012, 0.025];
type Tab = [[f64; KMAX + 1]; 4];

#[derive(Clone)]
enum Reg {
    None,
    S(f64),
    V(Vec<f64>),
    T(Box<Tab>),
}

#[derive(Clone, Copy)]
enum Val<'a> {
    S(f64),
    V(&'a [f64]),
    T(&'a Tab),
}

#[derive(Clone, Copy)]
enum Src {
    R(usize),
    Prev(usize),
    Cur(usize),
    In(usize),
    Ser(usize),
    K(f64),
    N(i64),
}

struct Ins {
    op: String,
    a: Vec<Src>,
}

struct Prog {
    var: usize,
    code: Vec<Ins>,
}

struct Plan {
    names: Vec<String>,
    kinds: Vec<String>,
    inputs: Vec<String>,
    series: Vec<String>,
    outputs: Vec<usize>,
    init: Vec<Prog>,
    step: Vec<Prog>,
}

fn parse_src(tok: &str) -> Src {
    let rest = &tok[1..];
    match &tok[..1] {
        "r" => Src::R(rest.parse().unwrap()),
        "p" => Src::Prev(rest.parse().unwrap()),
        "c" => Src::Cur(rest.parse().unwrap()),
        "i" => Src::In(rest.parse().unwrap()),
        "s" => Src::Ser(rest.parse().unwrap()),
        "k" => Src::K(rest.parse().unwrap()),
        "n" => Src::N(rest.parse().unwrap()),
        _ => panic!("bad operand {tok}"),
    }
}

fn parse_plan(text: &str) -> Plan {
    let mut lines = text.lines();
    let mut head = |key: &str| -> Vec<String> {
        let l = lines.next().unwrap();
        let mut it = l.split_whitespace();
        assert_eq!(it.next().unwrap(), key);
        it.map(String::from).collect()
    };
    let (names, kinds, inputs, series) = (head("vars"), head("kinds"), head("inputs"), head("series"));
    let outputs = head("outputs").iter().map(|x| x.parse().unwrap()).collect();
    let (mut init, mut step) = (vec![], vec![]);
    while let Some(l) = lines.next() {
        let p: Vec<&str> = l.split_whitespace().collect();
        let (var, n): (usize, usize) = (p[1].parse().unwrap(), p[2].parse().unwrap());
        let mut code = vec![];
        for _ in 0..n {
            let q: Vec<&str> = lines.next().unwrap().split_whitespace().collect();
            code.push(Ins { op: q[0].to_string(), a: q[1..].iter().map(|x| parse_src(x)).collect() });
        }
        if p[0] == "init" { init.push(Prog { var, code }) } else { step.push(Prog { var, code }) }
    }
    Plan { names, kinds, inputs, series, outputs, init, step }
}

/// A price kernel supplied from outside as a C function pointer (for example a Numba cfunc):
/// (table 4x361, bucket, coupon, months, out, n).
pub type PriceFn = unsafe extern "C" fn(*const f64, *const f64, *const f64, *const f64, *mut f64, i64);

struct Data {
    ext_price: Option<PriceFn>,
    n: usize,
    inputs: Vec<Reg>,          // by plan input index
    series: Vec<Vec<Vec<f64>>>, // [series][scenario][t]
    shape: Vec<f64>,
}

struct Lcg(u64);
impl Lcg {
    fn u(&mut self) -> f64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.0 >> 11) as f64 * (1.0 / 9007199254740992.0)
    }
}

/// Same inputs as ref.py, laid out by the names the plan asks for.
fn make_data(plan: &Plan, n: usize, s: usize, t: usize) -> Data {
    let tenors = [24.0, 60.0, 120.0, 240.0, 360.0];
    let mut g = Lcg(12345);
    let (mut tenor, mut m0, mut c0, mut bucket) = (vec![], vec![], vec![], vec![]);
    for i in 0..n {
        let ten: f64 = tenors[i % 5];
        tenor.push(ten);
        m0.push((1 + (g.u() * ten) as usize) as f64);
        c0.push(0.02 + 0.04 * g.u());
        bucket.push(((i / 5) % 4) as f64);
    }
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
    let l0 = 0.006 * n as f64 * 1000.0;
    let liab: Vec<f64> = (0..=t).map(|k| l0 / (1.0 + k as f64 / 120.0)).collect();
    let shape: Vec<f64> = (0..=KMAX).map(|k| 0.01 * k as f64 / (k as f64 + 60.0)).collect();
    // inputs of the liability toy (liab_model.py), same generator as run_liab.py
    let mut g2 = Lcg(777);
    let mut lc: Vec<Vec<f64>> = vec![vec![]; 5];
    for _ in 0..n {
        lc[0].push(10000.0 + 90000.0 * g2.u());
        lc[1].push(0.01 + 0.02 * g2.u());
        lc[2].push((g2.u() * 84.0) as i64 as f64);
        lc[3].push((0.0005 + 0.002 * g2.u()) / 12.0);
        lc[4].push(0.03 + 0.05 * g2.u());
    }
    let inputs = plan.inputs.iter().map(|name| match name.as_str() {
        "av0" => Reg::V(lc[0].clone()),
        "guar" => Reg::V(lc[1].clone()),
        "sc0" => Reg::V(lc[2].clone()),
        "qx" => Reg::V(lc[3].clone()),
        "lapse0" => Reg::V(lc[4].clone()),
        "tenor" => Reg::V(tenor.clone()),
        "m0" => Reg::V(m0.clone()),
        "c0" => Reg::V(c0.clone()),
        "bucket" => Reg::V(bucket.clone()),
        "weight" => Reg::S(1.0 / n as f64),
        "curve_shape" => Reg::None,
        other => panic!("unknown input {other}"),
    }).collect();
    let series = plan.series.iter().map(|name| match name.as_str() {
        "rate" => rates.clone(),
        "liability" => vec![liab.clone(); s],
        other => panic!("unknown series {other}"),
    }).collect();
    Data { ext_price: None, n, inputs, series, shape }
}

fn val(r: &Reg) -> Val<'_> {
    match r {
        Reg::S(x) => Val::S(*x),
        Reg::V(v) => Val::V(v),
        Reg::T(t) => Val::T(t),
        Reg::None => panic!("value read before it was calculated"),
    }
}

fn vecbuf(dst: &mut Reg, n: usize) -> &mut Vec<f64> {
    if !matches!(dst, Reg::V(_)) {
        *dst = Reg::V(vec![0.0; n]);
    }
    match dst { Reg::V(v) => v, _ => unreachable!() }
}

#[inline(always)]
fn bin(dst: &mut Reg, n: usize, a: Val, b: Val, f: impl Fn(f64, f64) -> f64) {
    // Iterators, not indices: no bounds checks, so the compiler can use SIMD.
    match (a, b) {
        (Val::S(x), Val::S(y)) => *dst = Reg::S(f(x, y)),
        (Val::V(x), Val::S(y)) => vecbuf(dst, n).iter_mut().zip(x).for_each(|(d, x)| *d = f(*x, y)),
        (Val::S(x), Val::V(y)) => vecbuf(dst, n).iter_mut().zip(y).for_each(|(d, y)| *d = f(x, *y)),
        (Val::V(x), Val::V(y)) => vecbuf(dst, n).iter_mut().zip(x.iter().zip(y)).for_each(|(d, (x, y))| *d = f(*x, *y)),
        _ => panic!("table used in arithmetic"),
    }
}

#[inline(always)]
fn sel(c: f64, x: f64, y: f64) -> f64 {
    if c != 0.0 { x } else { y }
}

#[inline(always)]
fn at(v: Val, i: usize) -> f64 {
    match v { Val::S(x) => x, Val::V(x) => x[i], Val::T(_) => panic!("table used as a number") }
}

fn b2f(b: bool) -> f64 { if b { 1.0 } else { 0.0 } }

struct State {
    cur: Vec<Reg>,
    prev: Vec<Reg>,
    regs_init: Vec<Vec<Reg>>,
    regs_step: Vec<Vec<Reg>>,
}

fn exec(prog: &Prog, regs: &mut Vec<Reg>, cur: &mut [Reg], prev: &[Reg], plan: &Plan, data: &Data, scen: usize, t: usize) {
    let n = data.n;
    for (k, ins) in prog.code.iter().enumerate() {
        let (lo, hi) = regs.split_at_mut(k);
        let dst = &mut hi[0];
        let get = |s: Src| -> Val {
            match s {
                Src::R(i) => val(&lo[i]),
                Src::Prev(i) => val(&prev[i]),
                Src::Cur(i) => val(&cur[i]),
                Src::In(i) => val(&data.inputs[i]),
                Src::Ser(i) => Val::S(data.series[i][scen][t]),
                Src::K(x) => Val::S(x),
                Src::N(_) => panic!("integer operand used as a value"),
            }
        };
        let int = |s: Src| -> i64 { match s { Src::N(x) => x, _ => panic!("expected an integer") } };
        let a = &ins.a;
        match ins.op.as_str() {
            "add" => bin(dst, n, get(a[0]), get(a[1]), |x, y| x + y),
            "sub" => bin(dst, n, get(a[0]), get(a[1]), |x, y| x - y),
            "mul" => bin(dst, n, get(a[0]), get(a[1]), |x, y| x * y),
            "div" => bin(dst, n, get(a[0]), get(a[1]), |x, y| x / y),
            "min" => bin(dst, n, get(a[0]), get(a[1]), |x, y| if y < x { y } else { x }),
            "max" => bin(dst, n, get(a[0]), get(a[1]), |x, y| if y > x { y } else { x }),
            "lt" => bin(dst, n, get(a[0]), get(a[1]), |x, y| b2f(x < y)),
            "gt" => bin(dst, n, get(a[0]), get(a[1]), |x, y| b2f(x > y)),
            "eq" => bin(dst, n, get(a[0]), get(a[1]), |x, y| b2f(x == y)),
            "and" => bin(dst, n, get(a[0]), get(a[1]), |x, y| b2f(x != 0.0 && y != 0.0)),
            "copy" => match get(a[0]) {
                Val::S(x) => *dst = Reg::S(x),
                Val::V(x) => vecbuf(dst, n).copy_from_slice(x),
                Val::T(_) => panic!("copy of a table"),
            },
            "modeq" => {
                let (k, r) = (int(a[1]), int(a[2]));
                bin(dst, n, get(a[0]), Val::S(0.0), |x, _| b2f((x as i64) % k == r))
            }
            "where" => {
                let (c, x, y) = (get(a[0]), get(a[1]), get(a[2]));
                match (c, x, y) {
                    (Val::S(c), Val::S(x), Val::S(y)) => *dst = Reg::S(sel(c, x, y)),
                    (Val::V(c), Val::V(x), Val::V(y)) => vecbuf(dst, n).iter_mut().zip(c.iter().zip(x.iter().zip(y))).for_each(|(d, (c, (x, y)))| *d = sel(*c, *x, *y)),
                    (Val::V(c), Val::V(x), Val::S(y)) => vecbuf(dst, n).iter_mut().zip(c.iter().zip(x)).for_each(|(d, (c, x))| *d = sel(*c, *x, y)),
                    (Val::V(c), Val::S(x), Val::V(y)) => vecbuf(dst, n).iter_mut().zip(c.iter().zip(y)).for_each(|(d, (c, y))| *d = sel(*c, x, *y)),
                    (Val::V(c), Val::S(x), Val::S(y)) => vecbuf(dst, n).iter_mut().zip(c).for_each(|(d, c)| *d = sel(*c, x, y)),
                    (c, x, y) => { let d = vecbuf(dst, n); for i in 0..n { d[i] = sel(at(c, i), at(x, i), at(y, i)); } }
                }
            }
            "sum" => {
                let mut s = 0.0;
                match get(a[0]) { Val::V(x) => for v in x { s += *v; }, Val::S(x) => s = x, _ => panic!() }
                *dst = Reg::S(s);
            }
            // ---- kernels: direct code, whole arrays per call
            "dftab" => {
                let r = at(get(a[0]), 0);
                if !matches!(dst, Reg::T(_)) { *dst = Reg::T(Box::new([[0.0; KMAX + 1]; 4])); }
                if let Reg::T(tab) = dst {
                    for b in 0..4 { for k in 0..=KMAX {
                        tab[b][k] = (-(r + data.shape[k] + SPR[b]) * (k as f64 / 12.0)).exp();
                    } }
                }
            }
            "price" => {
                let (Val::T(tab), Val::V(bucket), Val::V(c), Val::V(m)) = (get(a[0]), get(a[1]), get(a[2]), get(a[3])) else { panic!("price: bad operands") };
                let d = vecbuf(dst, n);
                if let Some(f) = data.ext_price {
                    unsafe { f(tab.as_ptr() as *const f64, bucket.as_ptr(), c.as_ptr(), m.as_ptr(), d.as_mut_ptr(), n as i64) };
                    continue;
                }
                for i in 0..n {
                    let row = &tab[bucket[i] as usize];
                    let mi = m[i] as i64;
                    let (mut acc, mut k) = (0.0, mi);
                    while k > 0 { acc += row[k as usize]; k -= 6; }
                    d[i] = c[i] * 0.5 * acc + row[mi as usize];
                }
            }
            "par" => {
                let (Val::T(tab), Val::V(bucket), Val::V(tenor)) = (get(a[0]), get(a[1]), get(a[2])) else { panic!("par: bad operands") };
                let only = get(a[3]);
                let d = vecbuf(dst, n);
                for i in 0..n {
                    if at(only, i) == 0.0 { d[i] = 0.0; continue; }
                    let row = &tab[bucket[i] as usize];
                    let ten = tenor[i] as usize;
                    let (mut acc, mut k) = (0.0, 6);
                    while k <= ten { acc += row[k]; k += 6; }
                    d[i] = 2.0 * (1.0 - row[ten]) / acc;
                }
            }
            other => panic!("unknown operation {other}"),
        }
    }
    let last = regs.len() - 1;
    // store the result as the variable's value for this month (broadcast a scalar if needed)
    if plan.kinds[prog.var] == "vec" {
        if let Reg::S(x) = regs[last] {
            let d = vecbuf(&mut cur[prog.var], n);
            d.iter_mut().for_each(|v| *v = x);
            return;
        }
    }
    std::mem::swap(&mut cur[prog.var], &mut regs[last]);
}

fn new_state(plan: &Plan) -> State {
    let nv = plan.names.len();
    State {
        cur: vec![Reg::None; nv],
        prev: vec![Reg::None; nv],
        regs_init: plan.init.iter().map(|p| vec![Reg::None; p.code.len()]).collect(),
        regs_step: plan.step.iter().map(|p| vec![Reg::None; p.code.len()]).collect(),
    }
}

/// One scenario. `watch` = (month, instrument): print every variable there (explain on request).
fn run_scenario(plan: &Plan, data: &Data, scen: usize, t_end: usize, watch: Option<(usize, usize)>) -> Vec<Vec<f64>> {
    let mut st = new_state(plan);
    let mut out = vec![vec![0.0; t_end]; plan.outputs.len()];
    for (p, prog) in plan.init.iter().enumerate() {
        exec(prog, &mut st.regs_init[p], &mut st.cur, &st.prev, plan, data, scen, 0);
    }
    std::mem::swap(&mut st.cur, &mut st.prev);
    for t in 1..=t_end {
        for (p, prog) in plan.step.iter().enumerate() {
            exec(prog, &mut st.regs_step[p], &mut st.cur, &st.prev, plan, data, scen, t);
        }
        for (o, &v) in plan.outputs.iter().enumerate() {
            out[o][t - 1] = at(val(&st.cur[v]), 0);
        }
        if let Some((tw, i)) = watch {
            if tw == t {
                for (v, name) in plan.names.iter().enumerate() {
                    match &st.cur[v] {
                        Reg::S(x) => println!("{name:16} {x:?}"),
                        Reg::V(x) => println!("{name:16} {:?}", x[i]),
                        _ => {}
                    }
                }
            }
        }
        std::mem::swap(&mut st.cur, &mut st.prev);
    }
    out
}

/// Command line entry (see the usage at the top of this file).
pub fn cli_main() {
    let a: Vec<String> = std::env::args().collect();
    let t0 = Instant::now();
    let plan = parse_plan(&std::fs::read_to_string(&a[1]).unwrap());
    let load = t0.elapsed().as_secs_f64();
    let (n, s, t): (usize, usize, usize) = (a[2].parse().unwrap(), a[3].parse().unwrap(), a[4].parse().unwrap());
    let data = make_data(&plan, n, s, t);
    if a[5] == "show" {
        let p: Vec<usize> = a[6..9].iter().map(|x| x.parse().unwrap()).collect();
        run_scenario(&plan, &data, p[0], p[1], Some((p[1], p[2])));
        return;
    }
    let threads: usize = a[5].parse().unwrap();
    let t0 = Instant::now();
    let res = run_batch(&plan, &data, s, t, threads);
    let dt = t0.elapsed().as_secs_f64();
    let mut chk = 0.0;
    for r in &res { for i in 0..t { chk += r[0][i] + r[1][i]; } }
    println!("relproj-engine N={n} S={s} T={t} threads={threads} compute_s={dt:.4} plan_load_s={load:.5} checksum={chk:?}");
    if a.len() > 6 {
        let mut fh = std::io::BufWriter::new(std::fs::File::create(&a[6]).unwrap());
        for o in 0..2 { for r in &res { for x in &r[o] { fh.write_all(&x.to_le_bytes()).unwrap(); } } }
    }
}

fn run_batch(plan: &Plan, data: &Data, s: usize, t: usize, threads: usize) -> Vec<Vec<Vec<f64>>> {
    let pool = rayon::ThreadPoolBuilder::new().num_threads(threads).build().unwrap();
    pool.install(|| (0..s).into_par_iter().map(|sc| run_scenario(plan, data, sc, t, None)).collect())
}

/// In-process entry: plan text in, outputs out (each output S x T, concatenated).
pub fn run_plan(plan_text: &str, n: usize, s: usize, t: usize, threads: usize, ext_price: Option<PriceFn>) -> Vec<f64> {
    let plan = parse_plan(plan_text);
    let mut data = make_data(&plan, n, s, t);
    data.ext_price = ext_price;
    let res = run_batch(&plan, &data, s, t, threads);
    let mut out = Vec::new();
    for o in 0..plan.outputs.len() { for r in &res { out.extend_from_slice(&r[o]); } }
    out
}

#[cfg(feature = "python")]
mod py {
    use pyo3::prelude::*;
    use pyo3::types::PyBytes;

    /// run(plan, n, s, t, threads, price_kernel=0) -> bytes of float64.
    /// `price_kernel` is the address of a C function (0 = the built-in kernel).
    /// The interpreter lock is released for the whole batch.
    #[pyfunction]
    #[pyo3(signature = (plan, n, s, t, threads, price_kernel=0))]
    fn run<'py>(py: Python<'py>, plan: &str, n: usize, s: usize, t: usize, threads: usize, price_kernel: usize) -> Bound<'py, PyBytes> {
        let ext: Option<super::PriceFn> = if price_kernel == 0 { None } else { Some(unsafe { std::mem::transmute::<usize, super::PriceFn>(price_kernel) }) };
        let out = py.detach(|| super::run_plan(plan, n, s, t, threads, ext));
        let bytes: Vec<u8> = out.iter().flat_map(|x| x.to_le_bytes()).collect();
        PyBytes::new(py, &bytes)
    }

    #[pymodule(gil_used = false)]
    fn relproj_engine(m: &Bound<'_, PyModule>) -> PyResult<()> {
        m.add_function(wrap_pyfunction!(run, m)?)
    }
}
