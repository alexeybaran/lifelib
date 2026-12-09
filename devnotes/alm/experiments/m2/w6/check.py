"""Equality of forms K, C, K+ with the contract (b) plain reference (refb.py).
usage: python check.py FORM KIND N     FORM: K | C | KP; KIND: live | ex | cy
KIND ex/cy read the build in W6_BUILD (default /root/alm_build/m2/w6/<FORM>), its exported
package <W6FORM>_nomx or the compiled <W6FORM>_nomx_cy.
Runs Run[0.0] (first run on the path) and Run[ratio * liab0] (repeat; the same amount), months in
order, and compares every month's cash, collateral, value, value before trades, receipts, MTM
before and after, need, liquidity, floor, trade cash, cash before trades and the holdings' value
with the reference: bit-equal or not, and the max abs difference.  Units: every instrument held
after every 10th month and month 599 (``units(i, t)``; K: the kernel row; C, K+: the formula),
and K+'s formula units against the kernel row (``units_k``) for the same.
-> results/check_FORM_KIND_N[W6_CHECK_TAG].json"""
import json
import os
import pickle
import sys
import time
from pathlib import Path

import nenv  # noqa: F401
import numpy as np
import ref
import w6alm

HERE = Path(__file__).resolve().parent


def load(form, kind, n, refs=None, tb=None):
    sys.setrecursionlimit(100000)
    if refs is None:
        path, spec, S, mis, info = ref.setup(n)
        refs, tb = w6alm.path_arrays(path, spec, S)
    if kind == 'live':
        m = w6alm.build(form, refs, tb)
    else:
        build = Path(os.environ.get('W6_BUILD', f'/root/alm_build/m2/w6/{form}'))
        name = 'W6' + form + '_nomx'
        if kind == 'ex':
            sys.path.insert(0, str(build))
            m = __import__(name).mx_model
        else:
            sys.path.insert(0, str(build / 'cy'))
            m = __import__(name + '_cy').mx_model
        w6alm.attach(m, refs, tb)
    return m, refs, tb


def compare(s, R, form, n, nopen):
    M = R['months']
    C, NS = 2, 3
    names = dict(cash=lambda t: [s.cash(k, t) for k in range(C)],
                 coll=lambda t: [s.coll(nn, t) for nn in range(NS)],
                 value=lambda t: s.value(t), value_pre=lambda t: s.value_pre(t),
                 receipts=lambda t: [s.receipts(k, t) for k in range(C)],
                 mtm_pre=lambda t: [s.mtm_pre(nn, t) for nn in range(NS)],
                 mtm_post=lambda t: [s.mtm_post(nn, t) for nn in range(NS)],
                 need=lambda t: s.need(t), liq=lambda t: s.liq_pre(t), floor=lambda t: s.floor(t),
                 tc=lambda t: [s.tcash(k, t) for k in range(C)],
                 cash_pre=lambda t: [s.cash_pre(k, t) for k in range(C)],
                 mv=lambda t: s.mv(t), vsum_pre=lambda t: s.vsum_pre(t))
    res = {}
    for q, f in names.items():
        a = np.array([np.asarray(f(t), float) for t in range(600)])
        b = np.array([np.asarray(M[t][q], float) for t in range(600)])
        res[q] = dict(equal=bool(np.array_equal(a, b)), ndiff=int(np.sum(a != b)),
                      max_abs=float(np.max(np.abs(a - b))))
    ue, nu, umax = True, 0, 0.0
    kp_eq, kp_n = True, 0
    for t in list(range(0, 600, 10)) + [599]:
        for i, u in zip(M[t]['held'], M[t]['units']):
            v = s.units(i, t)
            nu += 1
            if v != u:
                ue = False
                umax = max(umax, abs(v - u))
            if form == 'KP':
                kp_n += 1
                if s.units_k(i, t) != v:
                    kp_eq = False
    res['units'] = dict(equal=ue, checked=nu, max_abs=umax)
    if form == 'KP':
        res['units_formula_vs_kernel_row'] = dict(equal=kp_eq, checked=kp_n)
    return res


def main(form, kind, n):
    m, refs, tb = load(form, kind, n)
    w6alm.fill(tb, 1)
    R = pickle.load(open(f'/root/alm_build/m2/w6/refb_{n}.pkl', 'rb'))
    out = dict(form=form, kind=kind, n=n)
    b0 = refs['ratio'] * refs['liab0']
    for name, b in (('first', 0.0), ('repeat', b0)):
        a = time.perf_counter()
        s = m.Run[b]
        w6alm.run_months(s)
        out[name + '_run_s'] = time.perf_counter() - a
        out[name] = compare(s, R, form, n, refs['nopen'])
    out['all_equal'] = all(v['equal'] for r in ('first', 'repeat') for v in out[r].values())
    sfx = os.environ.get('W6_CHECK_TAG', '')
    out['build'] = os.environ.get('W6_BUILD', 'default')
    (HERE / 'results' / f'check_{form}_{kind}_{n}{sfx}.json').write_text(json.dumps(out, indent=1))
    print(form, kind, n, 'all_equal', out['all_equal'],
          {r: {q: v['ndiff'] if 'ndiff' in v else v['equal'] for q, v in out[r].items()
               if not v['equal']} for r in ('first', 'repeat')},
          'run s', round(out['first_run_s'], 3), round(out['repeat_run_s'], 3))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
