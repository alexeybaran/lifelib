"""Float32 vs float64 differences, broken down by quantity, month and policy (route a, shipped book per policy,
and the timing book totals). Uses the runner's own generation, compile and run code; changes nothing."""
import json, os, sys
import numpy as np

PILOT = r"C:\claude\lifelib\devnotes\platform-study\gpu-pilot"
sys.path.insert(0, os.path.join(PILOT, "gpu"))
sys.path.insert(0, PILOT)
from gpu_build import generate
from gpu_routes import open_device, GpuModel, Inputs, calibrate_chunk
from pilot.models import spec

OUT = sys.argv[1]
dev = open_device("cupy")
report = {}
for model in ("myga", "ulsg", "va"):
    sp = spec(model)
    inp = Inputs(sp.input_dir)
    res = {"quantities": inp.Q, "T": inp.T, "P": inp.P, "timing_policies": sp.timing_policies}
    pps, tots = {}, {}
    for prec in ("double", "float"):
        d, meta = generate(sp.name, prec, os.path.join(PILOT, "gpu", "build-run", "gpu"))
        gm = GpuModel(dev, open(os.path.join(d, "kernel.cu")).read(), meta)
        gm.upload(inp, inp.P, True)
        _t, err, pp, _x = gm.run(inp.T, 4096, perpol=True)
        pps[prec] = np.array(pp)
        gm.upload(inp, sp.timing_policies, True)
        chunk, _ = calibrate_chunk(gm, inp.T)
        tot, err2, _pp, _x = gm.run(inp.T, chunk)
        tots[prec] = np.array(tot)
        res[f"errors_{prec}"] = [err.tolist(), err2.tolist()]
    ref_pp, ref_tot = inp.ref_shipped, inp.ref_timing          # (P,Q,T), (Q,T)
    f_pp, f_tot = pps["float"], tots["float"]
    rows = []
    for q, name in enumerate(inp.Q):
        R, F = ref_tot[q], f_tot[q]
        scale = np.abs(R).max()
        sig = np.abs(R) >= 1e-3 * max(scale, 1e-300)
        rel = np.abs(F - R) / np.where(R == 0, 1, np.abs(R))
        tmax = int(np.argmax(np.where(sig, rel, -1))) if sig.any() else -1
        sumR, sumF = R.sum(), F.sum()
        # per policy
        Rp, Fp = ref_pp[:, q, :], f_pp[:, q, :]
        pscale = np.abs(Rp).max(axis=1, keepdims=True)
        psig = np.abs(Rp) >= 1e-3 * np.maximum(pscale, 1e-300)
        prel = np.abs(Fp - Rp) / np.where(Rp == 0, 1, np.abs(Rp))
        prel_sig = prel[psig]
        # error relative to the policy's own largest value of this quantity (an error as a share of its scale)
        pscaled = np.abs(Fp - Rp) / np.where(pscale == 0, 1, pscale)
        psum_rel = np.abs(Fp.sum(1) - Rp.sum(1)) / np.where(Rp.sum(1) == 0, 1, np.abs(Rp.sum(1)))
        psum_sig = np.abs(Rp.sum(1)) >= 1e-3 * max(np.abs(Rp.sum(1)).max(), 1e-300)
        ip, it = np.unravel_index(int(np.argmax(np.where(psig, prel, -1))), prel.shape) if psig.any() else (-1, -1)
        rows.append({
            "q": name, "total_scale": float(scale), "total_max_rel_sig": float(rel[sig].max()) if sig.any() else 0.0,
            "total_max_rel_month": tmax, "total_sum_ref": float(sumR),
            "total_sum_rel": float(abs(sumF - sumR) / abs(sumR)) if sumR else float(abs(sumF - sumR)),
            "total_max_abs_over_scale": float(np.abs(F - R).max() / scale) if scale else 0.0,
            "pp_max_rel_sig": float(prel_sig.max()) if prel_sig.size else 0.0,
            "pp_p99_rel_sig": float(np.percentile(prel_sig, 99)) if prel_sig.size else 0.0,
            "pp_median_rel_sig": float(np.median(prel_sig)) if prel_sig.size else 0.0,
            "pp_share_over_1e-3": float((prel_sig > 1e-3).mean()) if prel_sig.size else 0.0,
            "pp_max_abs_over_policy_scale": float(pscaled.max()),
            "pp_lifetime_sum_max_rel": float(psum_rel[psum_sig].max()) if psum_sig.any() else 0.0,
            "pp_worst": [int(ip), int(it), float(Rp[ip, it]) if ip >= 0 else 0.0, float(Fp[ip, it]) if ip >= 0 else 0.0,
                         float(pscale[ip, 0]) if ip >= 0 else 0.0],
            "f64_gpu_total_max_rel": float((np.abs(tots["double"][q] - R) / np.where(R == 0, 1, np.abs(R)))[sig].max()) if sig.any() else 0.0,
        })
    res["rows"] = rows
    # worst policy trajectories for the quantity with the largest per-policy difference
    w = max(rows, key=lambda r: r["pp_max_rel_sig"])
    ip = w["pp_worst"][0]; q = inp.Q.index(w["q"])
    t0 = max(0, w["pp_worst"][1] - 3)
    res["worst_trace"] = {"q": w["q"], "policy": ip, "months": list(range(t0, min(inp.T, t0 + 8))),
                          "ref": ref_pp[ip, q, t0:t0 + 8].tolist(), "f32": f_pp[ip, q, t0:t0 + 8].tolist()}
    report[model] = res
json.dump(report, open(OUT, "w"), indent=1)
for m, r in report.items():
    print(f"== {m}: Q={len(r['quantities'])} T={r['T']} P={r['P']} errors={r['errors_float']}")
    print(f"{'quantity':24s} {'tot rel':>9s} {'mon':>4s} {'sum rel':>9s} {'pp max':>9s} {'pp p99':>9s} {'pp med':>9s} {'>1e-3':>7s} {'pp/scale':>9s} {'pp life':>9s} {'f64 tot':>9s}")
    for x in r["rows"]:
        print(f"{x['q'][:24]:24s} {x['total_max_rel_sig']:9.1e} {x['total_max_rel_month']:4d} {x['total_sum_rel']:9.1e} "
              f"{x['pp_max_rel_sig']:9.1e} {x['pp_p99_rel_sig']:9.1e} {x['pp_median_rel_sig']:9.1e} {x['pp_share_over_1e-3']:7.4f} "
              f"{x['pp_max_abs_over_policy_scale']:9.1e} {x['pp_lifetime_sum_max_rel']:9.1e} {x['f64_gpu_total_max_rel']:9.1e}")
    print("worst:", r["worst_trace"])
