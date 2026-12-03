"""D: near-identical switches (same issuer, remaining term within 12 months, sold and bought in
one decision) and one-year round trips (sold at 23 what decision 11 bought), with the bid-offer
they cost, on the runs the scan flags."""
from common import *
for s, r, t in ((0, 0, 23), (1, 15, 23), (0, 15, 23), (1, 22, 23), (1, 10, 23), (0, 10, 23), (1, 37, 11), (0, 21, 11), (0, 30, 23)):
    R = m.Path[s].Run[r]
    pl = R.decision(t)['plan']
    inp = R.Decision[t].inputs(); h, c = inp.held, inp.cand; f = np.asarray(inp.fx)
    key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
    sold = []
    for co, ro, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
        i = key[(int(co), int(ro))]
        if h.deriv[i]:
            continue
        sold.append((str(h.issuer_name[i]), int(h.tenor[i]), float(u * abs(h.vcash[i]) * f[h.ccy[i]]), int(co), float(u * h.cost_cash[i])))
    pos = {int(x): i for i, x in enumerate(c.row)}
    bought = []
    for row, u in zip(pl.buy_rows, pl.buy_units):
        i = pos[int(row)]
        if c.deriv[i]:
            continue
        bought.append((str(c.issuer_name[i]), int(c.tenor[i]), float(u * abs(c.vcash[i]) * f[c.ccy[i]]), float(u * c.cost_cash[i])))
    near = 0.0; near_bo = 0.0; ex = []
    bl = [list(b) for b in bought]
    for nm, ten, v, co, bo in sold:
        for b in bl:
            if b[0] == nm and abs(b[1] - ten) <= 12 and b[2] > 0 and v > 0:
                x = min(v, b[2]); near += x; b[2] -= x
                near_bo += bo * x / v + b[3] * x / (b[2] + x)
                v -= x
                ex.append((nm, ten, b[1], round(x)))
    rt = sum(v for nm, ten, v, co, bo in sold if co == t - 11 and t >= 23)
    tv = pl.diagnostics['turnover']
    print(f's={s} r={r} t={t} {pl.method}: sales {tv["sales"]:,.0f} purchases {tv["purchases"]:,.0f} turnover {tv["turnover_share"]:.1%} '
          f'| near-identical switch (same issuer, term within 12m) {near:,.0f} (bid-offer ~{near_bo:,.0f}) | sold what decision t-12 bought {rt:,.0f} '
          f'| bid-offer paid {tv["bidoffer_bonds"]:,.0f}; examples {ex[:4]}')
