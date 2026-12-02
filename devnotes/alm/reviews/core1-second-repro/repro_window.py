"""Independent check of the buffer window alignment: on path 0 (deterministic forward path)
the expected asset receipts of the window after close t must equal the realised receipts of
months t+1..t+12 of the units held after t (non-derivative legs), and the liability part the
liability payments of those months."""
from common import *
P = m.Path[0]
for r in (0, 5, 29):
    R = P.Run[r]
    for t in (5, 11, 17, 23, 24, 30):
        if t > R.last(): continue
        H = R.param('buffer_months')
        q = R.qty(t)
        f = P.fxv(t)
        # realised receipts of the held units (cash legs only) months t+1..t+H, at fx(t)
        real = np.zeros(H)
        for d, u in q.items():
            b = R.cohort(d)
            Rr = R.cohort_R(d)
            dv = R.deriv_cohort(d)
            for h in range(H):
                mo = t + 1 + h
                if mo >= Rr.shape[1]: continue
                lu = b.leg_units(u) * Rr[:, mo]
                if b.book.kind == 'legs':
                    lu = lu * (~b.book.lg_deriv)
                real[h] += float(np.bincount(b.lg_ccy, weights=lu, minlength=len(f)) @ f)
        cf = R.buffer_cf(t, True)
        c = R.floor_close(t)
        liab = np.array([float(P.liab_payment(t + 1 + h)[R.REP]) for h in range(H)])
        rec_model = cf + np.array([0.0]*H)  # rec - liab
        # recover the model's receipts part: cf + liab_expected
        fl = P.Liabilities.expected_flows(c)
        lexp = np.array([fl[k] if 0 <= k < len(fl) else 0.0 for k in range(t - c, t - c + H)])
        rec = cf + lexp
        print(f'r={r} t={t} c={c} max|rec-real|={np.abs(rec-real).max():.3e} (sum real {real.sum():.4e}) '
              f'max|liab_exp-liab_actual| (months<=T-1)={np.abs((lexp-liab)[:max(0,R.last()-t)]).max() if R.last()-t>0 else 0:.3e} '
              f'shift+1={np.abs(rec[1:]-real[:-1]).max():.2e}')
