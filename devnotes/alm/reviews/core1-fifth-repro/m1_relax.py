"""M1: the 90% variant of run 25 at month 23 (path 0) under relaxed_purchase_gains count/clip and
bid-offer multipliers 0/1/5/20/1000: relaxation by group, derivative trades, purchased gains,
bid-offer, turnover; whether the plan moves with the multiplier."""
from dataclasses import replace
from common import *
from almcore.portfoliolib import StrategySpec, strategy as pfs
from almcore.portfoliolib import decision as dec
import hashlib

R = m.Path[0].Run[25]
inp0 = R.Decision[23].inputs()
base = replace(inp0, floor=0.9 * R.value_pre(23))
print('floor', 0.9 * R.value_pre(23), 'purchase_gains default', inp0.purchase_gains)


def summ(inp, pl):
    hq, cq = dec.post_units(inp, pl)
    c, h = inp.cand, inp.held
    bought = np.zeros(c.n)
    pos = np.searchsorted(c.row, pl.buy_rows)
    np.add.at(bought, pos, pl.buy_units)
    gains = [float(bought @ c.dvd[:, k]) for k in range(c.dvd.shape[1])]
    der = np.asarray(c.deriv, bool)
    held_d = np.asarray(h.deriv, bool)
    dn_b = float(bought[der] @ c.notional[der])
    sold = np.asarray(pl.diagnostics.get('sold', np.zeros(h.n)), float) if h.n else np.zeros(0)
    rel = pl.diagnostics.get('relaxation', [])
    grp = {}
    for n, side, v in rel:
        g = n.split('[')[0]
        grp[g] = grp.get(g, 0.0) + v
    tv = pl.diagnostics['turnover']
    key = hashlib.sha1(np.round(np.concatenate([np.asarray(pl.buy_rows, float), np.asarray(pl.buy_units, float),
                                                np.asarray(pl.sell_units, float)]), 6).tobytes()).hexdigest()[:10]
    return dict(status=pl.status, gains=np.round(gains), dn_bought=dn_b, relax=grp,
                short=sum(v for n, _, v in rel if n.startswith('mincash')),
                kr=sum(v for n, _, v in rel if n.startswith('kr[')),
                bo=(round(tv['bidoffer_bonds'], 1), round(tv['bidoffer_derivs'], 1)), turnover=round(tv['turnover']),
                sales=round(tv['sales']), purchases=round(tv['purchases']), dn_traded=round(tv['deriv_notional_traded']),
                floor_gap=pl.diagnostics.get('floor_gap'), clipinfo=pl.diagnostics.get('relaxed_clip', {}).get('floor_gap_counting'),
                obj=pl.objective, plan=key)

for how in ('count', 'clip'):
    for mult in (0.0, 1.0, 5.0, 20.0, 1000.0):
        sp = pfs.make(StrategySpec('mandate', (('operating_cash', 0.70), ('relaxed_purchase_gains', how),
                                               ('bidoffer_mult', mult))), m.Strategy.defaults)
        pl = sp.decide(base)
        d = summ(base, pl)
        print(how, mult, {k: (round(v) if isinstance(v, float) else v) for k, v in d.items() if k != 'relax'}, flush=True)
        print('     relax by group', {k: round(v) for k, v in d['relax'].items()}, flush=True)
# directly: decide with purchase_gains=False (what clip does) and compare with clip result
sp = pfs.make(StrategySpec('mandate', (('operating_cash', 0.70),)), m.Strategy.defaults)
pl = sp.decide(replace(base, purchase_gains=False))
print('direct purchase_gains=False', {k: v for k, v in summ(base, pl).items() if k != 'relax'})
