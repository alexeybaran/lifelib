"""Methods 2 and 5: compensated / pairwise summation and double-single ("float-float") arithmetic in float32.

Float-float (a value as hi + lo, both float32) with the error-free transformations TwoSum and TwoProd. TwoProd uses
a fused multiply-add (fmaf on a GPU); here the FMA is emulated exactly (a float32 x float32 product is exact in
float64). Algorithms: Joldes, Muller, Popescu (2017), "Tight and rigorous error bounds for basic building blocks of
double-word arithmetic": AccurateDWPlusDW (20 flops), DWTimesDW3 with FMA (9 flops), DWTimesFP3 (6 flops).

    python3 ff_study.py   -> out/ff_study.json and printed tables
Everything here is measured on the CPU in numpy float32 (bit-identical to IEEE binary32 on a GPU for + - * and FMA).
"""
import json, math, os
import numpy as np

f32, f64 = np.float32, np.float64
FLOPS = {"two_sum": 6, "fast_two_sum": 3, "two_prod_fma": 2, "ff_add": 20, "ff_mul": 9, "ff_mul_f": 6,
         "kahan_add": 4, "neumaier_add": 7}           # float32 operations per call (Joldes et al. 2017)


def fma(a, b, c):
    return f32(f64(a) * f64(b) + f64(c))


def two_sum(a, b):
    s = f32(a + b); bb = f32(s - a)
    return s, f32(f32(a - f32(s - bb)) + f32(b - bb))


def fast_two_sum(a, b):
    s = f32(a + b)
    return s, f32(b - f32(s - a))


def two_prod(a, b):
    p = f32(a * b)
    return p, fma(a, b, -p)


def ff_add(x, y):
    sh, sl = two_sum(x[0], y[0]); th, tl = two_sum(x[1], y[1])
    c = f32(sl + th); vh, vl = fast_two_sum(sh, c)
    w = f32(tl + vl)
    return fast_two_sum(vh, w)


def ff_mul(x, y):
    ch, cl1 = two_prod(x[0], y[0])
    tl0 = f32(x[1] * y[1]); tl1 = fma(x[0], y[1], tl0); cl2 = fma(x[1], y[0], tl1)
    cl3 = f32(cl1 + cl2)
    return fast_two_sum(ch, cl3)


def ff(x):
    h = f32(x); return (h, f32(f64(x) - f64(h)))


def ffv(x):
    return f64(x[0]) + f64(x[1])


def accuracy():
    rng = np.random.default_rng(1)
    ea, em = [], []
    for _ in range(20000):
        a, b = rng.uniform(0.5, 2) * 10 ** rng.uniform(-3, 4), rng.uniform(-2, 2) * 10 ** rng.uniform(-3, 4)
        A, B = ff(a), ff(b)
        ra = ffv(A) + ffv(B); rm = ffv(A) * ffv(B)
        if ra != 0: ea.append(abs(ffv(ff_add(A, B)) - ra) / abs(ra))
        em.append(abs(ffv(ff_mul(A, B)) - rm) / abs(rm))
    u = 2.0 ** -24
    return {"ff_add_rel_max": max(ea), "ff_mul_rel_max": max(em), "in_units_u2": [max(ea) / u ** 2, max(em) / u ** 2],
            "bits_add": -math.log2(max(ea)), "bits_mul": -math.log2(max(em))}


def account_value(rate_ann=0.03, months=495, prem=100000.0):
    """av(t) = av(t-1) * (1 + r_mth), r_mth from the annual rate: four ways, error at maturity against float64."""
    r64 = (1 + rate_ann) ** (1 / 12) - 1
    out = {}
    # (a) model as written, float32: r = (1+i)^(1/12) - 1 ; av *= (1 + r)
    r = f32(f32(np.power(f32(1) + f32(rate_ann), f32(1 / 12))) - f32(1))
    av = f32(prem)
    for _ in range(months): av = f32(av * f32(f32(1) + r))
    ref = prem * (1 + r64) ** months
    out["f32 as written"] = abs(float(av) - ref) / ref
    # (b) stable rate, still factor form
    r = f32(np.expm1(f32(np.log1p(f32(rate_ann)) * f32(1 / 12))))
    av = f32(prem)
    for _ in range(months): av = f32(av * f32(f32(1) + r))
    out["f32 stable rate, av*(1+r)"] = abs(float(av) - ref) / ref
    # (c) stable rate, excess form av + av*r
    av = f32(prem)
    for _ in range(months): av = f32(av + f32(av * r))
    out["f32 stable rate, av + av*r"] = abs(float(av) - ref) / ref
    # (d) float-float account, rate from float64 once per policy (hoisted), split into hi+lo
    R = ff(r64); A = ff(prem)
    for _ in range(months): A = ff_add(A, ff_mul(A, R))
    out["float-float av, ff rate"] = abs(ffv(A) - ref) / ref
    out["rel error of the monthly rate: as written, stable"] = [
        abs(float(f32(f32(np.power(f32(1) + f32(rate_ann), f32(1 / 12))) - f32(1))) - r64) / r64,
        abs(float(f32(np.expm1(f32(np.log1p(f32(rate_ann)) * f32(1 / 12))))) - r64) / r64]
    return out


def sums():
    """A present value accumulated month by month (495 terms of mixed sign and size) in float32: sequential, Kahan,
    Neumaier, pairwise, float-float; error relative to the sum of |terms| and to |sum|."""
    rng = np.random.default_rng(7)
    res = {}
    for case in ("liability-like", "net cash flow, cancelling"):
        errs = {k: [] for k in ("sequential", "kahan", "neumaier", "pairwise", "float-float")}
        for trial in range(200):
            t = np.arange(495)
            disc = np.exp(-0.035 * t / 12)
            pols = np.exp(-0.06 * t / 12)
            if case == "liability-like":
                cf = -pols * (300 + 40 * rng.standard_normal(495)); cf[0] += 1e5; cf[-1] -= 4e4 * pols[-1] * 10
            else:
                cf = pols * (500 * rng.standard_normal(495)); cf[0] += 1e5; cf[-1] -= 1e5 * pols[-1] / disc[-1] * 0.97
            x = (cf * disc).astype(np.float32)
            exact = math.fsum(float(v) for v in x); scale = sum(abs(float(v)) for v in x)
            s = f32(0)
            for v in x: s = f32(s + v)
            errs["sequential"].append(abs(float(s) - exact))
            s = f32(0); c = f32(0)
            for v in x:
                y = f32(v - c); tt = f32(s + y); c = f32(f32(tt - s) - y); s = tt
            errs["kahan"].append(abs(float(s) - exact))
            s = f32(0); c = f32(0)
            for v in x:
                tt = f32(s + v)
                c = f32(c + (f32(f32(s - tt) + v) if abs(s) >= abs(v) else f32(f32(v - tt) + s))); s = tt
            errs["neumaier"].append(abs(float(f32(s + c)) - exact))
            def pw(a):
                if len(a) <= 8:
                    s = f32(0)
                    for v in a: s = f32(s + v)
                    return s
                m = len(a) // 2
                return f32(pw(a[:m]) + pw(a[m:]))
            errs["pairwise"].append(abs(float(pw(x)) - exact))
            A = (f32(0), f32(0))
            for v in x: A = ff_add(A, (v, f32(0)))
            errs["float-float"].append(abs(ffv(A) - exact))
        res[case] = {"rel_to_sum_abs_terms_max": {k: max(v) / scale for k, v in errs.items()},
                     "sum_over_sum_abs": abs(exact) / scale}
    return res


if __name__ == "__main__":
    out = {"flops_per_op": FLOPS, "accuracy": accuracy(), "account_value_495_months": account_value(),
           "account_value_731_months_5pct": account_value(0.055, 731), "sums": sums()}
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "ff_study.json"), "w"),
              indent=1)
    print(json.dumps(out, indent=1))
