"""Independent replay: plain Python loops, no modelx, no kernel, no numpy algebra on the model's
intermediate Cells.  From the trade log (contract flows as prepared arrays, path fixings,
cash rates, liability payments, every trade with the leg values used as prices, the costs,
and the post-trade netting-set MTM as a valuation input) it rebuilds each leg's cash flows
with its own loop (fixed amounts; floating = (fixing + spread) x accrual x nominal from the
path's fixing table), rolls cash by currency, units and collateral month by month in the
model's stated order, and returns the closing state."""
import math


def leg_flows(b, fixings, base):
    """{leg: {month: amount}} per unit of leg."""
    out = {}
    lo = b["lg_lo"]
    for l in range(len(lo) - 1):
        fl = {}
        for q in range(int(lo[l]), int(lo[l + 1])):
            m = int(b["cf_month"][q])
            if int(b["cf_kind"][q]) == 0:
                a = float(b["cf_amt"][q])
            else:
                k = int(b["cf_fix"][q]) - base
                row = fixings[int(b["lg_index"][l])]
                if k >= len(row) or math.isnan(float(row[k])):
                    continue          # fixed after the path's end: paid after the horizon
                F = float(row[k])
                a = (float(b["cf_gear"][q]) * F + float(b["cf_spr"][q])) * float(b["cf_acc"][q]) * float(b["cf_nom"][q])
            fl[m] = fl.get(m, 0.0) + a
        out[l] = fl
    return out


def pkg_of_leg(b):
    res = []
    lo = b["pk_lo"]
    for p in range(len(lo) - 1):
        for e in range(int(lo[p]), int(lo[p + 1])):
            res.append((p, float(b["pk_ratio"][e])))
    return res


def replay(log):
    T = log["T"]
    base = log["fix_base"]
    flows = {d: leg_flows(b, log["fixings"], base) for d, b in log["books"].items()}
    lp = {d: pkg_of_leg(b) for d, b in log["books"].items()}
    units = {d: [float(x) for x in u] for d, u in log["opening_qty"].items()}
    cash = [float(log["cash0"][0]), float(log["cash0"][1])]
    coll = [float(x) for x in log["coll0"]]
    for t in range(T):
        acc = log["acc"][t]
        cash = [cash[0] * acc[0], cash[1] * acc[1]]
        coll_pre = [c * acc[0] for c in coll]
        for d, u in units.items():
            b = log["books"][d]
            for l, (p, r) in enumerate(lp[d]):
                a = flows[d][l].get(t, 0.0)
                if a and u[p]:
                    cash[int(b["lg_ccy"][l])] += u[p] * r * a
        cash[0] -= log["liab"][t]
        tr = log["trades"].get(t)
        if tr:
            for d, dq in tr["dq"].items():
                b = log["books"][d]
                if d not in units:
                    units[d] = [0.0] * len(dq)
                for l, (p, r) in enumerate(lp[d]):
                    if dq[p]:
                        cash[int(b["lg_ccy"][l])] -= float(dq[p]) * r * float(tr["lv"][d][l])
                for p in range(len(dq)):
                    units[d][p] += float(dq[p])
            cash[0] -= tr["cost_nonfx"]
        # sweep EUR to USD at the value-today rate with the proportional cost
        eur = cash[1]
        usd = eur * log["fxv"][t]
        cash[0] += usd - abs(usd) * log["fx_cost"]
        cash[1] = 0.0
        # variation margin: collateral set to the post-trade MTM
        for ns in range(len(coll)):
            new = float(log["mtm"][t][ns])
            cash[0] += new - coll_pre[ns]
            coll[ns] = new
        # matured packages leave
        for d in list(units):
            last = log["books"][d]["pk_last_pay"]
            for p in range(len(units[d])):
                if int(last[p]) <= log["as_of"][t]:
                    units[d][p] = 0.0
            if not any(units[d]):
                del units[d]
    return cash, units, coll


def compare(log, scale):
    cash, units, coll = replay(log)
    cl = log["closing"]
    e_cash = max(abs(cash[c] - float(cl["cash"][c])) for c in range(2)) / scale
    e_units = 0.0
    for d in set(units) | set(cl["qty"]):
        a = units.get(d, [0.0] * len(cl["qty"].get(d, [])))
        b = cl["qty"].get(d, [0.0] * len(a))
        for x, y in zip(a, b):
            e_units = max(e_units, abs(x - float(y)) / max(abs(float(y)), 1.0))
    e_coll = max(abs(coll[i] - float(cl["coll"][i])) for i in range(len(coll))) / scale
    return dict(cash_rel=e_cash, units_rel=e_units, coll_rel=e_coll, replay_cash=cash,
                model_cash=[float(x) for x in cl["cash"]], ok=max(e_cash, e_units, e_coll) < 1e-9)
