"""The standard X-OPT mandate (xmandate: grouped sells, ladder by currency, default limits,
FX exposure, turnover, notional, cost and carry objective, tie-breaks on buys, sells and FX)
written as a PuLP user writes it: element by element, ``lpSum`` over generators, one
``prob +=`` per row.  The same source runs on real PuLP 4 and almopt.pulp (``prob.add_variable_dicts``) and on real
PuLP 3 (``LpVariable.dicts``) -- the module ``pl`` is the switch.

``build(pl, D, p)`` takes the decision data of ``xmandate.decision_data`` (plain arrays from
``D.<index>.columns``) and the mandate's ``Params``; it returns (prob, buy, sell, fx).  The
objective includes the tie-breaks (almopt reports them apart); ``objective_check`` adds them
to almopt's objective for comparison."""
import numpy as np

INF = float('inf')


def _hash01(codes):
    from almopt.xmandate import _hash01 as h
    return h(codes)


def build(pl, D, p):
    assert p.sell_granularity == 'group' and p.ladder_by_ccy and p.tiebreak == 'perturb'
    c, h, f = D.cand.columns, D.held.columns, D.fxp.columns
    ccys, krk, lad = D.ccys.columns, D.krk.columns, D.lad.columns
    nc, nh, ng, C, nb = D.cand.n, D.held.n, D.sells.n, D.C, D.nb
    nf = len(f['from'])
    prob = pl.LpProblem('xopt', pl.LpMinimize)
    dicts = getattr(prob, 'add_variable_dicts', None) or pl.LpVariable.dicts   # PuLP 4 | PuLP 3
    buy = dicts('buy', range(nc), lowBound=0)
    sell = dicts('sell', range(ng), lowBound=0, upBound=1)
    cash = dicts('cash', range(C), lowBound=0)
    fx = dicts('fx', range(nf), lowBound=0)
    buf = dicts('buf', ['net'], lowBound=0)['net']
    under = dicts('kr_under', range(len(krk['target'])), lowBound=0)
    over = dicts('kr_over', range(len(krk['target'])), lowBound=0)
    for j in range(len(krk['target'])):
        under[j].upBound = over[j].upBound = float(krk['band'][j])
    grp, free, sgn, q = h['grp'], h['free'], h['sgn'], h['q']
    sellable = [u for u in range(nh) if grp[u] >= 0]

    def post(ah, ac, hu=None, cu=None):
        """Sum of an attribute over the post-trade units: held a*q (data) - a*sgn*sold + a*buy,
        where a held unit sells free[u] x the share of its group."""
        hu = range(nh) if hu is None else hu
        cu = range(nc) if cu is None else cu
        const = float(sum(ah[u] * q[u] for u in hu))
        return (const + pl.lpSum(ac[i] * buy[i] for i in cu if ac[i])
                - pl.lpSum(ah[u] * sgn[u] * free[u] * sell[grp[u]] for u in hu
                           if grp[u] >= 0 and ah[u]))

    # cash by currency
    for k in range(C):
        prob += (cash[k] == ccys['cash0'][k]
                 - pl.lpSum(c['price'][i] * buy[i] for i in range(nc) if c['ccy'][i] == k)
                 + pl.lpSum(h['proceeds'][u] * free[u] * sell[grp[u]] for u in sellable
                            if h['ccy'][u] == k)
                 - pl.lpSum(fx[t] for t in range(nf) if f['from'][t] == k)
                 + pl.lpSum(f['rate'][t] * fx[t] for t in range(nf) if f['to'][t] == k)), \
            f'cash_{k}'
    # key rates, soft within a band
    for j in range(len(krk['target'])):
        prob += (post(h['kr'][:, j], c['kr'][:, j]) + under[j] - over[j] == krk['target'][j]), \
            f'kr_{j}'
    # ladder by currency
    for j in range(C * nb):
        prob += post(h['lad'][:, j], c['lad'][:, j]) + cash[j // nb] >= lad['need'][j], \
            f'ladder_{j}'
    # cash floor and VM buffer
    prob += (pl.lpSum(ccys['fx'][k] * cash[k] for k in range(C)) - buf
             >= p.min_cash_share * D.base), 'mincash'
    vm = post(h['dvd'], c['dvd'])
    prob += buf + vm >= 0, 'vm_up'
    prob += buf - vm >= 0, 'vm_down'
    # limits by issuer, rating, sector, currency
    for lim in p.limits:
        ha, ca = h[lim.attr], c[lim.attr]
        keys = sorted(set(ha[ha >= 0]) | set(ca[ca >= 0]))
        per = {k: (lo, hi) for k, lo, hi in lim.per_key}
        if lim.max_share == INF and lim.min_share <= 0:
            keys = [k for k in keys if k in per]
        for k in keys:
            if k in lim.exempt:
                continue
            lo, hi = per.get(k, (lim.min_share, lim.max_share))
            e = post(h['inv'], c['inv'], np.nonzero(ha == k)[0], np.nonzero(ca == k)[0])
            if hi < INF:
                prob += e <= hi * D.base, f'limit_{lim.name}_{k}_hi'
            if lo > 0:
                prob += e >= lo * D.base, f'limit_{lim.name}_{k}_lo'
    # FX exposure of every currency but the first
    lim = p.fx_exposure_max * D.base
    for k in range(1, C):
        e = post(h['vccy'][:, k], c['vccy'][:, k]) + ccys['fx'][k] * cash[k]
        prob += e <= ccys['liab_v'][k] + lim, f'fxexp_{k}_hi'
        prob += e >= ccys['liab_v'][k] - lim, f'fxexp_{k}_lo'
    # turnover and derivative notional
    prob += (pl.lpSum(c['absinv'][i] * buy[i] for i in range(nc))
             + pl.lpSum(h['absinv'][u] * free[u] * sell[grp[u]] for u in sellable)
             <= p.turnover_max * D.base), 'turnover'
    if c['notional'].any() or h['notional'].any():
        prob += (float(h['absq'] @ h['notional'])
                 + pl.lpSum(c['notional'][i] * buy[i] for i in range(nc) if c['notional'][i])
                 - pl.lpSum(h['notional'][u] * free[u] * sell[grp[u]] for u in sellable
                            if h['notional'][u])
                 <= p.deriv_notional_max * D.base), 'notional'
    # objective: cost, carry, the soft rows' penalty, tie-breaks
    eps = p.tiebreak_eps
    sid = D.sells.ids if D.sells.ids is not None else D.sells.codes
    tb_s, tb_f = eps * (1.0 + _hash01(sid)), eps * (1.0 + _hash01(f['from'] * 64 + f['to']))
    prob += (p.cost_weight * (pl.lpSum(c['cost'][i] * buy[i] for i in range(nc))
                              + pl.lpSum(h['cost'][u] * free[u] * sell[grp[u]] for u in sellable)
                              + pl.lpSum(f['cost'][t] * fx[t] for t in range(nf)))
             - p.carry_weight * post(h['carry'], c['carry'])
             + p.kr_penalty * (pl.lpSum(under.values()) + pl.lpSum(over.values()))
             + pl.lpSum(eps * (1.0 + c['hash'][i]) * buy[i] for i in range(nc))
             + pl.lpSum(tb_s[g] * sell[g] for g in range(ng))
             + pl.lpSum(tb_f[t] * fx[t] for t in range(nf)))
    return prob, buy, sell, fx


def values(d, n):
    return np.array([d[i].varValue or 0.0 for i in range(n)])


def objective_check(plan_objective, D, p, xb, xs, xf):
    """almopt's reported objective + the tie-break terms (to compare with PuLP's)."""
    f = D.fxp.columns
    sid = D.sells.ids if D.sells.ids is not None else D.sells.codes
    eps = p.tiebreak_eps
    return (plan_objective + eps * (1.0 + D.cand.columns['hash']) @ xb
            + eps * (1.0 + _hash01(sid)) @ xs + eps * (1.0 + _hash01(f['from'] * 64 + f['to'])) @ xf)
