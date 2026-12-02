"""Independent trade replay in plain Python (no modelx, no kernel, no NumPy reductions of the
model's): rebuild every month's cash by currency, units and collateral from the trade log,
the books' flow arrays and the path's fixing table, and compare with the model's closing
state.  Leg values and derivative MTM at trade dates are inputs (they come from the kernel,
whose values are checked against QuantLib separately); everything else is recomputed."""
import math


def _leg_units(b, q):
    lo, leg, ratio = b['pk_lo'], b['pk_leg'], b['pk_ratio']
    out = [0.0] * (len(b['cf_lo']) - 1)
    for p in range(len(lo) - 1):
        if q[p] != 0.0:
            for e in range(int(lo[p]), int(lo[p + 1])):
                out[int(leg[e])] += float(q[p]) * float(ratio[e])
    return out


def _receipts(b, q, t, C, fix, fix_base):
    out = [0.0] * C
    lu = _leg_units(b, q)
    lo = b['cf_lo']
    for l, u in enumerate(lu):
        if u == 0.0:
            continue
        ix = int(b['lg_index'][l])
        for k in range(int(lo[l]), int(lo[l + 1])):
            if int(b['cf_month'][k]) != t:
                continue
            if int(b['cf_kind'][k]) == 0:
                amt = float(b['cf_amount'][k])
            else:
                F = float(fix[ix][int(b['cf_fixing_date'][k]) - fix_base])
                amt = ((float(b['cf_gearing'][k]) * F + float(b['cf_spread'][k]))
                       * float(b['cf_accrual_period'][k]) * float(b['cf_nominal'][k]))
            out[int(b['lg_ccy'][l])] += u * amt
    return out


def replay(log):
    T, C, REP = log['T'], log['C'], log['REP']
    books = log['books']
    fix = [list(map(float, row)) for row in log['fix_table']]
    fb = log['fix_base']
    cash = [float(x) for x in log['cash0']]
    coll = [float(x) for x in log['coll0']]
    qty = {d: [float(x) for x in u] for d, u in log['opening_qty'].items()}
    for t in range(T):
        acc = [float(x) for x in log['acc'][t]]
        cacc = [float(x) for x in log['coll_acc'][t]]
        new = [cash[k] * acc[k] for k in range(C)]
        for d, q in qty.items():
            r = _receipts(books[d], q, t, C, fix, fb)
            for k in range(C):
                new[k] += r[k]
        new[REP] -= log['liab'][t]
        tr = log['trades'].get(t)
        if tr:
            for d, dq in tr['dq'].items():
                b = books[d]
                lu = _leg_units(b, [float(x) for x in dq])
                for l, u in enumerate(lu):
                    new[int(b['lg_ccy'][l])] -= u * float(tr['lv'][d][l])
                q = qty.get(d, [0.0] * len(dq))
                qty[d] = [q[p] + float(dq[p]) for p in range(len(dq))]
            for k in range(C):
                new[k] += float(tr['conv'][k])
            new[REP] -= tr['cost_trades']
        mtm = [float(x) for x in log['mtm_post'][t]]
        vm = [mtm[n] - coll[n] * cacc[n] for n in range(len(coll))]
        new[REP] += sum(vm)                        # v1: every CSA in the reporting currency
        coll = mtm
        cash = new
        date = log['dates'][t]
        for d in list(qty):
            lp = books[d]['pk_last_pay']
            q = [0.0 if int(lp[p]) <= date else qty[d][p] for p in range(len(lp))]
            if any(x != 0.0 for x in q):
                qty[d] = q
            else:
                del qty[d]
    c = log['closing']
    bal = max(1.0, max(abs(x) for x in c['cash']))
    d_cash = max(abs(cash[k] - float(c['cash'][k])) for k in range(C))
    d_units = 0.0
    for d in set(qty) | set(c['qty']):
        a = qty.get(d)
        b = c['qty'].get(d)
        n = len(a if a is not None else b)
        a = a or [0.0] * n
        b = [float(x) for x in b] if b is not None else [0.0] * n
        d_units = max(d_units, max(abs(a[p] - b[p]) for p in range(n)))
    d_coll = max(abs(coll[n] - float(c['coll'][n])) for n in range(len(coll)))
    return dict(cash_abs=d_cash, cash_rel=d_cash / bal, units_abs=d_units, coll_abs=d_coll,
                closing_cash=[float(x) for x in c['cash']])
