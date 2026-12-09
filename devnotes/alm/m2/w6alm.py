"""W6: assembly of forms K, C and K+ of the simple policy under numerical contract (b), on one
path, with normal modelx.

* ``path_arrays(path, spec, S, parts)``  N2's path set-up (``nalm2.path_arrays``: PathTab with
  native sparse pool receipts, contexts, References), plus what form C reads (each instrument's
  attributes by global row and leg, as N1's ``c_data``) and the opening rows that can be held
  after each month (``oal_lo``, ``oal``; read by all three forms).  Built once per path; its
  parts are timed into ``parts``.
* ``build(form, refs, tb, export=False)``  Space ``Run`` from ``nform_kb`` (K), ``nform_cb`` (C)
  or ``nform_kpb`` (K+): an ItemSpace over the opening amount b (``Run[b]``, b = 0: ratio x
  liabilities); in K and K+ each item makes its own kernel book (``nkern.kbookb.KBookB``).
* ``attach(m, refs, tb)``  the per-path References of an imported (exported or compiled) model.
* ``spec(form, numax)``  the modelx-cython spec; ``numax`` the declared maximum of the
  instrument index (opening rows + new issues): one build serves every book up to it.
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
NONE = 1 << 30          # "no candidate" (an int Cell never returns -1: Cython's error value)
_pc = time.perf_counter
FORMS = {'K': 'nform_kb', 'C': 'nform_cb', 'KP': 'nform_kpb', 'CT': 'nform_cbt'}


def _nbook(nk, att, R, C, NS):
    b = att.book
    return nk.NBook(_set_arrays(b.a, att.codes), b.pk_lo, b.pk_leg, b.pk_ratio, b.pk_cash_ratio,
                    b.pk_deriv_ratio, att.lg_ccy, att.pk_netting, R, C, NS, False)


def path_arrays(path, spec, S, T=600, parts=None):
    """(dict of model References, PathTab).  N2's set-up, statement for statement, plus form C's
    instrument data and the held-row lists (timed as ``c_data`` and ``held_lists``)."""
    p = {} if parts is None else parts
    a0 = _pc()
    nst = nhost.load()
    from nkern import kbook as kb
    if S.params['operating_base'] not in ('current', 'auto') or S.params['buffer_use'] != 'cash' \
            or spec.haircuts is not None or spec.merge.on or S.params['between'] != 'fund':
        raise NotImplementedError('kbookb covers W1 run 0 settings only (see the N1 record)')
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
            lo_, mi, va = kb.sparse_rows(np.ascontiguousarray(Rp, float))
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
    # the opening rows that can be held after month t (t = -1 .. T - 1 at t + 1): a weight, and
    # (t >= 0) not matured at the close of t (lp > date[t + 1]); ascending rows
    a = _pc()
    nopen = int(atts[0].book.npkg)
    lp0 = d['lp'][:nopen]
    w0 = d['wopen'] != 0.0
    lists = [np.flatnonzero(w0)] + [np.flatnonzero(w0 & (lp0 > d['date'][t + 1]))
                                    for t in range(T)]
    refs['oal_lo'] = np.concatenate([[0], np.cumsum([len(x) for x in lists])]).astype(np.int64)
    refs['oal'] = np.concatenate(lists).astype(np.int64)
    p['held_lists'] = _pc() - a
    # form C's instrument data by global row (roff[book] + row) and global leg
    a = _pc()
    eoff = np.cumsum([0] + [x.book.nleg for x in atts])
    refs.update(
        nopen=nopen, G=G, ND=len(decs), NONE=NONE, tol=12.0, DPM=365.25 / 12,
        wopen=d['wopen'], dmon=d['dmon'].astype(np.int64), dec=dec_of.astype(np.int64),
        cand_lo=d['cand_lo'], cand=d['cand'], roff=d['roff'], gcls=d['cls'], ghs=d['hs'],
        glp=d['lp'], gcash=d['cashi'].astype(np.int64), gdc=d['dc'],
        # netting set of the row; NONE (not -1) for none: a typed array read returning -1 makes
        # the compiled code ask PyErr_Occurred (Cython's except? -1), once per read
        gnet=_none_for_neg(np.concatenate([np.asarray(x.pk_netting, np.int64) for x in atts])),
        gpk_lo=np.concatenate([np.asarray(x.book.pk_lo[:-1], np.int64) + eoff[i]
                               for i, x in enumerate(atts)] + [np.array([eoff[-1]])]),
        ge_ratio=np.concatenate([np.asarray(x.book.pk_ratio, float) for x in atts]),
        ge_ccy=np.concatenate([np.asarray(x.lg_ccy, np.int64) for x in atts]),
        ge_der=np.concatenate([np.asarray(x.book.lg_deriv, np.int64) for x in atts]),
        date=d['date'].astype(np.int64))
    p['c_data'] = _pc() - a
    p['total'] = _pc() - a0
    return refs, tb


def _none_for_neg(a):
    return np.where(a < 0, NONE, a).astype(np.int64)


def fill(tb, nthreads=1):
    """The opening book's values for every month a run can hold a row (N2's fill), before the
    first run; every form reads the same table."""
    from nkern import kbook as kb
    return kb.fill_open(tb, nthreads)


def _run_item_k(b):
    return {'refs': {'bk': KB(tb, b, oal_lo_a, oal_a)}}


def _run_item_c(b):
    return None


def as_refs(d):
    """References for the formula modules: each array Reference is named ``<name>_a`` (read
    through the zero-argument Cell ``<name>()``)."""
    return {(k + '_a' if isinstance(v, np.ndarray) else k): v for k, v in d.items()}


def build(form, refs, tb, name=None, export=False):
    """Space ``Run`` from the form's module, an ItemSpace over the opening amount b.
    ``export``: the PathTab Reference is left None (contexts and kernel state are not pickled);
    ``attach`` sets it after the exported or compiled model is imported."""
    import importlib
    import modelx as mx
    from nkern import kbookb as kbb
    mod = importlib.import_module(FORMS[form])
    m = mx.new_model(name or ('W6' + form))
    r = {**as_refs(refs), 'nk': kbb, 'tb': None if export else tb}
    if form == 'K':
        r = {k: v for k, v in r.items() if k in K_REFS}
    if form in ('K', 'KP'):
        r.update(KB=kbb.KBookB, bk=None)
        f = _run_item_k
    else:
        f = _run_item_c
    m.new_space_from_module(mod, name='Run', formula=f, refs=r)
    return m


def attach(m, refs, tb):
    """Set the per-path References of an imported (exported or compiled) model (before any item
    is made: a compiled model does not invalidate on a Reference change)."""
    m.Run.tb = tb
    for k, v in as_refs(refs).items():
        if hasattr(m.Run, k):
            setattr(m.Run, k, v)


K_REFS = ('C', 'NS', 'REP', 'fx_cost', 'min_cash', 'operating_cash', 'sweep_on', 'ratio', 'liab0',
          'cash0', 'acc_a', 'pay_a', 'fxf_a', 'isdec_a', 'csa_ccy_a', 'csa_rate_a', 'oal_lo_a',
          'oal_a', 'nk', 'tb')
ARRAYS_K = ('acc', 'pay', 'fxf', 'isdec', 'csa_ccy', 'csa_rate', 'oal_lo', 'oal')
ARRAYS_C = ARRAYS_K + ('wopen', 'dmon', 'dec', 'cand_lo', 'cand', 'roff', 'gcls', 'ghs', 'glp',
                       'gcash', 'gdc', 'gnet', 'gpk_lo', 'ge_ratio', 'ge_ccy', 'ge_der', 'date')

ARRAYS_KP = ARRAYS_K + ('wopen', 'dmon', 'dec', 'roff', 'gcls', 'glp', 'gcash', 'gpk_lo', 'ge_ratio',
                        'ge_ccy', 'date')


def spec(form, numax=5441, nq=441, nd=49):
    """modelx-cython spec.  ``numax``: the declared maximum of the instrument index (opening
    rows + new issues; 5,441 = the reference book's 5,000 + 49 decisions x 9 classes)."""
    arrays = {'K': ARRAYS_K, 'C': ARRAYS_C, 'KP': ARRAYS_KP, 'CT': ARRAYS_C}[form]
    cells = {nm: {'return_type': 'memoryview'} for nm in arrays}
    sizes = {'t': (-1, 600), 'k': 2, 'n': 3, 'g': 9, 'it': 5, 'j': nd, 'q': nq, 'i': numax}
    sp = {'cells_param_size': sizes, 'cells': cells}
    if form in ('C', 'KP', 'CT'):
        sp['max_dense_entries'] = numax * 601
    return {'native_kernels': ['nkern.kbookb'], 'spaces': {'Run': sp}}


def run_months(space, T=600):
    """Evaluate months in order; returns (cash_rep, value) arrays."""
    cr = np.empty(T)
    v = np.empty(T)
    for t in range(T):
        v[t] = space.value(t)
        cr[t] = space.cash_rep(t)
    return cr, v
