"""Synthetic liabilities per currency: expected net outflows by month (positive = paid),
a slowly decaying block plus a level block standing in for renewals, so the book is
sustained over a 50-year run.  Valued, shocked and laddered by the same kernel as assets
(a liability is a fixed leg whose value is an obligation)."""
import numpy as np

from . import ue


def make(path, total_value=10000.0, shares=(0.7, 0.3), horizon=1080):
    C = path.ncur
    shares = np.asarray(shares[:C], float)
    shares = shares / shares.sum()
    m = np.arange(horizon)
    prof = 0.55 * np.exp(-m / 180.0) + 0.45 * np.clip(1.0 - m / horizon, 0, 1)
    flows = np.zeros((C, horizon))
    df = path.df(0)
    for c in range(C):
        k = np.minimum(m + 1, df.shape[1] - 1)
        pv = float((prof * df[c, k]).sum())
        flows[c] = prof * shares[c] * total_value / pv / path.fx[0, c]
    return Liab(path, flows)


class Liab:
    def __init__(self, path, flows):
        self.path = path
        self.flows = flows                         # [C, months] local
        C, n = flows.shape
        legs = dict(ccy=np.arange(C), float=np.zeros(C, bool), deriv=np.zeros(C, bool),
                    spread=np.zeros(C), issue=np.zeros(C, np.int64),
                    mat=np.full(C, n, np.int64), cpn=np.zeros(C), freq=np.zeros(C, np.int64))
        units = dict(row=np.arange(C), leg=np.arange(C), ratio=np.ones(C),
                     u_ccy=np.arange(C), issuer=-np.ones(C, np.int64), rating=-np.ones(C, np.int64),
                     sector=-np.ones(C, np.int64), netting=-np.ones(C, np.int64),
                     notional=np.zeros(C), cost_v=np.zeros(C), cost_n=np.zeros(C),
                     lot=np.ones(C), min=np.zeros(C), tenor=np.full(C, n), created=np.zeros(C),
                     kind=np.zeros(C, np.int64))
        b = ue.assemble(legs, units)
        # replace the bond flows by the outflow profile (one leg per currency)
        leg = np.repeat(np.arange(C), n)
        mm = np.tile(np.arange(n), C)
        amt = flows.ravel()
        self.book = ue.Book(**{**{k: getattr(b, k) for k in b.__dataclass_fields__
                                   if k not in ('f_leg', 'f_m', 'f_amt', '_month_index')},
                               'f_leg': leg, 'f_m': mm, 'f_amt': amt})

    def payment(self, t):
        return self.flows[:, t] if t < self.flows.shape[1] else np.zeros(self.flows.shape[0])

    def target(self, a, edges):
        from almopt.state import LiabTarget
        e = ue.evaluate(self.book, self.path, a, edges)
        return LiabTarget(value_ccy=e.vccy.sum(0), kr=e.kr.sum(0), lad=e.lad.sum(0))
