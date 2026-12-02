"""One decision at the close of month 11 with 5,000 held units and a pool of ~1,000 or ~10,000
candidates: time of each Cell of Decision[11] (pool at par, its values and risk, the held and
candidate tables, the plan) for the rule and the mandate optimiser.  Liabilities: annuity.
usage: python bench/decision.py build DIR N_ISSUERS | python bench/decision.py run DIR R"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402

import w1_build  # noqa: E402
from almcore.portfoliolib import RunSpec, StrategySpec  # noqa: E402
from model import export, prepare_books as pb, universe as U  # noqa: E402

T = 24


def build(folder, n_issuers):
    book = pb.get_book(w1_build.N_OPEN)
    tpl = {11: U.template_books(T, n_issuers=n_issuers, months=[11])[11]}
    specs = {0: RunSpec(horizon=T, strategy=StrategySpec('rule', w1_build.W1)),
             1: RunSpec(horizon=T, strategy=StrategySpec('mandate', w1_build.W1[-1:]))}
    return export.export(folder, T, opening_book=book, opening_weights=np.ones(book.npkg),
                         templates=tpl, specs=specs, liabilities='annuity',
                         annuity=dict(amount=4.0e4))


def run(folder, r):
    import runlib as RL
    m = export.load(folder)
    R = m.Path[0].Run[r]
    for t in range(-1, 11):
        R.cash(t)
    R.cash_pre(11); R.buffer(11); R.cash_floor(11)
    for d in R.qty(10):
        R.rval(d, 11)
    D = R.Decision[11]
    out = {}
    for name in ('pool', 'pool_values', 'pool_risk', 'pool_dvd', 'held', 'cands', 'inputs', 'plan',
                 'new_cohort'):
        t0 = time.perf_counter()
        getattr(D, name)()
        out[name] = time.perf_counter() - t0
    pl = D.plan()
    print(json.dumps(dict(run=r, method=pl.method, held=int(D.held().n), offered=int(D.cands().n),
                          bought=int(len(pl.buy_rows)), sold=int(len(pl.sell_units)),
                          times=out, total=sum(out.values()), peak_rss_mb=RL.peak_rss_mb(),
                          lp=pl.diagnostics.get('timings', {}))))


if __name__ == '__main__':
    if sys.argv[1] == 'build':
        print('export s', build(sys.argv[2], int(sys.argv[3])))
    else:
        run(sys.argv[2], int(sys.argv[3]))
