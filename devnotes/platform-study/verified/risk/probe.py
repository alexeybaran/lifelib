"""Small synthetic asset/liability integration test. Run with python probe.py."""
from dataclasses import dataclass, replace, asdict
from decimal import Decimal
from pathlib import Path
import hashlib
import json
import math
import platform
import sys
import time

import numpy as np
import scipy
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
contract = (HERE / 'contract.json').read_bytes()
rules = json.loads(contract)
keys = rules['tenors_months']
errors = []


def check(expected, actual, *, record=True):
    e, a = np.asarray(expected), np.asarray(actual)
    assert e.shape == a.shape and np.isfinite(e).all() and np.isfinite(a).all()
    diff = np.abs(e - a)
    assert np.all(diff <= rules['absolute_usd'] + rules['relative'] * np.abs(e))
    assert np.all(a[e == 0] == 0)
    if record:
        errors.extend(diff.ravel().tolist())


@dataclass(frozen=True)
class Leg:
    name: str
    kind: str
    face: int
    end: int
    eur: bool = False


liabilities = (Leg('p1', 'fixed', 400, 60), Leg('p2', 'float', 300, 72, True),
               Leg('p3', 'fixed', 200, 36, True))
assets = (Leg('bond', 'fixed', 100, 60), Leg('frn', 'float', 100, 72, True),
          Leg('swap', 'swap', 100, 60), Leg('forward', 'fx', 100, 48, True),
          Leg('new', 'fixed', 100, 96))


def scalar(leg, close, bp):
    """Independent scalar oracle. Evaluate every shock separately."""
    flows = []
    for month in range(close + 2, leg.end + 1):
        if month % 12:
            continue
        m = month - close - 1
        face = leg.face * (1.1 if leg.eur else 1)
        rate = 0.02 + 0.0001 * m + 0.0002 * (close + 1) + 0.005 * leg.eur
        spread = 0.01 if leg.kind in ('fixed', 'float') else 0
        flows.append((month, m, face, rate, spread))

    def amount(month, face, rate):
        if leg.kind == 'fx':
            return (face - leg.face) if month == leg.end else 0.
        if leg.kind == 'swap':
            return face * (rate - 0.03)
        return face * ((month == leg.end) + (0.03 if leg.kind == 'fixed' else rate))

    base = sum(amount(t, f, r) * (1+r+s)**(-m/12) for t,m,f,r,s in flows)
    result = [base]
    cs = []
    for i, key in enumerate(keys):
        pv = credit = 0.
        for month, m, face, rate, spread in flows:
            if m < key and i > 0:
                w = max(0, (m-keys[i-1]) / (key-keys[i-1]))
            elif m > key and i < len(keys)-1:
                w = max(0, (keys[i+1]-m) / (keys[i+1]-key))
            else:
                w = 1.
            shock = rate + bp * 0.0001 * w
            disc = (1+shock+spread)**(-m/12)
            pv += amount(month, face, shock) * disc
            if spread:
                credit += amount(month, face, rate) * (disc - (1+rate+spread)**(-m/12))
        result.append(base - pv)
        cs.append(credit)
    return np.array(result + cs, dtype=float)


def batch(legs, close, bp):
    """Return policy x (PV, 12 DV01, 12 CS01). No scenario reuses a shocked cashflow."""
    m = np.arange(12-(close+1)%12, max(x.end for x in legs)-close, 12)
    dates = m + close + 1
    hats = np.stack([np.interp(m, keys, row) for row in np.eye(len(keys))])
    bumps = np.vstack((np.zeros(len(m)), hats)) * (bp / 10000)
    col = lambda field: np.array([getattr(x, field) for x in legs])[:, None, None]
    face, end, kind, eur = map(col, ('face', 'end', 'kind', 'eur'))
    rates = .02 + (m+2*(close+1))/10000 + .005*eur + bumps
    credit = (kind == 'fixed') | (kind == 'float')
    discount = (1+rates+credit*.01)**(-m/12)
    principal = (dates == end).astype(float)
    cf = np.select([kind=='fixed', kind=='float', kind=='swap', kind=='fx'],
                   [.03+principal, rates+principal, rates-.03, principal*(1-1/1.1)],
                   default=np.nan) * face * np.where(eur, 1.1, 1.) * (dates <= end)
    pv = (cf * discount).sum(axis=2)
    dv = pv[:, :1] - pv[:, 1:]
    cs = (credit * cf[:, :1] * (discount[:, 1:] - discount[:, :1])).sum(axis=2)
    return np.column_stack((pv[:, 0], dv, cs))


@dataclass(frozen=True)
class State:
    lots: tuple = (1, 1, 1, 1, 0)
    cost: tuple = (99., 100., 0., 8., 0.)
    cash: float = 200.


def trade(state, prices, target, floor=10., *, vector):
    """One-lot discrete strategy, enumerated independently in the scalar path."""
    px, dv = prices[:, 0], prices[:, 1:13]
    n = len(px)
    if vector:
        moves = np.vstack([np.zeros(n, int), np.stack((-np.eye(n, dtype=int),
                            np.eye(n, dtype=int)), axis=1).reshape(-1,n)])
        lots = moves + state.lots
        cash = state.cash - moves @ px
        valid = np.all(lots >= 0, axis=1) & (cash >= floor)
        if not valid.any():
            return None
        costs = ((lots @ dv - target)**2).sum(axis=1) + np.abs(moves).sum(axis=1)*1e-8
        idx = np.argmin(np.where(valid, costs, np.inf))
        held, free = tuple(map(int, lots[idx])), float(cash[idx])
    else:
        best = math.inf
        held = None
        for i, step in [(-1, 0)] + [(j,s) for j in range(n) for s in (-1,1)]:
            nxt = list(state.lots)
            nxt[i] += step
            money = state.cash - step*px[i]
            if min(nxt) < 0 or money < floor:
                continue
            loss = sum((sum(h*r for h,r in zip(nxt, col))-v)**2
                       for col,v in zip(dv.T, target)) + abs(step)*1e-8
            if loss < best:
                held, free, best = tuple(nxt), float(money), loss
        if held is None:
            return None
    basis = tuple((b+(j-i)*p if j>i else b*j/i if i else 0.)
                  for b,i,j,p in zip(state.cost,state.lots,held,px))
    check(state.cash + np.dot(px,state.lots), free + np.dot(px,held))
    return State(held,basis,free)


def funding(market, vector, limit=50):
    """Closed portfolio with annual settlements. Each trial starts from the same lots."""
    def run(cash):
        s = State(cash=cash)
        trace = []
        for close, (a, l, next_px, receipts, payouts) in market.items():
            previous = s
            s = trade(s,a,l[1:13],vector=vector)
            if s is None:
                return -math.inf, trace
            trades = np.subtract(s.lots, previous.lots)
            trace.append(dict(close=close, state=asdict(s), trades=trades.tolist(),
                              turnover=float(abs(trades) @ abs(a[:,0])),
                              residuals=(s.lots @ a[:,1:13]-l[1:13]).tolist(),
                              next_nav=float(s.lots @ next_px + s.cash)))
            surplus = float(s.cash + s.lots @ a[:,0] - l[0])
            s = replace(s, cash=float(s.cash + s.lots @ receipts - payouts))
        return surplus, trace

    lo, hi = 10., 10000.
    assert run(lo)[0] < 0 < run(hi)[0]
    for iteration in range(1, limit+1):
        mid = (lo+hi)/2
        if run(mid)[0] < 0:
            lo = mid
        else:
            hi = mid
        if hi-lo <= 1e-6:
            surplus, trace = run(hi)
            if abs(surplus) <= 1e-6:
                return hi, iteration, surplus, trace
    raise RuntimeError('funding not converged')


def settlement(leg, close):
    # First annual payment, fixed at the curve observed at the opening.
    r = .0212 + .0002*(close+1) + .005*leg.eur
    if leg.kind == 'fx':
        return .1*leg.face if close+13 == leg.end else 0.
    coupon = {'fixed': .03, 'float': r, 'swap': r-.03}[leg.kind]
    return leg.face*(1.1 if leg.eur else 1.)*(coupon + (close+13 == leg.end))


def qp(px, target):
    # Continuously sized relaxation with quadratic turnover.
    prices, exposure = px[:,0], px[:,1:13]
    start = np.array(State().lots, float)
    budget = State().cash - 10 + start @ prices
    def solve(x):
        return minimize(lambda h: np.sum((h@exposure-target)**2)+1e-6*np.sum((h-start)**2),
                        x, method='SLSQP', bounds=[(0,None)]*len(x),
                        constraints={'type':'ineq','fun':lambda h: (budget - h@prices)/100},
                        options={'ftol':1e-12})
    cold = solve(start)
    warm = solve(cold.x)
    assert cold.success and warm.success,(cold,warm)
    check(cold.x,warm.x)
    assert max(cold.x@prices,warm.x@prices) <= budget + 1e-6
    return dict(cold=cold.nit,warm=warm.nit,lots=cold.x.tolist(),objective=cold.fun)


def integrated(bp):
    ref, opt = {}, {}
    rows = []
    legs = assets + liabilities
    for close in rules['closes']:
        a = np.stack([scalar(leg,close,bp) for leg in legs])
        b = batch(legs,close,bp)
        check(a,b)
        for eur in (True,False):
            ii = [leg.eur == eur for leg in liabilities]
            check(a[len(assets):][ii].sum(axis=0),b[len(assets):][ii].sum(axis=0))
        check(a[len(assets):].sum(axis=0), b[len(assets):].sum(axis=0))
        rows.append(dict(close=close,scalar=a.tolist(),batch=b.tolist()))
        for table,values,nxt in [(ref,a,[scalar(x,close+1,bp)[0] for x in assets]),
                                  (opt,b,batch(assets,close+1,bp)[:,0])]:
            table[close] = (values[:len(assets)],values[len(assets):].sum(axis=0),
                            np.array(nxt), np.array([settlement(x,close) for x in assets]),
                            sum(settlement(x,close) for x in liabilities))
    try:
        funding(opt,True,1)
    except RuntimeError:
        pass
    else:
        raise AssertionError('unconverged solve accepted')
    result = funding(opt,True)
    expected = funding(ref,False)
    assert result == funding(opt,True)
    assert result[1] == expected[1]
    check(expected[:3],result[:3])
    for left,right in zip(expected[3],result[3],strict=True):
        assert left['trades']==right['trades'] and left['state']['lots']==right['state']['lots']
        for field in ('turnover','residuals','next_nav'):
            check(left[field],right[field])
        for field in ('cost','cash'):
            check(left['state'][field],right['state'][field])
    p,l,*_ = opt[-1]
    return dict(bp=bp,prices=rows,solve=result,qp=qp(p,l[1:13]))


def counterexamples():
    bonds = np.zeros((2,13))
    bonds[:,0] = 100
    bonds[0,1] = bonds[1,12] = 1
    target = np.arange(1.,13.)
    assert target.sum() == target[::-1].sum() == 78
    for vector in (False,True):
        def choose(t, cash=110., lots=(0,0), floor=10):
            return trade(State(lots,(0.,0.),cash),bonds,t,floor,vector=vector)
        assert choose(target).lots == (0,1)
        assert choose(target[::-1]).lots == (1,0)
        assert choose(target,109.999999).lots == (0,0)
        assert choose(target,floor=111) is None
        assert choose(0*target,lots=(1,0)).lots == (0,0)
        assert choose(np.ones(12)).lots == (1,0)
        # Add an instrument only after the first decision.
        first = trade(State((0,), (0.,), 210.), bonds[:1], target, vector=vector)
        added = State(first.lots+(0,), first.cost+(0.,), first.cash)
        assert trade(added,bonds,target,vector=vector).lots == (1,1)
    # Irregular collateral calls. Margin target is the excess exposure over
    # a USD 10 threshold. A USD 2 minimum transfer is inclusive.
    dates = [0,3,17,28,58]
    free, posted = 110., 0.
    path = []
    for day,exposure in zip(dates,[0.,11.999999,12.,16.,3.],strict=True):
        delta = max(0.,exposure-10.)-posted
        if abs(delta) >= 2.:
            posted += delta
            free -= delta
        assert free + posted == 110.
        path.append((day,posted))
    assert path == [(0,0.),(3,0.),(17,2.),(28,6.),(58,0.)]
    # Even total-preserving permutations and offsetting policy errors must fail.
    ref = np.ones((2,3,2,12))*target
    for mutation in ('permute','future','offset','nan'):
        candidate = ref.copy()
        if mutation == 'permute':
            candidate[:,0] = candidate[:,0,:,::-1]
        elif mutation == 'future':
            candidate[:,1:] *= 10
        elif mutation == 'offset':
            candidate[:,1,0,0] += [1,-1]
        else:
            candidate[1,1,1,1] = np.nan
        try:
            check(ref,candidate,record=False)
        except AssertionError:
            continue
        raise AssertionError(mutation)
    d = Decimal
    cs = float(d('100000')*((1+d('.04')+d('.0001'))**-5-(1+d('.04'))**-5))
    check(cs,100000*(1.0401**-5-1.04**-5))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    start = time.perf_counter()
    counterexamples()
    results = [integrated(bp) for bp in rules['bumps_bp']]
    print(json.dumps(dict(contract=hashlib.sha256(contract).hexdigest(),
                          code=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                          python=sys.version, numpy=np.__version__, scipy=scipy.__version__,
                          platform=platform.platform(), seconds=time.perf_counter()-start,
                          status='PASS', scope=rules['scope'], decisions_changed=[],
                          names=[x.name for x in assets+liabilities], results=results,
                          n=len(errors), absolute_p50_p95_max=np.percentile(errors,[50,95,100]).tolist()),
                     indent=2,allow_nan=False))
