"""N1 reference: the simple policy (fixedprop2.FixedProportions2, pro-rata funding) on W1 run 0's
path with f8's table host (nhost.TableHost), recorded month by month in full, for the
bit-equality checks of forms K and C.

usage:  python ref.py N            -> /root/alm_build/m2/n1/ref_N.pkl  (N = 100 or 5000)
N < 5000: the opening book is f6's stratified sample (booksample.apply).
Run settings as f8's timed runs (checks on here; they only check), fast_hold on, a first run
then a repeat on the path (the repeat is recorded; the two are compared).
"""
import pickle
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
P1 = HERE.parent / 'p1'
sys.path.insert(0, str(P1 / 'f8'))
sys.path.insert(0, str(P1 / 'f6'))
import simple_run as sr  # noqa: E402
from simple_run import st, nhost, np, fp  # noqa: E402
import pathdata  # noqa: E402
import universe  # noqa: E402
import env  # noqa: E402
import booksample  # noqa: E402

OUT = Path('/root/alm_build/m2/n1')


def setup(n, run=0):
    """Path, spec, strategy object, month inputs (as simple_run.setup), with the opening book
    replaced by the n-instrument sample when n < 5000."""
    path = pathdata.PathData(env.CAPTURE, run)
    info = booksample.apply(path, n) if n < 5000 else None
    spec = path.cap.run_spec['spec']
    S = st.strategy_object(path, spec)
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    for dm in path.cap.manifest['decisions']:
        path.pool(dm)
    universe.share_decisions(path)
    return path, spec, S, mis, info


def run(path, spec, S, mis, nk, b=None, checks=True, record=True):
    import dataclasses
    if b is not None:
        spec = dataclasses.replace(spec, opening=dataclasses.replace(spec.opening, amount=float(b)))
    P = st.make_policies(path, spec, S.params, S, trial=0)
    P.checks = checks
    strat = fp.FixedProportions2(S.params, P=P, keep_records=record)
    P.fast_hold = True
    H = nhost.TableHost(nk, P.C, P.NS)
    nhost.install(P, H)
    fx = path.fxv
    out = []
    plans = {}

    def emit(M):
        p = M.plan
        r = dict(t=M.t, cash=M.cash.copy(), coll=M.coll.copy(), value=M.value,
                 value_pre=M.value_pre, receipts=M.receipts.copy(), mtm_pre=M.mtm_pre.copy(),
                 mtm_post=np.array(M.mtm_post, float), need=M.funding_need,
                 liq=M.liquidity_pre, floor=M.cash_floor, method=p.method,
                 tc=np.array(M.trade_cash, float), cash_pre=M.cash_pre.copy(),
                 order=list(M.qty.keys()), cash_rep=float(M.cash @ fx[M.t]))
        if record:
            r['qty'] = {d: u.copy() for d, u in M.qty.items()}
            if p.method in ('fixed', 'prorata_funding'):
                r['dq'] = {d: np.array(x, float) for d, x in p.dq.items()}
                r['diag'] = {k: (np.array(v) if isinstance(v, np.ndarray) else v)
                             for k, v in p.diagnostics.items()}
                r['buy_rows'] = np.array(p.buy_rows)
                r['buy_units'] = np.array(p.buy_units)
                r['cost_rep'] = M.cost_rep
        out.append(r)
        return None
    P.emit = emit
    c0, v0 = st.opening_carry(path, spec, P)
    opening = dict(qty={d: u.copy() for d, u in c0.qty.items()}, cash=c0.cash.copy(),
                   coll=c0.coll.copy(), value=v0)
    t0 = time.perf_counter()
    carry, _, _ = st.run_loop(c0, mis, P, strat)
    wall = time.perf_counter() - t0
    return dict(opening=opening, months=out, wall=wall, records=strat.records, w=strat.w,
                tau=strat.tau)


def main(n):
    path, spec, S, mis, info = setup(n)
    nk = nhost.load()
    r1 = run(path, spec, S, mis, nk)
    r2 = run(path, spec, S, mis, nk)
    same = all(a['cash_rep'] == b['cash_rep'] and a['value'] == b['value']
               for a, b in zip(r1['months'], r2['months']))
    r2['first_equals_repeat'] = same
    r2['sample'] = info
    r2['first_wall'] = r1['wall']
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f'ref_{n}.pkl', 'wb') as f:
        pickle.dump(r2, f)
    ms = r2['months']
    print(dict(n=n, first_equals_repeat=same, first_wall=round(r1['wall'], 3),
               repeat_wall=round(r2['wall'], 3), funding=sum(m['method'] == 'prorata_funding' for m in ms),
               decisions=sum(m['method'] == 'fixed' for m in ms),
               end_value=ms[-1]['value'], end_cash=ms[-1]['cash_rep'], sample=info))


if __name__ == '__main__':
    main(int(sys.argv[1]))
