"""Part 1: where float32 error is created and how it grows, per variable (measured).

For each model's shipped book: a float64 run (traced), a float32 run (traced) and a replay run (float32 bodies whose
inputs are read from the float64 trace). Per floating variable:
  total    = |f32 - f64|           (everything single)
  injected = |replay - f64|        (only this body single, its inputs exact): the error created here
both relative to |f64| at that month (where |f64| >= 1e-6 of the policy's max |f64| of the variable), and of the
policy's max |f64|. DV01: the valuation items of close -1 (base and every key), plus the error of the base-minus-
shocked difference per variable.
    python3 part1_trace.py myga|ulsg|va|dv01_25bp|dv01  -> out/part1_<model>.json
"""
import json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runlib as R
import xinterp as X

OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)


def arr(tr_month, L, T0=0):
    a = np.zeros(L - T0)
    for t, v in tr_month.items():
        if T0 <= t < L: a[t - T0] = float(X.dval(v))
    return a


def stats(ref, cand):
    """ref, cand: lists (per policy) of arrays over months. Returns pointwise relative error stats and of-max."""
    rels, ofmax, ends = [], [], []
    for r, c in zip(ref, cand):
        m = np.abs(r).max() if len(r) else 0
        if m == 0: continue
        sel = np.abs(r) >= 1e-6 * m
        e = np.abs(c - r)
        rels.append(e[sel] / np.abs(r[sel])); ofmax.append(e.max() / m)
        nz = np.nonzero(np.abs(r) > 0)[0]
        ends.append(e[nz[-1]] / abs(r[nz[-1]]))
    if not rels: return None
    allr = np.concatenate(rels)
    return {"rel_median": float(np.median(allr)), "rel_p90": float(np.quantile(allr, 0.9)),
            "rel_max": float(allr.max()), "of_policy_max": float(max(ofmax)), "rel_at_last_month_max": float(max(ends))}


def calls_by_name(calls):
    d = {}
    for (nm, m, args), v in calls.items():
        d.setdefault(nm, {})[(m,) + tuple(args)] = float(X.dval(v))
    return d


def single_level(model):
    S, idir = R.load_schedule(model)
    f64 = R.make(S, idir, {"prec": "f64", "trace": True})
    f32 = R.make(S, idir, {"prec": "f32", "trace": True})
    rp = R.make(S, idir, {"prec": "f32", "replay": True})
    fl = [c["name"] for c in S["month"]["cells"] if c["type"] == "f64"]
    rec = {nm: {"ref": [], "f32": [], "inj": []} for nm in fl}
    frec = {}
    tot_ref, tot_f32 = {nm: 0 for nm in fl}, {nm: 0 for nm in fl}
    for p in range(S["inputs"]["points"]):
        f64.policy(p); a = f64.last_trace
        f32.policy(p); b = f32.last_trace
        rp.policy(p, tr=a); c = rp.last_trace
        L = a["L"]
        for nm in fl:
            ra, rb, rc = arr(a["month"][nm], L), arr(b["month"][nm], L), arr(c["month"][nm], L)
            rec[nm]["ref"].append(ra); rec[nm]["f32"].append(rb); rec[nm]["inj"].append(rc)
            tot_ref[nm] = tot_ref[nm] + np.pad(ra, (0, S["inputs"]["T"] - len(ra)))
            tot_f32[nm] = tot_f32[nm] + np.pad(rb, (0, S["inputs"]["T"] - len(rb)))
        # pure and keyed functions: total error per call key, injection recorded by the replay
        ca, cb = calls_by_name(a["calls"]), calls_by_name(b["calls"])
        for nm, d in ca.items():
            if not any(isinstance(v, float) for v in d.values()): continue
            ks = [k for k in d if k in cb.get(nm, {})]
            if not ks or nm not in {f["name"] for f in S["pure_functions"] + S["keyed_functions"] if f["type"] == "f64"}:
                continue
            fr = frec.setdefault(nm, {"ref": [], "f32": [], "inj_ref": [], "inj": []})
            fr["ref"].append(np.array([d[k] for k in ks])); fr["f32"].append(np.array([cb[nm][k] for k in ks]))
            inj = rp.last_trace["inj"].get(nm, {})
            if inj:
                vals = list(inj.values())
                fr["inj_ref"].append(np.array([v[1] for v in vals])); fr["inj"].append(np.array([v[0] for v in vals]))
    res = {"model": model, "cells": {}, "functions": {}}
    for nm in fl:
        s_tot = stats(rec[nm]["ref"], rec[nm]["f32"]); s_inj = stats(rec[nm]["ref"], rec[nm]["inj"])
        if s_tot is None: continue
        r, c = tot_ref[nm], tot_f32[nm]
        m = np.abs(r).max()
        sel = np.abs(r) >= 1e-3 * m
        book = float((np.abs(c - r)[sel] / np.abs(r[sel])).max()) if m > 0 else 0.0
        res["cells"][nm] = {"total": s_tot, "injected": s_inj, "book_total_rel_max": book}
    for nm, fr in frec.items():
        s_tot = stats(fr["ref"], fr["f32"])
        s_inj = stats(fr["inj_ref"], fr["inj"]) if fr["inj"] else None
        if s_tot: res["functions"][nm] = {"total": s_tot, "injected": s_inj}
    return res


def dv01(model):
    """Valuation items of close -1 for every policy: per variable, the error of the level (base item), the error of
    the base-minus-shocked difference (each key), and how much of the shocked item is bitwise shared with base."""
    S, idir = R.load_schedule(model)
    lv = S["levels"][0]
    out = {"model": model, "cells": {}}
    runs = {}
    for prec in ("f64", "f32"):
        r = R.run_dv01(S, idir, {"prec": prec, "trace": True}, book="shipped", closes=[-1], keep_items=True)
        runs[prec] = r
    rp = R.make(lv["schedule"], idir, {"prec": "f32", "replay": True})
    top = R.make(S, idir, {"prec": "f64"})
    LS = lv["schedule"]
    fl = [c["name"] for c in LS["month"]["cells"] if c["type"] == "f64"]
    keys = list(range(12))
    P = S["inputs"]["points"]
    acc = {nm: {"lvl_ref": [], "lvl_f32": [], "lvl_inj": [], "dif_ref": [], "dif_f32": [], "shared": [0, 0],
                "dif_inj": []} for nm in fl}
    qi_top = {q: i for i, q in enumerate(top.Q)}
    for p in range(P):
        outA, *_ = top.policy(p)
        for imp in lv["imports"]:
            rp.data[imp["field"]][p] = outA[qi_top[imp["from_quantity"]]][0]
        rp.data["valuation_month"] = -1
        b64, b32 = runs["f64"]["items"][(p, 0, -1)], runs["f32"]["items"][(p, 0, -1)]
        rp.data["shock"] = -1; rp.policy(p, tr=b64); binj = rp.last_trace
        L, T0 = b64["L"], b64["T0"]
        for k in keys:
            s64, s32 = runs["f64"]["items"][(p, 0, k)], runs["f32"]["items"][(p, 0, k)]
            rp.data["shock"] = k; rp.policy(p, tr=s64); sinj = rp.last_trace
            for nm in fl:
                A = {tag: arr(tr["month"][nm], L, T0) for tag, tr in
                     (("b64", b64), ("b32", b32), ("s64", s64), ("s32", s32), ("bi", binj), ("si", sinj))}
                if k == 0:
                    acc[nm]["lvl_ref"].append(A["b64"]); acc[nm]["lvl_f32"].append(A["b32"])
                    acc[nm]["lvl_inj"].append(A["bi"])
                acc[nm]["dif_ref"].append(A["b64"] - A["s64"]); acc[nm]["dif_f32"].append(A["b32"] - A["s32"])
                acc[nm]["dif_inj"].append(A["bi"] - A["si"])
                acc[nm]["shared"][0] += int(np.sum(A["b32"] == A["s32"])); acc[nm]["shared"][1] += len(A["b32"])
    for nm in fl:
        a = acc[nm]
        lv_t, lv_i = stats(a["lvl_ref"], a["lvl_f32"]), stats(a["lvl_ref"], a["lvl_inj"])
        if lv_t is None: continue
        dref = np.concatenate(a["dif_ref"]); lref = np.concatenate([np.tile(x, 1) for x in a["lvl_ref"]])
        nz = [x for x in a["dif_ref"] if np.abs(x).max() > 0]
        d_t = stats(a["dif_ref"], a["dif_f32"]); d_i = stats(a["dif_ref"], a["dif_inj"])
        # level-to-difference ratio (how much a level's relative error is amplified in the difference)
        ratios = []
        for p in range(P):
            lvl = a["lvl_ref"][p]
            for k in keys:
                d = a["dif_ref"][p * 12 + k]
                if np.abs(d).max() > 0:
                    sel = np.abs(d) > 1e-6 * np.abs(d).max()
                    ratios.append(np.median(np.abs(lvl[sel]) / np.abs(d[sel])))
        out["cells"][nm] = {"level_total": lv_t, "level_injected": lv_i, "diff_total": d_t, "diff_injected": d_i,
                            "shock_dependent": bool(nz), "bitwise_shared_f32": a["shared"][0] / max(1, a["shared"][1]),
                            "level_over_diff_median": float(np.median(ratios)) if ratios else None}
    # pv itself: liability_pv and its difference
    l64, l32 = runs["f64"]["liability_pv"][:, 0, :], runs["f32"]["liability_pv"][:, 0, :]
    out["liability_pv"] = {"level_rel_max": float((np.abs(l32 - l64) / np.abs(l64)).max()),
                           "dv01_over_pv_per_key_median": float(np.median(np.abs(l64[:, :1] - l64[:, 1:]) / np.abs(l64[:, :1]))),
                           "total_dv01_over_pv_book": float(np.abs((l64[:, :1] - l64[:, 1:]).sum()) / np.abs(l64[:, 0].sum()))}
    return out


if __name__ == "__main__":
    m = sys.argv[1]
    t = time.time()
    r = dv01(m) if m.startswith("dv01") else single_level(m)
    r["seconds"] = round(time.time() - t, 1)
    json.dump(r, open(os.path.join(OUT, f"part1_{m}.json"), "w"), indent=1)
    print(m, "done", r["seconds"])
