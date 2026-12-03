"""live == exported == compiled: the same runs in the three runtimes, month rows compared.
usage: python bench/parity.py build DIR [RANGES_T]   (export + compile, ~15 min; the ranges
       declared for RANGES_T months, default 600: the one compiled model, W1 runs on it with
       its inputs bound, model.compile.load_bound)
       python bench/parity.py check DIR   (live, exported, compiled; prints the differences)"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'tests'))          # example_strategy (eighth check)
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402

from almcore.portfoliolib import RunSpec, StrategySpec, MergePolicy, Haircuts, HaircutRule  # noqa: E402
from model import build, compile as cmp, export, universe as U  # noqa: E402

T = 36
RUNS = (0, 1, 2, 3, 4, 5)
PATHS = (0, 9001, 1)


def specs():
    hc = Haircuts((HaircutRule('receipts', 'rating', 'BBB', 0.10),))
    return {0: RunSpec(horizon=T, label='rule'),
            1: RunSpec(horizon=T, strategy=StrategySpec('mandate'), label='mandate'),
            2: RunSpec(horizon=T, valuation='selective', haircuts=hc, label='selective + haircuts'),
            3: RunSpec(horizon=T, decision_every=6, merge=MergePolicy(at_decisions=True),
                       label='merged, 6-monthly'),
            # eighth check: a strategy written outside the core, exported and compiled
            4: RunSpec(horizon=T, strategy=StrategySpec('equal_weight'), label='equal weight'),
            # ninth check: a strategy outside the core that buys par swaps
            5: RunSpec(horizon=T, strategy=StrategySpec('barbell_swap', (('hedge_share', 1.0),)),
                       label='barbell + par-swap overlay')}


def kw():
    import example_strategy
    return dict(specs=specs(), templates=U.template_books(T, every=6), closes=range(-1, T, 6),
                strategies=example_strategy.STRATEGIES)


def collect(m):
    out = {}
    for s in PATHS:
        for r in RUNS:
            R = m.Path[s].Run[r]
            rows = [R.month_row(t) for t in range(T)]
            out[f'{s}/{r}'] = dict(
                cash=np.array([x['cash'] for x in rows]), value=np.array([x['value'] for x in rows]),
                coll=np.array([x['coll'] for x in rows]),
                units=np.array([sum(float(u.sum()) for u in R.qty(t).values()) for t in range(T)]),
                liab=np.array([m.Path[s].Liabilities.value(v, -1) for v in range(-1, T - 1, 6)]),
                kr=np.array([m.Path[s].Liabilities.sensitivities(v) for v in range(-1, T - 1, 6)]))
    return out


def diff(a, b):
    res = {}
    for k in a:
        d = {}
        for f in a[k]:
            x, y = a[k][f], b[k][f]
            ok = ~(np.isnan(x) | np.isnan(y))
            scale = max(np.abs(x[ok]).max(), 1e-300) if ok.any() else 1.0
            d[f] = dict(equal=bool(np.array_equal(x[ok], y[ok])),
                        rel=float(np.abs(x[ok] - y[ok]).max() / scale) if ok.any() else 0.0)
        res[k] = d
    return res


if __name__ == '__main__':
    folder = Path(sys.argv[2]).expanduser()
    if sys.argv[1] == 'build':
        rt = int(sys.argv[3]) if len(sys.argv) > 3 else 600
        sys.exit(cmp.compile_model(folder, T, ranges_T=rt, **kw()))
    live = build.build_model(model_name='PARLIVE', horizon=T, **kw())
    out = {'live': collect(live)}
    for pkg in ('core_model', 'core_model_cy'):
        out[pkg] = collect(export.load(folder, pkg))
    rep = {'live_vs_export': diff(out['live'], out['core_model']),
           'export_vs_compiled': diff(out['core_model'], out['core_model_cy'])}
    worst = {k: max(f['rel'] for d in v.values() for f in d.values()) for k, v in rep.items()}
    alleq = {k: all(f['equal'] for d in v.values() for f in d.values()) for k, v in rep.items()}
    print(json.dumps(dict(worst_rel=worst, bit_equal=alleq, detail=rep), indent=1))
