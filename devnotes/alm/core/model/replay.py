"""Independent trade replay in plain Python (no modelx, no kernel, no NumPy reductions of the
model's): rebuild every month's cash by currency, units by cohort (sales, purchases, maturities,
merges) and collateral from the trade log, the books' flow arrays and the path's fixing table,
and compare with the model's closing state.

Inputs taken from the model (checked elsewhere): leg values at trade dates and the derivative
MTM per netting set after the trades (kernel values, checked against QuantLib), the strategy's
plans (what was traded), the haircut rates and the policy settings.  Everything else --
receipts from the flows and fixings, haircuts on them, trade cash from units and leg values,
costs, conversions, the sweep, variation margin, interest, maturities, merges -- is recomputed.
"""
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
                                   last_pay=[int(x) for x in bk.pk_last_pay])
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
            pk_ratio=[float(x) for x in bk.pk_ratio], last_pay=[int(x) for x in bk.pk_last_pay])

    q0 = R.qty(v0 - 1)
    for d in q0:
        add_book(d)
    log['opening'] = dict(q={d: [float(x) for x in u] for d, u in q0.items()},
                          cash=[float(x) for x in R.cash(v0 - 1)],
                          coll=np.asarray(R.coll(v0 - 1)).tolist())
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
            lv={d: [float(x) for x in R.val(d, t).lv] for d in tr['dq']},
            hrec=hrec, hsale=hsale, cost=[float(x) for x in pl.cost],
            plan_fx=[[int(f), int(to), float(a), float(r_), float(pl.fx_cost_rate)]
                     for f, to, a, r_ in zip(pl.fx_from, pl.fx_to, pl.fx_amount, pl.fx_rate)],
            sweep=bool(R.Strategy.defaults['sweep']), fx_cost=float(R.Strategy.defaults['fx_cost']),
            mtm_post=[float(x) for x in R.mtm(t, True)], merge=mrg)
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


def _trade_cash(b, dq, lv, h, C):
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
            u = dq[p] * b['pk_ratio'][e]
            x = -u * lv[l]
            if h is not None and not b['lg_deriv'][l] and dq[p] < 0:
                x -= -min(dq[p], 0.0) * h[p] * b['pk_ratio'][e] * lv[l]
            out[b['lg_ccy'][l]] += x
    return out


def replay(log):
    C, REP, NS = log['C'], log['REP'], log['NS']
    books = log['books']
    fix = log['fix_table']
    fb = log['fix_base']
    cash = list(log['opening']['cash'])
    coll = [list(r) for r in log['opening']['coll']]
    qty = {d: list(u) for d, u in log['opening']['q'].items()}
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
            tc = _trade_cash(books[d], dq, m['lv'][d], h, C)
            for k in range(C):
                new[k] += tc[k]
            q = qty.get(d, [0.0] * len(dq))
            qty[d] = [q[p] + dq[p] for p in range(len(dq))]
        for k in range(C):
            new[k] -= m['cost'][k]
        for f, to, a, rt, fc in m['plan_fx']:
            new[f] -= a
            new[to] += a * rt * (1.0 - fc)
        if m['sweep']:
            for k in range(C):
                if k != REP and new[k] != 0.0:
                    x = new[k] * m['fxv'][k]
                    new[REP] += x - abs(x) * m['fx_cost']
                    new[k] = 0.0
        # variation margin: collateral reset to the post-trade MTM in each CSA's currency
        for n in range(NS):
            c = log['csa_ccy'][n]
            rc = log['csa_rate_ccy'][n]
            bal = m['mtm_post'][n] / m['fxv'][c]
            for k in range(C):
                pre = coll[n][k] * acc[rc]
                nv = bal if k == c else 0.0
                new[k] += nv - pre
                coll[n][k] = nv
        cash = new
        date = m['date']
        for d in list(qty):
            lp = books[d]['last_pay']
            q = [0.0 if lp[p] <= date else qty[d][p] for p in range(len(lp))]
            if any(x != 0.0 for x in q):
                qty[d] = q
            else:
                del qty[d]
        if m['merge']:
            mg = m['merge']
            ids = mg['ids']
            qty[mg['M']] = [qty[ids[i]][r] for i, r in mg['rowmap']]
            for d in ids:
                qty.pop(d, None)
    c = log['closing']
    bal = max(1.0, max(abs(x) for x in c['cash']))
    d_cash = max(abs(cash[k] - c['cash'][k]) for k in range(C))
    d_units = 0.0
    for d in set(qty) | set(c['q']):
        a = qty.get(d)
        b = c['q'].get(d)
        n = len(a if a is not None else b)
        a = a or [0.0] * n
        b = b or [0.0] * n
        d_units = max(d_units, max(abs(a[p] - b[p]) for p in range(n)) if n else 0.0)
    d_coll = max(abs(coll[n][k] - c['coll'][n][k]) for n in range(NS) for k in range(C))
    return dict(cash_abs=d_cash, cash_rel=d_cash / bal, units_abs=d_units, coll_abs=d_coll,
                cohorts=sorted(qty), closing_cash=c['cash'])
