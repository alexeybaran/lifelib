"""The seven problems of the gap test (PLAN-M2 §6 D, X4) in PuLP syntax, as a user writes them.

Every problem reads the decision data through the same tables (``tables``: written once per
portfolio, counted separately), states its variables, constraints and objective with PuLP's
words plus the documented extensions of X-OPT5 (whole-dict ``lpDot``, ``by=``, named families,
``penalty=``/``band=``) and one new word, ``lpSumSquares`` (m2opt.pulp).  Measures use expected
cash flows and today's prices, never realised future values.

``# --- user code`` / ``# --- end`` markers delimit the lines counted in X4.
"""
import numpy as np

from .pulp import LpProblem, LpMaximize, LpMinimize, lpDot, lpSum, lpSumSquares, Table
from . import data


def tables(U):
    # --- user code: tables
    N = data.NAMES
    h, c = U.held, U.cand
    keys = Table('keys', columns=dict(key=np.arange(data.NK), target=U.lkr), key='key', names=N)
    years = Table('years', columns=dict(year=np.arange(data.NY), need=U.lcf,
                                        need_cum=np.cumsum(U.lcf)), key='year', names=N)
    horizon = Table('horizon', columns=dict(year=np.arange(20), need_cum=np.cumsum(U.lcf)[:20]),
                    key='year', names=N)
    cols = dict(kr=keys, cf=years, cf_cum=horizon)
    attrs = ('cls', 'rating', 'ccy', 'issuer', 'sector', 'price', 'cost', 'carry', 'yld', 'fx',
             'dv01', 'tenor')

    def table(name, d, **more):        # matrix columns in base currency
        return Table(name, columns=dict({k: d[k] for k in attrs}, kr=d['kr'] * d['fx'][:, None],
                                        cf=d['cf'] * d['fx'][:, None],
                                        cf_cum=np.cumsum(d['cf'], 1)[:, :20] * d['fx'][:, None],
                                        **more), cols=cols, names=N)
    held = table('held', h, q=h['q'], hash=U.hash_h)
    cand = table('cand', c, hash=U.hash_c)
    ccys = Table('ccys', columns=dict(ccy=np.arange(3), cash0=U.cash0, fx=data.FX), key='ccy',
                 names=N)
    total = U.total + float(U.cash0 @ data.FX)          # portfolio value in base currency
    # --- end
    return held, cand, ccys, keys, years, total, horizon


def limit_tables(U, total, issuer_cap=0.02, bbb=0.30, sub_ig=0.05):
    # --- user code: limits
    N = data.NAMES
    cls = Table('cls', columns=dict(cls=np.arange(4), hi=np.array([1.0, 0.55, 0.25, 0.12]) * total),
                key='cls', names=N)
    rat = Table('rat', columns=dict(rating=np.arange(6),
                                    hi=np.array([1, 1, 1, bbb, sub_ig, sub_ig / 2]) * total),
                key='rating', names=N)
    cur = Table('cur', columns=dict(ccy=np.arange(3), hi=np.array([1.0, 0.40, 0.15]) * total),
                key='ccy', names=N)
    iss = Table('iss', columns=dict(issuer=np.arange(400),
                                    hi=np.where(np.arange(400) < 9, 0.30, issuer_cap) * total),
                key='issuer', names=N)
    sec = Table('sec', columns=dict(sector=np.arange(8), hi=np.r_[1.0, [0.25] * 7] * total),
                key='sector', names=N)
    # --- end
    return cls, rat, cur, iss, sec


def _limits(prob, held, cand, sell, buy, L):
    # --- user code: limits rows
    cls, rat, cur, iss, sec = L
    for name, attr, T in (('class', 'cls', cls), ('rating', 'rating', rat),
                          ('currency', 'ccy', cur), ('issuer', 'issuer', iss),
                          ('sector', 'sector', sec)):
        prob += (lpDot(held.price * held.fx, held.q - sell, by=held[attr])
                 + lpDot(cand.price * cand.fx, buy, by=cand[attr]) <= T.hi), name
    # --- end


def p1_cashflow(U):
    """Cash-flow matching: the cheapest trades after which expected asset cash flows, with
    surplus carried forward, cover the liabilities' in every year up to 20."""
    held, cand, ccys, keys, years, total, horizon = tables(U)
    # --- user code: p1
    prob = LpProblem('cash-flow matching', LpMinimize)
    buy = prob.add_variable_dicts('buy', cand, lowBound=0)
    sell = prob.add_variable_dicts('sell', held, lowBound=0, upBound=held.q)
    cash0 = float(U.cash0 @ ccys.fx)
    prob += (lpDot(held.cf_cum, held.q - sell) + lpDot(cand.cf_cum, buy)
             >= horizon.need_cum - cash0), 'cover'
    prob += (lpDot((cand.price + cand.cost) * cand.fx, buy)
             - lpDot((held.price - held.cost) * held.fx, sell) <= cash0), 'budget'
    prob += (lpDot((cand.price + cand.cost) * cand.fx, buy)
             - lpDot((held.price - held.cost) * held.fx, sell)), 'net cost'
    prob.tieBreak(buy, 1e-9 * cand.hash)
    # --- end
    return prob, dict(buy=buy, sell=sell)


def p2_keyrate(U, band=0.05, turnover=0.10, issuer_cap=0.02):
    """Key-rate matching with limits (the standard decision of X16): maximise carry net of
    costs; self-financing in each currency with FX conversion; cash floor; key-rate DV01s
    within a band (soft, penalised); duration (total DV01) within 2%; limits by class, rating,
    currency, issuer, sector; turnover."""
    held, cand, ccys, keys, years, total, horizon = tables(U)
    L = limit_tables(U, total, issuer_cap=issuer_cap)
    # --- user code: p2
    prob = LpProblem('key-rate matching', LpMaximize)
    buy = prob.add_variable_dicts('buy', cand, lowBound=0)
    sell = prob.add_variable_dicts('sell', held, lowBound=0, upBound=held.q)
    cash = prob.add_variable_dicts('cash', ccys, lowBound=0)
    pairs = [(a, b) for a in range(3) for b in range(3) if a != b]
    fx = prob.add_variable_dicts('fx', pairs, lowBound=0)        # base amount converted a -> b
    for k in range(3):
        prob += (cash[k] == ccys.cash0[k]
                 - lpDot(cand.price + cand.cost, buy[cand.ccy == k])
                 + lpDot(held.price - held.cost, sell[held.ccy == k])
                 + lpSum(fx[a, b] for a, b in pairs if b == k) / data.FX[k]
                 - lpSum(fx[a, b] for a, b in pairs if a == k) / data.FX[k]), f'cash_{k}'
    prob += lpDot(ccys.fx, cash) >= 0.01 * total, 'cash floor'
    kr_post = lpDot(held.kr, held.q - sell) + lpDot(cand.kr, buy)
    prob.addConstraint(kr_post == keys.target, 'key rates', penalty=1e3, band=band * keys.target)
    dv01 = lpDot(held.dv01 * held.fx, held.q - sell) + lpDot(cand.dv01 * cand.fx, buy)
    prob += dv01 >= 0.98 * U.ldv01, 'duration lo'
    prob += dv01 <= 1.02 * U.ldv01, 'duration hi'
    _limits(prob, held, cand, sell, buy, L)
    prob += (lpDot(cand.price * cand.fx, buy) + lpDot(held.price * held.fx, sell)
             <= turnover * total), 'turnover'
    prob += (lpDot(held.carry * held.fx, held.q - sell) + lpDot(cand.carry * cand.fx, buy)
             - lpDot(cand.cost * cand.fx, buy) - lpDot(held.cost * held.fx, sell)
             - 1e-4 * lpSum(fx)), 'carry net of costs'
    prob.tieBreak(buy, -1e-9 * cand.hash)
    # --- end
    return prob, dict(buy=buy, sell=sell, cash=cash, fx=fx)


def p3_max_yield(U, turnover=0.20):
    """Maximum yield under rating and concentration limits (one budget in base currency)."""
    held, cand, ccys, keys, years, total, horizon = tables(U)
    L = limit_tables(U, total)
    # --- user code: p3
    prob = LpProblem('maximum yield', LpMaximize)
    buy = prob.add_variable_dicts('buy', cand, lowBound=0)
    sell = prob.add_variable_dicts('sell', held, lowBound=0, upBound=held.q)
    prob += (lpDot((cand.price + cand.cost) * cand.fx, buy)
             <= lpDot((held.price - held.cost) * held.fx, sell)), 'self-financing'
    _limits(prob, held, cand, sell, buy, L)
    prob += (lpDot(held.price * held.fx, held.q - sell, by=held.rating)
             + lpDot(cand.price * cand.fx, buy, by=cand.rating)).sel(['AAA', 'AA']).sum() \
        >= 0.25 * total, 'high grade floor'
    prob += (lpDot(cand.price * cand.fx, buy) + lpDot(held.price * held.fx, sell)
             <= turnover * total), 'turnover'
    prob += (lpDot(held.yld * held.price * held.fx, held.q - sell)
             + lpDot(cand.yld * cand.price * cand.fx, buy)), 'yield'
    prob.tieBreak(buy, -1e-9 * cand.hash)
    # --- end
    return prob, dict(buy=buy, sell=sell)


def p4_min_turnover(U):
    """Minimum turnover to restore limits the book now breaches (tighter issuer and BBB caps)."""
    held, cand, ccys, keys, years, total, horizon = tables(U)
    L = limit_tables(U, total, issuer_cap=0.012, bbb=0.22, sub_ig=0.03)
    # --- user code: p4
    prob = LpProblem('minimum turnover', LpMinimize)
    buy = prob.add_variable_dicts('buy', cand, lowBound=0)
    sell = prob.add_variable_dicts('sell', held, lowBound=0, upBound=held.q)
    prob += (lpDot((cand.price + cand.cost) * cand.fx, buy)
             <= lpDot((held.price - held.cost) * held.fx, sell)
             + float(U.cash0 @ ccys.fx) - 0.01 * total), 'self-financing'
    _limits(prob, held, cand, sell, buy, L)
    prob += lpDot(cand.price * cand.fx, buy) + lpDot(held.price * held.fx, sell), 'turnover'
    prob.tieBreak(buy, 1e-9 * cand.hash)
    # --- end
    return prob, dict(buy=buy, sell=sell)


def p5_tracking(U, lam=50.0, turnover=0.15):
    """Tracking a strategic allocation with a quadratic penalty: carry minus lam x the sum of
    squared deviations of class and currency weights from their targets (and of key-rate
    DV01s from the liabilities', relative); self-financing, issuer caps, turnover."""
    held, cand, ccys, keys, years, total, horizon = tables(U)
    cls, rat, cur, iss, sec = limit_tables(U, total)
    N = data.NAMES
    # --- user code: p5
    saa = Table('saa', columns=dict(cls=np.arange(4), target=np.array([.40, .35, .15, .10])),
                key='cls', names=N)
    ccy_t = Table('ccyt', columns=dict(ccy=np.arange(3), target=np.array([.65, .27, .08])),
                  key='ccy', names=N)
    prob = LpProblem('tracking', LpMaximize)
    buy = prob.add_variable_dicts('buy', cand, lowBound=0)
    sell = prob.add_variable_dicts('sell', held, lowBound=0, upBound=held.q)

    def weight(attr):
        return (lpDot(held.price * held.fx, held.q - sell, by=held[attr])
                + lpDot(cand.price * cand.fx, buy, by=cand[attr])) / total

    prob += (lpDot((cand.price + cand.cost) * cand.fx, buy)
             <= lpDot((held.price - held.cost) * held.fx, sell)), 'self-financing'
    prob += (lpDot(held.price * held.fx, held.q - sell, by=held.issuer)
             + lpDot(cand.price * cand.fx, buy, by=cand.issuer) <= iss.hi), 'issuer'
    prob += (lpDot(cand.price * cand.fx, buy) + lpDot(held.price * held.fx, sell)
             <= turnover * total), 'turnover'
    kr_rel = (lpDot(held.kr, held.q - sell) + lpDot(cand.kr, buy)) / keys.target - 1.0
    carry = (lpDot(held.carry * held.fx, held.q - sell) + lpDot(cand.carry * cand.fx, buy)) / total
    prob += (carry - lam * lpSumSquares(weight('cls') - saa.target)
             - lam * lpSumSquares(weight('ccy') - ccy_t.target)
             - lam * lpSumSquares(kr_rel, weights=0.1)), 'carry less tracking'
    prob.tieBreak(buy, -1e-9 * cand.hash)
    # --- end
    return prob, dict(buy=buy, sell=sell)


def p6_lots(U, K=25, lot=1000.0, min_lots=1, max_lots=40):
    """Lot sizes and cardinality: buy candidates only in whole lots of ``lot`` units, at most
    ``K`` names, at least ``min_lots`` lots of each name bought; funded by pro-rata sales of
    the held book is not assumed -- sales are free (continuous); maximise carry net of costs
    within a duration band, cash floor and the limits."""
    held, cand, ccys, keys, years, total, horizon = tables(U)
    L = limit_tables(U, total)
    # --- user code: p6
    prob = LpProblem('lots and names', LpMaximize)
    lots = prob.add_variable_dicts('lots', cand, lowBound=0, upBound=max_lots, cat='Integer')
    pick = prob.add_variable_dicts('pick', cand, cat='Binary')
    sell = prob.add_variable_dicts('sell', held, lowBound=0, upBound=held.q)
    buy = lot * lots
    prob += lots <= max_lots * pick, 'only picked'
    prob += lots >= min_lots * pick, 'minimum ticket'
    prob += lpSum(pick) <= K, 'names'
    prob += (lpDot((cand.price + cand.cost) * cand.fx, buy)
             <= lpDot((held.price - held.cost) * held.fx, sell)
             + float(U.cash0 @ ccys.fx) - 0.01 * total), 'cash floor'
    dv01 = lpDot(held.dv01 * held.fx, held.q - sell) + lpDot(cand.dv01 * cand.fx, buy)
    prob += dv01 >= 0.97 * U.ldv01, 'duration lo'
    prob += dv01 <= 1.03 * U.ldv01, 'duration hi'
    _limits(prob, held, cand, sell, buy, L)
    prob += (lpDot((held.carry - held.cost) * held.fx, held.q - sell)
             + lpDot((cand.carry - cand.cost) * cand.fx, buy)), 'carry net of costs'
    # --- end
    return prob, dict(lots=lots, pick=pick, sell=sell)


def p7_two_period(U, haircut=0.02, floor=0.01):
    """Two periods: trades now (buy0, sell0) and in a year (buy1, sell1) at expected prices,
    so that next year's expected liability outflow is met from expected receipts and sales.
    Maximise two years' expected carry net of costs plus the expected value at the end of
    year 2 (rolled-down prices); each year's limits; sales next year only of what is held
    after this year's trades."""
    held, cand, ccys, keys, years, total, horizon = tables(U)
    L = limit_tables(U, total)
    # --- user code: p7
    roll = lambda T: T.price * (1 + T.yld) * T.fx - T.cf[:, 0]  # noqa: E731  expected price, y1
    prob = LpProblem('two periods', LpMaximize)
    buy0 = prob.add_variable_dicts('buy0', cand, lowBound=0)
    sell0 = prob.add_variable_dicts('sell0', held, lowBound=0, upBound=held.q)
    buy1 = prob.add_variable_dicts('buy1', cand, lowBound=0,
                                   upBound=np.where(cand.tenor > 1, np.inf, 0.0))  # not matured
    sellh1 = prob.add_variable_dicts('sell1_held', held, lowBound=0,
                                     upBound=np.where(held.tenor > 1, np.inf, 0.0))
    sellc1 = prob.add_variable_dicts('sell1_cand', cand, lowBound=0,
                                     upBound=np.where(cand.tenor > 1, np.inf, 0.0))
    cash0 = float(U.cash0 @ ccys.fx)
    spend0 = lpDot((cand.price + cand.cost) * cand.fx, buy0) \
        - lpDot((held.price - held.cost) * held.fx, sell0)
    prob += spend0 <= cash0 - floor * total, 'cash now'
    prob += sellh1 <= held.q - sell0, 'held after trades'
    prob += sellc1 <= buy0, 'bought after trades'
    receipts1 = lpDot(held.cf[:, 0], held.q - sell0) + lpDot(cand.cf[:, 0], buy0)
    sales1 = (1 - haircut) * (lpDot(roll(held), sellh1) + lpDot(roll(cand), sellc1))
    cash1 = cash0 - spend0 + receipts1 + sales1 - lpDot(roll(cand) * 1.001, buy1)
    prob += cash1 >= years.need[0] + floor * total, 'cash next year'
    _limits(prob, held, cand, sell0, buy0, L)
    prob += (lpDot(held.carry * held.fx, 2 * (held.q - sell0) - sellh1)
             + lpDot(cand.carry * cand.fx, 2 * buy0 - sellc1 + buy1)
             + cash1 - lpDot(cand.cost * cand.fx, buy0) - lpDot(held.cost * held.fx, sell0)), \
        'two-year carry and cash'
    prob.tieBreak(buy0, -1e-9 * cand.hash)
    # --- end
    return prob, dict(buy0=buy0, sell0=sell0, buy1=buy1, sellh1=sellh1, sellc1=sellc1)


def p5i_tracking_lots(U, K=25, lot=1000.0, max_lots=40, lam=50.0):
    """P5 with P6's lots and cardinality: a mixed-integer quadratic problem (the case HiGHS
    cannot take)."""
    held, cand, ccys, keys, years, total, horizon = tables(U)
    N = data.NAMES
    # --- user code: p5i
    saa = Table('saa', columns=dict(cls=np.arange(4), target=np.array([.40, .35, .15, .10])),
                key='cls', names=N)
    prob = LpProblem('tracking with lots', LpMaximize)
    lots = prob.add_variable_dicts('lots', cand, lowBound=0, upBound=max_lots, cat='Integer')
    pick = prob.add_variable_dicts('pick', cand, cat='Binary')
    sell = prob.add_variable_dicts('sell', held, lowBound=0, upBound=held.q)
    buy = lot * lots
    prob += lots <= max_lots * pick, 'only picked'
    prob += lpSum(pick) <= K, 'names'
    prob += (lpDot((cand.price + cand.cost) * cand.fx, buy)
             <= lpDot((held.price - held.cost) * held.fx, sell)), 'self-financing'
    prob += (lpDot(cand.price * cand.fx, buy) + lpDot(held.price * held.fx, sell)
             <= 0.15 * total), 'turnover'
    w = (lpDot(held.price * held.fx, held.q - sell, by=held.cls)
         + lpDot(cand.price * cand.fx, buy, by=cand.cls)) / total
    carry = (lpDot(held.carry * held.fx, held.q - sell) + lpDot(cand.carry * cand.fx, buy)) / total
    prob += carry - lam * lpSumSquares(w - saa.target), 'carry less tracking'
    # --- end
    return prob, dict(lots=lots, pick=pick, sell=sell)


PROBLEMS = dict(p1=p1_cashflow, p2=p2_keyrate, p3=p3_max_yield, p4=p4_min_turnover,
                p5=p5_tracking, p6=p6_lots, p7=p7_two_period, p5i=p5i_tracking_lots)
