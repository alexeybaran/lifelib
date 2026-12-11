"""Precision acceptance test: a candidate's outputs (f32 or mixed) against the float64 reference of the same back end.

    python3 precision_check.py MODEL REF_DIR CAND_DIR [--thresholds FILE] [--json FILE]

REF_DIR and CAND_DIR each hold, for the model (file names from backends/schedule/MODEL.json):
  <check.shipped_out>    float64 [P][Q][T]  the shipped book, per policy
  discrete_shipped.bin   int64   [P][K][T]  the shipped book's integer and boolean month cells (schedule order)
  <check.timing_out>     float64 [Q][T]     the timing book's totals
The four tests and their thresholds are in thresholds.json (beside this file). Prints one line per test and a final
PASS / FAIL line; exit code 0 on PASS. --json writes the details.
"""
import argparse, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(d, name, dtype, shape):
    p = os.path.join(d, name)
    if not os.path.isfile(p):
        return None
    a = np.fromfile(p, dtype=dtype)
    return a.reshape(shape) if a.size == int(np.prod(shape)) else None


def dv01(a, t, S):
    """DV01 (stage 2): the test is on the report's outputs (liability_pv.bin [policies][closes][curves], dv01.bin,
    cs01.bin [closes][keys]) of one book, candidate against the float64 reference. Scored (owner: "Only target 0.5%
    DV01 and CS01 precision at t=0, ignore KRDs"): the total DV01 and the total CS01 at the first close (time 0),
    each the sum of that close's key values. Everything else is printed as information, with the earlier limits."""
    nc, nk = len(S["report"]["closes"]), len(S["report"]["curves"])
    ld = lambda d, f: np.fromfile(os.path.join(d, f), "<f8")
    out, ok_all = {"model": a.model, "tests": {}, "info": {}}, True
    try:
        lr, lc = ld(a.ref, "liability_pv.bin").reshape(-1, nc, nk), ld(a.cand, "liability_pv.bin").reshape(-1, nc, nk)
        dr, dc = ld(a.ref, "dv01.bin"), ld(a.cand, "dv01.bin")
        cr, cc = ld(a.ref, "cs01.bin"), ld(a.cand, "cs01.bin")
    except (OSError, ValueError) as e:
        print(f"files: FAIL {e}"); sys.exit(1)

    def rep(key, worst, limit):
        nonlocal ok_all
        ok = worst <= limit
        ok_all &= ok
        out["tests"][key] = {"pass": bool(ok), "worst": worst, "limit": limit}
        print(f"{key}: {'PASS' if ok else 'FAIL'}  {worst:.2e}, limit {limit:g} (ratio {worst / limit:.3f})")

    def info(key, worst, limit):
        out["info"][key] = {"worst": worst, "earlier_limit": limit}
        print(f"  info {key}: {worst:.2e} (earlier limit {limit:g}, ratio {worst / limit:.3f})")
    rel = lambda x, y: np.abs(x - y) / np.maximum(np.abs(y), 1e-300)
    nk1 = nk - 1
    dr2, dc2 = dr.reshape(nc, nk1), dc.reshape(nc, nk1)
    cr2, cc2 = cr.reshape(nc, nk1), cc.reshape(nc, nk1)
    tot_r, tot_c = dr2.sum(axis=1), dc2.sum(axis=1)            # a close's total DV01: the sum of its key rates
    cst_r, cst_c = cr2.sum(axis=1), cc2.sum(axis=1)            # a close's total CS01, summed the same way
    print(f"close {S['report']['closes'][0]} (time 0): total DV01 reference {tot_r[0]:.9g} candidate {tot_c[0]:.9g}; "
          f"total CS01 reference {cst_r[0]:.9g} candidate {cst_c[0]:.9g}")
    rep("total DV01 at time 0 (relative)", float(rel(tot_c[0], tot_r[0])), t["total_dv01_t0_rel"])
    rep("total CS01 at time 0 (relative)", float(rel(cst_c[0], cst_r[0])), t["total_cs01_t0_rel"])
    i = t["info"]
    info("liability_pv per policy (relative)", float(rel(lc, lr).max()), i["liability_pv_rel"])
    info("liability_pv book totals (relative)", float(rel(lc.sum(axis=0), lr.sum(axis=0)).max()), i["liability_pv_rel"])
    info("(a) key-rate dv01, error / |close total DV01|",
         float((np.abs(dc2 - dr2) / np.maximum(np.abs(tot_r)[:, None], 1e-300)).max()), i["krd_of_close_total"])
    info("(b) close total DV01, all closes (relative)", float(rel(tot_c, tot_r).max()), i["close_total_rel"])
    di_r, di_c = lr[:, :, :1] - lr[:, :, 1:], lc[:, :, :1] - lc[:, :, 1:]      # [policy][close][key]
    pt = np.abs(di_r.sum(axis=2))                                            # policy total DV01 per close
    scale = np.maximum(pt, i["policy_floor_of_book_max"] * pt.max(axis=0, keepdims=True))
    info("(c) per policy key-rate dv01, error / its total DV01 (floored)",
         float((np.abs(di_c - di_r).max(axis=2) / np.maximum(scale, 1e-300)).max()), i["krd_of_close_total"])
    info("(d) cs01 per close and key (relative)", float(rel(cc, cr).max()), i["cs01_rel"])
    info("total CS01, all closes (relative)", float(rel(cst_c, cst_r).max()), i["cs01_rel"])
    out["pass"] = ok_all
    print(f"precision {a.model}: {'PASS' if ok_all else 'FAIL'}")
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1)
    sys.exit(0 if ok_all else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model"); ap.add_argument("ref"); ap.add_argument("cand")
    ap.add_argument("--thresholds", default=os.path.join(HERE, "thresholds.json"))
    ap.add_argument("--json", default=None)
    ap.add_argument("--schedule", default=None)
    a = ap.parse_args()
    th = json.load(open(a.thresholds))
    S = json.load(open(a.schedule or os.path.join(HERE, "..", "schedule", f"{a.model}.json")))
    if "levels" in S:
        return dv01(a, th["dv01"], S)
    M = th["models"][a.model]
    Q = [q["name"] for q in S["quantities"]]
    qi = {q: i for i, q in enumerate(Q)}
    P, T = S["inputs"]["points"], S["inputs"]["T"]
    K = sum(1 for c in S["month"]["cells"] if c["type"] in ("i64", "bool"))
    out = {"model": a.model, "tests": {}}
    ok_all = True

    def report(key, ok, detail):
        nonlocal ok_all
        ok_all &= bool(ok)
        out["tests"][key] = {"pass": bool(ok), **detail}
        print(f"{key}: {'PASS' if ok else 'FAIL'}  " + ", ".join(f"{k} {v}" for k, v in detail.items()))

    sr = load(a.ref, S["check"]["shipped_out"], "<f8", (P, len(Q), T))
    sc = load(a.cand, S["check"]["shipped_out"], "<f8", (P, len(Q), T))
    tr = load(a.ref, S["check"]["timing_out"], "<f8", (len(Q), T))
    tc = load(a.cand, S["check"]["timing_out"], "<f8", (len(Q), T))
    dr = load(a.ref, "discrete_shipped.bin", "<i8", (P, K, T))
    dc = load(a.cand, "discrete_shipped.bin", "<i8", (P, K, T))
    books = []
    if sr is not None and sc is not None: books.append(("shipped", sr.sum(axis=0), sc.sum(axis=0)))
    if tr is not None and tc is not None: books.append(("timing", tr, tc))
    # A file missing in BOTH folders is not compared and is not a failure (e.g. GPU runs write no timing book);
    # a file missing in exactly one folder is a failure, naming the folder that lacks it (laptop fix 2a).
    for nm, x in (("shipped per-policy results", (sr, sc)), ("timing totals", (tr, tc)), ("discrete cells", (dr, dc))):
        if x[0] is None and x[1] is None:
            out["tests"][f"files: {nm}"] = {"pass": True, "missing in": "both", "compared": False}
            print(f"files: {nm}: not compared (missing in both folders)")
        elif x[0] is None or x[1] is None:
            report(f"files: {nm}", False, {"missing in": f"reference ({a.ref})" if x[0] is None
                                           else f"candidate ({a.cand})"})
    if not books:
        report("files: any book to compare", False, {"missing in": "both: no shipped or timing book in both folders"})

    # (i) monthly totals
    t = th["monthly_totals"]
    for book, r, c in books:
        worst, where = 0.0, None
        for q in range(len(Q)):
            if Q[q] in M["discrete"]: continue
            peak = np.abs(r[q]).max()
            sel = np.abs(r[q]) >= t["only_where_at_least_of_peak"] * peak
            if peak == 0 or not sel.any(): continue
            rel = np.abs(c[q][sel] - r[q][sel]) / np.abs(r[q][sel])
            j = int(rel.argmax())
            if rel[j] > worst: worst, where = float(rel[j]), f"{Q[q]} month {int(np.nonzero(sel)[0][j])}"
        report(f"(i) monthly totals, {book} book", worst <= t["rel"], {"worst rel": f"{worst:.2e}", "at": where,
                                                                        "limit": t["rel"]})
    # (ii) cash-flow sums
    t = th["cashflow_sums"]
    for book, r, c in books:
        worst, where = 0.0, None
        for q in M["cashflow"]:
            rs, cs, ra = r[qi[q]].sum(), c[qi[q]].sum(), np.abs(r[qi[q]]).sum()
            if ra == 0: continue
            scale = abs(rs) if abs(rs) >= t["cancellation_floor"] * ra else ra
            rel = abs(cs - rs) / scale
            if rel > worst: worst, where = float(rel), q
        report(f"(ii) cash-flow sums, {book} book", worst <= t["rel"], {"worst rel": f"{worst:.2e}", "at": where,
                                                                         "limit": t["rel"]})
    # (iii) state per policy
    t = th["state_per_policy"]
    if sr is not None and sc is not None:
        worst, where = 0.0, None
        for q in M["state"]:
            for p in range(P):
                r, c = sr[p, qi[q]], sc[p, qi[q]]
                m = np.abs(r).max()
                if m == 0: continue
                e = np.abs(c - r) / m
                j = int(e.argmax())
                if e[j] > worst: worst, where = float(e[j]), f"{q} policy {p} month {j}"
        report("(iii) state per policy, shipped book", worst <= t["of_policy_max_abs"],
               {"worst (of policy max)": f"{worst:.2e}", "at": where, "limit": t["of_policy_max_abs"]})
    # (iv) discrete outcomes
    if dr is not None and dc is not None and sr is not None and sc is not None:
        names = [cc["name"] for cc in S["month"]["cells"] if cc["type"] in ("i64", "bool")]
        bad = np.argwhere(dr != dc)
        nq = sum(int((sr[:, qi[q]] != sc[:, qi[q]]).sum()) for q in M["discrete"])
        first = None
        if len(bad):
            p, k, m = bad[0]
            first = f"{names[k]} policy {p} month {m}: {dr[p, k, m]} vs {dc[p, k, m]}"
        cells = sorted({names[k] for _, k, _ in bad})
        report("(iv) discrete outcomes, shipped book", len(bad) == 0 and nq == 0,
               {"differing cell values": int(len(bad)), "differing discrete quantities": nq, "cells": cells[:8],
                "first": first})
    out["pass"] = ok_all
    print(f"precision {a.model}: {'PASS' if ok_all else 'FAIL'}")
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1)
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
