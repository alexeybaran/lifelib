"""Micro-profile of portfoliolib.receipts_ccy on a W1-like book (scaled_book(n)): the cost of
its per-package Python haircut loop (D&D haircuts on, as FW-1 runs) vs no haircut, and a
vectorised equivalent (leg -> package map) for comparison.  No modelx model; small.
usage: ALMCORE_PURE=1 python receipts_microbench.py CORE_DIR [n]"""
import sys, time
sys.path.insert(0, sys.argv[1])
import almcore_path  # noqa
import numpy as np
from almcore import portfoliolib as pf
from model import universe as U

n = int(sys.argv[2]) if len(sys.argv) > 2 else 5000
from almcore import assetlib
sys.path.insert(0, sys.argv[1] + '/frameworks/tests')
import fw1_fixture as F
_m = F.build('matched', model_name='RMB')            # only for the set labels and the CSA table
book = assetlib.attach(U.scaled_book(n), _m.Scenarios.set_info(), _m.Universe.csas, label='w1-like')
_m.close()
print('packages', book.book.npkg, 'legs', book.book.nleg)
C = 2
months = 60
R = np.random.default_rng(0).random((book.nleg, months))     # stand-in unit receipts per leg
q = np.ones(book.npkg)
hc = np.full(book.npkg, 0.0062)                                # every package haircut (BBB yr 2)

def bench(h):
    t = time.perf_counter()
    for m in range(months):
        out = pf.receipts_ccy(book, R, q, m, C, h)
    return (time.perf_counter() - t) / months, out

t0, a0 = bench(None)
t1, a1 = bench(hc)
# vectorised: leg -> package index, cash legs only
bk = book
leg_pkg = np.repeat(np.arange(bk.npkg), np.diff(np.asarray(bk.pk_lo)))
legs = np.asarray(bk.pk_leg)
h_leg = np.zeros(bk.nleg)
h_leg[legs] = hc[leg_pkg]
h_leg[np.asarray(bk.lg_deriv, bool)] = 0.0
ref = np.zeros(bk.nleg)
for p in np.nonzero(hc)[0]:
    for e in range(bk.pk_lo[p], bk.pk_lo[p + 1]):
        l = bk.pk_leg[e]
        if not bk.lg_deriv[l]:
            ref[l] = hc[p]
t = time.perf_counter()
for _ in range(months):
    hl = np.zeros(bk.nleg); hl[legs] = hc[leg_pkg]; hl[np.asarray(bk.lg_deriv, bool)] = 0.0
tv = (time.perf_counter() - t) / months
print(f'receipts_ccy per call: no haircut {t0*1e3:.3f} ms, haircut {t1*1e3:.3f} ms; '
      f'vectorised haircut map {tv*1e3:.3f} ms; maps equal: {np.array_equal(ref, h_leg)}')
print(f'x 3,900 calls a W1 trial (if every call carried a {n}-package haircut): '
      f'{t1*3900:.2f} s vs {t0*3900:.2f} s')
