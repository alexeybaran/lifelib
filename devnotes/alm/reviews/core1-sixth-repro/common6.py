import sys, os
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
m = F.get()


def post_req(inp, pl, capg=None):
    """Independent post-trade requirement: floor + bracket of the post-trade book (numpy only)."""
    h, c = inp.held, inp.cand
    q = np.asarray(h.q, float).copy() if h is not None and h.n else np.zeros(0)
    if h is not None and h.n and len(pl.sell_units):
        key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
        for a, b, d in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq):
            q[key[(int(a), int(b))]] += d
    cq = np.zeros(c.n)
    if len(pl.buy_rows):
        np.add.at(cq, np.searchsorted(c.row, pl.buy_rows), pl.buy_units)
    S = c.dvd.shape[1] if c.n else (h.dvd.shape[1] if h is not None and h.n else 0)
    agg = []
    for k in range(S):
        if inp.buffer_mode == 'net':
            v = (float(q @ h.dvd[:, k]) if len(q) else 0.0) + float(cq @ c.dvd[:, k])
        else:
            NS = int(max(np.max(h.netting, initial=-1) if len(q) else -1, np.max(c.netting, initial=-1))) + 1
            by = np.zeros(max(NS, 1))
            if len(q):
                ok = h.netting >= 0; by += np.bincount(h.netting[ok], q[ok] * h.dvd[ok, k], minlength=len(by))
            ok = c.netting >= 0; by += np.bincount(c.netting[ok], cq[ok] * c.dvd[ok, k], minlength=len(by))
            v = float(np.minimum(by, 0).sum())
        agg.append(v)
    worst = min(agg) if agg else 0.0
    cap = inp.cap_gains if capg is None else capg
    if cap:
        worst = min(worst, 0.0)
    if inp.window is None:
        buf = max(0.0, -worst)
    else:
        cf = float(inp.window) + (float(q @ h.wcf) if len(q) else 0.0) + float(cq @ c.wcf)
        buf = max(0.0, -(cf + worst))
    liq = float((np.asarray(inp.cash, float) + np.asarray(pl.cash_delta, float)) @ np.asarray(inp.fx, float))
    return dict(floor=float(inp.floor), buf=buf, liq=liq, worst=worst, agg=agg, q=q, cq=cq)
