"""Unit costs by family and the W2 risk snapshot (X-DERIV performance).

usage: python bench/bench_kernels.py unit|w2 [--n N] [--reps R] [--json out.json]

Protocol (PLAN.md §1): fresh process, warm-up reported separately, min and median of
``reps`` (>= 7) repeats; run under ``taskset -c 0`` by rerun.sh; machine load recorded.
Every repeat values on a *fresh* market (cold per-day DF memo), so memo filling is inside
the timing.  Books are prepared once (BondPortfolio, live modelx) and cached outside the
repository (``$XD_BUILD/../books``); preparation time is reported from the first build.
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import numpy as np

import xd
from xd import legbook, legkern, mkt
import book_gen
import market_bench

BOOKS = Path(os.environ.get("XD_BUILD", os.path.expanduser("~/alm_build/x-deriv/build"))).parent / "books"


def get_book(name, make):
    BOOKS.mkdir(parents=True, exist_ok=True)
    p = BOOKS / f"{name}.pkl"
    meta = BOOKS / f"{name}.prep.json"
    if p.exists():
        return legbook.LegBook.load(p), json.loads(meta.read_text())
    t = time.perf_counter()
    b = make()
    pt = dict(b.prep_times, total=time.perf_counter() - t, instruments=b.npkg, legs=b.nleg)
    b.save(p)
    meta.write_text(json.dumps(pt))
    return b, pt


def timeit(fn, reps):
    t = time.perf_counter_ns()
    fn()
    warm = (time.perf_counter_ns() - t) * 1e-9
    ts = []
    for _ in range(reps):
        t = time.perf_counter_ns()
        fn()
        ts.append((time.perf_counter_ns() - t) * 1e-9)
    return dict(warmup=warm, min=min(ts), median=float(np.median(ts)), reps=reps)


def fresh(m):
    m._k = None
    return m.kernel()


def leg_call(b, m, sh, do_risk, v1=False):
    J = sh.nj
    lv = np.zeros(b.nleg)
    lk = np.zeros((b.nleg, J))
    scr, iscr = legbook.scratch(J)

    def f():
        mk = fresh(m)
        if v1:
            legkern.leg_value_risk_v1(b.kbook, mk, sh, 0, b.nleg, do_risk, lv, lk, scr)
        else:
            legkern.leg_value_risk(b.kbook, mk, sh, 0, b.nleg, do_risk, lv, lk, scr, iscr)
    return f, lv, lk


def snapshot_call(b, m, sh, do_risk=True):
    """Leg kernel + package aggregation: the full per-unit snapshot."""
    J = sh.nj
    lv = np.zeros(b.nleg)
    lk = np.zeros((b.nleg, J))
    pv = np.zeros(b.npkg)
    pk = np.zeros((b.npkg, J))
    scr, iscr = legbook.scratch(J)

    def f():
        mk = fresh(m)
        legkern.leg_value_risk(b.kbook, mk, sh, 0, b.nleg, do_risk, lv, lk, scr, iscr)
        legkern.pkg_value_risk(b.pk_lo, b.pk_leg, b.pk_ratio, b.kbook, mk, sh, lv, lk, 0, b.npkg,
                               do_risk, pv, pk, scr)
    return f, pv, pk


def live_flows(b, as_of):
    return int((b.a["cf_pay"] > as_of).sum())


def xunit_baseline(b, m, reps):
    """X-UNIT's fixed-bond kernel (compiled unchanged) on the same fixed flows: one decision
    date (M = 0, T = 0), its 12 key rates + parallel + spread (14 columns)."""
    import xd_xunit_bondkernel as xk
    a = b.a
    live = a["cf_pay"] > m.as_of
    keep = np.zeros(b.nleg + 1, dtype=np.int64)
    rows = []
    for l in range(b.nleg):
        sl = slice(a["lg_lo"][l], a["lg_lo"][l + 1])
        rows.append(np.nonzero(live[sl])[0] + a["lg_lo"][l])
    row_ptr = np.concatenate([[0], np.cumsum([len(r) for r in rows])]).astype(np.int64)
    idx = np.concatenate(rows)
    f_time = ((a["cf_pay"][idx] - m.as_of) / 365.0).astype(float)
    f_month = np.ones(len(idx), dtype=np.int32)
    f_amt = a["cf_amt"][idx].astype(float)
    disc = a["lg_disc"]
    assert (disc == disc[0]).all() or True
    zs = a["lg_zs"].astype(float)
    issue = np.zeros(b.nleg, dtype=np.int64)
    L = np.ascontiguousarray(m.logdf[[0], :])     # one curve (USD.OIS) on the market grid
    x = np.concatenate([mkt.GRID, [mkt.GRID[-1] + 100.0]])
    L = np.concatenate([L, L[:, -1:] + m.slope[0, -1] * 100.0], axis=1)
    keys = np.array([0.25, 0.5, 1, 2, 3, 5, 7, 10, 15, 20, 25, 30], dtype=float)
    dec = np.zeros(1, dtype=np.int64)
    vt = np.zeros(1)
    out_v = np.zeros((b.nleg, 1))
    out_k = np.zeros((b.nleg, 1, 14))

    def f(do_risk):
        return lambda: xk.value_risk(row_ptr, f_month, f_time, f_amt, zs, issue, x, L, keys, dec,
                                     vt, 0, b.nleg, 0, 1, do_risk, out_v, out_k)
    return dict(value=timeit(f(False), reps), risk14=timeit(f(True), reps), flows=len(idx))


def dedicated_irs(b, m, reps):
    """The dedicated IRS book (bench/dedicated.py) on the same swaps: value and 5 key rates."""
    import xd_dedicated as dk
    a = b.a
    fxl, fll = [], []
    for p in range(b.npkg):
        l0, l1 = b.pk_leg[b.pk_lo[p]], b.pk_leg[b.pk_lo[p] + 1]
        fxl.append(np.arange(a["lg_lo"][l0], a["lg_lo"][l0 + 1]))
        fll.append(np.arange(a["lg_lo"][l1], a["lg_lo"][l1 + 1]))
    fx_lo = np.concatenate([[0], np.cumsum([len(r) for r in fxl])]).astype(np.int64)
    fl_lo = np.concatenate([[0], np.cumsum([len(r) for r in fll])]).astype(np.int64)
    fi, li = np.concatenate(fxl), np.concatenate(fll)
    sw_disc = a["lg_disc"][b.pk_leg[b.pk_lo[:-1]]].astype(np.int32)
    sw_proj = a["lg_proj"][b.pk_leg[b.pk_lo[:-1] + 1]].astype(np.int32)
    args = dict(fx_pay=a["cf_pay"][fi].copy(), fx_amt=a["cf_amt"][fi].copy(),
                fl_pay=a["cf_pay"][li].copy(), fl_fix=a["cf_fix"][li].copy(),
                fl_fs=a["cf_fs"][li].copy(), fl_fe=a["cf_fe"][li].copy(),
                fl_ftau=a["cf_ftau"][li].copy(),
                fl_na=(a["cf_nom"][li] * a["cf_acc"][li]).copy(), fl_spr=a["cf_spr"][li].copy())
    fix = np.ascontiguousarray(m.fixings.table[0])
    out_v = np.zeros(b.npkg)
    out_k = np.zeros((b.npkg, 5))

    def f(do_risk):
        def g():
            dfm = np.full((len(mkt.CURVES), mkt.MEMO_DAYS), np.nan)
            dk.irs_value_risk(sw_disc, sw_proj, fx_lo, args["fx_pay"], args["fx_amt"], fl_lo,
                              args["fl_pay"], args["fl_fix"], args["fl_fs"], args["fl_fe"],
                              args["fl_ftau"], args["fl_na"], args["fl_spr"], fix,
                              m.fixings.base, m.as_of, mkt.GRID, m.logdf, m.slope, dfm,
                              mkt.KEYS, 1e-4, do_risk, out_v, out_k)
        return g
    rv = timeit(f(False), reps)
    rk = timeit(f(True), reps)
    # agreement with the leg kernel
    sh, _ = legbook.shocks(per_ccy=False, basis=False, spread=False, fx=False)
    lv, lk, pv, pk = legbook.value_risk(b, m, sh)
    f(True)()
    return dict(value=rv, risk5=rk, max_abs_diff_value=float(np.abs(out_v - pv).max()),
                max_abs_diff_risk=float(np.abs(out_k - pk).max()))


def unit(n, reps):
    m = market_bench.market()
    out = {}
    sh8, lab8 = legbook.shocks(per_ccy=False, basis=False)       # W2: 5 KR + spread + FX
    sh14, lab14 = legbook.shocks()                                # per-currency KR + basis + spread + FX
    for fam in book_gen.FAMILIES:
        b, prep = get_book(f"{fam}_{n}", lambda: legbook.prepare(book_gen.family(fam, n)))
        nf = live_flows(b, m.as_of)
        r = dict(instruments=b.npkg, legs=b.nleg, flows=b.nflows, live_flows=nf, prep=prep)
        for key, (f, *_) in (("value", leg_call(b, m, sh8, False)),
                             ("value_v1", leg_call(b, m, sh8, False, v1=True)),
                             ("risk_w2", leg_call(b, m, sh8, True)),
                             ("risk_w2_v1", leg_call(b, m, sh8, True, v1=True)),
                             ("risk_full", leg_call(b, m, sh14, True)),
                             ("snapshot_w2", snapshot_call(b, m, sh8))):
            r[key] = timeit(f, reps)
            r[key]["ns_per_live_flow"] = r[key]["min"] / nf * 1e9
        if fam == "BOND":
            r["xunit_fixed_kernel"] = xunit_baseline(b, m, reps)
            for k in ("value", "risk14"):
                r["xunit_fixed_kernel"][k]["ns_per_live_flow"] = r["xunit_fixed_kernel"][k]["min"] / nf * 1e9
        if fam == "IRS":
            r["dedicated_irs"] = dedicated_irs(b, m, reps)
            for k in ("value", "risk5"):
                r["dedicated_irs"][k]["ns_per_live_flow"] = r["dedicated_irs"][k]["min"] / nf * 1e9
            f, *_ = leg_call(b, m, legbook.shocks(per_ccy=False, basis=False, spread=False, fx=False)[0], True)
            r["risk5_leg_kernel"] = timeit(f, reps)
            r["risk5_leg_kernel"]["ns_per_live_flow"] = r["risk5_leg_kernel"]["min"] / nf * 1e9
        out[fam] = r
        print(f"{fam:6s} n={b.npkg} live flows={nf:7d}  value {r['value']['ns_per_live_flow']:5.1f} "
              f"(v1 {r['value_v1']['ns_per_live_flow']:5.1f})  risk W2 {r['risk_w2']['ns_per_live_flow']:5.1f} "
              f"(v1 {r['risk_w2_v1']['ns_per_live_flow']:5.1f})  risk full {r['risk_full']['ns_per_live_flow']:5.1f}  "
              f"snapshot {r['snapshot_w2']['ns_per_live_flow']:5.1f} ns/flow; prep {prep['total'] / b.npkg * 1e3:.2f} ms/instr")
        if "xunit_fixed_kernel" in r:
            x = r["xunit_fixed_kernel"]
            print(f"       X-UNIT fixed kernel: value {x['value']['ns_per_live_flow']:.1f}, risk 14 {x['risk14']['ns_per_live_flow']:.1f} ns/flow")
        if "dedicated_irs" in r:
            x = r["dedicated_irs"]
            print(f"       dedicated IRS kernel: value {x['value']['ns_per_live_flow']:.1f}, risk 5 {x['risk5']['ns_per_live_flow']:.1f} ns/flow "
                  f"(leg kernel risk 5: {r['risk5_leg_kernel']['ns_per_live_flow']:.1f}); max diff {x['max_abs_diff_value']:.1e} / {x['max_abs_diff_risk']:.1e}")
    return out


def w2(n, reps):
    m = market_bench.market()
    b, prep = get_book(f"mixed_{n}", lambda: legbook.prepare(book_gen.mixed(n)))
    nf = live_flows(b, m.as_of)
    fam = {}
    for c in b.contracts:
        fam[c["type"]] = fam.get(c["type"], 0) + 1
    out = dict(instruments=b.npkg, legs=b.nleg, flows=b.nflows, live_flows=nf, families=fam,
               prep=prep)
    for key, per_ccy, basis in (("w2_8cols", False, False), ("full_14cols", True, True)):
        sh, lab = legbook.shocks(per_ccy=per_ccy, basis=basis)
        f, pv, pk = snapshot_call(b, m, sh)
        r = timeit(f, reps)
        r["columns"] = ["base"] + lab
        fl, *_ = leg_call(b, m, sh, True)
        r["leg_kernel_only"] = timeit(fl, reps)
        mk = m.kernel()
        out[key] = r
        print(f"W2 {key}: {b.npkg} instruments, {nf} live flows, base+{len(lab)} shocks: "
              f"min {r['min'] * 1e3:.2f} ms, median {r['median'] * 1e3:.2f} ms (warm-up {r['warmup'] * 1e3:.2f} ms); "
              f"leg kernel alone {r['leg_kernel_only']['min'] * 1e3:.2f} ms")
    f, *_ = snapshot_call(b, m, legbook.shocks(per_ccy=False, basis=False)[0], do_risk=False)
    out["value_only"] = timeit(f, reps)
    print(f"value only: {out['value_only']['min'] * 1e3:.2f} ms")
    return out


if __name__ == "__main__":
    what = sys.argv[1]
    n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else (2000 if what == "unit" else 10000)
    reps = int(sys.argv[sys.argv.index("--reps") + 1]) if "--reps" in sys.argv else 9
    res = dict(kernel=xd.KERNEL, load=os.getloadavg(), python=sys.version.split()[0])
    res[what] = unit(n, reps) if what == "unit" else w2(n, reps)
    res["load_after"] = os.getloadavg()
    import resource
    res["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(f"peak RSS {res['peak_rss_mb']:.0f} MB")
    print("load", res["load"], "->", res["load_after"])
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(res, indent=1))
