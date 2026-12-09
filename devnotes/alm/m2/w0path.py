"""W0: the path set-up of the base model (``w0alm``): one path item ``Path[p]`` of the model is
made from one entry of the path registry by ``make(inputs, p)``.

A registry entry (a dict) names the path and how runs on it decide:

* ``capture``   the Milestone I capture folder (default ``env.CAPTURE``), ``run`` its run;
* ``n``         opening instruments (< 5000: f6's stratified sample, ``booksample.apply``);
* ``mode``      ``'simple'`` -- the simple fixed-proportions policy decides natively (N1/N2:
  fixedprop2, pro-rata funding; the struck pools of the capture are the decisions' sources) --
  or ``'tape'`` -- W1's replay of a recorded tape (``tape``: its name in ``W1_TAPES``, or the
  tape itself under ``rec``); Milestone I's funding sale is sized natively in both tape runs;
* ``liab``      ``'cap'`` (the captured liabilities through the link, ``CapturedSource``) or
  ``'sec7'`` / ``'sec14'`` (N3's compiled liability model ``dv01_sec_lite`` on the 7 twin / 14
  shipped policies; ``liab_build`` overrides the build folder);
* ``path``      optional: an opened ``pathdata.PathData`` to use (the path given).

``make`` returns the path item's References: the kernel's path table ``nkern.kreal.WTab`` (the
source books and their value table, contexts, per-row attributes, the decisions' pools, the
tape, the opening), the liability source, and the scalars and arrays every run on the path
reads (read-only).  The seconds of its named parts go to ``entry['parts']``.

Built once per path; nothing here is per run.
"""
import importlib
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np

os.environ.setdefault('ALM_NATIVE', '/root/alm_build/m2/w0/native')

import env  # noqa: E402

env.setup()

from almcore import assetlib  # noqa: E402
from almcore.assetlib.attach import _set_arrays  # noqa: E402
from almcore.portfoliolib import decision as pdec  # noqa: E402
import pathdata  # noqa: E402
import nhost  # noqa: E402

TAPES = Path(os.environ.get('W1_TAPES', '/root/alm_build/m2/w1/tapes'))
P1 = Path(__file__).resolve().parents[1] / 'experiments' / 'm2' / 'p1'
N3 = Path('/root/alm_build/m2/n3')
LIAB_BUILD = Path(os.environ.get('W0_LIAB', str(N3 / 'b' / 'liab_O3')))
BOOKS = {7: Path('/root/alm_build/m2/s0a/inputs/twins_p60'),
         14: Path('/root/alm_build/m2/s0a/inputs/shipped_p60')}
LIAB_TABLES = ('model_point_table', 'mort_table', 'surr_charge_table', 'surr_charge_age_cap_table',
               'rate_scenario', 'withdrawal_table', 'mva_factor_table', 'shock_key_months')
_pc = time.perf_counter
G = 9
_PAGE = os.sysconf('SC_PAGE_SIZE')


def rss():
    """Resident bytes of this process now (``/proc/self/statm``; not the peak)."""
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * _PAGE
ARRAYS = ('acc', 'fxf', 'isdec', 'tpk', 'lastdec', 'hb', 'hbd', 'csa_ccy', 'csa_rate', 'coll0')
SCALARS = ('pol', 'fx_cost', 'min_cash', 'operating_cash', 'ob_dec', 'margin', 'sweep_on',
           'cash0', 'has_coll0', 'ratio', 'tape_target', 'has_tape_target', 'scen_id')


def kernel():
    nhost.load()
    from nkern import kreal
    return kreal


# ------------------------------------------------------------------ the path

def open_path(run=0, n=5000, capture=None):
    """The captured path (PathData) with its struck pools in memory; for n < 5000 the opening
    book is f6's stratified sample of n instruments."""
    path = pathdata.PathData(capture or env.CAPTURE, run)
    if n < 5000:
        if str(P1 / 'f6') not in sys.path:
            sys.path.insert(0, str(P1 / 'f6'))
        import booksample
        booksample.apply(path, n)
    return path


def load_tape(name):
    with open(TAPES / f'{name}.pkl', 'rb') as f:
        return pickle.load(f)


# ------------------------------------------------------------------ the liability link

class _Sums:
    def __init__(self, pv, cf):
        self.pv = pv
        self.cf = cf


class CapturedSource:
    """N3's captured liabilities in the shape of the liability model's ``Valuation`` collect:
    ``collect(-1, scen_id, -1).sum`` with ``pv`` the captured liability value at close -1 and
    ``cf[k]`` = -(captured payment of month k) (``-(-x)`` is x, bit for bit)."""

    def __init__(self, path, T=600):
        self.sum = _Sums(float(path.liab_value(-1)), {t: -path.payment[t] for t in range(T)})

    def collect(self, month, scen_id, shock):
        if (month, shock) != (-1, -1):
            raise ValueError('captured liabilities: valuation date, base curve only')
        return self


_SEC = {}


def load_sec(build, inputs):
    """N3's compiled liability model (``dv01_sec_lite`` with the asset horizon in its collect,
    package ``model_cy`` in ``build``) reading the book in ``inputs``; one per (build, book) in
    the process."""
    key = (str(Path(build).resolve()), str(Path(inputs).resolve()))
    if key in _SEC:
        return _SEC[key]
    if key[0] not in sys.path:
        sys.path.append(key[0])
    module = importlib.import_module('model_cy')
    classes = importlib.import_module('model_cy._mx_classes')
    if Path(classes.__file__).suffix != '.so':
        raise RuntimeError(f'{build}: liability package imported without its extension')
    m = module.mx_model
    if any(k[0] == key[0] for k in _SEC):
        raise RuntimeError('one liability book per process (the compiled package is one model)')
    m.path = Path(inputs).resolve() / 'model'
    for t in LIAB_TABLES:
        getattr(m.Data, t)()
    m.ESG.param_table()
    m.ESG.curve_knots()
    _SEC[key] = m
    return m


def liab_source(entry, path, parts):
    a = _pc()
    feed = entry.get('liab', 'cap')
    if feed == 'cap':
        src = CapturedSource(path)
    else:
        src = load_sec(entry.get('liab_build', LIAB_BUILD), BOOKS[int(feed[3:])]).Valuation
    parts['liab_load'] = _pc() - a
    return src


# ------------------------------------------------------------------ the source books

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


def _sources(path, srcs, C, NS, prm, hc, p, opening_R, ms_inputs=True):
    """Books, offsets, sparse receipts and per-row attributes of the source books ``srcs``
    [(attached book, first month, row-major)]; the first source is the opening (its receipts
    ``opening_R``).  ``ms_inputs`` False (the simple policy, fund mode 2): Milestone I's funding
    inputs (derivative type, bond half-spread) are zeros, not read."""
    d, masks = _static_sources(path, srcs, C, NS, prm, hc, p, ms_inputs)
    d.update(_receipts(path, srcs, opening_R, p))
    return d, masks


def _static_sources(path, srcs, C, NS, prm, hc, p, ms_inputs=True):
    """What of ``_sources`` does not depend on the scenario: the native books (instrument data
    and cash-flow schedules), offsets and per-row attributes."""
    nst = nhost.load()
    csa = np.asarray(path.csa_ccy, np.int64)
    sth = type('S', (), {})()
    sth.bond_cost = float(prm.get('bond_cost', 0.001))
    sth.bond_half_spread = tuple(prm.get('bond_half_spread', ()))
    books, roff, loff, m0, rowmaj = [], [0], [0], [], []
    cols = {k: [] for k in ('lp', 'liq', 'dtype', 'pkccy', 'net', 'dc', 'org0', 'org1', 'cls',
                            'hs0', 'hasderp', 'lder')}
    masks = {'receipts': [], 'sales': []}
    t_nb = t_attr = 0.0
    for i, (att, m, rmj) in enumerate(srcs):
        b = att.book
        a = _pc()
        books.append(_nbook(nst, att, C, NS))
        t_nb += _pc() - a
        a = _pc()
        m0.append(m)
        rowmaj.append(rmj)
        roff.append(roff[-1] + b.npkg)
        loff.append(loff[-1] + b.nleg)
        cols['lp'].append(np.asarray(b.pk_last_pay, np.int64))
        cols['liq'].append(np.asarray(b.pk_liq_rank, np.int64))
        cols['dtype'].append(np.asarray(pdec.deriv_type(b), np.int64) if ms_inputs
                             else np.zeros(b.npkg, np.int64))
        cols['pkccy'].append(np.asarray(att.pk_ccy, np.int64))
        net = np.asarray(att.pk_netting, np.int64)
        cols['net'].append(net)
        cols['dc'].append(np.where(net >= 0, csa[np.maximum(net, 0)], -1).astype(np.int64))
        cols['org0'].append(np.asarray(b.pk_origin[:, 0], np.int64))
        cols['org1'].append(np.asarray(b.pk_origin[:, 1], np.int64))
        cols['cls'].append(rating_class(b))
        cols['hs0'].append(np.asarray(pdec.bond_half_spread(b, sth), float) if ms_inputs
                           else np.zeros(b.npkg))
        cols['hasderp'].append(np.asarray(b.pk_has_deriv, np.uint8))
        cols['lder'].append(np.asarray(b.lg_deriv, np.uint8))
        if hc is not None:
            for on in masks:
                masks[on].append(hc.masks(att, on))
        t_attr += _pc() - a
    p['nbooks'] = t_nb
    p['attrs'] = t_attr
    d = {k: np.ascontiguousarray(np.concatenate(v)) for k, v in cols.items()}
    d.update(books=books, m0=np.array(m0, np.int64), roff=np.array(roff, np.int64),
             loff=np.array(loff, np.int64), rowmaj=np.array(rowmaj, np.int32))
    return d, masks


def _receipts(path, srcs, opening_R, p):
    """Sparse receipts per unit of leg by month of the source books on the path's fixing table
    (``path.fixings``): they depend on the fixings, not on the curves."""
    from nkern import kbook as kb
    rlo, rm, rv = [], [], []
    a = _pc()
    for i, (att, m, rmj) in enumerate(srcs):
        if m >= 0:
            # a source first held after month m (a pool, a tape's cohort): its receipts of
            # months m .. T - 1 only (the same values as the whole table's columns m ..)
            R = assetlib.receipts(att, path.fixings, m, path.T - m)
            lo_, mo_, va_ = kb.sparse_rows(np.ascontiguousarray(R, float))
            mo_ = mo_ + np.int32(m)
        else:
            R = opening_R if (i == 0 and opening_R is not None) else path.receipts_table(att)
            lo_, mo_, va_ = kb.sparse_rows(np.ascontiguousarray(R, float))
        rlo.append(np.ascontiguousarray(lo_, np.int64))
        rm.append(np.ascontiguousarray(mo_, np.int32))
        rv.append(np.ascontiguousarray(va_, float))
    p['receipts'] = _pc() - a
    return dict(rlo=rlo, rm=rm, rv=rv)


def _haircuts(hc, masks, nrow):
    import step as st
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
    return dict(hprec=hp['receipts'], hpsal=hp['sales'], htab=htab, hc_on=int(hc is not None),
                hc_run=int(hc is not None and hc.clock == 'run'), hc_lo=hc_lo, hc_hi=hc_hi,
                hc_G=hc_G, hc_pre=hc_pre)


def _no_tape(T, C):
    z64, zf = np.zeros(1, np.int64), np.zeros(1)
    return dict(tp_kind=np.zeros(T, np.int32), tp_slo=np.zeros(T + 1, np.int64), tp_sc=z64,
                tp_sr=z64, tp_sd=zf, tp_cost=np.zeros(T * C), tp_flo=np.zeros(T + 1, np.int64),
                tp_ff=z64, tp_ft=z64, tp_fa=zf, tp_fr=zf, tp_fcr=np.zeros(T),
                tp_nlo=np.zeros(T + 1, np.int64), tp_nid=z64, tp_nsrc=np.zeros(1, np.int32),
                tp_ulo=z64, tp_u=zf)


def _ro(a):
    a = np.ascontiguousarray(a)
    a.flags.writeable = False
    return a


def _month_arrays(path, T, C, REP):
    acc = np.concatenate([np.asarray(path.acc[t], float) for t in range(T)])
    fxf = np.ascontiguousarray(np.concatenate([np.asarray(path.fxv[t], float)
                                               for t in range(-1, T)]))
    return acc, fxf


# ------------------------------------------------------------------ scenarios as plain arrays

class ScenarioArrays:
    """A path given as plain arrays: the scenario-dependent market by month -- ``zero``
    [nodes, curves, grid] zero rates, ``fx`` and ``cash`` [nodes, currencies], ``months`` (the
    path's time nodes), the fixing table ``fixings``, cash accrual ``acc`` and FX ``fxv`` by
    month -- each defaulting to ``base``'s; everything else (set information, CSAs, the books,
    pools and liabilities) is ``base``'s (a ``pathdata.PathData``).  Contexts are built from the
    arrays with ``marketlib.make_context``, as ``PathData.ctx`` builds them from the capture's.
    ``label`` names it (a stand-in scenario says so)."""

    def __init__(self, base, zero=None, fx=None, cash=None, months=None, fixings=None,
                 acc=None, fxv=None, label=''):
        from almcore.scenariolib.schema import ScenarioPath
        sp = base.scen_path
        self.base = base
        self.label = label
        self.scen_path = ScenarioPath(
            months=sp.months if months is None else np.ascontiguousarray(months, np.int32),
            zero=sp.zero if zero is None else np.ascontiguousarray(zero, float),
            fx=sp.fx if fx is None else np.ascontiguousarray(fx, float),
            cash=sp.cash if cash is None else np.ascontiguousarray(cash, float),
            credit=sp.credit)
        self.fixings = base.fixings if fixings is None else fixings
        self.acc = base.acc if acc is None else acc
        self.fxv = base.fxv if fxv is None else fxv
        self._ctx = {}

    def ctx(self, t):
        import almcore.marketlib as mkl
        c = self._ctx.get(t)
        if c is None:
            c = self._ctx[t] = mkl.make_context(self.base.info, self.scen_path, t + 1,
                                                mkl.Shock('none'), self.base.n_table, self.fixings)
        return c

    def __getattr__(self, k):
        if k.startswith('__'):
            raise AttributeError(k)
        return getattr(self.base, k)


def shifted(base, bp, label=None):
    """A stand-in stress scenario: ``base``'s zero curves shifted in parallel by ``bp`` basis
    points (every curve, node and tenor), FX, cash rates, fixings and liabilities ``base``'s."""
    return ScenarioArrays(base, zero=base.scen_path.zero + bp * 1e-4,
                          label=label or f'stand-in: path 0 zero curves {bp:+g} bp')


# ------------------------------------------------------------------ the simple policy

class BookData:
    """The scenario-independent part of the simple policy's path table, built once per book and
    shared, read only, by every path item that names the book (``Book[k]``): the strategy's
    settings, the opening book and the decisions' struck pools (attached), their native books
    (instrument data and cash-flow schedules), per-row attributes, the pools' candidates
    (eligible cash instruments not matured at the decision: dates only), the decision months,
    the opening weights, and the sparse receipts on the book's own fixing table (a scenario with
    the same fixings reads them; one with other fixings makes its own).  ``path`` is the
    captured path the book comes from; a scenario must share its time nodes and dates."""

    def __init__(self, path, T=600, parts=None):
        import fixedprop2 as fp
        import step as st
        from model import helpers as mh
        p = {} if parts is None else parts
        a0 = _pc()
        spec = path.cap.run_spec['spec']
        a = _pc()
        S = st.strategy_object(path, spec)
        p['strategy'] = _pc() - a
        prm = S.params
        if prm['operating_base'] not in ('current', 'auto') or prm['buffer_use'] != 'cash' \
                or spec.haircuts is not None or spec.merge.on or prm['between'] != 'fund':
            raise NotImplementedError('the simple policy covers W1 run 0 settings only (N1 record)')
        fp.set_costs(prm)
        C, NS, REP = path.C, path.NS, path.REP
        self.path, self.T, self.C, self.NS, self.REP = path, T, C, NS, REP
        decs = [int(d) for d in path.cap.manifest['decisions']]
        a = _pc()
        ob = path.opening_book()
        pools = [path.pool(dm)[0] for dm in decs]
        p['attach'] = _pc() - a
        info = path.info
        self.date = np.array([int(info.node_date(t + 1)) for t in range(-1, T)], np.int32)
        a = _pc()
        R0 = path.opening_R()
        p['opening_receipts'] = _pc() - a
        srcs = [(ob, -1, 0)] + [(att, dm, 1) for att, dm in zip(pools, decs)]
        self.srcs = srcs
        d, _ = _static_sources(path, srcs, C, NS, prm, None, p, ms_inputs=False)
        self.fixings = path.fixings
        self.rec = _receipts(path, srcs, R0, p)
        a = _pc()
        fcls, fhs, cashi, cand, cand_lo = [], [], [], [], [0]
        for i, (att, _, _) in enumerate(srcs):
            c_, h_, l_, k_, _ = fp.attrs(att)
            fcls.append(c_)
            fhs.append(h_)
            cashi.append(k_.astype(np.uint8))
            if i > 0:
                dm = decs[i - 1]
                elig = mh.eligible(att, prm.get('eligible', ())) & k_
                date = int(self.date[dm + 1])
                cidx = np.flatnonzero(elig & (l_ > date))
                cand.append(cidx.astype(np.int64))
                cand_lo.append(cand_lo[-1] + len(cidx))
        p['candidates'] = _pc() - a
        a = _pc()
        dec_of = np.full(T, -1, np.int32)
        dec_of[np.array(decs)] = np.arange(len(decs), dtype=np.int32)
        isdec = np.array([1 if spec.is_decision(t) else 0 for t in range(T)], np.int32)
        if not np.array_equal(isdec != 0, dec_of >= 0):
            raise ValueError('decision months of the spec and of the capture differ')
        fx_cost = float(prm.get('fx_cost', 0.0))
        d.update(T=T, C=C, NS=NS, REP=REP, v0=0, fxt=None, ms_inputs=0,
                 sale_mode=0, fund_mode=2, fast_hold=1, fx_cost=fx_cost, swap_bp=0.0, xccy_bp=0.0,
                 m_on=0, m_at_dec=0, m_thr=0, isdec=isdec,
                 nd=len(decs), dec_of=dec_of, dsrc=np.arange(1, len(decs) + 1, dtype=np.int32),
                 cand_lo=np.array(cand_lo, np.int64), cand=np.concatenate(cand),
                 fcls=np.concatenate(fcls).astype(np.int64), fhs=np.concatenate(fhs).astype(float),
                 cashi=np.concatenate(cashi),
                 op_kind=0, wopen=np.ascontiguousarray(path.cap.universe['opening_weights'], float),
                 op_id=np.zeros(1, np.int64), op_src=np.zeros(1, np.int32),
                 op_ulo=np.zeros(1, np.int64), op_u=np.zeros(1), op_e=np.zeros(1),
                 op_hase=np.zeros(1, np.int32), op_cash=np.zeros(C),
                 **_haircuts(None, None, int(d['roff'][-1])), **_no_tape(T, C))
        for k, v in d.items():
            if isinstance(v, np.ndarray):
                v.flags.writeable = False
        self.d = d
        o = spec.opening
        self.run = dict(pol=1, fx_cost=fx_cost, min_cash=float(prm['min_cash']),
                        operating_cash=float(prm['operating_cash']), ob_dec=0, margin=0,
                        sweep_on=bool(path.defaults['sweep']), cash0=float(o.cash), has_coll0=0,
                        ratio=float(o.ratio), tape_target=0.0, has_tape_target=0,
                        isdec=isdec.astype(np.int64), tpk=np.zeros(T, np.int64),
                        lastdec=np.full(T, -1, np.int64), hb=np.zeros(T), hbd=np.zeros(T),
                        csa_ccy=np.asarray(path.csa_ccy, np.int64),
                        csa_rate=np.asarray(path.csa_rate_ccy, np.int64), coll0=np.zeros(NS))
        p['arrays'] = _pc() - a
        p['total'] = _pc() - a0
        self.parts = dict(p)
        self.nrow = int(d['roff'][-1])

    def bytes(self):
        """Bytes this book holds in arrays it owns or shares with its path items: the native
        books' arrays (attached books' arrays and the NBook views of them), per-row attributes and
        candidates, and the receipts on the book's fixings."""
        seen = set()
        n = {'books': 0, 'attributes': 0, 'receipts': 0}

        def add(k, a):
            a = np.asarray(a)
            base = a if a.base is None else a.base
            if id(base) in seen or not isinstance(base, np.ndarray):
                return
            seen.add(id(base))
            n[k] += base.nbytes
        for att, _, _ in self.srcs:
            for v in att.book.a.values():
                if isinstance(v, np.ndarray):
                    add('books', v)
        for k, v in self.d.items():
            if isinstance(v, np.ndarray):
                add('attributes', v)
        for k in ('rlo', 'rm', 'rv'):
            for v in self.rec[k]:
                add('receipts', v)
        return n


def scen_tab(bd, scen, parts=None):
    """(WTab dict, run values) of the simple policy on the scenario ``scen`` (a PathData or a
    ScenarioArrays over the book's path) with the book ``bd``: the scenario's contexts (601
    MarketContexts), accrual and FX by month, and receipts (the book's when the fixings are the
    same object) added to the book's shared arrays."""
    p = {} if parts is None else parts
    T, C, REP = bd.T, bd.C, bd.REP
    a = _pc()
    ctxs = [scen.ctx(t) for t in range(-1, T)]
    p['contexts'] = _pc() - a
    a = _pc()
    date = np.array([int(c.date) for c in ctxs], np.int32)
    if not np.array_equal(date, bd.date):
        raise ValueError('the scenario\'s dates differ from its book\'s (one valuation grid)')
    if scen.fixings is bd.fixings:
        rec = bd.rec
    else:                               # other fixings: the scenario's own receipts
        R0 = assetlib.receipts(bd.srcs[0][0], scen.fixings, 0, T)
        rec = _receipts(scen, bd.srcs, R0, p)
    acc, fxf = _month_arrays(scen, T, C, REP)
    d = dict(bd.d)
    d.update(rec, ctxs=ctxs, fxv=fxf, date=date)
    run = dict(bd.run, acc=acc, fxf=fxf)
    p['scenario_arrays'] = _pc() - a
    return d, run


def simple_tab(path, T=600, parts=None):
    """(WTab dict, run values) for the simple policy on the path alone (N2's ``path_arrays`` on
    the real-state table): ``BookData`` and ``scen_tab`` on the path itself."""
    p = {} if parts is None else parts
    return scen_tab(BookData(path, T, p), path, p)


# ------------------------------------------------------------------ W1's tape replay

def tape_tab(path, rec, parts=None):
    """(WTab dict, run values) for the recorded run ``rec`` (W1's ``nalm_w1.path_tab``): the
    opening book or Position cohorts and every cohort bought, the haircut tables, the tape
    (decision and reinvestment plans), the opening."""
    import step as st  # noqa: F401
    p = {} if parts is None else parts
    meta, tape, op = rec['meta'], rec['tape'], rec['opening']
    T, C, NS, REP, v0 = meta['T'], meta['C'], meta['NS'], meta['REP'], meta['v0']
    if v0 != 0:
        raise NotImplementedError('W1 runs start at month 0')
    prm = meta['params']
    csa = np.asarray(path.csa_ccy, np.int64)
    decs = set(meta['decisions'])
    a = _pc()
    srcs = []
    if op['kind'] == 'scaled':
        srcs.append((path.opening_book(), -1, 0))
    else:
        for cid, b, u, e in op['cohorts']:
            srcs.append((path.attach(b, f'opening cohort {cid}'), -1, 0))
    kind = np.zeros(T, np.int32)
    for t in sorted(tape):
        r = tape[t]
        kind[t] = 1 if t in decs else (2 if r['method'] == 'reinvest' else 3)
        if kind[t] in (1, 2):
            for cid, b, u in r['new']:
                srcs.append((path.attach(b, f'cohort {cid}'), t, 0))
    p['attach'] = _pc() - a
    a = _pc()
    ctxs = [path.ctx(t) for t in range(-1, T)]
    p['contexts'] = _pc() - a
    hc = meta['haircuts']
    a = _pc()
    R0 = path.opening_R() if op['kind'] == 'scaled' else None
    p['opening_receipts'] = _pc() - a
    d, masks = _sources(path, srcs, C, NS, prm, hc, p, R0)
    a = _pc()
    nrow = int(d['roff'][-1])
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
    acc, fxf = _month_arrays(path, T, C, REP)
    fxt = np.ascontiguousarray(np.array([[c.fx_today(k) for k in range(C)] for c in ctxs],
                                        float).ravel())
    merge = meta['merge']
    sale_mode = {'pro_rata': 0, 'priority': 1}[prm['sale_mode']]
    d.update(T=T, C=C, NS=NS, REP=REP, v0=v0, ctxs=ctxs, fxv=fxf, fxt=fxt,
             date=np.array([int(c.date) for c in ctxs], np.int32),
             **_haircuts(hc, masks, nrow),
             sale_mode=sale_mode, fund_mode=sale_mode,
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
             tp_u=cat(nu, float), nd=0, **opd)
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
    if prm['operating_base'] not in ('current', 'decision', 'auto') \
            or prm['buffer_use'] not in ('cash', 'margin'):
        raise NotImplementedError(f'operating base {prm["operating_base"]!r}, buffer use '
                                  f'{prm["buffer_use"]!r}')
    ob_dec = int(prm['operating_base'] == 'decision')
    if prm['operating_base'] == 'auto':
        ob_dec = int(meta['valuation'] != 'all')
    run = dict(pol=0, fx_cost=float(prm['fx_cost']), min_cash=float(prm['min_cash']),
               operating_cash=float(prm['operating_cash']), ob_dec=ob_dec,
               margin=int(prm['buffer_use'] == 'margin'), sweep_on=bool(meta['sweep']),
               cash0=cash0, has_coll0=has_coll0, ratio=0.0, tape_target=target,
               has_tape_target=1, acc=acc, fxf=fxf, isdec=isdec.astype(np.int64),
               tpk=kind.astype(np.int64), lastdec=lastdec, hb=hb, hbd=hbd, csa_ccy=csa,
               csa_rate=np.asarray(path.csa_rate_ccy, np.int64), coll0=coll0)
    p['arrays'] = _pc() - a
    return d, run


# ------------------------------------------------------------------ one path item

def books_of(inputs):
    """The book registry {k: spec} for a path registry: every simple-policy entry without a
    ``book`` is given one, the same key for entries on the same captured book (capture, run, n;
    or the same PathData given as ``path``).  A spec: ``capture``, ``run``, ``n``, ``T``, or
    ``path`` (an opened PathData)."""
    books, keys = {}, {}
    for p in sorted(inputs, key=repr):
        e = inputs[p]
        if e.get('mode', 'simple') != 'simple':
            continue
        if 'book' in e:
            continue
        if e.get('path') is not None:
            kk = ('path', id(e['path']))
            spec = dict(path=e['path'], T=e.get('T', 600))
        else:
            kk = (str(e.get('capture') or env.CAPTURE), e.get('run', 0), e.get('n', 5000),
                  e.get('T', 600))
            spec = dict(capture=e.get('capture'), run=e.get('run', 0), n=e.get('n', 5000),
                        T=e.get('T', 600))
        if kk not in keys:
            keys[kk] = len(keys)
            books[keys[kk]] = spec
        e['book'] = keys[kk]
    return books


def make_book(books, k):
    """The book item ``Book[k]``'s shared data (``BookData``) from the book registry."""
    if books is None:
        raise ValueError('w0path.make_book: the book registry (Book.books) is None: '
                         'w0alm.attach(m, inputs) sets it')
    spec = books[k]
    parts = {}
    a = _pc()
    path = spec.get('path') or open_path(spec.get('run', 0), spec.get('n', 5000),
                                         spec.get('capture'))
    parts['open_path'] = _pc() - a
    bd = BookData(path, spec.get('T', 600), parts)
    spec['parts'] = bd.parts
    return bd


def scenario(bd, entry):
    """The scenario of a simple-policy entry on the book ``bd``: the book's captured path
    (``scen`` None), a stand-in parallel shift (``{'shift_bp': x}``) or plain arrays
    (``{'zero': ..., 'fx': ..., 'cash': ..., 'fixings': ..., 'acc': ..., 'fxv': ...}``, each
    optional)."""
    sc = entry.get('scen')
    if sc is None:
        return bd.path
    sc = dict(sc)
    if 'shift_bp' in sc:
        return shifted(bd.path, sc.pop('shift_bp'), sc.pop('label', None))
    return ScenarioArrays(bd.path, **sc)


def make(inputs, p, Book=None):
    """The path item ``Path[p]``'s References from the registry entry ``inputs[p]``: the
    kernel's path table, the liability source, the runs' scalars and read-only arrays.  A
    simple-policy entry takes its scenario-independent part from the book item
    ``Book[entry['book']]`` (shared) and adds its scenario's; a tape entry is built whole.  The
    seconds of the parts go to ``inputs[p]['parts']``, the resident bytes they added to
    ``inputs[p]['mem']``."""
    if inputs is None:
        raise ValueError('w0path.make: the path registry (Path.inputs) is None: an exported or '
                         'compiled model needs it attached before an item is made '
                         '(w0alm.attach(m, inputs))')
    if p not in inputs:
        raise KeyError(f'w0path.make: path {p!r} is not in the registry')
    entry = inputs[p]
    parts = entry.setdefault('parts', {})
    mem = entry.setdefault('mem', {})       # resident bytes added by the parts (simple mode)
    a0 = _pc()
    kr = kernel()
    mode = entry.get('mode', 'simple')
    a = _pc()
    if mode == 'tape':
        rec = entry.get('rec') or load_tape(entry['tape'])
        meta = rec['meta']
        path = entry.get('path') or open_path(meta['run'], meta['n'], entry.get('capture'))
        parts['open_path'] = _pc() - a
        d, run = tape_tab(path, rec, parts)
    elif mode == 'simple':
        if Book is None or 'book' not in entry:
            raise ValueError('w0path.make: a simple-policy entry needs its book item (Book and '
                             'entry["book"]; w0alm.attach sets them)')
        bd = Book[entry['book']].shared
        parts['book'] = _pc() - a
        m0 = rss()
        path = scenario(bd, entry)
        d, run = scen_tab(bd, path, parts)
        mem['scenario'] = rss() - m0         # contexts, receipts if own fixings, month arrays
    else:
        raise ValueError(f'path mode {mode!r}: simple or tape')
    m0, a = rss(), _pc()
    tb = kr.WTab(d)
    parts['wtab'] = _pc() - a
    mem['wtab'] = rss() - m0
    m0, a = rss(), _pc()
    kr.build_lists(tb)              # the opening's lists (receipts, netting rows, maturities)
    parts['lists'] = _pc() - a
    mem['lists'] = rss() - m0
    src = liab_source(entry, path, parts)
    run['scen_id'] = int(entry.get('scen_id', 1))
    out = {'tb': tb, 'src': src, 'T': int(d['T'])}
    for k in SCALARS:
        out[k] = run[k]
    for k in ARRAYS:
        out[k + '_a'] = _ro(run[k])
    entry['path_obj'] = path
    parts['total'] = _pc() - a0
    return out


def fill(tb, nthreads=1):
    """The opening book's values for every month a run can hold a row (``kreal.fill_open``),
    before the first run on the path; optional (runs value lazily what is missing)."""
    return kernel().fill_open(tb, nthreads)
