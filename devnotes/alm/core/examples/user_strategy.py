"""A strategy written by a user, plugged into the core through the strategy interface
(INTERFACES.md section 4a) without touching the core -- and run on a small model (T = 36, the
core's toy book, one path) in well under a minute.

    python examples/user_strategy.py

``LadderStrategy``: keep floor + buffer, invest the rest in the eligible bonds of the reporting
currency, equally by value over three tenor buckets (up to 5 years, 5-10, over 10), and on a
shortfall sell the shortest held bonds first.  It reads only ``DecisionInputs`` and returns a
plan built by ``plan_from_units``; the core values every trade, checks the plan, charges its
costs, settles margin, funds and merges.  The script prints the run against the core's rule:
the identities, the trades, the end value.  (For export / compile a strategy must live in an
importable module -- a class defined in ``__main__`` is refused there; this script uses the
live model.)"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402

from almcore.portfoliolib import RunSpec, StrategySpec, plan_from_units, liquidity, post_buffer  # noqa: E402
from almcore.portfoliolib.strategy import Strategy  # noqa: E402

BUCKETS = (0, 60, 120, 10**6)                     # tenor edges, months


class LadderStrategy(Strategy):
    kind = 'ladder'

    def decide(self, inp, trial=0, k=0):
        c, h = inp.cand, inp.held
        fx = np.asarray(inp.fx, float)
        q = np.zeros(0) if h is None else np.asarray(h.q, float)
        need = inp.floor + post_buffer(inp, q, np.zeros(c.n))     # floor + buffer of the book held
        spare = liquidity(inp, inp.cash) - need * (1 + self.params.get('margin', 1e-3))
        buy, sell = np.zeros(c.n), np.zeros(0 if h is None else h.n)
        if spare > 0:
            ok = c.eligible & c.live & ~c.deriv & (c.ccy == inp.reporting) & (c.vcash > 0)
            per_unit = c.vcash * fx[c.ccy] + c.cost_cash        # reporting cash one unit takes
            for lo, hi in zip(BUCKETS[:-1], BUCKETS[1:]):
                rows = np.nonzero(ok & (c.tenor > lo) & (c.tenor <= hi))[0]
                if len(rows):
                    buy[rows] += spare / 3.0 / len(rows) / per_unit[rows]
        elif h is not None and h.n:                     # shortfall: the shortest bonds first
            short = -spare
            for i in np.argsort(h.tenor, kind='stable'):
                if short <= 0:
                    break
                if h.deriv[i] or h.q[i] <= 0 or h.free[i] <= 0:
                    continue
                cash_unit = (h.vcash[i] * (1 - h.haircut[i]) - h.cost_cash[i] / fx[h.ccy[i]]) * fx[h.ccy[i]]
                if cash_unit <= 0:
                    continue
                u = min(h.free[i], short / cash_unit)
                sell[i] = u
                short -= u * cash_unit
        return plan_from_units(inp, buy, sell, status='rule', method='ladder')


def main():
    from model import build, universe as U
    t0 = time.perf_counter()
    T = 36
    specs = {0: RunSpec(horizon=T, label="the core's rule"),
             1: RunSpec(horizon=T, strategy=StrategySpec('ladder', (('margin', 1e-3),)),
                        label='a user strategy: LadderStrategy')}
    m = build.build_model(model_name='USERSTRAT', horizon=T, specs=specs,
                          templates=U.template_books(T, every=6), closes=range(-1, T, 6),
                          strategies={'ladder': LadderStrategy})
    P = m.Path[0]
    for r in (0, 1):
        R = P.Run[r]
        rows = [R.month_row(t) for t in range(R.v0(), R.last() + 1)]
        bal = max(abs(x['value']) for x in rows)
        idc = max(max(abs(v) for v in x['id_cash']) for x in rows)
        dec = [t for t in range(R.v0(), R.last() + 1) if R.is_decision(t)]
        bought = sum(len(R.plan(t).buy_rows) for t in dec)
        sold = sum(len(R.plan(t).sell_units) for t in dec)
        print(f'run {r} ({R.run_spec().label}): {len(dec)} decisions, {bought} purchases, '
              f'{sold} sales; value at month {R.last()} {rows[-1]["value"]:,.2f}; '
              f'identity (cash) {idc / bal:.1e} of the balance')
    print(f'{time.perf_counter() - t0:.1f} s')
    m.close()


if __name__ == '__main__':
    main()
