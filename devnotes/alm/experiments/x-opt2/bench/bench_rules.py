"""Rule (inner strategy) versus the LP on the same mandate: time, objective, key-rate gap left,
named rows violated.  Usage: bench_rules.py N M cash_share [reps]"""
import sys
import time
from dataclasses import replace

from common import emit, stats
import numpy as np

from almopt import decision as dc, xmandate as xm, rules

N, M, cs = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
reps = int(sys.argv[4]) if len(sys.argv) > 4 else 7
inst = dc.Instance(N, M, cash_share=cs)
prep = inst.prepare()
ca = dc.evaluate_pool(prep, inst.path, 0, inst.edges)
st, lt, mk = inst.state(), inst.target(), inst.mkt()
md = xm.default_mandate()
Du = xm.decision_data(replace(md.params, sell_granularity='unit'), st, ca, lt, mk)
L = float(lt.value_ccy.sum())
methods = {
    'lp (group sells, pricing)': lambda: xm.decide(md, st, ca, lt, mk, pricing=300),
    'lp (unit sells)': lambda: xm.decide(md.with_params(sell_granularity='unit'), st, ca, lt, mk),
    'rule priority + rebalance': lambda: rules.decide(md, st, ca, lt, mk, sale_mode='priority'),
    'rule pro-rata + rebalance': lambda: rules.decide(md, st, ca, lt, mk, sale_mode='pro_rata'),
    'rule priority, no rebalance': lambda: rules.decide(md, st, ca, lt, mk, sale_mode='priority',
                                                        rebalance=False),
    'rule pro-rata, no rebalance': lambda: rules.decide(md, st, ca, lt, mk, sale_mode='pro_rata',
                                                        rebalance=False),
}
out = []
for name, f in methods.items():
    f()
    ts = []
    for _ in range(reps):
        t = time.perf_counter(); pl = f(); ts.append(time.perf_counter() - t)
    chk = rules.check(md, pl, Du)
    out.append(dict(method=name, time=stats(ts), objective=chk.objective,
                    parts={k: v for k, v in chk.parts.items()}, kr_gap=chk.kr_gap,
                    kr_gap_pct_liab_kr=chk.kr_gap / float(np.abs(Du.L_kr).sum()) * 100,
                    violated=len(chk.violations), by_group=chk.by_group(),
                    worst=chk.violations[:4], n_buy=len(pl.buy_rows), n_sell=len(pl.sell_row),
                    traded=chk.traded, traded_pct=chk.traded / Du.base * 100))
emit('rules.jsonl', dict(N=N, M=M, cash_share=cs, reps=reps, results=out))
