"""E: the infeasible 90% variant of run 25 at month 23 (path 0).  Which rows are relaxed, by how
much, what derivatives are bought, and how much of the measured violation the derivative
purchases remove (the buffer's purchased gains) -- multiplier 0 / 1 / 5 / 1000, clip on/off,
and the derivatives forbidden."""
from dataclasses import replace
from common import *
from almcore.portfoliolib import StrategySpec, strategy as pfs
from almcore.portfoliolib import decision as dec

R = m.Path[0].Run[25]
D = R.Decision[23]
inp0 = D.inputs()
base = replace(inp0, floor=0.9 * R.value_pre(23))
f = np.asarray(inp0.fx, float)


def run(label, inp, extra=()):
    sp = pfs.make(StrategySpec('mandate', (('operating_cash', 0.70),) + tuple(extra)), m.Strategy.defaults)
    pl = sp.decide(inp)
    hq, cq = dec.post_units(inp, pl)
    c = inp.cand
    bought = np.zeros(c.n)
    pos = np.searchsorted(c.row, pl.buy_rows)
    for p_, u_ in zip(pos, pl.buy_units):
        bought[p_] += u_
    dn = float(bought @ c.notional)
    der = c.deriv
    gains = [float(cq @ c.dvd[:, k]) for k in range(c.dvd.shape[1])]
    tv = pl.diagnostics.get('turnover', {})
    soft = pl.diagnostics.get('soft')
    viol = pl.diagnostics.get('violations') or pl.diagnostics.get('relaxed') or None
    print(f'{label:34s} status={pl.status} deriv notional bought={dn:,.0f} '
          f'deriv bought units={bought[der].sum():,.0f} stressed change of bought={np.round(gains)} '
          f'bidoffer bonds/derivs={tv.get("bidoffer_bonds", 0):,.1f}/{tv.get("bidoffer_derivs", 0):,.1f} '
          f'turnover={tv.get("turnover", 0):,.0f} sales={tv.get("sales", 0):,.0f} purchases={tv.get("purchases", 0):,.0f} '
          f'buffer_after={pl.diagnostics.get("buffer_after")} liq_after={pl.diagnostics.get("liquidity_after")} '
          f'floor_gap={pl.diagnostics.get("floor_gap")}')
    keys = [k for k in pl.diagnostics if k not in ('trace', 'sold', 'buy_keys', 'turnover')]
    print('     diag keys:', keys)
    for k in ('violations', 'relaxed', 'viol', 'binding'):
        if k in pl.diagnostics:
            print('     ', k, str(pl.diagnostics[k])[:600])
    return pl


print('floor 90%:', 0.9 * R.value_pre(23), 'value_pre', R.value_pre(23))
for mult in (0.0, 1.0, 5.0, 1000.0):
    run(f'mult {mult}', base, (('bidoffer_mult', mult),))
run('clip (purchase_gains=False)', replace(base, purchase_gains=False))
run('no derivatives allowed', base, (('allow_derivatives', False),))
print('--- feasible: actual run 25 decision (70%) and run 1')
run('run 25 actual 70%', inp0)
