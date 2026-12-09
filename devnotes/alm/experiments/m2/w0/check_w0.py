"""W0 proofs on the base model (``m2/w0alm``): normal runs, never valgrind; OpenBLAS on one thread.

usage: python check_w0.py CHECK KIND [args]
KIND: live | nomx (the exported model in $W0_BUILD/W0_nomx) | cy (the compiled package
$W0_BUILD/cy/W0_nomx_cy).  Environment: W0_PLAIN=1 the kernel's plain order (``set_plain``);
W0_THREADS=k (simple, link) the opening fill in k threads before the runs (0: lazy only).

CHECK
  simple N        the simple policy on run 0's path (N = 100 or 5000 instruments) against N1's
                  references (f8's table host): first run Run[0, 0.0] and a repeat Run[0, b0]
                  (b0 = the path's amount) against /root/alm_build/m2/n1/ref_N.pkl -- every month's
                  cash_rep, value, cash [C], collateral [NS], value before trades, liquidity,
                  floor, need, receipts, MTM before/after, trade cash, cohort order; the 8
                  Bermuda amounts of f10 (n1/results/b_sequence.json) against
                  bermuda_ref_N.npz (cash_rep, value).
  tape TAPE       W1's checks (check_w1.compare / holdings) on the recorded tape TAPE.
  link FEED N     N3's linked run, FEED cap | sec7 | sec14: first run and repeat against N3's
                  references (cap: N1's ref_N.pkl and N3's dump KL_cap_N_KL_O3; sec: ref3's
                  ref_N_FEED.pkl and the dump KL_FEED_N_KL_O3), liab(t) and liab_pv against the
                  vector fed.
  twopaths N      the simple policy on path 0 and path 1 (capture_p1) in one process, months
                  interleaved, against each path alone (``alone`` runs, saved first).
  alone P N       one path alone (P = 0 or 1) -> results/alone_P_N.npz.
  sharebook N     two path items on one book item: Path[0] the captured path, Path[1] the same
                  market given as plain arrays (zero curves, FX, cash rates and time nodes copied
                  from a separately opened PathData; contexts rebuilt from the arrays), Path[2]
                  as Path[1] with a copy of the fixing table (another object: its own receipts):
                  one BookData shared, three value tables; each path's first run, repeat and the
                  8 Bermuda amounts against N1's references, as ``simple``.
-> results/check_CHECK_..._KIND[_plain][_tK].json
"""
import json
import os
import pickle
import sys
import time
from pathlib import Path

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import w0env  # noqa: E402
import numpy as np  # noqa: E402
import w0alm  # noqa: E402
import w0path  # noqa: E402

HERE = w0env.HERE
RES = HERE / 'results'
BUILD = Path(os.environ.get('W0_BUILD', '/root/alm_build/m2/w0/b_O0'))
B_SEQ = json.load(open(HERE.parent / 'n1' / 'results' / 'b_sequence.json'))
PLAIN = int(os.environ.get('W0_PLAIN', '0'))
NTH = int(os.environ.get('W0_THREADS', '0'))
CAP_P1 = '/root/alm_build/m2/capture_p1'
T = 600
bits = lambda a: np.asarray(a, float).view(np.int64)  # noqa: E731


def model(kind, inputs):
    kr = w0path.kernel()
    kr.set_plain(PLAIN)
    if kind == 'live':
        return w0alm.build(inputs)
    if kind == 'nomx':
        sys.path.insert(0, str(BUILD))
        from W0_nomx import mx_model as m
    else:
        sys.path.insert(0, str(BUILD / 'cy'))
        import W0_nomx_cy
        cls = sys.modules['W0_nomx_cy._mx_classes']
        if Path(cls.__file__).suffix != '.so':
            raise RuntimeError('compiled package imported without its extension')
        m = W0_nomx_cy.mx_model
    w0alm.attach(m, inputs)
    return m


def cmp(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ne = bits(a) != bits(b)
    rel = np.abs(a - b) / np.maximum(np.abs(b), 1e-300)
    return dict(bit_equal=bool(not ne.any()), n_differ=int(ne.sum()),
                first=int(np.argmax(ne.any(axis=tuple(range(1, ne.ndim))) if ne.ndim > 1 else ne))
                if ne.any() else -1,
                max_abs=float(np.max(np.abs(a - b))) if a.size else 0.0,
                max_rel=float(np.max(rel)) if a.size else 0.0)


def fill(m, p):
    if NTH <= 0:
        return None
    tb = m.Path[p].tb
    a = time.perf_counter()
    n = w0path.fill(tb, NTH)
    return dict(rows=n, seconds=time.perf_counter() - a)


def months(s, C=2, NS=3, full=True):
    """Every month's figures of run item s (months in order first)."""
    cr, v = w0alm.run_months(s)
    out = dict(cash_rep=cr, value=v)
    if full:
        out.update(
            cash=np.array([[s.cash(k, t) for k in range(C)] for t in range(T)]),
            coll=np.array([[s.coll(n, t) for n in range(NS)] for t in range(T)]),
            mv=np.array([s.mv(t) for t in range(T)]),
            value_pre=np.array([s.value_pre(t) for t in range(T)]),
            liq=np.array([s.liq_pre(t) for t in range(T)]),
            floor=np.array([s.floor(t) for t in range(T)]),
            need=np.array([s.need(t) for t in range(T)]),
            receipts=np.array([[s.receipts(k, t) for k in range(C)] for t in range(T)]),
            mtm_pre=np.array([[s.mtm_pre(n, t) for n in range(NS)] for t in range(T)]),
            mtm_post=np.array([[s.mtm_post(n, t) for n in range(NS)] for t in range(T)]),
            tc=np.array([[s.tcash(k, t) for k in range(C)] for t in range(T)]),
            liab=np.array([s.liab(t) for t in range(T)]),
            liab_pv=np.array([s.liab_pv()]))
        out['order'] = [[s.coh_id(j, t) for j in range(s.cohorts(t))] for t in range(T)]
    return out


def vs_n1(got, R, csa):
    ms = R['months']
    o = {}
    for k in ('cash_rep', 'value', 'cash', 'value_pre', 'liq', 'floor', 'need', 'receipts',
              'mtm_pre', 'mtm_post', 'tc'):
        o[k] = cmp(got[k], [x[k] for x in ms])
    o['coll'] = cmp(got['coll'], [np.asarray(x['coll'])[np.arange(len(csa)), csa] for x in ms])
    bad = [t for t in range(T) if got['order'][t] != list(ms[t]['order'])]
    o['order'] = dict(bit_equal=not bad, n_differ=len(bad), first=bad[0] if bad else -1)
    return o


def out_name(*parts):
    sfx = ('_plain' if PLAIN else '') + (f'_t{NTH}' if NTH else '') + os.environ.get('W0_TAG', '')
    return RES / ('check_' + '_'.join(str(p) for p in parts) + sfx + '.json')


def done(res, *parts):
    res['plain'] = PLAIN
    res['nthreads'] = NTH
    res['openblas_threads'] = os.environ.get('OPENBLAS_NUM_THREADS')
    out_name(*parts).write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k in ('check', 'kind', 'all_bit_equal',
                                                              'summary')}, default=str))


def allbe(d):
    if isinstance(d, dict):
        if 'bit_equal' in d:
            return d['bit_equal']
        return all(allbe(v) for v in d.values())
    if isinstance(d, list):
        return all(allbe(v) for v in d)
    return True


def summary(d, pre=''):
    out = {}
    if isinstance(d, dict):
        if 'bit_equal' in d:
            if not d['bit_equal']:
                out[pre] = (d['n_differ'], d.get('first'), d.get('max_rel'))
            return out
        for k, v in d.items():
            out.update(summary(v, f'{pre}/{k}' if pre else k))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            out.update(summary(v, f'{pre}[{i}]'))
    return out


# ------------------------------------------------------------------ checks

def check_simple(kind, n):
    sys.setrecursionlimit(100000)
    inputs = {0: dict(mode='simple', n=n, liab='cap')}
    m = model(kind, inputs)
    P = m.Path[0]
    res = dict(check='simple', kind=kind, n=n, setup_parts=inputs[0]['parts'],
               fill=fill(m, 0))
    csa = np.asarray(P.csa_ccy_a, np.int64)
    refp = Path(f'/root/alm_build/m2/n1/ref_{n}.pkl')
    if not refp.exists():                 # the 1,000 sample: its reference (sample1000.py)
        refp = w0env.OUT / f'ref_{n}.pkl'
    res['reference'] = str(refp)
    R = pickle.load(open(refp, 'rb'))
    b0 = float(P.target0())
    keep = {}
    for name, b in (('first', 0.0), ('repeat', b0)):
        a = time.perf_counter()
        got = months(m.Run[0, b])
        res[name] = vs_n1(got, R, csa)
        res[name]['seconds'] = time.perf_counter() - a
        for k in ('cash_rep', 'value', 'cash', 'coll', 'mv', 'value_pre', 'need', 'tc'):
            keep[f'{name}_{k}'] = got[k]
    np.savez(RES / f'months_simple_{n}_{kind}{"_plain" if PLAIN else ""}.npz', **keep)
    res['bermuda'] = []
    bp = Path(f'/root/alm_build/m2/n1/bermuda_ref_{n}.npz')
    BR = np.load(bp) if bp.exists() else None
    for j, b in enumerate(B_SEQ if BR is not None else ()):
        s = m.Run[0, float(b)]
        cr, v = w0alm.run_months(s)
        res['bermuda'].append(dict(b=b, cash_rep=cmp(cr, BR[f'cash{j}']),
                                   value=cmp(v, BR[f'value{j}'])))
    res['n_valued'] = P.tb.n_valued
    res['all_bit_equal'] = allbe({k: res[k] for k in ('first', 'repeat', 'bermuda')})
    res['summary'] = summary({k: res[k] for k in ('first', 'repeat', 'bermuda')})
    done(res, 'simple', n, kind)


def check_sharebook(kind, n):
    sys.setrecursionlimit(100000)
    other = w0path.open_path(0, n)          # the arrays come from a separate object, copied
    sp = other.scen_path
    arrays = dict(zero=np.array(sp.zero, copy=True), fx=np.array(sp.fx, copy=True),
                  cash=np.array(sp.cash, copy=True), months=np.array(sp.months, copy=True),
                  label='path 0 as plain arrays')
    import copy
    fix = copy.deepcopy(other.fixings)      # equal values, another object: own receipts
    del other, sp
    inputs = {0: dict(mode='simple', n=n, liab='cap'),
              1: dict(mode='simple', n=n, liab='cap', scen=arrays),
              2: dict(mode='simple', n=n, liab='cap', scen=dict(arrays, fixings=fix))}
    m = model(kind, inputs)
    P0, P1, P2 = m.Path[0], m.Path[1], m.Path[2]
    res = dict(check='sharebook', kind=kind, n=n,
               books=len(m.Book.books), book_keys=[inputs[p]['book'] for p in (0, 1, 2)],
               setup_parts={p: inputs[p]['parts'] for p in (0, 1, 2)},
               shared=dict(book=m.Book[0].shared is m.Book[inputs[1]['book']].shared
                           is m.Book[inputs[2]['book']].shared,
                           tables_distinct=len({id(P0.tb), id(P1.tb), id(P2.tb)}) == 3,
                           own_receipts_p2='receipts' in inputs[2]['parts']
                           and 'receipts' not in inputs[1]['parts'],
                           scen1=type(inputs[1]['path_obj']).__name__,
                           contexts_distinct=inputs[1]['path_obj'].ctx(5) is not
                           inputs[0]['path_obj'].ctx(5)))
    csa = np.asarray(P0.csa_ccy_a, np.int64)
    R = pickle.load(open(f'/root/alm_build/m2/n1/ref_{n}.pkl', 'rb'))
    bp = Path(f'/root/alm_build/m2/n1/bermuda_ref_{n}.npz')
    BR = np.load(bp)
    for p in (2, 1, 0):                    # the arrays paths first
        b0 = float(m.Path[p].target0())
        r = res[f'path{p}'] = {}
        for name, b in (('first', 0.0), ('repeat', b0)):
            r[name] = vs_n1(months(m.Run[p, b]), R, csa)
        r['bermuda'] = []
        for j, b in enumerate(B_SEQ):
            cr, v = w0alm.run_months(m.Run[p, float(b)])
            r['bermuda'].append(dict(b=b, cash_rep=cmp(cr, BR[f'cash{j}']),
                                     value=cmp(v, BR[f'value{j}'])))
    keys = ['path0', 'path1', 'path2']
    res['all_bit_equal'] = allbe({k: res[k] for k in keys}) and res['books'] == 1 and \
        all(res['shared'][k] for k in ('book', 'tables_distinct', 'contexts_distinct',
                                       'own_receipts_p2'))
    res['summary'] = summary({k: res[k] for k in keys})
    done(res, 'sharebook', n, kind)


def check_link(kind, feed, n):
    sys.setrecursionlimit(100000)
    inputs = {0: dict(mode='simple', n=n, liab=feed)}
    m = model(kind, inputs)
    P = m.Path[0]
    res = dict(check='link', feed=feed, kind=kind, n=n, setup_parts=inputs[0]['parts'],
               fill=fill(m, 0))
    csa = np.asarray(P.csa_ccy_a, np.int64)
    b0 = float(P.target0())
    got = {0: months(m.Run[0, 0.0]), 1: months(m.Run[0, b0])}
    D = Path('/root/alm_build/m2/n3/dump') / f'KL_{feed}_{n}_KL_O3.npz'
    dmp = np.load(D)
    res['vs_n3_dump'] = {}
    for r in (0, 1):
        res['vs_n3_dump'][f'run{r}'] = {k: cmp(got[r][k], dmp[f'r{r}_{k}'])
                                        for k in ('cash_rep', 'value', 'cash', 'coll', 'mv')
                                        if f'r{r}_{k}' in dmp.files}
        if f'r{r}_liab' in dmp.files:
            res['vs_n3_dump'][f'run{r}']['liab'] = cmp(got[r]['liab'], dmp[f'r{r}_liab'])
            res['vs_n3_dump'][f'run{r}']['liab_pv'] = cmp(got[r]['liab_pv'], dmp[f'r{r}_liab_pv'])
    res['vs_n3_dump']['Liab_cf'] = cmp([P.liab_cf(t) for t in range(T)], dmp['Liab_cf'])
    res['vs_n3_dump']['Liab_pv'] = cmp([P.liab_pv()], dmp['Liab_pv'])
    refp = f'/root/alm_build/m2/n1/ref_{n}.pkl' if feed == 'cap' else \
        f'/root/alm_build/m2/n3/ref_{n}_{feed}.pkl'
    R = pickle.load(open(refp, 'rb'))
    ms = R['months']
    res['vs_reference'] = {f'run{r}': dict(
        cash_rep=cmp(got[r]['cash_rep'], [x['cash_rep'] for x in ms]),
        value=cmp(got[r]['value'], [x['value'] for x in ms]),
        cash=cmp(got[r]['cash'], [x['cash'] for x in ms]),
        coll=cmp(got[r]['coll'], [np.asarray(x['coll'])[np.arange(len(csa)), csa] for x in ms]))
        for r in (0, 1)}
    res['reference'] = refp
    if feed != 'cap':
        pol = int(feed[3:])
        sec = json.load(open(HERE.parent / 'n3' / 'results' / f'sec_liab_{pol}_{R["liab_build"]}.json'))
        pay = -np.array([float.fromhex(x) for x in sec['cf']])
        res['liab_vs_fed_vector'] = cmp(got[0]['liab'], pay)
        res['liab_pv_vs_fed'] = cmp(got[0]['liab_pv'], [float.fromhex(sec['pv'])])
    keys = [k for k in res if k.startswith('vs_') or k.startswith('liab_')]
    res['all_bit_equal'] = allbe({k: res[k] for k in keys})
    res['summary'] = summary({k: res[k] for k in keys})
    done(res, 'link', feed, n, kind)


def check_tape(kind, tape):
    from w1cmp import compare, holdings
    sys.setrecursionlimit(100000)
    rec = w0path.load_tape(tape)
    inputs = {0: dict(mode='tape', rec=rec, liab='cap')}
    m = model(kind, inputs)
    P = m.Path[0]
    meta = rec['meta']
    a = time.perf_counter()
    s = m.Run[0, 0.0]
    for t in range(meta['T']):
        s.value(t)
    run_s = time.perf_counter() - a
    bad, first, maxrel, bymonth = compare(s, rec, meta['C'], meta['NS'], meta['T'],
                                          np.asarray(P.csa_ccy_a, np.int64))
    h = holdings(s, rec)
    res = dict(check='tape', tape=tape, kind=kind, run_s=run_s, setup_parts=inputs[0]['parts'],
               bad=bad, first={k: str(v)[:400] for k, v in first.items()}, maxrel=maxrel,
               holdings=h, all_bit_equal=(not bad and h['bad'] == 0), rel_by_month=bymonth)
    res['summary'] = dict(bad=bad, holdings_bad=h['bad'], maxrel=maxrel)
    done(res, 'tape', tape, kind)


def alone(kind, p, n):
    sys.setrecursionlimit(100000)
    cap = None if p == 0 else CAP_P1
    inputs = {p: dict(mode='simple', n=n, liab='cap', capture=cap)}
    m = model(kind, inputs)
    got = months(m.Run[p, 0.0])
    got['order'] = np.array([sum(x) * 1000 + len(x) for x in got['order']])
    np.savez(RES / f'alone_{p}_{n}_{kind}{"_plain" if PLAIN else ""}.npz', **got)
    print('alone', p, n, float(got['value'][-1]))


def check_twopaths(kind, n):
    sys.setrecursionlimit(100000)
    inputs = {0: dict(mode='simple', n=n, liab='cap'),
              1: dict(mode='simple', n=n, liab='cap', capture=CAP_P1)}
    m = model(kind, inputs)
    P0, P1 = m.Path[0], m.Path[1]
    s0, s1 = m.Run[0, 0.0], m.Run[1, 0.0]
    for t in range(T):                    # months interleaved across the two paths
        s0.value(t)
        s1.value(t)
    res = dict(check='twopaths', kind=kind, n=n,
               distinct=dict(tables=P0.tb is not P1.tb, books=s0.bk is not s1.bk,
                             value_599=(s0.value(599), s1.value(599))))
    for p, s in ((0, s0), (1, s1)):
        got = months(s)
        got['order'] = np.array([sum(x) * 1000 + len(x) for x in got['order']])
        A = np.load(RES / f'alone_{p}_{n}_{kind}{"_plain" if PLAIN else ""}.npz')
        res[f'path{p}'] = {k: cmp(got[k], A[k]) for k in A.files}
    # a repeat on each path after both ran, and a Bermuda-style trial
    for p in (0, 1):
        b = float(m.Path[p].target0())
        got = months(m.Run[p, b], full=False)
        A = np.load(RES / f'alone_{p}_{n}_{kind}{"_plain" if PLAIN else ""}.npz')
        res[f'path{p}_repeat'] = {k: cmp(got[k], A[k]) for k in ('cash_rep', 'value')}
    keys = [k for k in res if k.startswith('path')]
    res['all_bit_equal'] = allbe({k: res[k] for k in keys})
    res['summary'] = summary({k: res[k] for k in keys})
    done(res, 'twopaths', n, kind)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'simple':
        check_simple(a[1], int(a[2]))
    elif a[0] == 'link':
        check_link(a[1], a[2], int(a[3]))
    elif a[0] == 'tape':
        check_tape(a[1], a[2])
    elif a[0] == 'alone':
        alone(a[1], int(a[2]), int(a[3]))
    elif a[0] == 'sharebook':
        check_sharebook(a[1], int(a[2]))
    elif a[0] == 'twopaths':
        check_twopaths(a[1], int(a[2]))
    else:
        raise SystemExit(__doc__)
