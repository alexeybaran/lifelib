"""F1 with packages: does funding after a decision account for the stressed change of the
derivative part of the packages it sells?  Reviewer variants 41-44 (my_fixture.py)."""
from my_fixture import *
from model import helpers as mh
import scan4helpers as H

m = get()
for s in (0, 9003, 9004):
    P = m.Path[s]
    for r in (45, 46, 47, 55, 56, 57):
        R = P.Run[r]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            try:
                pl = R.plan(t)
            except Exception as e:
                print(s, r, t, 'ERROR', repr(e)[:300], flush=True)
                break
            liq = float(mh.liquidity(R.cash(t), P.fxv(t), 0, R.param('fx_cost')))
            need = R.cash_floor(t) + R.buffer_after(t)
            short = need - liq
            rl = H.relief_left(R, P, t) if short > 1e-6 * need else (0, 0)
            fam = {}
            for c, rr, dq in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq):
                f = R.cohort(int(c)).pk_family[int(rr)]
                fam[f] = fam.get(f, 0) + float(dq)
            print(s, r, t, pl.method, pl.status,
                  f'need={need:,.0f} liq={liq:,.0f} short={short:,.0f} floor_gap={R.floor_gap(t):,.0f} '
                  f'pre_buf={R.decision(t)["buffer"]:,.0f} post_buf={R.buffer_after(t):,.0f} '
                  f'relief_left={rl[0]:,.0f} free_val={rl[1]:,.0f}',
                  {k: round(v) for k, v in fam.items()}, pl.diagnostics.get('funding'), flush=True)
