"""M3: the rule with kr_rebalance='swaps'.  Path 0 run 0 month 23 in detail (what is sold, why,
the margin of the swaps, the trace, what is bought), turnover at month 23 for every rule run on
paths 0 and 9003, and IRS notional outstanding (payer / receiver, by ccy/tenor) at each month on
a few runs."""
import sys
from common import *
from model import helpers as mh

BANDS = (0, 36, 120, 10 ** 6)


def detail(R, t):
    inp = R.Decision[t].inputs()
    pl = R.decision(t)['plan']
    h, c = inp.held, inp.cand
    f = np.asarray(inp.fx)
    kr = pl.diagnostics.get('kr_rebalance', {})
    tv = pl.diagnostics['turnover']
    print(f'  turnover {tv["turnover"]:,.0f} ({tv["turnover_share"]:.2%}) sales {tv["sales"]:,.0f} purchases {tv["purchases"]:,.0f} '
          f'forced_need {tv["forced_need"]:,.0f} forced {tv["forced_sales"]:,.0f} bo bonds {tv["bidoffer_bonds"]:.1f} derivs {tv["bidoffer_derivs"]:.1f} '
          f'deriv notional traded {tv["deriv_notional_traded"]:,.0f}')
    print('  kr_rebalance', {k: (round(v) if isinstance(v, float) else v) for k, v in kr.items()})
    key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
    sold = {}
    for co, ro, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
        i = key[(int(co), int(ro))]
        if h.deriv[i]:
            print(f'    SOLD deriv cohort {int(co)} row {int(ro)} units {u:,.1f} notional {u * h.notional[i]:,.0f}')
            continue
        v = float(u * abs(h.vcash[i]) * f[h.ccy[i]])
        k = (int(co), str(h.rating[i]), int(h.tenor[i]) if hasattr(h, 'tenor') else -1, int(h.ccy[i]))
        sold[k] = sold.get(k, 0.0) + v
    for k, v in sorted(sold.items(), key=lambda x: -x[1])[:12]:
        print(f'    sold cohort {k[0]} rating {k[1]} tenor {k[2]}m ccy {k[3]}: {v:,.0f}')
    pos = {int(r): i for i, r in enumerate(c.row)}
    bought = {}
    for row, u in zip(pl.buy_rows, pl.buy_units):
        i = pos[int(row)]
        if c.deriv[i]:
            pay = R.Decision[t].pool().contracts[int(row)] if hasattr(R.Decision[t], 'pool') else {}
            print(f'    BOUGHT deriv row {int(row)} {pay.get("label", "")} units {u:,.1f} notional {u * c.notional[i]:,.0f} tenor {int(c.tenor[i])}m '
                  f'stressed change {np.round(u * c.dvd[i], 0)} cost_deriv {u * c.cost_deriv[i]:.2f}')
            continue
        v = float(u * abs(c.vcash[i]) * f[c.ccy[i]])
        k = (str(c.rating[i]), int(c.tenor[i]), int(c.ccy[i]))
        bought[k] = bought.get(k, 0.0) + v
    for k, v in sorted(bought.items(), key=lambda x: -x[1])[:12]:
        print(f'    bought rating {k[0]} tenor {k[1]}m ccy {k[2]}: {v:,.0f}')
    for step in pl.diagnostics.get('trace', []):
        print(f'    trace {step[0]!r}: cash {np.round(np.asarray(step[1], float))} target {np.round(np.asarray(step[2], float))}')
    print(f'  buffer pre {R.buffer_on(t, False):,.0f} buffer_after {R.buffer_after(t):,.0f} floor {R.cash_floor(t):,.0f} '
          f'liq pre {R.liquidity_pre(t):,.0f} liq after {float(mh.liquidity(R.cash(t), R.Path.fxv(t) if hasattr(R, "Path") else inp.fx, 0, R.param("fx_cost"))):,.0f}')


def irs_outstanding(R, t):
    q = R.qty(t)
    out = {}
    for d, u in q.items():
        b = R.cohort(d)
        con = getattr(b, 'contracts', [])
        for p in np.nonzero(np.asarray(u))[0]:
            if p >= len(con):
                continue
            cc = con[p]
            if cc.get('type') != 'IRS':
                continue
            lab = cc.get('label', '')
            k = ('payer' if cc.get('payer') else 'receiver', cc.get('ccy'), lab.split()[-1])
            nom = float(u[p]) * float(cc.get('nominal', 1.0))
            out[k] = out.get(k, 0.0) + nom
    return out


if __name__ == '__main__':
    P = m.Path[0]
    for t in (11, 23):
        print(f'=== path 0 run 0 month {t}')
        detail(P.Run[0], t)
    for s in (0, 9003):
        for r in (0, 1, 9, 12, 13, 15, 19, 24, 26, 29, 31, 32, 39, 41, 43, 22):
            R = m.Path[s].Run[r]
            if not R.is_decision(23):
                continue
            pl = R.decision(23)['plan']
            tv = pl.diagnostics['turnover']
            kr = pl.diagnostics.get('kr_rebalance', {})
            print(f's={s} r={r:2d} {pl.method:5s} m23 turnover {tv["turnover_share"]:6.2%} sales {tv["sales"]:9,.0f} purch {tv["purchases"]:9,.0f} '
                  f'kr mode {kr.get("mode")} swap_notional {kr.get("swap_notional", 0):9,.0f} margin_sales {kr.get("margin_sales", 0):8,.0f} '
                  f'kr bond_sales {kr.get("bond_sales", 0):8,.0f}', flush=True)
    for s, r in ((0, 0), (9003, 0), (0, 29), (0, 4), (0, 12)):
        R = m.Path[s].Run[r]
        print(f'=== IRS outstanding (nominal x units) path {s} run {r}')
        for t in range(R.v0(), R.last() + 1, 1):
            o = irs_outstanding(R, t)
            if R.is_decision(t) or t in (R.v0(), R.last()):
                print(f'  t{t:2d}', {k: round(v) for k, v in sorted(o.items())}, flush=True)
