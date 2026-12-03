"""Reviewer's own strategy (tenth check), written from INTERFACES.md 4a and
tests/example_strategy.py only: each decision sell ``sell_share`` of the free units of the
longest held cash bond(s), then invest the liquidity above floor + post-trade buffer in the
shortest eligible government bond (rating 'GOV') of the reporting currency."""
import numpy as np

from almcore.portfoliolib import plan_from_units, liquidity, post_buffer
from almcore.portfoliolib.strategy import Strategy


class SellLongBuyShortGov(Strategy):
    kind = 'sell_long_buy_short_gov'

    def decide(self, inp, trial=0, k=0):
        c, h = inp.cand, inp.held
        fx = np.asarray(inp.fx, float)
        gov = inp.settings.codes.ratings.index('GOV')
        sell = np.zeros(0 if h is None else h.n)
        cash = np.asarray(inp.cash, float).copy()
        if h is not None and h.n:
            ok = np.nonzero(~h.deriv & (h.q > 0) & (h.free > 0) & h.live)[0]
            if len(ok):
                longest = ok[h.tenor[ok] == h.tenor[ok].max()]
                sell[longest] = self.params.get('sell_share', 0.1) * h.free[longest]
                # cash received, local: the cash part less haircut, less the bid-offer
                # (cost is reporting)
                got = sell * (h.vcash * (1 - h.haircut)) - sell * h.cost / fx[h.ccy]
                np.add.at(cash, h.ccy, got)
        q_after = np.zeros(0) if h is None else np.asarray(h.q, float) - np.sign(h.q) * sell
        buy = np.zeros(c.n)
        ok = np.nonzero(c.eligible & c.live & ~c.deriv & (c.rating == gov)
                        & (c.ccy == inp.reporting) & (c.vcash > 0))[0]
        if len(ok):
            i = int(ok[np.argmin(c.tenor[ok])])
            per_unit = c.vcash[i] * fx[c.ccy[i]] + c.cost[i]
            # the buffer of the book after the plan depends on what is bought: two passes
            for _ in range(2):
                need = inp.floor + post_buffer(inp, q_after, buy)
                spare = liquidity(inp, cash) - per_unit * buy[i] - need * (1 + self.params.get('margin', 1e-3))
                buy[i] = max(buy[i] + spare / per_unit, 0.0)
        return plan_from_units(inp, buy, sell, status='rule', method=self.kind)


STRATEGIES = {SellLongBuyShortGov.kind: SellLongBuyShortGov}
