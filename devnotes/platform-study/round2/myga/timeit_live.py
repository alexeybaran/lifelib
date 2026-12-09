"""Live modelx work per policy: evaluate the result quantities for every shipped policy of a fresh model."""
import sys, time, modelx as mx
MODELDIR, which = sys.argv[1], sys.argv[2]
if which == "ulsg":
    Q = [(c, ()) for c in ["pols_if", "premiums", "claims_death", "claims_lapse", "claims_refund", "withdrawals", "expenses",
           "premium_taxes", "net_cf", "av_pp", "sg_pp", "mth_deduction_forgone_pp", "status", "grace_mth", "is_guar_active"]]
else:
    Q = [(c, ()) for c in ["pols_if", "premiums", "withdrawals"]] + [("claims", (k,)) for k in range(4)] + \
        [(c, ()) for c in ["commissions", "expenses", "premium_taxes", "net_cf", "av_pp", "mgsv_pp", "surr_value_pp", "lapse_rate"]]
best = 1e9
for rep in range(3):
    m = mx.read_model(MODELDIR); P = m.Projection; n = len(m.Data.model_point_table())
    t0 = time.perf_counter(); months = 0; ncached = 0
    for i in range(n):
        sp = P[i]; L = sp.proj_len(); months += L
        for c, a in Q:
            f = getattr(sp, c)
            for t in range(L): f(t, *a)
    dt = time.perf_counter() - t0; best = min(best, dt)
    ncached = sum(len(dict(getattr(P[i], c.name if hasattr(c, 'name') else c))) for i in range(n) for c in P.cells)
    mx.get_models()  # keep
    m.close()
print(f"{which}: {n} points, {months} policy-months, best of 3 {best:.3f} s = {best/n*1e3:.1f} ms per policy, {ncached} cached values = {ncached/n:.0f} per policy")
