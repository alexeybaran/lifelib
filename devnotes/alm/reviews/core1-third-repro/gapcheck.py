from common import *
for s, r, t in [(9003, 27, 23), (9003, 28, 23), (9004, 27, 23), (9004, 28, 23)]:
    P = m.Path[s]; R = P.Run[r]
    q = R.qty(t); en = R.enc(t)
    free_val = 0.0; n = 0
    for d, u in q.items():
        fr = np.maximum(np.asarray(u, float) - (en[d] if d in en else 0.0), 0)
        pvc = np.asarray(R.val(d, t).pvc)
        ok = (fr > 1e-9) & (pvc > 0)
        free_val += float(fr[ok] @ pvc[ok]); n += int(ok.sum())
    print(s, r, t, R.plan(t).method, 'gap', R.decision(t)['plan'].diagnostics['floor_gap'], 'free cash-instrument value left', round(free_val, 2), 'units', n)
