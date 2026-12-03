from common import *
import sys
s, r = int(sys.argv[1]), int(sys.argv[2])
P = m.Path[s]; R = P.Run[r]
for t in range(20, 36):
    f = np.asarray(P.fxv(t))
    lw = R.liab_window(t)
    print(f"t={t} {R.plan(t).method:9s} liab_pay={float(np.asarray(P.liab_payment(t))@f):10,.0f} receipts={float(np.asarray(R.receipts(t))@f):9,.0f} liq_pre={R.liquidity_pre(t):10,.0f} floor={R.cash_floor(t):8,.0f} "
          f"tgt_buf={R.target_buffer(t) if R.param('between')=='reinvest' else float('nan'):10,.0f} buf_after={R.buffer_after(t):10,.0f} cf_sum={float(R.buffer_cf(t, False).sum()):10,.0f} liab_win={lw.sum():10,.0f} lw[0:3]={np.round(lw[:3])} liq_after={float(np.asarray(R.cash(t))@f):10,.0f}")
