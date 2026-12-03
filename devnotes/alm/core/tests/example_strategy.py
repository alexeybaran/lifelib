"""A strategy written outside the core (eighth check; INTERFACES.md "Write your own strategy"):
hold the cash floor plus the margin buffer, invest the rest equally over the eligible bonds of
the pool in the reporting currency, and on a shortfall sell the free cash instruments pro
rata.  Registered with ``build_model(strategies=STRATEGIES)`` / ``export(..., strategies=)``."""
import numpy as np

from almcore.portfoliolib import plan_from_units, liquidity, post_buffer
from almcore.portfoliolib.strategy import Strategy


class EqualWeight(Strategy):
    kind = 'equal_weight'

    def decide(self, inp, trial=0, k=0):
        c, h = inp.cand, inp.held
        q = np.zeros(0) if h is None else np.asarray(h.q, float)
        fx = np.asarray(inp.fx, float)
        need = inp.floor + post_buffer(inp, q, np.zeros(c.n))         # floor + buffer, held book
        spare = liquidity(inp, inp.cash) - need * (1 + self.params.get('margin', 1e-3))
        buy, sell = np.zeros(c.n), np.zeros(0 if h is None else h.n)
        if spare > 0:                                   # invest the rest equally
            ok = c.eligible & c.live & ~c.deriv & (c.ccy == inp.reporting) & (c.vcash > 0)
            n = int(ok.sum())
            if n:
                per_unit = c.vcash[ok] * fx[c.ccy[ok]] + c.cost[ok]  # cash a unit takes
                buy[ok] = spare / n / per_unit
        elif h is not None and h.n:                     # sell pro rata on a shortfall
            ok = ~h.deriv & (h.q > 0) & (h.free > 0)
            raise_ = h.free[ok] * (h.vcash[ok] * fx[h.ccy[ok]] * (1 - h.haircut[ok]) - h.cost[ok])
            if raise_.sum() > 0:
                sell[ok] = min(1.0, -spare / raise_.sum()) * h.free[ok]
        return plan_from_units(inp, buy, sell, status='rule', method='equal_weight')


STRATEGIES = {'equal_weight': EqualWeight}
