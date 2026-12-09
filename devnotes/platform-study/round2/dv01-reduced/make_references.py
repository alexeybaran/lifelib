"""Pilot (reduced scope, reduce.py): reference reports from LIVE modelx for the brief's tasks C1, C2, the timing
book, and the evaluator's own change (PILOT-EVALUATION.md check 7; never give that one to the agents).

  c1      shipped book with change C1 (rider charge)                    -> expected_change_C1.json
  c2      shipped book with Market.shock_bp = 2e-4                       -> expected_param_C2.json
  twins   timing book: points 1..7 (indices 0..6) repeated 150 times    -> expected_twins1050.json
          (live modelx on the 7 points; the 1,050-policy sums assembled exactly as dv01_sec/outer.py sums them:
          index order, one accumulator; cs01 through np.dot)
  evalchange  shipped book with the evaluator's change (withdrawal cap)  -> evaluator_change.json (evaluator only)

Usage: PYTHONPATH=<lifelib repo> python make_references.py MODE OUT.json"""
import json, os, sys, tempfile, threading, time
from pathlib import Path
import numpy as np
sys.setrecursionlimit(100000); threading.stack_size(268_435_455)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
MODE, OUT = sys.argv[1], sys.argv[2]


def change_c1(sp):
    sp.rider_charge_rate = 0.003
    sp.new_cells("rider_charge_pp", "def rider_charge_pp(t):\n    if not is_active(t):\n        return 0.0\n    return rider_charge_rate / 12.0 * av_pp_at(t, BEF_INV)\n")
    sp.new_cells("rider_charges", "def rider_charges(t):\n    if not is_active(t):\n        return 0.0\n    return rider_charge_pp(t) * pols_if(t)\n")
    s = sp.av_pp.formula.source; a = "(opening + prem_to_av_pp(t) - wd_pp(t)) * (1.0 + credit_rate_mth(t))"; assert s.count(a) == 1
    sp.av_pp.set_formula(s.replace(a, "(opening + prem_to_av_pp(t) - wd_pp(t) - rider_charge_pp(t)) * (1.0 + credit_rate_mth(t))"))
    s = sp.contract_net_cf.formula.source; b = "- premium_taxes(t))"; assert s.count(b) == 1
    sp.contract_net_cf.set_formula(s.replace(b, "- premium_taxes(t) + rider_charges(t))"))


def change_eval(sp):
    sp.wd_cap_pp = 2500.0
    sp.new_cells("wd_capped_pp", "def wd_capped_pp(t):\n    return min(wd_pp(t), wd_cap_pp)\n")
    s = sp.av_pp.formula.source; a = "(opening + prem_to_av_pp(t) - wd_pp(t))"; assert s.count(a) == 1
    sp.av_pp.set_formula(s.replace(a, "(opening + prem_to_av_pp(t) - wd_capped_pp(t))"))
    s = sp.av_pp_at.formula.source; b = "return av_pp_at(t, BEF_WD) - wd_pp(t)"; assert s.count(b) == 1
    sp.av_pp_at.set_formula(s.replace(b, "return av_pp_at(t, BEF_WD) - wd_capped_pp(t)"))


def hexed(dv, cs, **extra):
    dv, cs = np.asarray(dv, dtype=float), np.asarray(cs, dtype=float)
    return dict(**extra, months=[-1, 11, 23], keys=list(range(12)), dv01=dv.tolist(), cs01=cs.tolist(),
                dv01_hex=[[x.hex() for x in r] for r in dv.tolist()], cs01_hex=[[x.hex() for x in r] for r in cs.tolist()],
                dv01_total=float(dv.sum()), cs01_total=float(cs.sum()))


def main():
    from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import build_model, report
    from lifelib.libraries.uslib.products.fixed_deferred_annuity import run_dv01_sec as R
    from reduce import reduce
    prov = f"live modelx, reduced scope (reduce.py), make_references.py {MODE}"
    if MODE in ("c1", "c2", "evalchange"):
        m = reduce(build_model())
        if MODE == "c1":
            for sp in (m.Actual, m.Valuation): change_c1(sp)
        elif MODE == "evalchange":
            for sp in (m.Actual, m.Valuation): change_eval(sp)
        else:
            assert m.Market.shock_bp == 1e-4; m.Market.shock_bp = 2e-4
        t0 = time.perf_counter(); dv, cs = report.live_report(m, 1, 2); dt = time.perf_counter() - t0
        extra = dict(task={"c1": "change C1", "c2": "re-run C2", "evalchange": "evaluator's change (check 7)"}[MODE], book="shipped (14 policies)")
        if MODE == "c2": extra["parameter"] = "shock_bp = 2e-4"
        res = hexed(dv.to_numpy(), cs.to_numpy(), provenance=prov, live_seconds=dt, **extra)
    elif MODE == "twins":
        tmp = tempfile.mkdtemp(); book = R.write_book(Path(tmp) / "book", 7)
        m = reduce(build_model(input_dir=book)); V, M = m.Valuation, m.Market
        ids = list(V.point_indices()); assert ids == list(range(7)), ids
        N = 1050; keys = range(12); S = 1; dv, cs = [], []
        t0 = time.perf_counter()
        for mo in (-1, 11, 23):
            pv = {(i, k): V[mo, i, S, k].liability_pv() for i in ids for k in [-1, *keys]}
            offs = list(V.projection_months(mo))
            cf1 = {i: [V[mo, i, S, -1].cashflow_at_offset(j) for j in offs] for i in ids}
            base = 0.0
            for n in range(N): base += pv[n % 7, -1]
            cf = {j: 0.0 for j in offs}
            for n in range(N):
                c = cf1[n % 7]
                for q, j in enumerate(offs): cf[j] += c[q]
            drow, crow = [], []
            for k in keys:
                sh = 0.0
                for n in range(N): sh += pv[n % 7, k]
                drow.append(base - sh)
                mk = M[mo + 1, S, k]; disc = [mk.price(mo + j + 2) for j in cf]
                crow.append(base - float(-np.dot(tuple(cf.values()), disc)))
            dv.append(drow); cs.append(crow)
            for i in ids:
                for k in [-1, *keys]: del V[mo, i, S, k]
        res = hexed(dv, cs, provenance=prov, live_seconds=time.perf_counter() - t0, task="timing book",
                    book="twins1050: policy n = 0..1049 is shipped point index n mod 7")
    else:
        raise SystemExit("MODE: c1 | c2 | twins | evalchange")
    json.dump(res, open(OUT, "w"), indent=1)
    print(MODE, "dv01_total", res["dv01_total"], "cs01_total", res["cs01_total"], f"{res['live_seconds']:.0f} s")


t = threading.Thread(target=main); t.start(); t.join()
