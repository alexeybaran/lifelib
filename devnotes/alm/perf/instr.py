"""Instrumentation for the run-time attribution: calls, exclusive seconds and items per call
of the library functions the Cells call, and (exported models only) the evaluations and own
seconds of every Cell.

One stack for both: a wrapped call's exclusive time is its time less the time of the wrapped
calls (library functions and Cell evaluations) it makes, so every second of the run is counted
once -- in the innermost wrapped frame that was running.  What is left outside every wrapped
frame is the driver's own loop and the cache hits of the Cells it calls.

Items per call (``sizer``): the packages of the book a function is given (``npkg``) with their
split by instrument family (BOND, FRN, IRS, ASSET_SWAP, HEDGED_FX_BOND, FLOWS = supplied rows),
the month of the context, and a second size where one matters (months of a receipts table,
buckets of a ladder, risk columns, LP rows / columns).

The bookkeeping after each call (sizes, records) is timed and kept out of every frame's
exclusive time; what it does not remove (two clock reads and a list push / pop per call, about
0.3 microseconds) is measured as the instrumented run's total less the plain run's.
"""
from __future__ import annotations

import sys
import time
import types
from collections import defaultdict

import numpy as np

pc = time.perf_counter
FAMILIES = ('BOND', 'FRN', 'IRS', 'ASSET_SWAP', 'HEDGED_FX_BOND', 'FXFWD', 'FLOWS', 'OTHER')
_FI = {f: i for i, f in enumerate(FAMILIES)}


class Rec:
    __slots__ = ('n', 'excl', 'incl', 'items', 'x', 'fam', 'raw', 'kids')

    def __init__(self):
        self.n = 0
        self.kids = 0
        self.excl = 0.0
        self.incl = 0.0
        self.items = 0
        self.x = 0
        self.fam = [0] * len(FAMILIES)
        self.raw = None

    def dump(self):
        d = dict(calls=self.n, excl_s=self.excl, incl_s=self.incl, items=self.items, x=self.x,
                 wrapped_children=self.kids)
        if any(self.fam):
            d['items_by_family'] = dict(zip(FAMILIES, self.fam))
        if self.raw is not None:
            d['bin_cols'] = ['calls', 'n', 'x', 'excl_s'] + list(FAMILIES)
            d['bins'] = bins(self.raw)
            if len(self.raw) <= 2000:
                d['raw_cols'] = ['n', 'month', 'x', 'excl_s', 'cohort', 'caller', 'phase'] + list(FAMILIES)
                d['raw'] = self.raw
        return d


def cohort_class(c):
    """0: the opening book; 1..: a decision's purchases (origin dm + 1) or a merged cohort;
    <0: the candidate pool / templates (origin -1); -9: unknown."""
    if c == 0:
        return 'opening'
    if c > 0:
        return 'purchased'
    return 'pool' if c != -9 else 'other'


def bins(raw):
    """Calls aggregated by phase | caller | cohort class | 12-month block of the context's
    month | 12-month block of the cohort's age (month - origin; purchased cohorts): calls, sum
    of items, of the second size, of exclusive seconds, items by family."""
    out = {}
    for r in raw:
        n, m, x, s, c, caller, ph = r[:7]
        fam = r[7:]
        cl = cohort_class(c)
        age = (m - c) // 12 if cl == 'purchased' and m >= 0 else -1
        k = f'{ph}|{caller}|{cl}|{m // 12 if m >= 0 else -1}|{age}'
        b = out.get(k)
        if b is None:
            b = out[k] = [0, 0, 0, 0.0] + [0] * len(FAMILIES)
        b[0] += 1
        b[1] += n
        b[2] += x
        b[3] += s
        for i, f in enumerate(fam):
            b[4 + i] += f
    return out


REC: dict[str, Rec] = {}
CALLS = defaultdict(int)          # Cell calls including cache hits (mode 'calls')
_STACK: list = []
_KIDS: list = []                  # wrapped calls made directly by each open frame
_KEYS: list = []                  # keys of the open frames (a raw record names its caller)
PHASE = ['']                      # the driver's phase (market, liabilities, run, report, ...)
OVER = [0.0]                      # bookkeeping seconds removed from the frames
RAW = set()                       # keys whose calls are kept one by one
_FAMCACHE = {}


def _fam(book):
    b = getattr(book, 'book', book)
    k = id(b)
    hit = _FAMCACHE.get(k)
    if hit is not None and hit[0] is b:
        return hit[1]
    v = [0] * len(FAMILIES)
    if getattr(b, 'kind', None) == 'flows':
        v[_FI['FLOWS']] = int(b.npkg)
    else:
        for f in getattr(b, 'pk_family', ()):
            v[_FI.get(f, _FI['OTHER'])] += 1
    _FAMCACHE[k] = (b, v)
    return v


def _month(a, k):
    for x in list(a) + list(k.values()):
        m = getattr(x, 'as_of', None)
        if m is not None and hasattr(x, 'date'):
            try:
                return int(m)
            except Exception:
                return -9
    return -9


def _cohort(a):
    """The origin cohort of the first package of the book argument (0: the opening book; a
    decision's purchases: dm + 1; the candidate pool: its template's origin), else -9."""
    b = a[0] if a else None
    b = getattr(b, 'book', b)
    try:
        return int(b.pk_origin[0, 0]) if b.npkg else -9
    except Exception:
        return -9


def book_sizer(pos=0, x=None):
    def s(a, k):
        b = a[pos] if len(a) > pos else None
        if b is None or not hasattr(b, 'npkg'):
            for v in list(a) + list(k.values()):
                if hasattr(v, 'npkg') and hasattr(v, 'pk_lo'):
                    b = v
                    break
        if b is None:
            return 1, -9, 0, None
        xv = x(a, k) if x else 0
        return int(b.npkg), _month(a, k), xv, _fam(b)
    return s


def holdings_sizer(pos=0):
    def s(a, k):
        q = a[pos]
        return int(sum(len(v) for v in q.values())), -9, len(q), None
    return s


def one_sizer(a, k):
    return 1, _month(a, k), 0, None


def wrap(owner, name, key, sizer=None, raw=False):
    f = owner.__dict__.get(name, None) if isinstance(owner, type) else None
    if f is None:
        f = getattr(owner, name)
    if getattr(f, '_perf', False):
        return
    rec = REC.setdefault(key, Rec())
    if raw:
        rec.raw = []
    sz = sizer

    def g(*a, **k):
        t0 = pc()
        _STACK.append(0.0)
        _KIDS.append(0)
        _KEYS.append(key)
        try:
            return f(*a, **k)
        finally:
            t1 = pc()
            dt = t1 - t0
            inner = _STACK.pop()
            _KEYS.pop()
            rec.kids += _KIDS.pop()
            if _KIDS:
                _KIDS[-1] += 1
            rec.n += 1
            rec.excl += dt - inner
            rec.incl += dt
            if sz is not None:
                try:
                    n, m, xv, fam = sz(a, k)
                except Exception:
                    n, m, xv, fam = 0, -9, 0, None
                rec.items += n
                rec.x += xv
                if fam is not None:
                    for i, c in enumerate(fam):
                        rec.fam[i] += c
                if rec.raw is not None:
                    rec.raw.append([n, m, xv, round(dt - inner, 9), _cohort(a),
                                    _KEYS[-1] if _KEYS else '', PHASE[0]]
                                   + (list(fam) if fam else []))
            t2 = pc()
            OVER[0] += t2 - t1
            if _STACK:
                _STACK[-1] += dt + (t2 - t1)
    g._perf = True
    g.__wrapped__ = f
    setattr(owner, name, g)


# ------------------------------------------------------------------ the library

def _nj(a, k):
    p = a[2] if len(a) > 2 else k.get('plan')
    return int(getattr(p, 'nj', 0))


def _edges(a, k):
    e = a[2] if len(a) > 2 else k.get('edges')
    return len(e)


def _months(a, k):
    return int(a[3]) if len(a) > 3 else 0


def _decide_rows(a, k):
    inp = a[1] if len(a) > 1 else k.get('inputs')
    h, c = getattr(inp, 'held', None), getattr(inp, 'cand', None)
    return int(getattr(h, 'n', 0) or 0) + int(getattr(c, 'n', 0) or 0), int(getattr(inp, 'as_of', -9)), \
        int(getattr(c, 'n', 0) or 0), None


def _strategy_decide(a, k):
    return _decide_rows((None,) + tuple(a[1:2]), k)


def _highs(a, k):
    h = a[0]
    return int(h.getNumRow()), -9, int(h.getNumCol()), None


def _ut_sizer(a, k):
    n, m, xv, fam = book_sizer(0)(a, k)
    return n, int(k.get('t', m)), xv, fam


def library(raw=True):
    """Wrap the library functions the Cells call (module attributes, so a Cell's
    ``assetlib.values(...)`` goes through the wrapper), with sizes."""
    import almcore.assetlib as al
    import almcore.marketlib as ml
    import almcore.marketlib.fixings as mf
    import almcore.portfoliolib as pl
    import almcore.portfoliolib.decision as dec
    import almcore.portfoliolib.buffers as bf
    import almcore.portfoliolib.saa as saa
    import almcore.portfoliolib.plancheck as pck
    import almcore.portfoliolib.strategy as ps
    import almcore.mandate as md
    import almcore.mandate.xmandate as xm
    import almcore.mandate.rules as rules
    import almcore.mandate.lp as lp
    import almcore.mandate.solve as solve
    from model import helpers as mh
    B = book_sizer
    wrap(al, 'values', 'assetlib.values', B(0), raw)
    wrap(al, 'value_risk', 'assetlib.value_risk', B(0, _nj), raw)
    wrap(al, 'receipts', 'assetlib.receipts', B(0, _months), raw)
    for n in ('reprice', 'take', 'merge', 'attach', 'concat'):
        if hasattr(al, n):
            wrap(al, n, 'assetlib.' + n, B(0), raw)
    wrap(ml, 'make_context', 'marketlib.make_context', one_sizer, raw)
    wrap(mf, 'build', 'marketlib.fixings')
    wrap(pl, 'receipts_ccy', 'portfoliolib.receipts_ccy', B(0), raw)
    wrap(pl, 'trade_cash', 'portfoliolib.trade_cash', B(0), raw)
    wrap(pl, 'mtm_by_netting', 'portfoliolib.mtm_by_netting', B(0), raw)
    wrap(pl, 'apply', 'portfoliolib.apply', holdings_sizer(0), raw)
    wrap(pl, 'funding_sale', 'portfoliolib.funding_sale', holdings_sizer(0), raw)
    for n in ('coll_matrix', 'fx_convert', 'merge_candidates', 'empty_plan', 'buffer',
              'value_by', 'value_by_family', 'risk_by_netting', 'free_units', 'by_ccy',
              'check_applied', 'take_plan', 'check_decision_plan'):
        if isinstance(getattr(pl, n, None), types.FunctionType):
            wrap(pl, n, 'portfoliolib.' + n)
    for n, f in list(vars(pck).items()):
        if isinstance(f, types.FunctionType) and not n.startswith('_') and f.__module__ == pck.__name__:
            wrap(pck, n, 'plancheck.' + n)
    for n, f in list(vars(saa).items()):
        if isinstance(f, types.FunctionType) and not n.startswith('_') and f.__module__ == saa.__name__:
            wrap(saa, n, 'saa.' + n, B(0) if n == 'bucket_keys' else None)
    wrap(bf, 'bracket', 'buffers.bracket')
    wrap(dec, 'unit_table', 'decision.unit_table', _ut_sizer, raw)
    wrap(dec, 'expected_ladder', 'decision.expected_ladder', B(0, _edges), raw)
    for n in ('stack', 'post_units', 'post_buffer', 'post_bracket', 'liquidity_after',
              'plan_from_units', 'to_mandate_objects', 'deriv_annuity_cost', 'deriv_notional',
              'deriv_cost', 'empty_held', 'cand_dvd', 'liquidity'):
        if isinstance(getattr(dec, n, None), types.FunctionType):
            wrap(dec, n, 'decision.' + n)
    wrap(md.Decisions, 'decide', 'mandate.decide', _decide_rows, raw)
    wrap(ps.Strategy, 'reinvest', 'strategy.reinvest')
    wrap(ps.Strategy, 'fund', 'strategy.fund')
    wrap(ps.Strategy, 'half_spreads', 'strategy.half_spreads')
    wrap(rules, 'decide', 'rule.decide')
    wrap(xm, 'decision_data', 'lp.decision_data')
    wrap(xm.Mandate, 'build', 'lp.model_build')
    wrap(xm, 'to_tradeplan', 'lp.to_tradeplan')
    wrap(lp, 'compile_model', 'lp.matrix')
    wrap(solve, 'check_plan', 'lp.check_plan')
    try:
        import highspy
        wrap(highspy.Highs, 'run', 'highs.run', _highs, raw)
    except Exception as e:          # pragma: no cover
        print('highspy.Highs.run not wrapped:', e, file=sys.stderr)
    for n, f in list(vars(mh).items()):
        # limit_key / limit_label: ~5 million calls of ~0.1 microsecond from the read-back's
        # limit check -- wrapped they would add seconds; they stay in their Cell's own time
        if n in ('limit_key', 'limit_label'):
            continue
        if isinstance(f, types.FunctionType) and not n.startswith('_') and f.__module__ == mh.__name__:
            wrap(mh, n, 'helpers.' + n, B(0) if n in ('dval', 'struck_pool', 'eligible') else None,
                 raw and n in ('dval', 'struck_pool'))


def abs_kernels(raw=True):
    """ABS-3's kernels as bench/w1abs.py's ``instrument`` names them."""
    from loanlib import api
    from abslib import tranches as atr
    wrap(api, 'project_fused', 'abs.loans', _loans_sizer, raw)
    for n in ('value', 'calibrate'):
        wrap(atr, n, 'abs.legkernel.' + n)
    wrap(atr, 'book', 'abs.legbook')


def projected_months(tape, v0, lag, nw):
    """Loan-months the loan kernel projects from v0: per loan from v0 to its last month with a
    flow (maturity or v0, plus the recovery lag, capped at nw - 1: loanlib.engine.last_month)."""
    term = np.asarray(tape['term'], np.int64)
    age0 = np.asarray(tape['age0'], np.int64)
    last = np.minimum(np.maximum(v0 + lag, term - age0 + lag), nw - 1)
    return int(np.maximum(last - v0, 0).sum())


def _loans_sizer(a, k):
    """project_fused(tape, v0, state, mr, idx, cp, cd, cs, lag, ...): items = the loan-months
    projected (each loan from v0 to its last month with a flow), the start month v0, and x =
    loan-view-months projected (items x views; idx is [nv, nw])."""
    tape = a[0] if a else None
    v0 = int(a[1]) if len(a) > 1 and np.ndim(a[1]) == 0 else 0
    idx = a[4] if len(a) > 4 else k.get('idx')
    lag = int(a[8]) if len(a) > 8 else int(k.get('lag', 0))
    if not (isinstance(tape, dict) and hasattr(idx, 'shape')):
        return 1, v0, 0, None
    nv, nw = idx.shape
    lm = projected_months(tape, v0, lag, nw)
    # the family slots carry the split of the calls (no instrument families here):
    # [deal runs, their loan-months, node runs with one view, their loan-months, node runs with
    # several views, their loan-months, their loan-view-months, 0]
    deal = 'save_v' in k and len(k['save_v']) > 0
    fam = [1, lm, 0, 0, 0, 0, 0, 0] if deal else \
        ([0, 0, 1, lm, 0, 0, 0, 0] if nv == 1 else [0, 0, 0, 0, 1, lm, lm * nv, 0])
    return lm, v0, lm * nv, fam


# ------------------------------------------------------------------ the Cells (exported)

def _space_name(modname, clsname):
    parts = [p[3:] for p in modname.split('.') if p.startswith('_m_')]
    return '.'.join(parts + [clsname[3:]])


def cells(package, calls=False):
    """Wrap every Cell formula (``_f_<name>``) of every Space class of the exported package:
    an evaluation (cache miss) is counted with its own seconds.  ``calls``: also count every
    call of the Cell (cache hits included; untimed).  Item-space creation: ``__init__`` of the
    Space classes is timed as 'space:<name>'.  Returns the number of Cells wrapped."""
    from importlib import import_module
    pkg = import_module(package)
    n = 0
    mods = [m for name, m in list(sys.modules.items())
            if name.startswith(package + '.') and name.endswith('_mx_classes')]
    for mod in mods:
        for cname, cls in list(vars(mod).items()):
            if not (isinstance(cls, type) and cname.startswith('_c_')):
                continue
            sp = _space_name(mod.__name__, cname)
            names = getattr(mod, '_v_cells_names_' + cname[3:], None) or []
            for a in list(vars(cls)):
                if a.startswith('_f_'):
                    wrap(cls, a, 'cell:' + sp + '.' + a[3:])
                    n += 1
            if calls:
                for a in names:
                    f = cls.__dict__.get(a)
                    if isinstance(f, types.FunctionType):
                        _count(cls, a, 'call:' + sp + '.' + a)
            if '__init__' in vars(cls):
                wrap(cls, '__init__', 'space:' + sp)
    del pkg
    return n


def _count(owner, name, key):
    f = owner.__dict__[name]

    def g(*a, **k):
        CALLS[key] += 1
        return f(*a, **k)
    g._perf = True
    setattr(owner, name, g)


def dump():
    return dict(records={k: r.dump() for k, r in REC.items() if r.n},
                cell_calls=dict(CALLS), bookkeeping_s=OVER[0])


def reset():
    for r in REC.values():
        r.__init__() if r.raw is None else (r.__init__(), setattr(r, 'raw', []))
    CALLS.clear()
    OVER[0] = 0.0
