"""Time the X-COST inner trial per package, in the order given, in one process.
usage: python inner_order.py BUILD EXT N MONTHS REPEATS pkg [pkg ...]"""
import sys, time, json, resource
build, ext = sys.argv[1:3]; N, M, REP = map(int, sys.argv[3:6]); pkgs = sys.argv[6:]
sys.path[:0] = [ext, build]
out = []
for pkg in pkgs:
    mod = __import__(pkg)
    m = type(mod.mx_model)(); I = m.Inner
    I.n_inst = N; I.months = M; I.liab0 = 0.004 * N
    I.R(); I.V()
    ts = []
    for k in range(REP + 1):
        b = 1.0 + 0.01 * k
        t = time.perf_counter(); I.min_cash(b); ts.append((time.perf_counter() - t) * 1e6 / M)
    minflt = resource.getrusage(resource.RUSAGE_SELF).ru_minflt
    out.append((pkg, round(sorted(ts[1:])[len(ts[1:]) // 2], 2), round(min(ts[1:]), 2), round(ts[0], 2), minflt))
    del m, I
print(json.dumps(out))
