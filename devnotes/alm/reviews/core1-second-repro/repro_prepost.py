"""Default buffer_method='cashflow': the decision gets a FIXED buffer computed on the positions
held BEFORE the decision (Decision.stresses() is empty unless 'stress'), so derivatives the
decision buys and sales it makes do not enter the buffer it must leave.  Compare the decision's
buffer with the same rule on the post-decision positions, and the liquidity after."""
from common import *
for s in (0, 9001, F.STRESS_DEC_ID):
    P = m.Path[s]
    for r in (0, 1, 29, 30):
        R = P.Run[r]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t): continue
            dec_ = R.decision(t)
            pl = dec_['plan']
            pre = dec_['buffer']
            post = R.buffer_after(t)
            fl = R.cash_floor(t)
            liq = float(R.cash(t) @ P.fxv(t))
            sp = R.stress_dmtm(t, False).sum(axis=1).min()
            sa = R.stress_dmtm(t, True).sum(axis=1).min()
            nb = len(pl.buy_rows)
            pool = R.Decision[t].pool()
            nd = int(sum(pool.book.pk_has_deriv[x] for x in pl.buy_rows if x < pool.npkg))
            print(f's={s} r={r} t={t} method={pl.method} buys={nb} (with deriv legs {nd}) '
                  f'buffer_pre={pre:,.0f} buffer_post={post:,.0f} worst_stress pre={sp:,.0f} post={sa:,.0f} '
                  f'floor={fl:,.0f} liq_after={liq:,.0f} liq-(floor+post)={liq-fl-post:,.0f} gap_diag={pl.diagnostics.get("floor_gap")}')
