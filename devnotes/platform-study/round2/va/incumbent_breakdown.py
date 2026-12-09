"""Round 2: where the compiled incumbent's time on VA_US_SEC goes, so the Julia comparison can be
judged like for like. Usage: /root/.venv-alm/bin/python incumbent_breakdown.py BUILD_DIR"""
import gc, sys, time
sys.setrecursionlimit(20000)
sys.path.insert(0, sys.argv[1])
from VA_US_SEC_nomx_cy import mx_model as model
P = model.Projection
n = len(model.Data.model_point_table())
def best(f, reps=7):
    b = 1e9
    for _ in range(reps):
        gc.collect(); t0 = time.perf_counter(); f(); b = min(b, time.perf_counter() - t0)
    return b
months = sum(P[i].proj_len() for i in range(n))
for i in range(n): del P[i]
def create_only():
    for i in range(n):
        sp = P[i]; sp.proj_len(); del P[i]
def net_cf():
    for i in range(n):
        sp = P[i]
        for t in range(sp.proj_len()): sp.net_cf(t)
        del P[i]
def net_cf_last_first():      # one call that pulls the chain, then the reads
    for i in range(n):
        sp = P[i]; m = sp.proj_len()
        for t in range(m): sp.net_cf(t)
        for t in range(m): sp.net_cf(t)      # second pass: cached reads from Python
        del P[i]
tc, tn, tn2 = best(create_only), best(net_cf), best(net_cf_last_first)
print(f"{n} points, {months} policy-months")
print(f"create item + proj_len + delete: {tc*1e3:.2f} ms = {tc/n*1e3:.3f} ms per item")
print(f"net_cf, fresh item per point:    {tn*1e3:.2f} ms = {tn/months*1e6:.2f} us per policy-month")
print(f"  of which item creation/deletion {tc/tn*100:.0f} %; calculation only {(tn-tc)/months*1e6:.2f} us per policy-month")
print(f"  a cached read from Python (second pass): {(tn2-tn)/months*1e9:.0f} ns per call")
import resource; print("maxrss MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024)
