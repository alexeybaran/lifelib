"""Strategies written outside the core (INTERFACES.md "Write your own strategy"), registered with
``build_model(strategies=STRATEGIES)`` / ``export(..., strategies=)``:

* ``EqualWeight`` (eighth check): hold the cash floor plus the margin buffer, invest the rest
  equally over the eligible bonds of the pool in the reporting currency, and on a shortfall
  sell the free cash instruments pro rata;
* ``Barbell`` and ``BarbellSwap`` (ninth check, after the reviewer's): the spare liquidity in
  the shortest and the longest bond; plus par swaps closing part of each key-rate gap -- a
  strategy that buys derivatives (their bid-offer posted through the margin, not charged as a
  fee)."""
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


def _spare(inp, margin):
    """Liquidity above floor + the held book's buffer (reporting)."""
    q = np.zeros(0) if inp.held is None else np.asarray(inp.held.q, float)
    need = inp.floor + post_buffer(inp, q, np.zeros(inp.cand.n))
    return liquidity(inp, inp.cash) - need * (1 + margin)


class Barbell(Strategy):
    """Invest the spare liquidity half in the shortest, half in the longest eligible bond of
    the reporting currency; sell nothing."""
    kind = 'barbell'

    def buys(self, inp):
        c = inp.cand
        buy = np.zeros(c.n)
        spare = _spare(inp, self.params.get('margin', 1e-3))
        ok = np.nonzero(c.eligible & c.live & ~c.deriv & (c.ccy == inp.reporting)
                        & (c.vcash > 0))[0]
        if spare > 0 and len(ok):
            per_unit = c.vcash * np.asarray(inp.fx)[c.ccy] + c.cost
            for i in {int(ok[np.argmin(c.tenor[ok])]), int(ok[np.argmax(c.tenor[ok])])}:
                buy[i] += 0.5 * spare / per_unit[i]
        return buy

    def decide(self, inp, trial=0, k=0):
        return plan_from_units(inp, self.buys(inp), None, status='rule', method=self.kind)


class BarbellSwap(Barbell):
    """The barbell, then par swaps of the reporting currency closing ``hedge_share`` of each
    key-rate gap (liabilities' key rates less the assets' after the purchases; key-rate
    columns c x J + j, per bp)."""
    kind = 'barbell_swap'

    def decide(self, inp, trial=0, k=0):
        c, h = inp.cand, inp.held
        buy = self.buys(inp)
        J = len(inp.keys)
        kr = (np.zeros(len(inp.liab_kr)) if h is None else np.asarray(h.q) @ h.kr) \
            + buy @ c.kr
        sw = np.nonzero(c.deriv & (c.kind == 1) & c.eligible & (c.ccy == inp.reporting))[0]
        for j in range(J):
            col = inp.reporting * J + j
            gap = self.params.get('hedge_share', 0.5) * (inp.liab_kr[col] - kr[col])
            cand = sw[np.sign(c.kr[sw, col]) == np.sign(gap)] if gap else sw[:0]
            if len(cand):
                i = int(cand[np.argmin(np.abs(c.tenor[cand] - 12 * [2, 5, 10, 20, 30][j]))])
                buy[i] += gap / c.kr[i, col]
                kr = kr + (gap / c.kr[i, col]) * c.kr[i]
        return plan_from_units(inp, buy, None, status='rule', method=self.kind)


STRATEGIES = {'equal_weight': EqualWeight, 'barbell': Barbell, 'barbell_swap': BarbellSwap}
