"""W14: path set-up for the three valuation workloads on the base model (``w14alm``; W0's
``w0path`` underneath, unchanged).

A path registry entry (``inputs[p]``, a dict) is W0's simple-policy entry (``book``, ``liab``)
plus:

* ``scen``    the path's market, as plain arrays (``DerivedScenario``) made from a base
  scenario: ``{'stress': <stress>, 'v_from': v, 'on': q}`` -- the market of path item ``q``'s
  scenario (default: the book's captured path) with a capital stress applied at every time node
  from ``v`` on (``v`` = 0: the stress at t0; ``v`` > 0: a stress at a forward valuation date,
  the months before untouched), or ``{'arrays': {...}, 'label': ...}`` -- zero curves, FX and
  cash rates given whole (an outer scenario from a generator).  The fixings, cash accrual and FX
  by month are derived from the arrays (``derive``), as Milestone I's path Cells derive them.
  ``None``: the book's captured path (W0).
* ``share``   a path key: this item's market is that item's, unchanged -- it reuses that item's
  kernel table (contexts, value table, lists) and arrays (an asset-unchanged valuation: a
  liability-only stress, or a forward valuation on the outer scenario itself).
* ``lshock``  the liability model's stress index (``build_liab14.STRESSES``; -1 the base).
* ``start``   ``(q, b, v)``: a forward valuation: runs on this item start at month ``v`` from
  the state of the run item ``Run[q, b]`` after its month v - 1 (that run must have closed it):
  units held, cash by currency and collateral by netting set, scaled by a trial's factor.

Stresses (``STRESS``; UNVERIFIED against the Bermuda rules, ARCHITECTURE.md 4.7): ``ir_up`` /
``ir_down`` (a parallel bump, annually compounded, of every discount and projection curve of
both currencies, of the cash rates, and so of the fixings derived from them), ``spread`` (every
spread role +100 bp), ``fx`` (EUR -25 % against USD), ``lapse_up`` (liabilities only).
"""
import os
import time
from pathlib import Path

import numpy as np

import w0path
from w0path import (ARRAYS, SCALARS, _pc, _ro, kernel, liab_source, load_sec, rss,  # noqa: F401
                    scen_tab, BOOKS)

LIAB14 = Path(os.environ.get('W14_LIAB', '/root/alm_build/m2/w14/liab_O3'))
# liability stress index of build_liab14.STRESSES
LSHOCK = {'ir_up': 0, 'ir_down': 1, 'lapse_up': 2}
# the asset-side market change of each stress (None: the market is unchanged)
STRESS = {
    'base': None,
    'ir_up': dict(kind='parallel', size=0.01),
    'ir_down': dict(kind='parallel', size=-0.01),
    'spread': dict(kind='spread', size=0.01),
    'fx': dict(kind='fx', size=-0.25, ccy='EUR'),
    'lapse_up': None,
}


def _shock(st):
    import almcore.marketlib as mkl
    if st['kind'] == 'parallel':
        return mkl.Shock('parallel', size=st['size'], compounding='annual',
                         label=f"parallel {st['size'] * 1e4:+g} bp annual")
    if st['kind'] == 'spread':
        return mkl.Shock('spread', size=st['size'], label=f"spread {st['size'] * 1e4:+g} bp")
    if st['kind'] == 'fx':
        return mkl.Shock('fx', size=st['size'], ccy=st.get('ccy'),
                         label=f"fx {st.get('ccy')} {st['size'] * 100:+g} %")
    raise ValueError(st)


class DerivedScenario:
    """A path given as plain arrays over a base scenario (a ``PathData`` or another
    ``DerivedScenario``): zero curves ``zero`` [nodes, roles, grid], FX ``fx`` and cash rates
    ``cash`` [nodes, currencies] (each defaulting to the base's).  Derived from the arrays, as
    Milestone I's path Cells derive them (``core/model/cells_path.py``): the fixing table
    (``marketlib.fixings.build`` over the base table's days) when ``rates`` is set, the cash
    accrual by month ``acc[t] = exp(cash[t] / 12)`` and the value today of each currency
    ``fxv[t] = ctx(t).fx_today(k)``.  Months before ``v_from`` are the base's (the contexts of
    months t < v_from - 1 are the base's own objects: shared, read only).  Set information,
    CSAs, books, pools and the captured liabilities are the base's."""

    def __init__(self, base, zero=None, fx=None, cash=None, v_from=0, rates=False, fxmove=False,
                 label='', parts=None):
        import almcore.marketlib as mkl
        from almcore.scenariolib.schema import ScenarioPath
        p = {} if parts is None else parts
        a = _pc()
        sp = base.scen_path
        self.base, self.label, self.v_from = base, label, int(v_from)
        if not np.array_equal(sp.months, np.arange(len(sp.months))):
            raise ValueError('DerivedScenario: monthly time nodes 0 .. T expected')
        self.scen_path = ScenarioPath(
            months=sp.months, zero=sp.zero if zero is None else np.ascontiguousarray(zero, float),
            fx=sp.fx if fx is None else np.ascontiguousarray(fx, float),
            cash=sp.cash if cash is None else np.ascontiguousarray(cash, float), credit=sp.credit)
        self.info, self.n_table, self.T = base.info, base.n_table, base.T
        if rates:
            f0 = base.fixings
            self.fixings = mkl.fixings.build(self.info, self.scen_path, None, f0.base,
                                             f0.base + f0.table.shape[1] - 1)
        else:
            self.fixings = base.fixings
        p['fixings'] = _pc() - a
        a = _pc()
        if rates:
            c = self.scen_path.cash
            self.acc = {t: (base.acc[t] if t < self.v_from else np.exp(c[t] / 12.0))
                        for t in base.acc}
        else:
            self.acc = base.acc
        self._ctx = {}
        self._fxmove = fxmove
        self._fxv = None
        p['acc'] = _pc() - a

    def ctx(self, t):
        import almcore.marketlib as mkl
        if t + 1 < self.v_from:
            return self.base.ctx(t)
        c = self._ctx.get(t)
        if c is None:
            c = self._ctx[t] = mkl.make_context(self.info, self.scen_path, t + 1,
                                                mkl.Shock('none'), self.n_table, self.fixings)
        return c

    @property
    def fxv(self):
        if not self._fxmove:
            return self.base.fxv
        if self._fxv is None:
            C = len(self.info.currencies)
            self._fxv = {t: (self.base.fxv[t] if t + 1 < self.v_from else
                             np.array([self.ctx(t).fx_today(k) for k in range(C)]))
                         for t in self.base.fxv}
        return self._fxv

    def __getattr__(self, k):
        if k.startswith('__'):
            raise AttributeError(k)
        return getattr(self.base, k)


def stressed(base, name, v_from=0, parts=None):
    """``base``'s market with the stress ``name`` at every time node from ``v_from`` on (plain
    arrays; ``STRESS``).  A rate stress moves the zero curves of the discount and projection
    roles (marketlib's parallel shock, annually compounded), the cash rates in the same
    convention (``log(exp(r) + size)``), and so the fixings and accrual derived from them; a
    spread stress the spread roles; an FX stress the FX spots (and the value today by month)."""
    from almcore.marketlib import shocks
    st = STRESS[name]
    if st is None:
        raise ValueError(f'{name}: the market is unchanged (share the base path item)')
    sh = _shock(st)
    sp = base.scen_path
    zero, fx = np.array(sp.zero, copy=True), np.array(sp.fx, copy=True)
    cash = None
    for i in range(v_from, len(sp.months)):
        zero[i], fx[i] = shocks.apply(sh, base.info, sp.zero[i], sp.fx[i])
    rates = st['kind'] == 'parallel'
    if rates:
        cash = np.array(sp.cash, copy=True)
        cash[v_from:] = np.log(np.exp(sp.cash[v_from:]) + st['size'])
    return DerivedScenario(base, zero=None if st['kind'] == 'fx' else zero,
                           fx=fx if st['kind'] == 'fx' else None, cash=cash,
                           v_from=v_from, rates=rates, fxmove=st['kind'] == 'fx',
                           label=f'{name} from month {v_from}: {sh.name()}', parts=parts)


def generated(base, seed, sigma_bp=60.0, fx_sigma=0.08, label=None, parts=None):
    """An outer scenario from a stand-in generator, as plain arrays over ``base``'s market: an
    annual random walk of parallel rate shifts (annually compounded, every discount and
    projection role and the cash rates; ``sigma_bp`` a year) and of the EUR spot (log, ``fx_sigma``
    a year), interpolated monthly, seed ``seed``.  NOT a calibrated ESG: it stands in for one to
    measure the cost of an array-defined outer scenario.  Fixings, accrual and FX by month are
    derived from the arrays."""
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
    return DerivedScenario(base, zero=zero, fx=fx, cash=cash, v_from=0, rates=True, fxmove=True,
                           label=label or f'generated stand-in seed {seed}', parts=parts)


# ------------------------------------------------------------------ one path item

def books_of(inputs):
    return w0path.books_of({p: e for p, e in inputs.items() if 'share' not in e})


def _scenario(inputs, p, bd, Path, parts):
    """The scenario object of entry p (the book's path, a stressed or generated one)."""
    e = inputs[p]
    sc = e.get('scen')
    if sc is None:
        return bd.path
    if 'stress' in sc:
        on = sc.get('on')
        base = bd.path if on is None else _scen_obj(inputs, on, Path)
        return stressed(base, sc['stress'], sc.get('v_from', 0), parts)
    if sc.get('copy'):              # the same market as plain arrays, contexts rebuilt from v
        on = sc.get('on')
        base = bd.path if on is None else _scen_obj(inputs, on, Path)
        return DerivedScenario(base, v_from=sc.get('v_from', 0), label='copy', parts=parts)
    if 'gen' in sc:
        return generated(bd.path, **sc['gen'], parts=parts)
    raise ValueError(f'path {p}: scen {sc!r}')


def _scen_obj(inputs, q, Path):
    Path[q]
    return inputs[q]['path_obj']


def make(inputs, p, Book, Path, Run):
    """The path item ``Path[p]``'s References (W0's ``w0path.make`` for a simple-policy entry,
    with the scenario as plain arrays, a shared asset table, a liability stress and a forward
    start).  Parts' seconds go to ``inputs[p]['parts']``, resident bytes to ``['mem']``."""
    if inputs is None:
        raise ValueError('w14path.make: the path registry (Path.inputs) is None: '
                         'w14alm.attach(m, inputs) sets it')
    if p not in inputs:
        raise KeyError(f'w14path.make: path {p!r} is not in the registry')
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
            raise ValueError('w14path.make: a simple-policy entry with its book item')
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
    """The opening book's values from month ``t_from`` (``kreal.fill_open``)."""
    return kernel().fill_open(tb, nthreads, t_from)
