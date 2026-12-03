"""Time per almcore function (orchestrator S4, 2026-12-03): (a) a W1 projection with haircuts
on all non-government holdings (receipts and sale proceeds) -- run 15; (b) a second run on the
same path that differs only in its opening scale (``Scaled(1.10)`` against 1.05) -- run 16:
its time is the cost of a trial of a funding solve (the path's market and liabilities are
already computed).  One process; per function: seconds and calls of each run.
usage: python bench/perf_trial.py build DIR      (export W1 with runs 15 and 16)
       python bench/perf_trial.py run DIR [PACKAGE]   (default core_model_cy: the one compiled
                                                       model with DIR's inputs bound)"""
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import almcore_path  # noqa: E402
almcore_path.setup()

import runlib as RL  # noqa: E402
from model import export  # noqa: E402

NONGOV = ('AAA', 'AA', 'A', 'BBB', 'BB', 'B', 'NR')


def specs():
    import w1_build as W
    from almcore.portfoliolib import RunSpec, StrategySpec, MergePolicy, Haircuts, HaircutRule, Scaled
    hc = Haircuts(tuple(HaircutRule(on, 'rating', r, rate) for r in NONGOV
                        for on, rate in (('receipts', 0.002), ('sales', 0.01))))
    base = RunSpec(horizon=W.T, strategy=StrategySpec('rule', W.W1), merge=MergePolicy(),
                   haircuts=hc, label='W1 rule, haircuts on non-government holdings')
    return {15: base,
            16: replace(base, opening=Scaled(ratio=1.10), label=base.label + ', opening x 1.10')}


def build(folder):
    import w1_build as W
    k = W.kw()
    k['specs'] = specs()
    print('export s', export.export(folder, W.T, **k))


def run(folder, pkg):
    RL.instrument()
    t0 = time.perf_counter()
    m = export.load(folder, pkg)
    load_s = time.perf_counter() - t0
    T = int(m.Path.horizon)
    out = dict(pkg=pkg, load_s=load_s, runs={})
    for r in (15, 16):
        c0 = dict(RL.COUNTS)
        t0 = time.perf_counter()
        ph, mem, rows, R = RL.run_phased(m, 0, r, T)
        calls = {k: RL.COUNTS[k] - c0.get(k, 0) for k in RL.COUNTS if RL.COUNTS[k] - c0.get(k, 0)}
        out['runs'][r] = dict(seconds=time.perf_counter() - t0, phases=ph, calls=calls,
                              value_end=rows[-1]['value'], cash_end=list(map(float, R.cash(R.last()))),
                              summary=RL.summary(rows))
    out['peak_rss_mb'] = RL.peak_rss_mb()
    print(json.dumps(out, default=float))


if __name__ == '__main__':
    if sys.argv[1] == 'build':
        build(sys.argv[2])
    else:
        run(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'core_model_cy')
