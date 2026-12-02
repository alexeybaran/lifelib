"""X-OPT2's 600-month portfolio run (live modelx, one path, 50 annual decisions) with the
X-OPT4 layer: the Strategy's ``xm.decide`` either as before (one-shot) or through a
``Decider`` kept for the whole run (update mode), or the selling rule.
Usage: bench_portfolio.py N M MODE [pricing]     MODE: oneshot | warm | rule"""
import sys
import time

from common import emit
import numpy as np

import model
import replay
from almopt import xmandate as xm

N, M, MODE = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
pricing = int(sys.argv[4]) if len(sys.argv) > 4 else 0


class WarmXM:
    """Stands in for the module ``xmandate`` in the Strategy space: same ``decide`` call, one
    Decider (Session) per mandate kept across the run's decisions."""

    def __init__(self):
        self.deciders = {}

    def decide(self, md, st, cands, liab, mkt, pricing=0, timings=None):
        d = self.deciders.get(id(md))
        if d is None:
            d = self.deciders[id(md)] = (md, xm.Decider(md, mode='warm', pricing=pricing))
        return d[1].decide(st, cands, liab, mkt, timings=timings)

    def __getattr__(self, name):
        return getattr(xm, name)


md = xm.default_mandate()
t0 = time.perf_counter()
m, s, inst = model.build(N=N, M=M, n_dec=49, method='rule' if MODE == 'rule' else 'lp',
                         mandate=md, pricing=pricing)
if MODE == 'warm':
    s.Strategy.xm = WarmXM()
t_build = time.perf_counter() - t0
rows, wall = model.run(s, T=589)
dec = [r for r in rows if r['decision']]
tim = {k: sum(r['timing'].get(k, 0.0) for r in dec if isinstance(r['timing'].get(k, 0.0), float))
       for k in dec[0]['timing']}
rep = replay.compare(s, 589)
emit('portfolio.jsonl', dict(
    N=N, M=M, mode=MODE, pricing=pricing, wall_s=wall, decisions=len(dec),
    decision_s={k: v for k, v in tim.items()}, held=[r['held'] for r in dec][::8],
    status=sorted({r['status'] for r in dec}),
    objectives=[r['objective'] for r in dec],
    id_cash=max(r['id_cash'] for r in rows), id_units=max(r['id_units'] for r in rows),
    replay_cash_rel=rep['cash_rel'], replay_units=rep['units'],
    end_cash=rows[-1]['cash']))
