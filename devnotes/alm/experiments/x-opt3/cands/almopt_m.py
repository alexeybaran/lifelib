"""The own layer as built in X-OPT2 (``almopt``, read-only from ../x-opt2): the index sets are
built from the raw arrays (as a user would), then X-OPT2's standard mandate functions.
Variants: default = full LP; ``pricing`` = column pricing over the expression terms (k0=300);
``warm`` = pricing plus the previous decision's column set and basis."""
import time

import numpy as np

from almopt import Index, xmandate as xm
from almopt.state import CCY, KEYS

MODE = 'full'


def variant(v):
    global MODE
    MODE = v


class M:
    pass


def data(R):
    """Labelled index sets from the raw arrays (mandate-specific; any option needs it)."""
    from types import SimpleNamespace
    C, J, nb = R.C, R.J, R.nb
    ccys = Index('ccys', C, attrs=dict(ccy=np.arange(C), fx=R.fx, cash0=R.cash0, liab_v=R.liab_v),
                 key='ccy', names=dict(ccy=CCY[:C]))
    krk = Index('krk', C * J, attrs=dict(ccy=np.repeat(np.arange(C), J), key=np.tile(np.arange(J), C)),
                key=('ccy', 'key'), names=dict(ccy=CCY[:C], key=KEYS))
    lad = Index('lad', C * nb, attrs=dict(ccy=np.repeat(np.arange(C), nb),
                                          bucket=np.tile(np.arange(nb), C)),
                key=('ccy', 'bucket'), names=dict(bucket=tuple(f'b{i + 1}' for i in range(nb))))
    cols = dict(kr=krk, lad=lad, vccy=ccys)
    cand = Index('cand', R.nc, attrs=dict(vars(R.c)), cols=cols)
    held = Index('held', R.nh, attrs=dict(vars(R.h)), cols=cols)
    sells = Index('groups', R.ng, attrs=dict(grp=np.arange(R.ng)), key='grp')
    fxp = Index('fxpair', len(R.pf), attrs={'from': R.pf, 'to': R.pt, 'rate': R.prate,
                                            'cost': R.pcost})
    return SimpleNamespace(cand=cand, held=held, sells=sells, ccys=ccys, krk=krk, lad=lad,
                           fxp=fxp, C=C, J=J, nb=nb, fx=R.fx, base=R.base, L_kr=R.L_kr,
                           liab_lad=R.liab_lad.reshape(C, nb))


def build(R):
    m = M()
    m.D = data(R)
    m.md = xm.default_mandate()
    m.model, m.V = m.md.build(m.D)
    return m


def solve(m):
    T = {}
    pr = xm.pricing_spec(m.D, m.md.params, 300) if MODE in ('pricing', 'warm') else None
    m.sol = m.model.solve(pricing=pr, timings=T, warm=getattr(m, 'warm', None))
    m.t_solver = m.sol.diagnostics.get('highs_time')
    return m.sol.status


def extract(m):
    s = m.sol
    xb = s[m.V.buy]
    duals = {r[0]: r[1] for r in s.binding(10**6)}
    if MODE == 'warm':
        m.warm_next = s.diagnostics['pricing']['warm']
    return s.objective + float(xb @ m.model.tb[0][1]), xb, duals


def update(m, R):
    m2 = build(R)
    if MODE == 'warm':
        m2.warm = getattr(m, 'warm_next', None)
    return m2
