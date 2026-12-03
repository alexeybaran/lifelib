"""Independent replay of a run: plain Python loops over contract terms, no modelx, no kernel.

From a log (each cohort's contract terms -- fixed-leg flows per unit of leg, floating legs'
reset schedule, leg currencies and package ratios -- the path's Nelson-Siegel factors, the
liability payments, the MTM the model used for variation margin, and every TradePlan's trade
lines) it rebuilds receipts with its own loops (floating coupons from its own restatement of
the curve), rolls cash by currency and units month by month in the model's stated order, and
returns the closing state.  It also re-derives each plan's cash_delta from its trade lines.
"""
import math


def ns_zero(f, lam, tau):
    lv, sl, cv = f
    x = max(tau, 1e-9) * lam
    g = (1 - math.exp(-x)) / x
    return lv + sl * g + cv * (g - math.exp(-x))


def unit_flows(book):
    """{unit: [(kind, ccy, ratio, data)]} with data = {month: amt} (fixed) or (start, end)."""
    legs = {}
    for l, m, a in zip(book['f_leg'], book['f_m'], book['f_amt']):
        legs.setdefault(int(l), {})
        legs[int(l)][int(m)] = legs[int(l)].get(int(m), 0.0) + float(a)
    out = {}
    for u in range(len(book['ptr']) - 1):
        lst = []
        for e in range(book['ptr'][u], book['ptr'][u + 1]):
            l = int(book['idx'][e]); r = float(book['ratio'][e])
            if book['float'][l]:
                lst.append(('flt', int(book['ccy'][l]), r, (int(book['fstart'][l]), int(book['fend'][l]))))
            else:
                lst.append(('fix', int(book['ccy'][l]), r, legs.get(l, {})))
        out[u] = lst
    return out


def replay(log):
    C = log['C']
    lam = log['lam']
    F = log['factors']
    flows = {d: unit_flows(b) for d, b in log['books'].items()}
    last = {d: b['u_last'] for d, b in log['books'].items()}
    units = {d: [float(x) for x in u] for d, u in log['opening_q'].items()}
    cash = [float(x) for x in log['cash0']]
    coll = float(log['coll0'])
    plan_err = 0.0
    for t in range(log['T']):
        acc = [math.exp(ns_zero(F[t][c], lam, 1 / 12) / 12) for c in range(C)]
        cash = [cash[c] * acc[c] for c in range(C)]
        coll *= acc[0]
        # receipts on units held after t - 1
        r = t - 11
        for d, u in units.items():
            for i, ui in enumerate(u):
                if ui == 0.0:
                    continue
                for kind, c, ratio, data in flows[d][i]:
                    if kind == 'fix':
                        a = data.get(t, 0.0)
                    else:
                        s0, e0 = data
                        a = 0.0
                        if s0 <= r < e0 and (r - s0) % 12 == 0:
                            T = min(r + 12, e0) - r
                            a = math.exp(ns_zero(F[r][c], lam, T / 12) * T / 12) - 1.0
                        if e0 - 1 == t:
                            a += 1.0
                    if a:
                        cash[c] += ui * ratio * a
        for c in range(C):
            cash[c] -= log['liab'][t][c]
        pl = log['plans'].get(t)
        if t in log['vm_mtm']:
            mtm_pre, mtm_post = log['vm_mtm'][t]
            cash[0] += mtm_pre - coll
            coll = mtm_post
        if pl is not None:
            delta = [0.0] * C
            for c, u, pc in zip(pl['buy_ccy'], pl['buy_units'], pl['buy_cash']):
                delta[int(c)] -= u * pc
            for c, dq, pc in zip(pl['sell_ccy'], pl['sell_dq'], pl['sell_cash']):
                delta[int(c)] -= dq * pc
            for f, to, a, rt in zip(pl['fx_from'], pl['fx_to'], pl['fx_amount'], pl['fx_rate']):
                delta[int(f)] -= a
                delta[int(to)] += a * rt * (1 - pl['fx_cost_rate'])
            for c in range(C):
                delta[c] -= pl['cost'][c]
                plan_err = max(plan_err, abs(delta[c] - pl['cash_delta'][c]))
                cash[c] += delta[c]
            for d, i, dq in zip(pl['sell_cohort'], pl['sell_row'], pl['sell_dq']):
                units[int(d)][int(i)] += dq
            if pl['new_cohort'] is not None:
                units[pl['new_cohort']] = [float(x) for x in pl['buy_units']]
        for d in list(units):
            u = units[d]
            for i in range(len(u)):
                if last[d][i] <= t:
                    u[i] = 0.0
            if not any(u):
                del units[d]
    return dict(cash=cash, units=units, coll=coll, plan_err=plan_err)


def log_from(s, T):
    """Everything the replay needs, from a finished run (plain lists and dicts)."""
    import numpy as np
    path = s.path
    C = path.ncur
    nd = s.P['n_dec']
    books = {}
    for d in [0] + [d for d in range(1, nd + 1) if 12 * d - 1 < T and s.decision(d)['cohort'] is not None]:
        b = s.cohort(d)
        P = b.P.tocsr()
        books[d] = dict(f_leg=b.f_leg.tolist(), f_m=b.f_m.tolist(), f_amt=b.f_amt.tolist(),
                        ptr=P.indptr.tolist(), idx=P.indices.tolist(), ratio=P.data.tolist(),
                        float=b.l_float.tolist(), ccy=b.l_ccy.tolist(),
                        fstart=b.l_fstart.tolist(), fend=b.l_fend.tolist(),
                        u_last=b.u_last.tolist())
    plans, vm = {}, {}
    for t in range(T):
        pl = s.trades(t)
        dec = s.is_decision(t)
        if dec:
            vm[t] = (s.mtm(t), s.mtm_post(t))
        if dec or len(pl.sell_row) or len(pl.fx_from):
            d = (t + 1) // 12
            plans[t] = {k: getattr(pl, k).tolist() for k in (
                'buy_ccy', 'buy_units', 'buy_cash', 'sell_ccy', 'sell_dq', 'sell_cash',
                'sell_cohort', 'sell_row', 'fx_from', 'fx_to', 'fx_amount', 'fx_rate', 'cost',
                'cash_delta')}
            plans[t]['fx_cost_rate'] = pl.fx_cost_rate
            plans[t]['new_cohort'] = d if dec and len(pl.buy_rows) else None
    return dict(C=C, T=T, lam=path.lam, factors=path.factors[:T + 1].tolist(), books=books,
                opening_q={0: s.P['open_q'].tolist()}, cash0=s.P['cash0'].tolist(),
                coll0=s.coll(-1), liab=[s.liab.payment(t).tolist() for t in range(T)],
                plans=plans, vm_mtm=vm)


def compare(s, T):
    import numpy as np
    out = replay(log_from(s, T))
    cash_m = s.cash(T - 1)
    q_m = s.qty(T - 1)
    du = 0.0
    for d in set(q_m) | set(out['units']):
        a = np.asarray(out['units'].get(d, np.zeros_like(q_m.get(d, np.zeros(0)))))
        b = q_m.get(d, np.zeros(len(a)))
        du = max(du, float(np.abs(a - b).max(initial=0.0)))
    scale = max(1.0, float(np.abs(cash_m).max()))
    return dict(cash_rel=float(np.abs(np.asarray(out['cash']) - cash_m).max() / scale),
                cash_abs=float(np.abs(np.asarray(out['cash']) - cash_m).max()),
                units=du, coll=abs(out['coll'] - s.coll(T - 1)), plan_cash_delta=out['plan_err'])
