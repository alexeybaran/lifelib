"""F6: a per-path table of the decision's instrument properties (``enable(True)``).

At a decision month t the held side of ``DecisionInputs`` is a unit table per held cohort
(``decide.DecisionMonth.held``).  Most of its columns are properties of the instrument at t
alone, the same for every run on the path that holds it:
- the values with risk (``rval``);
- the expected-receipt ladders (``lad``, and the buffer's window receipts ``wcf``);
- the stressed derivative changes (``dvd``);
- codes, tenor, carry and costs.

Only q, free, haircut and the cohort and row ids belong to the run.  The cohort's rows are
instruments of the path's universe: a row of origin (0, r) is opening-book row r; a row of
origin (dm + 1, r) is the pool row ``buy_rows[r]`` of decision dm in this run (recorded as the
run buys, ``new_cohort_from_pool``; merged cohorts keep their rows' origins; X17 (v)).

The table keeps, per (source, t), those columns for every source row some run has held.  A
cohort's table is gathered from it.  Rows missing from it are computed on the cohort's book, or
on a sub-book of the missing rows, with the same library calls; those calls are row-independent,
so a gathered row is the same double as one computed in place (checked: ``M2_DECTAB_VERIFY=1``
compares every gathered table with the original, column by column).  The expected receipts of the
buffer's cash-flow window (``expected_receipts``) are kept the same way.

The decision itself (``strategy.decide``), the candidate side (already shared per path,
``universe.share_decisions``) and everything after the decision are unchanged.
"""
import os
import time

import numpy as np

from almcore import assetlib
from almcore.portfoliolib import decision as dec

import decide
import step as st

ON = False
VERIFY = os.environ.get('M2_DECTAB_VERIFY') == '1'
RUN_COLS = ('cohort', 'row', 'origin_cohort', 'origin_row', 'q', 'free', 'haircut', 'issuer',
            'eligible', 'lot', 'min', 'months', 'n')
_orig = {}
_cur = {'map': None}           # this run: {origin cohort dm + 1: pool rows bought}
STATS = dict(rows_gathered=0, rows_computed=0, verify_mismatch=0, verify_tables=0,
             fill_s=0.0, gather_s=0.0)
_pc = time.perf_counter


class SrcTab:
    """Columns of one (source, t): rows by source row id, filled on demand."""
    __slots__ = ('slot', 'cols', 'n')

    def __init__(self):
        self.slot = np.full(0, -1, np.int64)       # source row -> slot (-1: not yet)
        self.cols = None
        self.n = 0

    def lookup(self, ids):
        out = np.full(len(ids), -1, np.int64)
        ok = ids < len(self.slot)
        out[ok] = self.slot[ids[ok]]
        return out

    def add(self, ids, cols):
        k0 = self.n
        ids = np.asarray(ids, np.int64)
        top = int(ids.max()) + 1 if len(ids) else 0
        if top > len(self.slot):
            self.slot = np.concatenate([self.slot, np.full(top - len(self.slot), -1, np.int64)])
        self.slot[ids] = k0 + np.arange(len(ids))
        if self.cols is None:
            self.cols = {k: np.array(v, copy=True) for k, v in cols.items()}
        else:
            for k, v in cols.items():
                self.cols[k] = np.concatenate([self.cols[k], v])
        self.n += len(ids)


def _table(path, s, t):
    T = getattr(path, '_m2_dectab', None)
    if T is None:
        T = path._m2_dectab = {}
    k = (s, t)
    e = T.get(k)
    if e is None:
        e = T[k] = SrcTab()
    return e


def _src_ids(book):
    """(source, source row) of each row of ``book`` in this run."""
    org = np.asarray(book.book.pk_origin)
    oc = org[:, 0].astype(np.int64)
    orow = org[:, 1].astype(np.int64)
    src = orow.copy()
    m = _cur['map'] or {}
    for s in np.unique(oc):
        if s == 0:
            continue
        rows = m.get(int(s))
        if rows is None:
            return None, None              # a source this run did not record: no table
        w = oc == s
        src[w] = np.asarray(rows, np.int64)[orow[w]]
    return oc, src


def _inst_cols(dm, d, att, rows):
    """The instrument columns of ``rows`` of cohort d at the decision (as ``held`` computes
    them), on the cohort's book or a sub-book of those rows."""
    full = len(rows) == att.book.npkg
    sub = att if full else dm.path.attach(assetlib.take(att.book, rows), 'decision rows')
    lin = dm.margin_kind() == 'linear'
    r = assetlib.value_risk(sub, dm.mi.ctx, dm.path.risk_plan(),
                            shocked=lambda j: dm.path.ctx_shock(dm.t, j))
    stt = dec.Settings(**dm.settings())
    if lin:
        cols = [dm.path.shock_index(f'par.{c}') for c in dm.path.info.currencies]
        s_ = dm.param('buffer_mult') * dm.param('stress_bp') * np.asarray(r.pkd)[:, cols].sum(axis=1)
        dvd = np.column_stack([s_, -s_])
    else:
        # the stressed values and FX factors per row (run-independent); held() forms
        # dvd = shocked - base * f with this run's base values, as DecisionMonth.unit_dvd
        js = dm.stresses()
        n = len(rows)
        if not js or getattr(sub, 'kind', 'legs') == 'flows':
            dvs = np.zeros((n, len(js)))
            dvf = None
        else:
            ns = np.asarray(sub.pk_netting, np.int64)
            cc = dm.P.csa_ccy
            dvs = np.zeros((n, len(js)))
            dvf = np.zeros((n, len(js)))
            for k, j in enumerate(js):
                fr = dm.stress_fx_ratio(j)
                dvf[:, k] = np.where(ns >= 0, fr[cc[np.maximum(ns, 0)]], 1.0)
                dvs[:, k] = _orig['dval_shocked'](dm, sub, j)
        dvd = None
    erec = _erec_book(dm, sub)
    wcf = (erec[:, :, dm.param('buffer_months') - 1] @ dm.mi.fxv) if dm.bracket() else None
    tab = dec.unit_table(sub, r, dm.mi.ctx, stt, issuers=dec.IssuerCodes(dm.path.codes), t=dm.t,
                         cohort=d, dvd=dvd, wcf=wcf)
    out = {k: v for k, v in vars(tab).items() if k not in RUN_COLS}
    out['_erec'] = erec
    if not lin:
        out.pop('dvd')
        out['_dvs'] = dvs
        if dvf is not None:
            out['_dvf'] = dvf
    return out


def _erec_book(dm, att):
    edges = np.arange(1, dm.receipts_months() + 1)
    lad = dec.expected_ladder(att, dm.mi.ctx, edges, dm.P.C)
    dv = dm.deriv_book(att)
    if not isinstance(dv, int):
        lad = lad - dec.expected_ladder(dv, dm.mi.ctx, edges, dm.P.C)
    return lad


def _gather(dm, d, att, keys=None):
    """The instrument columns of every row of cohort d, from the table (missing rows filled);
    ``keys``: only these columns."""
    memo = att.__dict__.get('_m2_dcols') if hasattr(att, '__dict__') else None
    if memo is not None and memo[0] == dm.t and (
            keys is None or all(k in memo[1] for k in keys)):
        STATS['rows_gathered'] += att.book.npkg
        return memo[1]
    oc, src = _src_ids(att)
    if oc is None:
        return None
    n = att.book.npkg
    t0 = _pc()
    parts = {}
    for s in np.unique(oc):
        w = np.nonzero(oc == s)[0]
        T = _table(dm.path, int(s), dm.t)
        sl = T.lookup(src[w])
        miss = w[sl < 0]
        if len(miss):
            t1 = _pc()
            cols = _inst_cols(dm, d, att, miss)
            T.add(src[miss], cols)
            STATS['rows_computed'] += len(miss)
            STATS['fill_s'] += _pc() - t1
            sl = T.lookup(src[w])
        parts[int(s)] = (w, sl, T)
    out = {}
    for k in (keys or next(iter(parts.values()))[2].cols):
        v0 = next(iter(parts.values()))[2].cols[k]
        a = np.empty((n,) + v0.shape[1:], v0.dtype)
        for s, (w, sl, T) in parts.items():
            a[w] = T.cols[k][sl]
        out[k] = a
    STATS['rows_gathered'] += n
    STATS['gather_s'] += _pc() - t0
    if keys is None:
        try:
            object.__setattr__(att, '_m2_dcols', (dm.t, out))
        except (AttributeError, TypeError):
            pass
    return out


def held(self):
    if self._held is not None:
        return self._held
    q = self.c.qty
    en = self.c.enc
    tabs = []
    for d in sorted(q):
        b = self.book(d)
        cols = _gather(self, d, b)
        if cols is None:
            return _orig['held'](self)
        n = b.book.npkg
        free = np.maximum(q[d], 0.0) - (en[d] if d in en else 0.0)
        hc = self.P.haircut_rates(d, b, self.t, 'sales')
        org = np.asarray(b.book.pk_origin)
        from types import SimpleNamespace
        ns = SimpleNamespace()
        ns.n = n
        ns.cohort = np.full(n, int(d), dtype=np.int64)
        ns.row = np.arange(n, dtype=np.int64)
        ns.origin_cohort = org[:, 0].astype(np.int64) if n else np.zeros(0, np.int64)
        ns.origin_row = org[:, 1].astype(np.int64) if n else np.zeros(0, np.int64)
        ns.q = np.asarray(q[d], float)
        ns.free = np.asarray(np.where(q[d] < 0, np.abs(q[d]), free), float)
        for k, v in cols.items():
            if not k.startswith('_'):
                setattr(ns, k, v)
        if '_dvs' in cols:
            if '_dvf' in cols:
                base = self.dval(d)
                ns.dvd = np.column_stack([cols['_dvs'][:, k] - base * cols['_dvf'][:, k]
                                          for k in range(cols['_dvs'].shape[1])])
            else:
                ns.dvd = cols['_dvs']
        ns.issuer = np.full(n, -1, dtype=np.int64)
        ns.haircut = np.broadcast_to(np.asarray(hc, float), (n,)).copy()
        ns.eligible = np.ones(n, bool)
        ns.lot = np.zeros(n)
        ns.min = np.zeros(n)
        ns.months = None
        self._erec[(d, id(None))] = cols['_erec']
        tabs.append(_order_like(ns))
    out = dec.stack(tabs, canonical=True)
    self._held = out if out is not None else dec.empty_held(self.cands())
    if VERIFY:
        self._held = None
        ref = _orig['held'](self)
        STATS['verify_tables'] += 1
        STATS['verify_mismatch'] += _diff(ref, out)
        self._held = out if out is not None else dec.empty_held(self.cands())
    return self._held


_ORDER = ('n', 'cohort', 'row', 'origin_cohort', 'origin_row', 'q', 'free', 'ccy', 'issuer_name',
          'issuer', 'rating', 'sector', 'kind', 'deriv', 'netting', 'last', 'tenor', 'v', 'vcash',
          'vccy', 'kr', 'krd', 'lad', 'vd', 'notional', 'carry', 'cost_cash', 'cost_deriv', 'cost',
          'deriv_only', 'live', 'dvd', 'wcf', 'haircut', 'eligible', 'lot', 'min', 'months')


def _order_like(ns):
    """Attributes in unit_table's order (stack concatenates in vars() order)."""
    if _ORDER is None:
        return ns
    from types import SimpleNamespace
    o = SimpleNamespace()
    for k in _ORDER:
        if hasattr(ns, k):
            setattr(o, k, getattr(ns, k))
    for k, v in vars(ns).items():
        if not hasattr(o, k):
            setattr(o, k, v)
    return o


def _diff(a, b):
    if a is None or b is None:
        return int((a is None) != (b is None))
    bad = 0
    for k, v in vars(a).items():
        w = getattr(b, k, None)
        if isinstance(v, np.ndarray):
            if (w is None or v.shape != w.shape or v.dtype != w.dtype
                    or (v.tobytes() != w.tobytes() if v.dtype.kind in 'fiub'
                        else not np.array_equal(v, w))):
                bad += 1
                STATS.setdefault('verify_cols', {})
                STATS['verify_cols'][k] = STATS['verify_cols'].get(k, 0) + 1
        elif v != w and not (v is None and w is None):
            bad += 1
    return bad


def expected_receipts(self, d, books=None):
    key = (d, id(books))
    r = self._erec.get(key)
    if r is not None:
        return r
    b = self.book(d, books)
    if d == decide.POOL:
        return _orig['expected_receipts'](self, d, books)
    cols = _gather(self, d, b, keys=('_erec',))
    if cols is None:
        return _orig['expected_receipts'](self, d, books)
    r = self._erec[key] = cols['_erec']
    return r


def dval_shocked(self, book, j):
    js = self.stresses()
    d = _cohort_of(self, book)
    if d is None or j not in js:
        return _orig['dval_shocked'](self, book, j)
    cols = _gather(self, d, book)
    if cols is None or '_dvs' not in cols:
        return _orig['dval_shocked'](self, book, j)
    return cols['_dvs'][:, js.index(j)].copy()


def _cohort_of(dm, book):
    """A cohort id of ``book`` among the decision's books (None: not a cohort book)."""
    for src in (dm.c.books,):
        for d, b in src.items():
            if b is book:
                return d
    o = np.asarray(book.book.pk_origin)
    if len(o) and int(o[0, 0]) >= 0:
        return int(o[0, 0]) if len(np.unique(o[:, 0])) == 1 else -1
    return None


def new_cohort_from_pool(pool, plan, dm, path):
    rows = np.asarray(plan.buy_rows, np.int64)
    if len(rows) and np.all(rows < pool.npkg):
        # the path's new-issue table (fixedprop2.new_issue, F8): the same book and price,
        # built once per path, decision and rows
        import fixedprop2
        att, _ = fixedprop2.new_issue(path, pool, dm, rows)
        out = {dm + 1: (att, np.asarray(plan.buy_units, float))}
    else:
        out = _orig['new_cohort_from_pool'](pool, plan, dm, path)
    if _cur['map'] is not None and len(plan.buy_rows):
        _cur['map'][dm + 1] = np.asarray(plan.buy_rows, np.int64).copy()
    return out


def opening_carry(path, spec, P, *a, **k):
    _cur['map'] = {}                       # a new run on the path
    return _orig['opening_carry'](path, spec, P, *a, **k)


def enable(flag):
    global ON, _ORDER
    ON = bool(flag)
    DM = decide.DecisionMonth
    if ON and not _orig:
        _orig['held'] = DM.held
        _orig['expected_receipts'] = DM.expected_receipts
        _orig['new_cohort_from_pool'] = st.new_cohort_from_pool
        _orig['opening_carry'] = st.opening_carry
        _orig['dval_shocked'] = DM.dval_shocked
        DM.dval_shocked = dval_shocked
        DM.held = held
        DM.expected_receipts = expected_receipts
        st.new_cohort_from_pool = new_cohort_from_pool
        decide.stp.new_cohort_from_pool = new_cohort_from_pool
        st.opening_carry = opening_carry
    elif not ON and _orig:
        DM.held = _orig.pop('held')
        DM.expected_receipts = _orig.pop('expected_receipts')
        st.new_cohort_from_pool = decide.stp.new_cohort_from_pool = _orig.pop('new_cohort_from_pool')
        st.opening_carry = _orig.pop('opening_carry')
        DM.dval_shocked = _orig.pop('dval_shocked')


def stats(path):
    T = getattr(path, '_m2_dectab', {}) or {}
    nb = 0
    for e in T.values():
        if e.cols:
            nb += sum(v.nbytes for v in e.cols.values())
    return dict(STATS, tables=len(T), table_bytes=nb)
