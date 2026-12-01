"""Call overhead of each residual shape, on a cached residual (cache hit), ns per call.

    python overhead.py RUNTIME BUILD_DIR
"""
import json, sys, time
sys.path.insert(0, '.')
import premsolve
from bench import load
from model_refs import set_refs
sys.setrecursionlimit(20000)
rt, b = sys.argv[1], sys.argv[2]
base = load(rt, b)
m = type(base)() if rt != 'live' else base
set_refs(m, variant=1)
c = m.Calib[0]
c.Trial[3.0].residual(); c.trial_residual(3.0)
shapes = {
    'bound Cell c.trial_residual': c.trial_residual,
    'lambda p: c.Trial[p].residual()': lambda p: c.Trial[p].residual(),
    'Output(c.Trial, "residual")': premsolve.Output(c.Trial, 'residual'),
    'lambda p: c.trial_residual(p)': lambda p: c.trial_residual(p),
}
N = 200_000 if rt != 'live' else 5_000
out = {}
for name, f in shapes.items():
    best = 1e9
    for _ in range(7):
        t0 = time.perf_counter()
        for _ in range(N):
            f(3.0)
        best = min(best, time.perf_counter() - t0)
    out[name] = round(1e9 * best / N, 1)
print(json.dumps(dict(runtime=rt, ns_per_call_min_of_7=out)))
