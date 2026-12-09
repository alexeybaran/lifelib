"""Contract (b) against contract (a): the plain reference (``refb.py``) against Milestone I's
order (N1's f8 table-host reference /root/alm_build/m2/n1/ref_N.pkl), and the accounting
identities on both.
usage: python cmp_a.py N  -> results/cmp_a_N.json

* Structure: the same months of funding, the same decisions, the same new issues (pool rows) and
  the same held set every month.
* Max relative difference by quantity over the 600 months, |b - a| / |a| over entries with
  a != 0 (and the count of entries where exactly one is 0), with the max absolute difference.
* Units: each instrument held, matched by (book, row), max relative difference.
* Identity I1 (value): value(t) against the exactly rounded sum (math.fsum) of cash x fx +
  units x pv - collateral x fx, for both orders: the residual relative to value.
* Identity I2 (funding, contract (b) only, months with s <= 1): the value sold net of half-spread,
  fsum of ks (u pvc)(1 - hs), against need (1 + fx_cost).
"""
import json
import math
import pickle
import sys
from pathlib import Path

import nenv  # noqa: F401
import numpy as np
import ref
import w6alm
from nkern import kbook as kb

HERE = Path(__file__).resolve().parent


def rel(a, b):
    a = np.atleast_1d(np.asarray(a, float))
    b = np.atleast_1d(np.asarray(b, float))
    nz = a != 0
    r = float(np.max(np.abs(b[nz] - a[nz]) / np.abs(a[nz]))) if nz.any() else 0.0
    return r, float(np.max(np.abs(b - a))), int(np.sum((a == 0) != (b == 0)))


def main(n):
    path, spec, S, mis, info = ref.setup(n)
    refs, tb = w6alm.path_arrays(path, spec, S)
    w6alm.fill(tb, 1)
    A = pickle.load(open(f'/root/alm_build/m2/n1/ref_{n}.pkl', 'rb'))
    B = pickle.load(open(f'/root/alm_build/m2/w6/refb_{n}.pkl', 'rb'))
    am, bm = A['months'], B['months']
    C, NS, REP = refs['C'], refs['NS'], refs['REP']
    for x in am:                    # (a) holds collateral by netting set and currency
        c = np.asarray(x['coll'])
        if c.ndim == 2:
            x['coll'] = [float(c[nn, refs['csa_ccy'][nn]]) for nn in range(NS)]
    fxf = refs['fxf']
    out = dict(n=n)
    # structure
    a_fund = [x['t'] for x in am if x['method'] == 'prorata_funding']
    b_fund = [x['t'] for x in bm if x['kind'] == 2]
    out['funding_months_equal'] = a_fund == b_fund
    out['funding_months'] = len(b_fund)
    nopen = refs['nopen']
    inst = B['inst']
    key_b = [(inst['book'][i], inst['prow'][i]) for i in range(len(inst['book']))]
    dmon = list(refs['dmon'])
    a_new, b_new = [], []
    for x in am:
        if x['method'] == 'fixed':
            j = dmon.index(x['t'])
            a_new.append(sorted((1 + j, int(r)) for r in x['buy_rows']))
    for j in range(len(dmon)):
        b_new.append(sorted(k for k in key_b[nopen:] if k[0] == 1 + j))
    out['new_issues_equal'] = a_new == [b for b in b_new if True][:len(a_new)] and \
        sum(map(len, a_new)) == len(key_b) - nopen
    out['new_issues'] = len(key_b) - nopen
    # quantities
    q = {}
    pairs = dict(cash='cash', coll='coll', value='value', value_pre='value_pre',
                 receipts='receipts', mtm_pre='mtm_pre', mtm_post='mtm_post', need='need',
                 liq='liq', floor='floor', tc='tc', cash_pre='cash_pre', cash_rep='cash_rep')
    for qa, qb in pairs.items():
        a = np.array([np.asarray(x[qa], float) for x in am])
        b = np.array([np.asarray(x[qb], float) for x in bm])
        r, ab, nz = rel(a, b)
        q[qa] = dict(max_rel=r, max_abs=ab, zero_mismatch=nz, bit_equal_entries=int(np.sum(a == b)),
                     entries=int(a.size))
    out['quantities'] = q
    # held sets and units
    same_held = True
    urel = 0.0
    nu = 0
    for t in range(600):
        a_units = {}
        for d, uu in am[t]['qty'].items():
            if d == 0:
                for r_ in np.flatnonzero(uu):
                    a_units[(0, int(r_))] = float(uu[r_])
            else:
                j = dmon.index(d - 1)
                rows = sorted(r for (bb, r) in key_b[nopen:] if bb == 1 + j)
                for k_, r_ in enumerate(rows):
                    if uu[k_] != 0:
                        a_units[(1 + j, r_)] = float(uu[k_])
        b_units = {key_b[i]: u for i, u in zip(bm[t]['held'], bm[t]['units'])}
        if set(a_units) != set(b_units):
            same_held = False
        for k_, v in b_units.items():
            if k_ in a_units:
                urel = max(urel, abs(v - a_units[k_]) / abs(a_units[k_]))
                nu += 1
    out['held_sets_equal'] = same_held
    out['units'] = dict(max_rel=urel, held_instrument_months=nu)
    # identity I1: value against the exactly rounded sum of its terms
    def pv(bk_, p, t):
        return kb.t_pv(tb, bk_, p, t)

    i1 = {}
    for name, M, units_of in (('a', am, None), ('b', bm, None)):
        worst = 0.0
        for t in range(600):
            x = M[t]
            terms = [x['cash'][k] * fxf[(t + 1) * C + k] for k in range(C)]
            terms += [-x['coll'][nn] * fxf[(t + 1) * C + refs['csa_ccy'][nn]] for nn in range(NS)]
            if name == 'b':
                terms += [u * pv(*key_b[i], t) for i, u in zip(x['held'], x['units'])]
            else:
                for d, uu in x['qty'].items():
                    if d == 0:
                        terms += [float(uu[r_]) * pv(0, int(r_), t) for r_ in np.flatnonzero(uu)]
                    else:
                        j = dmon.index(d - 1)
                        rows = sorted(r for (bb, r) in key_b[nopen:] if bb == 1 + j)
                        terms += [float(uu[k_]) * pv(1 + j, rows[k_], t) for k_ in range(len(rows))
                                  if uu[k_] != 0]
            exact = math.fsum(terms)
            worst = max(worst, abs(x['value'] - exact) / abs(exact))
        i1[name] = worst
    out['identity_value_max_rel_residual'] = i1
    # identity I2 (b): funding sale net of half-spread = need (1 + fx_cost)
    worst = 0.0
    nf = 0
    for t, x in enumerate(bm):
        if x['kind'] == 2 and x['fs'] <= 1.0:
            terms = []
            prev = bm[t - 1]
            held = dict(zip(prev['held'], prev['units'])) if t > 0 else \
                {i: u for i, u in enumerate(B['opening']['units']) if u != 0}
            for i, dqi in x['trades'].items():
                p_ = key_b[i]
                pc = kb.t_pvc(tb, p_[0], p_[1], t)
                g = inst['grow'][i]
                terms.append(x['fs'] * (held[i] * pc) * (1.0 - refs['ghs'][g]))
            target = x['need'] * (1.0 + refs['fx_cost'])
            worst = max(worst, abs(math.fsum(terms) - target) / abs(target))
            nf += 1
    out['identity_funding_max_rel_residual_b'] = worst
    out['identity_funding_months'] = nf
    (HERE / 'results' / f'cmp_a_{n}.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != 'quantities'}))
    for k, v in q.items():
        print(f'{k:10s} max_rel {v["max_rel"]:.2e} max_abs {v["max_abs"]:.2e} '
              f'bit-equal {v["bit_equal_entries"]}/{v["entries"]} zero-mismatch {v["zero_mismatch"]}')


if __name__ == '__main__':
    main(int(sys.argv[1]))
