"""The eight cookbook mandates against small hand-checked or brute-force cases: each is
written a second time as a dense LP by hand (scipy linprog) or has a closed-form answer."""
import os
import sys

import numpy as np
import pytest
from scipy.optimize import linprog

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cookbook import data, keyrate, cashflow, funding, saa, credit, multiccy, overlay, disposal  # noqa


class Dense:
    """A dense LP written by hand: named blocks of columns, rows added one by one."""

    def __init__(self, **blocks):
        self.off, n = {}, 0
        for k, (size, lb, ub) in blocks.items():
            self.off[k] = (n, size, lb, ub)
            n += size
        self.n, self.rows, self.lo, self.hi, self.c = n, [], [], [], np.zeros(n)

    def vec(self, **coef):
        v = np.zeros(self.n)
        for k, a in coef.items():
            s, size, _, _ = self.off[k]
            v[s:s + size] += np.broadcast_to(a, (size,))
        return v

    def row(self, lo=-np.inf, hi=np.inf, **coef):
        self.rows.append(self.vec(**coef))
        self.lo.append(lo)
        self.hi.append(hi)

    def solve(self, sense=1.0):
        A = np.array(self.rows)
        lo, hi = np.array(self.lo), np.array(self.hi)
        eq = lo == hi
        ub_rows = [(A[i], hi[i]) for i in range(len(lo)) if not eq[i] and np.isfinite(hi[i])]
        ub_rows += [(-A[i], -lo[i]) for i in range(len(lo)) if not eq[i] and np.isfinite(lo[i])]
        bounds = []
        for k, (s, size, lb, ub) in self.off.items():
            lbv = np.broadcast_to(np.asarray(lb, float), (size,))
            ubv = np.broadcast_to(np.asarray(ub, float), (size,))
            bounds += [(None if np.isneginf(a) else a, None if np.isposinf(b) else b)
                       for a, b in zip(lbv, ubv)]
        r = linprog(sense * self.c, A_ub=np.array([u[0] for u in ub_rows]) if ub_rows else None,
                    b_ub=[u[1] for u in ub_rows] if ub_rows else None,
                    A_eq=A[eq] if eq.any() else None, b_eq=hi[eq] if eq.any() else None,
                    bounds=bounds, method='highs')
        assert r.status == 0, r.message
        return sense * r.fun


def solved(prob):
    """Solve a cookbook problem (PuLP's prob.solve()) and return its Solution."""
    prob.solve()
    return prob.solution


def close(a, b, tol=1e-7):
    return abs(a - b) <= tol * max(1.0, abs(b))


B = data.bonds()
Q = data.book(B)
L = data.liabilities(B, Q)


def test_keyrate():
    s = solved(keyrate.mandate(B, Q, L))
    n = B.n
    d = Dense(buy=(n, 0, np.inf), sell=(n, 0, Q), cash=(2, 0, np.inf), under=(5, 0, 0.1 * L.kr),
              over=(5, 0, 0.1 * L.kr))
    for c in range(2):
        m = (B.ccy == c).astype(float)
        d.row(50.0, 50.0, cash=np.eye(2)[c], buy=(B.price + B.cost) * m, sell=-(B.price - B.cost) * m)
    for j in range(5):
        d.row(L.kr[j] - Q @ B.kr[:, j], L.kr[j] - Q @ B.kr[:, j], buy=B.kr[:, j],
              sell=-B.kr[:, j], under=np.eye(5)[j], over=-np.eye(5)[j])
    total = Q @ B.price + 100
    for i in np.unique(B.issuer):
        m = (B.issuer == i) * B.price
        d.row(hi=0.25 * total - Q @ m, buy=m, sell=-m)
    d.row(hi=0.5 * total, buy=B.price, sell=B.price)
    d.c = d.vec(buy=B.carry, sell=-B.carry, under=-1.0, over=-1.0)
    assert s.ok and close(s.objective, d.solve(-1.0) + Q @ B.carry)


def test_cashflow():
    s = solved(cashflow.mandate(B, L))
    d = Dense(buy=(B.n, 0, np.inf), cash=(5, 0, np.inf))
    d.row(hi=2500.0, buy=B.price)
    for t in range(5):
        lag = np.zeros(5)
        if t:
            lag[t - 1] = 1.02
        d.row(L.outflows[t], L.outflows[t], buy=B.cf[:, t], cash=lag - np.eye(5)[t])
    d.c = d.vec(cash=np.eye(5)[4], buy=0.1 * B.carry)
    assert s.ok and close(s.objective, d.solve(-1.0))


def test_funding_equals_greedy():
    need = 300.0
    s = solved(funding.mandate(B, Q, need=need))
    rate = B.cost / B.price
    net = B.price * (1 - rate)
    slope = B.cost                        # = rate x price
    segs = []                             # (cost per unit of net cash, units available, cost/unit)
    for i in range(B.n):
        a = min(Q[i], 1.0)
        if a > 0:
            segs.append((slope[i] / net[i], a, i, slope[i]))
        if Q[i] > 1.0:
            segs.append((3 * slope[i] / net[i], Q[i] - 1.0, i, 3 * slope[i]))
    left, cost = need, 0.0
    for r, a, i, c in sorted(segs):
        u = min(a, left / net[i])
        cost += u * c
        left -= u * net[i]
        if left <= 1e-12:
            break
    assert s.ok and close(s.objective, cost)


def test_saa_minimum_turnover():
    target = np.array([0.3, 0.4, 0.3])
    s = solved(saa.mandate(B, Q, 200.0, target, lam=0.2))
    V = Q @ B.price + 200.0
    v0 = np.array([(Q * B.price)[B.sector == c].sum() for c in range(3)])
    buys = np.maximum(0, target * V - v0).sum()
    sells = np.maximum(0, v0 - target * V).sum()
    assert s.ok and abs(s.parts['tracking']) < 1e-7
    assert close(s.objective, 0.2 * (buys + sells))


def test_credit():
    b = data.bonds(20)
    s = solved(credit.mandate(b))
    v = b.price
    d = Dense(x=(b.n, 0, np.inf))
    d.row(1000, 1000, x=v)
    d.row(hi=200, x=v * (b.rating == 3))
    ng = b.sector != 0
    for i in np.unique(b.issuer[ng]):
        d.row(hi=150, x=v * ((b.issuer == i) & ng))
    for sct in (1, 2):
        for r in range(4):
            mk = (b.sector == sct) & (b.rating == r)
            if mk.any():
                d.row(hi=100, x=v * mk)
    for i in np.nonzero(b.rating == 3)[0]:
        d.row(hi=50, x=v * (np.arange(b.n) == i))
    d.row(hi=0.0, x=v * (credit.SCORE[b.rating] - 2.5))
    d.c = d.vec(x=b.carry)
    assert s.ok and close(s.objective, d.solve(-1.0))


def test_multiccy():
    s = solved(multiccy.mandate(B, Q))
    eur = B.ccy == 1
    k = int(eur.sum())
    fx = 1.1
    d = Dense(buy=(B.n, 0, np.inf), hedge=(k, 0, np.inf), conv=(1, 0, np.inf))
    d.row(hi=600.0, buy=B.price * ~eur, conv=1.0)
    d.row(hi=0.0, buy=B.price * eur, conv=-(1 - 0.0005) / fx)
    for j, i in enumerate(np.nonzero(eur)[0]):
        d.row(0.0, 0.0, hedge=np.eye(k)[j], buy=-B.price * (np.arange(B.n) == i))
    held = Q[eur] @ B.price[eur]
    hh = 0.95 * held
    d.row(lo=0.9 * held - hh, hedge=1.0, buy=-0.9 * B.price * eur)
    d.row(hi=1.0 * held - hh, hedge=1.0, buy=-1.0 * B.price * eur)
    d.c = d.vec(buy=B.carry * np.where(eur, fx, 1.0), hedge=-0.004 * fx, conv=-0.0005)
    assert s.ok and close(s.objective, d.solve(-1.0))


def test_overlay_minimax_margin():
    asset, liab = Q @ B.kr, L.kr * 1.3
    s = solved(overlay.mandate(asset, liab))
    dv01 = np.diag([0.019, 0.046, 0.086, 0.15, 0.20])
    shift = np.array([[100] * 5, [-100] * 5, [-50, -25, 0, 25, 50], [50, 25, 0, -25, -50]])
    loss = -(shift @ dv01)
    d = Dense(n=(5, -np.inf, np.inf), g=(5, 0, np.inf), a=(5, 0, np.inf))
    gap0 = asset - liab
    for j in range(5):                             # g >= |gap0 + dv01 n|, a >= |n|
        d.row(lo=gap0[j], g=np.eye(5)[j], n=dv01[j])
        d.row(lo=-gap0[j], g=np.eye(5)[j], n=-dv01[j])
        d.row(lo=0.0, a=np.eye(5)[j], n=-np.eye(5)[j])
        d.row(lo=0.0, a=np.eye(5)[j], n=np.eye(5)[j])
    for r in range(4):
        d.row(hi=1.2, n=loss[r])
    d.c = d.vec(g=1.0, a=0.0005)
    assert s.ok and close(s.objective, d.solve())
    worst = max(loss @ s['notional'])
    assert worst <= 1.2 + 1e-9


def test_disposal_tiers():
    elig = (B.rating <= 2).astype(float)
    s = solved(disposal.mandate(B, Q, elig))
    assert s.ok and s.tiers[0]['penalty'] < 1e-9 and s.tiers[1]['penalty'] < 1e-9
    v = B.price
    loss = B.cost + 0.01 * B.price * B.rating
    d = Dense(sell=(B.n, 0, Q * elig))
    d.row(lo=200.0, sell=v)
    d.row(lo=-(B.dur - 6) @ (Q * v), sell=-(B.dur - 6) * v)
    d.row(hi=-(B.dur - 9) @ (Q * v), sell=-(B.dur - 9) * v)
    d.c = d.vec(sell=loss)
    assert close(s.objective - s.parts.get('soft penalties', 0.0), d.solve(), 1e-6)
    # a need beyond what is eligible: tier 1 says by how much, and binds
    big = solved(disposal.mandate(B, Q, elig, need=1e4))
    short = 1e4 - (Q * elig) @ v
    assert close(big.tiers[0]['penalty'], short, 1e-6) and big.tiers[0]['binds']
