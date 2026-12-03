"""Independent 12-month window for a decision's POST-trade book: realised per-leg receipts
(cohort_R: the scheduled cash flows on the path) of the non-derivative legs of the units held
after the decision, months t+1..t+12, at fx(t); minus the liability payments actually made
in t+1..t+12.  Compared with the rule's post-trade bracket and the model's buffer_after."""
from common import *
import sys
for s, r, t in [(0, 0, 11), (0, 0, 23), (0, 29, 23), (9003, 0, 23), (0, 12, 23), (0, 1, 23), (9003, 30, 23)]:
    P = m.Path[s]; R = P.Run[r]
    q = R.qty(t)
    f = np.asarray(P.fxv(t))
    rec = 0.0
    rec_deriv = 0.0
    for d, u in q.items():
        att = R.cohort(d); b = att.book
        if getattr(b, 'kind', 'legs') == 'flows':
            print('  flows cohort', d, 'units', np.round(np.asarray(u, float)[np.asarray(u)!=0], 1))
        Rr = np.asarray(R.cohort_R(d))
        lu = b.leg_units(np.asarray(u, float))
        w = Rr[:, t + 1:t + 13].sum(axis=1) * lu          # local, per leg
        cash_leg = ~b.lg_deriv
        rec += float(np.bincount(att.lg_ccy[cash_leg], w[cash_leg], minlength=len(f)) @ f)
        rec_deriv += float(np.bincount(att.lg_ccy[~cash_leg], w[~cash_leg], minlength=len(f)) @ f)
    liab = sum(float(np.asarray(P.liab_payment(t + h)) @ f) for h in range(1, 13) if t + h <= 35)
    W = rec - liab
    sd = R.stress_dmtm(t, True)
    worst = float(sd.sum(axis=1).min())
    br = max(0.0, -(W + worst))
    dp = R.decision(t)['plan']
    print(f's={s} r={r} t={t} {dp.method}: receipts(cash legs)={rec:,.1f} [deriv legs {rec_deriv:,.1f}] liab={liab:,.1f} '
          f'W={W:,.1f}  model buffer_cf(after).sum={float(R.buffer_cf(t, True).sum()):,.1f}  worst={worst:,.1f} '
          f'bracket_ind={br:,.1f} model_buffer_after={R.buffer_after(t):,.1f} strategy={dp.diagnostics.get("buffer_after")}')
