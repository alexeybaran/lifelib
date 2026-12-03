from common import *
import model.helpers as mh
for s, r, t in [(0, 0, 23), (0, 1, 23), (0, 5, 23), (9003, 27, 23), (0, 15, 11)]:
    P = m.Path[s]; R = P.Run[r]
    f = np.asarray(P.fxv(t))
    q = R.qty(t - 1)
    pos = sum(float(np.asarray(q[d]) @ np.asarray(R.val(d, t).pv)) for d in q)
    pos_c = sum(float(np.asarray(q[d]) @ np.asarray(R.val(d, t).pvc)) for d in q)
    pos_d = sum(float(np.asarray(q[d]) @ np.asarray(R.val(d, t).pvd)) for d in q)
    cash = float(np.asarray(R.cash_pre(t)) @ f)
    coll = float((np.asarray(R.coll_pre(t)) @ f).sum())
    mine = pos + cash - coll
    # after trades: value(t) + costs
    pl = R.plan(t)
    tr = R.trades(t)
    costs = float(np.asarray(tr['cost']) @ f) + float(np.asarray(tr['haircut']) @ f) + R.sweep(t)[1]
    conv, fxc = mh.plan_fx(pl, len(f), f)
    print(f"s={s} r={r} t={t}: positions {pos:,.2f} (cash instr {pos_c:,.2f}, deriv MTM {pos_d:,.2f}) + cash_pre {cash:,.2f} - coll held {coll:,.2f} = {mine:,.2f}; "
          f"model operating_base {R.operating_base(t):,.2f}; floor {R.cash_floor(t):,.2f} = 2% x {R.cash_floor(t)/0.02:,.2f}; value after month {R.value(t):,.2f}; "
          f"diff pre-post {mine - R.value(t):,.2f}; trade costs+haircut+sweep {costs:,.2f} + plan fx cost {fxc:,.2f}; mandate base (excl. deriv, coll) n/a")
