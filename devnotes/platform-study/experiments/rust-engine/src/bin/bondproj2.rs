// Usage: bondproj2 N S T THREADS [out.bin]      fast batch
//        bondproj2 N S T explain SCENARIO BOND FIRST LAST
use bondproj_engine::*;
use std::io::Write;
use std::time::Instant;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (n, s, t): (usize, usize, usize) = (a[1].parse().unwrap(), a[2].parse().unwrap(), a[3].parse().unwrap());
    let inp = make_inputs(n, s, t);
    if a[4] == "explain" {
        let p: Vec<usize> = a[5..9].iter().map(|x| x.parse().unwrap()).collect();
        let t0 = Instant::now();
        let rows = explain(&inp, p[0], p[1], p[2]..=p[3]);
        let dt = t0.elapsed().as_secs_f64();
        for (name, month, value) in &rows {
            println!("month {month:3}  {name:24} {value:?}");
        }
        eprintln!("explain: {} rows in {dt:.4} s", rows.len());
        return;
    }
    let threads: usize = a[4].parse().unwrap();
    let t0 = Instant::now();
    let out = run_batch(&inp, t, threads);
    let dt = t0.elapsed().as_secs_f64();
    let mut chk = 0.0;
    for i in 0..s * t {
        chk += out[i] + out[s * t + i];
    }
    println!("rust-engine N={n} S={s} T={t} threads={threads} compute_s={dt:.4} checksum={chk:?}");
    if a.len() > 5 {
        let mut fh = std::io::BufWriter::new(std::fs::File::create(&a[5]).unwrap());
        for x in &out {
            fh.write_all(&x.to_le_bytes()).unwrap();
        }
    }
}
