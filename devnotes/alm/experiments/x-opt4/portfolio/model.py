"""Build the reduced X-OPT2 portfolio model (live modelx) on one path and run it (copied from
x-opt/portfolio/model.py; references now point at almopt and the selling rule)."""
import gc
import inspect
import resource
import sys
import time
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import modelx as mx                                    # noqa: E402
import numpy as np                                     # noqa: E402

from almopt import decision as dc, xmandate as xm, rules, pool, fastev, tradeplan  # noqa: E402
from almopt import state as statemod                   # noqa: E402
from xo import gen, liab as liabmod, market, ue        # noqa: E402
import cells                                           # noqa: E402
import funding                                         # noqa: E402
import strategy                                        # noqa: E402


def build(N=5000, M=1000, ncur=2, B=12, n_dec=49, seed=0, method='lp', mandate=None,
          n_swaps=40, pricing=300, sale_mode='priority', cache_terms=True):
    inst = dc.Instance(N=N, M=M, ncur=ncur, B=B, seed=seed, n_swaps=n_swaps)
    m = mx.new_model('XOpt2Portfolio')
    st = m.new_space('Strategy')
    for name, fn in inspect.getmembers(strategy, inspect.isfunction):
        if fn.__module__ == strategy.__name__:
            st.new_cells(name, formula=fn)
    st.base = mandate or xm.default_mandate()
    st.replace, st.xm, st.rules = replace, xm, rules
    if method != 'lp':
        st.method.formula = f'lambda: {method!r}'          # a string keeps the source
    st.pricing.formula = f'lambda: {int(pricing)}'
    st.sale_mode.formula = f'lambda: {sale_mode!r}'
    s = m.new_space('Portfolio')
    for name, fn in inspect.getmembers(cells, inspect.isfunction):
        if fn.__module__ == cells.__name__:
            s.new_cells(name, formula=fn)
    for name in ('pool', 'state') + (() if cache_terms else ('pool_terms',)):
        s.cells[name].is_cached = False           # candidates leave nothing behind
    s.path, s.uni, s.liab = inst.path, inst.uni, inst.liab
    s.ue, s.gen, s.dc, s.poollib, s.fastev, s.np = ue, gen, dc, pool, fastev, np
    s.tradeplan, s.funding = tradeplan, funding
    s.Strategy = st
    s.P = dict(N=N, M=M, B=B, n_dec=n_dec, seed=seed, open_book=inst.open_book,
               open_q=inst.open_q, cash0=inst.cash, fx_cost=st.base.params.fx_cost)
    return m, s, inst


def run(s, T=None, checks=True):
    T = T or 12 * s.P['n_dec'] + 1
    rows = []
    t0 = time.perf_counter()
    for t in range(T):
        s.cash(t)
    wall = time.perf_counter() - t0
    for t in range(T):
        r = dict(t=t, decision=bool(s.is_decision(t)), live=s.live_units(t),
                 cohorts=len(s.qty(t)), cash=s.cash(t).tolist(), method=s.trades(t).method,
                 n_sell=len(s.trades(t).sell_row))
        if checks:
            r['id_cash'] = float(np.abs(s.id_cash(t)).max())
            r['id_units'], r['short'] = s.id_units(t)
            r['id_value'] = float(s.id_value(t))
        if r['decision']:
            d = (t + 1) // 12
            dec = s.decision(d)
            pl = dec['plan']
            r.update(d=d, pool=dec['pool_size'], held=dec['held'], n_buy=len(pl.buy_rows),
                     status=pl.status, objective=pl.objective, timing=dec['timing'],
                     binding=pl.diagnostics.get('n_binding'),
                     rows=pl.diagnostics.get('rows'), cols=pl.diagnostics.get('cols'),
                     relax=pl.diagnostics.get('relaxation'),
                     mv=s.market_value(t))
        rows.append(r)
    return rows, wall


def alive(kind=None):
    """ids of the Book / Eval / Candidates objects alive now (baseline for ``retained``)."""
    gc.collect()
    kinds = (ue.Book, ue.Eval, statemod.Candidates, pool.TermBook) if kind is None else kind
    return {id(o) for o in gc.get_objects() if isinstance(o, kinds)}


def retained(s, baseline=frozenset()):
    """What the run keeps: cached decisions and cohorts, and any Book object alive that is not
    a cohort (an unselected pool would show here).  Objects in ``baseline`` (alive before the
    model was built, e.g. other tests' fixtures) are ignored."""
    gc.collect()
    books = [o for o in gc.get_objects() if isinstance(o, ue.Book) and id(o) not in baseline]
    cohorts = {id(s.cohort(d)) for d in [0] + [d for d in range(1, s.P['n_dec'] + 1)
                                              if s.decision(d)['cohort'] is not None]}
    pool_cached = len(s.cells['pool'])
    state_cached = len(s.cells['state'])
    stray = [b for b in books if id(b) not in cohorts and b is not s.liab.book]
    evals = sum(1 for o in gc.get_objects() if isinstance(o, ue.Eval) and id(o) not in baseline)
    cand = sum(1 for o in gc.get_objects() if isinstance(o, statemod.Candidates)
               and id(o) not in baseline)
    terms = sum(1 for o in gc.get_objects() if isinstance(o, pool.TermBook)
                and id(o) not in baseline)
    return dict(books_alive=len(books), cohort_books=len(cohorts), stray_books=len(stray),
                evals_alive=evals, candidate_sets_alive=cand, term_books_alive=terms,
                stray_units=int(sum(b.nu for b in stray)), pool_cached=pool_cached,
                state_cached=state_cached,
                peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
