"""X1, A2s: scaling of the monthly loop in instruments (1,000 / 5,000 / 20,000 packages).

usage: /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python scale_a2s.py N
Appends one JSON line to results/scale_a2s.jsonl.

Synthetic book: W1's opening book (5,000 packages) taken (N < 5,000: its first N rows) or
replicated (N > 5,000: rows repeated) with run 0's opening units scaled by 5,000 / N, so the
opening value is about run 0's; run 0's path, policies and liabilities; the strategy holds at
decisions (empty plan: there is no pool for a synthetic book), so the funding rule sells pro rata
whenever cash runs short. 600 months, emit one flag a month (funding sale or not); kernel / outside split as time_a2s.py, with its
--breakdown timers (trades, funding rule, policies, step overhead).
"""
import dataclasses
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
from almcore import assetlib, portfoliolib as pf  # noqa: E402
from almcore.portfoliolib.spec import Position  # noqa: E402
import step as st  # noqa: E402
from identity import setup_run  # noqa: E402
import time_a2s as ta  # noqa: E402

_pc = time.perf_counter


class Hold:
    def plan(self, c, mi, M, P):
        return pf.empty_plan(mi.t, P.C, status='none', method='none'), {}


def main():
    N = int(sys.argv[1])
    load = os.getloadavg()
    t0 = _pc()
    path, spec, S, P, _ = setup_run(env.CAPTURE, 0, 'replay')
    raw = path.cap.universe['opening_book']
    n0 = raw.npkg
    rows = np.resize(np.arange(n0), N)
    book = assetlib.take(raw, rows)
    q0 = np.asarray(path.cap.opening['q'][0], float)
    units = q0[rows] * (n0 / N)
    o = spec.opening
    cash = ((path.info.currencies[P.REP], float(o.cash)),) if o.cash else ()
    spec = dataclasses.replace(spec, opening=Position(books=((0, book),), units=(units,),
                                                      cash=cash))
    P.spec = spec
    months = list(path.cap.months)
    mis = [path.month_inputs(t, spec) for t in months]
    c0, v0 = st.opening_carry(path, spec, P)
    P.emit = lambda M: M.plan.method == 'fund'     # a bool a month
    t_setup = _pc() - t0
    ta._wrap_breakdown()
    st.KERNEL.reset()
    st.KERNEL.timing = True
    t1 = _pc()
    carry, em, _ = st.run_loop(c0, mis, P, Hold())
    t_loop = _pc() - t1
    K = st.KERNEL.as_dict()
    kern = K['t_values'] + K['t_receipts'] + K['t_mtm']
    res = dict(N=N, months=len(months), loadavg_start=load, setup_s=t_setup, loop_s=t_loop,
               kernel_s=kern, outside_s=t_loop - kern, kernel=K,
               values_us_per_row=1e6 * K['t_values'] / K['rows_values'],
               outside_ms_per_month=1e3 * (t_loop - kern) / len(months),
               opening_value=v0, final_value_proxy=float(np.sum(carry.cash)),
               funding_months=int(sum(em)),
               rows_held_end=int(sum(carry.books[d].npkg for d in carry.qty)),
               breakdown_s=dict(ta._B))
    res['breakdown_s']['step_overhead'] = res['outside_s'] - sum(ta._B.values())
    with open(HERE / 'results' / 'scale_a2s.jsonl', 'a') as f:
        f.write(json.dumps(res, default=float) + '\n')
    print(json.dumps(res, default=float))


if __name__ == '__main__':
    main()
