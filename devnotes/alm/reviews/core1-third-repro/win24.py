from common import *
P = m.Path[0]; R = P.Run[29]
for t in (23, 24):
    q = R.qty(t - 1)
    f = np.asarray(P.fxv(t))
    tot = np.zeros(12)
    for d in q:
        er = R.expected_receipts(d, t)       # [npkg, C, H] cumulative
        tot += np.einsum('p,pch,c->h', np.asarray(q[d]), er, f)
    mon = np.diff(np.concatenate([[0], tot]))
    print(t, 'monthly expected receipts of the held book, months', t+1, '..', t+12, np.round(mon).astype(int).tolist())
    print('   liability window', np.round(R.liab_window(t)).astype(int).tolist())
