"""The library alone (no modelx): one JSON line per entry point, 10,000 loans by default.

usage: python kbench.py [N] [--threads 1] [--repeats 7] [--v 60]
Times (min / median of the repeats, fresh outputs each call): the path run (states saved at the
30 dates) and the six views of a valuation date from the states at v, for the fused entry point,
rate tables per loan (fill + engine), tables per chunk, buckets; and the bytes of the rate
tables each one materialises.
"""
import argparse
import json
import statistics
import time

import env

env.use_lib(True)

import numpy as np          # noqa: E402
import market as M          # noqa: E402
import params as P          # noqa: E402
import pool as PL           # noqa: E402
from loanlib import api     # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('n', type=int, nargs='?', default=10000)
ap.add_argument('--threads', type=int, default=1)
ap.add_argument('--repeats', type=int, default=7)
ap.add_argument('--v', type=int, default=60)
ap.add_argument('--chunk', type=int, default=256)
args = ap.parse_args()

pool = PL.make_pool(args.n)
lnp = M.curves(1)
cp = np.array([P.PREPAY[k] for k in P.PREPAY_ORDER])
cd = np.array([P.DEFAULT[k] for k in P.DEFAULT_ORDER])
cs = np.array([P.SEVERITY[k] for k in P.SEVERITY_ORDER])
mr, idx, _ = M.view(lnp, -1)
mr1, idx1 = mr[None, :].copy(), idx[None, :].copy()
lag, th, ch = P.LAG, args.threads, args.chunk
st0 = api.fresh_state(pool, lag)
_, est, bst = api.project_fused(pool, 0, st0, mr1, idx1, cp, cd, cs, lag, save_v=P.VDATES)
q = P.VDATES.index(args.v)
live = np.nonzero((est[:, q, 0] > 0) | (np.abs(est[:, q, 2:]).sum(axis=1) > 0))[0]
sub, stv = api.take(pool, live), api.state_at(est, bst, q, live)
views = M.date_views(lnp, args.v)
mrv, idxv = np.ascontiguousarray(views[:, 0]), np.ascontiguousarray(views[:, 1])
rep_p, gp, rep_d, gd = api.buckets(pool)
Gp = len(rep_p['bal0'])
cum_g = np.bincount(gp, weights=pool['bal0'] * bst[:, q], minlength=Gp) / np.bincount(
    gp, weights=pool['bal0'], minlength=Gp)
rate_g = api.bucket_rate(gp, Gp, est[:, q, 0], est[:, q, 1])
sev = api.severity(pool, cs)
keep = {}


def grouped(T, v0, st, mrx, idxx, gpx, gdx, rate, cum, sevx, save):
    smm, mdr, b = api.grouped_tables(rep_p, rep_d, v0, rate, cum, mrx, idxx, cp, cd, lag, save)
    keep['bytes'] = smm.nbytes + mdr.nbytes
    return api.project_tables(T, v0, st, idxx, smm, mdr, sevx, lag, gpx, None, gdx, None,
                              save_v=save, chunk=ch, threads=th)


def split(T, v0, st, mrx, idxx, save):
    k = {}
    r = api.project_split(T, v0, st, mrx, idxx, cp, cd, cs, lag, save_v=save, chunk=ch,
                          threads=th, keep=k)
    keep['bytes'] = k['smm'].nbytes + k['mdr'].nbytes
    return r


CASES = {
    'fused': (lambda: api.project_fused(pool, 0, st0, mr1, idx1, cp, cd, cs, lag, save_v=P.VDATES,
                                        chunk=ch, threads=th),
              lambda: api.project_fused(sub, args.v, stv, mrv, idxv, cp, cd, cs, lag, chunk=ch,
                                        threads=th), lambda nv, n: 0),
    'tables': (lambda: split(pool, 0, st0, mr1, idx1, P.VDATES),
               lambda: split(sub, args.v, stv, mrv, idxv, ()), None),
    'chunked': (lambda: api.project_chunked(pool, 0, st0, mr1, idx1, cp, cd, cs, lag,
                                            save_v=P.VDATES, chunk=ch, threads=th),
                lambda: api.project_chunked(sub, args.v, stv, mrv, idxv, cp, cd, cs, lag,
                                            chunk=ch, threads=th),
                lambda nv, n: min(th, -(-n // ch)) * min(ch, n) * (nv + 1) * P.NW * 8),
    'grouped': (lambda: grouped(pool, 0, st0, mr1, idx1, gp, gd, rep_p['cpn0'], np.zeros(Gp), sev,
                                P.VDATES),
                lambda: grouped(sub, args.v, stv, mrv, idxv, gp[live], gd[live], rate_g, cum_g,
                                sev[live], ()), None),
}
for name, (fp, fd, mem) in CASES.items():
    for what, f, nv, n in (('path', fp, 1, args.n), ('date', fd, 6, len(live))):
        f()
        walls = []
        for _ in range(args.repeats):
            t0 = time.perf_counter()
            f()
            walls.append(time.perf_counter() - t0)
        b = keep.pop('bytes', None) if mem is None else mem(nv, n)
        print(json.dumps({'kernel': name, 'what': what, 'n': args.n, 'live': int(n),
                          'views': nv, 'threads': th, 'chunk': ch, 'tag': env.TAG,
                          'wall_min': min(walls), 'wall_med': statistics.median(walls),
                          'table_mb': b / 2**20, 'buckets': [Gp, len(rep_d['bal0'])],
                          'peak_rss': env.peak_rss_mb(), 'load': env.load()[0]}), flush=True)
