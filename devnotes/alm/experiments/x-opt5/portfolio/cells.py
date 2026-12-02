"""Cells of Space ``Portfolio`` (one path; the run).  References: ``path``, ``uni``, ``liab``,
``ue``, ``gen``, ``dc`` (almopt.decision), ``poollib`` (almopt.pool), ``fastev``, ``tradeplan``,
``funding``, ``np``, ``P`` (parameters), ``Strategy``.  Copied from x-opt/portfolio/cells.py;
the decision now uses pool terms prepared per path, the compiled kernel and the mandate layer
(or the selling rule), chosen and parameterised by Strategy Cells.

Month t, in this order (fixed and visible): cash accrues at each currency's one-month rate and
the collateral balance at the USD rate; bond and leg receipts arrive in their currencies; the
liability payments are made; at a decision month (t = 12 d - 1, as-of a = 12 d) variation
margin settles the netting sets' MTM on the positions held (cash VM, USD CSA, at the step),
then the decision's TradePlan is applied; in other months a funding rule sells bonds only if a
currency's cash is negative.  Cohort d >= 1 holds only the candidates the decision bought.
"""

# ------------------------------------------------------------------ calendar and inputs


def is_decision(t):
    return t >= 0 and (t + 1) % 12 == 0 and (t + 1) // 12 <= P['n_dec']


def edges():
    return gen.edges_for(P['B'])


def acc(t):
    return path.acc(t)[:path.ncur]


def mkt(d):
    return dc.DecisionMarket(as_of=12 * d, fx=path.fx[12 * d, :path.ncur].copy())


def liab_target(d):
    return liab.target(12 * d, edges())


# ------------------------------------------------------------------ cohorts and the decision


def pool_terms(d):
    """Cached by default.  The candidate pool on offer at decision d as terms only
    (path-determined: shared by every trial on the path; prepared ahead of the decision, no
    flows).  Uncached (``model.build(cache_terms=False)``) it is prepared inside the decision
    and released with it: decision() reads it once and passes it on."""
    return dc.prepare_pool(uni, path, 12 * d, P['M'], seed=P['seed'] + d)


def pool(d, terms=None):
    """Uncached.  The pool evaluated for the decision only (compiled kernel, no flows)."""
    return dc.evaluate_pool(pool_terms(d) if terms is None else terms, path, 12 * d, edges())


def state(d):
    """Uncached.  Holdings at decision d: units after month 12 d - 2, valued at as-of 12 d,
    and cash before trades in month 12 d - 1 (compiled kernel over the held flows)."""
    t = 12 * d - 1
    q = qty(t - 1)
    books = {c: cohort(c) for c in q}
    return dc.holdings(books, q, path, 12 * d, edges(), cash_pre(t))


def decision(d):
    """The annual decision: a cached Cell whose inputs are explicit (Strategy.mandate(d),
    state(d), pool(d), liab_target(d), mkt(d)).  Keeps the TradePlan and the purchased cohort
    (flows for the bought rows only); the evaluated pool is dropped when this returns."""
    import time
    t0 = time.perf_counter()
    terms = pool_terms(d)
    tp = time.perf_counter()
    cands = pool(d, terms)
    t1 = time.perf_counter()
    st = state(d)
    t2 = time.perf_counter()
    md = Strategy.mandate(d)
    T = {}
    if Strategy.method() == 'rule':
        plan = Strategy.rules.decide(md, st, cands, liab_target(d), mkt(d),
                                     sale_mode=Strategy.sale_mode())
        T['solve'] = time.perf_counter() - t2
    else:
        plan = Strategy.xm.decide(md, st, cands, liab_target(d), mkt(d),
                                  pricing=Strategy.pricing(), timings=T)
    t3 = time.perf_counter()
    coh = poollib.to_book(terms.tb, plan.buy_rows) if len(plan.buy_rows) else None
    t4 = time.perf_counter()
    timing = dict(prepare=tp - t0, pool=t1 - tp, state=t2 - t1, apply=t4 - t3, **T)
    return {'plan': plan, 'cohort': coh, 'pool_size': cands.book.nu, 'held': len(st.q),
            'timing': timing}


def cohort(d):
    """Instruments created at decision d (d = 0: the opening book); immutable."""
    if d == 0:
        return P['open_book']
    return decision(d)['cohort']


def value(d, a):
    """Value per unit of cohort d at as-of a: (total, cash part local, derivative MTM)."""
    e = ue.evaluate(cohort(d), path, a, edges(), need=('v',), float_off='nan')
    return e.v, e.vcash, e.vd


# ------------------------------------------------------------------ state recursion


def qty(t):
    """Units held at the end of month t by cohort; units whose last flow has passed are
    redeemed (0); a cohort with nothing left is dropped."""
    if t < 0:
        return {0: P['open_q'].copy()}
    prev = qty(t - 1)
    pl = trades(t)
    dq = pl.dq_by_cohort()
    out = {}
    for c in prev:
        u = prev[c].copy()
        if c in dq:
            np.add.at(u, dq[c][0], dq[c][1])
        u[cohort(c).u_last <= t] = 0.0
        if np.any(u != 0.0):
            out[c] = u
    if is_decision(t) and len(pl.buy_rows):
        d = (t + 1) // 12
        u = pl.buy_units.copy()
        u[cohort(d).u_last <= t] = 0.0
        out[d] = u
    return out


def receipts(t):
    q = qty(t - 1)
    tot = np.zeros(path.ncur)
    for c in q:
        tot = tot + ue.receipts(cohort(c), path, t, q[c])
    return tot


def mtm(t):
    """Derivative MTM (USD) of the units held after month t - 1, at as-of t + 1 (decisions)."""
    q = qty(t - 1)
    a = t + 1
    return float(sum(q[c] @ np.nan_to_num(value(c, a)[2]) for c in q))


def mtm_post(t):
    q = qty(t)
    a = t + 1
    return float(sum(q[c] @ np.nan_to_num(value(c, a)[2]) for c in q))


def coll(t):
    """Cash collateral held (USD, > 0 received; owed back), settled to MTM at decisions."""
    if t < 0:
        return float(P['open_q'] @ np.nan_to_num(value(0, 0)[2]))
    if is_decision(t):
        return mtm_post(t)
    return coll(t - 1) * acc(t)[0]


def vm(t):
    """Variation margin received in month t (USD): at decisions only, on the pre-trade book."""
    if not is_decision(t):
        return 0.0
    return mtm(t) - coll(t - 1) * acc(t)[0]


def cash_pre(t):
    c = cash(t - 1) * acc(t) + receipts(t) - liab.payment(t)
    c[0] += vm(t)
    return c


def cash(t):
    if t < 0:
        return P['cash0'].copy()
    return cash_pre(t) + trades(t).cash_delta


def trades(t):
    if is_decision(t):
        return decision((t + 1) // 12)['plan']
    return fund(t)


def fund(t):
    """Funding rule between decisions: if a currency is short, convert other currencies'
    surplus first, then sell bonds of that currency, shortest remaining maturity first, at
    value as of t + 1 with proportional costs."""
    c = cash_pre(t)
    if np.all(c >= 0):
        return tradeplan.empty_plan(t + 1, path.ncur, status='none', method='fund')
    return funding.fund_sales(qty(t - 1), {d: cohort(d) for d in qty(t - 1)},
                            lambda d: value(d, t + 1), c, path.fx[t + 1, :path.ncur],
                            P['fx_cost'], t + 1)


# ------------------------------------------------------------------ identities


def trade_cash(t):
    """Cash moved by month t's plan, rebuilt from its trade lines (not from cash_delta)."""
    pl = trades(t)
    C = path.ncur
    out = np.zeros(C)
    np.add.at(out, pl.buy_ccy, -pl.buy_units * pl.buy_cash)
    np.add.at(out, pl.sell_ccy, -pl.sell_dq * pl.sell_cash)
    np.add.at(out, pl.fx_from, -pl.fx_amount)
    np.add.at(out, pl.fx_to, pl.fx_amount * pl.fx_rate * (1 - pl.fx_cost_rate))
    return out - pl.cost


def id_cash(t):
    """Cash conservation by currency (residual)."""
    c = cash(t - 1) * acc(t) + receipts(t) - liab.payment(t) + trade_cash(t)
    c[0] += vm(t)
    return cash(t) - c


def id_units(t):
    """Units: max |qty(t) - (qty(t-1) + trades)| on unmatured units, and the most negative
    holding of a cash instrument (no shorts)."""
    prev, cur, pl = qty(t - 1), qty(t), trades(t)
    dq = pl.dq_by_cohort()
    worst, short = 0.0, 0.0
    keys = set(prev) | set(dq) | ({(t + 1) // 12} if is_decision(t) and len(pl.buy_rows) else set())
    for c in keys:
        b = cohort(c)
        u = np.zeros(b.nu)
        if c in prev:
            u += prev[c]
        if c in dq:
            np.add.at(u, dq[c][0], dq[c][1])
        if is_decision(t) and c == (t + 1) // 12 and c not in prev:
            u += pl.buy_units
        live = b.u_last > t
        got = cur.get(c, np.zeros(b.nu))
        worst = max(worst, float(np.abs((u - got)[live]).max(initial=0.0)))
        short = min(short, float(got[~b.u_deriv].min(initial=0.0)))
    return worst, short


def id_value(t):
    """At a decision: value after trades - value before + costs (reporting) == 0.  Value is
    cash + cash-instrument value + derivative MTM - collateral."""
    if not is_decision(t):
        return 0.0
    a = t + 1
    fx = path.fx[a, :path.ncur]
    pl = trades(t)
    pre = float(cash_pre(t) @ fx) + mtm(t) - (coll(t - 1) * acc(t)[0] + vm(t))
    q0 = qty(t - 1)
    for c in q0:
        v, vc, vd = value(c, a)
        pre += float(q0[c] @ (vc * fx[cohort(c).u_ccy]))
    post = float(cash(t) @ fx) + mtm_post(t) - coll(t)
    q1 = qty(t)
    for c in q1:
        v, vc, vd = value(c, a)
        post += float(q1[c] @ np.nan_to_num(vc * fx[cohort(c).u_ccy]))
    fxc = float((pl.fx_amount * fx[pl.fx_from]).sum()) * pl.fx_cost_rate if len(pl.fx_from) else 0.0
    return post - pre + float(pl.cost @ fx) + fxc


# ------------------------------------------------------------------ reporting


def live_units(t):
    q = qty(t)
    return int(sum(int(np.count_nonzero(q[c])) for c in q))


def market_value(t):
    """Reporting value after month t at as-of t + 1 (NaN-free months only: decisions)."""
    a = t + 1
    fx = path.fx[a, :path.ncur]
    q = qty(t)
    tot = float(cash(t) @ fx) + mtm_post(t) - coll(t)
    for c in q:
        v, vc, vd = value(c, a)
        tot += float(q[c] @ np.nan_to_num(vc * fx[cohort(c).u_ccy]))
    return tot
