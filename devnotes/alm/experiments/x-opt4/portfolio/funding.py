"""Funding rule between decisions (copied from x-opt/optlib/rules.py: a predefined rule,
never an optimisation): convert other currencies' surplus, then sell long bonds of the short
currency, shortest remaining maturity first, at value with proportional costs."""
import numpy as np

from almopt.tradeplan import TradePlan


def _convert(o, c, amt, cash, fx, md, fxconv):
    if amt <= 0:
        return
    cash[o] -= amt
    cash[c] += amt * fx[o] / fx[c] * (1 - md.fx_cost)
    fxconv.append((o, c, amt))



def fund_sales(q, books, valuef, cash_pre, fx, fx_cost, as_of, cost_scale=1.0):
    """Funding rule between decisions (a predefined rule, never an optimisation): for each
    currency short of cash, first convert other currencies' surplus, then sell long bond
    holdings (kind 0) of that currency, shortest remaining maturity first, at value as of
    ``as_of`` with the unit's proportional cost.  Returns a TradePlan (method 'fund')."""
    C = len(cash_pre)
    cash = np.asarray(cash_pre, float).copy()
    conv = []
    for c in range(C):
        for o in range(C):
            if cash[c] >= 0 or o == c or cash[o] <= 0:
                continue
            amt = min(cash[o], -cash[c] * fx[c] / fx[o] / (1 - fx_cost))
            _convert(o, c, amt, cash, fx, type('M', (), {'fx_cost': fx_cost}), conv)
    lines = []
    cost = np.zeros(C)
    for c in range(C):
        if cash[c] >= 0:
            continue
        cand = []
        for d in sorted(q):
            b = books[d]
            v, vc, vd = valuef(d)
            ok = (b.u_kind == 0) & (b.u_ccy == c) & (q[d] > 0) & (b.u_last >= as_of)
            for i in np.nonzero(ok)[0]:
                cand.append((int(b.u_last[i]), d, int(i), float(vc[i]), float(v[i]),
                             float(b.u_cost_v[i])))
        cand.sort()
        for last, d, i, vc, v, cv in cand:
            if cash[c] >= 0:
                break
            per = vc * (1 - cv)
            u = min(q[d][i], -cash[c] / max(per, 1e-12))
            cash[c] += u * per
            cost[c] += u * vc * cv
            lines.append((d, i, u, v, vc, c))
    ff = np.array([x[0] for x in conv], np.int64)
    ft = np.array([x[1] for x in conv], np.int64)
    fa = np.array([x[2] for x in conv])
    z = np.zeros(0); zi = np.zeros(0, np.int64)
    L = np.array(lines, dtype=float).reshape(-1, 6)
    return TradePlan(as_of=int(as_of), status='fund', method='fund', ncur=C,
                     buy_rows=zi, buy_units=z, buy_price=z, buy_cash=z, buy_ccy=zi,
                     sell_cohort=L[:, 0].astype(np.int64), sell_row=L[:, 1].astype(np.int64),
                     sell_units=L[:, 2], sell_dq=-L[:, 2], sell_price=L[:, 3], sell_cash=L[:, 4],
                     sell_ccy=L[:, 5].astype(np.int64), fx_from=ff, fx_to=ft, fx_amount=fa,
                     fx_rate=(fx[ff] / fx[ft]) if len(conv) else z, fx_cost_rate=fx_cost,
                     cost=cost, cash_delta=cash - np.asarray(cash_pre, float))
