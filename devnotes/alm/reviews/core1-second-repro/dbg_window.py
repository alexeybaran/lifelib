from common import *
P = m.Path[0]; R = P.Run[0]
for t in (23, 24, 25, 29, 30):
    H = 12; q = R.qty(t); f = P.fxv(t)
    real = np.zeros(H); exp_ = np.zeros(H)
    for d, u in q.items():
        b = R.cohort(d); Rr = R.cohort_R(d)
        for h in range(H):
            mo = t + 1 + h
            if mo < Rr.shape[1]:
                lu = b.leg_units(u) * Rr[:, mo] * (~b.book.lg_deriv)
                real[h] += float(np.bincount(b.lg_ccy, weights=lu, minlength=len(f)) @ f)
        cum = np.einsum('p,pch,c->h', u, R.expected_receipts(d, t), f)
        exp_ += np.diff(np.concatenate([[0.0], cum]))
    c = R.floor_close(t); fl = P.Liabilities.expected_flows(c)
    lexp = np.array([fl[k] if 0 <= k < len(fl) else 0.0 for k in range(t - c, t - c + H)])
    print(t, 'exp-real', np.round(exp_ - real, 1))
    print(t, 'cf+lexp-exp', np.round(R.buffer_cf(t, True) + lexp - exp_, 3))
