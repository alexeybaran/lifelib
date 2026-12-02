"""Full outer run (live modelx Portfolio): 50 annual decisions over 600 months on one path.
Usage: bench_portfolio.py N M method [gran] [pricing] [checks] [sale_mode]
  method: lp | rule;  gran: group | unit"""
import sys
import time

from common import emit
import numpy as np

import model
from almopt import xmandate as xm
import replay

N, M, method = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
gran = sys.argv[4] if len(sys.argv) > 4 else 'group'
pricing = int(sys.argv[5]) if len(sys.argv) > 5 else 300
checks = (sys.argv[6] if len(sys.argv) > 6 else '1') == '1'
sale_mode = sys.argv[7] if len(sys.argv) > 7 else 'priority'
cache_terms = (sys.argv[8] if len(sys.argv) > 8 else '1') == '1'
md = xm.default_mandate(sell_granularity=gran)
t0 = time.perf_counter()
m, s, inst = model.build(N=N, M=M, n_dec=50, method=method, mandate=md, pricing=pricing,
                         sale_mode=sale_mode, cache_terms=cache_terms)
t_build = time.perf_counter() - t0
rows, wall = model.run(s, T=600, checks=checks)
dec = [r for r in rows if r['decision']]
tim = {k: sum(r['timing'].get(k, 0.0) for r in dec) for k in dec[0]['timing']}
rec = dict(N=N, M=M, method=method, gran=gran, pricing=pricing, sale_mode=sale_mode,
           cache_terms=cache_terms,
           build=t_build, wall=wall,
           decisions=len(dec), decision_split=tim, decision_total=sum(tim.values()),
           recursion_other=wall - sum(tim.values()),
           held_at_decisions=[r['held'] for r in dec], buys=[r['n_buy'] for r in dec],
           pool=[r['pool'] for r in dec], status=sorted({r['status'] for r in dec}),
           cols=[r['cols'] for r in dec], rows=[r['rows'] for r in dec],
           fund_months=sum(1 for r in rows if r['method'] == 'fund' and r['n_sell']),
           mv=[r['mv'] for r in dec], live_end=rows[-1]['live'],
           cohorts_live_max=max(r['cohorts'] for r in rows),
           relaxed=[r['d'] for r in dec if r['status'] == 'relaxed'],
           sells_per_decision=[r['n_sell'] for r in dec])
if checks:
    rec.update(id_cash=max(r['id_cash'] for r in rows), id_units=max(r['id_units'] for r in rows),
               min_cash_instrument_holding=min(r['short'] for r in rows),
               id_value=max(abs(r['id_value']) for r in rows))
    t1 = time.perf_counter()
    rec['replay'] = replay.compare(s, 600)
    rec['replay_time'] = time.perf_counter() - t1
rec['retained'] = model.retained(s)
emit('portfolio.jsonl', rec)
