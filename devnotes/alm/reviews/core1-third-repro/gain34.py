from common import *
P = m.Path[0]
for r in (34, 0):
    R = P.Run[r]
    for t in (11, 23):
        cf = float(R.buffer_cf(t, False).sum()); sd = R.stress_dmtm(t).sum(axis=1)
        print(r, t, 'cf', round(cf, 2), 'stress', np.round(sd, 2), 'hand bracket', round(max(0, -(cf + sd.min())), 2), 'capped', round(max(0, -(cf + min(0, sd.min()))), 2), 'model', round(R.buffer(t), 2), 'floor', round(R.cash_floor(t), 2))
