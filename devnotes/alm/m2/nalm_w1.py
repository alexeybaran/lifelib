"""W1: assembly of the kernel-held book on the real state (``nform_w1``) with normal modelx.

* ``open_path(run, n)``          the path (and its 100-instrument sample when n < 5000).
* ``path_tab(path, rec)``        the run's References (arrays) and the kernel's path-and-tape
  table ``nkern.kreal.WTab`` from a recorded tape (``wtape.py``): the source books (opening book
  or Position cohorts, every cohort bought), their sparse receipts, per-row attributes
  (last payment, liquidity rank, derivative type, package currency, netting set, CSA currency of
  the derivative legs, haircut patterns, origins, rating class, bond half-spread), FX by month,
  the haircut rate tables, the tape (decision and reinvestment plans) and the opening.  Built
  once per path and tape; ``parts`` receives the seconds of its parts.
* ``build(refs, tb, export=False)``  Space ``Run`` (formulas ``nform_w1``): an ItemSpace over a
  trial key ``b`` (``Run[b]``); each item makes its own kernel book.
* ``attach(m, refs, tb)``        per-path References of an imported (exported or compiled) model.
* ``spec(refs)``                 the modelx-cython spec.

Only ordinary modelx assembles here; the month's figures are Cells (``nform_w1``) and the book
is kernel state (``nkern.kreal``).
"""
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np

os.environ.setdefault('ALM_NATIVE', '/root/alm_build/m2/w1/native')

import env  # noqa: E402

env.setup()

from almcore.assetlib.attach import _set_arrays  # noqa: E402
from almcore.portfoliolib import decision as pdec  # noqa: E402
import pathdata  # noqa: E402
import nhost  # noqa: E402
import step as st  # noqa: E402

TAPES = Path(os.environ.get('W1_TAPES', '/root/alm_build/m2/w1/tapes'))
P1 = Path(__file__).resolve().parents[1] / 'experiments' / 'm2' / 'p1'
_pc = time.perf_counter
G = 9
ARRAYS = ('acc', 'pay', 'fxf', 'isdec', 'tpk', 'lastdec', 'hb', 'hbd', 'csa_ccy', 'csa_rate',
          'coll0')


def load_tape(name):
    with open(TAPES / f'{name}.pkl', 'rb') as f:
        return pickle.load(f)


def open_path(run, n=5000):
    path = pathdata.PathData(env.CAPTURE, run)
    if n < 5000:
        if str(P1 / 'f6') not in sys.path:
            sys.path.insert(0, str(P1 / 'f6'))
        import booksample
        booksample.apply(path, n)
    return path


def kernel():
    nhost.load()
    from nkern import kreal
    return kreal


def _nbook(nk, att, C, NS):
    b = att.book
    if not np.array_equal(np.asarray(b.pk_leg), np.arange(b.nleg)):
        raise ValueError('kreal assumes one entry per leg, legs in package order')
    return nk.NBook(_set_arrays(b.a, att.codes), b.pk_lo, b.pk_leg, b.pk_ratio, b.pk_cash_ratio,
                    b.pk_deriv_ratio, att.lg_ccy, att.pk_netting, None, C, NS, False)


def rating_class(book):
    from almcore.portfoliolib.decision import Codes
    codes = Codes()
    return np.array([codes.ratings.index(c.get('rating')) if c.get('rating') in codes.ratings
                     else 8 for c in book.contracts[:book.npkg]], np.int64)


def path_tab(path, rec, parts=None):
    """(dict of model References, WTab) for the recorded run ``rec`` (``load_tape``)."""
    p = {} if parts is None else parts
    a0 = _pc()
    nst = nhost.load()
    from nkern import kbook as kb
    from nkern import kreal as kr
    meta, tape, op = rec['meta'], rec['tape'], rec['opening']
    T, C, NS, REP, v0 = meta['T'], meta['C'], meta['NS'], meta['REP'], meta['v0']
    if v0 != 0:
        raise NotImplementedError('W1 runs start at month 0')
    prm = meta['params']
    csa = np.asarray(path.csa_ccy, np.int64)
    decs = set(meta['decisions'])
    # ---- the source books
    a = _pc()
    srcs = []                                   # (attached book, m0)
    if op['kind'] == 'scaled':
        srcs.append((path.opening_book(), -1))
    else:
        for cid, b, u, e in op['cohorts']:
            srcs.append((path.attach(b, f'opening cohort {cid}'), -1))
    kind = np.zeros(T, np.int32)
    for t in sorted(tape):
        r = tape[t]
        kind[t] = 1 if t in decs else (2 if r['method'] == 'reinvest' else 3)
        if kind[t] in (1, 2):
            for cid, b, u in r['new']:
                srcs.append((path.attach(b, f'cohort {cid}'), t))
    p['attach'] = _pc() - a
    a = _pc()
    ctxs = [path.ctx(t) for t in range(-1, T)]
    p['contexts'] = _pc() - a
    hc = meta['haircuts']
    sth = type('S', (), {})()
    sth.bond_cost = float(prm.get('bond_cost', 0.001))
    sth.bond_half_spread = tuple(prm.get('bond_half_spread', ()))
    books, roff, loff, m0 = [], [0], [0], []
    rlo, rm, rv = [], [], []
    cols = {k: [] for k in ('lp', 'liq', 'dtype', 'pkccy', 'net', 'dc', 'org0', 'org1', 'cls',
                            'hs0', 'hasderp', 'lder')}
    masks = {'receipts': [], 'sales': []}
    t_nb = t_rec = t_attr = 0.0
    for att, m in srcs:
        b = att.book
        a = _pc()
        books.append(_nbook(nst, att, C, NS))
        t_nb += _pc() - a
        a = _pc()
        R = path.opening_R() if (op['kind'] == 'scaled' and not m0) else path.receipts_table(att)
        lo_, mo_, va_ = kb.sparse_rows(np.ascontiguousarray(R, float))
        rlo.append(np.ascontiguousarray(lo_, np.int64))
        rm.append(np.ascontiguousarray(mo_, np.int32))
        rv.append(np.ascontiguousarray(va_, float))
        t_rec += _pc() - a
        a = _pc()
        m0.append(m)
        roff.append(roff[-1] + b.npkg)
        loff.append(loff[-1] + b.nleg)
        cols['lp'].append(np.asarray(b.pk_last_pay, np.int64))
        cols['liq'].append(np.asarray(b.pk_liq_rank, np.int64))
        cols['dtype'].append(np.asarray(pdec.deriv_type(b), np.int64))
        cols['pkccy'].append(np.asarray(att.pk_ccy, np.int64))
        net = np.asarray(att.pk_netting, np.int64)
        cols['net'].append(net)
        cols['dc'].append(np.where(net >= 0, csa[np.maximum(net, 0)], -1).astype(np.int64))
        cols['org0'].append(np.asarray(b.pk_origin[:, 0], np.int64))
        cols['org1'].append(np.asarray(b.pk_origin[:, 1], np.int64))
        cols['cls'].append(rating_class(b))
        cols['hs0'].append(np.asarray(pdec.bond_half_spread(b, sth), float))
        cols['hasderp'].append(np.asarray(b.pk_has_deriv, np.uint8))
        cols['lder'].append(np.asarray(b.lg_deriv, np.uint8))
        if hc is not None:
            for on in masks:
                masks[on].append(hc.masks(att, on))
        t_attr += _pc() - a
    p['nbooks'] = t_nb
    p['receipts'] = t_rec
    p['attrs'] = t_attr
    a = _pc()
    nrow = roff[-1]
    d = {k: np.ascontiguousarray(np.concatenate(v)) for k, v in cols.items()}
    # ---- haircut tables: (rule pattern, months held) per 'receipts' / 'sales', one table
    hp = {}
    tabs = []
    npat = 0
    grid = None
    for on in ('receipts', 'sales'):
        if hc is None or not hc.any(on):
            hp[on] = np.full(nrow, -1, np.int64)
            continue
        mk = []
        for j, (r, _, mx) in enumerate(masks[on][0]):
            mk.append((r, np.concatenate([ms[j][1] for ms in masks[on]]), mx))
        pid, grid, lo, table = st._haircut_table(tuple(mk), nrow)
        hp[on] = (pid + npat).astype(np.int64)
        npat += table.shape[0]
        tabs.append(table)
    if tabs:
        htab = np.ascontiguousarray(np.vstack(tabs), float).ravel()
        hc_lo, hc_hi, hc_G, hc_pre = int(grid[0]), int(grid[-2]), len(grid), int(grid[-1])
    else:
        htab, hc_lo, hc_hi, hc_G, hc_pre = np.zeros(1), -1, 1300, 1303, 10 ** 6
    # ---- the tape
    sc, sr, sd, slo = [], [], [], [0]
    ff, ft, fa, fr, flo = [], [], [], [], [0]
    nid, nsrc, nulo, nu, nlo = [], [], [], [], [0]
    cost = np.zeros(T * C)
    fcr = np.zeros(T)
    si = len(srcs) - sum(len(tape[t]['new']) for t in tape if kind[t] in (1, 2))
    ulen = 0
    for t in range(T):
        r = tape.get(t)
        if r is not None and kind[t] in (1, 2):
            sc.append(r['sell_cohort'])
            sr.append(r['sell_row'])
            sd.append(r['sell_dq'])
            ff.append(r['fx_from'])
            ft.append(r['fx_to'])
            fa.append(r['fx_amount'])
            fr.append(r['fx_rate'])
            cost[t * C:(t + 1) * C] = r['cost']
            fcr[t] = r['fx_cost_rate']
            for cid, b, u in r['new']:
                nid.append(cid)
                nsrc.append(si)
                si += 1
                nulo.append(ulen)
                ulen += len(u)
                nu.append(np.asarray(u, float))
            slo.append(slo[-1] + len(r['sell_cohort']))
            flo.append(flo[-1] + len(r['fx_from']))
            nlo.append(nlo[-1] + len(r['new']))
        else:
            slo.append(slo[-1])
            flo.append(flo[-1])
            nlo.append(nlo[-1])
    cat = lambda xs, dt: np.ascontiguousarray(np.concatenate(xs).astype(dt)) if xs \
        else np.zeros(1, dt)   # noqa: E731
    isdec = np.array([1 if t in decs else 0 for t in range(T)], np.int32)
    # ---- opening
    if op['kind'] == 'scaled':
        opd = dict(op_kind=0, wopen=np.ascontiguousarray(path.cap.universe['opening_weights'], float),
                   op_id=np.zeros(1, np.int64), op_src=np.zeros(1, np.int32),
                   op_ulo=np.zeros(1, np.int64), op_u=np.zeros(1), op_e=np.zeros(1),
                   op_hase=np.zeros(1, np.int32), op_cash=np.zeros(C))
    else:
        ulo, us, es, he = [], [], [], []
        k = 0
        for cid, b, u, e in op['cohorts']:
            ulo.append(k)
            k += len(u)
            us.append(np.asarray(u, float))
            es.append(np.asarray(e, float) if e is not None else np.zeros(len(u)))
            he.append(1 if e is not None else 0)
        opd = dict(op_kind=1, wopen=np.zeros(1),
                   op_id=np.array([c[0] for c in op['cohorts']], np.int64),
                   op_src=np.arange(len(op['cohorts']), dtype=np.int32),
                   op_ulo=np.array(ulo, np.int64), op_u=np.ascontiguousarray(np.concatenate(us)),
                   op_e=np.ascontiguousarray(np.concatenate(es)), op_hase=np.array(he, np.int32),
                   op_cash=np.ascontiguousarray(op['cash'], float))
    fxf = np.ascontiguousarray(np.concatenate([np.asarray(path.fxv[t], float)
                                               for t in range(-1, T)]))
    fxt = np.ascontiguousarray(np.array([[c.fx_today(k) for k in range(C)] for c in ctxs],
                                        float).ravel())
    merge = meta['merge']
    d.update(T=T, C=C, NS=NS, REP=REP, v0=v0, books=books, ctxs=ctxs,
             m0=np.array(m0, np.int64), roff=np.array(roff, np.int64),
             loff=np.array(loff, np.int64), rlo=rlo, rm=rm, rv=rv,
             hprec=hp['receipts'], hpsal=hp['sales'], fxv=fxf, fxt=fxt,
             date=np.array([int(c.date) for c in ctxs], np.int32),
             hc_on=int(hc is not None), hc_run=int(hc is not None and hc.clock == 'run'),
             hc_lo=hc_lo, hc_hi=hc_hi, hc_G=hc_G, hc_pre=hc_pre, htab=htab,
             sale_mode={'pro_rata': 0, 'priority': 1}[prm['sale_mode']],
             fx_cost=float(prm['fx_cost']), swap_bp=float(prm['swap_cost_bp_yr']),
             xccy_bp=float(prm['xccy_cost_bp_yr']),
             m_on=int(merge[0]), m_at_dec=int(merge[1]), m_thr=int(merge[2]),
             isdec=isdec, tp_kind=kind,
             tp_slo=np.array(slo, np.int64), tp_sc=cat(sc, np.int64), tp_sr=cat(sr, np.int64),
             tp_sd=cat(sd, float), tp_cost=np.ascontiguousarray(cost),
             tp_flo=np.array(flo, np.int64), tp_ff=cat(ff, np.int64), tp_ft=cat(ft, np.int64),
             tp_fa=cat(fa, float), tp_fr=cat(fr, float), tp_fcr=fcr,
             tp_nlo=np.array(nlo, np.int64), tp_nid=np.array(nid or [0], np.int64),
             tp_nsrc=np.array(nsrc or [0], np.int32), tp_ulo=np.array(nulo or [0], np.int64),
             tp_u=cat(nu, float), **opd)
    p['arrays'] = _pc() - a
    a = _pc()
    tb = kr.WTab(d)
    p['wtab'] = _pc() - a
    # ---- References of the month layer
    a = _pc()
    acc = np.concatenate([np.asarray(path.acc[t], float) for t in range(T)])
    pay = np.zeros(T * C)
    pay[np.arange(T) * C + REP] = [path.payment[t] for t in range(T)]
    lastdec = np.full(T, -1, np.int64)
    hb = np.zeros(T)
    hbd = np.zeros(T)
    hbo = meta['held_buffer_open'] or 0.0
    last, lb = -1, hbo
    for t in range(T):
        lastdec[t] = last
        hb[t] = lb
        if isdec[t]:
            last = t
            x = rec['held_buffer'].get(t)
            lb = 0.0 if x is None else float(x)
            hbd[t] = lb
    coll0 = np.zeros(NS)
    has_coll0 = 0
    if op['kind'] == 'position' and op.get('collateral'):
        oc = np.asarray(meta['opening_coll'], float)
        coll0 = np.array([oc[n, csa[n]] for n in range(NS)])
        has_coll0 = 1
    if op['kind'] == 'scaled':
        target, cash0 = float(op['target']), float(op['cash'])
    else:
        target, cash0 = 0.0, 0.0
    refs = dict(C=C, NS=NS, REP=REP, fx_cost=float(prm['fx_cost']),
                min_cash=float(prm['min_cash']), operating_cash=float(prm['operating_cash']),
                ob_dec=int(prm['operating_base'] == 'decision'),
                margin=int(prm['buffer_use'] == 'margin'),
                sweep_on=bool(meta['sweep']), target0=target, cash0=cash0, has_coll0=has_coll0,
                acc=acc, pay=pay, fxf=fxf, isdec=isdec.astype(np.int64),
                tpk=kind.astype(np.int64), lastdec=lastdec, hb=hb, hbd=hbd,
                csa_ccy=csa, csa_rate=np.asarray(path.csa_rate_ccy, np.int64), coll0=coll0)
    if prm['operating_base'] not in ('current', 'decision', 'auto') \
            or prm['buffer_use'] not in ('cash', 'margin'):
        raise NotImplementedError(f'operating base {prm["operating_base"]!r}, buffer use '
                                  f'{prm["buffer_use"]!r}')
    if prm['operating_base'] == 'auto':
        refs['ob_dec'] = int(meta['valuation'] != 'all')
    p['refs'] = _pc() - a
    p['total'] = _pc() - a0
    return refs, tb


def _run_item(b):
    return {'refs': {'bk': WB(tb, b)}}


def as_refs(d):
    return {(k + '_a' if isinstance(v, np.ndarray) else k): v for k, v in d.items()}


def build(refs, tb, name='NW1', export=False):
    import modelx as mx
    import nform_w1
    kr = kernel()
    m = mx.new_model(name)
    m.new_space_from_module(nform_w1, name='Run', formula=_run_item,
                            refs={**as_refs(refs), 'nk': kr, 'WB': kr.WBook,
                                  'tb': None if export else tb, 'bk': None})
    return m


def spec(refs, T=600):
    return {'native_kernels': ['nkern.kreal'],
            'spaces': {'Run': {'cells_param_size': {'t': T, 'k': refs['C'], 'n': refs['NS'],
                                                    'g': G, 'j': 64, 'r': 32768},
                               'cells': {nm: {'return_type': 'memoryview'} for nm in ARRAYS}}}}


def attach(m, refs, tb):
    m.Run.tb = tb
    for k, v in as_refs(refs).items():
        setattr(m.Run, k, v)
