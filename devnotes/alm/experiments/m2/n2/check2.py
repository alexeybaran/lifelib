"""N2 equality checks of form K2 against N1's references (f8 table host).

usage: python check2.py KIND N [NTHREADS]
KIND: live | cy (the compiled build in N2_BUILD, default /root/alm_build/m2/n2/K2).
NTHREADS: 0 no fill (lazy valuation, as N1); k >= 1: kbook.fill_open with k threads first.
Compares, month by month, cash in the reporting currency and value of
  * Run[0.0] (first run on the path) and Run[ratio * liab0] (a repeat: the same amount) with
    /root/alm_build/m2/n1/ref_N.pkl (ref.py: f8's table host);
  * the 8 Bermuda amounts of f10 (results/b_sequence.json) with
    /root/alm_build/m2/n1/bermuda_ref_N.npz (ref.run with those amounts);
and the value table after the runs with the table of a lazy-only process (same rows, same bits)
when NTHREADS > 0 (results/table_N_lazy.npz written by a NTHREADS = 0 run).
-> results/check2_KIND_N_tNTHREADS.json
"""
import json, os, pickle, sys, time
from pathlib import Path

import nenv  # noqa: F401
import numpy as np
import ref
import nalm2

HERE = Path(__file__).resolve().parent
B_SEQ = json.load(open(HERE / 'results' / 'b_sequence.json'))
BUILD = Path(os.environ.get('N2_BUILD', '/root/alm_build/m2/n2/K2'))


def load(kind, n):
    sys.setrecursionlimit(100000)
    path, spec, S, mis, info = ref.setup(n)
    refs, tb = nalm2.path_arrays(path, spec, S)
    if kind == 'live':
        m = nalm2.build(refs, tb)
    else:
        sys.path.insert(0, str(BUILD / 'cy'))
        import NK2_nomx_cy
        m = NK2_nomx_cy.mx_model
        nalm2.attach(m, refs, tb)
    return m, tb, refs


def table(tb):
    from nkern import kbook
    return kbook.table_dump(tb)


def main(kind, n, nthreads):
    m, tb, refs = load(kind, n)
    out = dict(kind=kind, n=n, nthreads=nthreads, shared=tb.shared_counts())
    if nthreads > 0:
        t0 = time.perf_counter()
        out['fill'] = nalm2.fill(tb, nthreads)
        out['fill_s'] = time.perf_counter() - t0
    R = pickle.load(open(f'/root/alm_build/m2/n1/ref_{n}.pkl', 'rb'))
    rc = np.array([x['cash_rep'] for x in R['months']])
    rv = np.array([x['value'] for x in R['months']])
    b0 = refs['ratio'] * refs['liab0']
    for name, b in (('first', 0.0), ('repeat', b0)):
        s = m.Run[b]
        cr, v = nalm2.run_months(s)
        out[name] = dict(months_differing=int(np.sum((cr != rc) | (v != rv))),
                         value_maxabs=float(np.max(np.abs(v - rv))),
                         cash_maxabs=float(np.max(np.abs(cr - rc))))
    BR = np.load(f'/root/alm_build/m2/n1/bermuda_ref_{n}.npz')
    out['bermuda'] = []
    for j, b in enumerate(B_SEQ):
        s = m.Run[float(b)]
        cr, v = nalm2.run_months(s)
        out['bermuda'].append(int(np.sum((cr != BR[f'cash{j}']) | (v != BR[f'value{j}']))))
    tab = table(tb)
    lazy = Path('/root/alm_build/m2/n2/tables') / f'table_{n}_lazy.npz'
    if nthreads == 0 and kind == 'live':
        np.savez(lazy, **tab)
    elif lazy.exists():
        L = np.load(lazy)
        both = {}
        for k in ('o_pv', 'o_pvc', 'o_pvd'):
            h0, h1 = L['o_has'].astype(bool), tab['o_has'].astype(bool)
            com = h0 & h1
            both[k] = dict(common=int(com.sum()), lazy_only=int((h0 & ~h1).sum()),
                           this_only=int((h1 & ~h0).sum()),
                           differing=int(np.sum(L[k][com] != tab[k][com])))
        out['table_vs_lazy'] = both
    out['n_valued'] = tb.n_valued
    ok = out['first']['months_differing'] == 0 and out['repeat']['months_differing'] == 0 \
        and not any(out['bermuda'])
    out['all_equal'] = bool(ok)
    (HERE / 'results' / f'check2_{kind}_{n}_t{nthreads}{os.environ.get("CHECK_TAG", "")}.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 0)
