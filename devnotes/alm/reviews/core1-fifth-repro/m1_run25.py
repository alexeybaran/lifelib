import sys
sys.path.insert(0, '/home/user/alm_build/rev5-scratch')
from common5 import *
from almcore.portfoliolib import decision as dec
for s in (0, 9003):
    for r in (25, 66):
        R = m.Path[s].Run[r]
        for t in (11, 23):
            pl = R.decision(t)['plan']
            inp = R.Decision[t].inputs()
            hq, cq = dec.post_units(inp, pl)
            c = inp.cand
            bought = np.zeros(c.n); np.add.at(bought, np.searchsorted(c.row, pl.buy_rows), pl.buy_units)
            gains = np.round([float(bought @ c.dvd[:, k]) for k in range(c.dvd.shape[1])])
            grp = {}
            for n, side, v in pl.diagnostics.get('relaxation', []):
                g = n.split('[')[0]; grp[g] = round(grp.get(g, 0.0) + v)
            tv = pl.diagnostics['turnover']
            print(s, r, t, pl.status, 'relax', grp, 'bought-deriv notional', round(float(bought[c.deriv] @ c.notional[c.deriv])),
                  'gains', gains, 'bo', round(tv['bidoffer_bonds'], 1), round(tv['bidoffer_derivs'], 1), 'turnover', round(tv['turnover']),
                  'buffer_after', round(pl.diagnostics.get('buffer_after', np.nan)), 'floor_gap', round(R.floor_gap(t)),
                  'clip-info', pl.diagnostics.get('relaxed_clip', {}).get('floor_gap_counting'), flush=True)
