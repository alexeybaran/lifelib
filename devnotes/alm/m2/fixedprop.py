"""X6 (task; PLAN-M2's X10): fixed-proportion rebalancing as a user writes it.

A strategy decides units; ``portfoliolib.decision.plan_from_units`` turns units into a checked
TradePlan (prices, settlement cash, bid-offer, the floor contract).  The decision below is
the whole of what a user writes (``FixedProportions.decide``, 28 lines): at each decision the
cash instruments are brought to fixed shares by group (rating, the unit tables' code) of the
investable value (cash instruments held + liquidity above floor and the held book's buffer):

  * a group above its share sells the excess pro rata over its held rows (free units only);
  * a group below buys the shortfall pro rata in value over the group's eligible cash
    candidates (proceeds reinvested to target weights in each group's current candidates,
    PLAN-M2 C1's definition);
  * derivatives held are left as they are; no limits beyond eligibility (worker B's X10 adds
    purchases at maturity and limits).

Shares: ``params['fp_weights']`` {rating code: share}, or the shares of the book held at
the first decision.  Funding between decisions is the run's own (inherited).
"""
import numpy as np

from almcore.portfoliolib import strategy as pfs
from almcore.portfoliolib.decision import liquidity, plan_from_units, post_buffer


class FixedProportions(pfs.RuleStrategy):
    kind = 'fixed_proportions'

    def __init__(self, params=None):
        super().__init__(params)
        self.w = None

    def decide(self, inp, trial=0, k=0):
        h, c = inp.held, inp.cand
        G = 9                                           # 8 rating codes + unrated (code -1)
        gh, gc = np.where(h.rating < 0, 8, h.rating), np.where(c.rating < 0, 8, c.rating)
        hc = ~h.deriv & h.live                          # held cash instruments
        vh = np.where(hc, h.q * h.v, 0.0)
        cur = np.bincount(gh, vh, minlength=G)
        if self.w is None:
            w = self.params.get('fp_weights')
            self.w = (np.bincount(list(w), list(w.values()), minlength=G) if w
                      else cur / cur.sum())
        liq = liquidity(inp, inp.cash)
        spare = max(0.0, liq - inp.floor - post_buffer(inp, h.q, np.zeros(c.n)))
        target = self.w * (cur.sum() + spare)
        sell_frac = np.where(cur > target, (cur - target) / np.where(cur > 0, cur, 1.0), 0.0)
        sell = np.minimum(np.where(hc, sell_frac[gh] * np.abs(h.q), 0.0), h.free)
        ok = c.eligible & ~c.deriv & (c.v > 0)
        n = np.bincount(gc[ok], minlength=G)
        need = np.maximum(target - cur, 0.0) / np.where(n > 0, n, 1)
        buy = np.where(ok, need[gc] / np.where(ok, c.v, 1.0), 0.0)
        for _ in range(5):          # purchases add buffer and bid-offer: scale them to the floor
            pl = plan_from_units(inp, buy=buy, sell=sell, status='rule', method='fixed',
                                 diagnostics=dict(target=target, held=cur))
            g, bv = pl.diagnostics['floor_gap'], float(buy @ c.v)
            if g <= 1e-12 * max(1.0, liq) or bv <= 0.0:
                return pl
            buy = buy * max(0.0, 1.0 - 1.001 * g / bv)
        return pl
