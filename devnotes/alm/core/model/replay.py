"""Independent trade replay in plain Python (no modelx, no kernel, no NumPy reductions of the
model's): rebuild every month's cash by currency, units by cohort (sales, purchases, maturities,
merges), encumbrance and collateral from the trade log, the books' flow arrays and the path's
fixing table, and compare with the model's closing state.

**Taken from the model** (each checked elsewhere): the market per month (accrual factors, FX
values, the date); liability payments (the product model); leg values per unit at each close
(kernel values, checked against QuantLib); the plans (what was traded: unit changes, costs, FX
conversions) and the cohorts merged; haircut rates and policy settings; the opening position as
the spec states it (units, free cash, collateral if stated, encumbrance, stated net value).

**Recomputed here**: receipts from the flows and fixings and their haircuts; trade cash from
units and leg values; the sweep; interest; maturities; merges; the derivative MTM per netting
set from units, package ratios and derivative leg values; variation margin and collateral
(fully collateralised, cash in each CSA's currency); the opening collateral and its cash.

**Checks** (``replay`` result): closing cash, units and collateral against the model's; the
net opening value against the stated one, and the model's opening cash and collateral against
those rebuilt from the spec (``open_abs``); no short holding of a package with a
cash-instrument leg (``short_min``); no sale of more than the free (unencumbered) units
(``oversold_max``).
"""
import math

import numpy as np


def trade_log(R, s_info=None):
    """Everything an independent replay needs from a run item ``R`` (Path[s].Run[r]), as
    plain arrays."""
    v0, last = R.v0(), R.last()
    P = R.P if hasattr(R, 'P') else None
    log = dict(v0=v0, last=last, C=int(R.C), REP=int(R.REP), NS=int(R.NS), books={},
               months={})
    fix = R.P.fixings() if P is not None else None
    log['fix_table'] = np.asarray(fix.table).tolist()
    log['fix_base'] = int(fix.base)
    log['csa_ccy'] = [int(x) for x in R.csa_ccy()]
    log['csa_rate_ccy'] = [int(x) for x in R.csa_rate_ccy()]

    def add_book(d):
        if d in log['books']:
            return
        b = R.cohort(d)
        bk = b.book
        if bk.kind == 'flows':
            log['books'][d] = dict(kind='flows', R=np.asarray(bk.R).tolist(),
                                   ccy=[int(x) for x in b.lg_ccy],
                                   last_pay=[int(x) for x in bk.pk_last_pay], deriv=[False] * bk.npkg)
            return
        a = bk.a
        log['books'][d] = dict(
            kind='legs', cf_lo=[int(x) for x in a['cf_lo']], cf_kind=[int(x) for x in a['cf_kind']],
            cf_month=[int(x) for x in a['cf_month']], cf_amount=[float(x) for x in a['cf_amount']],
            cf_fixing_date=[int(x) for x in a['cf_fixing_date']],
            cf_gearing=[float(x) for x in a['cf_gearing']], cf_spread=[float(x) for x in a['cf_spread']],
            cf_accrual_period=[float(x) for x in a['cf_accrual_period']],
            cf_nominal=[float(x) for x in a['cf_nominal']],
            lg_ccy=[int(x) for x in b.lg_ccy], lg_index=[int(x) for x in b.sa['lg_index']],
            lg_deriv=[bool(x) for x in bk.lg_deriv],
            pk_lo=[int(x) for x in bk.pk_lo], pk_leg=[int(x) for x in bk.pk_leg],
            pk_ratio=[float(x) for x in bk.pk_ratio], last_pay=[int(x) for x in bk.pk_last_pay],
            netting=([int(x) for x in b.pk_netting] if b.pk_netting is not None
                     else [-1] * bk.npkg))

    q0 = R.qty(v0 - 1)
    for d in q0:
        add_book(d)
    o = R.opening()
    t0 = v0 - 1
    log['opening'] = dict(
        q={d: [float(x) for x in u] for d, u in q0.items()},
        enc={d: [float(x) for x in u] for d, u in o['enc'].items()},
        lv={d: [float(x) for x in R.val(d, t0).lv] for d in q0},
        fxv=[float(x) for x in R.P.fxv(t0)],
        # as stated by the spec (FromRun: the carried state)
        cash=[float(x) for x in (o['cash'] if o['coll_cash'] else R.cash(t0))],
        coll=(np.asarray(o['coll']).tolist() if o['coll'] is not None else None),
        coll_cash=bool(o['coll_cash']), stated=o['stated'],
        model_cash=[float(x) for x in R.cash(t0)], model_coll=np.asarray(R.coll(t0)).tolist())
    for t in range(v0, last + 1):
        tr = R.trades(t)
        pl = tr['plan']
        for d in tr['dq']:
            add_book(d)
        for d in R.qty(t - 1):
            add_book(d)
        ids = R.merge_ids(t)
        mrg = None
        if ids:
            M = R.pf.MERGE_BASE + t + 1
            add_book(M)
            mrg = dict(M=M, ids=list(ids), rowmap=[[int(i), int(r_)] for i, r_ in R.merged(M)['rowmap']])
        hrec = {d: np.broadcast_to(R.haircut_rates(d, t, 'receipts'),
                                   (R.cohort(d).npkg,)).tolist() for d in R.qty(t - 1)}
        hsale = {d: np.broadcast_to(R.haircut_rates(d, t, 'sales'),
                                    (R.cohort(d).npkg,)).tolist() for d in tr['dq'] if d in R.qty(t - 1)}
        log['months'][t] = dict(
            acc=[float(x) for x in R.P.acc(t)], fxv=[float(x) for x in R.P.fxv(t)],
            liab=[float(x) for x in R.P.liab_payment(t)], date=int(R.ctx(t).date),
            dq={d: [float(x) for x in u] for d, u in tr['dq'].items()},
            lv={d: [float(x) for x in R.val(d, t).lv] for d in set(tr['dq']) | set(R.qty(t - 1))},
            hrec=hrec, hsale=hsale, cost=[float(x) for x in pl.cost],
            plan_fx=[[int(f), int(to), float(a), float(r_), float(pl.fx_cost_rate)]
                     for f, to, a, r_ in zip(pl.fx_from, pl.fx_to, pl.fx_amount, pl.fx_rate)],
            sweep=bool(R.Strategy.defaults['sweep']), fx_cost=float(R.param('fx_cost')),
            merge=mrg,
            # the model's state after the month (second review N6: every month compared)
            state=dict(q={d: [float(x) for x in u] for d, u in R.qty(t).items()},
                       cash=[float(x) for x in R.cash(t)],
                       coll=np.asarray(R.coll(t)).tolist()))
    log['closing'] = dict(q={d: [float(x) for x in u] for d, u in R.qty(last).items()},
                          cash=[float(x) for x in R.cash(last)],
                          coll=np.asarray(R.coll(last)).tolist())
    return log


def _leg_units(b, q):
    out = [0.0] * (len(b['cf_lo']) - 1)
    for p in range(len(b['pk_lo']) - 1):
        if q[p] != 0.0:
            for e in range(b['pk_lo'][p], b['pk_lo'][p + 1]):
                out[b['pk_leg'][e]] += q[p] * b['pk_ratio'][e]
    return out


def _receipts(b, q, t, C, fix, fix_base, h):
    out = [0.0] * C
    if b['kind'] == 'flows':
        for p in range(len(q)):
            if q[p] != 0.0 and t < len(b['R'][p]):
                out[b['ccy'][p]] += q[p] * b['R'][p][t] * (1.0 - h[p])
        return out
    hl = [0.0] * (len(b['cf_lo']) - 1)
    for p in range(len(b['pk_lo']) - 1):
        for e in range(b['pk_lo'][p], b['pk_lo'][p + 1]):
            l = b['pk_leg'][e]
            if not b['lg_deriv'][l]:
                hl[l] = h[p]
    lu = _leg_units(b, q)
    for l, u in enumerate(lu):
        if u == 0.0:
            continue
        for k in range(b['cf_lo'][l], b['cf_lo'][l + 1]):
            if b['cf_month'][k] != t:
                continue
            if b['cf_kind'][k] == 0:
                amt = b['cf_amount'][k]
            else:
                F = fix[b['lg_index'][l]][b['cf_fixing_date'][k] - fix_base]
                amt = ((b['cf_gearing'][k] * F + b['cf_spread'][k]) * b['cf_accrual_period'][k]
                       * b['cf_nominal'][k])
            out[b['lg_ccy'][l]] += u * amt * (1.0 - hl[l])
    return out


def _trade_cash(b, dq, lv, h, C, fxv=None, csa_ccy=None, entry=False):
    out = [0.0] * C
    if b['kind'] == 'flows':
        for p in range(len(dq)):
            if dq[p] != 0.0:
                sale = min(dq[p], 0.0) * h[p] if h is not None else 0.0
                out[b['ccy'][p]] -= dq[p] * lv[p] - sale * lv[p]
        return out
    for p in range(len(b['pk_lo']) - 1):
        if dq[p] == 0.0:
            continue
        for e in range(b['pk_lo'][p], b['pk_lo'][p + 1]):
            l = b['pk_leg'][e]
            if entry and b['lg_deriv'][l]:
                continue  # struck at off-mid terms: no upfront exchange (its margin posts it)
            u = dq[p] * b['pk_ratio'][e]
            x = -u * lv[l]
            if h is not None and not b['lg_deriv'][l] and dq[p] < 0:
                x -= -min(dq[p], 0.0) * h[p] * b['pk_ratio'][e] * lv[l]
            k = b['lg_ccy'][l]
            n = b['netting'][p] if b.get('netting') is not None else -1
            if b['lg_deriv'][l] and csa_ccy is not None and n >= 0:
                # a derivative's value settles through its CSA's margin: in that currency
                c = csa_ccy[n]
                x = x * fxv[k] / fxv[c]
                k = c
            out[k] += x
    return out


def _mtm(books, qty, lv, fxv, NS):
    """Derivative MTM per netting set (reporting): units x package ratio x derivative leg
    value x FX, summed by the package's netting set."""
    out = [0.0] * NS
    for d, q in qty.items():
        b = books[d]
        if b['kind'] == 'flows':
            continue
        for p in range(len(b['pk_lo']) - 1):
            if q[p] == 0.0:
                continue
            for e in range(b['pk_lo'][p], b['pk_lo'][p + 1]):
                l = b['pk_leg'][e]
                if b['lg_deriv'][l]:
                    out[b['netting'][p]] += q[p] * b['pk_ratio'][e] * lv[d][l] * fxv[b['lg_ccy'][l]]
    return out


def _value(books, qty, lv, fxv):
    """Value of the positions (reporting), every leg."""
    tot = 0.0
    for d, q in qty.items():
        b = books[d]
        if b['kind'] == 'flows':
            tot += sum(q[p] * lv[d][p] * fxv[b['ccy'][p]] for p in range(len(q)))
            continue
        for p in range(len(b['pk_lo']) - 1):
            for e in range(b['pk_lo'][p], b['pk_lo'][p + 1]):
                l = b['pk_leg'][e]
                tot += q[p] * b['pk_ratio'][e] * lv[d][l] * fxv[b['lg_ccy'][l]]
    return tot


def _has_cash_leg(b, p):
    if b['kind'] == 'flows':
        return True
    return any(not b['lg_deriv'][b['pk_leg'][e]] for e in range(b['pk_lo'][p], b['pk_lo'][p + 1]))


def _collateral(log, mtm, fxv):
    """Fully collateralised: each netting set's MTM held as cash in its CSA currency."""
    C, NS = log['C'], log['NS']
    out = [[0.0] * C for _ in range(NS)]
    for n in range(NS):
        c = log['csa_ccy'][n]
        out[n][c] = mtm[n] / fxv[c]
    return out


def _mx(*a):
    """max that is +inf if any value is NaN (ninth check M2: the built-in max is NaN-blind, and
    a run whose cash went NaN passed the replay)."""
    vals = list(a[0]) if len(a) == 1 else list(a)
    return math.inf if any(v != v for v in vals) else max(vals)


def _mn(*a):
    vals = list(a[0]) if len(a) == 1 else list(a)
    return -math.inf if any(v != v for v in vals) else min(vals)


def replay(log):
    C, REP, NS = log['C'], log['REP'], log['NS']
    books = log['books']
    fix = log['fix_table']
    fb = log['fix_base']
    op = log['opening']
    qty = {d: list(u) for d, u in op['q'].items()}
    enc = {d: list(u) for d, u in op['enc'].items()}
    f0 = op['fxv']
    # the opening: collateral as stated or the recomputed MTM; its cash added to free cash
    coll = op['coll'] if op['coll'] is not None else _collateral(log, _mtm(books, qty, op['lv'], f0, NS), f0)
    coll = [list(r) for r in coll]
    cash = list(op['cash'])
    if op['coll_cash']:
        for n in range(NS):
            for k in range(C):
                cash[k] += coll[n][k]
    net0 = (_value(books, qty, op['lv'], f0) + sum(cash[k] * f0[k] for k in range(C))
            - sum(coll[n][k] * f0[k] for n in range(NS) for k in range(C)))
    open_abs = abs(net0 - op['stated']) if op['stated'] is not None else 0.0
    # the model's opening state against the one rebuilt from the spec
    open_abs = _mx(open_abs, _mx(abs(cash[k] - op['model_cash'][k]) * f0[k] for k in range(C)),
                   _mx(abs(coll[n][k] - op['model_coll'][n][k]) * f0[k]
                       for n in range(NS) for k in range(C)))
    short_min, oversold = 0.0, 0.0
    worst_cash = worst_coll = worst_units = 0.0
    months_checked = 0
    for t in range(log['v0'], log['last'] + 1):
        m = log['months'][t]
        acc = m['acc']
        new = [cash[k] * acc[k] for k in range(C)]
        for d, q in qty.items():
            r = _receipts(books[d], q, t, C, fix, fb, m['hrec'].get(d, [0.0] * len(q)))
            for k in range(C):
                new[k] += r[k]
        for k in range(C):
            new[k] -= m['liab'][k]
        for d, dq in m['dq'].items():
            h = m['hsale'].get(d)
            tc = _trade_cash(books[d], dq, m['lv'][d], h, C, m['fxv'], log['csa_ccy'],
                             entry=d not in qty)
            for k in range(C):
                new[k] += tc[k]
            q = qty.get(d, [0.0] * len(dq))
            e = enc.get(d, [0.0] * len(dq))
            for p in range(len(dq)):
                if q[p] > 0 and dq[p] < 0:          # a sale: at most the free units
                    oversold = _mx(oversold, -dq[p] - (q[p] - e[p]))
                elif q[p] < 0 and dq[p] > 0:        # a close of a short derivative position
                    oversold = _mx(oversold, dq[p] + q[p])
            qty[d] = [q[p] + dq[p] for p in range(len(dq))]
        for k in range(C):
            new[k] -= m['cost'][k]
        for f, to, a, rt, fc in m['plan_fx']:
            new[f] -= a
            new[to] += a * rt * (1.0 - fc)
        date = m['date']
        for d in list(qty):
            lp = books[d]['last_pay']
            q = [0.0 if lp[p] <= date else qty[d][p] for p in range(len(lp))]
            if any(x != 0.0 for x in q):
                qty[d] = q
                for p in range(len(q)):
                    if q[p] < 0 and _has_cash_leg(books[d], p):
                        short_min = _mn(short_min, q[p])
            else:
                del qty[d]
        for d in list(enc):
            if d not in qty:
                del enc[d]
            else:
                enc[d] = [min(enc[d][p], max(qty[d][p], 0.0)) for p in range(len(enc[d]))]
        # variation margin: collateral reset to the recomputed post-trade MTM in each CSA's
        # currency, interest on the old balance at the CSA's rate
        mtm = _mtm(books, qty, m['lv'], m['fxv'], NS)
        target = _collateral(log, mtm, m['fxv'])
        for n in range(NS):
            rc = log['csa_rate_ccy'][n]
            for k in range(C):
                new[k] += target[n][k] - coll[n][k] * acc[rc]
        coll = target
        # the sweep of foreign cash to the reporting currency, after the margin
        if m['sweep']:
            for k in range(C):
                if k != REP and new[k] != 0.0:
                    x = new[k] * m['fxv'][k]
                    new[REP] += x - abs(x) * m['fx_cost']
                    new[k] = 0.0
        cash = new
        if m['merge']:
            mg = m['merge']
            ids = mg['ids']
            qty[mg['M']] = [qty[ids[i]][r] for i, r in mg['rowmap']]
            if any(i in enc for i in ids):
                enc[mg['M']] = [enc[ids[i]][r] if ids[i] in enc else 0.0 for i, r in mg['rowmap']]
            for d in ids:
                qty.pop(d, None)
                enc.pop(d, None)
        st = m.get('state')
        if st is not None:                          # every month against the model's state
            b_ = max([1.0] + [abs(x) for x in st['cash'] if x == x])
            worst_cash = _mx(worst_cash, _mx(abs(cash[k] - st['cash'][k]) for k in range(C)) / b_)
            worst_coll = _mx(worst_coll, _mx(abs(coll[n][k] - st['coll'][n][k])
                                             for n in range(NS) for k in range(C)) / b_)
            for d in set(qty) | set(st['q']):
                a = qty.get(d) or [0.0] * len(st['q'].get(d, []))
                b = st['q'].get(d) or [0.0] * len(a)
                if len(a):
                    worst_units = _mx(worst_units, _mx(abs(a[p] - b[p]) for p in range(len(a))))
            months_checked += 1
    c = log['closing']
    bal = max([1.0] + [abs(x) for x in c['cash'] if x == x])
    d_cash = _mx(abs(cash[k] - c['cash'][k]) for k in range(C))
    d_units = 0.0
    for d in set(qty) | set(c['q']):
        a = qty.get(d)
        b = c['q'].get(d)
        n = len(a if a is not None else b)
        a = a or [0.0] * n
        b = b or [0.0] * n
        d_units = _mx(d_units, _mx(abs(a[p] - b[p]) for p in range(n)) if n else 0.0)
    d_coll = _mx(abs(coll[n][k] - c['coll'][n][k]) for n in range(NS) for k in range(C))
    return dict(cash_abs=d_cash, cash_rel=d_cash / bal, units_abs=d_units, coll_abs=d_coll,
                coll_rel=d_coll / bal, open_abs=open_abs, open_rel=open_abs / bal,
                short_min=short_min, oversold_max=oversold, cohorts=sorted(qty),
                closing_cash=c['cash'], monthly_cash_rel=worst_cash, monthly_coll_rel=worst_coll,
                monthly_units_abs=worst_units, months_checked=months_checked)
