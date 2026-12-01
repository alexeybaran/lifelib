"""Task 4: collect overhead per item (trivial Space) and per call (one-element-domain trial).

    python bench_collect.py BUILD_DIR EXT_DIR OUT.json [repeats]
"""
import json, resource, sys, time
import numpy as np

build, ext, out = sys.argv[1:4]
R = int(sys.argv[4]) if len(sys.argv) > 4 else 9
sys.path[:0] = [ext, build]
from common import env, summary  # noqa

res = {'env': env(), 'repeats': R}


def rss_mb():
    with open('/proc/self/status') as f:
        for line in f:
            if line.startswith('VmRSS'):
                return int(line.split()[1]) / 1024


for pkg in ('xcost_nomx_cy', 'xcost_nomx'):
    label = 'compiled' if pkg.endswith('_cy') else 'exported'
    mod = __import__(pkg)
    d = {}
    for space in ('Trivial', 'TrivialInd'):
        for n in (1, 10, 100, 1000, 10000, 100000):
            reps = R if n <= 10000 else max(3, R // 3) if label == 'exported' else R
            m = type(mod.mx_model)()
            m._mx_collect_workers = 1
            S = getattr(m, space)
            S.n_items = n
            t = time.perf_counter(); r0 = S.collect(0); warm = time.perf_counter() - t
            ts = []
            for rep in range(1, reps + 1):
                t = time.perf_counter(); r = S.collect(rep); ts.append(time.perf_counter() - t)
            assert abs(r.sum.y - sum((p + 0.5) * 2 for p in range(n))) < 1e-6 * n * n
            d[f'{space}_{n}'] = {'items': n, 'us_per_call': summary(ts, 1e6),
                                 'us_per_item': summary(ts, 1e6 / n), 'warmup_us': warm * 1e6}
            del m, S, r, r0
        # least-squares fixed + per-item fit on the medians
        ns = np.array([1, 10, 100, 1000, 10000, 100000], float)
        ys = np.array([d[f'{space}_{int(n)}']['us_per_call']['median'] for n in ns])
        A = np.vstack([np.ones_like(ns), ns]).T
        w = 1.0 / ys                       # relative weighting
        coef = np.linalg.lstsq(A * w[:, None], ys * w, rcond=None)[0]
        d[f'{space}_fit'] = {'fixed_us': coef[0], 'per_item_us': coef[1]}
    # disposable trial: one-element domain, a new funding amount b per call
    m = type(mod.mx_model)()
    m._mx_collect_workers = 1
    T = m.Trial
    calls = 20000 if label == 'compiled' else 5000
    T.collect(0.25)
    rss0 = rss_mb()
    blocks = []
    k = 0
    for _ in range(R):
        t = time.perf_counter()
        for _ in range(calls // R):
            T.collect(0.5 + k); k += 1
        blocks.append((time.perf_counter() - t) / (calls // R))
    rss1 = rss_mb()
    d['trial_one_element'] = {'calls': k, 'us_per_call': summary(blocks, 1e6),
                              'rss_growth_kb_per_retained_result': (rss1 - rss0) * 1024 / k}
    res[label] = d
    print(label, {k: round(v['us_per_item']['median'], 3) for k, v in d.items() if 'us_per_item' in v},
          {k: v for k, v in d.items() if k.endswith('fit')}, d['trial_one_element'], flush=True)
json.dump(res, open(out, 'w'), indent=1, default=float)
