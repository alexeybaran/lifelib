fn ulp64(a: f64, b: f64) -> u64 { if a == b { 0 } else { let (x, y) = (a.to_bits() as i64, b.to_bits() as i64); (x - y).unsigned_abs() } }
fn ulp32(a: f32, b: f32) -> u64 { if a == b { 0 } else { let (x, y) = (a.to_bits() as i32, b.to_bits() as i32); (x - y).unsigned_abs() as u64 } }
fn main() {
    let mut s: u64 = 0x9E3779B97F4A7C15;
    let mut rnd = || { s ^= s << 13; s ^= s >> 7; s ^= s << 17; (s >> 11) as f64 / (1u64 << 53) as f64 };
    let (mut e64, mut l64, mut e32, mut l32) = ([0u64; 4], [0u64; 4], [0u64; 4], [0u64; 4]);
    let mut p32 = [0u64; 4];
    let n = 2_000_000;
    for _ in 0..n {
        // magnitudes 1e-12 .. 1e1, both signs (log1p needs x > -1)
        let m = 10f64.powf(-12.0 + 13.0 * rnd());
        let x = if rnd() < 0.5 { -m } else { m };
        let xl = if x < 0.0 { -(m.min(0.999)) } else { m };
        let d = ulp64(libm::expm1(x), x.exp_m1()); e64[d.min(3) as usize] += 1;
        let d = ulp64(libm::log1p(xl), xl.ln_1p()); l64[d.min(3) as usize] += 1;
        let (xf, xlf) = (x as f32, xl as f32);
        let d = ulp32(libm::expm1f(xf), xf.exp_m1()); e32[d.min(3) as usize] += 1;
        let d = ulp32(libm::log1pf(xlf), xlf.ln_1p()); l32[d.min(3) as usize] += 1;
        // powf as the models use it: base in (0, 3), exponent in (-40, 40) (e.g. (1 + i) ** (1/12), v ** t)
        let (b, e) = ((3.0 * rnd()) as f32, (80.0 * rnd() - 40.0) as f32);
        let d = ulp32(libm::powf(b, e), b.powf(e)); p32[d.min(3) as usize] += 1;
    }
    println!("{n} random arguments, |x| from 1e-12 to 10, both signs; libm crate (GPU) vs glibc (CPU), ulp difference counts [0, 1, 2, >=3]");
    println!("expm1 f64 {:?}\nlog1p f64 {:?}\nexpm1f f32 {:?}\nlog1pf f32 {:?}", e64, l64, e32, l32);
    println!("powf f32 (base 0..3, exponent -40..40) {:?}", p32);
}
