"""Review experiment: time the incumbent's compiled route on VA_US_SEC: the modelx-cython build
of the same model (built outside the repository with upstream lifelib 0.17.6's build_sec_cy.py),
reading the same four result tables per model point as dump_va.py reads from live modelx.
Usage: /root/.venv-alm/bin/python time_va_compiled.py BUILD_DIR [REPEATS]
"""
import gc, sys, time
sys.setrecursionlimit(20000)
sys.path.insert(0, sys.argv[1])
t0 = time.perf_counter()
from VA_US_SEC_nomx_cy import mx_model as model
load_s = time.perf_counter() - t0
n = len(model.Data.model_point_table())
outs = ("result_cf", "result_pols", "result_av", "result_bases")
best, months, check = 1e9, 0, 0.0
for rep in range(int(sys.argv[2]) if len(sys.argv) > 2 else 3):
    t0 = time.perf_counter(); months = 0; check = 0.0
    for i in range(n):
        sp = model.Projection[i]
        fr = [getattr(sp, o)() for o in outs]
        months += sp.proj_len()
        check += float(fr[0]["net_cf"].sum())
        del model.Projection[i]
    best = min(best, time.perf_counter() - t0)
    gc.collect()
names = ("pols_if premiums asset_charges fees_glwb fees_gmdb maint_fees withdrawals glwb_payments expenses commissions premium_taxes net_cf "
         "pols_death pols_lapse pols_maturity pols_new_biz asset_charge_pp av_pp fee_glwb_pp fee_gmdb_pp fund_expense_pp maint_fee_pp "
         "surr_benefit_pp adj_pp bb_pp db_pp gawa_pp gmdb_claim_pp gwb_pp moneyness_glwb moneyness_gmdb np_pp rb_pp rp_pp wd_pp").split()
best_cells = best_net = 1e9
for rep in range(5):                      # the same cells, read one by one from Python, without the result tables
    t0 = time.perf_counter()
    for i in range(n):
        sp = model.Projection[i]
        fs = [getattr(sp, c) for c in names]
        for t in range(sp.proj_len()):
            for f in fs: f(t)
        del model.Projection[i]
    best_cells = min(best_cells, time.perf_counter() - t0); gc.collect()
    t0 = time.perf_counter()
    for i in range(n):
        sp = model.Projection[i]
        for t in range(sp.proj_len()): sp.net_cf(t)
        del model.Projection[i]
    best_net = min(best_net, time.perf_counter() - t0); gc.collect()
print(f"  the 35 output cells read one by one from Python (no tables): {best_cells / months * 1e6:.2f} us per policy-month; net_cf only: {best_net / months * 1e6:.2f} us per policy-month")
print(f"compiled modelx-cython VA_US_SEC: load {load_s:.2f} s; {n} points, {months} policy-months in {best:.3f} s = {best / months * 1e6:.1f} us per policy-month "
      f"(result tables included); sum of net_cf {check!r}")
