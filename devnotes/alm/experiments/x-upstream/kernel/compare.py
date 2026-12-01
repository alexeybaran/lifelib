"""Like-for-like: BondPortfolio Valuation.npv(b) (export or compiled) vs the batch kernel.

Usage::

    python compare.py --build BUILD_DIR --mode compiled|export --inputs DIR --kernel KERNEL_DIR
                      [--repeats 7] [--items all|N] [--out results.json] [--shocks K]

For each (scen_id, t) item:

* model: create ``Valuation[s, t]``, call ``npv_total()`` (sequential sum of
  ``npv(b)`` inside the compiled code), read ``npv(b)`` for every bond
  (cached), ``del`` + ``gc.collect()``;
* kernel: build the item's market context from the same Data arrays, run
  ``npv_item`` over the model's own Legs CSR arrays.

Agreement is checked bit for bit on every bond and item. Timings are the
min/median over ``--repeats`` fresh evaluations of every item (model: item
creation + npv_total; kernel: context setup + npv_item), run in this
process; pin it with ``taskset -c 0``.
"""

import argparse
import gc
import json
import os
import pathlib
import statistics
import struct
import sys
import time

import numpy as np


def load(build, mode):
    sys.path.insert(0, str(build))
    import importlib
    pkg = importlib.import_module("BondPortfolio_nomx_cy" if mode == "compiled" else "BondPortfolio_nomx")
    return pkg._mx_model._c_BondPortfolio()


def ymd_tables(max_serial=109574 + 2):
    import datetime
    base = datetime.date(1899, 12, 30)
    yy = np.zeros(max_serial + 1, dtype=np.int32)
    mm = np.zeros(max_serial + 1, dtype=np.int32)
    dd = np.zeros(max_serial + 1, dtype=np.int32)
    lp = np.zeros(max_serial + 1, dtype=np.int32)
    for s in range(367, max_serial + 1):
        d = base + datetime.timedelta(days=s)
        yy[s], mm[s], dd[s] = d.year, d.month, d.day
        y = d.year
        lp[s] = 1 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 0
    return yy, mm, dd, lp


def bits(x):
    return struct.unpack("<q", struct.pack("<d", x))[0]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True)
    ap.add_argument("--mode", default="compiled")
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--kernel", required=True)
    ap.add_argument("--repeats", type=int, default=7)
    ap.add_argument("--items", default="all")
    ap.add_argument("--out")
    ap.add_argument("--label", default="")
    a = ap.parse_args(argv)

    sys.path.insert(0, str(pathlib.Path(a.kernel).resolve()))
    import bpkernel
    assert bpkernel.__file__.endswith(".so"), bpkernel.__file__

    t0 = time.perf_counter()
    m = load(pathlib.Path(a.build).resolve(), a.mode)
    m.Data.input_dir = str(pathlib.Path(a.inputs).resolve())
    m.Data.check_inputs()
    m.Legs.check_limits()
    t_setup = time.perf_counter() - t0
    N, T, S = int(m.Data.n_bonds()), int(m.Data.n_times()), int(m.Data.n_scen())
    lc = m.Legs.leg_columns()
    P = int(m.Legs.n_flows())
    # free the Bond items as run.py does
    for b in list(range(N)):
        try:
            del m.Bond[b]
        except Exception:  # noqa: BLE001
            break
    gc.collect()
    gc.freeze()

    D = m.Data
    cf_lo = np.ascontiguousarray(lc["cf_lo"], dtype=np.int64)
    cf_date = np.ascontiguousarray(lc["cf_date"], dtype=np.int64)
    cf_amount = np.ascontiguousarray(lc["cf_amount"], dtype=np.float64)
    cf_ex = np.ascontiguousarray(lc["cf_ex_date"], dtype=np.int64)
    sidx = np.ascontiguousarray(lc["bk_spread_idx"], dtype=np.int64)
    vd = np.asarray(D.val_date_arr())
    ct, cdc, cc, cfq = (np.asarray(x()) for x in (D.c_type_arr, D.c_dc_arr, D.c_comp_arr, D.c_freq_arr))
    cx, cfl, spc, spf = (np.asarray(x()) for x in (D.c_extrap_arr, D.c_flat_arr, D.c_sp_comp_arr, D.c_sp_freq_arr))
    nlo, ncnt, ndate, nrate = (np.asarray(x()) for x in (D.n_lo_arr, D.n_cnt_arr, D.n_date_arr, D.n_rate_arr))
    sp = np.asarray(D.sp_arr())
    R = int(D.include_reference_date_events)
    Tf = int(D.include_todays_cashflows)
    F = int(D.engine_include_settlement_flows)
    eflag = F if F != -1 else R
    yy, mm, dd, lp = ymd_tables()
    max_kd = int(cf_date.max() - vd.min() + 2)

    pairs = [(s, t) for s in range(1, S + 1) for t in range(T)]
    if a.items != "all":
        pairs = pairs[: int(a.items)]

    nsid = int(sp.shape[2]) if sp.ndim == 3 else 0

    def ctx_for(s, t, mode=0):
        r = s - 1
        lo, n = int(nlo[r, t]), int(ncnt[r, t])
        return bpkernel.make_ctx(int(vd[t]), ct[r, t], cdc[r, t], cc[r, t], cfq[r, t], cx[r, t], cfl[r, t],
                                 spc[r, t], spf[r, t], ndate[lo:lo + n], nrate[lo:lo + n], yy, mm, dd, lp, max_kd,
                                 mode, nsid)

    def kernel_item(s, t, out, mode=0):
        c = ctx_for(s, t, mode)
        spr = np.ascontiguousarray(sp[s - 1, t, :], dtype=np.float64) if sp.size else np.zeros(1)
        return bpkernel.npv_item(c, cf_lo, cf_date, cf_amount, cf_ex, sidx, spr, eflag, Tf, R, out)

    # ---- agreement, on every item and bond
    out = np.empty(N)
    n_equal = n_diff = 0
    max_rel = 0.0
    max_ulp = 0
    diffs = []
    model_sum = 0.0
    for (s, t) in pairs:
        it = m.Valuation[s, t]
        it.npv_total()
        mv = [float(it.npv(b)) for b in range(N)]
        item = None
        it = None
        del m.Valuation[s, t]
        gc.collect()
        err = kernel_item(s, t, out)
        if err != 0:
            raise SystemExit(f"kernel error {err} at {(s, t)}")
        for b in range(N):
            x, y = mv[b], float(out[b])
            if x == y or (x != x and y != y):
                n_equal += 1
            else:
                n_diff += 1
                rel = abs(x - y) / max(abs(x), 1e-300)
                max_rel = max(max_rel, rel)
                max_ulp = max(max_ulp, abs(bits(x) - bits(y)))
                if len(diffs) < 20:
                    diffs.append({"s": s, "t": t, "b": b, "model": x, "kernel": y})
            model_sum += x

    other = {}
    ref = {}
    for (s, t) in pairs:
        it = m.Valuation[s, t]
        ref[(s, t)] = np.array([float(it.npv(b)) for b in range(N)])
        it = None
        del m.Valuation[s, t]
        gc.collect()
    for mode in (1, 2):
        neq = 0; mr = 0.0; mabs = 0.0
        for (s, t) in pairs:
            kernel_item(s, t, out, mode)
            x = ref[(s, t)]
            neq += int(((x == out) | (np.isnan(x) & np.isnan(out))).sum())
            d = np.abs(x - out)
            mabs = max(mabs, float(d.max()))
            mr = max(mr, float((d / np.maximum(np.abs(x), 1e-300)).max()))
        other[mode] = {"equal": neq, "of": N * len(pairs), "max_rel": mr, "max_abs": mabs}
    ref = None

    # ---- timings
    def time_model():
        ts = []
        for (s, t) in pairs:
            g0 = time.perf_counter()
            it = m.Valuation[s, t]
            it.npv_total()
            g1 = time.perf_counter()
            it = None
            del m.Valuation[s, t]
            gc.collect()
            g2 = time.perf_counter()
            ts.append((g1 - g0, g2 - g1))
        return sum(x for x, _ in ts), sum(y for _, y in ts)

    def time_kernel(mode=0):
        g0 = time.perf_counter()
        for (s, t) in pairs:
            kernel_item(s, t, out, mode)
        return time.perf_counter() - g0

    def time_kernel_loop_only():
        ctxs = [ctx_for(s, t) for (s, t) in pairs]
        sprs = [np.ascontiguousarray(sp[s - 1, t, :]) for (s, t) in pairs]
        g0 = time.perf_counter()
        for c, spr in zip(ctxs, sprs):
            bpkernel.npv_item(c, cf_lo, cf_date, cf_amount, cf_ex, sidx, spr, eflag, Tf, R, out)
        return time.perf_counter() - g0

    time_model(); time_kernel()  # warm-up
    mt, mdel, kt, kl, k1, k2 = [], [], [], [], [], []
    for _ in range(a.repeats):
        x, y = time_model(); mt.append(x); mdel.append(y)
        kt.append(time_kernel())
        kl.append(time_kernel_loop_only())
        k1.append(time_kernel(1)); k2.append(time_kernel(2))
    bp = N * len(pairs)
    has = cf_lo[1:] > cf_lo[:-1]
    last = np.where(has, cf_date[np.maximum(cf_lo[1:] - 1, 0)], 0)
    live = sum(int((last > vd[t]).sum()) for (s, t) in pairs)  # bonds with a flow after v_t
    live_flows = sum(int((cf_date > vd[t]).sum()) for (s, t) in pairs)

    res = {
        "label": a.label, "mode": a.mode, "build": str(a.build), "inputs": str(a.inputs),
        "bonds": N, "flows": P, "items": len(pairs), "bond_points": bp,
        "live_bond_points": live, "live_flow_points": live_flows,
        "setup_s": t_setup,
        "agreement": {"equal": n_equal, "different": n_diff, "max_rel": max_rel, "max_ulp": max_ulp,
                      "examples": diffs, "model_npv_sum": model_sum},
        "model_npv_us_per_bp": {"min": 1e6 * min(mt) / bp, "median": 1e6 * statistics.median(mt) / bp},
        "model_del_gc_us_per_bp": {"min": 1e6 * min(mdel) / bp, "median": 1e6 * statistics.median(mdel) / bp},
        "kernel_us_per_bp": {"min": 1e6 * min(kt) / bp, "median": 1e6 * statistics.median(kt) / bp},
        "kernel_loop_only_us_per_bp": {"min": 1e6 * min(kl) / bp, "median": 1e6 * statistics.median(kl) / bp},
        "kernel_ns_per_live_flow": {"min": 1e9 * min(kl) / live_flows},
        "kernel_mode1_spread_memo_us_per_bp": {"min": 1e6 * min(k1) / bp, "median": 1e6 * statistics.median(k1) / bp},
        "kernel_mode2_cont_spread_us_per_bp": {"min": 1e6 * min(k2) / bp, "median": 1e6 * statistics.median(k2) / bp},
        "agreement_other_modes": other,
        "repeats": a.repeats, "loadavg": os.getloadavg(), "python": sys.version.split()[0],
    }
    print(json.dumps(res, indent=1))
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
