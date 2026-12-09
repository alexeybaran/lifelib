"""Round 2: confirm the reference of the pilot's change task C1 with live modelx (about 12 minutes).
Applies the change of make_change_reference.py to the live DV01 model and compares the report with
pilot-inputs/dv01/expected_change_C1.json. Usage: PYTHONPATH=<repo> /root/.venv-alm/bin/python confirm_change_live.py PACK_DIR"""
import json, sys, threading, time
import numpy as np
sys.setrecursionlimit(100000); threading.stack_size(268_435_455)
def main():
    from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import build_model, report
    m = build_model(); exp = json.load(open(sys.argv[1] + "/expected_change_C1.json"))
    for sp in (m.Actual, m.Valuation):
        sp.rider_charge_rate = 0.003
        sp.new_cells("rider_charge_pp", "def rider_charge_pp(t):\n    if not is_active(t):\n        return 0.0\n    return rider_charge_rate / 12.0 * av_pp_at(t, BEF_INV)\n")
        sp.new_cells("rider_charges", "def rider_charges(t):\n    if not is_active(t):\n        return 0.0\n    return rider_charge_pp(t) * pols_if(t)\n")
        s = sp.av_pp.formula.source; a = "(opening + prem_to_av_pp(t) - wd_pp(t)) * (1.0 + credit_rate_mth(t))"; assert s.count(a) == 1
        sp.av_pp.set_formula(s.replace(a, "(opening + prem_to_av_pp(t) - wd_pp(t) - rider_charge_pp(t)) * (1.0 + credit_rate_mth(t))"))
        s = sp.contract_net_cf.formula.source; b = "- premium_taxes(t)"; assert s.count(b) == 1
        sp.contract_net_cf.set_formula(s.replace(b, "- premium_taxes(t) + rider_charges(t)"))
    t0 = time.perf_counter(); dv, cs = report.live_report(m, 1, 2); dt = time.perf_counter() - t0
    dv, cs = dv.to_numpy(), cs.to_numpy(); e_dv, e_cs = np.array(exp["dv01"]), np.array(exp["cs01"])
    print(f"live modelx, changed model, {dt:.0f} s: dv01 {int((dv == e_dv).sum())} of 36 values bit-equal to expected_change_C1.json, max relative difference {np.max(np.abs(dv - e_dv) / np.abs(e_dv)):.2e}; "
          f"cs01 max absolute difference {np.max(np.abs(cs - e_cs)):.2e}; dv01_total {float(dv.sum())!r}")
t = threading.Thread(target=main); t.start(); t.join()
