"""Task V timing-book size (coordinator): live modelx work per policy, measured the same way as myga/timeit_live.py:
a fresh model per repetition, every result quantity of the task evaluated for t = 0 .. proj_len() - 1 of every shipped
policy, best of 3; then the cached Cell values per policy.
Usage: PYTHONPATH=<lifelib> /root/.venv-alm/bin/python timeit_live.py MODEL_DIR ulsg|va"""
import sys, time, modelx as mx
MODELDIR, which = sys.argv[1], sys.argv[2]
if which == "ulsg":
    Q = [(c, ()) for c in ["pols_if", "premiums", "claims_death", "claims_lapse", "claims_refund", "withdrawals", "expenses",
           "premium_taxes", "net_cf", "av_pp", "sg_pp", "mth_deduction_forgone_pp", "status", "grace_mth", "is_guar_active"]]
else:   # the 20 quantities of make_va_inputs.py; DEATH, LAPSE = 0, 1
    Q = [(c, ()) for c in ["pols_if", "pols_lapse", "premiums", "asset_charges", "fees_glwb", "fees_gmdb", "maint_fees",
                           "withdrawals", "glwb_payments"]] + [("claims", (k,)) for k in range(2)] + [("surr_benefit_pp", ())] + \
        [(c, ()) for c in ["expenses", "net_cf", "av_pp"]] + [("sa_pp", (1,))] + \
        [(c, ()) for c in ["fund_expense_pp", "gwb_pp", "gawa_pp", "db_pp"]]
sys.setrecursionlimit(20000)
best = 1e9
for rep in range(3):
    m = mx.read_model(MODELDIR); P = m.Projection; n = len(m.Data.model_point_table())
    t0 = time.perf_counter(); months = 0
    for i in range(n):
        sp = P[i]; L = sp.proj_len(); months += L
        for c, a in Q:
            f = getattr(sp, c)
            for t in range(L): f(t, *a)
    dt = time.perf_counter() - t0; best = min(best, dt)
    ncached = sum(len(dict(c)) for i in range(n) for c in P[i].cells.values())
    m.close()
print(f"{which}: {n} points, {months} policy-months, best of 3 {best:.3f} s = {best/n*1e3:.1f} ms per policy, "
      f"{ncached} cached values = {ncached/n:.0f} per policy")
