"""Run named experiments in parallel and store results in out/exp_<name>.json.

    python3 experiments.py GROUP [GROUP...]     groups: see GROUPS below
Single-level models: f64 reference and candidate on both books (shipped, timing), the unchanged four tests.
DV01: f64 bump-and-revalue reference and candidate, both books (shipped, twins1050), close -1 (the scored close),
the owner's new target (total DV01 and total CS01 at the first close, each within 0.5%).
"""
import json, os, pickle, sys, time, traceback
from multiprocessing import Pool
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runlib as R
import transforms as TR
import xinterp as X

OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
WORK = os.path.join(HERE, "work")


def sched(model, transforms):
    S, idir = R.load_schedule(model)
    if transforms:
        S, counts = TR.apply(S, transforms)
    else:
        counts = {}
    return S, idir, counts


def count_ops(model, S, idir, mode):
    """Floating operations per policy-month (shipped book), by kind, in this mode."""
    X.COUNT.clear()
    it = R.make(S, idir, dict(mode, count=True))
    months = 0
    for p in range(S["inputs"]["points"]):
        it.policy(p); months += it.last_L
    return {k: v / months for k, v in sorted(X.COUNT.items())}


def single_job(spec):
    """spec: name, model, transforms, mode, ref_transforms (default: none)"""
    try:
        name, model = spec["name"], spec["model"]
        t0 = time.time()
        S, idir, counts = sched(model, spec.get("transforms"))
        cand = os.path.join(WORK, model, name)
        R.run_model(model, spec["mode"], cand, S=S, idir=idir)
        ref = os.path.join(WORK, model, "f64")
        if not os.path.isfile(os.path.join(ref, "check_done")):
            S0, idir0 = R.load_schedule(model)
            R.run_model(model, {"prec": "f64"}, ref, S=S0, idir=idir0)
            open(os.path.join(ref, "check_done"), "w").write("1")
        chk = R.check_model(model, ref, cand)
        sc, worst = R.score(chk)
        r = {"name": name, "model": model, "transforms": counts, "mode": {k: (sorted(v) if isinstance(v, set) else v)
             for k, v in spec["mode"].items()}, "score": sc, "binding": worst, "tests": chk,
             "seconds": round(time.time() - t0, 1)}
        if spec.get("count"):
            r["ops_per_policy_month"] = count_ops(model, S, idir, spec["mode"])
        return r
    except Exception as e:
        return {"name": spec["name"], "error": traceback.format_exc()}


def dv01_job(spec):
    """spec: name, model (dv01_25bp / dv01), mode, transforms, shock_bp (None = the schedule's), books"""
    try:
        t0 = time.time()
        S, idir, counts = sched(spec["model"], spec.get("transforms"))
        S0, _ = R.load_schedule(spec["model"])
        out = {"name": spec["name"], "model": spec["model"], "transforms": counts, "books": {}}
        for book in spec.get("books", ("shipped", "twins1050")):
            rsb = spec.get("ref_shock_bp", spec.get("shock_bp"))
            cache = os.path.join(WORK, "dv01ref", f"{spec['model']}_{book}_{rsb}.pkl")
            if os.path.isfile(cache):
                ref = pickle.load(open(cache, "rb"))
            else:
                ref = R.run_dv01(S0, idir, {"prec": "f64"}, book=book, closes=[-1], shock_bp=rsb)
                ref.pop("items", None)
                os.makedirs(os.path.dirname(cache), exist_ok=True)
                pickle.dump(ref, open(cache + ".tmp%d" % os.getpid(), "wb")); os.replace(cache + ".tmp%d" % os.getpid(), cache)
            cand = R.run_dv01(S, idir, spec["mode"], book=book, closes=[-1], shock_bp=spec.get("shock_bp"))
            if spec["mode"].get("tangent"):
                h = spec.get("h") or S0.get("variant", {}).get("shock_bp", 1e-4)
                cand["dv01"] = h * cand["d_dv01"]; cand["cs01"] = h * cand["d_cs01"]
                cand["cs01_diff"] = cand["cs01"]
            r = {"plain": R.dv01_scored(ref, cand), "cs01_reformulated": R.dv01_scored(ref, cand, cs_key="cs01_diff")}
            r["ref_dv01_keys"] = ref["dv01"][0].tolist(); r["cand_dv01_keys"] = cand["dv01"][0].tolist()
            r["ref_cs01_keys"] = ref["cs01"][0].tolist(); r["cand_cs01_keys"] = cand["cs01"][0].tolist()
            r["ref_base_pv"] = float(ref["liability_pv"][:, 0, 0].sum())
            r["liability_pv_rel_max"] = float((np.abs(cand["liability_pv"][:, 0, 0] - ref["liability_pv"][:, 0, 0]) /
                                               np.abs(ref["liability_pv"][:, 0, 0])).max())
            out["books"][book] = r
        out["score"] = max(b["plain"]["score"] for b in out["books"].values())
        out["score_cs01_reformulated"] = max(b["cs01_reformulated"]["score"] for b in out["books"].values())
        out["seconds"] = round(time.time() - t0, 1)
        return out
    except Exception:
        return {"name": spec["name"], "error": traceback.format_exc()}


def job(spec):
    r = dv01_job(spec) if spec["model"].startswith("dv01") else single_job(spec)
    r["group"] = spec["group"]
    return r


def bodies_f(S):
    names = []
    for sec in ("constants", "pure_functions", "keyed_functions"):
        names += [b["name"] for b in S[sec] if b["type"] == "f64"]
    names += [b["name"] for b in S["month"]["cells"] if b["type"] == "f64"]
    return names


def groups():
    G = {}
    for m in ("myga", "ulsg", "va"):
        base = [{"name": "f32", "model": m, "mode": {"prec": "f32"}, "count": True},
                {"name": "f64x", "model": m, "mode": {"prec": "f64"}, "count": True},
                {"name": "mixed_published", "model": m, "mode": {"prec": "mixed"}, "count": True},
                {"name": "f32_stable_rates", "model": m, "mode": {"prec": "f32"}, "transforms": ["stable_rates"],
                 "count": True},
                {"name": "f64_stable_rates", "model": m, "mode": {"prec": "f64"}, "transforms": ["stable_rates"]},
                {"name": "f32_excess_growth", "model": m, "mode": {"prec": "f32"}, "transforms": ["excess_growth"]},
                {"name": "f32_stable_rates+excess_growth", "model": m, "mode": {"prec": "f32"},
                 "transforms": ["stable_rates", "excess_growth"], "count": True},
                {"name": "f64_stable_rates+excess_growth", "model": m, "mode": {"prec": "f64"},
                 "transforms": ["stable_rates", "excess_growth"]}]
        if m == "myga":
            base += [{"name": "f32_kahan_ic", "model": m, "mode": {"prec": "f32"}, "transforms": ["kahan_ic"]},
                     {"name": "f32_all", "model": m, "mode": {"prec": "f32"},
                      "transforms": ["stable_rates", "excess_growth", "kahan_ic"], "count": True}]
        G[m] = base
    # single-site scans: only X in float32 (the rest float64), for every floating body
    for m in ("myga", "ulsg"):
        S, _ = R.load_schedule(m)
        G[m + "_sites"] = [{"name": "only32_" + b, "model": m, "mode": {"single": {b}}} for b in bodies_f(S)]
    for dm in ("dv01_25bp", "dv01"):
        d = [{"name": "f32", "model": dm, "mode": {"prec": "f32"}},
             {"name": "mixed_published", "model": dm, "mode": {"prec": "mixed"}},
             {"name": "f32_stable_rates", "model": dm, "mode": {"prec": "f32"}, "transforms": ["stable_rates"]},
             {"name": "f32_stable_price", "model": dm, "mode": {"prec": "f32"}, "transforms": ["stable_price"]},
             {"name": "f32_kahan_pv", "model": dm, "mode": {"prec": "f32"}, "transforms": ["kahan_pv"]},
             {"name": "f32_neumaier_pv", "model": dm, "mode": {"prec": "f32"}, "transforms": ["neumaier_pv"]},
             {"name": "f32_rates+growth", "model": dm, "mode": {"prec": "f32"},
              "transforms": ["stable_rates", "excess_growth"]},
             {"name": "f32_rates+growth+price+kahan", "model": dm, "mode": {"prec": "f32"},
              "transforms": ["stable_rates", "excess_growth", "stable_price", "kahan_pv"]},
             {"name": "f64_rates+growth+price+kahan", "model": dm, "mode": {"prec": "f64"},
              "transforms": ["stable_rates", "excess_growth", "stable_price", "kahan_pv"]},
             {"name": "tangent_f32", "model": dm, "mode": {"prec": "f32", "tangent": True}},
             {"name": "tangent_f64", "model": dm, "mode": {"prec": "f64", "tangent": True}},
             {"name": "tangent_f32_stable", "model": dm, "mode": {"prec": "f32", "tangent": True},
              "transforms": ["stable_rates", "excess_growth", "kahan_pv"]}]
        G[dm] = d
    S, _ = R.load_schedule("dv01_25bp")
    lvb = bodies_f(S["levels"][0]["schedule"])
    G["dv01_sites"] = [{"name": "only32_" + b, "model": "dv01_25bp", "mode": {"single": {b}}, "books": ("shipped",)}
                       for b in lvb]
    G["dv01_sites_1bp"] = [{"name": "only32_" + b, "model": "dv01", "mode": {"single": {b}}, "books": ("shipped",)}
                           for b in lvb]
    # shock size sweep (bump and revalue, f32 against f64 at the same shock), and tangent against each
    G["shock_sweep"] = []
    for bp in (1, 2, 5, 10, 25, 50, 100):
        for prec in ("f32",):
            G["shock_sweep"].append({"name": f"bump{bp}_{prec}", "model": "dv01", "mode": {"prec": prec},
                                     "shock_bp": bp * 1e-4})
            G["shock_sweep"].append({"name": f"bump{bp}_{prec}_stable", "model": "dv01", "mode": {"prec": prec},
                                     "shock_bp": bp * 1e-4,
                                     "transforms": ["stable_rates", "excess_growth", "stable_price", "kahan_pv"]})
        G["shock_sweep"].append({"name": f"tangentf64_vs_bump{bp}", "model": "dv01", "mode": {"prec": "f64",
                                 "tangent": True}, "ref_shock_bp": bp * 1e-4, "h": bp * 1e-4})
        G["shock_sweep"].append({"name": f"tangentf32_vs_bump{bp}", "model": "dv01", "mode": {"prec": "f32",
                                 "tangent": True}, "ref_shock_bp": bp * 1e-4, "h": bp * 1e-4})
    # method 7: market functions (shared by all policies) tabulated in float64 and read as float32: every body
    # single except the market's (body-level precision)
    G["tabulate"] = []
    for dm in ("dv01", "dv01_25bp"):
        S, _ = R.load_schedule(dm)
        mk = {"mkt_price", "mkt_rate", "mkt_base_price", "mkt_esg", "mkt_shock_weight", "mkt_affected", "renewal_quote",
              "market_rate"}
        allb = set(bodies_f(S["levels"][0]["schedule"])) | set(bodies_f(S))
        G["tabulate"].append({"name": f"{dm}_market_tabulated", "model": dm, "mode": {"single": allb - mk}})
        G["tabulate"].append({"name": f"{dm}_market_tabulated+kahan", "model": dm, "mode": {"single": allb - mk},
                              "transforms": ["kahan_pv"]})
    # smallest changes, and each rewrite site alone
    G["min"] = [
        {"name": "myga_cr_mth+av_growth", "model": "myga", "mode": {"prec": "f32"},
         "transforms": ["stable_rates@credit_rate_mth", "excess_growth@av_pp"], "count": True},
        {"name": "myga_av_growth", "model": "myga", "mode": {"prec": "f32"}, "transforms": ["excess_growth@av_pp"]},
        {"name": "myga_cr_mth", "model": "myga", "mode": {"prec": "f32"}, "transforms": ["stable_rates@credit_rate_mth"]},
        {"name": "ulsg_sg_rate_fold", "model": "ulsg", "mode": {"prec": "f32"}, "transforms": ["stable_rates@sg_rate_mth"],
         "count": True},
        {"name": "f64_myga_cr_mth+av_growth", "model": "myga", "mode": {"prec": "f64"},
         "transforms": ["stable_rates@credit_rate_mth", "excess_growth@av_pp"]},
    ]
    for m in ("va", "myga"):
        rw = json.load(open(os.path.join(HERE, "rewrites", f"{m}_rewrites.json")))
        for b in sorted({r["body"] for r in rw if r["rewrite"] == "excess_growth"}):
            G["min"].append({"name": f"{m}_growth@{b}", "model": m, "mode": {"prec": "f32"},
                             "transforms": [f"excess_growth@{b}"]})
    return G


if __name__ == "__main__":
    G = groups()
    specs = []
    for g in sys.argv[1:]:
        if ":" in g:
            g, nm = g.split(":"); specs += [dict(s, group=g) for s in G[g] if s["name"] == nm]
        else:
            specs += [dict(s, group=g) for s in G[g]]
    t0 = time.time()
    with Pool(4) as pool:
        for r in pool.imap_unordered(job, specs):
            g = r["group"]
            path = os.path.join(OUT, f"exp_{g}.json")
            allr = json.load(open(path)) if os.path.isfile(path) else {}
            allr[r["name"]] = r
            json.dump(allr, open(path, "w"), indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
            if "error" in r: print(r["name"], "ERROR", r["error"][-600:], flush=True)
            else: print(f"{g}/{r['name']}: score {r.get('score'):.3g} "
                        f"{r.get('binding', '') or ('cs01-reformulated %.3g' % r.get('score_cs01_reformulated', 0))} "
                        f"({r['seconds']} s)", flush=True)
    print("all", round(time.time() - t0, 1))
