"""F8: run 67 (limits by integer codes) vs run 29 (names): every month's plan (decisions and
reinvestment) identical, limit breaches identical; whether the issuer-limit exemption matters for
the reinvestment (issuer shares of exempt issuers UST / BUND above 3%) -- i.e. whether the
test exercises the reinvestment's caps; and what saa.limit_caps returns for UST with the coded
limits passed raw (the pre-fix behaviour) vs named."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
from almcore import portfoliolib as pf
from model import helpers as mh
for s in (0, 1, 9003, 9004):
    A, B = m.Path[s].Run[29], m.Path[s].Run[67]
    diff = []
    nre = 0
    for t in range(A.v0(), A.last() + 1):
        pa, pb = A.plan(t), B.plan(t)
        nre += pa.method == 'reinvest'
        for f in ('buy_rows', 'buy_units', 'sell_units'):
            if not np.array_equal(np.asarray(getattr(pa, f)), np.asarray(getattr(pb, f))):
                diff.append((t, f))
        if A.limit_breaches(t) != B.limit_breaches(t):
            diff.append((t, 'breaches'))
    print('path', s, 'months', A.last() - A.v0() + 1, 'reinvest months', nre, 'differences', diff)
R = m.Path[0].Run[67]
lims = R.param('limits')
codes = R.Universe.codes if hasattr(R, 'Universe') else None
print('limits', lims)
try:
    from model import universe as U
except Exception:
    pass
cd = m.Path[0].Run[67].Universe.codes if hasattr(m.Path[0].Run[67], 'Universe') else None
print('codes issuers', getattr(cd, 'issuers', None)[:4] if cd is not None else None)
if cd is not None:
    for nm in ('UST', 'BUND', 'X'):
        raw = pf.saa.limit_caps(lims, 'issuer', nm, 1.0); named = pf.saa.limit_caps(mh.named_limits(lims, cd), 'issuer', nm, 1.0)
        print(nm, 'cap raw-coded', raw, 'cap named', named)
# exempt issuer shares in run 29's holdings after reinvestment months
R = m.Path[0].Run[29]
mx = 0.0
for t in range(12, R.last() + 1):
    inv, base = R.holdings_by_label(t)
    for nm in ('UST', 'BUND'):
        mx = max(mx, inv['issuer'].get(nm, 0.0) / base)
print('max UST/BUND share in run 29 months 12+:', round(mx, 4))
