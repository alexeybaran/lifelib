"""W15 check of the native scenario set-up against W14's Python objects, bit for bit.

usage: python check_scen.py N [--fill]   -> results/check_scen_<N>.json

For each market of the three workloads (the captured path 0; ir_up, ir_down, spread, fx at t0;
spread and fx from v = 12 and 60 on path 0; a generated outer and spread / fx from v = 60 on
it), W14's ``DerivedScenario`` (601 ``MarketContext`` objects, ``fixings.build``,
``assetlib.receipts``) against W15's ``NativeScenario`` (``kreal.NMarket``): the arrays, the
fixing table, accrual and FX by month, every node's quote for the spot date and FX today, the
discount factor of every role at every node for a set of tenors (``MarketContext.df`` against
``NMarket.df``), the sparse receipts of every source, and with ``--fill`` the whole value table
after ``fill_open`` (``WTab.table_digest``).  Comparisons are of the bits (``tobytes``).
"""
import json
import sys
import time

import numpy as np

import w15env  # noqa: F401
import w0path
import w14path
import w15path

HERE = w15env.HERE
_pc = time.perf_counter


def same(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


def cases(bd):
    """(name, W14 scenario, W15 scenario, base for reuse ('cap' | 'gen' | None), v)."""
    p0 = bd.path
    g14 = w14path.generated(p0, 1)
    g15 = w15path.generated(p0, 1)
    out = [('captured', p0, w15path.NativeScenario.of_path(p0), None, 0)]
    for s in ('ir_up', 'ir_down', 'spread', 'fx'):
        out.append((f'{s}@0', w14path.stressed(p0, s, 0), w15path.stressed(p0, s, 0), 'cap', 0))
    for v in (12, 60):
        for s in ('spread', 'fx'):
            out.append((f'{s}@{v}', w14path.stressed(p0, s, v), w15path.stressed(p0, s, v),
                        'cap', v))
    out.append(('gen1', g14, g15, None, 0))
    for s in ('spread', 'fx'):
        out.append((f'gen1:{s}@60', w14path.stressed(g14, s, 60), w15path.stressed(g15, s, 60),
                    'gen', 60))
    return out


def main(n, do_fill):
    kr = w0path.kernel()
    bd = w0path.make_book({0: dict(capture=None, run=0, n=n, T=600)}, 0)
    T = bd.T
    rows = []
    taus = np.concatenate([np.arange(0, 11700, 7) / 365.0, [0.0, 1e-9, 49.99, 50.0, 50.5, 80.0]])
    bases = {}
    for name, old, new, bname, v in cases(bd):
        r = dict(case=name)
        t0 = _pc()
        ctxs = [old.ctx(t) for t in range(-1, T)]
        r['w14_contexts_s'] = _pc() - t0
        r['zero'] = same(old.scen_path.zero, new.scen_path.zero)
        r['fx'] = same(old.scen_path.fx, new.scen_path.fx)
        r['cash'] = same(old.scen_path.cash, new.scen_path.cash)
        r['fixings'] = (old.fixings is new.fixings) or (
            same(old.fixings.table, new.fixings.table) and old.fixings.base == new.fixings.base)
        r['acc'] = all(same(old.acc[t], new.acc[t]) for t in range(T))
        r['fxv'] = all(same(old.fxv[t], new.fxv[t]) for t in range(-1, T))
        nm = new.market
        fxq = nm.fxq_array()
        r['fxq'] = all(same(np.asarray(c.fxq), fxq[i]) for i, c in enumerate(ctxs))
        ft = nm.fx_today()
        r['fx_today'] = all(same(np.array([c.fx_today(k) for k in range(2)]), ft[i])
                            for i, c in enumerate(ctxs))
        bad = 0
        nodes = sorted(set([0, 1, 2, 11, 12, 13, 59, 60, 61, 300, 599, 600]))
        for i in nodes:
            c = ctxs[i]
            for cv in range(c.n_curves):
                a = np.array([c.df(cv, x) for x in taus])
                b = np.array([nm.df(i, cv, x) for x in taus])
                bad += int(not same(a, b))
        r['df_bad_curves'] = bad
        r['date'] = all(int(c.date) == int(bd.date[i]) for i, c in enumerate(ctxs))
        # receipts
        if old.fixings is bd.fixings:
            ro = bd.rec
        else:
            R0 = w0path.assetlib.receipts(bd.srcs[0][0], old.fixings, 0, T)
            ro = w0path._receipts(old, bd.srcs, R0, {})
        t0 = _pc()
        rn = new.receipts(bd, {})
        r['native_receipts_s'] = _pc() - t0
        r['receipts'] = all(same(x, y) for k in ('rlo', 'rm', 'rv') for x, y in zip(ro[k], rn[k]))
        if do_fill:
            d0, _ = w0path.scen_tab(bd, old, {})
            d1, _ = w15path.scen_tab(bd, new, {})
            r['fxf'] = same(d0['fxv'], d1['fxv'])
            tb0, tb1 = kr.WTab(d0), kr.WTab(d1)
            kr.build_lists(tb0)
            kr.build_lists(tb1)
            t0 = _pc()
            kr.fill_open(tb0, 1)
            r['fill_w14_s'] = _pc() - t0
            t0 = _pc()
            kr.fill_open(tb1, 1)
            r['fill_w15_s'] = _pc() - t0
            r['table'] = tb0.table_digest() == tb1.table_digest()
            r['table_digest'] = tb1.table_digest()
            if bname is None:                   # a base for the stresses that follow
                bases['cap' if name == 'captured' else 'gen'] = tb1
            else:                               # W15's fill from the base table, from v - 1
                tf = v - 1 if v > 0 else -1
                tb2 = kr.WTab(d1)
                kr.build_lists(tb2)
                t0 = _pc()
                kr.fill_open(tb2, 1, tf, bases[bname])
                r['fill_reuse_s'] = _pc() - t0
                r['reuse_copied'], r['reuse_converted'] = tb2.n_copied, tb2.n_conv
                if v > 0:
                    tb3 = kr.WTab(d0)
                    kr.build_lists(tb3)
                    kr.fill_open(tb3, 1, tf)
                    ref = tb3.table_digest()
                    del tb3
                else:
                    ref = tb0.table_digest()
                r['table_reuse'] = tb2.table_digest() == ref
                del tb2
            del tb0, tb1, d0, d1
        r['ok'] = all(v for k, v in r.items() if isinstance(v, bool)) and bad == 0
        rows.append(r)
        print(json.dumps(r), flush=True)
    out = dict(n=n, fill=do_fill, all_ok=all(r['ok'] for r in rows), rows=rows)
    (HERE / 'results' / f'check_scen_{n}.json').write_text(json.dumps(out, indent=1))
    print('all_ok', out['all_ok'])


if __name__ == '__main__':
    main(int(sys.argv[1]), '--fill' in sys.argv)
