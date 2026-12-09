"""N1: assembly of forms K and C of the simple policy on one path, with normal modelx.

* ``path_arrays(path, spec, S)``  the path's inputs as arrays (References of the models) and
  the kernel's per-path table ``nkern.kbook.PathTab`` (instruments, contexts, receipts, the
  value table).  Built once per path (path-level work, like the reference's pools).
* ``build_k(...)``  form K: Space ``Run`` from ``nform_k`` (an ItemSpace over the run index r;
  each item makes its own kernel book).
* ``build_c(...)``  form C: Space ``Run`` from ``nform_c`` (per-instrument Cells).

The native module is built from ``m2/native`` into ``nhost.NATIVE`` (``ALM_NATIVE``).
"""
import sys

import numpy as np

import env

env.setup()

from almcore import assetlib  # noqa: E402
from almcore.assetlib.attach import _set_arrays  # noqa: E402
from model import helpers as mh  # noqa: E402
import fixedprop2 as fp  # noqa: E402
import nhost  # noqa: E402

G = fp.G


def _nbook(nk, att, R, C, NS):
    b = att.book
    return nk.NBook(_set_arrays(b.a, att.codes), b.pk_lo, b.pk_leg, b.pk_ratio, b.pk_cash_ratio,
                    b.pk_deriv_ratio, att.lg_ccy, att.pk_netting, R, C, NS, False)


def path_arrays(path, spec, S, T=600):
    """(dict of model References, PathTab)."""
    nst = nhost.load()
    from nkern import kbook as kb
    fp.set_costs(S.params)
    C, NS, REP = path.C, path.NS, path.REP
    csa = np.asarray(path.csa_ccy, np.int64)
    decs = [int(d) for d in path.cap.manifest['decisions']]
    atts = [path.opening_book()] + [path.pool(dm)[0] for dm in decs]
    books, cls, hs, lp, cashi, dc, lder, cur0 = [], [], [], [], [], [], [], []
    roff, loff = [0], [0]
    rs_lo, rs_m, rs_v = [], [], []
    cand, cand_lo = [], [0]
    nrs = 0
    for i, att in enumerate(atts):
        b = att.book
        if not np.array_equal(np.asarray(b.pk_leg), np.arange(b.nleg)):
            raise ValueError('kbook assumes one entry per leg, legs in package order')
        R = path.opening_R() if i == 0 else None
        books.append(_nbook(nst, att, R, C, NS))
        c_, h_, l_, k_, _ = fp.attrs(att)
        cls.append(c_)
        hs.append(h_)
        lp.append(l_)
        cashi.append(k_.astype(np.uint8))
        d_ = fp.deriv_ccy(att, csa)
        dc.append(np.full(b.npkg, -1, np.int64) if d_ is None else np.asarray(d_, np.int64))
        lder.append(np.asarray(b.lg_deriv, np.uint8))
        cur0.append(np.asarray(b.a['cf_lo'][:-1], np.int64))
        roff.append(roff[-1] + b.npkg)
        loff.append(loff[-1] + b.nleg)
        if i == 0:
            for _ in range(b.nleg):
                rs_lo.append(nrs)
        else:                                   # receipts of the pool's legs, sparse
            Rp = assetlib.receipts(att, path.fixings, 0, T)
            for l in range(b.nleg):
                rs_lo.append(nrs)
                nz = np.flatnonzero(Rp[l])
                rs_m.append(nz.astype(np.int32))
                rs_v.append(Rp[l, nz])
                nrs += len(nz)
            dm = decs[i - 1]
            pcls, phs, plp, pcash, _ = fp.attrs(att)
            elig = mh.eligible(att, S.params.get('eligible', ())) & pcash
            date = int(path.ctx(dm).date)
            cidx = np.flatnonzero(elig & (plp > date))
            cand.append(cidx.astype(np.int64))
            cand_lo.append(cand_lo[-1] + len(cidx))
    rs_lo.append(nrs)
    dec_of = np.full(T, -1, np.int32)
    for j, dm in enumerate(decs):
        dec_of[dm] = j
    ctxs = [path.ctx(t) for t in range(-1, T)]
    fxf = np.concatenate([np.asarray(path.fxv[t], float) for t in range(-1, T)])
    d = dict(T=T, C=C, NS=NS, REP=REP, G=G, ND=len(decs),
             fx_cost=float(S.params.get('fx_cost', 0.0)), books=books, ctxs=ctxs,
             roff=np.array(roff, np.int64), loff=np.array(loff, np.int64),
             cls=np.concatenate(cls).astype(np.int64), hs=np.concatenate(hs).astype(float),
             lp=np.concatenate(lp).astype(np.int64), cashi=np.concatenate(cashi),
             dc=np.concatenate(dc), lder=np.concatenate(lder),
             rs_lo=np.array(rs_lo, np.int64),
             rs_m=np.concatenate(rs_m) if rs_m else np.zeros(0, np.int32),
             rs_v=np.concatenate(rs_v) if rs_v else np.zeros(0),
             dmon=np.array(decs, np.int32), dec_of=dec_of,
             date=np.array([int(c.date) for c in ctxs], np.int32),
             cand_lo=np.array(cand_lo, np.int64), cand=np.concatenate(cand),
             fxv=fxf, csa_ccy=csa, cur0=np.concatenate(cur0),
             wopen=np.ascontiguousarray(path.cap.universe['opening_weights'], float))
    tb = kb.PathTab(d)
    o = spec.opening
    acc = np.concatenate([np.asarray(path.acc[t], float) for t in range(T)])
    pay = np.concatenate([path.liab_payment(t) for t in range(T)])
    refs = dict(C=C, NS=NS, REP=REP, fx_cost=float(S.params.get('fx_cost', 0.0)),
                min_cash=float(S.params['min_cash']),
                operating_cash=float(S.params['operating_cash']),
                sweep_on=bool(path.defaults['sweep']), ratio=float(o.ratio),
                liab0=float(path.liab_value(-1)), cash0=float(o.cash), acc=acc, pay=pay,
                fxf=fxf, isdec=np.array([spec.is_decision(t) for t in range(T)], np.int64),
                csa_ccy=csa, csa_rate=np.asarray(path.csa_rate_ccy, np.int64))
    # form C's instrument data by global row (roff[book] + row) and global leg
    eoff = np.cumsum([0] + [a.book.nleg for a in atts])
    refs['c_data'] = dict(
        nopen=int(atts[0].book.npkg), NU=int(atts[0].book.npkg) + len(decs) * G, G=G,
        wopen=d['wopen'], dmon=d['dmon'].astype(np.int64), dec=dec_of.astype(np.int64),
        cand_lo=d['cand_lo'], cand=d['cand'], roff=d['roff'], gcls=d['cls'], ghs=d['hs'],
        glp=d['lp'], gcash=d['cashi'].astype(np.int64), gdc=d['dc'],
        gnet=np.concatenate([np.asarray(a.pk_netting, np.int64) for a in atts]),
        gpk_lo=np.concatenate([np.asarray(a.book.pk_lo[:-1], np.int64) + eoff[i]
                               for i, a in enumerate(atts)] + [np.array([eoff[-1]])]),
        ge_ratio=np.concatenate([np.asarray(a.book.pk_ratio, float) for a in atts]),
        ge_ccy=np.concatenate([np.asarray(a.lg_ccy, np.int64) for a in atts]),
        ge_der=np.concatenate([np.asarray(a.book.lg_deriv, np.int64) for a in atts]),
        date=d['date'].astype(np.int64), tol=12.0, DPM=365.25 / 12)
    if S.params['operating_base'] not in ('current', 'auto') or S.params['buffer_use'] != 'cash' \
            or spec.haircuts is not None or spec.merge.on or S.params['between'] != 'fund':
        raise NotImplementedError('kbook covers W1 run 0 settings only (see the record)')
    return refs, tb


def _run_item(r):
    return {'refs': {'bk': KB(tb)}}


def as_refs(d):
    """References for the formula modules: each array Reference is named ``<name>_a`` (read
    through the Cell ``<name>()``, see the end of nform_k / nform_c)."""
    return {(k + '_a' if isinstance(v, np.ndarray) else k): v for k, v in d.items()
            if k != 'c_data'}


def build_k(refs, tb, amounts, name='NK', export=False):
    """Form K: Space ``Run`` (formulas ``nform_k``), an ItemSpace over the run index r.
    ``export``: the PathTab Reference is left None (it holds contexts and kernel books, which
    are not pickled); ``attach`` sets it after the exported or compiled model is imported."""
    import modelx as mx
    import nform_k
    from nkern import kbook as kb
    m = mx.new_model(name)
    m.new_space_from_module(nform_k, name='Run', formula=_run_item,
                            refs={**as_refs(refs), 'nk': kb, 'KB': kb.KBook,
                                  'tb': None if export else tb,
                                  'amounts': np.asarray(amounts, float), 'bk': None})
    return m


def build_c(refs, tb, amounts, name='NC', export=False):
    """Form C: Space ``Run`` (formulas ``nform_c``), an ItemSpace over the run index r."""
    import modelx as mx
    import nform_c
    from nkern import kbook as kb
    base = as_refs(refs)
    m = mx.new_model(name)
    m.new_space_from_module(nform_c, name='Run', formula=_run_item_c,
                            refs={**base, **as_refs(refs['c_data']), 'nk': kb,
                                  'tb': None if export else tb,
                                  'amounts': np.asarray(amounts, float)})
    return m


def _run_item_c(r):
    return None


K_ARRAYS = ('acc', 'pay', 'fxf', 'isdec', 'csa_ccy', 'csa_rate')
C_ARRAYS = K_ARRAYS + ('wopen', 'dmon', 'dec', 'cand_lo', 'cand', 'roff', 'gcls', 'ghs', 'glp',
                       'gcash', 'gdc', 'gnet', 'gpk_lo', 'ge_ratio', 'ge_ccy', 'ge_der', 'date')


def array_cells(names):
    """Spec entries forcing a typed-memoryview result for the array Cells: the usage analysis
    does not prove element-only access where an index contains another array read
    (``fxf()[csa_ccy()[n]]``), and such a Cell would otherwise be an object read."""
    return {nm: {'return_type': 'memoryview'} for nm in names}


def spec_k():
    return {'native_kernels': ['nkern.kbook'],
            'spaces': {'Run': {'cells_param_size': {'t': 600, 'k': 2, 'n': 3, 'g': 9, 'j': 2,
                                                    'i': 5441},
                               'cells': array_cells(K_ARRAYS)}}}


def spec_c(refs, tb, nopen=None):
    """nopen: size the instrument index for an opening book of that many instruments (the
    compiled index is fixed; a 100-instrument run in a 5,000-sized build allocates the larger
    dense stores)."""
    cd = refs['c_data']
    NU = cd['NU'] if nopen is None else nopen + cd['NU'] - cd['nopen']
    big = NU * 601
    return {'native_kernels': ['nkern.kbook'],
            'spaces': {'Run': {
                'cells_param_size': {'t': (-1, 600), 'i': NU, 'k': 2, 'n': 3, 'g': 9, 'it': 5},
                'max_dense_entries': big,
                'cells': {'value_i': {'max_dense_entries': 65536},
                          'trade_i': {'max_dense_entries': 65536}, **array_cells(C_ARRAYS)}}}}


def attach(m, refs, tb, amounts=None):
    """Set the per-path References of an imported (exported or compiled) model (before any
    item is made: a compiled model does not invalidate on a Reference change)."""
    m.Run.tb = tb
    if amounts is not None:
        m.Run.amounts = np.asarray(amounts, float)
    for k, v in as_refs(refs).items():
        setattr(m.Run, k, v)
    if hasattr(m.Run, 'gcls_a'):        # form C: the instrument data of this book
        for k, v in as_refs(refs['c_data']).items():
            setattr(m.Run, k, v)


def read_details(s, form, n, t=137):
    """Every detail Cell once (the compiled sample's reads)."""
    out = {}
    out['cash'] = [s.cash(k, t) for k in range(2)]
    out['class_value'] = [s.class_value(g, t) for g in range(G)]
    out['units'] = [s.units(i, t) for i in (0, 1, n, n + 1)]
    out['value_i'] = [s.value_i(i, t) for i in (0, n)]
    out['trade_i'] = [s.trade_i(i, 11) for i in (0, n)]
    out['sold'] = s.sold(t)
    out['buy_x'] = [s.buy_x(g, 11) for g in range(G)]
    if form == 'K':
        out['cohorts'] = s.cohorts(t)
    return out


def run_months(space, T=600):
    """Evaluate months in order (no deep recursion); returns (cash_rep, value) arrays."""
    cr = np.empty(T)
    v = np.empty(T)
    for t in range(T):
        v[t] = space.value(t)
        cr[t] = space.cash_rep(t)
    return cr, v
