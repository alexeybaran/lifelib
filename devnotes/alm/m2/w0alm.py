"""W0: the base asset model, assembled with ordinary modelx.

Model ``W0`` (``build``):

* ``Book[k]``     an ItemSpace over the book key k (no Cells): one item per book, whose
  Reference ``shared`` (``w0path.BookData``, made from the book registry ``books``) holds what
  does not depend on the scenario -- the opening book and the struck pools with their native
  books (instrument data, cash-flow schedules), per-row attributes, candidates, decision months,
  the receipts on the book's fixings -- read only by every path item on the book.
* ``Path[p]``     an ItemSpace over the path (scenario) key p (formulas ``w0pathf``): one item
  per path, whose formula makes the path's References from the path registry (``inputs``, a
  dict {p: entry}, see ``w0path``) with ``setup.make`` -- the kernel's path table (the
  scenario's contexts and the value table, over the book item's shared arrays; or a whole tape
  table), the liability source, the runs' scalars and read-only arrays; its Cells are the
  liability link.  A scenario is the book's captured path, a stand-in shift, or plain arrays.
* ``Run[p, b]``   an ItemSpace over the path and the opening amount b (formulas ``w0form``): one
  item per run, path and Bermuda trial, whose formula makes the run's own kernel book
  ``WB(Path[p].tb, p, b)`` and copies the path item's values; ``Path`` is a Reference of
  ``Run`` to the Space ``Path``.

Nothing mutable is shared between items except the path table (read-only to the runs; its
value table is a cache of values that do not depend on the run).

* ``build(inputs, export=False)``  the model (``export``: ``inputs`` left None).
* ``attach(m, inputs, books=None)`` the registries of an imported (exported or compiled)
  model, before any item is made.
* ``spec(T, C, NS)``               the modelx-cython spec.
* ``run_months(run)``              (cash_rep, value) by month.
"""
import os

import numpy as np

os.environ.setdefault('ALM_NATIVE', '/root/alm_build/m2/w0/native')

import w0path  # noqa: E402

G = 9
RUN_ARRAYS = w0path.ARRAYS + ('lpay',)
RUN_SCALARS = ('pol', 'fx_cost', 'min_cash', 'operating_cash', 'ob_dec', 'margin', 'sweep_on',
               'cash0', 'has_coll0')


def _book_item(k):
    return {'refs': {'shared': setup.make_book(books, k)}}


def _path_item(p):
    d = setup.make(inputs, p, Book)
    return {'refs': {
        'tb': d['tb'], 'src': d['src'], 'T': d['T'], 'scen_id': d['scen_id'],
        'ratio': d['ratio'], 'tape_target': d['tape_target'],
        'has_tape_target': d['has_tape_target'],
        'pol': d['pol'], 'fx_cost': d['fx_cost'], 'min_cash': d['min_cash'],
        'operating_cash': d['operating_cash'], 'ob_dec': d['ob_dec'], 'margin': d['margin'],
        'sweep_on': d['sweep_on'], 'cash0': d['cash0'], 'has_coll0': d['has_coll0'],
        'acc_a': d['acc_a'], 'fxf_a': d['fxf_a'], 'isdec_a': d['isdec_a'],
        'tpk_a': d['tpk_a'], 'lastdec_a': d['lastdec_a'], 'hb_a': d['hb_a'],
        'hbd_a': d['hbd_a'], 'csa_ccy_a': d['csa_ccy_a'], 'csa_rate_a': d['csa_rate_a'],
        'coll0_a': d['coll0_a']}}


def _run_item(p, b):
    P = Path[p]
    return {'refs': {
        'bk': WB(P.tb, p, b),
        'pol': P.pol, 'fx_cost': P.fx_cost, 'min_cash': P.min_cash,
        'operating_cash': P.operating_cash, 'ob_dec': P.ob_dec, 'margin': P.margin,
        'sweep_on': P.sweep_on, 'cash0': P.cash0, 'has_coll0': P.has_coll0,
        'target0': P.target0(), 'liab_pv0': P.liab_pv(), 'lpay_a': P.pay_vec(),
        'acc_a': P.acc_a, 'fxf_a': P.fxf_a, 'isdec_a': P.isdec_a, 'tpk_a': P.tpk_a,
        'lastdec_a': P.lastdec_a, 'hb_a': P.hb_a, 'hbd_a': P.hbd_a,
        'csa_ccy_a': P.csa_ccy_a, 'csa_rate_a': P.csa_rate_a, 'coll0_a': P.coll0_a}}


def _placeholders(T, C, NS):
    """Static References of the right types (the items' own replace them)."""
    zf, zi = np.zeros(1), np.zeros(1, np.int64)
    s = dict(pol=0, fx_cost=0.0, min_cash=0.0, operating_cash=0.0, ob_dec=0, margin=0,
             sweep_on=True, cash0=0.0, has_coll0=0)
    a = dict(acc_a=zf, fxf_a=zf, isdec_a=zi, tpk_a=zi, lastdec_a=zi, hb_a=zf, hbd_a=zf,
             csa_ccy_a=zi, csa_rate_a=zi, coll0_a=zf)
    return s, a


def build(inputs, name='W0', export=False, T=600, C=2, NS=3, REP=0):
    """Model ``name``: ``Path[p]`` and ``Run[p, b]``.  ``export``: the registry is left None
    (contexts and kernel state are not pickled; ``attach`` sets it after import)."""
    import modelx as mx
    import w0form
    import w0pathf
    kr = w0path.kernel()
    s, a = _placeholders(T, C, NS)
    m = mx.new_model(name)
    if not export:
        attach_books = w0path.books_of(inputs)
    book = m.new_space(name='Book', formula=_book_item, refs={
        'setup': w0path, 'books': None if export else attach_books, 'shared': None})
    path = m.new_space_from_module(w0pathf, name='Path', formula=_path_item, refs={
        'setup': w0path, 'inputs': None if export else inputs, 'np': np, 'Book': book,
        'tb': None, 'src': None, 'T': T, 'scen_id': 1, 'ratio': 0.0, 'tape_target': 0.0,
        'has_tape_target': 0, **s, **a})
    m.new_space_from_module(w0form, name='Run', formula=_run_item, refs={
        'nk': kr, 'WB': kr.WBook, 'C': C, 'NS': NS, 'REP': REP, 'Path': path, 'bk': None,
        'target0': 0.0, 'liab_pv0': 0.0, 'lpay_a': np.zeros(1), **s, **a})
    return m


def spec(T=600, C=2, NS=3):
    return {'native_kernels': ['nkern.kreal'],
            'spaces': {
                'Run': {'cells_param_size': {'t': T, 'k': C, 'n': NS, 'g': G, 'j': 64,
                                             'r': 32768},
                        'cells': {nm: {'return_type': 'memoryview'} for nm in RUN_ARRAYS}},
                'Path': {'cells_param_size': {'t': T}}}}


def attach(m, inputs, books=None):
    """The path registry of an imported (exported or compiled) model, before any item, and the
    book registry (default: one book per captured book the simple-policy entries name,
    ``w0path.books_of``)."""
    m.Book.books = w0path.books_of(inputs) if books is None else books
    m.Path.inputs = inputs


def run_months(s, T=600):
    """(cash_rep, value) by month of the run item ``s`` (months in order)."""
    cr = np.empty(T)
    v = np.empty(T)
    for t in range(T):
        v[t] = s.value(t)
        cr[t] = s.cash_rep(t)
    return cr, v
