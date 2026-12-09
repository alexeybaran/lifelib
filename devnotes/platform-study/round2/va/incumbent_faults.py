"""Round 2: page faults and item size behind the compiled incumbent's VA time. Usage: python incumbent_faults.py BUILD_DIR"""
import gc, sys, time, resource
sys.setrecursionlimit(20000); sys.path.insert(0, sys.argv[1])
from VA_US_SEC_nomx_cy import mx_model as model
P = model.Projection; n = len(model.Data.model_point_table())
def run():
    m = 0
    for i in range(n):
        sp = P[i]; k = sp.proj_len(); m += k
        for t in range(k): sp.net_cf(t)
        del P[i]
    return m
run(); gc.collect()
f0 = resource.getrusage(resource.RUSAGE_SELF).ru_minflt; t0 = time.perf_counter(); m = run(); dt = time.perf_counter() - t0
f1 = resource.getrusage(resource.RUSAGE_SELF).ru_minflt
print(f"net_cf pass: {dt*1e3:.1f} ms, {f1-f0} minor page faults = {(f1-f0)/n:.0f} per item ({(f1-f0)/n*4/1024:.1f} MB touched per item); {dt/m*1e6:.2f} us per policy-month")
sp = P[0]; print("item object size (tp_basicsize):", type(sp).__basicsize__ / 2**20, "MB")
# keep one item alive and time only the cached re-read, then a second fresh item of the same point
