"""What behavioural buckets (variant iii) cost in accuracy: grouped against per-loan rates (fused)
on the same tape; prints one JSON line.

usage: python grouping_error.py N [--rt compiled] [--banded]
Buckets (loanlib.api.buckets): prepayment by kind, term, coupon band 25bp (fixed) or margin,
reset frequency and phase (floating), age band 12 months; default by FICO band 20, LTV band
0.05, age band 12 months, IO length. Each bucket's rates are those of a balance-weighted
representative; the engine still amortises every loan on its own terms.
"""
import argparse
import json

import numpy as np

import runtime

ap = argparse.ArgumentParser()
ap.add_argument('n', type=int)
ap.add_argument('--rt', default='compiled')
ap.add_argument('--banded', action='store_true')
args = ap.parse_args()

import params as P          # noqa: E402
import pool as PL           # noqa: E402
from loanlib import api     # noqa: E402

R = runtime.Runtime(args.rt)
pool = PL.make_pool(args.n, banded=args.banded)
rep_p, gp, rep_d, gd = api.buckets(pool)
books, rows = {}, {}
for name, kw in (('fused', {}), ('grouped', {'method': 3})):
    m = R.fresh(pool, **kw)
    books[name] = m.Book.book(1)
    rows[name] = np.asarray(m.Path[1].rows())
a, b = books['fused'], books['grouped']
live = np.abs(a.V).max(axis=0) > 0
out = {'n': args.n, 'banded': args.banded, 'buckets_prepay': int(len(rep_p['bal0'])),
       'buckets_default': int(len(rep_d['bal0'])),
       'rows_rel_err': {nm: float(np.abs(rows['grouped'][k] - rows['fused'][k]).max()
                                  / np.abs(rows['fused'][k]).max())
                        for k, nm in enumerate(api.ROWS)},
       'cum_loss_rel_err': float(abs(rows['grouped'][5].sum() - rows['fused'][5].sum())
                                 / rows['fused'][5].sum()),
       'prepaid_rel_err': float(abs(rows['grouped'][2].sum() - rows['fused'][2].sum())
                                / rows['fused'][2].sum()),
       'receipts_max_abs_err': float(np.abs(b.R - a.R).max()),
       'value_max_abs_err_bp': float(1e4 * np.abs(b.V - a.V)[:, live].max()),
       'risk_max_abs_err_bp_per_bp': float(np.abs(b.K - a.K)[:, live, :].max() * 1e4),
       'risk_max_abs_bp_per_bp': float(np.abs(a.K)[:, live, :].max() * 1e4)}
print(json.dumps(out))
