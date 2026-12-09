"""W15: W14's model (``w14alm``) with the native scenario set-up (``w15path``): the same Spaces,
Cells (``w14pathf``, ``w14form``) and References; the path items' ``setup`` module is ``w15path``.

W14's description follows.  Model ``W15`` (``build``), W0's three ItemSpaces:

* ``Book[k]``  one item per book: the scenario-independent data (``w0path.BookData``), shared;
* ``Path[p]``  one item per valuation market (formulas ``w14pathf``): made by ``w15path.make``
  from the path registry -- a captured path, a stressed or generated market given as plain
  arrays, or another item's market shared (``share``); its liability link reads the liability
  model under the stress index ``lshock``; a forward valuation's item also holds the outer run's
  state at its start month ``v0`` (cash, collateral, the outer book ``sbk``) and its value on
  this item's market ``v_start()``;
* ``Run[p, b]`` one item per run, path and trial (formulas ``w14form``): W0's month Cells; on a
  forward item (``Path[p].v0`` > 0) the run starts at month v0 from the outer state, scaled by
  ``lam`` = b / ``Path[p].v_start()`` (b = 0: ``lam`` = 1.0, the outer run continued).

``Path`` and ``Run`` hold References to each other's Space (``RunS``, ``Path``): a forward path
item reads the outer run item's Cells when it is made.
"""
import os

import numpy as np

os.environ.setdefault('ALM_NATIVE', '/root/alm_build/m2/w15/native')

import w0alm  # noqa: E402
import w15path  # noqa: E402

G = 9
RUN_ARRAYS = w0alm.RUN_ARRAYS + ('st_cash', 'st_coll')
PATH_KEYS = ('tb', 'src', 'T', 'scen_id', 'ratio', 'tape_target', 'has_tape_target', 'pol',
             'fx_cost', 'min_cash', 'operating_cash', 'ob_dec', 'margin', 'sweep_on', 'cash0',
             'has_coll0', 'acc_a', 'fxf_a', 'isdec_a', 'tpk_a', 'lastdec_a', 'hb_a', 'hbd_a',
             'csa_ccy_a', 'csa_rate_a', 'coll0_a', 'lshock', 'v0', 'sbk', 'st_cash_a',
             'st_coll_a', 'v_base', 'v_start0')


def _book_item(k):
    return {'refs': {'shared': setup0.make_book(books, k)}}


def _path_item(p):
    d = setup.make(inputs, p, Book, PathS, RunS)
    return {'refs': {
        'tb': d['tb'], 'src': d['src'], 'T': d['T'], 'scen_id': d['scen_id'],
        'ratio': d['ratio'], 'tape_target': d['tape_target'],
        'has_tape_target': d['has_tape_target'], 'pol': d['pol'], 'fx_cost': d['fx_cost'],
        'min_cash': d['min_cash'], 'operating_cash': d['operating_cash'],
        'ob_dec': d['ob_dec'], 'margin': d['margin'], 'sweep_on': d['sweep_on'],
        'cash0': d['cash0'], 'has_coll0': d['has_coll0'], 'acc_a': d['acc_a'],
        'fxf_a': d['fxf_a'], 'isdec_a': d['isdec_a'], 'tpk_a': d['tpk_a'],
        'lastdec_a': d['lastdec_a'], 'hb_a': d['hb_a'], 'hbd_a': d['hbd_a'],
        'csa_ccy_a': d['csa_ccy_a'], 'csa_rate_a': d['csa_rate_a'], 'coll0_a': d['coll0_a'],
        'lshock': d['lshock'], 'v0': d['v0'], 'sbk': d['sbk'], 'st_cash_a': d['st_cash_a'],
        'st_coll_a': d['st_coll_a'], 'v_base': d['v_base'], 'v_start0': d['v_start0']}}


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
        'csa_ccy_a': P.csa_ccy_a, 'csa_rate_a': P.csa_rate_a, 'coll0_a': P.coll0_a,
        'v0': P.v0, 'sbk': P.sbk,
        'lam': (b / P.v_start() if b > 0 else 1.0) if P.v0 > 0 else 1.0,
        'st_cash_a': P.st_cash_a, 'st_coll_a': P.st_coll_a}}


def build(inputs, name='W15', export=False, T=600, C=2, NS=3, REP=0):
    """Model ``name``: ``Book[k]``, ``Path[p]`` and ``Run[p, b]`` (``export``: registries None)."""
    import modelx as mx
    import w0path
    import w14form
    import w14pathf
    kr = w0path.kernel()
    s, a = w0alm._placeholders(T, C, NS)
    m = mx.new_model(name)
    book = m.new_space(name='Book', formula=_book_item, refs={
        'setup0': w0path, 'books': None if export else w15path.books_of(inputs), 'shared': None})
    path = m.new_space_from_module(w14pathf, name='Path', formula=_path_item, refs={
        'setup': w15path, 'inputs': None if export else inputs, 'np': np, 'Book': book,
        'tb': None, 'src': None, 'T': T, 'scen_id': 1, 'ratio': 0.0, 'tape_target': 0.0,
        'has_tape_target': 0, 'lshock': -1, 'v0': 0, 'sbk': None,
        'st_cash_a': np.zeros(C), 'st_coll_a': np.zeros(NS), 'v_base': 0.0, 'v_start0': 0.0,
        **s, **a})
    run = m.new_space_from_module(w14form, name='Run', formula=_run_item, refs={
        'nk': kr, 'WB': kr.WBook, 'C': C, 'NS': NS, 'REP': REP, 'Path': path, 'bk': None,
        'target0': 0.0, 'liab_pv0': 0.0, 'lpay_a': np.zeros(1), 'v0': 0, 'sbk': None,
        'lam': 1.0, 'st_cash_a': np.zeros(C), 'st_coll_a': np.zeros(NS), **s, **a})
    path.RunS = run
    path.PathS = path
    return m


def spec(T=600, C=2, NS=3):
    return {'native_kernels': ['nkern.kreal'],
            'spaces': {
                'Run': {'cells_param_size': {'t': T, 'k': C, 'n': NS, 'g': G, 'j': 64,
                                             'r': 32768},
                        'cells': {nm: {'return_type': 'memoryview'} for nm in RUN_ARRAYS}},
                'Path': {'cells_param_size': {'t': T}}}}


def attach(m, inputs, books=None):
    """The registries of an imported (exported or compiled) model, before any item."""
    m.Book.books = w15path.books_of(inputs) if books is None else books
    m.Path.inputs = inputs


run_months = w0alm.run_months
