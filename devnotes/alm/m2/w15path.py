"""W15: native scenario set-up for the three valuation workloads (W14's ``w14path`` with the
scenario built from plain arrays straight into the kernel).

What W14 built in Python per valuation market, W15 builds from the arrays with no Python object
per month and no call per node:

* the **market**: ``kreal.NMarket`` reads the zero curves [nodes, roles, grid] in place and
  gives the kernel the discount factors of ``MarketContext.df`` (the same arithmetic, in C), the
  quote for the spot date and the fixing table cut at each node's date -- in place of 601
  ``MarketContext`` objects (``marketlib.make_context``);
* the **stress** of the arrays: one NumPy operation per role over every node from ``v_from``
  (``shocks.apply`` node by node in W14);
* the **fixings**: ``kreal.fixing_logdiff`` (``curves.lnp`` in C for every index and day) and
  one ``np.expm1`` over the table (``marketlib.fixings.build``: NumPy per index and node);
* the **receipts** on other fixings: ``kreal.sparse_receipts`` per source book, sparse
  directly (``assetlib.receipts`` dense, then ``kbook.sparse_rows``); shared with every
  scenario on the same fixing table (an asset-only stress forward on a generated outer reuses
  the outer's);
* **accrual and FX by month**: ``np.exp`` over the cash-rate array, ``NMarket.fx_today``.

Every value is the one W14 computes (checked bit for bit: ``experiments/m2/w15/check_scen.py``).
The transcendental functions NumPy applies (``exp``, ``log``, ``expm1``) stay NumPy's, applied
to whole arrays: NumPy's SIMD loops are not the C library's, so the C code computes only their
arguments.  ``W15_SCEN=w14`` builds W14's objects instead (``w14path``), for comparison.

Registry entries are W14's (``w14path``): ``book``, ``liab``, ``scen`` (``stress``/``v_from``/
``on``, ``gen``, ``copy``), ``share``, ``lshock``, ``start``.
"""
import os

import numpy as np

import w0path
import w14path
from w0path import ARRAYS, SCALARS, _pc, _ro, kernel, liab_source, load_sec, rss, BOOKS  # noqa: F401
from w14path import LIAB14, LSHOCK, STRESS, books_of, _shock  # noqa: F401

MODE = os.environ.get('W15_SCEN', 'native')     # 'native' (W15) or 'w14' (W14's objects)

_NODE = {}


def _nodes(info, N):
    """(dates int32, FX spot lags int32, dates int64) of nodes 0 .. N - 1: one per set."""
    k = (id(info), N)
    r = _NODE.get(k)
    if r is None:
        nd = info.node_dates_of(np.arange(N))
        r = _NODE[k] = (np.ascontiguousarray(nd, np.int32),
                        np.array([info.spot_day(m) for m in range(N)], np.int32),
                        np.ascontiguousarray(nd, np.int64), info)
    return r[:3]


def _codes(info):
    c = info.__dict__.get('_w15_codes')
    if c is None:
        c = info.__dict__['_w15_codes'] = dict(
            grid=np.ascontiguousarray(info.grid, float),
            kind=np.ascontiguousarray(info.kind, np.int32),
            base=np.ascontiguousarray(info.base, np.int32),
            scomp=np.ascontiguousarray(info.scomp, np.int32),
            sfreq=np.ascontiguousarray(info.sfreq, np.int32),
            disc_of=np.ascontiguousarray(info.disc_of, np.int32))
    return c


class _Rows:
    """Rows of a [nodes, currencies] array by month t (node t + off): what W14 kept as a dict
    {t: array} (``acc``, ``fxv``)."""

    def __init__(self, a, off, keys):
        self.a, self.off, self._keys = a, off, keys

    def __getitem__(self, t):
        return self.a[t + self.off]

    def __iter__(self):
        return iter(self._keys)

    def __len__(self):
        return len(self._keys)


def market(info, zero, fx, fix):
    """``kreal.NMarket`` of the arrays (zero [N, R, G], fx [N, K]) with the fixing table
    ``fix`` (a ``FixingTable`` or None) and its quotes for the spot date (``_quote``)."""
    kr = kernel()
    N = zero.shape[0]
    c = _codes(info)
    date, spot, _ = _nodes(info, N)
    nm = kr.NMarket(zero, fx, c['grid'], c['kind'], c['base'], c['scomp'], c['sfreq'],
                    c['disc_of'], int(info.rep), int(info.interp), int(info.memo_days), date, spot,
                    None if fix is None else fix.table, 0 if fix is None else int(fix.base))
    d, use = nm.quote_logdiff(1 if info.fx_convention == 'quote' else 0)
    nm.set_fxq(np.ascontiguousarray(np.where(use, fx * np.exp(d), fx)))
    return nm


def fixings(info, zero, f0):
    """``marketlib.fixings.build(info, path, None, f0.base, f0.base + days - 1)`` on the zero
    curves ``zero`` (every index of the set, days of the table ``f0``)."""
    from almcore.marketlib.fixings import FixingTable
    kr = kernel()
    N = zero.shape[0]
    _, _, nd = _nodes(info, N)
    ix = info.indices
    roles = [info.role_index[d.role] for d in ix]
    nday = f0.table.shape[1]
    D = kr.fixing_logdiff(zero, _codes(info)['grid'], nd, int(f0.base), int(nday), roles,
                          [int(d.lag_days) for d in ix], [int(d.tenor_days) for d in ix],
                          int(info.interp))
    E = np.expm1(D)
    for i, d in enumerate(ix):
        E[i] = E[i] / (d.tenor_days / d.basis)
    return FixingTable(int(f0.base), E, tuple(d.name for d in ix))


class NativeScenario:
    """A valuation market as plain arrays with the kernel's market built from them
    (``NMarket``).  ``base`` is the scenario it derives from (a ``PathData`` or another
    ``NativeScenario``): set information, CSAs, books, pools and the captured liabilities are
    the base's; months before ``v_from`` take the base's accrual and FX by month (W14's
    ``DerivedScenario``).  ``rates``: the fixings, accrual (and receipts) come from the arrays;
    ``fxmove``: FX by month comes from the market."""

    def __init__(self, base, zero=None, fx=None, cash=None, v_from=0, rates=False, fxmove=False,
                 label='', parts=None):
        from almcore.scenariolib.schema import ScenarioPath
        p = {} if parts is None else parts
        sp = base.scen_path
        self.base, self.label, self.v_from = base, label, int(v_from)
        if not np.array_equal(sp.months, np.arange(len(sp.months))):
            raise ValueError('NativeScenario: monthly time nodes 0 .. T expected')
        self.scen_path = ScenarioPath(
            months=sp.months, zero=sp.zero if zero is None else np.ascontiguousarray(zero, float),
            fx=sp.fx if fx is None else np.ascontiguousarray(fx, float),
            cash=sp.cash if cash is None else np.ascontiguousarray(cash, float), credit=sp.credit)
        self.info, self.n_table, self.T = base.info, base.n_table, base.T
        a = _pc()
        self.fixings = fixings(self.info, self.scen_path.zero, base.fixings) if rates \
            else base.fixings
        p['fixings'] = _pc() - a
        a = _pc()
        self.market = market(self.info, self.scen_path.zero, self.scen_path.fx, self.fixings)
        p['market'] = _pc() - a
        a = _pc()
        keys = sorted(base.acc)
        if rates:
            ex = np.exp(self.scen_path.cash / 12.0)
            acc = np.array([base.acc[t] if t < self.v_from else ex[t] for t in keys])
        else:
            acc = np.array([base.acc[t] for t in keys])
        self.acc = _Rows(np.ascontiguousarray(acc), -keys[0], keys)
        fk = sorted(base.fxv)
        if fxmove:
            ft = self.market.fx_today()
            fxv = np.array([base.fxv[t] if t + 1 < self.v_from else ft[t + 1] for t in fk])
        else:
            fxv = np.array([base.fxv[t] for t in fk])
        self.fxv = _Rows(np.ascontiguousarray(fxv), -fk[0], fk)
        self._rec = {}
        p['acc_fx'] = _pc() - a

    @classmethod
    def of_path(cls, path, parts=None):
        """A captured path (``PathData``) as a native market: its arrays, fixings, accrual and
        FX by month unchanged."""
        if isinstance(path, NativeScenario):
            return path
        return cls(path, label='captured', parts=parts)

    def receipts(self, bd, p):
        """The sparse receipts of the book ``bd``'s sources on this market's fixings: the book's
        when the fixing table is the book's, else computed once per fixing table (shared by
        every scenario that keeps it, e.g. an asset-only stress on a generated outer)."""
        if self.fixings is bd.fixings:
            return bd.rec
        own = getattr(self.fixings, '_w15_rec', None)
        if own is not None and own[0] is bd:
            p['receipts'] = 0.0
            return own[1]
        a = _pc()
        rec = receipts(bd, self.fixings)
        p['receipts'] = _pc() - a
        try:
            object.__setattr__(self.fixings, '_w15_rec', (bd, rec))
        except (AttributeError, TypeError):
            pass
        return rec

    def __getattr__(self, k):
        if k.startswith('__'):
            raise AttributeError(k)
        return getattr(self.base, k)


def receipts(bd, fix):
    """``w0path._receipts`` of the book's sources on the fixing table ``fix``, sparse directly
    (``kreal.sparse_receipts``)."""
    kr = kernel()
    rlo, rm, rv = [], [], []
    T = bd.T
    tab = np.ascontiguousarray(fix.table, float)
    for att, m, _ in bd.srcs:
        a = att.book.a
        m0, nm, sh = (0, T, 0) if m < 0 else (m, T - m, m)
        lo, mo, va = kr.sparse_receipts(
            a['cf_lo'], a['cf_month'], a['cf_kind'], a['cf_amount'], a['cf_fixing_date'],
            a['cf_gearing'], a['cf_spread'], a['cf_accrual_period'], a['cf_nominal'],
            np.ascontiguousarray(att.sa['lg_index'], np.int32), tab, int(fix.base), m0, nm, sh)
        rlo.append(lo)
        rm.append(mo)
        rv.append(va)
    return dict(rlo=rlo, rm=rm, rv=rv)


def stressed(base, name, v_from=0, parts=None):
    """W14's ``stressed`` on plain arrays, one NumPy operation per role over the nodes from
    ``v_from`` (``shocks.apply`` node by node in W14; the same elementwise arithmetic)."""
    st = STRESS[name]
    if st is None:
        raise ValueError(f'{name}: the market is unchanged (share the base path item)')
    sh = _shock(st)
    p = {} if parts is None else parts
    a = _pc()
    info = base.info
    sp = base.scen_path
    v = int(v_from)
    zero, fx, cash = None, None, None
    if sh.kind == 'parallel':
        zero = np.array(sp.zero, copy=True)
        roles = [c for c, r in enumerate(info.roles)
                 if r.kind in ('disc', 'proj') and (sh.ccy is None or r.ccy == sh.ccy)]
        for c in roles:
            z = np.ascontiguousarray(sp.zero[v:, c, :])
            if sh.compounding == 'continuous':
                zero[v:, c, :] = z + sh.size
            elif sh.compounding == 'annual':
                zero[v:, c, :] = np.log(np.exp(z) + sh.size)
            else:
                raise ValueError(sh.compounding)
        cash = np.array(sp.cash, copy=True)
        cash[v:] = np.log(np.exp(sp.cash[v:]) + st['size'])
    elif sh.kind == 'spread':
        zero = np.array(sp.zero, copy=True)
        for c, r in enumerate(info.roles):
            if r.kind == 'spread' and (sh.bucket is None or r.bucket == sh.bucket) and (
                    sh.ccy is None or r.ccy == sh.ccy):
                zero[v:, c, :] = sp.zero[v:, c, :] + sh.size
    elif sh.kind == 'fx':
        fx = np.array(sp.fx, copy=True)
        for j, ccy in enumerate(info.currencies):
            if ccy != info.reporting_ccy and (sh.ccy is None or ccy == sh.ccy):
                fx[v:, j] = sp.fx[v:, j] * (1.0 + sh.size)
    else:
        raise ValueError(sh.kind)
    p['shock'] = _pc() - a
    rates = st['kind'] == 'parallel'
    return NativeScenario(base, zero=zero, fx=fx, cash=cash, v_from=v, rates=rates,
                          fxmove=st['kind'] == 'fx',
                          label=f'{name} from month {v}: {sh.name()}', parts=parts)


def generated(base, seed, sigma_bp=60.0, fx_sigma=0.08, label=None, parts=None):
    """W14's stand-in generator (``w14path.generated``: the same arrays), as a native market.
    NOT a calibrated ESG."""
    rng = np.random.default_rng(seed)
    sp = base.scen_path
    n = len(sp.months)
    years = n // 12 + 2
    w = np.concatenate([[0.0], np.cumsum(rng.standard_normal(years))]) * sigma_bp * 1e-4
    f = np.concatenate([[0.0], np.cumsum(rng.standard_normal(years))]) * fx_sigma
    m = np.arange(n) / 12.0
    dr = np.interp(m, np.arange(years + 1), w)
    df = np.interp(m, np.arange(years + 1), f)
    info = base.info
    roles = [c for c, r in enumerate(info.roles) if r.kind in ('disc', 'proj')]
    zero = np.array(sp.zero, copy=True)
    for c in roles:
        zero[:, c, :] = np.log(np.maximum(np.exp(sp.zero[:, c, :]) + dr[:, None], 1e-6))
    cash = np.log(np.maximum(np.exp(sp.cash) + dr[:, None], 1e-6))
    fx = np.array(sp.fx, copy=True)
    for k, ccy in enumerate(info.currencies):
        if ccy != info.reporting_ccy:
            fx[:, k] = sp.fx[:, k] * np.exp(df)
    return NativeScenario(base, zero=zero, fx=fx, cash=cash, v_from=0, rates=True, fxmove=True,
                          label=label or f'generated stand-in seed {seed}', parts=parts)


# ------------------------------------------------------------------ one path item

def _scenario(inputs, p, bd, Path, parts):
    e = inputs[p]
    sc = e.get('scen')
    if MODE == 'w14':
        return w14path._scenario(inputs, p, bd, Path, parts)
    if sc is None:
        return NativeScenario.of_path(bd.path, parts)
    if 'stress' in sc:
        on = sc.get('on')
        base = bd.path if on is None else w14path._scen_obj(inputs, on, Path)
        return stressed(base, sc['stress'], sc.get('v_from', 0), parts)
    if sc.get('copy'):
        on = sc.get('on')
        base = bd.path if on is None else w14path._scen_obj(inputs, on, Path)
        return NativeScenario(base, v_from=sc.get('v_from', 0), label='copy', parts=parts)
    if 'gen' in sc:
        return generated(bd.path, **sc['gen'], parts=parts)
    raise ValueError(f'path {p}: scen {sc!r}')


def scen_tab(bd, scen, parts=None):
    """(WTab dict, run values) of the simple policy on the native scenario ``scen`` with the
    book ``bd`` (``w0path.scen_tab`` with the kernel's market in place of the contexts)."""
    if not isinstance(scen, NativeScenario):
        return w0path.scen_tab(bd, scen, parts)
    p = {} if parts is None else parts
    T, C = bd.T, bd.C
    a = _pc()
    if scen.market.N != T + 1:
        raise ValueError('the scenario\'s nodes differ from its book\'s (one valuation grid)')
    date, _, _ = _nodes(scen.info, T + 1)
    if not np.array_equal(date, bd.date):
        raise ValueError('the scenario\'s dates differ from its book\'s (one valuation grid)')
    rec = scen.receipts(bd, p)
    acc = np.ascontiguousarray(scen.acc.a[[scen.acc.off + t for t in range(T)]].ravel())
    fxf = np.ascontiguousarray(scen.fxv.a[[scen.fxv.off + t for t in range(-1, T)]].ravel())
    d = dict(bd.d)
    d.update(rec, market=scen.market, fxv=fxf, date=date)
    run = dict(bd.run, acc=acc, fxf=fxf)
    p['scenario_arrays'] = _pc() - a
    return d, run


def make(inputs, p, Book, Path, Run):
    """``w14path.make`` (the path item ``Path[p]``'s References) with the native scenario
    (``W15_SCEN=w14``: W14's own).  Parts' seconds go to ``inputs[p]['parts']``."""
    if MODE == 'w14':
        return w14path.make(inputs, p, Book, Path, Run)
    if inputs is None:
        raise ValueError('w15path.make: the path registry (Path.inputs) is None: '
                         'w15alm.attach(m, inputs) sets it')
    if p not in inputs:
        raise KeyError(f'w15path.make: path {p!r} is not in the registry')
    e = inputs[p]
    parts = e.setdefault('parts', {})
    mem = e.setdefault('mem', {})
    a0 = _pc()
    kr = kernel()
    if 'share' in e:
        q = e['share']
        Q = Path[q]
        out = {k: getattr(Q, k) for k in ('tb', 'src', 'T') + SCALARS}
        for k in ARRAYS:
            out[k + '_a'] = getattr(Q, k + '_a')
        e['path_obj'] = inputs[q]['path_obj']
        e['book'] = inputs[q]['book']
        if e.get('liab', inputs[q].get('liab')) != inputs[q].get('liab'):
            raise ValueError('a shared path item reads the liability source of the item it shares')
        tb, path, src = out['tb'], e['path_obj'], out['src']
        parts['shared'] = _pc() - a0
    else:
        if e.get('mode', 'simple') != 'simple' or Book is None or 'book' not in e:
            raise ValueError('w15path.make: a simple-policy entry with its book item')
        a = _pc()
        bd = Book[e['book']].shared
        parts['book'] = _pc() - a
        m0, a = rss(), _pc()
        path = _scenario(inputs, p, bd, Path, parts)
        parts['scenario'] = _pc() - a
        d, run = scen_tab(bd, path, parts)
        mem['scenario'] = rss() - m0
        m0, a = rss(), _pc()
        tb = kr.WTab(d)
        parts['wtab'] = _pc() - a
        mem['wtab'] = rss() - m0
        m0, a = rss(), _pc()
        kr.build_lists(tb)
        parts['lists'] = _pc() - a
        mem['lists'] = rss() - m0
        a = _pc()
        if e.get('liab') == 'sec14s':
            src = load_sec(e.get('liab_build', LIAB14), BOOKS[14]).Valuation
        else:
            src = liab_source(e, path, parts)
        parts['liab_load'] = _pc() - a
        run['scen_id'] = int(e.get('scen_id', 1))
        out = {'tb': tb, 'src': src, 'T': int(d['T'])}
        for k in SCALARS:
            out[k] = run[k]
        for k in ARRAYS:
            out[k + '_a'] = _ro(run[k])
        e['path_obj'] = path
    out['lshock'] = int(e.get('lshock', -1))
    st = e.get('start')
    C, NS = tb.C, tb.NS
    if st is None:
        out.update(v0=0, sbk=kr.WBook(tb, -1, -1.0), st_cash_a=_ro(np.zeros(C)), st_coll_a=_ro(np.zeros(NS)),
                   v_base=0.0, v_start0=0.0)
    else:
        a = _pc()
        q, bq, v = st
        R = Run[q, float(bq)]
        if not 1 <= v < tb.T:
            raise ValueError(f'path {p}: start month {v}')
        R.value(v - 1)                       # the outer run closed month v - 1
        cash = np.array([R.cash(k, v - 1) for k in range(C)])
        coll = np.array([R.coll(n, v - 1) for n in range(NS)])
        smv = kr.state_mv(tb, R.bk, v)
        fxf = out['fxf_a']
        csa = out['csa_ccy_a']
        s = 0.0
        for k in range(C):
            s = kr.fma3(cash[k], fxf[v * C + k], s)
        cf = 0.0
        for n in range(NS):
            cf += coll[n] * fxf[v * C + csa[n]]
        out.update(v0=int(v), sbk=R.bk, st_cash_a=_ro(cash), st_coll_a=_ro(coll),
                   v_base=float(R.value(v - 1)), v_start0=float(s + smv - cf))
        e['start_state'] = dict(cash=cash.tolist(), coll=coll.tolist(), state_mv=float(smv),
                                v_base=out['v_base'], v_start=out['v_start0'])
        parts['start_state'] = _pc() - a
    parts['total'] = _pc() - a0
    return out


def fill(tb, nthreads=1, t_from=-1):
    return kernel().fill_open(tb, nthreads, t_from)
