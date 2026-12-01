"""Portfolio[s]: the monthly accounting recursion, the annual rule and the identity Cells.

refs from the Space formula: ``ue`` = Assets[s], ``liab`` = Liabilities[s].

Month t, in this order: cash accrues over the month at the path's one-month rate, bond
receipts arrive, the liabilities' net payment is made, then trades at market value as of
t + 1 (end of month t): at a decision close t = 12 d - 1 the annual rebalance, otherwise
fixed-priority sales only if cash is negative.  t = -1 is the opening (no trades).

The universe is an append-only sequence of cohorts: cohort 0 is the opening book (Assets);
cohort d >= 1 is the subset of the decision-d candidate pool the rule selected
(decision-determined, owned by this run).  ``qty(t)`` maps cohort -> units over its rows;
a cohort whose rows have all matured leaves the mapping.
"""

# ----------------------------------------------------------------------------- calendar


def is_decision(t):
    return t >= 0 and t in closes


def acc(t):
    """Cash accumulation factor over month t: 1 / P(t, t + 1) on the path."""
    return 1.0 / Market(t, s, -1).price(t + 1)


# ----------------------------------------------------------------------------- cohorts


def cohort(d):
    """Instruments created at decision d (d = 0: opening book); immutable."""
    if d == 0:
        return ue.opening_book()
    return selection(d)['book']


def cohort_start(d):
    return 12 * d


def cohort_size(d):
    return cohort(d)['n']


def cohort_receipts(d):
    """R block of cohort d, month-major [m - 12 d, row], built once when the cohort is."""
    if d == 0:
        return ue.opening_receipts()
    return kern.receipts(cohort(d))


def cohort_lo(d, m):
    """First live row of cohort d at month m (rows are sorted by last flow month)."""
    return kern.live_from(cohort(d), m)


def cohort_value(d, a):
    """Value per unit of cohort d as of month a (matured rows 0)."""
    return kern.values(cohort(d), a, ue.curve(a, -1))


def cohort_risk(d, a):
    """Key-rate risk per unit of cohort d as of month a, [rows, J]."""
    return kern.risk(cohort(d), a, ue.curve(a, -1), ue.curves(a))


# ----------------------------------------------------------------------------- state


def opening_target():
    """Opening asset value: max(L(-1), 0) plus init_capital_ratio x first-year premium inflow."""
    return (max(liab.value(-1, -1), 0.0)
            + Strategy.init_capital_ratio * liab.premium_inflow(12))


def opening_qty():
    w = ue.opening_book()['weight']
    v = cohort_value(0, 0)
    return {0: w * (opening_target() / float(w @ v))}


def cash0():
    return 0.0


def qty(t):
    """Units held at the end of month t, by cohort; matured rows redeemed (0); a fully
    matured cohort is dropped."""
    if t < 0:
        return opening_qty()
    prev = qty(t - 1)
    dq = trades(t)['dq']
    out = {}
    for d in prev:
        u = prev[d]
        if d in dq:
            u = u + dq[d]
        lo = cohort_lo(d, t + 1)
        if lo >= len(u):
            continue
        if lo > cohort_lo(d, t):
            if u is prev[d]:
                u = u.copy()
            u[:lo] = 0.0
        out[d] = u
    for d in dq:
        if d not in prev:
            out[d] = dq[d]
    return out


def receipts(t):
    """Bond cash received in month t on the units held at the end of month t - 1."""
    total = 0.0
    q = qty(t - 1)
    for d in q:
        lo = cohort_lo(d, t)
        total += float(np.dot(q[d][lo:], cohort_receipts(d)[t - 12 * d, lo:]))
    return total


def cash_before_trades(t):
    if t < 0:
        return cash0()
    return cash(t - 1) * acc(t) + receipts(t) - liab.payment(t)


def trades(t):
    """The TradePlan of month t: dq by cohort, prices used, and the cash it moves."""
    if is_decision(t):
        return rebalance(t)
    return fund(t)


def cash(t):
    if t < 0:
        return cash0()
    return cash_before_trades(t) + trades(t)['cash_delta']


def shortfall(t):
    return max(0.0, -cash(t))


# ----------------------------------------------------------------------------- strategy


def cash_floor(t):
    if is_decision(t):
        return Strategy.floor_ratio * max(liab.value(t, -1), 0.0)
    return 0.0


def sale(t):
    """Fixed-priority sales at month t (oldest cohort first, shortest row first) to bring
    cash up to the floor; values as of t + 1."""
    need = cash_floor(t) - cash_before_trades(t)
    dq = {}
    price = {}
    proceeds = 0.0
    if need <= 0.0:
        return {'dq': dq, 'price': price, 'proceeds': 0.0}
    q = qty(t - 1)
    a = t + 1
    for d in sorted(q):
        if proceeds >= need:
            break
        lo = cohort_lo(d, a)
        v = cohort_value(d, a)
        x, got = kern.priority_sale(q[d][lo:], v[lo:], need - proceeds)
        full = np.zeros(len(v))
        full[lo:] = x
        dq[d] = full
        price[d] = v
        proceeds += got
    return {'dq': dq, 'price': price, 'proceeds': proceeds}


def fund(t):
    sl = sale(t)
    return {'dq': sl['dq'], 'price': sl['price'], 'cash_delta': sl['proceeds']}


def asset_risk_pre(t):
    """Assets' key-rate risk at decision t after its sales, before purchases."""
    a = t + 1
    q = qty(t - 1)
    sold = sale(t)['dq']
    tot = np.zeros(len(Strategy.key_months()))
    for d in q:
        u = q[d] + sold[d] if d in sold else q[d]
        lo = cohort_lo(d, a)
        tot += u[lo:] @ cohort_risk(d, a)[lo:]
    return tot


def gap_pre(t):
    """Assets - liabilities key-rate sensitivity at decision t before purchases."""
    return asset_risk_pre(t) - liab.sensitivities(t)


def budget(t):
    return max(cash_before_trades(t) + sale(t)['proceeds'] - cash_floor(t), 0.0)


def selection(d):
    """Strategy output at decision d: candidate rows bought, units, and the cohort book."""
    t = 12 * d - 1
    vc = ue.candidate_value(d)
    kc = ue.candidate_risk(d)
    rows, units = kern.select(kc, vc, gap_pre(t), budget(t), Strategy.select_tol)
    book = kern.take(ue.candidates(d), rows)
    return {'rows': rows, 'units': units[book['order']], 'book': book, 'pool': len(vc),
            'pool_value': vc[rows]}


def rebalance(t):
    d = (t + 1) // 12
    sl = sale(t)
    dq = dict(sl['dq'])
    price = dict(sl['price'])
    cost = 0.0
    sel = selection(d)
    if len(sel['units']):
        v = cohort_value(d, t + 1)
        dq[d] = sel['units']
        price[d] = v
        cost = float(sel['units'] @ v)
    return {'dq': dq, 'price': price, 'cash_delta': sl['proceeds'] - cost}


# ----------------------------------------------------------------------------- reporting


def live_rows(t):
    """Rows held and unmatured after month t (the work of month t + 1)."""
    q = qty(t)
    n = 0
    for d in q:
        n += len(q[d]) - cohort_lo(d, t + 1)
    return n


def created_rows(t):
    """Rows of every cohort created up to month t."""
    n = 0
    for d in range(0, (t + 1) // 12 + 1):
        if d == 0 or (12 * d - 1 in closes and len(selection(d)['units'])):
            n += cohort_size(d)
    return n


def mv_parts(t):
    """Market value by cohort at the end of month t, as of t + 1."""
    q = qty(t)
    out = {}
    for d in q:
        out[d] = float(q[d] @ cohort_value(d, t + 1))
    return out


def market_value(t):
    tot = cash(t)
    parts = mv_parts(t)
    for d in parts:
        tot += parts[d]
    return tot


def asset_risk_post(t):
    a = t + 1
    q = qty(t)
    tot = np.zeros(len(Strategy.key_months()))
    for d in q:
        lo = cohort_lo(d, a)
        tot += q[d][lo:] @ cohort_risk(d, a)[lo:]
    return tot


def gap_post(t):
    return asset_risk_post(t) - liab.sensitivities(t)


# ----------------------------------------------------------------------------- identities


def id_cash(t):
    """Cash conservation in month t: residual (0 up to rounding)."""
    flows = 0.0
    pl = trades(t)
    for d in pl['dq']:
        flows -= float(pl['dq'][d] @ pl['price'][d])
    return cash(t) - (cash(t - 1) * acc(t) + receipts(t) - liab.payment(t) + flows)


def id_units(t):
    """Units conservation: max |qty(t) - (qty(t-1) + dq)| over rows live after month t,
    and the most negative holding (sales never exceed holdings)."""
    prev = qty(t - 1)
    cur = qty(t)
    dq = trades(t)['dq']
    worst = 0.0
    for d in set(prev) | set(dq):
        u = np.zeros(cohort_size(d))
        if d in prev:
            u = u + prev[d]
        if d in dq:
            u = u + dq[d]
        lo = cohort_lo(d, t + 1)
        got = cur[d][lo:] if d in cur else np.zeros(len(u) - lo)
        if len(got):
            worst = max(worst, float(np.abs(u[lo:] - got).max()), -float(got.min()))
    return worst


def id_value(t):
    """Trades at market value leave the total value unchanged: post - pre at month t."""
    a = t + 1
    pre = cash_before_trades(t)
    q = qty(t - 1)
    for d in q:
        pre += float(q[d] @ cohort_value(d, a))
    return market_value(t) - pre


def id_parts(t):
    """Value = sum of parts: by-cohort sum against one flat dot product over all rows."""
    q = qty(t)
    us = [np.zeros(0)]
    vs = [np.zeros(0)]
    for d in q:
        us.append(q[d])
        vs.append(cohort_value(d, t + 1))
    flat = float(np.concatenate(us) @ np.concatenate(vs)) + cash(t)
    return market_value(t) - flat
