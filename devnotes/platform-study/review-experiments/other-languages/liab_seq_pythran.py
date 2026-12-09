# Review experiment: the liability toy's sequential loop as a Pythran kernel (ahead-of-time
# compiled NumPy-style Python).  Build:  pythran -O3 liab_seq_pythran.py
#pythran export scenario(float64[], float64[], float64[], float64[], float64[], float64[], int)
import numpy as np


def scenario(av0, guar, sc0, qx, lapse0, rate, T):
    n = av0.shape[0]
    infl = np.ones(T + 1)
    for t in range(1, T + 1):
        infl[t] = infl[t - 1] * 1.0016515813019202
    cf = np.zeros(T + 1)
    pvs = np.zeros(T + 1)
    for i in range(n):
        mort = qx[i]
        scm = sc0[i]
        pols = 1.0
        avpp = av0[i]
        g = guar[i]
        l0 = lapse0[i]
        for t in range(1, T + 1):
            r = rate[t]
            mort *= 1.001
            scm = scm - 1.0 if scm - 1.0 > 0.0 else 0.0
            sc_rate = 0.07 * scm / 84.0
            cred = r - 0.015 if r - 0.015 > g else g
            shortfall = r - cred - sc_rate
            if not shortfall > 0.0:
                shortfall = 0.0
            lr = l0 * (1.0 + 20.0 * shortfall)
            if not lr < 1.0:
                lr = 1.0
            lapse_rate = lr / 12.0
            deaths = pols * mort
            lapses = (pols - deaths) * lapse_rate
            expense = pols * 5.0 * infl[t]
            pols = pols - deaths - lapses
            avpp = avpp + avpp * cred / 12.0
            cf[t] += deaths * avpp + lapses * avpp * (1.0 - sc_rate) + expense
    disc = 1.0
    pv = 0.0
    for t in range(1, T + 1):
        disc = disc / (1.0 + rate[t] / 12.0)
        pv = pv + cf[t] * disc
        pvs[t] = pv
    return cf, pvs
