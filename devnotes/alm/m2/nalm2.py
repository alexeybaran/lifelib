"""N2: assembly of form K (``nform_k2``) on one path, with normal modelx.

* ``path_arrays(path, spec, S)``  the path's inputs as arrays (References of the model) and the
  kernel's per-path table ``nkern.kbook.PathTab``: N1's ``nalm.path_arrays`` for form K only,
  with the pool receipts made sparse natively per pool (``kbook.sparse_rows``), not per leg.
  Built once per path.  ``parts`` (a dict) receives the seconds of its parts.
* ``build(refs, tb, export=False)``  Space ``Run`` from ``nform_k2``: an ItemSpace over the
  opening amount b (``Run[b]``; each item makes its own kernel book).
* ``attach(m, refs, tb)``  the per-path References of an imported (exported or compiled) model.
* ``fill(tb, nthreads)``  the opening book's values for every month a run can hold a row
  (``kbook.fill_open``), before the first run; optional (runs value lazily what is missing).
"""
import time

import numpy as np

import env

env.setup()

from almcore import assetlib  # noqa: E402
from almcore.assetlib.attach import _set_arrays  # noqa: E402
from model import helpers as mh  # noqa: E402
import fixedprop2 as fp  # noqa: E402
import nhost  # noqa: E402

G = fp.G
_pc = time.perf_counter


def _nbook(nk, att, R, C, NS):
    b = att.book
    return nk.NBook(_set_arrays(b.a, att.codes), b.pk_lo, b.pk_leg, b.pk_ratio, b.pk_cash_ratio,
                    b.pk_deriv_ratio, att.lg_ccy, att.pk_netting, R, C, NS, False)


def path_arrays(path, spec, S, T=600, parts=None):
    """(dict of model References, PathTab)."""
    p = {} if parts is None else parts
    a0 = _pc()
    nst = nhost.load()
    from nkern import kbook as kb
    if S.params['operating_base'] not in ('current', 'auto') or S.params['buffer_use'] != 'cash' \
            or spec.haircuts is not None or spec.merge.on or S.params['between'] != 'fund':
        raise NotImplementedError('kbook covers W1 run 0 settings only (see the N1 record)')
    fp.set_costs(S.params)
    C, NS, REP = path.C, path.NS, path.REP
    csa = np.asarray(path.csa_ccy, np.int64)
    decs = [int(d) for d in path.cap.manifest['decisions']]
    a = _pc()
    atts = [path.opening_book()] + [path.pool(dm)[0] for dm in decs]
    p['attach'] = _pc() - a
    a = _pc()
    ctxs = [path.ctx(t) for t in range(-1, T)]
    p['contexts'] = _pc() - a
    a = _pc()
    R0 = path.opening_R()
    p['opening_receipts'] = _pc() - a
    books, cls, hs, lp, cashi, dc, lder, cur0 = [], [], [], [], [], [], [], []
    roff, loff = [0], [0]
    rs_lo, rs_m, rs_v = [np.zeros(atts[0].book.nleg, np.int64)], [], []
    cand, cand_lo = [], [0]
    nrs = 0
    t_attr = t_rec = t_nb = 0.0
    for i, att in enumerate(atts):
        b = att.book
        if not np.array_equal(np.asarray(b.pk_leg), np.arange(b.nleg)):
            raise ValueError('kbook assumes one entry per leg, legs in package order')
        a = _pc()
        books.append(_nbook(nst, att, R0 if i == 0 else None, C, NS))
        t_nb += _pc() - a
        a = _pc()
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
        t_attr += _pc() - a
        if i > 0:                               # receipts of the pool's legs, sparse
            a = _pc()
            Rp = assetlib.receipts(att, path.fixings, 0, T)
            lo_, mi, va = kb.sparse_rows(np.ascontiguousarray(Rp, float))   # by leg, months up
            rs_lo.append(nrs + lo_[:-1])
            rs_m.append(mi)
            rs_v.append(va)
            nrs += int(lo_[-1])
            dm = decs[i - 1]
            elig = mh.eligible(att, S.params.get('eligible', ())) & k_
            date = int(ctxs[dm + 1].date)
            cidx = np.flatnonzero(elig & (l_ > date))
            cand.append(cidx.astype(np.int64))
            cand_lo.append(cand_lo[-1] + len(cidx))
            t_rec += _pc() - a
    rs_lo.append(np.array([nrs], np.int64))
    p['nbooks'] = t_nb
    p['attrs'] = t_attr
    p['pool_receipts_candidates'] = t_rec
    a = _pc()
    dec_of = np.full(T, -1, np.int32)
    dec_of[np.array(decs)] = np.arange(len(decs), dtype=np.int32)
    fxf = np.concatenate([np.asarray(path.fxv[t], float) for t in range(-1, T)])
    d = dict(T=T, C=C, NS=NS, REP=REP, G=G, ND=len(decs),
             fx_cost=float(S.params.get('fx_cost', 0.0)), books=books, ctxs=ctxs,
             roff=np.array(roff, np.int64), loff=np.array(loff, np.int64),
             cls=np.concatenate(cls).astype(np.int64), hs=np.concatenate(hs).astype(float),
             lp=np.concatenate(lp).astype(np.int64), cashi=np.concatenate(cashi),
             dc=np.concatenate(dc), lder=np.concatenate(lder),
             rs_lo=np.concatenate(rs_lo).astype(np.int64),
             rs_m=np.concatenate(rs_m) if rs_m else np.zeros(0, np.int32),
             rs_v=np.concatenate(rs_v) if rs_v else np.zeros(0),
             dmon=np.array(decs, np.int32), dec_of=dec_of,
             date=np.array([int(c.date) for c in ctxs], np.int32),
             cand_lo=np.array(cand_lo, np.int64), cand=np.concatenate(cand),
             fxv=fxf, csa_ccy=csa, cur0=np.concatenate(cur0),
             wopen=np.ascontiguousarray(path.cap.universe['opening_weights'], float))
    p['arrays'] = _pc() - a
    a = _pc()
    tb = kb.PathTab(d)
    p['pathtab'] = _pc() - a
    a = _pc()
    o = spec.opening
    acc = np.concatenate([np.asarray(path.acc[t], float) for t in range(T)])
    pay = np.zeros(T * C)
    pay[np.arange(T) * C + REP] = [path.payment[t] for t in range(T)]
    refs = dict(C=C, NS=NS, REP=REP, fx_cost=float(S.params.get('fx_cost', 0.0)),
                min_cash=float(S.params['min_cash']),
                operating_cash=float(S.params['operating_cash']),
                sweep_on=bool(path.defaults['sweep']), ratio=float(o.ratio),
                liab0=float(path.liab_value(-1)), cash0=float(o.cash), acc=acc, pay=pay,
                fxf=fxf, isdec=np.array([spec.is_decision(t) for t in range(T)], np.int64),
                csa_ccy=csa, csa_rate=np.asarray(path.csa_rate_ccy, np.int64))
    p['refs'] = _pc() - a
    p['total'] = _pc() - a0
    return refs, tb


def _run_item(b):
    return {'refs': {'bk': KB(tb, b)}}


def as_refs(d):
    """References for the formula module: each array Reference is named ``<name>_a`` (read
    through the Cell ``<name>()``, see the end of nform_k2)."""
    return {(k + '_a' if isinstance(v, np.ndarray) else k): v for k, v in d.items()}


def build(refs, tb, name='NK2', export=False):
    """Space ``Run`` (formulas ``nform_k2``), an ItemSpace over the opening amount b.
    ``export``: the PathTab Reference is left None (contexts and kernel state are not pickled);
    ``attach`` sets it after the exported or compiled model is imported."""
    import modelx as mx
    import nform_k2
    from nkern import kbook as kb
    m = mx.new_model(name)
    m.new_space_from_module(nform_k2, name='Run', formula=_run_item,
                            refs={**as_refs(refs), 'nk': kb, 'KB': kb.KBook,
                                  'tb': None if export else tb, 'bk': None})
    return m


ARRAYS = ('acc', 'pay', 'fxf', 'isdec', 'csa_ccy', 'csa_rate')


def spec():
    return {'native_kernels': ['nkern.kbook'],
            'spaces': {'Run': {'cells_param_size': {'t': 600, 'k': 2, 'n': 3, 'g': 9, 'j': 2,
                                                    'i': 5441},
                               'cells': {nm: {'return_type': 'memoryview'} for nm in ARRAYS}}}}


def attach(m, refs, tb):
    """Set the per-path References of an imported (exported or compiled) model (before any
    item is made: a compiled model does not invalidate on a Reference change)."""
    m.Run.tb = tb
    for k, v in as_refs(refs).items():
        setattr(m.Run, k, v)


def fill(tb, nthreads=1):
    from nkern import kbook as kb
    return kb.fill_open(tb, nthreads)


def run_months(space, T=600):
    """Evaluate months in order; returns (cash_rep, value) arrays."""
    cr = np.empty(T)
    v = np.empty(T)
    for t in range(T):
        v[t] = space.value(t)
        cr[t] = space.cash_rep(t)
    return cr, v
