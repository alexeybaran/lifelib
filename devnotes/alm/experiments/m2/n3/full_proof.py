"""N3 proof (c): the link's liability vector against the full dv01_sec model on the same policies.

usage: python full_proof.py POL     (PYTHONPATH empty: the venv's modelx-cython 9599e52 and modelx,
       with which the full reference build was made)  -> results/full_dv01_POL.json
In this process: the full compiled DV01 SEC build /root/alm_build/m2/native-analysis/dv01-9599
(Spaces Data, ESG, Market, Actual, Valuation, Outer; full spec; built before S0a) on the book of
POL policies (S0a input folders, one-tenor shock file):
  * the direct route, item by item: Valuation[-1, i, 1, -1].cashflow_at_offset(k) for every
    policy i and k = 0 .. 599, summed over policies in the collect's order (total = total + value,
    from the first item's value), and liability_pv() summed alike;
  * the collect route with Actual's openings (collect_history), Valuation.collect(-1, 1, -1).sum;
  * for information: Actual[i, 1].net_cf(t), the policies' projection along ESG path 1 (the
    market observed each month), summed over policies, t = 0 .. 599.
Every value as float.hex.
"""
import json
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
FULL = Path('/root/alm_build/m2/native-analysis/dv01-9599')
BOOKS = {7: '/root/alm_build/m2/s0a/inputs/twins_p60', 14: '/root/alm_build/m2/s0a/inputs/shipped_p60'}
TABLES = ('model_point_table', 'mort_table', 'surr_charge_table', 'surr_charge_age_cap_table',
          'rate_scenario', 'withdrawal_table', 'mva_factor_table', 'shock_key_months')


def main(pol, out):
    import importlib
    sys.path.insert(0, str(FULL))
    m = importlib.import_module('model_cy').mx_model
    cls = importlib.import_module('model_cy._mx_classes')
    assert Path(cls.__file__).suffix == '.so'
    m.path = Path(BOOKS[pol]) / 'model'
    for t in TABLES:
        getattr(m.Data, t)()
    m.ESG.param_table()
    m.ESG.curve_knots()
    V, A = m.Valuation, m.Actual
    ids = list(V.point_indices())
    direct_cf = None
    direct_pv = None
    for i in ids:
        v = V[-1, i, 1, -1]
        cf = [v.cashflow_at_offset(k) for k in range(600)]
        pv = v.liability_pv()
        direct_cf = cf if direct_cf is None else [a + b for a, b in zip(direct_cf, cf)]
        direct_pv = pv if direct_pv is None else direct_pv + pv
    actual = None
    for i in ids:
        a = A[i, 1]
        cf = [a.net_cf(t) for t in range(600)]
        actual = cf if actual is None else [x + y for x, y in zip(actual, cf)]
    V.collect_history = True
    A.opening_months = (0,)
    A.collect(1)
    s = V.collect(-1, 1, -1).sum
    V.collect_history = False
    out.update(policies=pol, ids=ids, book_projection_end=int(m.Data.book_projection_end()),
               direct_pv=direct_pv.hex(), direct_cf=[x.hex() for x in direct_cf],
               collect_pv=s.pv.hex(), collect_cf={str(k): s.cf[k].hex() for k in s.cf},
               actual_net_cf=[x.hex() for x in actual])


if __name__ == '__main__':
    pol = int(sys.argv[1])
    sys.setrecursionlimit(20_000)
    threading.stack_size(268_435_455)
    out = {}
    th = threading.Thread(target=main, args=(pol, out))
    th.start()
    th.join()
    p = HERE / 'results' / f'full_dv01_{pol}.json'
    p.write_text(json.dumps(out))
    print(p, out.get('collect_pv'), out.get('direct_pv'))
